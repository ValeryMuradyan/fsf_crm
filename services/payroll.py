"""Зарплаты: начисления по работам и выплаченные суммы (SQLAlchemy, фаза 1а.3).

Сигнатуры сохранены, включая первый параметр conn у employee_accrued и
employee_paid (раньше туда передавалось соединение sqlite; теперь он не
используется и оставлен только для совместимости вызовов).
До фазы 1б начисления считаются по всем записям, кроме отклонённых:
подтверждение ПТО ещё не появилось, поведение фазы 0 сохранено.
"""
from datetime import date

from models import db
import models.core as m
from services.catalog import _employee_dict


def _to_date(value):
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def employee_accrued(_conn=None, employee_id=None, start=None, end=None):
    q = m.WorkLog.query.filter(m.WorkLog.employee_id == employee_id,
                               m.WorkLog.status != "rejected")
    if start:
        q = q.filter(m.WorkLog.work_date >= _to_date(start))
    if end:
        q = q.filter(m.WorkLog.work_date <= _to_date(end))
    total = q.with_entities(db.func.coalesce(db.func.sum(m.WorkLog.amount), 0)).scalar()
    return float(total)


def employee_paid(_conn=None, employee_id=None, start=None, end=None):
    q = m.Payment.query.filter(m.Payment.employee_id == employee_id)
    if start:
        q = q.filter(m.Payment.pay_date >= _to_date(start))
    if end:
        q = q.filter(m.Payment.pay_date <= _to_date(end))
    total = q.with_entities(db.func.coalesce(db.func.sum(m.Payment.amount), 0)).scalar()
    return float(total)


def payroll_summary(start=None, end=None):
    """По каждому сотруднику: начислено по работам, выплачено, остаток."""
    result = []
    for e in m.Employee.query.filter_by(is_active=True).order_by(m.Employee.full_name).all():
        accrued = employee_accrued(None, e.id, start, end)
        paid = employee_paid(None, e.id, start, end)
        result.append({"employee": _employee_dict(e),
                       "accrued": accrued, "paid": paid, "balance": accrued - paid})
    return result


def employee_summary(employee_id, start=None, end=None):
    accrued = employee_accrued(None, employee_id, start, end)
    paid = employee_paid(None, employee_id, start, end)
    return {"accrued": accrued, "paid": paid, "balance": accrued - paid}
