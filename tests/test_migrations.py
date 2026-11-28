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


def test_existing_database_without_migrations_gets_upgraded(engine):
    # Baza sprzed systemu migracji: tylko schema.sql, bez schema_migrations.
    with engine.connect() as conn:
        raw = conn.connection.driver_connection
        from database import SCHEMA_PATH
        raw.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    assert pending_migrations(engine) == [p.stem for p in migration_files()]

    apply_migrations(engine)
    assert pending_migrations(engine) == []
    with engine.connect() as conn:
        conn.execute(text("SELECT * FROM email_change_requests")).all()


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
