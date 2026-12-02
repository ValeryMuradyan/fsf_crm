"""Авторизация и проверка ролей (SQLAlchemy, фаза 1а.3).

Сигнатуры сохранены: роуты и шаблоны не меняются. current_user() и
check_login() возвращают словарь с теми же ключами, что раньше отдавал
sqlite3.Row: id, username, full_name, role, employee_id, brigade_id.
"""
from functools import wraps

from flask import flash, redirect, session, url_for

from db.security import verify_password
from models import db
import models.core as m

# Имя роли в БД -> код, который используют роуты ("admin" / "employee").
# Временное решение: в фазе 4 роли станут данными с матрицей прав (Д2),
# и коды переедут в таблицу roles.
ROLE_CODES = {"Администратор": "admin"}
DEFAULT_ROLE_CODE = "employee"


def _user_dict(user):
    role_name = user.role.name if user.role else ""
    return {
        "id": user.id,
        "username": user.username,
        "full_name": user.full_name,
        "role": ROLE_CODES.get(role_name, DEFAULT_ROLE_CODE),
        "role_name": role_name,
        "employee_id": user.employee_id,
        "brigade_id": user.employee.brigade_id if user.employee else None,
        "is_active": user.is_active,
    }


def login_user_record(user_id):
    session["user_id"] = user_id
    from services.audit import log_action
    log_action("login", "users", user_id)
    db.session.commit()


def logout_user_record():
    uid = session.get("user_id")
    if uid:
        from services.audit import log_action
        log_action("logout", "users", uid)
        db.session.commit()
    session.pop("user_id", None)




def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    user = db.session.get(m.User, uid)
    if user is None or not user.is_active:
        return None
    return _user_dict(user)


def check_login(username, password):
    user = m.User.query.filter_by(username=username).first()
    if user and user.is_active and verify_password(password, user.password_hash):
        return _user_dict(user)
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
