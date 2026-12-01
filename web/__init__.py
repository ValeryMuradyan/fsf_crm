"""Фабрика Flask-приложения."""
import secrets

from flask import Flask

from db.database import init_db


def fmt_money(value):
    try:
        return f"{float(value):,.2f}".replace(",", " ")
    except (TypeError, ValueError):
        return str(value)


def create_app():
    init_db()
    app = Flask(__name__)
    app.secret_key = secrets.token_hex(16)
    app.jinja_env.filters["money"] = fmt_money

    from web.routes import main_bp
    app.register_blueprint(main_bp)
    return app
