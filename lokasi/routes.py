import os
from datetime import date, datetime

from flask import (Blueprint, current_app, flash, redirect, render_template, request,
                   session, url_for)
from werkzeug.utils import secure_filename

from auth.decorators import role_required
from db import commit, execute, query, rollback

from .importer import baca_csv

bp = Blueprint("lokasi", __name__, url_prefix="/lokasi")

FOTO_EXT = {"jpg", "jpeg", "png", "webp"}


def _float_or_none(text):
    try:
        return float(text) if text not in (None, "") else None
    except ValueError:
        return None


def _simpan_foto(file, kode):
    if not file or not file.filename:
        return None
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in FOTO_EXT:
        flash("Format foto harus jpg, jpeg, png, atau webp.", "warning")
        return None
    nama = secure_filename(f"{kode}_{datetime.now():%Y%m%d%H%M%S}.{ext}")
    file.save(os.path.join(current_app.config["UPLOAD_FOLDER"], nama))
    return nama


# ================= DATA LOKASI =================

@bp.route("/")
@role_required("admin", "penilai")
def lokasi_list():
    jml_kriteria = query("SELECT COUNT(*) AS n FROM kriteria", one=True)["n"]
    lokasi = query("SELECT l.*, u.nama AS surveyor, "
                   "(SELECT COUNT(*) FROM penilaian p WHERE p.id_lokasi = l.id_lokasi) AS terisi "
                   "FROM lokasi l LEFT JOIN users u ON u.id_user = l.id_user ORDER BY l.kode_lokasi")
    lengkap = sum(1 for l in lokasi if l["terisi"] >= jml_kriteria)
    return render_template("lokasi/lokasi_list.html", lokasi=lokasi,
                           jml_kriteria=jml_kriteria, lengkap=lengkap)


@bp.route("/tambah", methods=["GET", "POST"])
@bp.route("/<int:id_lokasi>/edit", methods=["GET", "POST"])
@role_required("admin", "penilai")
def lokasi_form(id_lokasi=None):
    l = query("SELECT * FROM lokasi WHERE id_lokasi=%s", (id_lokasi,), one=True) if id_lokasi else None
    if request.method == "POST":
        kode = request.form.get("kode_lokasi", "").strip().upper()
        nama = request.form.get("nama_lokasi", "").strip()
        lat = _float_or_none(request.form.get("latitude"))
        lng = _float_or_none(request.form.get("longitude"))
        waktu = request.form.get("waktu_survei") or None
        if waktu:
            waktu = waktu.replace("T", " ")
        dup = query("SELECT id_lokasi FROM lokasi WHERE kode_lokasi=%s AND id_lokasi<>%s",
                    (kode, id_lokasi or 0), one=True)
        if not kode or not nama:
            flash("Kode dan nama lokasi wajib diisi.", "danger")
        elif dup:
            flash("Kode lokasi sudah dipakai.", "danger")
        else:
            foto = _simpan_foto(request.files.get("foto"), kode)
            if id_lokasi:
                execute("UPDATE lokasi SET kode_lokasi=%s, nama_lokasi=%s, latitude=%s, longitude=%s, "
                        "waktu_survei=%s WHERE id_lokasi=%s", (kode, nama, lat, lng, waktu, id_lokasi))
                if foto:
                    execute("UPDATE lokasi SET foto=%s WHERE id_lokasi=%s", (foto, id_lokasi))
            else:
                id_lokasi = execute("INSERT INTO lokasi (kode_lokasi, nama_lokasi, latitude, longitude, foto, "
                                    "waktu_survei, id_user) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                                    (kode, nama, lat, lng, foto, waktu, session["user_id"]))
            flash("Data lokasi tersimpan. Lanjut isi penilaiannya.", "success")
            return redirect(url_for("lokasi.penilaian_form", id_lokasi=id_lokasi))
    return render_template("lokasi/lokasi_form.html", l=l)


@bp.route("/<int:id_lokasi>/hapus", methods=["POST"])
@role_required("admin", "penilai")
def lokasi_hapus(id_lokasi):
    execute("DELETE FROM lokasi WHERE id_lokasi=%s", (id_lokasi,))
    flash("Lokasi dan penilaiannya dihapus.", "success")
    return redirect(url_for("lokasi.lokasi_list"))


# ================= PENILAIAN =================

@bp.route("/<int:id_lokasi>/penilaian", methods=["GET", "POST"])
@role_required("admin", "penilai")
def penilaian_form(id_lokasi):
    l = query("SELECT * FROM lokasi WHERE id_lokasi=%s", (id_lokasi,), one=True)
    if not l:
        flash("Lokasi tidak ditemukan.", "danger")
        return redirect(url_for("lokasi.lokasi_list"))
    kriteria = query("SELECT * FROM kriteria ORDER BY kode")
    skala = query("SELECT * FROM skala_penilaian ORDER BY nilai DESC")
    skala_map = {}
    for s in skala:
        skala_map.setdefault(s["id_kriteria"], []).append(s)

    if request.method == "POST":
        try:
            for k in kriteria:
                v = _float_or_none(request.form.get(f"k_{k['id_kriteria']}"))
                if v is None:
                    continue
                if v <= 0:
                    raise ValueError(f"Nilai {k['kode']} harus lebih dari 0 (syarat perhitungan WP).")
                execute("DELETE FROM penilaian WHERE id_lokasi=%s AND id_kriteria=%s",
                        (id_lokasi, k["id_kriteria"]), commit=False)
                execute("INSERT INTO penilaian (id_lokasi, id_kriteria, nilai) VALUES (%s,%s,%s)",
                        (id_lokasi, k["id_kriteria"], v), commit=False)
            commit()
            flash("Penilaian tersimpan.", "success")
            return redirect(url_for("lokasi.lokasi_list"))
        except ValueError as e:
            rollback()
            flash(str(e), "danger")

    nilai = {p["id_kriteria"]: p["nilai"] for p in
             query("SELECT id_kriteria, nilai FROM penilaian WHERE id_lokasi=%s", (id_lokasi,))}
    return render_template("lokasi/penilaian_form.html", l=l, kriteria=kriteria,
                           skala_map=skala_map, nilai=nilai)


# ================= IMPOR CSV =================

@bp.route("/impor", methods=["GET", "POST"])
@role_required("admin", "penilai")
def impor():
    if request.method == "POST":
        file = request.files.get("file")
        if not file or not file.filename.lower().endswith(".csv"):
            flash("Pilih file .csv terlebih dahulu.", "danger")
            return redirect(url_for("lokasi.impor"))
        kriteria = query("SELECT id_kriteria, kode, tipe_input FROM kriteria ORDER BY kode")
        skala = query("SELECT * FROM skala_penilaian WHERE batas_bawah IS NOT NULL OR batas_atas IS NOT NULL "
                      "ORDER BY nilai DESC")
        skala_map = {}
        for s in skala:
            skala_map.setdefault(s["id_kriteria"], []).append(s)
        try:
            baris, peringatan = baca_csv(file.read(), kriteria, skala_map)
        except (ValueError, UnicodeDecodeError) as e:
            flash(f"Gagal membaca CSV: {e}", "danger")
            return redirect(url_for("lokasi.impor"))

        baru = diperbarui = 0
        try:
            for b in baris:
                ada = query("SELECT id_lokasi FROM lokasi WHERE kode_lokasi=%s", (b["kode_lokasi"],), one=True)
                if ada:
                    id_lokasi = ada["id_lokasi"]
                    execute("UPDATE lokasi SET nama_lokasi=%s WHERE id_lokasi=%s",
                            (b["nama_lokasi"], id_lokasi), commit=False)
                    diperbarui += 1
                else:
                    id_lokasi = execute(
                        "INSERT INTO lokasi (kode_lokasi, nama_lokasi, latitude, longitude, waktu_survei, id_user) "
                        "VALUES (%s,%s,%s,%s,%s,%s)",
                        (b["kode_lokasi"], b["nama_lokasi"], b["latitude"], b["longitude"],
                         b["waktu_survei"], session["user_id"]), commit=False)
                    baru += 1
                for id_k, v in b["nilai"].items():
                    execute("DELETE FROM penilaian WHERE id_lokasi=%s AND id_kriteria=%s",
                            (id_lokasi, id_k), commit=False)
                    execute("INSERT INTO penilaian (id_lokasi, id_kriteria, nilai) VALUES (%s,%s,%s)",
                            (id_lokasi, id_k, v), commit=False)
            commit()
        except Exception as e:  # batalkan semua jika ada yang gagal
            rollback()
            flash(f"Impor dibatalkan: {e}", "danger")
            return redirect(url_for("lokasi.impor"))

        for p in peringatan[:10]:
            flash(p, "warning")
        flash(f"Impor selesai: {baru} lokasi baru, {diperbarui} diperbarui.", "success")
        return redirect(url_for("lokasi.lokasi_list"))
    kriteria = query("SELECT kode, nama_kriteria, tipe_input FROM kriteria ORDER BY kode")
    return render_template("lokasi/impor.html", kriteria=kriteria)


# ================= KEPUTUSAN NARASUMBER =================

@bp.route("/narasumber", methods=["GET", "POST"])
@role_required("admin", "penilai")
def narasumber_list():
    if request.method == "POST":
        id_lokasi = request.form.get("id_lokasi", type=int)
        id_label = request.form.get("id_label", type=int)
        alasan = request.form.get("alasan", "").strip()
        tanggal = request.form.get("tanggal") or date.today().isoformat()
        if not id_lokasi or not id_label:
            flash("Pilih lokasi dan keputusan narasumber.", "danger")
        else:
            execute("DELETE FROM penilaian_narasumber WHERE id_lokasi=%s", (id_lokasi,), commit=False)
            execute("INSERT INTO penilaian_narasumber (id_lokasi, id_label, alasan, tanggal) "
                    "VALUES (%s,%s,%s,%s)", (id_lokasi, id_label, alasan, tanggal))
            flash("Keputusan narasumber tersimpan.", "success")
        return redirect(url_for("lokasi.narasumber_list"))
    data = query("SELECT pn.*, l.kode_lokasi, l.nama_lokasi, lb.nama_label FROM penilaian_narasumber pn "
                 "JOIN lokasi l ON l.id_lokasi = pn.id_lokasi JOIN label lb ON lb.id_label = pn.id_label "
                 "ORDER BY l.kode_lokasi")
    lokasi = query("SELECT id_lokasi, kode_lokasi, nama_lokasi FROM lokasi ORDER BY kode_lokasi")
    labels = query("SELECT * FROM label ORDER BY urutan")
    return render_template("lokasi/narasumber.html", data=data, lokasi=lokasi, labels=labels,
                           today=date.today().isoformat())


@bp.route("/narasumber/<int:id_pn>/hapus", methods=["POST"])
@role_required("admin", "penilai")
def narasumber_hapus(id_pn):
    execute("DELETE FROM penilaian_narasumber WHERE id_pn=%s", (id_pn,))
    flash("Keputusan narasumber dihapus.", "success")
    return redirect(url_for("lokasi.narasumber_list"))
