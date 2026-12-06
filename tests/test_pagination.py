"""Списки отдаются постранично: ?skip=&limit=, общее количество — в заголовке X-Total-Count.

Порядок — новые первыми (по убыванию id).
"""

import pytest

from models import Client, Deal, Task, User
from models.deals import DealStatus
from models.tasks import TaskStatus


@pytest.fixture
def five_clients(db, make_user):
    owner = make_user("manager")
    clients = [
        Client(
            firstname=f"Client{i}",
            lastname="Test",
            email=f"c{i}@example.com",
            phone=f"+7000000000{i}",
            assigned_to=owner.id,
        )
        for i in range(5)
    ]
    db.add_all(clients)
    db.commit()
    return clients


def test_clients_skip_and_limit(client, make_user, auth, five_clients):
    admin = make_user("admin")
    resp = client.get("/clients/?skip=1&limit=2", headers=auth(admin))

    assert resp.status_code == 200
    # Client4 — самый новый, skip=1 пропускает его
    assert [c["firstname"] for c in resp.json()] == ["Client3", "Client2"]
    assert resp.headers["x-total-count"] == "5"


def test_last_page_is_partial(client, make_user, auth, five_clients):
    admin = make_user("admin")
    resp = client.get("/clients/?skip=4&limit=2", headers=auth(admin))

    assert [c["firstname"] for c in resp.json()] == ["Client0"]


def test_default_limit_is_applied(client, db, make_user, auth):
    owner = make_user("manager")
    db.add_all(
        [
            Client(
                firstname=f"C{i}",
                lastname="T",
                email=f"d{i}@example.com",
                phone=f"+71{i:09d}",
                assigned_to=owner.id,
            )
            for i in range(60)
        ]
    )
    db.commit()

    resp = client.get("/clients/", headers=auth(owner))

    assert len(resp.json()) == 50
    assert resp.headers["x-total-count"] == "60"


@pytest.mark.parametrize("query", ["limit=0", "limit=101", "skip=-1"])
def test_invalid_pagination_params_rejected(client, make_user, auth, query):
    admin = make_user("admin")
    assert client.get(f"/clients/?{query}", headers=auth(admin)).status_code == 422


def test_deals_tasks_users_are_paginated(client, db, make_user, auth, sample_deal):
    admin = make_user("admin")
    db.add_all(
        [
            Deal(
                client_id=sample_deal.client_id,
                title="Вторая",
                status=DealStatus.NEW,
                assigned_to=admin.id,
            ),
            Task(
                deal_id=sample_deal.id,
                assigned_to_id=admin.id,
                description="t1",
                status=TaskStatus.NEW,
            ),
            Task(
                deal_id=sample_deal.id,
                assigned_to_id=admin.id,
                description="t2",
                status=TaskStatus.NEW,
            ),
        ]
    )
    db.commit()

    for path, total in [("/deals/", "2"), ("/tasks/", "2"), ("/users/", "2")]:
        resp = client.get(f"{path}?limit=1", headers=auth(admin))
        assert resp.status_code == 200, path
        assert len(resp.json()) == 1, path
        assert resp.headers["x-total-count"] == total, path


def _ids(resp):
    assert resp.status_code == 200, resp.text
    return [item["id"] for item in resp.json()]


def test_all_lists_return_newest_first(client, db, make_user, auth, sample_deal):
    admin = make_user("admin")
    make_user("executor")
    db.add_all(
        [
            Deal(
                client_id=sample_deal.client_id,
                title="Новее",
                status=DealStatus.NEW,
                assigned_to=admin.id,
            ),
            *[
                Task(
                    deal_id=sample_deal.id,
                    assigned_to_id=admin.id,
                    description=f"t{i}",
                    status=TaskStatus.NEW,
                )
                for i in range(3)
            ],
            Client(
                firstname="Newer",
                lastname="Client",
                email="newer@example.com",
                phone="+79990000000",
                assigned_to=admin.id,
            ),
        ]
    )
    db.commit()

    expected = {
        "/clients/": [c.id for c in db.query(Client).order_by(Client.id.desc())],
        "/deals/": [d.id for d in db.query(Deal).order_by(Deal.id.desc())],
        "/tasks/": [t.id for t in db.query(Task).order_by(Task.id.desc())],
        "/users/": [u.id for u in db.query(User).order_by(User.id.desc())],
    }
    for path, ids in expected.items():
        assert len(ids) >= 2, path  # иначе порядок не проверяется
        assert _ids(client.get(path, headers=auth(admin))) == ids, path


def test_second_page_continues_in_descending_order(client, make_user, auth, five_clients):
    admin = make_user("admin")
    first = _ids(client.get("/clients/?skip=0&limit=3", headers=auth(admin)))
    second = _ids(client.get("/clients/?skip=3&limit=3", headers=auth(admin)))

    assert first + second == sorted((c.id for c in five_clients), reverse=True)


def test_cors_exposes_total_count_header(client, make_user, auth):
    admin = make_user("admin")
    resp = client.get("/clients/", headers={**auth(admin), "Origin": "http://localhost:3000"})

    assert "x-total-count" in resp.headers["access-control-expose-headers"].lower()
