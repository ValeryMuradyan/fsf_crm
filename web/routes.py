"""Все маршруты сайта."""
import calendar
from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from services import catalog, journals, reports
from services import payroll as payroll_service

from web.auth import (admin_required, check_login, current_user, login_required,
                      login_user_record, logout_user_record)

main_bp = Blueprint("main", __name__)


def _month_range():
    first = date.today().replace(day=1).isoformat()
    return first, date.today().isoformat()


@main_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user():
        return redirect(url_for("main.overview"))
    if request.method == "POST":
        user = check_login(request.form.get("username", "").strip(),
                           request.form.get("password", ""))
        if user:
            login_user_record(user["id"])
            return redirect(url_for("main.overview"))
        flash("Неверный логин или пароль.", "error")
    return render_template("login.html")


@main_bp.route("/logout")
def logout():
    logout_user_record()
    return redirect(url_for("main.login"))


@main_bp.route("/theme/toggle", methods=["POST"])
@login_required
def theme_toggle():
    from models import db
    import models.core as m
    user = db.session.get(m.User, current_user()["id"])
    user.theme = "light" if (user.theme or "dark") == "dark" else "dark"
    db.session.commit()
    return redirect(request.referrer or url_for("main.overview"))


@main_bp.route("/")
@login_required
def overview():
    import services.dashboard as dash
    start, end = _month_range()
    totals = reports.period_totals(start, end)
    prev_start, prev_end = dash.prev_month_bounds(start)
    prev_totals = reports.period_totals(prev_start, prev_end)
    brigades = reports.brigade_totals(start, end)
    return render_template("overview.html", user=current_user(), totals=totals,
                           summary=dash.summary(totals, prev_totals, today=start),
                           brigades=brigades, start=start, end=end)


@main_bp.route("/works", methods=["GET", "POST"])
@login_required
def works():
    user = current_user()
    can_add = user["is_admin"] or "works.add" in user["permissions"]
    if request.method == "POST" and can_add:
        journals.add_work(
            request.form["work_date"], int(request.form["brigade_id"]),
            int(request.form["employee_id"]) if request.form["employee_id"] else None,
            int(request.form["work_type_id"]), float(request.form["quantity"]),
            request.form.get("object_name", ""), request.form.get("notes", ""),
            status="confirmed" if user["is_admin"] else "pending")
        flash("Работа добавлена.", "ok")
        return redirect(url_for("main.works"))
    start = request.args.get("start")
    end = request.args.get("end")
    if can_add:
        rows = journals.list_works(start, end)
    elif user["employee_id"]:
        rows = journals.list_works(employee_id=user["employee_id"])
    else:
        rows = []
    return render_template("journal_works.html", user=user, rows=rows,
                           brigades=catalog.list_brigades(True),
                           employees=catalog.list_employees(True),
                           work_types=catalog.list_work_types(True),
                           start=start, end=end, edit_w=None)


@main_bp.route("/works/delete/<int:record_id>", methods=["POST"])
@admin_required
def works_delete(record_id):
    journals.delete_record("works", record_id)
    flash("Запись удалена.", "ok")
    return redirect(url_for("main.works"))


@main_bp.route("/works/confirm/<int:record_id>", methods=["POST"])
@admin_required
def works_confirm(record_id):
    journals.confirm_work(record_id)
    flash("Работа подтверждена.", "ok")
    return redirect(url_for("main.works"))


@main_bp.route("/works/edit/<int:record_id>", methods=["GET", "POST"])
@login_required
def works_edit(record_id):
    user = current_user()
    if not (user["is_admin"] or "works.edit" in user["permissions"]):
        flash("Недостаточно прав для редактирования.", "error")
        return redirect(url_for("main.works"))
    w = journals.get_work(record_id)
    if w is None:
        flash("Запись не найдена.", "error")
        return redirect(url_for("main.works"))
    if w["status"] == "confirmed" and not user["is_admin"]:
        flash("Подтверждённую запись правит только администратор.", "error")
        return redirect(url_for("main.works"))
    if request.method == "POST":
        journals.update_work(record_id, request.form["work_date"],
                             int(request.form["brigade_id"]),
                             int(request.form["employee_id"]) if request.form["employee_id"] else None,
                             int(request.form["work_type_id"]), float(request.form["quantity"]),
                             request.form.get("object_name", ""), request.form.get("notes", ""))
        flash("Работа обновлена.", "ok")
        return redirect(url_for("main.works"))
    start = request.args.get("start")
    end = request.args.get("end")
    rows = (journals.list_works(start, end) if user["is_admin"]
            else journals.list_works(employee_id=user["employee_id"]))
    return render_template("journal_works.html", user=user, rows=rows,
                           brigades=catalog.list_brigades(True),
                           employees=catalog.list_employees(True),
                           work_types=catalog.list_work_types(True),
                           start=start, end=end, edit_w=w)


@main_bp.route("/incomes", methods=["GET", "POST"])
@login_required
def incomes():
    user = current_user()
    if request.method == "POST" and user["role"] == "admin":
        journals.add_income(request.form["income_date"], request.form.get("object_name", ""),
                            request.form.get("source", "заказчик"),
                            request.form["amount"], request.form.get("notes", ""))
        flash("Приход добавлен.", "ok")
        return redirect(url_for("main.incomes"))
    start = request.args.get("start"); end = request.args.get("end")
    return render_template("journal_incomes.html", user=user,
                           rows=journals.list_incomes(start, end), start=start, end=end)


@main_bp.route("/incomes/delete/<int:record_id>", methods=["POST"])
@admin_required
def incomes_delete(record_id):
    journals.delete_record("incomes", record_id)
    flash("Запись удалена.", "ok")
    return redirect(url_for("main.incomes"))


@main_bp.route("/expenses", methods=["GET", "POST"])
@login_required
def expenses():
    user = current_user()
    if request.method == "POST" and user["role"] == "admin":
        journals.add_expense(request.form["expense_date"], request.form.get("category", "материалы"),
                             int(request.form["brigade_id"]) if request.form["brigade_id"] else None,
                             request.form.get("description", ""), request.form["amount"])
        flash("Расход добавлен.", "ok")
        return redirect(url_for("main.expenses"))
    start = request.args.get("start"); end = request.args.get("end")
    return render_template("journal_expenses.html", user=user,
                           rows=journals.list_expenses(start, end),
                           brigades=catalog.list_brigades(True), start=start, end=end)


@main_bp.route("/expenses/delete/<int:record_id>", methods=["POST"])
@admin_required
def expenses_delete(record_id):
    journals.delete_record("expenses", record_id)
    flash("Запись удалена.", "ok")
    return redirect(url_for("main.expenses"))


@main_bp.route("/payments", methods=["GET", "POST"])
@login_required
def payments():
    user = current_user()
    if request.method == "POST" and user["role"] == "admin":
        journals.add_payment(request.form["pay_date"], int(request.form["employee_id"]),
                             request.form["amount"], request.form.get("note", ""))
        flash("Выплата добавлена.", "ok")
        return redirect(url_for("main.payments"))
    start = request.args.get("start"); end = request.args.get("end")
    return render_template("journal_payments.html", user=user,
                           rows=journals.list_payments(start, end),
                           employees=catalog.list_employees(True), start=start, end=end)


@main_bp.route("/payments/delete/<int:record_id>", methods=["POST"])
@admin_required
def payments_delete(record_id):
    journals.delete_record("payments", record_id)
    flash("Запись удалена.", "ok")
    return redirect(url_for("main.payments"))


@main_bp.route("/payroll")
@login_required
def payroll():
    start = request.args.get("start"); end = request.args.get("end")
    return render_template("payroll.html", user=current_user(),
                           rows=payroll_service.payroll_summary(start, end), start=start, end=end)


@main_bp.route("/catalogs")
@admin_required
def catalogs():
    return render_template("catalogs.html", user=current_user(),
                           brigades=catalog.list_brigades(),
                           employees=catalog.list_employees(),
                           work_types=catalog.list_work_types())


@main_bp.route("/catalogs/brigade/add", methods=["POST"])
@admin_required
def brigade_add():
    name = request.form.get("name", "").strip()
    if name:
        catalog.add_brigade(name, request.form.get("foreman", ""))
        flash("Бригада добавлена.", "ok")
    return redirect(url_for("main.catalogs"))


@main_bp.route("/catalogs/employee/add", methods=["POST"])
@admin_required
def employee_add():
    name = request.form.get("full_name", "").strip()
    if name:
        catalog.add_employee(int(request.form["brigade_id"]), name,
                             request.form.get("position", "монтажник"))
        flash("Сотрудник добавлен.", "ok")
    return redirect(url_for("main.catalogs"))


@main_bp.route("/catalogs/work_type/add", methods=["POST"])
@admin_required
def work_type_add():
    name = request.form.get("name", "").strip()
    if name:
        catalog.add_work_type(name, request.form.get("unit", "м2"),
                              request.form.get("price", 0), request.form.get("plan", 0))
        flash("Вид работы добавлен.", "ok")
    return redirect(url_for("main.catalogs"))


@main_bp.route("/catalogs/<table>/<int:record_id>/toggle", methods=["POST"])
@admin_required
def catalog_toggle(table, record_id):
    assert table in ("brigades", "employees", "work_types")
    catalog.set_active(table, record_id, request.form.get("active") == "1")
    return redirect(url_for("main.catalogs"))


@main_bp.route("/reports")
@login_required
def reports_view():
    start = request.args.get("start"); end = request.args.get("end")
    return render_template("reports.html", user=current_user(),
                           totals=reports.period_totals(start, end),
                           by_brigade=reports.brigade_totals(start, end),
                           by_work_type=reports.work_type_totals(start, end),
                           start=start, end=end)


@main_bp.route("/cabinet")
@login_required
def cabinet():
    user = current_user()
    start = request.args.get("start"); end = request.args.get("end")
    summary = payroll_service.employee_summary(user["employee_id"], start, end) if user["employee_id"] else None
    my_works = journals.list_works(start, end, employee_id=user["employee_id"]) if user["employee_id"] else []
    my_payments = journals.list_payments(start, end, employee_id=user["employee_id"]) if user["employee_id"] else []
    return render_template("cabinet.html", user=user, summary=summary,
                           works=my_works, payments=my_payments, start=start, end=end)
