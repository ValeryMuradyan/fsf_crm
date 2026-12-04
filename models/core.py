"""Модели данных CRM (фаза 1а). Схема соответствует PROJECT.md, раздел 4."""
from datetime import datetime

from models import db

# --- Права и роли (Д2: роли — данные, не код) ---

role_permissions = db.Table(
    "role_permissions",
    db.Column("role_id", db.Integer, db.ForeignKey("roles.id"), primary_key=True),
    db.Column("permission_id", db.Integer, db.ForeignKey("permissions.id"), primary_key=True),
)

user_roles = db.Table(
    "user_roles",
    db.Column("user_id", db.Integer, db.ForeignKey("users.id"), primary_key=True),
    db.Column("role_id", db.Integer, db.ForeignKey("roles.id"), primary_key=True),
)


class Permission(db.Model):
    __tablename__ = "permissions"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(64), unique=True, nullable=False)  # например "works.edit"
    description = db.Column(db.String(255), default="")


class Role(db.Model):
    __tablename__ = "roles"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), unique=True, nullable=False)
    description = db.Column(db.String(255), default="")
    permissions = db.relationship("Permission", secondary=role_permissions, backref="roles")


# --- Пользователи и сотрудники ---

class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(255), nullable=False)
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id"))
    employee_id = db.Column(db.Integer, db.ForeignKey("employees.id"))
    is_active = db.Column(db.Boolean, default=True)
    role = db.relationship("Role")
    roles = db.relationship("Role", secondary=user_roles, backref="users")

    employee = db.relationship("Employee", foreign_keys=[employee_id])


class Brigade(db.Model):
    __tablename__ = "brigades"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), unique=True, nullable=False)
    foreman = db.Column(db.String(128), default="")
    is_active = db.Column(db.Boolean, default=True)
    employees = db.relationship("Employee", backref="brigade")


class Employee(db.Model):
    __tablename__ = "employees"
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(255), nullable=False)
    phone = db.Column(db.String(32), default="")
    position = db.Column(db.String(64), default="монтажник")
    brigade_id = db.Column(db.Integer, db.ForeignKey("brigades.id"))
    contract_type = db.Column(db.String(16), default="staff")  # staff | gph (Д6)
    pay_scheme = db.Column(db.String(16), default="unit")      # unit | daily | salary
    base_rate = db.Column(db.Float, default=0)  # для daily/salary; сдельные расценки — в object_work_items
    is_active = db.Column(db.Boolean, default=True)


class Contractor(db.Model):
    __tablename__ = "contractors"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    kind = db.Column(db.String(16), default="customer")      # customer | supplier | subcontractor
    person_type = db.Column(db.String(16), default="legal")  # legal | individual
    inn = db.Column(db.String(16), default="")
    phone = db.Column(db.String(32), default="")
    email = db.Column(db.String(128), default="")
    notes = db.Column(db.Text, default="")


# --- Объекты и работы ---

class ConstructionObject(db.Model):
    __tablename__ = "objects"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    address = db.Column(db.String(255), default="")
    customer_id = db.Column(db.Integer, db.ForeignKey("contractors.id"))
    contract_amount = db.Column(db.Float, default=0)
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    status = db.Column(db.String(16), default="active")  # active | paused | done
    responsible_id = db.Column(db.Integer, db.ForeignKey("employees.id"))
    notes = db.Column(db.Text, default="")
    customer = db.relationship("Contractor")


class WorkType(db.Model):
    __tablename__ = "work_types"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), unique=True, nullable=False)
    unit = db.Column(db.String(16), default="м2")  # единица по умолчанию (Д4)
    default_rate = db.Column(db.Float, default=0)  # расценка по умолчанию (наследие фазы 0; Д3)
    is_active = db.Column(db.Boolean, default=True)


class ObjectWorkItem(db.Model):
    """Вид работ в разрезе объекта: объём и две расценки (Д3, Д4)."""
    __tablename__ = "object_work_items"
    __table_args__ = (db.UniqueConstraint("object_id", "work_type_id"),)
    id = db.Column(db.Integer, primary_key=True)
    object_id = db.Column(db.Integer, db.ForeignKey("objects.id"), nullable=False)
    work_type_id = db.Column(db.Integer, db.ForeignKey("work_types.id"), nullable=False)
    unit = db.Column(db.String(16), default="м2")
    contract_volume = db.Column(db.Float, default=0)  # объём по договору
    contract_rate = db.Column(db.Float, default=0)    # расценка договора (для КС)
    brigade_rate = db.Column(db.Float, default=0)     # расценка бригады (для начислений)
    is_active = db.Column(db.Boolean, default=True)
    object = db.relationship("ConstructionObject", backref="work_items")
    work_type = db.relationship("WorkType")


class WorkLog(db.Model):
    """Выполненная работа. Начисления и КС — только по confirmed (Д5)."""
    __tablename__ = "work_logs"
    id = db.Column(db.Integer, primary_key=True)
    work_date = db.Column(db.Date, nullable=False)
    object_id = db.Column(db.Integer, db.ForeignKey("objects.id"), nullable=False)
    work_type_id = db.Column(db.Integer, db.ForeignKey("work_types.id"), nullable=False)
    work_item_id = db.Column(db.Integer, db.ForeignKey("object_work_items.id"))
    brigade_id = db.Column(db.Integer, db.ForeignKey("brigades.id"))
    employee_id = db.Column(db.Integer, db.ForeignKey("employees.id"))
    quantity = db.Column(db.Float, nullable=False)
    amount = db.Column(db.Float, default=0)
    status = db.Column(db.String(16), default="pending")  # pending | confirmed | rejected
    entered_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    confirmed_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    notes = db.Column(db.Text, default="")
    object = db.relationship("ConstructionObject")
    work_type = db.relationship("WorkType")


# --- Деньги ---

class Accrual(db.Model):
    __tablename__ = "accruals"
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey("employees.id"), nullable=False)
    object_id = db.Column(db.Integer, db.ForeignKey("objects.id"))
    period = db.Column(db.String(7), default="")               # YYYY-MM
    basis_type = db.Column(db.String(16), default="work_log")  # work_log | salary | manual
    work_log_id = db.Column(db.Integer, db.ForeignKey("work_logs.id"))
    amount = db.Column(db.Float, nullable=False)
    notes = db.Column(db.Text, default="")


class Payment(db.Model):
    __tablename__ = "payments"
    id = db.Column(db.Integer, primary_key=True)
    pay_date = db.Column(db.Date, nullable=False)
    employee_id = db.Column(db.Integer, db.ForeignKey("employees.id"), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    pay_type = db.Column(db.String(16), default="salary")  # advance | salary | bonus | on_request | other
    accrual_id = db.Column(db.Integer, db.ForeignKey("accruals.id"))
    notes = db.Column(db.Text, default="")


class IncomeItem(db.Model):
    __tablename__ = "income_items"
    id = db.Column(db.Integer, primary_key=True)
    income_date = db.Column(db.Date, nullable=False)
    object_id = db.Column(db.Integer, db.ForeignKey("objects.id"))
    contractor_id = db.Column(db.Integer, db.ForeignKey("contractors.id"))
    amount = db.Column(db.Float, nullable=False)
    vat_amount = db.Column(db.Float, default=0)  # ОСНО, НДС (Д9)
    basis = db.Column(db.String(64), default="")  # КС, счёт...
    notes = db.Column(db.Text, default="")


class ExpenseItem(db.Model):
    __tablename__ = "expense_items"
    id = db.Column(db.Integer, primary_key=True)
    expense_date = db.Column(db.Date, nullable=False)
    object_id = db.Column(db.Integer, db.ForeignKey("objects.id"))
    contractor_id = db.Column(db.Integer, db.ForeignKey("contractors.id"))
    category = db.Column(db.String(64), default="материалы")  # статьи уточняются (откр. вопрос)
    description = db.Column(db.Text, default="")
    amount = db.Column(db.Float, nullable=False)
    nomenclature_id = db.Column(db.Integer, db.ForeignKey("nomenclature.id"))
    brigade_id = db.Column(db.Integer, db.ForeignKey("brigades.id"))  # совместимость фазы 1а; в фазе 2 расход привяжется к объекту
    notes = db.Column(db.Text, default="")


# --- Склад (минимум, Д7) ---

class Nomenclature(db.Model):
    __tablename__ = "nomenclature"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    category = db.Column(db.String(16), default="material")  # material | tool | consumable | ppe | household
    unit = db.Column(db.String(16), default="шт")
    notes = db.Column(db.Text, default="")


# --- КС ---

class Act(db.Model):
    """Реестр КС: что забрано, что ожидает оплаты."""
    __tablename__ = "acts"
    id = db.Column(db.Integer, primary_key=True)
    object_id = db.Column(db.Integer, db.ForeignKey("objects.id"), nullable=False)
    act_number = db.Column(db.String(64), default="")
    act_date = db.Column(db.Date)
    amount = db.Column(db.Float, default=0)
    vat_amount = db.Column(db.Float, default=0)
    status = db.Column(db.String(16), default="draft")  # draft | signed | partial | paid
    paid_amount = db.Column(db.Float, default=0)
    notes = db.Column(db.Text, default="")


# --- Настройки, налоги, аудит ---

class Setting(db.Model):
    __tablename__ = "settings"
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(64), unique=True, nullable=False)
    value = db.Column(db.String(255), default="")
    description = db.Column(db.String(255), default="")


class TaxRule(db.Model):
    """Правила налогов/удержаний — данные, не код (Д2, Д6)."""
    __tablename__ = "tax_rules"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    contract_type = db.Column(db.String(16), default="staff")  # staff | gph
    parameter = db.Column(db.String(32), nullable=False)       # ndfl | pension | medical | social
    rate = db.Column(db.Float, default=0)
    is_active = db.Column(db.Boolean, default=True)


class AuditLog(db.Model):
    __tablename__ = "audit_log"
    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    action = db.Column(db.String(64), nullable=False)  # login | create | update | delete
    entity = db.Column(db.String(64), default="")
    entity_id = db.Column(db.Integer)
    details = db.Column(db.Text, default="")
