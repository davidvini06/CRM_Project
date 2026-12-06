"""Миграции должны накатываться на базу, в которой уже есть данные."""

from pathlib import Path

from alembic.config import Config
from sqlalchemy import create_engine, text

import config
from alembic import command

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _alembic_config(monkeypatch, db_url):
    # env.py берёт URL из settings.DATABASE_URL — подменяем его на временную базу
    monkeypatch.setattr(config.settings, "DATABASE_URL", db_url)
    cfg = Config(str(PROJECT_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    return cfg


def test_add_updated_at_on_non_empty_tables(tmp_path, monkeypatch):
    db_url = f"sqlite:///{tmp_path / 'migrations.db'}"
    cfg = _alembic_config(monkeypatch, db_url)

    command.upgrade(cfg, "68fc124058e1")  # ревизия перед add_updated_at

    engine = create_engine(db_url)
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO roles (id, name) VALUES (1, 'admin')"))
        conn.execute(
            text(
                "INSERT INTO users "
                "(id, firstname, lastname, email, hashed_password, role_id, is_active) "
                "VALUES (1, 'Ivan', 'Ivanov', 'ivan@example.com', 'x', 1, 1)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO clients (id, firstname, lastname, email, phone, assigned_to) "
                "VALUES (1, 'Petr', 'Petrov', 'petr@example.com', '+7000', 1)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO deals (id, client_id, title, status, created_at, assigned_to) "
                "VALUES (1, 1, 'Deal', 'NEW', '2026-01-01 10:00:00', 1)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO tasks (id, deal_id, assigned_to_id, description, status, created_at) "
                "VALUES (1, 1, 1, 'Task', 'NEW', '2026-01-02 10:00:00')"
            )
        )

    command.upgrade(cfg, "head")

    with engine.connect() as conn:
        deal_updated = conn.execute(text("SELECT updated_at FROM deals WHERE id = 1")).scalar()
        task_updated = conn.execute(text("SELECT updated_at FROM tasks WHERE id = 1")).scalar()
    engine.dispose()

    # у старых строк updated_at заполняется значением created_at
    assert str(deal_updated).startswith("2026-01-01 10:00:00")
    assert str(task_updated).startswith("2026-01-02 10:00:00")


TZ_REVISION = "902ec3aaeb1c"  # timestamps_with_timezone
TZ_COLUMNS = [
    ("deals", "created_at"),
    ("deals", "updated_at"),
    ("tasks", "created_at"),
    ("tasks", "updated_at"),
]


def _insert_deal_and_task(engine):
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO roles (id, name) VALUES (1, 'admin')"))
        conn.execute(
            text(
                "INSERT INTO users "
                "(id, firstname, lastname, email, hashed_password, role_id, is_active) "
                "VALUES (1, 'Ivan', 'Ivanov', 'ivan@example.com', 'x', 1, 1)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO clients (id, firstname, lastname, email, phone, assigned_to) "
                "VALUES (1, 'Petr', 'Petrov', 'petr@example.com', '+7000', 1)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO deals "
                "(id, client_id, title, status, created_at, updated_at, assigned_to) "
                "VALUES (1, 1, 'Deal', 'NEW', '2026-01-01 10:00:00', '2026-01-01 11:00:00', 1)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO tasks "
                "(id, deal_id, assigned_to_id, description, status, created_at, updated_at) "
                "VALUES (1, 1, 1, 'Task', 'NEW', '2026-01-02 10:00:00', '2026-01-02 11:00:00')"
            )
        )


def _timestamps(engine):
    with engine.connect() as conn:
        return {
            (t, c): str(conn.execute(text(f"SELECT {c} FROM {t} WHERE id = 1")).scalar())
            for t, c in TZ_COLUMNS
        }


def test_timestamps_with_timezone_on_non_empty_tables(tmp_path, monkeypatch):
    """SQLite: таблицы пересоздаются через batch, данные переносятся без изменений."""
    db_url = f"sqlite:///{tmp_path / 'migrations.db'}"
    cfg = _alembic_config(monkeypatch, db_url)
    command.upgrade(cfg, "a708fb21c20f")  # ревизия перед timestamps_with_timezone
    engine = create_engine(db_url)
    _insert_deal_and_task(engine)
    before = _timestamps(engine)

    command.upgrade(cfg, TZ_REVISION)
    after_upgrade = _timestamps(engine)

    command.downgrade(cfg, "a708fb21c20f")
    after_downgrade = _timestamps(engine)
    engine.dispose()

    # SQLite не хранит часовой пояс — значения не сдвигаются ни туда, ни обратно
    for key, value in before.items():
        assert after_upgrade[key].startswith(value[:19]), key
        assert after_downgrade[key].startswith(value[:19]), key


def test_timestamps_with_timezone_postgres_sql(monkeypatch, capsys):
    """PostgreSQL: проверяем сгенерированный SQL (offline-режим, база не нужна)."""
    cfg = _alembic_config(monkeypatch, "postgresql+psycopg2://u:p@localhost/db")

    command.upgrade(cfg, f"a708fb21c20f:{TZ_REVISION}", sql=True)
    upgrade_sql = capsys.readouterr().out
    command.downgrade(cfg, f"{TZ_REVISION}:a708fb21c20f", sql=True)
    downgrade_sql = capsys.readouterr().out

    for table, column in TZ_COLUMNS:
        assert (
            f"ALTER TABLE {table} ALTER COLUMN {column} TYPE TIMESTAMP WITH TIME ZONE "
            f"USING {column} AT TIME ZONE 'Europe/Moscow'"
        ) in upgrade_sql
        assert (
            f"ALTER TABLE {table} ALTER COLUMN {column} TYPE TIMESTAMP WITHOUT TIME ZONE "
            f"USING {column} AT TIME ZONE 'Europe/Moscow'"
        ) in downgrade_sql
