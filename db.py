"""Helper koneksi MySQL (PyMySQL). Satu koneksi per request, disimpan di flask.g."""
import pymysql
from flask import current_app, g


def _connect():
    cfg = current_app.config
    return pymysql.connect(
        host=cfg["DB_HOST"],
        port=cfg["DB_PORT"],
        user=cfg["DB_USER"],
        password=cfg["DB_PASSWORD"],
        database=cfg["DB_NAME"],
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
    )


def get_db():
    if "db" not in g:
        g.db = _connect()
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def query(sql, args=(), one=False):
    """Jalankan SELECT. one=True mengembalikan satu baris (atau None)."""
    cur = get_db().cursor()
    cur.execute(sql, args)
    rows = cur.fetchall()
    cur.close()
    if one:
        return rows[0] if rows else None
    return list(rows)


def execute(sql, args=(), commit=True):
    """Jalankan INSERT/UPDATE/DELETE. Mengembalikan id baris baru (untuk INSERT)."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute(sql, args)
    new_id = cur.lastrowid
    cur.close()
    if commit:
        conn.commit()
    return new_id


def commit():
    get_db().commit()


def rollback():
    get_db().rollback()
