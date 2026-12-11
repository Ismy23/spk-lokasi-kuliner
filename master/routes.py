from flask import Blueprint, flash, redirect, render_template, request, url_for

from auth.decorators import role_required
from db import execute, query

bp = Blueprint("master", __name__, url_prefix="/master")


def _to_float(text):
    try:
        return float(text) if text not in (None, "") else None
    except ValueError:
        return None


# ================= KRITERIA & BOBOT =================

@bp.route("/kriteria")
@role_required("admin")
def kriteria_list():
    kriteria = query("SELECT k.*, (SELECT COUNT(*) FROM skala_penilaian s "
                     "WHERE s.id_kriteria = k.id_kriteria) AS jml_skala "
                     "FROM kriteria k ORDER BY k.kode")
    total = sum(float(k["bobot"]) for k in kriteria)
    return render_template("master/kriteria_list.html", kriteria=kriteria, total_bobot=total)


@bp.route("/kriteria/tambah", methods=["GET", "POST"])
@bp.route("/kriteria/<int:id_kriteria>/edit", methods=["GET", "POST"])
@role_required("admin")
def kriteria_form(id_kriteria=None):
    k = query("SELECT * FROM kriteria WHERE id_kriteria=%s", (id_kriteria,), one=True) if id_kriteria else None
    if request.method == "POST":
        kode = request.form.get("kode", "").strip().upper()
        nama = request.form.get("nama_kriteria", "").strip()
        jenis = request.form.get("jenis")
        bobot = _to_float(request.form.get("bobot"))
        satuan = request.form.get("satuan", "").strip()
        tipe = request.form.get("tipe_input")
        dup = query("SELECT id_kriteria FROM kriteria WHERE kode=%s AND id_kriteria<>%s",
                    (kode, id_kriteria or 0), one=True)
        if not kode or not nama or jenis not in ("benefit", "cost") or tipe not in ("angka", "skala"):
            flash("Kode, nama, jenis, dan tipe input wajib diisi.", "danger")
        elif bobot is None or bobot <= 0 or bobot > 99:
            flash("Bobot harus angka lebih dari 0.", "danger")
        elif dup:
            flash("Kode kriteria sudah dipakai.", "danger")
        else:
            data = (kode, nama, jenis, bobot, satuan, tipe)
            if id_kriteria:
                execute("UPDATE kriteria SET kode=%s, nama_kriteria=%s, jenis=%s, bobot=%s, "
                        "satuan=%s, tipe_input=%s WHERE id_kriteria=%s", data + (id_kriteria,))
            else:
                id_kriteria = execute("INSERT INTO kriteria (kode, nama_kriteria, jenis, bobot, satuan, "
                                      "tipe_input) VALUES (%s,%s,%s,%s,%s,%s)", data)
                flash("Kriteria baru ditambahkan. Lengkapi nilai kriteria ini untuk setiap lokasi, "
                      "lalu hitung ulang WP dan latih ulang model.", "info")
            flash("Kriteria tersimpan.", "success")
            if tipe == "skala":
                return redirect(url_for("master.skala_list", id_kriteria=id_kriteria))
            return redirect(url_for("master.kriteria_list"))
    return render_template("master/kriteria_form.html", k=k)


@bp.route("/kriteria/<int:id_kriteria>/hapus", methods=["POST"])
@role_required("admin")
def kriteria_hapus(id_kriteria):
    execute("DELETE FROM kriteria WHERE id_kriteria=%s", (id_kriteria,))
    flash("Kriteria dan nilai-nilainya dihapus. Hitung ulang WP dan latih ulang model.", "warning")
    return redirect(url_for("master.kriteria_list"))


# ================= SKALA PENILAIAN =================

@bp.route("/kriteria/<int:id_kriteria>/skala", methods=["GET", "POST"])
@role_required("admin")
def skala_list(id_kriteria):
    k = query("SELECT * FROM kriteria WHERE id_kriteria=%s", (id_kriteria,), one=True)
    if not k:
        flash("Kriteria tidak ditemukan.", "danger")
        return redirect(url_for("master.kriteria_list"))
    if request.method == "POST":
        id_skala = request.form.get("id_skala", type=int)
        nilai = request.form.get("nilai", type=int)
        ket = request.form.get("keterangan", "").strip()
        bawah = _to_float(request.form.get("batas_bawah"))
        atas = _to_float(request.form.get("batas_atas"))
        dup = query("SELECT id_skala FROM skala_penilaian WHERE id_kriteria=%s AND nilai=%s "
                    "AND id_skala<>%s", (id_kriteria, nilai, id_skala or 0), one=True)
        if nilai is None or nilai < 1 or not ket:
            flash("Nilai (minimal 1) dan keterangan wajib diisi.", "danger")
        elif dup:
            flash(f"Nilai {nilai} sudah ada untuk kriteria ini.", "danger")
        else:
            if id_skala:
                execute("UPDATE skala_penilaian SET nilai=%s, keterangan=%s, batas_bawah=%s, batas_atas=%s "
                        "WHERE id_skala=%s AND id_kriteria=%s", (nilai, ket, bawah, atas, id_skala, id_kriteria))
            else:
                execute("INSERT INTO skala_penilaian (id_kriteria, nilai, keterangan, batas_bawah, batas_atas) "
                        "VALUES (%s,%s,%s,%s,%s)", (id_kriteria, nilai, ket, bawah, atas))
            flash("Skala tersimpan.", "success")
        return redirect(url_for("master.skala_list", id_kriteria=id_kriteria))
    skala = query("SELECT * FROM skala_penilaian WHERE id_kriteria=%s ORDER BY nilai DESC", (id_kriteria,))
    edit = None
    if request.args.get("edit"):
        edit = query("SELECT * FROM skala_penilaian WHERE id_skala=%s AND id_kriteria=%s",
                     (request.args.get("edit", type=int), id_kriteria), one=True)
    return render_template("master/skala_list.html", k=k, skala=skala, edit=edit)


@bp.route("/skala/<int:id_skala>/hapus", methods=["POST"])
@role_required("admin")
def skala_hapus(id_skala):
    s = query("SELECT id_kriteria FROM skala_penilaian WHERE id_skala=%s", (id_skala,), one=True)
    execute("DELETE FROM skala_penilaian WHERE id_skala=%s", (id_skala,))
    flash("Skala dihapus.", "success")
    return redirect(url_for("master.skala_list", id_kriteria=s["id_kriteria"]) if s
                    else url_for("master.kriteria_list"))


# ================= LABEL =================

@bp.route("/label", methods=["GET", "POST"])
@role_required("admin")
def label_list():
    if request.method == "POST":
        id_label = request.form.get("id_label", type=int)
        nama = request.form.get("nama_label", "").strip()
        urutan = request.form.get("urutan", type=int)
        dup = query("SELECT id_label FROM label WHERE nama_label=%s AND id_label<>%s",
                    (nama, id_label or 0), one=True)
        if not nama or not urutan:
            flash("Nama label dan urutan wajib diisi.", "danger")
        elif dup:
            flash("Nama label sudah ada.", "danger")
        elif id_label:
            execute("UPDATE label SET nama_label=%s, urutan=%s WHERE id_label=%s", (nama, urutan, id_label))
            flash("Label diperbarui.", "success")
        else:
            execute("INSERT INTO label (nama_label, urutan) VALUES (%s,%s)", (nama, urutan))
            flash("Label ditambahkan.", "success")
        return redirect(url_for("master.label_list"))
    labels = query("SELECT * FROM label ORDER BY urutan")
    edit = query("SELECT * FROM label WHERE id_label=%s", (request.args.get("edit", type=int),),
                 one=True) if request.args.get("edit") else None
    return render_template("master/label_list.html", labels=labels, edit=edit)


@bp.route("/label/<int:id_label>/hapus", methods=["POST"])
@role_required("admin")
def label_hapus(id_label):
    dipakai = query("SELECT (SELECT COUNT(*) FROM hasil_wp WHERE id_label=%s) + "
                    "(SELECT COUNT(*) FROM penilaian_narasumber WHERE id_label=%s) AS n",
                    (id_label, id_label), one=True)
    if dipakai and dipakai["n"]:
        flash("Label sudah dipakai di hasil perhitungan atau keputusan narasumber, tidak bisa dihapus.", "danger")
    else:
        execute("DELETE FROM label WHERE id_label=%s", (id_label,))
        flash("Label dihapus.", "success")
    return redirect(url_for("master.label_list"))
