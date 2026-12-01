"""Журналы: работы, приходы, расходы, выплаты."""
from db.database import get_connection


def list_works(start=None, end=None, brigade_id=None, employee_id=None):
    conn = get_connection()
    sql = ("SELECT w.*, wt.name AS work_name, wt.unit, b.name AS brigade_name, "
           "e.full_name AS employee_name "
           "FROM works w "
           "JOIN work_types wt ON wt.id = w.work_type_id "
           "JOIN brigades b ON b.id = w.brigade_id "
           "LEFT JOIN employees e ON e.id = w.employee_id WHERE 1=1")
    params = []
    if start:
        sql += " AND w.work_date >= ?"; params.append(start)
    if end:
        sql += " AND w.work_date <= ?"; params.append(end)
    if brigade_id:
        sql += " AND w.brigade_id = ?"; params.append(brigade_id)
    if employee_id:
        sql += " AND w.employee_id = ?"; params.append(employee_id)
    rows = conn.execute(sql + " ORDER BY w.work_date DESC, w.id DESC", params).fetchall()
    conn.close()
    return rows


def add_work(work_date, brigade_id, employee_id, work_type_id, quantity, object_name="", notes=""):
    conn = get_connection()
    price = conn.execute("SELECT price FROM work_types WHERE id = ?", (work_type_id,)).fetchone()
    if price is None:
        conn.close()
        raise ValueError("Вид работы не найден")
    amount = round(quantity * price["price"], 2)
    conn.execute(
        "INSERT INTO works(work_date, brigade_id, employee_id, work_type_id, quantity, amount, object_name, notes) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (work_date, brigade_id, employee_id, work_type_id, quantity, amount, object_name.strip(), notes.strip()))
    conn.commit()
    conn.close()


def list_incomes(start=None, end=None):
    conn = get_connection()
    sql, params = "SELECT * FROM incomes WHERE 1=1", []
    if start:
        sql += " AND income_date >= ?"; params.append(start)
    if end:
        sql += " AND income_date <= ?"; params.append(end)
    rows = conn.execute(sql + " ORDER BY income_date DESC, id DESC", params).fetchall()
    conn.close()
    return rows


def add_income(income_date, object_name, source, amount, notes=""):
    conn = get_connection()
    conn.execute("INSERT INTO incomes(income_date, object_name, source, amount, notes) VALUES (?, ?, ?, ?, ?)",
                 (income_date, object_name.strip(), source.strip(), float(amount), notes.strip()))
    conn.commit()
    conn.close()


def list_expenses(start=None, end=None, brigade_id=None):
    conn = get_connection()
    sql = ("SELECT x.*, b.name AS brigade_name FROM expenses x "
           "LEFT JOIN brigades b ON b.id = x.brigade_id WHERE 1=1")
    params = []
    if start:
        sql += " AND x.expense_date >= ?"; params.append(start)
    if end:
        sql += " AND x.expense_date <= ?"; params.append(end)
    if brigade_id:
        sql += " AND x.brigade_id = ?"; params.append(brigade_id)
    rows = conn.execute(sql + " ORDER BY x.expense_date DESC, x.id DESC", params).fetchall()
    conn.close()
    return rows


def add_expense(expense_date, category, brigade_id, description, amount):
    conn = get_connection()
    conn.execute("INSERT INTO expenses(expense_date, category, brigade_id, description, amount) "
                 "VALUES (?, ?, ?, ?, ?)",
                 (expense_date, category.strip(), brigade_id or None, description.strip(), float(amount)))
    conn.commit()
    conn.close()


def list_payments(start=None, end=None, employee_id=None):
    conn = get_connection()
    sql = ("SELECT p.*, e.full_name AS employee_name FROM payments p "
           "JOIN employees e ON e.id = p.employee_id WHERE 1=1")
    params = []
    if start:
        sql += " AND p.pay_date >= ?"; params.append(start)
    if end:
        sql += " AND p.pay_date <= ?"; params.append(end)
    if employee_id:
        sql += " AND p.employee_id = ?"; params.append(employee_id)
    rows = conn.execute(sql + " ORDER BY p.pay_date DESC, p.id DESC", params).fetchall()
    conn.close()
    return rows


def add_payment(pay_date, employee_id, amount, note=""):
    """Выплата. Защита от дубля: одинаковая выплата (сотрудник, дата, сумма,
    примечание) не записывается второй раз."""
    conn = get_connection()
    dup = conn.execute(
        "SELECT id FROM payments WHERE employee_id = ? AND pay_date = ? AND amount = ? AND note = ?",
        (employee_id, pay_date, float(amount), note.strip())).fetchone()
    if dup:
        conn.close()
        return dup["id"]
    cur = conn.execute("INSERT INTO payments(pay_date, employee_id, amount, note) VALUES (?, ?, ?, ?)",
                       (pay_date, employee_id, float(amount), note.strip()))
    conn.commit()
    conn.close()
    return cur.lastrowid


def delete_record(table, record_id):
    assert table in ("works", "incomes", "expenses", "payments")
    conn = get_connection()
    conn.execute("DELETE FROM " + table + " WHERE id = ?", (record_id,))
    conn.commit()
    conn.close()
