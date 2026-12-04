"""Авторизация и проверка прав (фазы 1а.3, 1б.0, 1б.0а).

Несколько ролей у пользователя (Д11): права — объединение прав всех
ролей; "role" для шаблонов — "admin", если хотя бы одна роль админская,
иначе "employee". current_user() и check_login() возвращают словарь
с ключами: id, username, full_name, role, role_name, role_ids,
employee_id, brigade_id, is_active, is_admin, permissions.
"""
from functools import wraps

from flask import abort, flash, redirect, session, url_for

from db.security import verify_password
from models import db
import models.core as m

ADMIN_ROLE_NAME = "Администратор"
DEFAULT_ROLE_CODE = "employee"


def _permission_codes(roles):
    if ADMIN_ROLE_NAME in (r.name for r in roles):
        return {p.code for p in m.Permission.query.all()}
    perms = set()
    for r in roles:
        perms |= {p.code for p in r.permissions}
    return perms


def _user_dict(user):
    roles = list(user.roles)
    is_admin = ADMIN_ROLE_NAME in (r.name for r in roles)
    return {
        "id": user.id,
        "username": user.username,
        "full_name": user.full_name,
        "role": "admin" if is_admin else DEFAULT_ROLE_CODE,
        "role_name": ", ".join(r.name for r in roles) if roles else "",
        "role_ids": [r.id for r in roles],
        "employee_id": user.employee_id,
        "brigade_id": user.employee.brigade_id if user.employee else None,
        "is_active": user.is_active,
        "is_admin": is_admin,
        "permissions": _permission_codes(roles),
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
        if not user["is_admin"]:
            flash("Недостаточно прав: у сотрудника доступ только на просмотр.", "error")
            return redirect(url_for("main.overview"))
        return view(*args, **kwargs)
    return wrapped


def permission_required(code):
    """Доступ по коду права из БД (Д10). Админская роль проходит всегда."""
    def deco(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if not user:
                return redirect(url_for("main.login"))
            if not user["is_admin"] and code not in user["permissions"]:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return deco
