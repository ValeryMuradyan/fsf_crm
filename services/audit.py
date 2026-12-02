"""Журнал действий (audit_log) — фаза 1а.4.

Логирует создание/изменение/удаление любых записей моделей автоматически,
через события SQLAlchemy: одна точка подключения, сервисы и роуты не трогаются.
Схема работы: before_flush собирает снимок ожидающих объектов (у изменённых —
список изменившихся полей), after_flush записывает AuditLog. Нужны именно два
события: у новых объектов первичный ключ присваивается только после выполнения
INSERT, поэтому запись в before_flush давала entity_id = None.
Подключение: import services.audit в web/__init__.py (выполняется до
create_app(), поэтому таблица создастся первым create_all).
"""
from flask import has_request_context

from sqlalchemy import event

import models.core as m
from models import db


def _current_user_id():
    """Id пользователя из сессии Flask; вне запроса (сиды, скрипты) — None.

    Читаем сессию напрямую, без обращения к БД: во время flush базы
    запрашивать нельзя.
    """
    if not has_request_context():
        return None
    from flask import session as flask_session
    return flask_session.get("user_id")



def log_action(action, entity, entity_id=None, details=""):
    """Явная запись (используется для login/logout из web/auth.py)."""
    db.session.add(m.AuditLog(user_id=_current_user_id(), action=action,
                              entity=entity, entity_id=entity_id, details=details))


@event.listens_for(db.Session, "before_flush")
def _audit_collect(session, flush_context, instances):
    snapshot = []

    for obj in session.new:
        if not isinstance(obj, m.AuditLog):
            snapshot.append(("create", obj, ""))

    for obj in session.dirty:
        if isinstance(obj, m.AuditLog):
            continue
        changed = [a.key for a in db.inspect(obj).attrs if a.history.has_changes()]
        if changed:
            snapshot.append(("update", obj, ",".join(sorted(changed))))

    for obj in session.deleted:
        if not isinstance(obj, m.AuditLog):
            snapshot.append(("delete", obj, ""))

    session.info["audit_snapshot"] = snapshot


@event.listens_for(db.Session, "after_flush")
def _audit_record(session, flush_context):
    snapshot = session.info.pop("audit_snapshot", [])
    if not snapshot:
        return
    user_id = _current_user_id()
    for action, obj, details in snapshot:
        db.session.add(m.AuditLog(user_id=user_id, action=action,
                                  entity=obj.__tablename__, entity_id=obj.id,
                                  details=details))
