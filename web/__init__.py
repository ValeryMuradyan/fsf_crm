"""Фабрика Flask-приложения."""
import os
import secrets

from flask import Flask

from db.database import init_db
from models import db as _db
import services.audit  # F401 — регистрирует события SQLAlchemy для audit_log



# Корень проекта: папка, где лежат main.py, templates/, static/
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def fmt_money(value):
    try:
        return f"{float(value):,.2f}".replace(",", " ")
    except (TypeError, ValueError):
        return str(value)


def _load_secret_key():
    """Стабильный secret_key: из переменной окружения или из файла."""
    key = os.environ.get("SECRET_KEY")
    if key:
        return key
    key_path = os.path.join(BASE_DIR, "data", ".secret_key")
    os.makedirs(os.path.dirname(key_path), exist_ok=True)
    if os.path.exists(key_path):
        with open(key_path, "r", encoding="utf-8") as f:
            key = f.read().strip()
            if key:
                return key
    key = secrets.token_hex(32)
    with open(key_path, "w", encoding="utf-8") as f:
        f.write(key)
    return key


def create_app():
    init_db()
    app = Flask(
        __name__,
        template_folder=os.path.join(BASE_DIR, "templates"),
        static_folder=os.path.join(BASE_DIR, "static"),
    )
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(BASE_DIR, "data", "crm.db")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    _db.init_app(app)
    with app.app_context():
        _db.create_all()
    app.secret_key = _load_secret_key()
    app.jinja_env.filters["money"] = fmt_money

    from web.routes import main_bp
    app.register_blueprint(main_bp)

    from web.admin import admin_bp
    app.register_blueprint(admin_bp)
    return app
