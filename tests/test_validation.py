"""JWT на PyJWT и валидация входных данных."""

import base64
import json
import sys
from datetime import timedelta

import pytest

from auth.token import create_access_token


def _b64(data: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()


# ── JWT ──


def test_auth_does_not_use_python_jose():
    import auth.token  # noqa: F401

    assert "jose" not in sys.modules


def test_valid_token_is_accepted(client, make_user):
    user = make_user("admin")
    token = create_access_token({"sub": str(user.id)})
    assert client.get("/clients/", headers={"Authorization": f"Bearer {token}"}).status_code == 200


def test_expired_token_is_rejected(client, make_user):
    user = make_user("admin")
    token = create_access_token({"sub": str(user.id)}, expires_delta=timedelta(minutes=-1))
    assert client.get("/clients/", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_token_with_alg_none_is_rejected(client, make_user):
    user = make_user("admin")
    token = f"{_b64({'alg': 'none', 'typ': 'JWT'})}.{_b64({'sub': str(user.id)})}."
    assert client.get("/clients/", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_token_with_tampered_payload_is_rejected(client, make_user):
    user = make_user("admin")
    header, _, signature = create_access_token({"sub": str(user.id)}).split(".")
    forged = f"{header}.{_b64({'sub': '999', 'exp': 9999999999})}.{signature}"
    assert client.get("/clients/", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_garbage_token_is_rejected(client):
    assert (
        client.get("/clients/", headers={"Authorization": "Bearer not-a-token"}).status_code == 401
    )


# ── email и пароль ──


def _register(client, **overrides):
    body = {
        "firstname": "Anna",
        "lastname": "K",
        "email": "anna@example.com",
        "password": "secret123",
        "password_confirm": "secret123",
    }
    body.update(overrides)
    return client.post("/register", json=body)


@pytest.mark.parametrize("email", ["not-an-email", "anna@", "@example.com", "anna example.com"])
def test_register_rejects_invalid_email(client, email):
    assert _register(client, email=email).status_code == 422


def test_register_rejects_short_password(client):
    assert _register(client, password="1234567", password_confirm="1234567").status_code == 422


def test_register_accepts_8_char_password(client):
    assert _register(client, password="12345678", password_confirm="12345678").status_code == 200


def test_register_accepts_72_byte_password(client):
    password = "ж" * 36  # 72 байта в UTF-8 — ровно предел bcrypt
    assert _register(client, password=password, password_confirm=password).status_code == 200


@pytest.mark.parametrize(
    "password",
    [
        "a" * 73,
        "ж" * 37,  # 37 символов, но 74 байта: предел считается в байтах, а не в символах
    ],
    ids=["73-ascii", "37-cyrillic"],
)
def test_register_rejects_password_longer_than_72_bytes(client, password):
    resp = _register(client, password=password, password_confirm=password)

    assert resp.status_code == 422
    assert "72 bytes" in resp.text


def test_create_client_rejects_invalid_email(client, make_user, auth):
    admin = make_user("admin")
    resp = client.post(
        "/clients/",
        json={"firstname": "A", "lastname": "B", "email": "nope", "phone": "+71"},
        headers=auth(admin),
    )
    assert resp.status_code == 422


# ── SECRET_KEY ──


def test_short_secret_key_is_rejected():
    from pydantic import ValidationError

    from config import Settings

    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(DATABASE_URL="sqlite://", SECRET_KEY="k" * 31)


def test_32_char_secret_key_is_accepted():
    from config import Settings

    assert Settings(DATABASE_URL="sqlite://", SECRET_KEY="k" * 32).SECRET_KEY == "k" * 32
