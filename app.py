"""Aplikacja Flask. Uruchomienie: flask --app app run

Trasy są w pakiecie routes/ (pogrupowane w podkatalogach, np. routes/user/)
i rejestrowane automatycznie.
"""

import os
import secrets
import warnings
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask
from flask_wtf.csrf import CSRFProtect

from database import create_engine_from_url, get_database_url, pending_migrations
from payments import get_gateway
from routes import register_routes

# Ustawienia z pliku .env (wzór: .env.example); zmienne środowiska mają pierwszeństwo.
# Ścieżka jawnie obok app.py: pod uWSGI (np. PythonAnywhere) load_dotenv() bez
# argumentu szuka .env w bieżącym katalogu procesu i go nie znajduje.
ENV_FILE = Path(__file__).resolve().parent / ".env"
load_dotenv(ENV_FILE)

csrf = CSRFProtect()


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY")
    app.config["DATABASE_URL"] = get_database_url()
    if config:
        app.config.update(config)

    if not app.config["SECRET_KEY"]:
        warnings.warn(
            "Brak SECRET_KEY w środowisku - używam losowego klucza "
            "(sesje i tokeny CSRF przestaną działać po restarcie).",
            stacklevel=2,
        )
        app.config["SECRET_KEY"] = secrets.token_hex(32)

    # Operator płatności (M8): zły PAYMENT_BACKEND albo brak kluczy PayU zatrzymuje start.
    get_gateway(app.config)

    csrf.init_app(app)
    # Engine tworzony raz na aplikację; połączenia otwiera @page na czas requestu.
    app.extensions["db_engine"] = create_engine_from_url(app.config["DATABASE_URL"])
    _warn_about_pending_migrations(app)

    register_routes(app)
    return app


def _warn_about_pending_migrations(app: Flask) -> None:
    # Migracji nie wykonujemy przy starcie (kilka procesów naraz), tylko
    # przypominamy: python database.py
    if app.config.get("TESTING"):
        return
    try:
        pending = pending_migrations(app.extensions["db_engine"])
    except Exception:
        app.logger.exception("Nie udało się sprawdzić migracji bazy")
        return
    if pending:
        app.logger.warning(
            "Niewykonane migracje bazy: %s. Uruchom: python database.py",
            ", ".join(pending),
        )