"""GET /me — данные владельца токена."""

import pytest


@pytest.mark.parametrize("role", ["admin", "executor"])
def test_me_returns_token_owner(client, auth, make_user, role):
    me = make_user(role)
    make_user("manager")  # другой пользователь в базе — в ответ попасть не должен

    resp = client.get("/me", headers=auth(me))

    assert resp.status_code == 200
    assert resp.json() == {
        "id": me.id,
        "firstname": me.firstname,
        "lastname": me.lastname,
        "email": me.email,
        "role": role,
    }


def test_me_has_no_password_hash(client, auth, make_user):
    resp = client.get("/me", headers=auth(make_user("executor")))
    assert resp.status_code == 200
    assert "hashed_password" not in resp.json()
    assert "password" not in resp.text


def test_me_requires_token(client):
    assert client.get("/me").status_code == 401


def test_me_rejects_deactivated_user(client, auth, make_user):
    user = make_user("executor", is_active=False)
    assert client.get("/me", headers=auth(user)).status_code == 401
