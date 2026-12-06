"""Миграции должны накатываться на базу, в которой уже есть данные.

Тесты с фикстурой migration_db идут на SQLite и, если задан TEST_POSTGRES_URL,
ещё и на PostgreSQL. TEST_POSTGRES_URL — подключение с правом CREATE DATABASE
(например, postgresql://postgres:postgres@localhost:5432/postgres): каждый тест
создаёт себе отдельную пустую базу и удаляет её после себя.
"""

import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, inspect, make_url, text

import config
from alembic import command

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEST_POSTGRES_URL = os.environ.get("TEST_POSTGRES_URL")
NO_POSTGRES_REASON = "TEST_POSTGRES_URL не задан — тесты миграций на PostgreSQL пропущены"


def _psycopg2_url(url):
    # В SQLAlchemy 2.1 "postgresql://" означает psycopg (v3), а у нас стоит psycopg2.
    # settings делает ту же замену, но здесь URL подменяется в обход валидатора.
    url = make_url(url)
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg2")
    return url


@pytest.fixture
def postgres_db():
    """URL новой пустой базы PostgreSQL; после теста база удаляется."""
    if not TEST_POSTGRES_URL:
        pytest.skip(NO_POSTGRES_REASON)
    admin_url = _psycopg2_url(TEST_POSTGRES_URL)
    name = f"crm_migrations_{uuid.uuid4().hex[:12]}"
    admin = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    try:
        yield admin_url.set(database=name).render_as_string(hide_password=False)
    finally:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


@pytest.fixture(params=["sqlite", "postgresql"])
def migration_db(request, tmp_path):
    """URL пустой базы: SQLite-файл в tmp_path или отдельная база PostgreSQL."""
    if request.param == "sqlite":
        return f"sqlite:///{tmp_path / 'migrations.db'}"
    return request.getfixturevalue("postgres_db")


def _alembic_config(monkeypatch, db_url):
    # env.py берёт URL из settings.DATABASE_URL — подменяем его на временную базу
    monkeypatch.setattr(config.settings, "DATABASE_URL", db_url)
    cfg = Config(str(PROJECT_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    return cfg


def test_add_updated_at_on_non_empty_tables(migration_db, monkeypatch):
    db_url = migration_db
    cfg = _alembic_config(monkeypatch, db_url)

    command.upgrade(cfg, "68fc124058e1")  # ревизия перед add_updated_at

    engine = create_engine(db_url)
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO roles (id, name) VALUES (1, 'admin')"))
        conn.execute(
            text(
                "INSERT INTO users "
                "(id, firstname, lastname, email, hashed_password, role_id, is_active) "
                "VALUES (1, 'Ivan', 'Ivanov', 'ivan@example.com', 'x', 1, :active)"
            ),
            {"active": True},  # PostgreSQL не приводит 1 к boolean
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
        deal = conn.execute(text("SELECT created_at, updated_at FROM deals WHERE id = 1")).one()
        task = conn.execute(text("SELECT created_at, updated_at FROM tasks WHERE id = 1")).one()
    engine.dispose()

    # У старых строк updated_at заполняется значением created_at. Сравниваем колонки
    # между собой, а не со строкой: на PostgreSQL после head это timestamptz, и его
    # текстовый вид зависит от часового пояса сессии (в CI — UTC).
    assert deal.updated_at == deal.created_at
    assert task.updated_at == task.created_at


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
                "VALUES (1, 'Ivan', 'Ivanov', 'ivan@example.com', 'x', 1, :active)"
            ),
            {"active": True},  # PostgreSQL не приводит 1 к boolean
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


MOSCOW_NOON = "2026-01-01 12:00:00"  # московское время, как писало приложение до миграции


def test_timestamps_with_timezone_postgres_converts_moscow_to_utc(postgres_db, monkeypatch):
    """PostgreSQL: 12:00 по Москве -> 09:00 UTC после upgrade, обратно 12:00 после downgrade."""
    cfg = _alembic_config(monkeypatch, postgres_db)
    command.upgrade(cfg, "a708fb21c20f")  # ревизия перед timestamps_with_timezone
    engine = create_engine(postgres_db)
    _insert_deal_and_task(engine)
    with engine.begin() as conn:
        for table, column in TZ_COLUMNS:
            conn.execute(text(f"UPDATE {table} SET {column} = :ts"), {"ts": MOSCOW_NOON})

    command.upgrade(cfg, TZ_REVISION)
    with engine.connect() as conn:
        for table, column in TZ_COLUMNS:
            value = conn.execute(text(f"SELECT {column} FROM {table} WHERE id = 1")).scalar()
            # timestamptz приходит aware-датой: сравнение по абсолютному моменту,
            # от часового пояса сессии не зависит
            assert value == datetime(2026, 1, 1, 9, 0, tzinfo=timezone.utc), (table, column)

    command.downgrade(cfg, "a708fb21c20f")
    with engine.connect() as conn:
        for table, column in TZ_COLUMNS:
            value = conn.execute(text(f"SELECT {column} FROM {table} WHERE id = 1")).scalar()
            assert value == datetime(2026, 1, 1, 12, 0), (table, column)
    engine.dispose()


def test_full_downgrade_and_upgrade_again(migration_db, monkeypatch):
    """После downgrade base в базе не должно остаться ничего, что помешает upgrade head
    (на PostgreSQL — enum-типы dealstatus/taskstatus)."""
    cfg = _alembic_config(monkeypatch, migration_db)

    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


def _can_update_own(conn, rule_id: int) -> bool | None:
    """SQLite отдаёт 0/1, PostgreSQL — bool; None — значения нет (default не сработал)."""
    value = conn.execute(
        text("SELECT can_update_own FROM access_roles_rules WHERE id = :id"), {"id": rule_id}
    ).scalar()
    return None if value is None else bool(value)


def _rule_columns(engine) -> set[str]:
    return {c["name"] for c in inspect(engine).get_columns("access_roles_rules")}


def test_can_update_own_on_non_empty_table(migration_db, monkeypatch):
    """Новая NOT NULL колонка can_update_own: старые правила получают false,
    downgrade убирает колонку и не трогает данные."""
    cfg = _alembic_config(monkeypatch, migration_db)
    command.upgrade(cfg, TZ_REVISION)  # ревизия перед add_can_update_own
    engine = create_engine(migration_db)
    flags = {"r": True, "c": True, "u": False, "d": False}  # PostgreSQL не приводит 1 к boolean
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO roles (id, name) VALUES (1, 'executor')"))
        conn.execute(
            text(
                "INSERT INTO access_roles_rules "
                "(id, role_id, resource, can_read, can_create, can_update, can_delete) "
                "VALUES (1, 1, 'tasks', :r, :c, :u, :d)"
            ),
            flags,
        )

    command.upgrade(cfg, "head")
    with engine.begin() as conn:
        # Старое правило получило false (server_default).
        assert _can_update_own(conn, 1) is False
        # Новая строка без значения тоже получает false (server_default).
        conn.execute(
            text(
                "INSERT INTO access_roles_rules "
                "(id, role_id, resource, can_read, can_create, can_update, can_delete) "
                "VALUES (2, 1, 'deals', :r, :c, :u, :d)"
            ),
            flags,
        )
        assert _can_update_own(conn, 2) is False

    command.downgrade(cfg, TZ_REVISION)
    assert "can_update_own" not in _rule_columns(engine)
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT id, resource, can_read FROM access_roles_rules ORDER BY id")
        ).all()
    assert [(r.id, r.resource, bool(r.can_read)) for r in rows] == [
        (1, "tasks", True),
        (2, "deals", True),
    ]

    command.upgrade(cfg, "head")  # и снова вверх — downgrade ничего не оставил после себя
    assert "can_update_own" in _rule_columns(engine)
    engine.dispose()
