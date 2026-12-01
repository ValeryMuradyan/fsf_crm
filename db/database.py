"""Инициализация базы данных: схема + стартовые (тестовые) данные."""
import os
import sqlite3

from db.security import hash_password

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, 'data', 'finance.db')

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'employee',
    employee_id INTEGER REFERENCES employees(id)
);
CREATE TABLE IF NOT EXISTS brigades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    foreman TEXT DEFAULT '',
    is_active INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS employees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    brigade_id INTEGER REFERENCES brigades(id),
    full_name TEXT NOT NULL,
    position TEXT DEFAULT 'монтажник',
    is_active INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS work_types (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    unit TEXT DEFAULT 'м2',
    price REAL NOT NULL DEFAULT 0,
    plan REAL DEFAULT 0,
    is_active INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS works (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    work_date TEXT NOT NULL,
    brigade_id INTEGER NOT NULL REFERENCES brigades(id),
    employee_id INTEGER REFERENCES employees(id),
    work_type_id INTEGER NOT NULL REFERENCES work_types(id),
    quantity REAL NOT NULL,
    amount REAL NOT NULL DEFAULT 0,
    object_name TEXT DEFAULT '',
    notes TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS incomes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    income_date TEXT NOT NULL,
    object_name TEXT DEFAULT '',
    source TEXT DEFAULT 'заказчик',
    amount REAL NOT NULL,
    notes TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    expense_date TEXT NOT NULL,
    category TEXT DEFAULT 'материалы',
    brigade_id INTEGER REFERENCES brigades(id),
    description TEXT DEFAULT '',
    amount REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pay_date TEXT NOT NULL,
    employee_id INTEGER NOT NULL REFERENCES employees(id),
    amount REAL NOT NULL,
    note TEXT DEFAULT ''
);
"""


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    return conn


def _seed(conn):
    """Стартовые данные. Все имена вымышленные — реальные подставим перед релизом."""
    q = lambda sql, p=(): conn.execute(sql, p)

    q('INSERT INTO brigades(name, foreman) VALUES (?, ?)', ('Бригада 1', 'Кузнецов К.К.'))
    q('INSERT INTO brigades(name, foreman) VALUES (?, ?)', ('Бригада 2', 'Волков В.В.'))

    q('INSERT INTO employees(brigade_id, full_name, position) VALUES (1, ?, ?)', ('Кузнецов Кузьма Кузьмич', 'бригадир'))
    q('INSERT INTO employees(brigade_id, full_name, position) VALUES (1, ?, ?)', ('Петров Пётр Сергеевич', 'монтажник'))
    q('INSERT INTO employees(brigade_id, full_name, position) VALUES (2, ?, ?)', ('Волков Виктор Васильевич', 'бригадир'))
    q('INSERT INTO employees(brigade_id, full_name, position) VALUES (2, ?, ?)', ('Сидоров Сидор Сидорович', 'монтажник'))

    work_types = [
        ('Монтаж подсистемы', 'м2', 450, 5000),
        ('Утепление минватой 100 мм', 'м2', 250, 5000),
        ('Монтаж композитных панелей', 'м2', 380, 3000),
        ('Монтаж кассет', 'м2', 350, 3000),
        ('Монтаж витража', 'м2', 600, 800),
        ('Демонтаж старой облицовки', 'м2', 200, 2000),
        ('Грунтовка поверхности', 'м2', 60, 5000),
        ('Монтаж планок и нащельников', 'м/п', 120, 2000),
        ('Герметизация швов', 'м/п', 80, 2000),
        ('Устройство откосов подсистемы', 'м/п', 300, 500),
    ]
    for name, unit, price, plan in work_types:
        q('INSERT INTO work_types(name, unit, price, plan) VALUES (?, ?, ?, ?)',
          (name, unit, price, plan))

    works = [
        ('2026-11-05', 1, 2, 1, 120, 'ЖК Северный, корпус 1'),
        ('2026-11-06', 1, 2, 2, 120, 'ЖК Северный, корпус 1'),
        ('2026-11-08', 1, 1, 3, 40, 'ЖК Северный, корпус 1'),
        ('2026-11-10', 2, 4, 4, 35, 'БЦ Центральный'),
        ('2026-11-11', 2, 4, 6, 60, 'БЦ Центральный'),
        ('2026-11-12', 2, 3, 5, 25, 'БЦ Центральный'),
    ]
    prices = {i + 1: t[2] for i, t in enumerate(work_types)}
    for work_date, brigade_id, employee_id, wt_id, quantity, obj in works:
        q('INSERT INTO works(work_date, brigade_id, employee_id, work_type_id, quantity, amount, object_name)'
          ' VALUES (?, ?, ?, ?, ?, ?, ?)',
          (work_date, brigade_id, employee_id, wt_id, quantity, quantity * prices[wt_id], obj))

    q('INSERT INTO incomes(income_date, object_name, source, amount)'
      ' VALUES (?, ?, ?, ?)', ('2026-11-10', 'ЖК Северный, корпус 1', 'заказчик', 500000))
    q('INSERT INTO incomes(income_date, object_name, source, amount)'
      ' VALUES (?, ?, ?, ?)', ('2026-11-15', 'БЦ Центральный', 'заказчик', 300000))

    q('INSERT INTO expenses(expense_date, category, brigade_id, description, amount)'
      ' VALUES (?, ?, NULL, ?, ?)', ('2026-11-04', 'материалы', 'Композитные панели, доставка', 150000))
    q('INSERT INTO expenses(expense_date, category, brigade_id, description, amount)'
      ' VALUES (?, ?, 1, ?, ?)', ('2026-11-06', 'материалы', 'Минвата 100 мм', 80000))
    q('INSERT INTO expenses(expense_date, category, brigade_id, description, amount)'
      ' VALUES (?, ?, NULL, ?, ?)', ('2026-11-09', 'инструмент', 'Покупка шуруповёртов, 2 шт', 22000))

    q('INSERT INTO payments(pay_date, employee_id, amount, note) VALUES (?, 2, ?, ?)', ('2026-11-12', 15000, 'аванс'))
    q('INSERT INTO payments(pay_date, employee_id, amount, note) VALUES (?, 4, ?, ?)', ('2026-11-12', 12000, 'аванс'))

    for username, pwd, full_name, role, emp_id in [
        ('admin', 'admin123', 'Иванов Иван Иванович', 'admin', None),
        ('petrov', 'petrov123', 'Петров Пётр Сергеевич', 'employee', 2),
        ('sidorov', 'sidorov123', 'Сидоров Сидор Сидорович', 'employee', 4),
    ]:
        q('INSERT INTO users(username, password_hash, full_name, role, employee_id) VALUES (?, ?, ?, ?, ?)',
          (username, hash_password(pwd), full_name, role, emp_id))


def init_db(force=False):
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    fresh = force or not os.path.exists(DB_PATH)
    conn = get_connection()
    conn.executescript(SCHEMA)
    if fresh:
        _seed(conn)
    conn.commit()
    conn.close()
    return fresh
