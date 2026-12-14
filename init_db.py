"""
Membuat database, tabel, dan data awal.

Jalankan sekali:          python init_db.py
Hapus & buat ulang semua: python init_db.py --reset

Data awal:
- 3 peran dan 3 akun contoh (GANTI password setelah login pertama)
- 6 kriteria dan bobot dari narasumber (Pak Kiki Amin, wawancara 4 Des 2026)
- tabel skala penilaian (usulan kelompok) dan 3 label
"""
import os
import sys

import pymysql
from werkzeug.security import generate_password_hash

from config import BASE_DIR, Config

ROLES = ["admin", "penilai", "pimpinan"]

USERS = [  # (peran, nama, username, password awal)
    ("admin", "Administrator", "admin", "admin123"),
    ("penilai", "Penilai Survei", "penilai", "penilai123"),
    ("pimpinan", "Pimpinan", "pimpinan", "pimpinan123"),
]

# (kode, nama, jenis, bobot dari narasumber, satuan, tipe_input)
KRITERIA = [
    ("C1", "Jarak ke gerbang / jalan keluar mahasiswa", "cost", 4, "meter", "angka"),
    ("C2", "Jenis jalan (jalan besar vs gang)", "benefit", 4, "skala 1-5", "skala"),
    ("C3", "Keramaian mahasiswa di jam pulang kuliah", "benefit", 5, "skala 1-5", "skala"),
    ("C4", "Kedekatan dengan titik ramai", "benefit", 5, "skala 1-5", "skala"),
    ("C5", "Jumlah penjual makanan lain di sekitar", "cost", 5, "skala 1-5", "skala"),
    ("C6", "Keamanan dari diusir/ditertibkan", "benefit", 5, "skala 1-5", "skala"),
]

# kode -> [(nilai, keterangan, batas_bawah, batas_atas)]
SKALA = {
    "C2": [(5, "Jalan utama dua arah", None, None),
           (4, "Jalan utama satu arah", None, None),
           (3, "Jalan lingkungan, mobil bisa lewat", None, None),
           (2, "Gang lebar (motor)", None, None),
           (1, "Gang sempit", None, None)],
    "C3": [(5, "Lebih dari 80 orang lewat per 10 menit", 81, None),
           (4, "61-80 orang per 10 menit", 61, 80),
           (3, "41-60 orang per 10 menit", 41, 60),
           (2, "21-40 orang per 10 menit", 21, 40),
           (1, "20 orang atau kurang per 10 menit", 0, 20)],
    "C4": [(5, "Tepat di depan minimarket/perempatan", None, None),
           (4, "Paling jauh 25 m", None, None),
           (3, "26-50 m", None, None),
           (2, "51-100 m", None, None),
           (1, "Lebih dari 100 m", None, None)],
    "C5": [(5, "7 penjual atau lebih", 7, None),
           (4, "5-6 penjual", 5, 6),
           (3, "3-4 penjual", 3, 4),
           (2, "1-2 penjual", 1, 2),
           (1, "Tidak ada penjual lain", 0, 0)],
    "C6": [(5, "Tidak pernah ada penertiban", None, None),
           (4, "Jarang ada penertiban", None, None),
           (3, "Kadang ditegur", None, None),
           (2, "Sering ditegur", None, None),
           (1, "Sering diusir/ditertibkan", None, None)],
}

LABELS = [("Sangat Cocok", 1), ("Cocok", 2), ("Kurang Cocok", 3)]


def split_sql(text):
    """Pecah file .sql menjadi perintah-perintah (abaikan komentar --)."""
    lines = [ln for ln in text.splitlines() if not ln.strip().startswith("--")]
    return [s.strip() for s in "\n".join(lines).split(";") if s.strip()]


def seed(conn):
    cur = conn.cursor()
    for r in ROLES:
        cur.execute("INSERT INTO role (nama_role) VALUES (%s)", (r,))
    for role, nama, username, pw in USERS:
        cur.execute("SELECT id_role FROM role WHERE nama_role=%s", (role,))
        id_role = cur.fetchone()["id_role"]
        cur.execute(
            "INSERT INTO users (id_role, nama, username, password_hash) VALUES (%s,%s,%s,%s)",
            (id_role, nama, username, generate_password_hash(pw)),
        )
    for kode, nama, jenis, bobot, satuan, tipe in KRITERIA:
        cur.execute(
            "INSERT INTO kriteria (kode, nama_kriteria, jenis, bobot, satuan, tipe_input) "
            "VALUES (%s,%s,%s,%s,%s,%s)",
            (kode, nama, jenis, bobot, satuan, tipe),
        )
        id_kriteria = cur.lastrowid
        for nilai, ket, bawah, atas in SKALA.get(kode, []):
            cur.execute(
                "INSERT INTO skala_penilaian (id_kriteria, nilai, keterangan, batas_bawah, batas_atas) "
                "VALUES (%s,%s,%s,%s,%s)",
                (id_kriteria, nilai, ket, bawah, atas),
            )
    for nama, urutan in LABELS:
        cur.execute("INSERT INTO label (nama_label, urutan) VALUES (%s,%s)", (nama, urutan))
    conn.commit()
    cur.close()


def main():
    reset = "--reset" in sys.argv
    c = Config
    server = pymysql.connect(host=c.DB_HOST, port=c.DB_PORT, user=c.DB_USER,
                             password=c.DB_PASSWORD, charset="utf8mb4")
    with server.cursor() as cur:
        if reset:
            cur.execute(f"DROP DATABASE IF EXISTS `{c.DB_NAME}`")
        cur.execute(f"CREATE DATABASE IF NOT EXISTS `{c.DB_NAME}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    server.close()

    conn = pymysql.connect(host=c.DB_HOST, port=c.DB_PORT, user=c.DB_USER,
                           password=c.DB_PASSWORD, database=c.DB_NAME, charset="utf8mb4",
                           cursorclass=pymysql.cursors.DictCursor)
    with conn.cursor() as cur:
        cur.execute("SHOW TABLES LIKE 'role'")
        sudah_ada = cur.fetchone() is not None
    if sudah_ada:
        print("Tabel sudah ada. Pakai 'python init_db.py --reset' untuk membuat ulang.")
        conn.close()
        return

    with open(os.path.join(BASE_DIR, "database", "schema.sql"), encoding="utf-8") as f:
        statements = split_sql(f.read())
    with conn.cursor() as cur:
        for st in statements:
            cur.execute(st)
    conn.commit()
    seed(conn)
    conn.close()

    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
    os.makedirs(Config.MODEL_FOLDER, exist_ok=True)
    print(f"Database '{c.DB_NAME}' siap: 14 tabel, 3 akun, 6 kriteria, 3 label.")
    print("Akun: admin/admin123, penilai/penilai123, pimpinan/pimpinan123 (segera ganti).")


if __name__ == "__main__":
    main()
