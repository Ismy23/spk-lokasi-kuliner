import os

from flask import Blueprint, current_app, flash, redirect, render_template, url_for

from auth.decorators import role_required
from db import query
from ml.core import muat, prediksi
from ml.routes import model_terbaik

bp = Blueprint("evaluasi", __name__, url_prefix="/evaluasi")


@bp.route("/")
@role_required("admin", "pimpinan")
def index():
    models = query("SELECT m.id_model, m.algoritma, m.rasio_split, m.random_state, m.akurasi, m.waktu_latih, "
                   "AVG(e.nilai_precision) AS p_rata, AVG(e.recall) AS r_rata, AVG(e.f1_score) AS f1_rata "
                   "FROM model_ml m JOIN evaluasi_kelas e ON e.id_model = m.id_model "
                   "GROUP BY m.id_model, m.algoritma, m.rasio_split, m.random_state, m.akurasi, m.waktu_latih "
                   "ORDER BY m.id_model DESC")
    terbaik = model_terbaik()
    return render_template("evaluasi/index.html", models=models,
                           id_terbaik=terbaik["id_model"] if terbaik else None)


@bp.route("/model/<int:id_model>")
@role_required("admin", "pimpinan")
def detail(id_model):
    m = query("SELECT * FROM model_ml WHERE id_model=%s", (id_model,), one=True)
    if not m:
        flash("Model tidak ditemukan.", "danger")
        return redirect(url_for("evaluasi.index"))
    per_kelas = query("SELECT e.*, l.nama_label FROM evaluasi_kelas e JOIN label l ON l.id_label = e.id_label "
                      "WHERE e.id_model=%s ORDER BY l.urutan", (id_model,))
    labels = {l["id_label"]: l["nama_label"] for l in query("SELECT * FROM label")}
    cm, n_train, n_test, label_ids = None, None, None, []
    path = os.path.join(current_app.config["MODEL_FOLDER"], m["file_model"])
    if os.path.exists(path):
        b = muat(current_app.config["MODEL_FOLDER"], m["file_model"])
        cm, n_train, n_test, label_ids = b["confusion_matrix"], b["n_train"], b["n_test"], b["label_ids"]
    nama_label = [labels.get(i, str(i)) for i in label_ids]
    return render_template("evaluasi/detail.html", m=m, per_kelas=per_kelas, cm=cm,
                           nama_label=nama_label, n_train=n_train, n_test=n_test)


@bp.route("/narasumber")
@role_required("admin", "pimpinan")
def narasumber():
    """Bandingkan keputusan manual narasumber dengan label WP dan prediksi model terbaik."""
    data = query("SELECT pn.*, l.kode_lokasi, l.nama_lokasi, lb.nama_label AS keputusan "
                 "FROM penilaian_narasumber pn JOIN lokasi l ON l.id_lokasi = pn.id_lokasi "
                 "JOIN label lb ON lb.id_label = pn.id_label ORDER BY l.kode_lokasi")
    labels = {l["id_label"]: l["nama_label"] for l in query("SELECT * FROM label")}
    akhir = query("SELECT MAX(id_perhitungan) AS id FROM perhitungan", one=True)
    label_wp = {}
    if akhir and akhir["id"]:
        label_wp = {h["id_lokasi"]: h["id_label"] for h in
                    query("SELECT id_lokasi, id_label FROM hasil_wp WHERE id_perhitungan=%s", (akhir["id"],))}
    m = model_terbaik()
    bundle = muat(current_app.config["MODEL_FOLDER"], m["file_model"]) if m else None
    nilai = {}
    for r in query("SELECT id_lokasi, id_kriteria, nilai FROM penilaian"):
        nilai.setdefault(r["id_lokasi"], {})[r["id_kriteria"]] = float(r["nilai"])

    baris, cocok_model, cocok_wp, n_model, n_wp = [], 0, 0, 0, 0
    for d in data:
        id_wp = label_wp.get(d["id_lokasi"])
        id_pred = None
        if bundle:
            v = nilai.get(d["id_lokasi"], {})
            if all(f["id_kriteria"] in v for f in bundle["fitur"]):
                id_pred = prediksi(bundle, v)
        if id_pred is not None:
            n_model += 1
            cocok_model += int(id_pred == d["id_label"])
        if id_wp is not None:
            n_wp += 1
            cocok_wp += int(id_wp == d["id_label"])
        baris.append({**d, "label_wp": labels.get(id_wp, "-"), "label_model": labels.get(id_pred, "-"),
                      "sesuai_model": id_pred == d["id_label"] if id_pred is not None else None,
                      "sesuai_wp": id_wp == d["id_label"] if id_wp is not None else None})
    return render_template("evaluasi/narasumber.html", baris=baris, m=m, cocok_model=cocok_model,
                           n_model=n_model, cocok_wp=cocok_wp, n_wp=n_wp)
