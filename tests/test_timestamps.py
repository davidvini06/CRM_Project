"""created_at/updated_at в ответах API — с часовым поясом."""
from datetime import datetime


def test_deal_created_at_has_timezone(client, make_user, auth, sample_client):
    admin = make_user("admin")
    resp = client.post("/deals/", json={"title": "X", "client_id": sample_client.id},
                       headers=auth(admin))

    assert resp.status_code == 200
    created_at = datetime.fromisoformat(resp.json()["created_at"])
    assert created_at.tzinfo is not None, resp.json()["created_at"]
    assert created_at.utcoffset().total_seconds() == 0


def test_task_created_at_has_timezone(client, make_user, auth, sample_deal):
    admin = make_user("admin")
    resp = client.post("/tasks/", json={"deal_id": sample_deal.id, "description": "X"},
                       headers=auth(admin))

    assert resp.status_code == 200
    created_at = datetime.fromisoformat(resp.json()["created_at"])
    assert created_at.tzinfo is not None, resp.json()["created_at"]
    assert created_at.utcoffset().total_seconds() == 0
