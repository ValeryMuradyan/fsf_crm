"""Одноразовое обновление data/crm.db для фазы 1а.3.

Добавляет в новую базу колонки совместимости:
  - work_types.default_rate  — цена вида работ "по умолчанию" (наследие фазы 0);
  - expense_items.brigade_id — привязка расхода к бригаде (в фазе 2 расход
    перейдёт на привязку к объекту);
и заполняет их данными из старой data/finance.db.

Запуск: python -m db.upgrade_1a  (повторный запуск безопасен)
"""
import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEW_DB = os.path.join(BASE_DIR, "data", "crm.db")
OLD_DB = os.path.join(BASE_DIR, "data", "finance.db")


def column_exists(conn, table, column):
    cols = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
    return column in cols


def run():
    conn = sqlite3.connect(NEW_DB)
    if not column_exists(conn, "work_types", "default_rate"):
        conn.execute("ALTER TABLE work_types ADD COLUMN default_rate REAL DEFAULT 0")
        print("work_types: добавлена колонка default_rate")
    if not column_exists(conn, "expense_items", "brigade_id"):
        conn.execute("ALTER TABLE expense_items ADD COLUMN brigade_id INTEGER")
        print("expense_items: добавлена колонка brigade_id")

    if os.path.exists(OLD_DB):
        old = sqlite3.connect(OLD_DB)
        old.row_factory = sqlite3.Row
        # расценки видов работ: старая глобальная цена -> default_rate
        for row in old.execute("SELECT name, price FROM work_types"):
            conn.execute("UPDATE work_types SET default_rate = ? WHERE name = ?",
                         (row["price"], row["name"]))
        # привязка расходов к бригадам (миграция оставляла её в примечании)
        for row in old.execute("SELECT brigade_id, description, amount FROM expenses"):
            conn.execute(
                "UPDATE expense_items SET brigade_id = ? "
                "WHERE brigade_id IS NULL AND description = ? AND amount = ?",
                (row["brigade_id"], (row["description"] or "").strip(), row["amount"]))
        conn.commit()
        old.close()
        print("Данные из finance.db перенесены в новые колонки.")

    conn.commit()
    conn.close()
    print("Готово: crm.db готов к фазе 1а.3.")


if __name__ == "__main__":
    run()
