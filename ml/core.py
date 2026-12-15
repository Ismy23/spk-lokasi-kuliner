"""
Pelatihan dua model klasifikasi dengan dua skema split.
Fitur  : nilai setiap kriteria (C1..Cn) per lokasi
Target : label hasil WP (Sangat Cocok / Cocok / Kurang Cocok)
"""
import os
from datetime import datetime

import joblib
import numpy as np
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

SPLITS = [("70:30", 0.30), ("80:20", 0.20)]


def buat_model(nama, random_state):
    if nama == "Backpropagation (MLP)":
        # fitur dinormalisasi dulu karena skala C1 (meter) jauh berbeda dari skala 1-5
        return Pipeline([
            ("scaler", StandardScaler()),
            ("mlp", MLPClassifier(hidden_layer_sizes=(10,), activation="relu", solver="lbfgs",
                                  max_iter=2000, random_state=random_state)),
        ])
    if nama == "Decision Tree":
        return DecisionTreeClassifier(criterion="gini", max_depth=5, random_state=random_state)
    raise ValueError(f"Model tidak dikenal: {nama}")


ALGORITMA = ["Backpropagation (MLP)", "Decision Tree"]


def bagi_data(X, y, test_size, random_state):
    """Split bertingkat (stratified) agar proporsi kelas sama; fallback jika kelas terlalu sedikit."""
    try:
        return train_test_split(X, y, test_size=test_size, random_state=random_state, stratify=y)
    except ValueError:
        return train_test_split(X, y, test_size=test_size, random_state=random_state)


def latih_semua(X, y, label_ids, fitur, random_state, folder):
    """
    Latih 2 algoritma x 2 split. Mengembalikan list hasil:
    {algoritma, rasio, akurasi, per_kelas: [{id_label, precision, recall, f1, support}], file}
    """
    X = np.asarray(X, dtype=float)
    y = np.asarray(y)
    os.makedirs(folder, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    hasil = []
    for rasio, test_size in SPLITS:
        X_tr, X_te, y_tr, y_te = bagi_data(X, y, test_size, random_state)
        for nama in ALGORITMA:
            model = buat_model(nama, random_state)
            model.fit(X_tr, y_tr)
            y_pred = model.predict(X_te)
            p, r, f1, sup = precision_recall_fscore_support(
                y_te, y_pred, labels=label_ids, zero_division=0)
            cm = confusion_matrix(y_te, y_pred, labels=label_ids)
            slug = "mlp" if nama.startswith("Backprop") else "dt"
            file = f"{slug}_{rasio.replace(':', '-')}_rs{random_state}_{stamp}.pkl"
            joblib.dump({
                "model": model, "algoritma": nama, "rasio": rasio, "random_state": random_state,
                "fitur": fitur, "label_ids": list(label_ids), "confusion_matrix": cm.tolist(),
                "n_train": len(y_tr), "n_test": len(y_te),
            }, os.path.join(folder, file))
            hasil.append({
                "algoritma": nama, "rasio": rasio, "akurasi": float(accuracy_score(y_te, y_pred)),
                "per_kelas": [{"id_label": lid, "precision": float(p[i]), "recall": float(r[i]),
                               "f1": float(f1[i]), "support": int(sup[i])}
                              for i, lid in enumerate(label_ids)],
                "file": file,
            })
    return hasil


def muat(folder, file):
    return joblib.load(os.path.join(folder, file))


def prediksi(bundle, nilai_per_kriteria):
    """nilai_per_kriteria: {id_kriteria: nilai}. Mengembalikan id_label hasil prediksi."""
    x = [[float(nilai_per_kriteria[f["id_kriteria"]]) for f in bundle["fitur"]]]
    return int(bundle["model"].predict(np.asarray(x, dtype=float))[0])
