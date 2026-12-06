"""Миграции должны накатываться на базу, в которой уже есть данные."""
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

import config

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
        conn.execute(text(
            "INSERT INTO users (id, firstname, lastname, email, hashed_password, role_id, is_active) "
            "VALUES (1, 'Ivan', 'Ivanov', 'ivan@example.com', 'x', 1, 1)"))
        conn.execute(text(
            "INSERT INTO clients (id, firstname, lastname, email, phone, assigned_to) "
            "VALUES (1, 'Petr', 'Petrov', 'petr@example.com', '+7000', 1)"))
        conn.execute(text(
            "INSERT INTO deals (id, client_id, title, status, created_at, assigned_to) "
            "VALUES (1, 1, 'Deal', 'NEW', '2026-01-01 10:00:00', 1)"))
        conn.execute(text(
            "INSERT INTO tasks (id, deal_id, assigned_to_id, description, status, created_at) "
            "VALUES (1, 1, 1, 'Task', 'NEW', '2026-01-02 10:00:00')"))

    command.upgrade(cfg, "head")

    with engine.connect() as conn:
        deal_updated = conn.execute(text("SELECT updated_at FROM deals WHERE id = 1")).scalar()
        task_updated = conn.execute(text("SELECT updated_at FROM tasks WHERE id = 1")).scalar()
    engine.dispose()

    # у старых строк updated_at заполняется значением created_at
    assert str(deal_updated).startswith("2026-01-01 10:00:00")
    assert str(task_updated).startswith("2026-01-02 10:00:00")
