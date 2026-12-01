"""Отчёты: сводки за период."""
from db.database import get_connection


def period_totals(start=None, end=None):
    conn = get_connection()

    def total(sql, date_col, params):
        if start:
            sql += " AND " + date_col + " >= ?"; params.append(start)
        if end:
            sql += " AND " + date_col + " <= ?"; params.append(end)
        return conn.execute(sql, params).fetchone()["s"]

    res = {
        "incomes": total("SELECT COALESCE(SUM(amount),0) AS s FROM incomes WHERE 1=1", "income_date", []),
        "expenses": total("SELECT COALESCE(SUM(amount),0) AS s FROM expenses WHERE 1=1", "expense_date", []),
        "works": total("SELECT COALESCE(SUM(amount),0) AS s FROM works WHERE 1=1", "work_date", []),
        "payments": total("SELECT COALESCE(SUM(amount),0) AS s FROM payments WHERE 1=1", "pay_date", []),
    }
    res["net_cash"] = res["incomes"] - res["expenses"]
    res["wage_debt"] = res["works"] - res["payments"]
    conn.close()
    return res


def brigade_totals(start=None, end=None):
    conn = get_connection()
    where, params = "", []
    if start:
        where += " AND w.work_date >= ?"; params.append(start)
    if end:
        where += " AND w.work_date <= ?"; params.append(end)
    rows = conn.execute(
        "SELECT b.id, b.name, COALESCE(SUM(w.amount), 0) AS works_total "
        "FROM brigades b LEFT JOIN works w ON w.brigade_id = b.id "
        "WHERE b.is_active = 1" + where + " GROUP BY b.id ORDER BY works_total DESC", params).fetchall()
    conn.close()
    return rows


def work_type_totals(start=None, end=None):
    conn = get_connection()
    where, params = "", []
    if start:
        where = " WHERE w.work_date >= ?"; params.append(start)
    if end:
        where += (" AND " if where else " WHERE ") + "w.work_date <= ?"; params.append(end)
    rows = conn.execute(
        "SELECT wt.name, wt.unit, COALESCE(SUM(w.quantity), 0) AS qty, COALESCE(SUM(w.amount), 0) AS total "
        "FROM work_types wt LEFT JOIN works w ON w.work_type_id = wt.id" + where +
        " GROUP BY wt.id HAVING qty > 0 ORDER BY total DESC", params).fetchall()
    conn.close()
    return rows
