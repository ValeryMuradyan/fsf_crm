"""Авторизация и проверка прав (фазы 1а.3 + 1б.0).

current_user() и check_login() возвращают словарь с прежними ключами
(id, username, full_name, role, employee_id, brigade_id) плюс новые:
role_name, is_active, permissions — набор кодов прав из БД.
Право roles.manage у роли "Администратор" неотчуждаемо (Д10): роль
администратора проходит любую проверку прав по определению.
"""
from functools import wraps

from flask import abort, flash, redirect, session, url_for

from db.security import verify_password
from models import db
import models.core as m

ADMIN_ROLE_NAME = "Администратор"

# Имя роли в БД -> код, который используют роуты ("admin" / "employee").
# Временное решение до 1б.1: коды переедут, когда роуты перейдут
# с user["role"] на permission_required.
ROLE_CODES = {ADMIN_ROLE_NAME: "admin"}
DEFAULT_ROLE_CODE = "employee"


def _permission_codes(role_name, role):
    if role_name == ADMIN_ROLE_NAME:
        return {p.code for p in m.Permission.query.all()}
    if role is None:
        return set()
    return {p.code for p in role.permissions}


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
        "permissions": _permission_codes(role_name, user.role),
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
    """Мутации доступны только администратору (временное, до 1б.1)."""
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


def permission_required(code):
    """Доступ по коду права из БД (Д10). Роль администратора проходит всегда."""
    def deco(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if not user:
                return redirect(url_for("main.login"))
            if user["role"] != "admin" and code not in user["permissions"]:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return deco
