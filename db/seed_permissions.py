"""Сид прав и стартовой матрицы (фаза 1б.0). Запуск:

    python -m db.seed_permissions

Повторный запуск безопасен: существующие коды прав не дублируются,
матрица применяется только к ролям, у которых ещё не было ни одного
права (пользовательские настройки не перетираются). Права админ-роли
только пополняются, никогда не снимаются.
"""
from web import create_app
from models import db
import models.core as m

PERMS = [
    ("works.view", "Работы: просмотр"),
    ("works.add", "Работы: добавление"),
    ("works.edit", "Работы: редактирование"),
    ("works.delete", "Работы: удаление"),
    ("incomes.view", "Приход: просмотр"),
    ("incomes.add", "Приход: добавление"),
    ("incomes.edit", "Приход: редактирование"),
    ("incomes.delete", "Приход: удаление"),
    ("expenses.view", "Расход: просмотр"),
    ("expenses.add", "Расход: добавление"),
    ("expenses.edit", "Расход: редактирование"),
    ("expenses.delete", "Расход: удаление"),
    ("payments.view", "Выплаты: просмотр"),
    ("payments.add", "Выплаты: добавление"),
    ("payments.edit", "Выплаты: редактирование"),
    ("payments.delete", "Выплаты: удаление"),
    ("payroll.view", "Зарплаты: просмотр"),
    ("reports.view", "Отчёты: просмотр"),
    ("catalogs.view", "Справочники: просмотр"),
    ("catalogs.edit", "Справочники: редактирование"),
    ("objects.view", "Объекты: просмотр"),
    ("objects.edit", "Объекты: редактирование"),
    ("users.manage", "Админ-панель: пользователи"),
    ("roles.manage", "Админ-панель: роли и права"),
    ("audit.view", "Админ-панель: журнал действий"),
]

STARTER = {
    "Бухгалтер": [
        "incomes.view", "incomes.add", "incomes.edit", "incomes.delete",
        "expenses.view", "expenses.add", "expenses.edit", "expenses.delete",
        "payments.view", "payments.add", "payments.edit", "payments.delete",
        "payroll.view", "reports.view", "catalogs.view",
    ],
    "ПТО": [
        "works.view", "works.add", "works.edit", "works.delete",
        "reports.view",
    ],
}


def run():
    app = create_app()
    with app.app_context():
        perms = {}
        for code, desc in PERMS:
            p = m.Permission.query.filter_by(code=code).first()
            if not p:
                p = m.Permission(code=code, description=desc)
                db.session.add(p)
            perms[code] = p
        db.session.flush()

        all_codes = set(perms)
        admin = m.Role.query.filter_by(name="Администратор").first()
        if not admin:
            admin = m.Role(name="Администратор", description="Полный доступ")
            db.session.add(admin)
            db.session.flush()
        have = {p.code for p in admin.permissions}
        admin.permissions = [perms[c] for c in sorted(have | all_codes)]

        for role_name, codes in STARTER.items():
            role = m.Role.query.filter_by(name=role_name).first()
            if not role:
                role = m.Role(name=role_name, description="")
                db.session.add(role)
                db.session.flush()
            if not role.permissions:
                role.permissions = [perms[c] for c in codes]

        db.session.commit()

        print("Прав:", m.Permission.query.count(),
              "| ролей:", m.Role.query.count())
        for r in m.Role.query.order_by(m.Role.name):
            print(f"  {r.name}: {len(r.permissions)} прав")


if __name__ == "__main__":
    run()
