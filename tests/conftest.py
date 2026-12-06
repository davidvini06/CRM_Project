import os

# config.Settings читает переменные окружения при импорте — задаём их до импорта приложения.
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("SECRET_KEY", "test-secret-key-at-least-32-bytes-long")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models  # noqa: F401 — регистрирует модели в Base.metadata
from auth.password import hash_password
from auth.token import create_access_token
from database import Base, get_db
from main import app
from models import Client, Deal, Role, User
from models.deals import DealStatus
from seed import seed


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    # В SQLite внешние ключи по умолчанию выключены — включаем,
    # чтобы тесты вели себя как PostgreSQL.
    event.listen(engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, autoflush=False)()
    seed(session)
    yield session
    session.close()
    engine.dispose()


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def make_user(db):
    counter = {"n": 0}

    def _make(role: str, password: str = "secret123", is_active: bool = True) -> User:
        counter["n"] += 1
        role_obj = db.query(Role).filter(Role.name == role).one()
        user = User(
            firstname=f"{role}{counter['n']}",
            lastname="Test",
            email=f"{role}{counter['n']}@example.com",
            hashed_password=hash_password(password),
            role_id=role_obj.id,
            is_active=is_active,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    return _make


@pytest.fixture
def auth():
    def _auth(user: User) -> dict:
        token = create_access_token({"sub": str(user.id)})
        return {"Authorization": f"Bearer {token}"}

    return _auth


@pytest.fixture
def sample_client(db, make_user):
    owner = make_user("manager")
    c = Client(
        firstname="Ivan",
        lastname="Petrov",
        email="ivan@example.com",
        phone="+70000000000",
        assigned_to=owner.id,
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


@pytest.fixture
def sample_deal(db, sample_client):
    d = Deal(
        client_id=sample_client.id,
        title="Поставка труб",
        status=DealStatus.IN_PROGRESS,
        assigned_to=sample_client.assigned_to,
    )
    db.add(d)
    db.commit()
    db.refresh(d)
    return d
