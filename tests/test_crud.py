"""PUT должен менять только переданные поля, а не затирать остальные None."""
from datetime import datetime, timedelta

from models import Task
from models.tasks import TaskStatus
from models.types import utc_now


def test_partial_client_update_keeps_other_fields(client, make_user, auth, sample_client):
    admin = make_user("admin")
    resp = client.put(f"/clients/{sample_client.id}", json={"firstname": "Пётр"},
                      headers=auth(admin))

    assert resp.status_code == 200
    body = resp.json()
    assert body["firstname"] == "Пётр"
    assert body["lastname"] == "Petrov"


def test_partial_deal_update_keeps_status(client, make_user, auth, sample_deal):
    admin = make_user("admin")
    resp = client.put(f"/deals/{sample_deal.id}", json={"title": "Новое название"},
                      headers=auth(admin))

    assert resp.status_code == 200
    assert resp.json()["title"] == "Новое название"
    assert resp.json()["status"] == "in_progress"


def test_deal_status_can_be_changed(client, make_user, auth, sample_deal):
    admin = make_user("admin")
    resp = client.put(f"/deals/{sample_deal.id}", json={"status": "completed"},
                      headers=auth(admin))
    assert resp.json()["status"] == "completed"
    assert resp.json()["title"] == "Поставка труб"


def test_create_deal_like_frontend_does(client, make_user, auth, sample_client):
    """Фронт не передаёт assigned_to — сделка назначается на текущего пользователя."""
    manager = make_user("manager")
    resp = client.post("/deals/", json={"title": "Новая", "client_id": sample_client.id,
                                        "status": "new"}, headers=auth(manager))

    assert resp.status_code == 200
    assert resp.json()["assigned_to"] == manager.id
    assert resp.json()["status"] == "new"


def test_create_deal_for_unknown_client_returns_404(client, make_user, auth):
    manager = make_user("manager")
    resp = client.post("/deals/", json={"title": "x", "client_id": 999, "status": "new"},
                       headers=auth(manager))
    assert resp.status_code == 404


def test_task_status_update(client, db, make_user, auth, sample_deal):
    admin = make_user("admin")
    task = Task(deal_id=sample_deal.id, assigned_to_id=admin.id,
                description="Позвонить", status=TaskStatus.NEW)
    db.add(task)
    db.commit()

    resp = client.put(f"/tasks/{task.id}", json={"status": "in_progress"}, headers=auth(admin))

    assert resp.status_code == 200
    assert resp.json()["status"] == "in_progress"
    assert resp.json()["description"] == "Позвонить"
    assert resp.json()["assigned_to_id"] == admin.id


def test_task_updated_at(client, db, make_user, auth, sample_deal):
    admin = make_user("admin")
    task = Task(deal_id=sample_deal.id, assigned_to_id=admin.id,
                description="Позвонить", status=TaskStatus.NEW)
    db.add(task)
    db.commit()

    old_updated_at = utc_now() - timedelta(days=1)
    task.updated_at = old_updated_at
    db.commit()
    resp = client.put(f"/tasks/{task.id}", json={"description": "Перезвонить"}, headers=auth(admin))

    assert resp.status_code == 200
    assert "updated_at" in resp.json()
    new_updated_at = datetime.fromisoformat(resp.json()["updated_at"])
    assert new_updated_at.tzinfo is not None, resp.json()["updated_at"]
    assert new_updated_at > old_updated_at


def test_create_task_defaults_assignee_to_current_user(client, make_user, auth, sample_deal):
    manager = make_user("manager")
    resp = client.post("/tasks/", json={"deal_id": sample_deal.id, "description": "Встреча",
                                        "status": "new"}, headers=auth(manager))
    assert resp.status_code == 200
    assert resp.json()["assigned_to_id"] == manager.id


def test_get_missing_client_returns_404(client, make_user, auth):
    admin = make_user("admin")
    assert client.get("/clients/999", headers=auth(admin)).status_code == 404


def test_explicit_null_does_not_break_update(client, make_user, auth, sample_deal):
    admin = make_user("admin")
    resp = client.put(f"/deals/{sample_deal.id}", json={"status": None, "title": None},
                      headers=auth(admin))
    assert resp.status_code == 200
    assert resp.json()["status"] == "in_progress"


def test_create_client_like_frontend_does(client, make_user, auth):
    """Тело запроса как в addClient() во frontend/crm.html."""
    admin = make_user("admin")
    resp = client.post("/clients/", json={"firstname": "Анна", "lastname": "Смирнова",
                                          "email": "anna@example.com", "phone": "+79990000000",
                                          "assigned_to": admin.id}, headers=auth(admin))

    assert resp.status_code == 200
    assert resp.json()["firstname"] == "Анна"
    assert resp.json()["lastname"] == "Смирнова"
