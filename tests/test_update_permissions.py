"""Матрица прав на изменение: менеджер редактирует clients/deals/tasks,
исполнитель меняет только status своих задач."""

import pytest

from models import AccessRoleRule, Role, Task
from models.tasks import TaskStatus
from seed import PERMISSIONS, seed


@pytest.fixture
def executor(make_user):
    return make_user("executor")


@pytest.fixture
def make_task(db, sample_deal):
    def _make(assigned_to_id: int) -> Task:
        task = Task(
            deal_id=sample_deal.id,
            assigned_to_id=assigned_to_id,
            description="Позвонить клиенту",
            status=TaskStatus.NEW,
        )
        db.add(task)
        db.commit()
        db.refresh(task)
        return task

    return _make


def _task_state(db, task: Task) -> tuple:
    db.expire_all()
    fresh = db.get(Task, task.id)
    return fresh.status, fresh.description, fresh.assigned_to_id


# ── executor ──


def test_executor_changes_status_of_own_task(client, db, auth, executor, make_task):
    task = make_task(executor.id)

    resp = client.put(f"/tasks/{task.id}", json={"status": "completed"}, headers=auth(executor))

    assert resp.status_code == 200
    assert resp.json()["status"] == "completed"
    assert _task_state(db, task)[0] == TaskStatus.COMPLETED


def test_executor_cannot_change_someone_elses_task(
    client, db, auth, executor, make_user, make_task
):
    other = make_user("executor")
    task = make_task(other.id)
    before = _task_state(db, task)

    resp = client.put(f"/tasks/{task.id}", json={"status": "completed"}, headers=auth(executor))

    assert resp.status_code == 403
    assert _task_state(db, task) == before


@pytest.mark.parametrize(
    "body",
    [
        {"description": "Другое описание"},
        {"assigned_to_id": "OTHER"},
        # Вместе со status запрос отклоняется целиком — status тоже не меняется.
        {"status": "completed", "description": "Другое описание"},
        {"status": "completed", "assigned_to_id": "OTHER"},
    ],
    ids=["description", "assigned_to_id", "status+description", "status+assigned_to_id"],
)
def test_executor_can_change_only_status_of_own_task(
    client, db, auth, executor, make_user, make_task, body
):
    other = make_user("executor")
    task = make_task(executor.id)
    body = {k: (other.id if v == "OTHER" else v) for k, v in body.items()}
    before = _task_state(db, task)

    resp = client.put(f"/tasks/{task.id}", json=body, headers=auth(executor))

    assert resp.status_code == 403
    assert _task_state(db, task) == before


def test_executor_still_cannot_update_clients_and_deals(
    client, auth, executor, sample_client, sample_deal
):
    assert (
        client.put(
            f"/clients/{sample_client.id}", json={"firstname": "x"}, headers=auth(executor)
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"/deals/{sample_deal.id}", json={"title": "x"}, headers=auth(executor)
        ).status_code
        == 403
    )


def test_executor_cannot_delete_own_task(client, auth, executor, make_task):
    task = make_task(executor.id)
    assert client.delete(f"/tasks/{task.id}", headers=auth(executor)).status_code == 403


# ── manager ──


def test_manager_updates_client_deal_and_task(
    client, auth, make_user, sample_client, sample_deal, make_task
):
    manager = make_user("manager")
    # Задача назначена на другого: менеджеру «своя» не нужна, у него полный update.
    task = make_task(sample_client.assigned_to)

    resp = client.put(
        f"/clients/{sample_client.id}", json={"firstname": "Пётр"}, headers=auth(manager)
    )
    assert resp.status_code == 200
    assert resp.json()["firstname"] == "Пётр"

    resp = client.put(f"/deals/{sample_deal.id}", json={"title": "Новая"}, headers=auth(manager))
    assert resp.status_code == 200
    assert resp.json()["title"] == "Новая"

    resp = client.put(
        f"/tasks/{task.id}",
        json={"description": "Новое описание", "status": "in_progress"},
        headers=auth(manager),
    )
    assert resp.status_code == 200
    assert resp.json()["description"] == "Новое описание"
    assert resp.json()["status"] == "in_progress"


def test_manager_cannot_delete(client, auth, make_user, sample_client, sample_deal, make_task):
    manager = make_user("manager")
    task = make_task(manager.id)

    assert client.delete(f"/tasks/{task.id}", headers=auth(manager)).status_code == 403
    assert client.delete(f"/deals/{sample_deal.id}", headers=auth(manager)).status_code == 403
    assert client.delete(f"/clients/{sample_client.id}", headers=auth(manager)).status_code == 403


# ── admin ──


def test_admin_updates_any_task_field_and_deletes(client, db, auth, make_user, executor, make_task):
    admin = make_user("admin")
    task = make_task(executor.id)

    resp = client.put(
        f"/tasks/{task.id}",
        json={"description": "Админ", "assigned_to_id": admin.id, "status": "completed"},
        headers=auth(admin),
    )
    assert resp.status_code == 200
    assert _task_state(db, task) == (TaskStatus.COMPLETED, "Админ", admin.id)
    assert client.delete(f"/tasks/{task.id}", headers=auth(admin)).status_code == 200


def test_need_assignment_cannot_update_task(client, auth, make_user, executor, make_task):
    task = make_task(executor.id)
    newbie = make_user("need_assignment")
    resp = client.put(f"/tasks/{task.id}", json={"status": "completed"}, headers=auth(newbie))
    assert resp.status_code == 403


# ── seed и /permissions ──


def test_seed_updates_can_update_own_on_existing_database(db):
    executor_role = db.query(Role).filter(Role.name == "executor").one()
    rule = (
        db.query(AccessRoleRule)
        .filter(AccessRoleRule.role_id == executor_role.id, AccessRoleRule.resource == "tasks")
        .one()
    )
    # Как будто база засеяна до появления флага: значение по умолчанию false.
    rule.can_update_own = False
    db.commit()

    seed(db)

    db.refresh(rule)
    assert rule.can_update_own is True
    assert PERMISSIONS["executor"]["tasks"]["can_update_own"] is True


def test_permissions_endpoint_returns_can_update_own(client, auth, executor):
    resp = client.get("/permissions", headers=auth(executor))

    assert resp.status_code == 200
    by_resource = {p["resource"]: p for p in resp.json()}
    assert by_resource["tasks"]["can_update_own"] is True
    assert by_resource["tasks"]["can_update"] is False
    assert by_resource["clients"]["can_update_own"] is False
