"""Удаление записей: подтверждение в окне приложения, защита от двойного клика."""

import uuid
from dataclasses import dataclass

import pytest
from playwright.sync_api import Page, Route, expect
from sqlalchemy import func, select

from models import Client, Deal, Task, User
from models.tasks import TaskStatus
from tests.e2e.conftest import unique_suffix

pytestmark = pytest.mark.e2e


@dataclass(frozen=True)
class Record:
    model: type
    id: int
    section: str  # id раздела: clients / deals / tasks
    nav_title: str  # пункт меню
    label: str  # как запись видна в таблице и в окне подтверждения
    deleted_toast: str


@pytest.fixture
def make_record(e2e_db, e2e_servers, make_e2e_deal):
    """Создаёт в базе запись нужного вида, которую можно удалить."""

    def _make(kind: str) -> Record:
        suffix = unique_suffix()
        admin_id = e2e_db.query(User.id).filter(User.email == e2e_servers.admin_email).scalar()
        if kind == "client":
            # Клиент без сделок: клиента со сделками бэкенд удалить не даёт (409).
            client = Client(
                firstname="Delete",
                lastname=suffix,
                email=f"delete-{suffix}@example.com",
                phone=f"+7{uuid.uuid4().int % 10**10:010d}",
                assigned_to=admin_id,
            )
            e2e_db.add(client)
            e2e_db.commit()
            return Record(
                Client, client.id, "clients", "Клиенты", f"Delete {suffix}", "Клиент удалён"
            )
        if kind == "deal":
            deal = make_e2e_deal()
            return Record(Deal, deal.id, "deals", "Сделки", deal.title, "Сделка удалена")
        deal = make_e2e_deal()
        # Разметка в описании: в окне подтверждения она должна остаться текстом.
        task = Task(
            deal_id=deal.id,
            assigned_to_id=admin_id,
            description=f"<b>Delete task</b> {suffix}",
            status=TaskStatus.NEW,
        )
        e2e_db.add(task)
        e2e_db.commit()
        return Record(Task, task.id, "tasks", "Задачи", task.description, "Задача удалена")

    return _make


def _exists(e2e_db, record: Record) -> bool:
    model = record.model
    return e2e_db.scalar(select(func.count()).select_from(model).where(model.id == record.id)) == 1


def _row(page: Page, record: Record):
    page.locator(".nav-item", has_text=record.nav_title).click()
    row = page.locator(f"#{record.section}-tbody tr", has_text=record.label)
    expect(row).to_be_visible()
    return row


def test_cancel_keeps_client(admin_page: Page, e2e_db, make_record):
    page = admin_page
    record = make_record("client")
    row = _row(page, record)

    row.get_by_role("button", name="Удалить").click()
    modal = page.locator("#modal-confirm-delete")
    expect(modal).to_be_visible()
    modal.get_by_role("button", name="Отмена").click()

    expect(modal).to_be_hidden()
    expect(row).to_be_visible()
    assert _exists(e2e_db, record)


@pytest.mark.parametrize("kind", ["client", "deal", "task"])
def test_confirm_deletes_record(admin_page: Page, e2e_db, make_record, kind):
    page = admin_page
    record = make_record(kind)
    row = _row(page, record)

    row.get_by_role("button", name="Удалить").click()
    modal = page.locator("#modal-confirm-delete")
    expect(modal).to_be_visible()
    # Название записи показано буквально: разметка из данных не стала элементами.
    expect(modal.locator("#confirm-delete-text")).to_contain_text(record.label)
    expect(modal.locator("#confirm-delete-text b")).to_have_count(0)
    modal.get_by_role("button", name="Удалить").click()

    expect(modal).to_be_hidden()
    expect(page.locator("#toast")).to_have_text(record.deleted_toast)
    expect(row).to_have_count(0)
    assert not _exists(e2e_db, record)


def test_double_click_on_confirm_sends_one_delete(admin_page: Page, e2e_db, make_record):
    page = admin_page
    record = make_record("client")
    deletes: list[str] = []

    def count_deletes(route: Route) -> None:
        if route.request.method == "DELETE":
            deletes.append(route.request.url)
        route.continue_()

    page.route(lambda url: url.endswith(f"/clients/{record.id}"), count_deletes)
    row = _row(page, record)

    row.get_by_role("button", name="Удалить").click()
    modal = page.locator("#modal-confirm-delete")
    modal.get_by_role("button", name="Удалить").dblclick()

    expect(row).to_have_count(0)
    # Второй DELETE получил бы 404, и тост сменился бы на ошибку.
    expect(page.locator("#toast")).to_have_text(record.deleted_toast)
    # Оба клика срабатывают до ответа на первый запрос (как в тесте двойного сохранения).
    assert len(deletes) == 1, deletes
    assert not _exists(e2e_db, record)
