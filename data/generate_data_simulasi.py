
Jalankan:  python generate_data_simulasi.py
Hasil   :  data_simulasi_lokasi.csv
"""
import csv
import random

SEED = 2026          # agar hasil selalu sama setiap dijalankan
N_TITIK = 65

# Tipe lokasi menentukan kisaran nilai tiap kriteria, supaya data masuk akal:
# (jarak_m, jenis_jalan, orang_lewat, titik_ramai, pesaing, keamanan, peluang)
TIPE = {
    "Depan gerbang kampus":        ((10, 80),   (4, 5), (70, 140), (3, 5), (4, 10), (2, 4), 0.15),
    "Pinggir jalan utama":         ((80, 400),  (4, 5), (40, 110), (2, 4), (2, 7),  (2, 4), 0.20),
    "Depan minimarket/perempatan": ((150, 600), (3, 5), (45, 100), (5, 5), (2, 6),  (3, 5), 0.15),
    "Jalan lingkungan kos":        ((150, 700), (3, 3), (20, 65),  (1, 3), (0, 3),  (3, 5), 0.20),
    "Gang kos mahasiswa":          ((200, 800), (1, 2), (10, 45),  (1, 2), (0, 2),  (4, 5), 0.15),
    "Area perumahan warga":        ((600, 1500),(2, 3), (3, 25),   (1, 2), (0, 1),  (4, 5), 0.15),
}


def skala_c3(orang):
    """Konversi orang lewat per 10 menit ke skala 1-5 (tabel skala Bab 5.1)."""
    if orang > 80: return 5
    if orang > 60: return 4
    if orang > 40: return 3
    if orang > 20: return 2
    return 1


def skala_c5(pesaing):
    """Konversi jumlah pesaing ke skala 1-5 (cost: 1 = paling sedikit)."""
    if pesaing >= 7: return 5
    if pesaing >= 5: return 4
    if pesaing >= 3: return 3
    if pesaing >= 1: return 2
    return 1


def main():
    rng = random.Random(SEED)
    nama_tipe = list(TIPE)
    peluang = [TIPE[t][6] for t in nama_tipe]
    nomor_per_tipe = {t: 0 for t in nama_tipe}

    baris = []
    for i in range(1, N_TITIK + 1):
        tipe = rng.choices(nama_tipe, weights=peluang)[0]
        (j_lo, j_hi), (c2_lo, c2_hi), (o_lo, o_hi), (c4_lo, c4_hi), (p_lo, p_hi), (k_lo, k_hi), _ = TIPE[tipe]
        nomor_per_tipe[tipe] += 1

        jarak = round(rng.uniform(j_lo, j_hi) / 5) * 5          # dibulatkan ke 5 m
        orang = rng.randint(o_lo, o_hi)
        pesaing = rng.randint(p_lo, p_hi)
        baris.append({
            "kode_lokasi": f"L{i:02d}",
            "nama_lokasi": f"{tipe} {nomor_per_tipe[tipe]} (simulasi)",
            "tipe_lokasi": tipe,
            "C1_jarak_gerbang_m": jarak,
            "C2_jenis_jalan": rng.randint(c2_lo, c2_hi),
            "C3_orang_lewat_per_10_menit": orang,
            "C3_skala": skala_c3(orang),
            "C4_dekat_titik_ramai": rng.randint(c4_lo, c4_hi),
            "C5_jumlah_pesaing": pesaing,
            "C5_skala": skala_c5(pesaing),
            "C6_keamanan": rng.randint(k_lo, k_hi),
            "sumber_data": "survei lapangan",
        })

    with open("data_simulasi_lokasi.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(baris[0]))
        w.writeheader()
        w.writerows(baris)
    print(f"{len(baris)} titik simulasi ditulis ke data_simulasi_lokasi.csv")


if __name__ == "__main__":
    main()
