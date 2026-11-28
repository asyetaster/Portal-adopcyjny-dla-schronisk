"""Testy runnera migracji (database.py)."""

import pytest
from sqlalchemy import text

from database import (
    apply_migrations,
    create_engine_from_url,
    init_db,
    migration_files,
    pending_migrations,
)


@pytest.fixture()
def engine(tmp_path):
    engine = create_engine_from_url(f"sqlite:///{tmp_path / 'test.db'}")
    yield engine
    engine.dispose()


def _versions(engine):
    with engine.connect() as conn:
        return [r[0] for r in conn.execute(text("SELECT version FROM schema_migrations ORDER BY version"))]


def test_init_db_applies_all_migrations_once(engine):
    expected = [p.stem for p in migration_files()]
    assert init_db(engine) == expected
    assert _versions(engine) == expected
    assert pending_migrations(engine) == []

    # Drugie uruchomienie niczego nie zmienia i nie kasuje danych.
    with engine.connect() as conn:
        conn.execute(text(
            "INSERT INTO users (email, password_hash, first_name, last_name) "
            "VALUES ('a@example.com', 'x', 'A', 'B')"
        ))
        conn.commit()
    assert init_db(engine) == []
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM users")).scalar_one() == 1


INITIAL = "0000_initial_schema"


def _run_sql_files(engine, *names):
    """Wykonuje pliki migracji bez zapisu w schema_migrations (stara baza)."""
    from database import MIGRATIONS_DIR

    raw = engine.raw_connection()
    try:
        for name in names:
            raw.driver_connection.executescript(
                (MIGRATIONS_DIR / f"{name}.sql").read_text(encoding="utf-8")
            )
    finally:
        raw.close()


def _add_user(engine):
    with engine.connect() as conn:
        conn.execute(text(
            "INSERT INTO users (email, password_hash, first_name, last_name) "
            "VALUES ('a@example.com', 'x', 'A', 'B')"
        ))
        conn.commit()


def _user_count(engine):
    with engine.connect() as conn:
        return conn.execute(text("SELECT count(*) FROM users")).scalar_one()


def test_existing_database_without_migrations_gets_upgraded(engine):
    # Baza sprzed systemu migracji: tylko dawny schema.sql, bez schema_migrations.
    _run_sql_files(engine, INITIAL)
    _add_user(engine)
    assert pending_migrations(engine) == [p.stem for p in migration_files()]

    apply_migrations(engine)
    assert pending_migrations(engine) == []
    assert _user_count(engine) == 1
    with engine.connect() as conn:
        conn.execute(text("SELECT * FROM email_change_requests")).all()
        conn.execute(text("SELECT * FROM shelter_invitations")).all()


def test_database_from_before_initial_migration_gets_upgraded(engine):
    # Produkcja sprzed migracji zerowej: tabele z dawnego schema.sql
    # i wykonana 0001, ale w schema_migrations nie ma wpisu 0000.
    _run_sql_files(engine, INITIAL, "0001_email_change_requests")
    with engine.connect() as conn:
        conn.execute(text("""
            CREATE TABLE schema_migrations (
                version    TEXT PRIMARY KEY,
                applied_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
            )
        """))
        conn.execute(text(
            "INSERT INTO schema_migrations (version) VALUES ('0001_email_change_requests')"
        ))
        conn.commit()
    _add_user(engine)

    applied = apply_migrations(engine)
    assert applied[0] == INITIAL  # wykonana jako no-op
    assert "0001_email_change_requests" not in applied
    assert pending_migrations(engine) == []
    assert _user_count(engine) == 1


def test_initial_migration_is_idempotent():
    # Patrz nagłówek 0000_initial_schema.sql: stare bazy wykonują ją na
    # istniejących tabelach, więc każdy CREATE musi mieć IF NOT EXISTS.
    import re

    from database import MIGRATIONS_DIR

    sql = (MIGRATIONS_DIR / f"{INITIAL}.sql").read_text(encoding="utf-8")
    sql = re.sub(r"--[^\n]*", "", sql)
    creates = re.findall(r"CREATE\s+(?:UNIQUE\s+)?(?:TABLE|INDEX|VIEW|TRIGGER)\s+(\S+)", sql)
    assert creates and set(creates) == {"IF"}
    # Żadnych zmian danych ani struktury poza CREATE (początek instrukcji,
    # nie np. "ON DELETE CASCADE").
    statements = [part.strip().split(None, 1)[0].upper() for part in sql.split(";") if part.strip()]
    assert set(statements) == {"CREATE"}


def test_failed_migration_is_rolled_back(engine, tmp_path):
    directory = tmp_path / "migrations"
    directory.mkdir()
    (directory / "0001_ok.sql").write_text("CREATE TABLE a (id INTEGER PRIMARY KEY);")
    (directory / "0002_broken.sql").write_text(
        "CREATE TABLE b (id INTEGER PRIMARY KEY);\nTO NIE JEST SQL;"
    )

    with pytest.raises(RuntimeError, match="0002_broken"):
        apply_migrations(engine, directory)

    with engine.connect() as conn:
        tables = {r[0] for r in conn.execute(text("SELECT name FROM sqlite_master WHERE type = 'table'"))}
    assert "a" in tables
    assert "b" not in tables  # cała migracja wycofana
    assert _versions(engine) == ["0001_ok"]
    assert pending_migrations(engine, directory) == ["0002_broken"]

    # Po poprawieniu pliku migracja wykonuje się normalnie.
    (directory / "0002_broken.sql").write_text("CREATE TABLE b (id INTEGER PRIMARY KEY);")
    assert apply_migrations(engine, directory) == ["0002_broken"]


def test_invalid_migration_name_is_rejected(engine, tmp_path):
    directory = tmp_path / "migrations"
    directory.mkdir()
    (directory / "1_Zla-Nazwa.sql").write_text("SELECT 1;")
    with pytest.raises(ValueError, match="Niepoprawna nazwa migracji"):
        apply_migrations(engine, directory)
