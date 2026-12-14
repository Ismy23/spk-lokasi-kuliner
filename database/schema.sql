-- Skema basis data SPK Pemilihan Lokasi Usaha Kuliner (14 tabel, 3NF)
-- Sesuai ERD di laporan Bab 6.3.

CREATE TABLE role (
    id_role   INT AUTO_INCREMENT PRIMARY KEY,
    nama_role VARCHAR(20) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE users (
    id_user       INT AUTO_INCREMENT PRIMARY KEY,
    id_role       INT NOT NULL,
    nama          VARCHAR(100) NOT NULL,
    username      VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    FOREIGN KEY (id_role) REFERENCES role(id_role)
) ENGINE=InnoDB;

CREATE TABLE kriteria (
    id_kriteria   INT AUTO_INCREMENT PRIMARY KEY,
    kode          VARCHAR(5) NOT NULL UNIQUE,
    nama_kriteria VARCHAR(100) NOT NULL,
    jenis         ENUM('benefit','cost') NOT NULL,
    bobot         DECIMAL(4,2) NOT NULL,
    satuan        VARCHAR(30),
    tipe_input    ENUM('angka','skala') NOT NULL DEFAULT 'skala'
) ENGINE=InnoDB;

-- Tabel skala dipisah dari tabel penilaian (ketentuan tugas 3)
CREATE TABLE skala_penilaian (
    id_skala    INT AUTO_INCREMENT PRIMARY KEY,
    id_kriteria INT NOT NULL,
    nilai       TINYINT NOT NULL,
    keterangan  VARCHAR(150) NOT NULL,
    batas_bawah DECIMAL(10,2) NULL,
    batas_atas  DECIMAL(10,2) NULL,
    UNIQUE (id_kriteria, nilai),
    FOREIGN KEY (id_kriteria) REFERENCES kriteria(id_kriteria) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE label (
    id_label   INT AUTO_INCREMENT PRIMARY KEY,
    nama_label VARCHAR(30) NOT NULL UNIQUE,
    urutan     TINYINT NOT NULL
) ENGINE=InnoDB;

CREATE TABLE lokasi (
    id_lokasi    INT AUTO_INCREMENT PRIMARY KEY,
    kode_lokasi  VARCHAR(5) NOT NULL UNIQUE,
    nama_lokasi  VARCHAR(150) NOT NULL,
    latitude     DECIMAL(10,7) NULL,
    longitude    DECIMAL(10,7) NULL,
    foto         VARCHAR(255) NULL,
    waktu_survei DATETIME NULL,
    id_user      INT NULL,
    FOREIGN KEY (id_user) REFERENCES users(id_user) ON DELETE SET NULL
) ENGINE=InnoDB;

-- Satu baris = nilai satu lokasi pada satu kriteria (kriteria bisa ditambah tanpa ubah tabel)
CREATE TABLE penilaian (
    id_penilaian INT AUTO_INCREMENT PRIMARY KEY,
    id_lokasi    INT NOT NULL,
    id_kriteria  INT NOT NULL,
    nilai        DECIMAL(10,2) NOT NULL,
    UNIQUE (id_lokasi, id_kriteria),
    FOREIGN KEY (id_lokasi) REFERENCES lokasi(id_lokasi) ON DELETE CASCADE,
    FOREIGN KEY (id_kriteria) REFERENCES kriteria(id_kriteria) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE penilaian_narasumber (
    id_pn     INT AUTO_INCREMENT PRIMARY KEY,
    id_lokasi INT NOT NULL UNIQUE,
    id_label  INT NOT NULL,
    alasan    TEXT,
    tanggal   DATE,
    FOREIGN KEY (id_lokasi) REFERENCES lokasi(id_lokasi) ON DELETE CASCADE,
    FOREIGN KEY (id_label) REFERENCES label(id_label)
) ENGINE=InnoDB;

CREATE TABLE perhitungan (
    id_perhitungan INT AUTO_INCREMENT PRIMARY KEY,
    id_user        INT NULL,
    waktu_hitung   DATETIME NOT NULL,
    keterangan     VARCHAR(150),
    FOREIGN KEY (id_user) REFERENCES users(id_user) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE hasil_wp (
    id_hasil       INT AUTO_INCREMENT PRIMARY KEY,
    id_perhitungan INT NOT NULL,
    id_lokasi      INT NOT NULL,
    nilai_s        DECIMAL(12,6) NOT NULL,
    nilai_v        DECIMAL(12,6) NOT NULL,
    peringkat      INT NOT NULL,
    id_label       INT NOT NULL,
    FOREIGN KEY (id_perhitungan) REFERENCES perhitungan(id_perhitungan) ON DELETE CASCADE,
    FOREIGN KEY (id_lokasi) REFERENCES lokasi(id_lokasi) ON DELETE CASCADE,
    FOREIGN KEY (id_label) REFERENCES label(id_label)
) ENGINE=InnoDB;

CREATE TABLE model_ml (
    id_model       INT AUTO_INCREMENT PRIMARY KEY,
    id_perhitungan INT NULL,
    algoritma      VARCHAR(50) NOT NULL,
    rasio_split    VARCHAR(5) NOT NULL,
    random_state   INT NOT NULL,
    akurasi        DECIMAL(5,4) NOT NULL,
    file_model     VARCHAR(255) NOT NULL,
    waktu_latih    DATETIME NOT NULL,
    FOREIGN KEY (id_perhitungan) REFERENCES perhitungan(id_perhitungan) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE evaluasi_kelas (
    id_evaluasi     INT AUTO_INCREMENT PRIMARY KEY,
    id_model        INT NOT NULL,
    id_label        INT NOT NULL,
    nilai_precision DECIMAL(5,4) NOT NULL,
    recall          DECIMAL(5,4) NOT NULL,
    f1_score        DECIMAL(5,4) NOT NULL,
    support         INT NOT NULL,
    FOREIGN KEY (id_model) REFERENCES model_ml(id_model) ON DELETE CASCADE,
    FOREIGN KEY (id_label) REFERENCES label(id_label)
) ENGINE=InnoDB;

CREATE TABLE prediksi (
    id_prediksi    INT AUTO_INCREMENT PRIMARY KEY,
    id_model       INT NOT NULL,
    id_label       INT NOT NULL,
    waktu_prediksi DATETIME NOT NULL,
    FOREIGN KEY (id_model) REFERENCES model_ml(id_model) ON DELETE CASCADE,
    FOREIGN KEY (id_label) REFERENCES label(id_label)
) ENGINE=InnoDB;

CREATE TABLE prediksi_detail (
    id_detail   INT AUTO_INCREMENT PRIMARY KEY,
    id_prediksi INT NOT NULL,
    id_kriteria INT NOT NULL,
    nilai       DECIMAL(10,2) NOT NULL,
    FOREIGN KEY (id_prediksi) REFERENCES prediksi(id_prediksi) ON DELETE CASCADE,
    FOREIGN KEY (id_kriteria) REFERENCES kriteria(id_kriteria) ON DELETE CASCADE
) ENGINE=InnoDB;
