"""Админ-панель: роли, права, пользователи (фазы 1б.0 и 1б.0а).

Роли и права — данные в БД (Д2, Д10), у пользователя несколько ролей (Д11),
права пользователя — объединение прав всех его ролей. Действия панели
попадают в audit_log автоматически через слушатель services/audit.py.
"""
from models import db
import models.core as m

ADMIN_ROLE_NAME = "Администратор"
UNREMOVABLE = "roles.manage"


def list_permissions():
    return [{"id": p.id, "code": p.code, "description": p.description or ""}
            for p in m.Permission.query.order_by(m.Permission.code)]


def list_roles():
    out = []
    for r in m.Role.query.order_by(m.Role.name):
        out.append({
            "id": r.id,
            "name": r.name,
            "description": r.description or "",
            "codes": sorted(p.code for p in r.permissions),
            "users_count": m.User.query.filter(m.User.roles.contains(r)).count(),
        })
    return out


def create_role(name, description=""):
    name = (name or "").strip()
    if name and not m.Role.query.filter_by(name=name).first():
        db.session.add(m.Role(name=name, description=(description or "").strip()))
        db.session.commit()


def delete_role(role_id):
    """Пустую роль удаляем, админ-роль — никогда."""
    role = db.session.get(m.Role, role_id)
    if not role or role.name == ADMIN_ROLE_NAME:
        return False
    if m.User.query.filter(m.User.roles.contains(role)).count():
        return False
    db.session.delete(role)
    db.session.commit()
    return True


def set_role_permissions(role_id, codes):
    """codes — список кодов; у админ-роли roles.manage добавляем принудительно."""
    role = db.session.get(m.Role, role_id)
    if not role:
        return
    codes = set(codes)
    if role.name == ADMIN_ROLE_NAME:
        codes.add(UNREMOVABLE)
    role.permissions = m.Permission.query.filter(
        m.Permission.code.in_(codes)).all() if codes else []
    db.session.commit()


def list_users():
    out = []
    for u in m.User.query.order_by(m.User.username):
        out.append({
            "id": u.id,
            "username": u.username,
            "full_name": u.full_name,
            "role_ids": [r.id for r in u.roles],
            "role_name": ", ".join(r.name for r in u.roles) if u.roles else "—",
            "employee_id": u.employee_id,
            "is_active": u.is_active,
        })
    return out


def _is_admin(user):
    return ADMIN_ROLE_NAME in (r.name for r in user.roles)


def _active_admins():
    admin = m.Role.query.filter_by(name=ADMIN_ROLE_NAME).first()
    if not admin:
        return 0
    return m.User.query.filter(
        m.User.is_active.is_(True), m.User.roles.contains(admin)).count()


def set_user_roles(user_id, role_ids):
    """Назначает список ролей. False — последний активный админ терял бы админство."""
    user = db.session.get(m.User, user_id)
    if not user:
        return True
    roles = [r for r in (db.session.get(m.Role, rid) for rid in role_ids) if r]
    if _is_admin(user) and ADMIN_ROLE_NAME not in (r.name for r in roles) \
            and _active_admins() <= 1:
        return False
    user.roles = roles
    # синхронизация основной роли (старое поле users.role_id)
    user.role_id = roles[0].id if roles else None
    db.session.commit()
    return True


def set_user_active(user_id, active):
    """Включение/выключение учётки. False — последний активный админ."""
    user = db.session.get(m.User, user_id)
    if not user:
        return True
    if (not active and _is_admin(user) and _active_admins() <= 1):
        return False
    user.is_active = bool(active)
    db.session.commit()
    return True


def reset_password(user_id, new_password):
    user = db.session.get(m.User, user_id)
    if user and new_password:
        user.password_hash = _hash_password(new_password)
        db.session.commit()


def _hash_password(pwd):
    """Хэширует функцией из db/security.py — той же, что пользуется логин."""
    from db import security
    for name in ("hash_password", "set_password", "make_hash", "encode_password"):
        fn = getattr(security, name, None)
        if callable(fn):
            result = fn(pwd)
            if isinstance(result, str) and result:
                return result
    raise RuntimeError(
        "В db/security.py не найдена функция хэширования пароля. Выполните "
        "python -c 'import db.security; print(dir(db.security))' "
        "и пришлите вывод в чат — подставлю точное имя.")
