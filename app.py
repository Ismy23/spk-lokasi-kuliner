"""
Titik masuk aplikasi SPK Pemilihan Lokasi Usaha Kuliner.
Jalankan: python app.py  lalu buka http://127.0.0.1:5000
"""
import importlib
import os

from flask import Flask, render_template, send_from_directory, session

import db
from config import Config

# Urutan penting: modul di belakang memakai modul di depannya
# (prediksi & evaluasi memakai ml; laporan memakai wp & ml).
MODUL = ["auth", "master", "lokasi", "wp", "ml", "prediksi", "evaluasi", "laporan"]


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(app.config["MODEL_FOLDER"], exist_ok=True)

    app.teardown_appcontext(db.close_db)

    # Blueprint per modul (lihat README untuk pemilik tiap modul).
    # Modul yang foldernya belum ada dilewati, jadi aplikasi tetap jalan selama modul dikerjakan bertahap.
    modul_aktif = set()
    for nama in MODUL:
        if not os.path.exists(os.path.join(os.path.dirname(__file__), nama, "routes.py")):
            continue
        app.register_blueprint(importlib.import_module(f"{nama}.routes").bp)
        modul_aktif.add(nama)
    app.config["MODUL_AKTIF"] = modul_aktif

    @app.context_processor
    def inject_user():
        return {
            "current_user": {
                "id": session.get("user_id"),
                "nama": session.get("nama"),
                "role": session.get("role"),
            },
            "modul": modul_aktif,
        }

    @app.template_filter("angka")
    def format_angka(value, digit=6):
        if value is None:
            return "-"
        return f"{float(value):.{digit}f}"

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/uploads/<path:filename>")
    def uploaded_file(filename):
        return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

    return app


if __name__ == "__main__":
    create_app().run(debug=True)
