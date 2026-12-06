def test_register_and_login(client):
    resp = client.post(
        "/register",
        json={
            "firstname": "Anna",
            "lastname": "K",
            "email": "anna@example.com",
            "password": "secret123",
            "password_confirm": "secret123",
        },
    )
    assert resp.status_code == 200
    assert "hashed_password" not in resp.json()

    resp = client.post("/login", data={"username": "anna@example.com", "password": "secret123"})
    assert resp.status_code == 200
    assert resp.json()["token_type"] == "bearer"


def test_register_password_mismatch(client):
    resp = client.post(
        "/register",
        json={
            "firstname": "Anna",
            "lastname": "K",
            "email": "anna@example.com",
            "password": "secret123",
            "password_confirm": "other",
        },
    )
    assert resp.status_code == 400
    assert resp.json()["detail"] == "Passwords do not match"


def test_login_does_not_reveal_whether_email_exists(client, make_user):
    user = make_user("manager")
    unknown = client.post("/login", data={"username": "nobody@example.com", "password": "x"})
    wrong_pass = client.post("/login", data={"username": user.email, "password": "wrong"})

    assert unknown.status_code == wrong_pass.status_code == 401
    assert unknown.json() == wrong_pass.json()


def test_deactivated_user_token_stops_working(client, db, make_user, auth):
    user = make_user("admin")
    headers = auth(user)
    assert client.get("/clients/", headers=headers).status_code == 200

    user.is_active = False
    db.commit()

    assert client.get("/clients/", headers=headers).status_code == 401


def test_request_without_token_is_rejected(client):
    assert client.get("/clients/").status_code == 401
