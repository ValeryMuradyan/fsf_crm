"""Таблица user_roles: несколько ролей у пользователя (Д11, фаза 1б).

Запуск: python -m db.upgrade_user_roles
Повторный запуск безопасен: таблицу создаёт create_all, перенос role_id
в user_roles идёт только тем, у кого ещё нет ни одной роли в связке.
"""
from web import create_app
from models import db
import models.core as m


def run():
    app = create_app()
    with app.app_context():
        db.create_all()
        migrated = 0
        for u in m.User.query.all():
            if u.role_id and u.role and u.role not in u.roles:
                u.roles.append(u.role)
                migrated += 1
        db.session.commit()
        print("Перенесено пользователей:", migrated)
        for u in m.User.query.order_by(m.User.username):
            print(f"  {u.username}: {[r.name for r in u.roles]}")


if __name__ == "__main__":
    run()
