from datetime import datetime

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from auth.decorators import role_required
from db import commit, execute, query, rollback
from ml.core import muat, prediksi
from ml.routes import model_terbaik

bp = Blueprint("prediksi", __name__, url_prefix="/prediksi")


def _siapkan_form():
    """Ambil model terbaik beserta daftar isian sesuai fitur yang dipakai model."""
    m = model_terbaik()
    if not m:
        return None, None, [], False
    bundle = muat(current_app.config["MODEL_FOLDER"], m["file_model"])
    kriteria_now = {k["id_kriteria"]: k for k in query("SELECT * FROM kriteria")}
    skala = query("SELECT * FROM skala_penilaian ORDER BY nilai DESC")
    skala_map = {}
    for s in skala:
        skala_map.setdefault(s["id_kriteria"], []).append(s)
    isian = []
    for f in bundle["fitur"]:
        k = kriteria_now.get(f["id_kriteria"], f)
        isian.append({**f, "satuan": k.get("satuan"), "jenis": k.get("jenis"),
                      "skala": skala_map.get(f["id_kriteria"], []) if f["tipe_input"] == "skala" else []})
    perlu_latih_ulang = {f["id_kriteria"] for f in bundle["fitur"]} != set(kriteria_now)
    return m, bundle, isian, perlu_latih_ulang


@bp.route("/", methods=["GET", "POST"])
def form():
    m, bundle, isian, perlu_latih_ulang = _siapkan_form()
    if not m:
        return render_template("prediksi/form.html", m=None, isian=[], hasil=None)

    hasil, nilai = None, {}
    if request.method == "POST":
        try:
            for f in isian:
                raw = request.form.get(f"k_{f['id_kriteria']}", "").strip()
                if raw == "":
                    raise ValueError(f"{f['kode']} belum diisi.")
                v = float(raw)
                if v <= 0:
                    raise ValueError(f"{f['kode']} harus lebih dari 0.")
                nilai[f["id_kriteria"]] = v
        except ValueError as e:
            flash(str(e) if "diisi" in str(e) or "lebih" in str(e) else "Isian harus berupa angka.", "danger")
        else:
            id_label = prediksi(bundle, nilai)
            label = query("SELECT * FROM label WHERE id_label=%s", (id_label,), one=True)
            try:
                id_pred = execute("INSERT INTO prediksi (id_model, id_label, waktu_prediksi) VALUES (%s,%s,%s)",
                                  (m["id_model"], id_label, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                                  commit=False)
                ada = {k["id_kriteria"] for k in query("SELECT id_kriteria FROM kriteria")}
                for id_k, v in nilai.items():
                    if id_k in ada:
                        execute("INSERT INTO prediksi_detail (id_prediksi, id_kriteria, nilai) VALUES (%s,%s,%s)",
                                (id_pred, id_k, v), commit=False)
                commit()
            except Exception:
                rollback()  # riwayat gagal disimpan, hasil prediksi tetap ditampilkan
            hasil = label
    return render_template("prediksi/form.html", m=m, isian=isian, hasil=hasil, nilai=nilai,
                           perlu_latih_ulang=perlu_latih_ulang)


@bp.route("/riwayat")
@role_required("admin")
def riwayat():
    data = query("SELECT p.*, l.nama_label, m.algoritma, m.rasio_split FROM prediksi p "
                 "JOIN label l ON l.id_label = p.id_label JOIN model_ml m ON m.id_model = p.id_model "
                 "ORDER BY p.id_prediksi DESC")
    detail = {}
    for d in query("SELECT d.id_prediksi, k.kode, d.nilai FROM prediksi_detail d "
                   "JOIN kriteria k ON k.id_kriteria = d.id_kriteria ORDER BY k.kode"):
        detail.setdefault(d["id_prediksi"], []).append(f"{d['kode']}={float(d['nilai']):g}")
    return render_template("prediksi/riwayat.html", data=data, detail=detail)
