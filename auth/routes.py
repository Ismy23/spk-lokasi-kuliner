from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from db import execute, query

from .decorators import role_required

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = query(
            "SELECT u.*, r.nama_role FROM users u JOIN role r ON r.id_role = u.id_role "
            "WHERE u.username = %s", (username,), one=True)
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id_user"]
            session["nama"] = user["nama"]
            session["role"] = user["nama_role"]
            flash(f"Selamat datang, {user['nama']}.", "success")
            nxt = request.args.get("next")
            return redirect(nxt if nxt and nxt.startswith("/") else url_for("index"))
        flash("Username atau password salah.", "danger")
    return render_template("auth/login.html")


@bp.route("/logout")
def logout():
    session.clear()
    flash("Anda sudah logout.", "info")
    return redirect(url_for("index"))


# ---------- Kelola pengguna (admin) ----------

@bp.route("/pengguna")
@role_required("admin")
def pengguna_list():
    users = query("SELECT u.id_user, u.nama, u.username, r.nama_role FROM users u "
                  "JOIN role r ON r.id_role = u.id_role ORDER BY r.id_role, u.nama")
    return render_template("auth/pengguna_list.html", users=users)


@bp.route("/pengguna/tambah", methods=["GET", "POST"])
@bp.route("/pengguna/<int:id_user>/edit", methods=["GET", "POST"])
@role_required("admin")
def pengguna_form(id_user=None):
    roles = query("SELECT * FROM role ORDER BY id_role")
    user = query("SELECT * FROM users WHERE id_user=%s", (id_user,), one=True) if id_user else None
    if id_user and not user:
        flash("Pengguna tidak ditemukan.", "danger")
        return redirect(url_for("auth.pengguna_list"))

    if request.method == "POST":
        nama = request.form.get("nama", "").strip()
        username = request.form.get("username", "").strip()
        id_role = request.form.get("id_role", type=int)
        password = request.form.get("password", "")
        dup = query("SELECT id_user FROM users WHERE username=%s AND id_user<>%s",
                    (username, id_user or 0), one=True)
        if not nama or not username or not id_role:
            flash("Nama, username, dan peran wajib diisi.", "danger")
        elif dup:
            flash("Username sudah dipakai.", "danger")
        elif not id_user and len(password) < 6:
            flash("Password minimal 6 karakter.", "danger")
        else:
            if id_user:
                execute("UPDATE users SET nama=%s, username=%s, id_role=%s WHERE id_user=%s",
                        (nama, username, id_role, id_user))
                if password:
                    execute("UPDATE users SET password_hash=%s WHERE id_user=%s",
                            (generate_password_hash(password), id_user))
            else:
                execute("INSERT INTO users (id_role, nama, username, password_hash) VALUES (%s,%s,%s,%s)",
                        (id_role, nama, username, generate_password_hash(password)))
            flash("Data pengguna tersimpan.", "success")
            return redirect(url_for("auth.pengguna_list"))
    return render_template("auth/pengguna_form.html", user=user, roles=roles)


@bp.route("/pengguna/<int:id_user>/hapus", methods=["POST"])
@role_required("admin")
def pengguna_hapus(id_user):
    if id_user == session.get("user_id"):
        flash("Tidak bisa menghapus akun yang sedang dipakai.", "danger")
    else:
        execute("DELETE FROM users WHERE id_user=%s", (id_user,))
        flash("Pengguna dihapus.", "success")
    return redirect(url_for("auth.pengguna_list"))
