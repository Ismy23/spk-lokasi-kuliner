"""Logika impor CSV data lokasi dan penilaian (dipisah agar mudah diuji)."""
import csv
import io


def cari_kolom(kode, kolom_csv, tipe_input):
    """
    Cari kolom CSV untuk sebuah kriteria. Urutan prioritas:
    1. '<kode>_skala' (sudah dalam skala)      contoh: C3_skala
    2. '<kode>' persis                          contoh: C2
    3. kolom pertama yang diawali '<kode>_'     contoh: C1_jarak_gerbang_m
    Mengembalikan (nama_kolom, perlu_konversi).
    """
    if tipe_input == "skala" and f"{kode}_skala" in kolom_csv:
        return f"{kode}_skala", False
    if kode in kolom_csv:
        return kode, False
    for c in kolom_csv:
        if c.startswith(f"{kode}_") and not c.endswith("_skala"):
            return c, tipe_input == "skala"
    return None, False


def ke_skala(nilai, skala):
    """Konversi angka mentah ke nilai skala memakai batas_bawah/batas_atas."""
    for s in skala:
        bawah, atas = s["batas_bawah"], s["batas_atas"]
        if (bawah is None or nilai >= float(bawah)) and (atas is None or nilai <= float(atas)):
            return int(s["nilai"])
    return None


def baca_csv(file_bytes, kriteria, skala_per_kriteria):
    """
    Baca CSV menjadi daftar baris siap simpan.
    kriteria: list dict (id_kriteria, kode, tipe_input)
    skala_per_kriteria: {id_kriteria: [baris skala yang punya batas]}
    Mengembalikan (baris, peringatan). Setiap baris:
    {kode_lokasi, nama_lokasi, latitude, longitude, waktu_survei, nilai: {id_kriteria: float}}
    """
    text = file_bytes.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    kolom = reader.fieldnames or []
    if "kode_lokasi" not in kolom or "nama_lokasi" not in kolom:
        raise ValueError("CSV wajib punya kolom kode_lokasi dan nama_lokasi.")

    peta = {}
    peringatan = []
    for k in kriteria:
        col, konversi = cari_kolom(k["kode"], kolom, k["tipe_input"])
        # konversi hanya jika skala kriteria ini punya batas angka; jika tidak, nilai dianggap sudah skala
        konversi = konversi and bool(skala_per_kriteria.get(k["id_kriteria"]))
        if col is None:
            peringatan.append(f"Kolom untuk {k['kode']} tidak ditemukan, nilainya dilewati.")
        else:
            peta[k["id_kriteria"]] = (col, konversi, k["kode"])

    hasil = []
    for no, row in enumerate(reader, start=2):
        kode = (row.get("kode_lokasi") or "").strip()
        if not kode:
            continue
        nilai = {}
        for id_k, (col, konversi, kode_k) in peta.items():
            raw = (row.get(col) or "").strip()
            if raw == "":
                continue
            try:
                v = float(raw)
            except ValueError:
                peringatan.append(f"Baris {no}: nilai {kode_k} '{raw}' bukan angka, dilewati.")
                continue
            if konversi:
                sv = ke_skala(v, skala_per_kriteria.get(id_k, []))
                if sv is None:
                    peringatan.append(f"Baris {no}: {kode_k}={raw} di luar batas skala, dilewati.")
                    continue
                v = float(sv)
            nilai[id_k] = v
        hasil.append({
            "kode_lokasi": kode[:5],
            "nama_lokasi": (row.get("nama_lokasi") or kode).strip()[:150],
            "latitude": (row.get("latitude") or "").strip() or None,
            "longitude": (row.get("longitude") or "").strip() or None,
            "waktu_survei": (row.get("waktu_survei") or "").strip() or None,
            "nilai": nilai,
        })
    return hasil, peringatan
