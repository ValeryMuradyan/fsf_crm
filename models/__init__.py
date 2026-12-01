"""SQLAlchemy: экземпляр db и все модели проекта."""
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

from models.core import (  # noqa: E402,F401
    Role, Permission, role_permissions,
    User, Employee, Brigade,
    Contractor, ConstructionObject, ObjectWorkItem,
    WorkType, WorkLog, Accrual, Payment,
    IncomeItem, ExpenseItem, Nomenclature, Act,
    Setting, TaxRule, AuditLog,
)
