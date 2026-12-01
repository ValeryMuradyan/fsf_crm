"""Справочники: бригады, сотрудники, виды работ."""
from db.database import get_connection


def list_brigades(active_only=False):
    conn = get_connection()
    sql = 'SELECT * FROM brigades'
    if active_only:
        sql += ' WHERE is_active = 1'
    rows = conn.execute(sql + ' ORDER BY name').fetchall()
    conn.close()
    return rows


def add_brigade(name, foreman=''):
    conn = get_connection()
    conn.execute('INSERT INTO brigades(name, foreman) VALUES (?, ?)', (name.strip(), foreman.strip()))
    conn.commit()
    conn.close()


def list_employees(active_only=False):
    conn = get_connection()
    sql = 'SELECT e.*, b.name AS brigade_name FROM employees e LEFT JOIN brigades b ON b.id = e.brigade_id'
    if active_only:
        sql += ' WHERE e.is_active = 1'
    rows = conn.execute(sql + ' ORDER BY e.full_name').fetchall()
    conn.close()
    return rows


def add_employee(brigade_id, full_name, position='монтажник'):
    conn = get_connection()
    conn.execute('INSERT INTO employees(brigade_id, full_name, position) VALUES (?, ?, ?)',
                 (brigade_id, full_name.strip(), position.strip()))
    conn.commit()
    conn.close()


def list_work_types(active_only=False):
    conn = get_connection()
    sql = 'SELECT * FROM work_types'
    if active_only:
        sql += ' WHERE is_active = 1'
    rows = conn.execute(sql + ' ORDER BY name').fetchall()
    conn.close()
    return rows


def add_work_type(name, unit='м2', price=0, plan=0):
    conn = get_connection()
    conn.execute('INSERT INTO work_types(name, unit, price, plan) VALUES (?, ?, ?, ?)',
                 (name.strip(), unit.strip(), float(price), float(plan)))
    conn.commit()
    conn.close()


def set_active(table, record_id, active):
    assert table in ('brigades', 'employees', 'work_types')
    conn = get_connection()
    conn.execute('UPDATE ' + table + ' SET is_active = ? WHERE id = ?', (int(active), record_id))
    conn.commit()
    conn.close()
