"""Тест бизнес-логики. Запуск: python -m tests.test_logic (из папки проекта)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.database import init_db, get_connection, DB_PATH
from services import journals, payroll, reports


def check(name, cond):
    print(("PASS  " if cond else "FAIL  ") + name)
    if not cond:
        sys.exit(1)


def main():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    init_db(force=True)

    # сиды
    conn = get_connection()
    counts = {t: conn.execute(f"SELECT COUNT(*) AS c FROM {t}").fetchone()["c"]
              for t in ("users", "brigades", "employees", "work_types", "works", "incomes", "expenses", "payments")}
    conn.close()
    print("Количество записей:", counts)
    check("бригад: 2", counts["brigades"] == 2)
    check("сотрудников: 4", counts["employees"] == 4)
    check("видов работ: 10", counts["work_types"] == 10)
    check("пользователей: 3", counts["users"] == 3)

    # начисление = сумма работ
    summary = payroll.payroll_summary()
    petrov = next(r for r in summary if "Петров" in r["employee"]["full_name"])
    check("начислено Петрову = 120*450 + 120*250 = 84000", petrov["accrued"] == 84000)
    check("выплачено Петрову = 15000", petrov["paid"] == 15000)
    check("остаток Петрова = 69000", petrov["balance"] == 69000)

    # дедупликация выплат
    id1 = journals.add_payment("2026-11-20", 2, 5000, "тест")
    id2 = journals.add_payment("2026-11-20", 2, 5000, "тест")
    check("дубль выплаты не создаётся", id1 == id2)
    id3 = journals.add_payment("2026-11-21", 2, 5000, "тест")
    check("другая дата — новая выплата", id3 != id2)

    # отчёт за ноябрь 2026
    totals = reports.period_totals("2026-11-01", "2026-11-30")
    works_seed = 120*450 + 120*250 + 40*380 + 35*350 + 60*200 + 25*600
    check("сумма работ за период", totals["works"] == works_seed)
    check("приход за период = 800000", totals["incomes"] == 800000)
    check("расход за период = 252000", totals["expenses"] == 252000)
    check("долг по зарплатам = работы - выплаты", totals["wage_debt"] == totals["works"] - totals["payments"])

    # добавление работы меняет начисление
    journals.add_work("2026-11-25", 1, 2, 1, 10, "тест-объект")
    summary = payroll.payroll_summary()
    petrov = next(r for r in summary if "Петров" in r["employee"]["full_name"])
    check("после добавления работы начисление выросло на 4500", petrov["accrued"] == 84000 + 4500)

    print("\nВСЕ ТЕСТЫ ПРОЙДЕНЫ")


if __name__ == "__main__":
    main()
