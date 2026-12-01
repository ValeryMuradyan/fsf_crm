"""Зарплаты: начисления по работам и выплаченные суммы."""
from db.database import get_connection


def employee_accrued(conn, employee_id, start=None, end=None):
    sql = "SELECT COALESCE(SUM(amount), 0) AS s FROM works WHERE employee_id = ?"
    params = [employee_id]
    if start:
        sql += " AND work_date >= ?"; params.append(start)
    if end:
        sql += " AND work_date <= ?"; params.append(end)
    return conn.execute(sql, params).fetchone()["s"]


def employee_paid(conn, employee_id, start=None, end=None):
    sql = "SELECT COALESCE(SUM(amount), 0) AS s FROM payments WHERE employee_id = ?"
    params = [employee_id]
    if start:
        sql += " AND pay_date >= ?"; params.append(start)
    if end:
        sql += " AND pay_date <= ?"; params.append(end)
    return conn.execute(sql, params).fetchone()["s"]


def payroll_summary(start=None, end=None):
    """По каждому сотруднику: начислено по работам, выплачено, остаток."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT e.*, b.name AS brigade_name FROM employees e "
        "LEFT JOIN brigades b ON b.id = e.brigade_id "
        "WHERE e.is_active = 1 ORDER BY e.full_name").fetchall()
    result = []
    for emp in rows:
        accrued = employee_accrued(conn, emp["id"], start, end)
        paid = employee_paid(conn, emp["id"], start, end)
        result.append({"employee": emp, "accrued": accrued, "paid": paid, "balance": accrued - paid})
    conn.close()
    return result


def employee_summary(employee_id, start=None, end=None):
    conn = get_connection()
    accrued = employee_accrued(conn, employee_id, start, end)
    paid = employee_paid(conn, employee_id, start, end)
    conn.close()
    return {"accrued": accrued, "paid": paid, "balance": accrued - paid}
