import os
from datetime import datetime

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from auth.decorators import role_required
from db import commit, execute, query, rollback

from .core import latih_semua

bp = Blueprint("ml", __name__, url_prefix="/ml")


def model_terbaik():
    """Model dengan F1 rata-rata tertinggi (seri: akurasi, lalu model terbaru)."""
    rows = query("SELECT m.id_model, m.algoritma, m.rasio_split, m.random_state, m.akurasi, m.file_model, "
                 "AVG(e.f1_score) AS f1_rata FROM model_ml m JOIN evaluasi_kelas e ON e.id_model = m.id_model "
                 "GROUP BY m.id_model, m.algoritma, m.rasio_split, m.random_state, m.akurasi, m.file_model "
                 "ORDER BY f1_rata DESC, m.akurasi DESC, m.id_model DESC")
    folder = current_app.config["MODEL_FOLDER"]
    for r in rows:
        if os.path.exists(os.path.join(folder, r["file_model"])):
            return r
    return None


def siapkan_dataset(id_perhitungan):
    """Fitur = nilai kriteria saat ini, target = label hasil WP pada perhitungan terpilih."""
    fitur = query("SELECT id_kriteria, kode, nama_kriteria, tipe_input FROM kriteria ORDER BY kode")
    hasil = query("SELECT id_lokasi, id_label FROM hasil_wp WHERE id_perhitungan=%s", (id_perhitungan,))
    nilai = {}
    for r in query("SELECT id_lokasi, id_kriteria, nilai FROM penilaian"):
        nilai.setdefault(r["id_lokasi"], {})[r["id_kriteria"]] = float(r["nilai"])
    X, y = [], []
    for h in hasil:
        v = nilai.get(h["id_lokasi"], {})
        if all(f["id_kriteria"] in v for f in fitur):
            X.append([v[f["id_kriteria"]] for f in fitur])
            y.append(h["id_label"])
    return X, y, fitur


@bp.route("/")
@role_required("admin")
def index():
    perhitungan = query("SELECT id_perhitungan, waktu_hitung, keterangan FROM perhitungan "
                        "ORDER BY id_perhitungan DESC")
    models = query("SELECT m.*, AVG(e.f1_score) AS f1_rata FROM model_ml m "
                   "LEFT JOIN evaluasi_kelas e ON e.id_model = m.id_model "
                   "GROUP BY m.id_model, m.id_perhitungan, m.algoritma, m.rasio_split, m.random_state, "
                   "m.akurasi, m.file_model, m.waktu_latih ORDER BY m.id_model DESC")
    return render_template("ml/index.html", perhitungan=perhitungan, models=models)


@bp.route("/latih", methods=["POST"])
@role_required("admin")
def latih():
    id_p = request.form.get("id_perhitungan", type=int)
    rs = request.form.get("random_state", type=int)
    if not id_p or rs is None:
        flash("Pilih perhitungan WP dan isi random_state.", "danger")
        return redirect(url_for("ml.index"))
    X, y, fitur = siapkan_dataset(id_p)
    label_ids = [l["id_label"] for l in query("SELECT id_label FROM label ORDER BY urutan")]
    if len(X) < 10 or len(set(y)) < 2:
        flash("Data berlabel terlalu sedikit untuk dilatih (minimal 10 lokasi dan 2 kelas).", "danger")
        return redirect(url_for("ml.index"))
    try:
        hasil = latih_semua(X, y, label_ids, fitur, rs, current_app.config["MODEL_FOLDER"])
        waktu = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for h in hasil:
            id_m = execute("INSERT INTO model_ml (id_perhitungan, algoritma, rasio_split, random_state, akurasi, "
                           "file_model, waktu_latih) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                           (id_p, h["algoritma"], h["rasio"], rs, round(h["akurasi"], 4), h["file"], waktu),
                           commit=False)
            for k in h["per_kelas"]:
                execute("INSERT INTO evaluasi_kelas (id_model, id_label, nilai_precision, recall, f1_score, support) "
                        "VALUES (%s,%s,%s,%s,%s,%s)",
                        (id_m, k["id_label"], round(k["precision"], 4), round(k["recall"], 4),
                         round(k["f1"], 4), k["support"]), commit=False)
        commit()
    except Exception as e:
        rollback()
        flash(f"Pelatihan gagal: {e}", "danger")
        return redirect(url_for("ml.index"))
    flash(f"4 model dilatih dari {len(X)} lokasi (random_state={rs}).", "success")
    if "evaluasi" in current_app.config.get("MODUL_AKTIF", ()):
        return redirect(url_for("evaluasi.index"))
    return redirect(url_for("ml.index"))


@bp.route("/<int:id_model>/hapus", methods=["POST"])
@role_required("admin")
def hapus(id_model):
    m = query("SELECT file_model FROM model_ml WHERE id_model=%s", (id_model,), one=True)
    if m:
        execute("DELETE FROM model_ml WHERE id_model=%s", (id_model,))
        path = os.path.join(current_app.config["MODEL_FOLDER"], m["file_model"])
        if os.path.exists(path):
            os.remove(path)
        flash("Model dihapus.", "success")
    return redirect(url_for("ml.index"))
