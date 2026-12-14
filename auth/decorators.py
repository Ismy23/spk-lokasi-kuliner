"""Dekorator pembatas akses per peran. Dipakai oleh semua modul."""
from functools import wraps

from flask import flash, redirect, request, session, url_for


def role_required(*roles):
    """Wajib login. Jika roles diisi, hanya peran tersebut yang boleh masuk."""
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if not session.get("user_id"):
                flash("Silakan login terlebih dahulu.", "warning")
                return redirect(url_for("auth.login", next=request.path))
            if roles and session.get("role") not in roles:
                flash("Anda tidak punya akses ke halaman itu.", "danger")
                return redirect(url_for("index"))
            return view(*args, **kwargs)
        return wrapper
    return decorator


login_required = role_required()
