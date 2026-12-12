"""
Inti perhitungan Weighted Product (tanpa database, mudah dicocokkan dengan hitungan manual).

Langkah:
1. w_j = W_j / sum(W)                      (normalisasi bobot)
2. kriteria cost  -> pangkat -w_j          (benefit tetap +w_j)
3. S_i = prod_j x_ij ^ (+/- w_j)
4. V_i = S_i / sum(S)                      -> peringkat dari V terbesar
"""


def normalisasi_bobot(kriteria):
    """kriteria: list dict (id_kriteria, bobot, jenis). Mengembalikan {id_kriteria: pangkat bertanda}."""
    total = sum(float(k["bobot"]) for k in kriteria)
    if total <= 0:
        raise ValueError("Total bobot harus lebih dari 0.")
    pangkat = {}
    for k in kriteria:
        w = float(k["bobot"]) / total
        pangkat[k["id_kriteria"]] = -w if k["jenis"] == "cost" else w
    return pangkat


def hitung_wp(kriteria, data):
    """
    kriteria: list dict (id_kriteria, bobot, jenis)
    data    : {id_lokasi: {id_kriteria: nilai}}  -- semua nilai harus > 0
    Mengembalikan list dict {id_lokasi, s, v, peringkat} terurut dari peringkat 1.
    """
    pangkat = normalisasi_bobot(kriteria)
    hasil = []
    for id_lokasi, nilai in data.items():
        s = 1.0
        for id_k, p in pangkat.items():
            x = float(nilai[id_k])
            if x <= 0:
                raise ValueError(f"Nilai lokasi {id_lokasi} kriteria {id_k} harus > 0.")
            s *= x ** p
        hasil.append({"id_lokasi": id_lokasi, "s": s})
    total_s = sum(h["s"] for h in hasil)
    for h in hasil:
        h["v"] = h["s"] / total_s
    hasil.sort(key=lambda h: h["v"], reverse=True)
    for i, h in enumerate(hasil, start=1):
        h["peringkat"] = i
    return hasil


def beri_label(jumlah, labels):
    """
    ATURAN LABEL (keputusan kelompok -- ubah di sini jika kelompok memutuskan lain):
    peringkat dibagi rata ke setiap label sesuai urutan. Contoh 65 titik, 3 label:
    peringkat 1-22 = label urutan 1, 23-44 = urutan 2, 45-65 = urutan 3.

    labels: list dict (id_label, urutan) terurut dari urutan 1.
    Mengembalikan list id_label untuk peringkat 1..jumlah.
    """
    n_label = len(labels)
    if n_label == 0:
        raise ValueError("Belum ada label.")
    return [labels[min(i * n_label // jumlah, n_label - 1)]["id_label"] for i in range(jumlah)]
