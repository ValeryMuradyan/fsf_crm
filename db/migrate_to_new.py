"""Перенос данных из старой data/finance.db в новую схему data/crm.db.

Запуск из корня проекта (с активированным venv):
    python -m db.migrate_to_new
Повторный запуск безопасен: если crm.db уже заполнен, миграция пропускается.
"""
import os
import sqlite3
from datetime import date

from flask import Flask

from models import db
import models.core as m

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD_DB = os.path.join(BASE_DIR, "data", "finance.db")
NEW_DB = os.path.join(BASE_DIR, "data", "crm.db")

ROLE_MAP = {"admin": "Администратор", "employee": "Монтажник"}
UNIT_SCHEME_POSITIONS = ("монтажник", "бригадир")


def run_migration():
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + NEW_DB
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    db.init_app(app)
    with app.app_context():
        db.create_all()
        if m.User.query.count() > 0:
            print("crm.db уже содержит данные - миграция пропущена.")
            return
        old = sqlite3.connect(OLD_DB)
        old.row_factory = sqlite3.Row
        _migrate(old)
        db.session.commit()
        old.close()
        print("Готово. Данные перенесены в", NEW_DB)


def _migrate(old):
    # Роли (Д2)
    role_by_name = {}
    for name in ["Администратор", "Монтажник", "Разнорабочий", "Прораб", "ПТО/геодезист",
                 "Бухгалтер", "Кладовщик", "Коммерческий директор", "Исполнительный директор"]:
        r = m.Role(name=name)
        db.session.add(r)
        role_by_name[name] = r
    db.session.flush()

    # Бригады
    for row in old.execute("SELECT * FROM brigades"):
        db.session.add(m.Brigade(name=row["name"], foreman=row["foreman"] or "",
                                 is_active=bool(row["is_active"])))
    db.session.flush()

    # Сотрудники: схема оплаты по должности, ставка уточнится позже
    for row in old.execute("SELECT * FROM employees"):
        scheme = "unit" if row["position"] in UNIT_SCHEME_POSITIONS else "daily"
        db.session.add(m.Employee(full_name=row["full_name"], position=row["position"],
                                  brigade_id=row["brigade_id"], pay_scheme=scheme,
                                  contract_type="staff", base_rate=0,
                                  is_active=bool(row["is_active"])))
    db.session.flush()

    # Виды работ (расценки уезжают в object_work_items по Д3)
    wt_by_id, prices, plans = {}, {}, {}
    for row in old.execute("SELECT * FROM work_types"):
        wt = m.WorkType(name=row["name"], unit=row["unit"], is_active=bool(row["is_active"]))
        db.session.add(wt)
        wt_by_id[row["id"]] = wt
        prices[row["id"]] = row["price"]
        plans[row["id"]] = row["plan"] or 0
    db.session.flush()

    default_customer = m.Contractor(name="Заказчик (не указан)", kind="customer",
                                    person_type="legal")
    db.session.add(default_customer)
    db.session.flush()

    # Объекты - создаём по мере встречи имён
    obj_by_name = {}

    def get_object(name):
        name = (name or "").strip()
        if not name:
            return None
        if name not in obj_by_name:
            o = m.ConstructionObject(name=name, customer=default_customer, status="active")
            db.session.add(o)
            db.session.flush()
            obj_by_name[name] = o
        return obj_by_name[name]

    item_cache = {}

    def ensure_item(obj, wt):
        key = (obj.id, wt.id)
        if key not in item_cache:
            it = m.ObjectWorkItem(object_id=obj.id, work_type_id=wt.id, unit=wt.unit,
                                  contract_volume=plans.get(wt.id, 0),
                                  contract_rate=prices.get(wt.id, 0),
                                  brigade_rate=prices.get(wt.id, 0))
            db.session.add(it)
            db.session.flush()
            item_cache[key] = it
        return item_cache[key]

    # Пользователи (до журналов: work_logs ссылаются на того, кто внёс)
    user_by_username = {}
    for row in old.execute("SELECT * FROM users"):
        role_name = ROLE_MAP.get(row["role"], "Монтажник")
        u = m.User(username=row["username"], password_hash=row["password_hash"],
                   full_name=row["full_name"], role_id=role_by_name[role_name].id,
                   employee_id=row["employee_id"], is_active=True)
        db.session.add(u)
        user_by_username[row["username"]] = u
    db.session.flush()
    admin = user_by_username.get("admin")

    # Журнал работ: старые записи уже приняты - статус confirmed
    for row in old.execute("SELECT * FROM works"):
        obj = get_object(row["object_name"])
        wt = wt_by_id[row["work_type_id"]]
        item = ensure_item(obj, wt) if obj else None
        db.session.add(m.WorkLog(
            work_date=date.fromisoformat(row["work_date"]),
            object_id=obj.id, work_type_id=wt.id,
            work_item_id=item.id if item else None,
            brigade_id=row["brigade_id"], employee_id=row["employee_id"],
            quantity=row["quantity"], amount=row["amount"],
            status="confirmed", entered_by_id=admin.id if admin else None,
            notes="Перенесено из старой базы"))

    # Приход
    for row in old.execute("SELECT * FROM incomes"):
        obj = get_object(row["object_name"])
        db.session.add(m.IncomeItem(
            income_date=date.fromisoformat(row["income_date"]),
            object_id=obj.id if obj else None, amount=row["amount"],
            basis=row["source"] or "", notes="Перенесено из старой базы"))

    # Расход (привязка к бригаде - в примечание, поле в новой схеме уточним)
    for row in old.execute("SELECT * FROM expenses"):
        note = f"Перенесено из старой базы; бригада id={row['brigade_id']}" if row["brigade_id"] else "Перенесено из старой базы"
        db.session.add(m.ExpenseItem(
            expense_date=date.fromisoformat(row["expense_date"]),
            category=row["category"], description=row["description"],
            amount=row["amount"], notes=note))

    # Выплаты
    for row in old.execute("SELECT * FROM payments"):
        note = (row["note"] or "").strip().lower()
        pay_type = "advance" if note == "аванс" else "other"
        db.session.add(m.Payment(pay_date=date.fromisoformat(row["pay_date"]),
                                 employee_id=row["employee_id"], amount=row["amount"],
                                 pay_type=pay_type, notes=row["note"] or ""))

    db.session.add(m.Setting(key="vat_rate", value="0.22",
                             description="НДС ООО, ОСНО (Д9)"))


if __name__ == "__main__":
    run_migration()
