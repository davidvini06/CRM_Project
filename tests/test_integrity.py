"""Нарушения ограничений БД должны давать понятные 4xx, а не 500."""

from sqlalchemy import create_engine

from config import Settings
from models import Task
from models.tasks import TaskStatus


def _client_body(**overrides):
    body = {
        "firstname": "Anna",
        "lastname": "K",
        "email": "anna@example.com",
        "phone": "+79990000001",
    }
    body.update(overrides)
    return body


# ── драйвер PostgreSQL ──


def test_postgres_url_uses_installed_psycopg2_driver():
    settings = Settings(DATABASE_URL="postgresql://u:p@localhost:5432/crmdb", SECRET_KEY="k" * 32)

    assert settings.DATABASE_URL.startswith("postgresql+psycopg2://")
    create_engine(settings.DATABASE_URL)  # падает, если драйвер не установлен


def test_explicit_driver_in_url_is_kept():
    settings = Settings(DATABASE_URL="postgresql+psycopg://u:p@localhost/db", SECRET_KEY="k" * 32)
    assert settings.DATABASE_URL == "postgresql+psycopg://u:p@localhost/db"


# ── дубликаты ──


def test_duplicate_client_email_returns_409(client, make_user, auth, sample_client):
    admin = make_user("admin")
    resp = client.post(
        "/clients/", json=_client_body(email=sample_client.email), headers=auth(admin)
    )
    assert resp.status_code == 409


def test_duplicate_client_phone_returns_409(client, make_user, auth, sample_client):
    admin = make_user("admin")
    resp = client.post(
        "/clients/", json=_client_body(phone=sample_client.phone), headers=auth(admin)
    )
    assert resp.status_code == 409


# ── ответственный по умолчанию и несуществующий пользователь ──


def test_client_assigned_to_current_user_by_default(client, make_user, auth):
    manager = make_user("manager")
    resp = client.post("/clients/", json=_client_body(), headers=auth(manager))

    assert resp.status_code == 200
    assert resp.json()["assigned_to"] == manager.id


def test_client_with_unknown_assignee_returns_404(client, make_user, auth):
    admin = make_user("admin")
    resp = client.post("/clients/", json=_client_body(assigned_to=9999), headers=auth(admin))
    assert resp.status_code == 404


def test_update_client_with_unknown_assignee_returns_404(client, make_user, auth, sample_client):
    admin = make_user("admin")
    resp = client.put(
        f"/clients/{sample_client.id}", json={"assigned_to": 9999}, headers=auth(admin)
    )
    assert resp.status_code == 404


def test_deal_with_unknown_assignee_returns_404(client, make_user, auth, sample_client):
    admin = make_user("admin")
    resp = client.post(
        "/deals/",
        json={"title": "X", "client_id": sample_client.id, "assigned_to": 9999},
        headers=auth(admin),
    )
    assert resp.status_code == 404


def test_task_with_unknown_assignee_returns_404(client, make_user, auth, sample_deal):
    admin = make_user("admin")
    resp = client.post(
        "/tasks/",
        json={"deal_id": sample_deal.id, "description": "X", "assigned_to_id": 9999},
        headers=auth(admin),
    )
    assert resp.status_code == 404


def test_update_task_with_unknown_assignee_returns_404(client, db, make_user, auth, sample_deal):
    admin = make_user("admin")
    task = Task(
        deal_id=sample_deal.id, assigned_to_id=admin.id, description="t", status=TaskStatus.NEW
    )
    db.add(task)
    db.commit()

    resp = client.put(f"/tasks/{task.id}", json={"assigned_to_id": 9999}, headers=auth(admin))
    assert resp.status_code == 404


# ── удаление со связанными записями ──


def test_delete_client_with_deals_returns_409(client, make_user, auth, sample_deal):
    admin = make_user("admin")
    resp = client.delete(f"/clients/{sample_deal.client_id}", headers=auth(admin))

    assert resp.status_code == 409
    assert client.get(f"/clients/{sample_deal.client_id}", headers=auth(admin)).status_code == 200


def test_delete_deal_with_tasks_returns_409(client, db, make_user, auth, sample_deal):
    admin = make_user("admin")
    db.add(
        Task(
            deal_id=sample_deal.id, assigned_to_id=admin.id, description="t", status=TaskStatus.NEW
        )
    )
    db.commit()

    resp = client.delete(f"/deals/{sample_deal.id}", headers=auth(admin))

    assert resp.status_code == 409
    assert client.get(f"/deals/{sample_deal.id}", headers=auth(admin)).status_code == 200


def test_delete_client_without_deals_still_works(client, make_user, auth, sample_client):
    admin = make_user("admin")
    assert client.delete(f"/clients/{sample_client.id}", headers=auth(admin)).status_code == 200


# ── /permissions ──


def test_permissions_response_shape(client, make_user, auth):
    manager = make_user("manager")
    resp = client.get("/permissions", headers=auth(manager))

    assert resp.status_code == 200
    clients_rule = next(p for p in resp.json() if p["resource"] == "clients")
    assert clients_rule == {
        "resource": "clients",
        "can_read": True,
        "can_create": True,
        "can_update": True,
        "can_delete": False,
        "can_update_own": False,
    }
