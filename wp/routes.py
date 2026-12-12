from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from auth.decorators import login_required, role_required
from db import commit, execute, query, rollback

from .core import beri_label, hitung_wp, normalisasi_bobot

bp = Blueprint("wp", __name__, url_prefix="/wp")


def ambil_data_lengkap():
    """Ambil kriteria dan nilai lokasi. Lokasi yang belum lengkap dipisah."""
    kriteria = query("SELECT id_kriteria, kode, nama_kriteria, jenis, bobot FROM kriteria ORDER BY kode")
    rows = query("SELECT id_lokasi, id_kriteria, nilai FROM penilaian")
    lokasi = query("SELECT id_lokasi, kode_lokasi FROM lokasi")
    data = {l["id_lokasi"]: {} for l in lokasi}
    for r in rows:
        if r["id_lokasi"] in data:
            data[r["id_lokasi"]][r["id_kriteria"]] = r["nilai"]
    ids_k = {k["id_kriteria"] for k in kriteria}
    lengkap = {i: v for i, v in data.items() if ids_k.issubset(v)}
    tidak_lengkap = [l["kode_lokasi"] for l in lokasi if l["id_lokasi"] not in lengkap]
    return kriteria, lengkap, sorted(tidak_lengkap)


@bp.route("/")
@login_required
def index():
    kriteria, lengkap, tidak_lengkap = ambil_data_lengkap()
    pangkat = normalisasi_bobot(kriteria) if kriteria else {}
    riwayat = query("SELECT p.*, u.nama, (SELECT COUNT(*) FROM hasil_wp h WHERE "
                    "h.id_perhitungan = p.id_perhitungan) AS jml FROM perhitungan p "
                    "LEFT JOIN users u ON u.id_user = p.id_user ORDER BY p.id_perhitungan DESC")
    return render_template("wp/index.html", kriteria=kriteria, pangkat=pangkat,
                           jml_lengkap=len(lengkap), tidak_lengkap=tidak_lengkap, riwayat=riwayat)


@bp.route("/hitung", methods=["POST"])
@role_required("admin", "penilai")
def hitung():
    kriteria, lengkap, tidak_lengkap = ambil_data_lengkap()
    labels = query("SELECT id_label, urutan FROM label ORDER BY urutan")
    if not kriteria:
        flash("Belum ada kriteria.", "danger")
        return redirect(url_for("wp.index"))
    if len(lengkap) < max(2, len(labels)):
        flash("Data lokasi yang lengkap belum cukup untuk dihitung.", "danger")
        return redirect(url_for("wp.index"))
    try:
        hasil = hitung_wp(kriteria, lengkap)
        label_per_peringkat = beri_label(len(hasil), labels)
        ket = request.form.get("keterangan", "").strip() or \
            "Bobot: " + ", ".join(f"{k['kode']}={float(k['bobot']):g}" for k in kriteria)
        id_p = execute("INSERT INTO perhitungan (id_user, waktu_hitung, keterangan) VALUES (%s,%s,%s)",
                       (session["user_id"], datetime.now().strftime("%Y-%m-%d %H:%M:%S"), ket[:150]),
                       commit=False)
        for h, id_label in zip(hasil, label_per_peringkat):
            execute("INSERT INTO hasil_wp (id_perhitungan, id_lokasi, nilai_s, nilai_v, peringkat, id_label) "
                    "VALUES (%s,%s,%s,%s,%s,%s)",
                    (id_p, h["id_lokasi"], round(h["s"], 6), round(h["v"], 6), h["peringkat"], id_label),
                    commit=False)
        commit()
    except Exception as e:
        rollback()
        flash(f"Perhitungan gagal: {e}", "danger")
        return redirect(url_for("wp.index"))
    if tidak_lengkap:
        flash(f"{len(tidak_lengkap)} lokasi belum lengkap dan tidak ikut dihitung: "
              + ", ".join(tidak_lengkap[:10]), "warning")
    flash(f"Perhitungan WP selesai untuk {len(hasil)} lokasi.", "success")
    return redirect(url_for("wp.detail", id_perhitungan=id_p))


@bp.route("/<int:id_perhitungan>")
@login_required
def detail(id_perhitungan):
    p = query("SELECT p.*, u.nama FROM perhitungan p LEFT JOIN users u ON u.id_user = p.id_user "
              "WHERE p.id_perhitungan=%s", (id_perhitungan,), one=True)
    if not p:
        flash("Perhitungan tidak ditemukan.", "danger")
        return redirect(url_for("wp.index"))
    hasil = query("SELECT h.*, l.kode_lokasi, l.nama_lokasi, lb.nama_label, lb.urutan FROM hasil_wp h "
                  "JOIN lokasi l ON l.id_lokasi = h.id_lokasi JOIN label lb ON lb.id_label = h.id_label "
                  "WHERE h.id_perhitungan=%s ORDER BY h.peringkat", (id_perhitungan,))
    rekap = {}
    for h in hasil:
        rekap[h["nama_label"]] = rekap.get(h["nama_label"], 0) + 1
    return render_template("wp/detail.html", p=p, hasil=hasil, rekap=rekap)


@bp.route("/<int:id_perhitungan>/hapus", methods=["POST"])
@role_required("admin")
def hapus(id_perhitungan):
    execute("DELETE FROM perhitungan WHERE id_perhitungan=%s", (id_perhitungan,))
    flash("Riwayat perhitungan dihapus.", "success")
    return redirect(url_for("wp.index"))
