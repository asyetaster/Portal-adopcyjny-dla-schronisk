"""Tworzenie Engine SQLAlchemy, inicjalizacja bazy SQLite i migracje.

``python database.py`` tworzy bazę albo dopisuje brakujące migracje. Można go
uruchamiać wielokrotnie, także na bazie produkcyjnej - nie kasuje danych.

- ``schema.sql`` to stan bazy sprzed wprowadzenia migracji (same
  ``CREATE ... IF NOT EXISTS``). Nie zmieniamy go już.
- Każda zmiana struktury to nowy plik ``migrations/NNNN_opis.sql``
  (kolejny numer, małe litery, cyfry i ``_``). Plik wykonuje się raz,
  w jednej transakcji, a jego nazwa trafia do tabeli ``schema_migrations``.
  Wykonanego pliku nie edytujemy - poprawkę dodajemy jako kolejną migrację.
- Plik migracji nie może zawierać ``BEGIN``/``COMMIT`` (transakcję otwiera runner).
"""

import os
import re
import sqlite3
from pathlib import Path

from sqlalchemy import Engine, create_engine, event

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DATABASE_URL = f"sqlite:///{BASE_DIR / 'app.db'}"
SCHEMA_PATH = BASE_DIR / "schema.sql"
MIGRATIONS_DIR = BASE_DIR / "migrations"

# Nazwa pliku trafia do skryptu SQL jako tekst, więc dopuszczamy tylko
# bezpieczne znaki.
MIGRATION_FILE_PATTERN = re.compile(r"\d{4}_[a-z0-9_]+\.sql")


def get_database_url() -> str:
    return os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)


def create_engine_from_url(url: str | None = None) -> Engine:
    """Tworzy Engine. Wywoływane raz na aplikację/proces."""
    engine = create_engine(url or get_database_url(), pool_pre_ping=True)
    if engine.dialect.name == "sqlite":
        _fix_sqlite_transactions(engine)
    return engine


def _fix_sqlite_transactions(engine: Engine) -> None:
    # Sterownik sqlite3 sam decyduje, kiedy wysłać BEGIN (dopiero przed DML).
    # Wyłączamy to i wysyłamy BEGIN sami, żeby transakcje SQLAlchemy
    # (commit/rollback) działały przewidywalnie. Przepis z dokumentacji SQLAlchemy.
    @event.listens_for(engine, "connect")
    def _on_connect(dbapi_connection, connection_record):
        dbapi_connection.isolation_level = None
        # SQLite domyślnie ignoruje klucze obce; włączamy je dla każdego połączenia.
        dbapi_connection.execute("PRAGMA foreign_keys = ON")

    @event.listens_for(engine, "begin")
    def _on_begin(connection):
        # Command otwiera transakcję jako BEGIN IMMEDIATE (blokada zapisu od razu),
        # żeby dwa równoległe commandy nie czytały tego samego stanu (np. M7).
        # pop(): connection.info żyje razem z połączeniem w puli, więc flaga
        # musi działać tylko na jedną transakcję.
        immediate = connection.info.pop("begin_immediate", False)
        connection.exec_driver_sql("BEGIN IMMEDIATE" if immediate else "BEGIN")


def init_db(engine: Engine) -> list[str]:
    """Wykonuje schema.sql, a potem brakujące migracje. Zwraca wykonane migracje."""
    script = SCHEMA_PATH.read_text(encoding="utf-8")
    raw = engine.raw_connection()
    try:
        raw.driver_connection.executescript(script)
    finally:
        raw.close()
    return apply_migrations(engine)


def migration_files(directory: Path | None = None) -> list[Path]:
    """Pliki migracji w kolejności wykonywania (po numerze)."""
    directory = directory or MIGRATIONS_DIR
    if not directory.is_dir():
        return []
    files = []
    for path in sorted(directory.glob("*.sql")):
        if not MIGRATION_FILE_PATTERN.fullmatch(path.name):
            raise ValueError(
                f"Niepoprawna nazwa migracji {path.name!r} "
                f"(oczekiwano NNNN_opis.sql, małe litery, cyfry i _)"
            )
        files.append(path)
    return files


def apply_migrations(engine: Engine, directory: Path | None = None) -> list[str]:
    """Wykonuje migracje, których nie ma w ``schema_migrations``.

    Każda migracja to osobna transakcja ``BEGIN IMMEDIATE`` razem z wpisem do
    ``schema_migrations``: błąd w pliku wycofuje go w całości, a baza zostaje
    na poprzedniej migracji.
    """
    applied_now = []
    raw = engine.raw_connection()
    try:
        connection = raw.driver_connection
        connection.execute("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version    TEXT PRIMARY KEY,
                applied_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
            )
        """)
        for path in migration_files(directory):
            version = path.stem
            if _is_applied(connection, version):
                continue
            body = path.read_text(encoding="utf-8")
            # executescript() nie przyjmuje parametrów, a sam wysyła COMMIT
            # przed skryptem - dlatego BEGIN/COMMIT są częścią skryptu.
            script = (
                "BEGIN IMMEDIATE;\n"
                f"{body}\n;\n"
                f"INSERT INTO schema_migrations (version) VALUES ('{version}');\n"
                "COMMIT;\n"
            )
            try:
                connection.executescript(script)
            except sqlite3.Error as exc:
                if connection.in_transaction:
                    connection.execute("ROLLBACK")
                # Równoległy proces mógł wykonać tę migrację przed nami.
                if _is_applied(connection, version):
                    continue
                raise RuntimeError(f"Migracja {path.name} nie powiodła się: {exc}") from exc
            applied_now.append(version)
    finally:
        raw.close()
    return applied_now


def pending_migrations(engine: Engine, directory: Path | None = None) -> list[str]:
    """Migracje, które jeszcze nie zostały wykonane na tej bazie."""
    raw = engine.raw_connection()
    try:
        connection = raw.driver_connection
        exists = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'schema_migrations'"
        ).fetchone()
        return [
            path.stem
            for path in migration_files(directory)
            if not exists or not _is_applied(connection, path.stem)
        ]
    finally:
        raw.close()


def _is_applied(connection, version: str) -> bool:
    return connection.execute(
        "SELECT 1 FROM schema_migrations WHERE version = ?", (version,)
    ).fetchone() is not None


if __name__ == "__main__":
    engine = create_engine_from_url()
    applied = init_db(engine)
    for version in applied:
        print(f"Wykonano migrację: {version}")
    if not applied:
        print("Brak nowych migracji.")
    print(f"Baza gotowa: {engine.url}")