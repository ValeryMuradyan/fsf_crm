"""Отчёты: сводки за период (SQLAlchemy, фаза 1а.3)."""
from datetime import date

from models import db
import models.core as m


def _to_date(value):
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def _total(model, date_col, start, end):
    q = db.session.query(db.func.coalesce(db.func.sum(model.amount), 0))
    if start:
        q = q.filter(date_col >= _to_date(start))
    if end:
        q = q.filter(date_col <= _to_date(end))
    return float(q.scalar())


def period_totals(start=None, end=None):
    incomes = _total(m.IncomeItem, m.IncomeItem.income_date, start, end)
    expenses = _total(m.ExpenseItem, m.ExpenseItem.expense_date, start, end)
    works = _total(m.WorkLog, m.WorkLog.work_date, start, end)
    payments = _total(m.Payment, m.Payment.pay_date, start, end)
    return {
        "incomes": incomes,
        "expenses": expenses,
        "works": works,
        "payments": payments,
        "net_cash": incomes - expenses,
        "wage_debt": works - payments,
    }


def brigade_totals(start=None, end=None):
    q = (db.session.query(m.Brigade.id.label("id"), m.Brigade.name.label("name"),
                          db.func.coalesce(db.func.sum(m.WorkLog.amount), 0).label("works_total"))
         .outerjoin(m.WorkLog, m.WorkLog.brigade_id == m.Brigade.id)
         .filter(m.Brigade.is_active == True))  # noqa: E712
    if start:
        q = q.filter(m.WorkLog.work_date >= _to_date(start))
    if end:
        q = q.filter(m.WorkLog.work_date <= _to_date(end))
    rows = (q.group_by(m.Brigade.id)
             .order_by(db.func.sum(m.WorkLog.amount).desc()).all())
    return [{"id": r.id, "name": r.name, "works_total": r.works_total} for r in rows]


def work_type_totals(start=None, end=None):
    q = (db.session.query(m.WorkType.name.label("name"), m.WorkType.unit.label("unit"),
                          db.func.coalesce(db.func.sum(m.WorkLog.quantity), 0).label("qty"),
                          db.func.coalesce(db.func.sum(m.WorkLog.amount), 0).label("total"))
         .outerjoin(m.WorkLog, m.WorkLog.work_type_id == m.WorkType.id))
    if start:
        q = q.filter(m.WorkLog.work_date >= _to_date(start))
    if end:
        q = q.filter(m.WorkLog.work_date <= _to_date(end))
    rows = (q.group_by(m.WorkType.id)
             .having(db.func.sum(m.WorkLog.quantity) > 0)
             .order_by(db.func.sum(m.WorkLog.amount).desc()).all())
    return [{"name": r.name, "unit": r.unit, "qty": r.qty, "total": r.total} for r in rows]
