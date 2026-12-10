# SPK Pemilihan Lokasi Usaha Kuliner (Weighted Product + Prediksi)

UAS Berbasis Project — Sistem Informasi

Narasumber: pedagang cilok di sekitar kampus (UMKM kuliner)

## Anggota dan pembagian modul

| Anggota | Modul | Folder |
|---|---|---|
| Ismy | Fondasi proyek, autentikasi, latih model ML | file di root, `database/`, `auth/`, `ml/` |
| Salwa | Master data (kriteria, skala, label), mode pengguna | `master/`, `prediksi/` |
| Kamila | Data lokasi & penilaian, evaluasi | `lokasi/`, `evaluasi/`, `data/` |
| Nabila | Perhitungan WP, laporan | `wp/`, `laporan/` |

Template HTML ada di `templates/<nama-modul>/` dan ikut dimiliki pemilik modulnya.

## Teknologi
- Python Flask
- MySQL (Laragon)
- scikit-learn (Backpropagation/MLP dan Decision Tree)
- openpyxl dan fpdf2 untuk ekspor laporan

## Cara menjalankan (Windows + Laragon)

1. Buka Laragon, klik **Start All** (MySQL harus menyala).
2. Buka terminal di folder proyek, lalu buat virtual environment dan pasang library:
   ```cmd
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. Salin `.env.example` menjadi `.env`. Default Laragon: user `root`, password kosong.
   ```cmd
   copy .env.example .env
   ```
4. Buat database, tabel, dan data awal:
   ```cmd
   python init_db.py
   ```
   Untuk mengulang dari nol: `python init_db.py --reset`
5. Jalankan aplikasi, lalu buka http://127.0.0.1:5000
   ```cmd
   python app.py
   ```

Akun awal (ganti password setelah login): `admin/admin123`, `penilai/penilai123`, `pimpinan/pimpinan123`.

## Alur pemakaian

1. **Admin** cek Kriteria (6 kriteria dan bobot dari narasumber sudah terisi), skala, dan label.
2. **Penilai** buka Lokasi → **Impor CSV** → pilih `data/data_simulasi_lokasi.csv` (65 titik simulasi).
3. **Penilai** buka Perhitungan WP → **Hitung WP**. Hasilnya: vektor S, vektor V, peringkat, dan label.
4. **Admin** buka Latih Model → pilih perhitungan → isi `random_state` → **Latih 4 model**
   (MLP dan Decision Tree, split 70:30 dan 80:20).
5. **Evaluasi**: confusion matrix, precision, recall, F1 per kelas.
6. **Penilai** isi Keputusan Narasumber untuk minimal 10 titik, lalu buka Evaluasi → Bandingkan dengan narasumber.
7. **Mode Pengguna** (tanpa login): isi kondisi titik → label prediksi dari model dengan F1 terbaik.
8. **Pimpinan** buka Dashboard → ekspor laporan PDF atau Excel.

## Skenario demo (ubah bobot / tambah kriteria dalam 10 menit)

- **Ubah bobot:** Kriteria → Edit → ubah bobot → Perhitungan WP → Hitung WP (peringkat langsung berubah).
- **Tambah kriteria:** Kriteria → Tambah (isi kode, jenis, bobot, tipe input) → isi skalanya →
  isi nilai kriteria baru untuk tiap lokasi (form Nilai atau impor CSV dengan kolom kode baru) →
  Hitung WP → Latih ulang model. Mode pengguna menampilkan peringatan sampai model dilatih ulang.

## Catatan penting
- Aturan pemberian label ada di `wp/core.py` fungsi `beri_label` (peringkat dibagi rata ke tiap label).
  Ubah di sana jika kelompok memutuskan aturan lain.
- Logika WP murni ada di `wp/core.py` dan bisa dicocokkan dengan perhitungan manual.
- Data di `data/` adalah **data simulasi** (dibangkitkan dengan bantuan AI), bukan hasil survei lapangan.
- File `.env`, folder `uploads/`, dan `models_ml/` tidak di-commit.
- Kode disusun dengan bantuan AI (Claude, Anthropic); penggunaan dicantumkan di lampiran deklarasi AI laporan.
