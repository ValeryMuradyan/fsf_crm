"""Справочники: бригады, сотрудники, виды работ (SQLAlchemy, фаза 1а.3).

Функции возвращают словари с теми же ключами, что раньше отдавали
SQL-запросы (включая brigade_name, price, plan) — шаблоны не меняются.
"""
from models import db
import models.core as m


def _brigade_dict(b):
    return {"id": b.id, "name": b.name, "foreman": b.foreman or "", "is_active": b.is_active}


def _employee_dict(e):
    return {
        "id": e.id,
        "brigade_id": e.brigade_id,
        "full_name": e.full_name,
        "phone": e.phone or "",
        "position": e.position or "",
        "is_active": e.is_active,
        "contract_type": e.contract_type or "staff",
        "pay_scheme": e.pay_scheme or "unit",
        "base_rate": e.base_rate or 0,
        "brigade_name": e.brigade.name if e.brigade else "",
    }


def _work_type_dict(w):
    return {
        "id": w.id,
        "name": w.name,
        "unit": w.unit or "м2",
        "default_rate": w.default_rate or 0,
        "price": w.default_rate or 0,  # старое имя колонки — для шаблонов
        "plan": 0,  # план теперь задаётся по объектам (Д3), появится в фазе 1б
        "is_active": w.is_active,
    }


def list_brigades(active_only=False):
    q = m.Brigade.query
    if active_only:
        q = q.filter_by(is_active=True)
    return [_brigade_dict(b) for b in q.order_by(m.Brigade.name).all()]


def add_brigade(name, foreman=""):
    db.session.add(m.Brigade(name=name.strip(), foreman=(foreman or "").strip()))
    db.session.commit()


def list_employees(active_only=False):
    q = m.Employee.query
    if active_only:
        q = q.filter_by(is_active=True)
    return [_employee_dict(e) for e in q.order_by(m.Employee.full_name).all()]


def add_employee(brigade_id, full_name, position="монтажник"):
    db.session.add(m.Employee(brigade_id=brigade_id, full_name=full_name.strip(),
                              position=(position or "монтажник").strip()))
    db.session.commit()


def list_work_types(active_only=False):
    q = m.WorkType.query
    if active_only:
        q = q.filter_by(is_active=True)
    return [_work_type_dict(w) for w in q.order_by(m.WorkType.name).all()]


def add_work_type(name, unit="м2", price=0, plan=0):
    # plan больше не хранится глобально: объёмы задаются по объектам (Д3, фаза 1б)
    db.session.add(m.WorkType(name=name.strip(), unit=(unit or "м2").strip(),
                              default_rate=float(price)))
    db.session.commit()


_ACTIVE_MODELS = {"brigades": m.Brigade, "employees": m.Employee, "work_types": m.WorkType}


def set_active(table, record_id, active):
    assert table in _ACTIVE_MODELS
    row = db.session.get(_ACTIVE_MODELS[table], record_id)
    if row is not None:
        row.is_active = bool(active)
        db.session.commit()
