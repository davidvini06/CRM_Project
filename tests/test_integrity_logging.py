"""Обработчик IntegrityError пишет исходную ошибку в лог, а клиенту отдаёт только общий 409."""

import asyncio
import json
import logging

from sqlalchemy.exc import IntegrityError
from starlette.requests import Request

from main import integrity_error_handler

DB_DETAILS = 'duplicate key value violates unique constraint "clients_email_key"'


def _request() -> Request:
    return Request(
        {"type": "http", "method": "POST", "path": "/clients/", "query_string": b"", "headers": []}
    )


def test_integrity_error_is_logged_and_hidden_from_client(caplog):
    exc = IntegrityError(
        "INSERT INTO clients ...", {"email": "a@example.com"}, Exception(DB_DETAILS)
    )

    with caplog.at_level(logging.WARNING, logger="main"):
        resp = asyncio.run(integrity_error_handler(_request(), exc))

    assert resp.status_code == 409
    body = json.loads(resp.body)
    assert body == {"detail": "Conflict with existing data"}
    assert DB_DETAILS not in resp.body.decode()
    assert "a@example.com" not in resp.body.decode()

    records = [r for r in caplog.records if r.name == "main"]
    assert len(records) == 1
    record = records[0]
    assert record.levelno == logging.WARNING
    assert record.exc_info is not None
    assert record.exc_info[1] is exc
