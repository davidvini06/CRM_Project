"""Права доступа должны совпадать с таблицей ролей из README."""
import pytest

from models import AccessRoleRule, Role
from seed import seed


def test_executor_cannot_promote_himself_to_admin(client, db, make_user, auth):
    executor = make_user("executor")
    admin_role = db.query(Role).filter(Role.name == "admin").one()

    resp = client.patch(f"/users/{executor.id}", json={"role_id": admin_role.id},
                        headers=auth(executor))

    assert resp.status_code == 403
    db.refresh(executor)
    assert executor.role_id != admin_role.id


def test_executor_cannot_delete_client(client, make_user, auth, sample_client):
    executor = make_user("executor")
    resp = client.delete(f"/clients/{sample_client.id}", headers=auth(executor))
    assert resp.status_code == 403


def test_executor_can_read_clients(client, make_user, auth, sample_client):
    executor = make_user("executor")
    resp = client.get("/clients/", headers=auth(executor))
    assert resp.status_code == 200
    assert len(resp.json()) == 1


def test_manager_has_no_access_to_users(client, make_user, auth):
    manager = make_user("manager")
    assert client.get("/users/", headers=auth(manager)).status_code == 403


def test_manager_cannot_update_deal(client, make_user, auth, sample_deal):
    manager = make_user("manager")
    resp = client.put(f"/deals/{sample_deal.id}", json={"title": "x"}, headers=auth(manager))
    assert resp.status_code == 403


@pytest.mark.parametrize("path", ["/clients/", "/deals/", "/tasks/", "/users/"])
def test_need_assignment_sees_nothing(client, make_user, auth, path):
    newbie = make_user("need_assignment")
    assert client.get(path, headers=auth(newbie)).status_code == 403


def test_admin_can_change_role(client, db, make_user, auth):
    admin = make_user("admin")
    newbie = make_user("need_assignment")
    manager_role = db.query(Role).filter(Role.name == "manager").one()

    resp = client.patch(f"/users/{newbie.id}", json={"role_id": manager_role.id},
                        headers=auth(admin))

    assert resp.status_code == 200
    assert resp.json()["role_id"] == manager_role.id


def test_change_role_to_unknown_role_returns_404(client, make_user, auth):
    admin = make_user("admin")
    newbie = make_user("need_assignment")
    resp = client.patch(f"/users/{newbie.id}", json={"role_id": 999}, headers=auth(admin))
    assert resp.status_code == 404


def test_seed_is_idempotent(db):
    before = db.query(AccessRoleRule).count()
    seed(db)
    seed(db)
    assert db.query(AccessRoleRule).count() == before == 16
    assert db.query(Role).count() == 4
