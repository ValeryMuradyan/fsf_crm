"""Админ-панель (фаза 1б.0): матрица прав, роли, пользователи."""
from flask import Blueprint, flash, redirect, render_template, request, url_for

import services.admin as admin_svc
from web.auth import current_user, permission_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/permissions", methods=["GET", "POST"])
@permission_required("roles.manage")
def permissions():
    if request.method == "POST":
        for r in admin_svc.list_roles():
            if r["name"] == admin_svc.ADMIN_ROLE_NAME:
                continue  # админ-колонка заблокирована: права админа не редактируем
            admin_svc.set_role_permissions(r["id"], request.form.getlist(f"perm_{r['id']}"))
        flash("Права сохранены.", "ok")
        return redirect(url_for("admin.permissions"))
    roles = admin_svc.list_roles()
    admin_role_id = next(
        (r["id"] for r in roles if r["name"] == admin_svc.ADMIN_ROLE_NAME), None)
    return render_template("admin_permissions.html", user=current_user(),
                           perms=admin_svc.list_permissions(), roles=roles,
                           admin_role_id=admin_role_id)


@admin_bp.route("/roles")
@permission_required("roles.manage")
def roles():
    return render_template("admin_roles.html", user=current_user(),
                           roles=admin_svc.list_roles())


@admin_bp.route("/roles/add", methods=["POST"])
@permission_required("roles.manage")
def roles_add():
    admin_svc.create_role(request.form.get("name", ""), request.form.get("description", ""))
    flash("Роль создана. Права настроите в матрице.", "ok")
    return redirect(url_for("admin.roles"))


@admin_bp.route("/roles/<int:role_id>/delete", methods=["POST"])
@permission_required("roles.manage")
def roles_delete(role_id):
    if admin_svc.delete_role(role_id):
        flash("Роль удалена.", "ok")
    else:
        flash("Роль не удалена: есть пользователи или это админ-роль.", "error")
    return redirect(url_for("admin.roles"))


@admin_bp.route("/users")
@permission_required("users.manage")
def users():
    return render_template("admin_users.html", user=current_user(),
                           users=admin_svc.list_users(),
                           roles=admin_svc.list_roles())


@admin_bp.route("/users/<int:user_id>/roles", methods=["POST"])
@permission_required("users.manage")
def users_roles(user_id):
    me = current_user()
    if user_id == me["id"]:
        flash("Себе роли сменить нельзя.", "error")
        return redirect(url_for("admin.users"))
    if admin_svc.set_user_roles(user_id, request.form.getlist("role_ids", type=int)):
        flash("Роли обновлены.", "ok")
    else:
        flash("Изменение не применено: это последний активный администратор.", "error")
    return redirect(url_for("admin.users"))



@admin_bp.route("/users/<int:user_id>/active", methods=["POST"])
@permission_required("users.manage")
def users_active(user_id):
    me = current_user()
    active = request.form.get("active") == "1"
    if user_id == me["id"] and not active:
        flash("Себя выключить нельзя.", "error")
    elif admin_svc.set_user_active(user_id, active):
        flash("Учётка обновлена.", "ok")
    else:
        flash("Учётку не выключаем: это последний активный администратор.", "error")
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/password", methods=["POST"])
@permission_required("users.manage")
def users_password(user_id):
    pwd = request.form.get("new_password", "")
    if len(pwd) < 6:
        flash("Пароль — минимум 6 символов.", "error")
    else:
        admin_svc.reset_password(user_id, pwd)
        flash("Пароль обновлён.", "ok")
    return redirect(url_for("admin.users"))
