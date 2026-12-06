import pytest

from models import Role


def test_admin_gets_all_roles_with_ids_from_db(client, db, make_user, auth):
    # Роль не из seed: ответ должен строиться по таблице, а не по известному набору.
    db.add(Role(name="auditor"))
    db.commit()
    admin = make_user("admin")

    resp = client.get("/roles", headers=auth(admin))

    assert resp.status_code == 200
    expected = [{"id": r.id, "name": r.name} for r in db.query(Role).order_by(Role.id)]
    assert len(expected) == 5
    assert resp.json() == expected


@pytest.mark.parametrize("role", ["manager", "executor"])
def test_roles_forbidden_without_users_read(client, make_user, auth, role):
    user = make_user(role)

    assert client.get("/roles", headers=auth(user)).status_code == 403
