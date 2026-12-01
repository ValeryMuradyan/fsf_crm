"""Авторизация и проверка ролей."""
from functools import wraps

from flask import flash, redirect, session, url_for

from db.database import get_connection
from db.security import verify_password


def login_user_record(user_id):
    session["user_id"] = user_id


def logout_user_record():
    session.pop("user_id", None)


def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    conn = get_connection()
    row = conn.execute(
        "SELECT u.id, u.username, u.full_name, u.role, u.employee_id, "
        "b.id AS brigade_id FROM users u "
        "LEFT JOIN employees e ON e.id = u.employee_id "
        "LEFT JOIN brigades b ON b.id = e.brigade_id "
        "WHERE u.id = ?", (uid,)).fetchone()
    conn.close()
    return row


def check_login(username, password):
    conn = get_connection()
    row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()
    if row and verify_password(password, row["password_hash"]):
        return row
    return None


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            return redirect(url_for("main.login"))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    """Мутации доступны только администратору."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if not user:
            return redirect(url_for("main.login"))
        if user["role"] != "admin":
            flash("Недостаточно прав: у сотрудника доступ только на просмотр.", "error")
            return redirect(url_for("main.overview"))
        return view(*args, **kwargs)
    return wrapped
