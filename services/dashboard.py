"""Сводки для «Обзора» (полировка фазы 1б.2).

Суммы берём из проверенного services/reports.period_totals — единой
точки правды по цифрам (работы — только подтверждённые, Д5). Здесь
только дельты к предыдущему месяцу и производные показатели (баланс).
Все функции, принимающие дату, допускают и строку 'YYYY-MM-DD' (такой
формат возвращает _month_range в web/routes.py): приведение делает
_as_date, применённое в каждой точке входа.
"""
from datetime import date

MONTHS = ["январь", "февраль", "март", "апрель", "май", "июнь", "июль",
          "август", "сентябрь", "октябрь", "ноябрь", "декабрь"]


def _get(totals, name):
    """Читает показатель из итогов отчётов: там объект или словарь."""
    if isinstance(totals, dict):
        return totals.get(name, 0) or 0
    return getattr(totals, name, 0) or 0


def _as_date(value):
    """Принимает date или строку 'YYYY-MM-DD' — возвращает date."""
    if isinstance(value, str):
        return date.fromisoformat(value[:10])
    return value


def month_bounds(anchor):
    """(первое число месяца, первое число следующего) — дата или строка."""
    anchor = _as_date(anchor)
    start = anchor.replace(day=1)
    year, month = ((anchor.year + 1, 1) if anchor.month == 12
                   else (anchor.year, anchor.month + 1))
    return start, date(year, month, 1)


def prev_month_bounds(anchor):
    """Границы месяца, предшествующего месяцу даты anchor (дата или строка)."""
    anchor = _as_date(anchor)
    year, month = ((anchor.year - 1, 12) if anchor.month == 1
                   else (anchor.year, anchor.month - 1))
    return month_bounds(date(year, month, 1))


def _delta(cur, prev):
    if not prev:
        return None  # прошлый месяц пустой — проценты не показываем
    return round((cur - prev) / prev * 100)


def summary(totals, prev_totals, today=None):
    today = _as_date(today or date.today())
    income = _get(totals, "incomes")
    expense = _get(totals, "expenses")
    return {
        "month_name": f"{MONTHS[today.month - 1].capitalize()} {today.year}",
        "income_delta": _delta(income, _get(prev_totals, "incomes")),
        "expense_delta": _delta(expense, _get(prev_totals, "expenses")),
        "balance": income - expense,
    }
