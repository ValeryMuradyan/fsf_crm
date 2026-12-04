"""Журналы: работы, приходы, расходы, выплаты (SQLAlchemy, фаза 1а.3).

Сигнатуры и формат возврата сохранены (ключи как у старых SELECT) —
роуты и шаблоны не меняются. Отличия от фазы 0:
- объект определяется по имени в справочнике objects (создаётся при
  необходимости; пустое имя -> объект "Без объекта");
- расценка берётся из object_work_items бригадная (Д3), при отсутствии —
  из work_types.default_rate (наследие фазы 0);
- записи работ от администратора сразу получают status="confirmed":
  в фазе 0 подтверждения не существовало, поведение сохранено. В 1б
  появится роль ПТО и очередь подтверждений.
"""
from datetime import date

from models import db
import models.core as m

NO_OBJECT_NAME = "Без объекта"


def _to_date(value):
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def _object_by_name(name, create=True):
    name = (name or "").strip()
    if not name:
        return None
    obj = m.ConstructionObject.query.filter_by(name=name).first()
    if obj is None and create:
        obj = m.ConstructionObject(name=name)
        db.session.add(obj)
        db.session.flush()
    return obj


def _ensure_work_item(obj, wt):
    item = m.ObjectWorkItem.query.filter_by(object_id=obj.id, work_type_id=wt.id).first()
    if item is None:
        item = m.ObjectWorkItem(object_id=obj.id, work_type_id=wt.id,
                                unit=wt.unit or "м2",
                                contract_rate=wt.default_rate or 0,
                                brigade_rate=wt.default_rate or 0)
        db.session.add(item)
        db.session.flush()
    return item


def _work_dict(w, bmap, emap, omap, wtmap):
    wt = wtmap.get(w.work_type_id)
    return {
        "id": w.id,
        "work_date": w.work_date.isoformat(),
        "brigade_id": w.brigade_id,
        "employee_id": w.employee_id,
        "work_type_id": w.work_type_id,
        "quantity": w.quantity,
        "amount": w.amount,
        "status": w.status,
        "object_name": omap.get(w.object_id, ""),
        "notes": w.notes or "",
        "work_name": wt["name"] if wt else "",
        "unit": wt["unit"] if wt else "",
        "brigade_name": bmap.get(w.brigade_id, ""),
        "employee_name": emap.get(w.employee_id, "") if w.employee_id else "",
    }


def list_works(start=None, end=None, brigade_id=None, employee_id=None):
    q = m.WorkLog.query
    if start:
        q = q.filter(m.WorkLog.work_date >= _to_date(start))
    if end:
        q = q.filter(m.WorkLog.work_date <= _to_date(end))
    if brigade_id:
        q = q.filter_by(brigade_id=brigade_id)
    if employee_id:
        q = q.filter_by(employee_id=employee_id)
    rows = q.order_by(m.WorkLog.work_date.desc(), m.WorkLog.id.desc()).all()
    bmap = {b.id: b.name for b in m.Brigade.query.all()}
    emap = {e.id: e.full_name for e in m.Employee.query.all()}
    omap = {o.id: o.name for o in m.ConstructionObject.query.all()}
    wtmap = {w.id: {"name": w.name, "unit": w.unit or "м2"} for w in m.WorkType.query.all()}
    return [_work_dict(w, bmap, emap, omap, wtmap) for w in rows]


def add_work(work_date, brigade_id, employee_id, work_type_id, quantity,
             object_name="", notes="", status="confirmed"):
    """Новая запись работ. Статус передаёт роут: админ вносит сразу
    подтверждённой (наследие фазы 0), ПТО — «внесено» (pending)."""
    wt = db.session.get(m.WorkType, work_type_id)
    if wt is None:
        raise ValueError("Вид работы не найден")
    obj = _object_by_name(object_name) or _object_by_name(NO_OBJECT_NAME)
    item = _ensure_work_item(obj, wt)
    price = item.brigade_rate or wt.default_rate or 0
    log = m.WorkLog(
        work_date=_to_date(work_date), object_id=obj.id, work_type_id=wt.id,
        work_item_id=item.id, brigade_id=brigade_id, employee_id=employee_id,
        quantity=float(quantity), amount=round(float(quantity) * price, 2),
        status=status, notes=(notes or "").strip())
    db.session.add(log)
    db.session.commit()
    return log.id


def list_incomes(start=None, end=None):
    q = m.IncomeItem.query
    if start:
        q = q.filter(m.IncomeItem.income_date >= _to_date(start))
    if end:
        q = q.filter(m.IncomeItem.income_date <= _to_date(end))
    omap = {o.id: o.name for o in m.ConstructionObject.query.all()}
    return [{
        "id": i.id,
        "income_date": i.income_date.isoformat(),
        "object_name": omap.get(i.object_id, ""),
        "source": i.basis or "заказчик",
        "amount": i.amount,
        "notes": i.notes or "",
    } for i in q.order_by(m.IncomeItem.income_date.desc(), m.IncomeItem.id.desc()).all()]


def add_income(income_date, object_name, source, amount, notes=""):
    obj = _object_by_name(object_name)
    db.session.add(m.IncomeItem(
        income_date=_to_date(income_date), object_id=obj.id if obj else None,
        basis=(source or "").strip(), amount=float(amount), notes=(notes or "").strip()))
    db.session.commit()


def list_expenses(start=None, end=None, brigade_id=None):
    q = m.ExpenseItem.query
    if start:
        q = q.filter(m.ExpenseItem.expense_date >= _to_date(start))
    if end:
        q = q.filter(m.ExpenseItem.expense_date <= _to_date(end))
    if brigade_id:
        q = q.filter_by(brigade_id=brigade_id)
    rows = q.order_by(m.ExpenseItem.expense_date.desc(), m.ExpenseItem.id.desc()).all()
    bmap = {b.id: b.name for b in m.Brigade.query.all()}
    return [{
        "id": x.id,
        "expense_date": x.expense_date.isoformat(),
        "category": x.category or "",
        "brigade_id": x.brigade_id,
        "brigade_name": bmap.get(x.brigade_id, ""),
        "description": x.description or "",
        "amount": x.amount,
    } for x in rows]


def add_expense(expense_date, category, brigade_id, description, amount):
    db.session.add(m.ExpenseItem(
        expense_date=_to_date(expense_date), category=(category or "материалы").strip(),
        brigade_id=brigade_id, description=(description or "").strip(),
        amount=float(amount)))
    db.session.commit()


def list_payments(start=None, end=None, employee_id=None):
    q = m.Payment.query
    if start:
        q = q.filter(m.Payment.pay_date >= _to_date(start))
    if end:
        q = q.filter(m.Payment.pay_date <= _to_date(end))
    if employee_id:
        q = q.filter_by(employee_id=employee_id)
    rows = q.order_by(m.Payment.pay_date.desc(), m.Payment.id.desc()).all()
    emap = {e.id: e.full_name for e in m.Employee.query.all()}
    return [{
        "id": p.id,
        "pay_date": p.pay_date.isoformat(),
        "employee_id": p.employee_id,
        "employee_name": emap.get(p.employee_id, ""),
        "amount": p.amount,
        "note": p.notes or "",
    } for p in rows]


def add_payment(pay_date, employee_id, amount, note=""):
    """Выплата. Защита от дубля: одинаковая выплата (сотрудник, дата, сумма,
    примечание) не записывается второй раз."""
    note = (note or "").strip()
    pay_date_d = _to_date(pay_date)
    dup = m.Payment.query.filter_by(employee_id=employee_id, pay_date=pay_date_d,
                                    amount=float(amount), notes=note).first()
    if dup:
        return dup.id
    pay_type = "advance" if "аванс" in note.lower() else "other"
    p = m.Payment(pay_date=pay_date_d, employee_id=employee_id, amount=float(amount),
                  pay_type=pay_type, notes=note)
    db.session.add(p)
    db.session.commit()
    return p.id


_DELETE_MODELS = {"works": m.WorkLog, "incomes": m.IncomeItem,
                  "expenses": m.ExpenseItem, "payments": m.Payment}


def delete_record(table, record_id):
    assert table in _DELETE_MODELS
    row = db.session.get(_DELETE_MODELS[table], record_id)
    if row is not None:
        db.session.delete(row)
        db.session.commit()


def get_work(record_id):
    """Одна запись работ в том же формате строк, что list_works."""
    w = db.session.get(m.WorkLog, record_id)
    if w is None:
        return None
    bmap = {b.id: b.name for b in m.Brigade.query.all()}
    emap = {e.id: e.full_name for e in m.Employee.query.all()}
    omap = {o.id: o.name for o in m.ConstructionObject.query.all()}
    wtmap = {x.id: {"name": x.name, "unit": x.unit or "м2"}
             for x in m.WorkType.query.all()}
    return _work_dict(w, bmap, emap, omap, wtmap)


def update_work(record_id, work_date, brigade_id, employee_id, work_type_id,
                quantity, object_name="", notes=""):
    """Правка записи работ. Логика пересчёта та же, что в add_work:
    объект по имени, расценка — бригадная из object_work_items с fallback
    на work_types.default_rate. Статус записи не меняется."""
    w = db.session.get(m.WorkLog, record_id)
    if w is None:
        raise ValueError("Запись не найдена")
    wt = db.session.get(m.WorkType, work_type_id)
    if wt is None:
        raise ValueError("Вид работы не найден")
    obj = _object_by_name(object_name) or _object_by_name(NO_OBJECT_NAME)
    item = _ensure_work_item(obj, wt)
    price = item.brigade_rate or wt.default_rate or 0
    w.work_date = _to_date(work_date)
    w.object_id = obj.id
    w.work_type_id = wt.id
    w.work_item_id = item.id
    w.brigade_id = brigade_id
    w.employee_id = employee_id
    w.quantity = float(quantity)
    w.amount = round(float(quantity) * price, 2)
    w.notes = (notes or "").strip()
    db.session.commit()

def confirm_work(record_id):
    """Подтверждение записи работ. Пересчёт суммы не нужен — он уже
    сделан при внесении/правке; меняется только статус."""
    w = db.session.get(m.WorkLog, record_id)
    if w is None:
        raise ValueError("Запись не найдена")
    w.status = "confirmed"
    db.session.commit()
