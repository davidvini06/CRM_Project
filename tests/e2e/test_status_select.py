"""Смена статуса сделок и задач из списка в строке таблицы."""

from dataclasses import dataclass

import pytest
from playwright.sync_api import Page, Route, expect
from sqlalchemy import select

from models import Deal, Task, User
from models.tasks import TaskStatus
from tests.e2e.conftest import login, unique_suffix

pytestmark = pytest.mark.e2e


@dataclass(frozen=True)
class StatusRecord:
    model: type
    id: int
    section: str  # deals / tasks
    nav_title: str
    label: str  # текст строки


@pytest.fixture
def make_status_record(e2e_db, e2e_servers, make_e2e_deal):
    """Сделка или задача в статусе «new», созданная в базе."""

    def _make(kind: str) -> StatusRecord:
        deal = make_e2e_deal()
        if kind == "deal":
            return StatusRecord(Deal, deal.id, "deals", "Сделки", deal.title)
        admin_id = e2e_db.query(User.id).filter(User.email == e2e_servers.admin_email).scalar()
        task = Task(
            deal_id=deal.id,
            assigned_to_id=admin_id,
            description=f"Status task {unique_suffix()}",
            status=TaskStatus.NEW,
        )
        e2e_db.add(task)
        e2e_db.commit()
        return StatusRecord(Task, task.id, "tasks", "Задачи", task.description)

    return _make


def _status_in_db(e2e_db, record: StatusRecord) -> str:
    model = record.model
    return e2e_db.scalar(select(model.status).where(model.id == record.id)).value


def _row(page: Page, record: StatusRecord):
    page.locator(".nav-item", has_text=record.nav_title).click()
    row = page.locator(f"#{record.section}-tbody tr", has_text=record.label)
    expect(row).to_be_visible()
    return row


def _is_put_request(record: StatusRecord):
    return lambda r: r.method == "PUT" and r.url.endswith(f"/{record.section}/{record.id}")


def _is_put(record: StatusRecord):
    return lambda r: r.request.method == "PUT" and r.url.endswith(f"/{record.section}/{record.id}")


@pytest.mark.parametrize("kind", ["deal", "task"])
def test_admin_changes_status(admin_page: Page, e2e_db, make_status_record, kind):
    page = admin_page
    record = make_status_record(kind)
    row = _row(page, record)
    status = row.locator("select")
    expect(status).to_have_value("new")
    # Подписи — как у бейджа.
    expect(status.locator("option")).to_have_text(["Новая", "В работе", "Завершена"])

    # PUT задерживается: обработчик не отвечает, пока тест сам не отпустит запрос.
    held: list[Route] = []

    def hold_put(route: Route) -> None:
        if route.request.method == "PUT":
            held.append(route)
        else:
            route.continue_()

    page.route(lambda url: url.endswith(f"/{record.section}/{record.id}"), hold_put)
    # Дожидаемся, что PUT ушёл: тогда обработчик маршрута его уже держит.
    with page.expect_request(_is_put_request(record)):
        status.select_option("in_progress")

    # Запрос ещё в пути — список выключен, второго изменения не сделать.
    expect(status).to_be_disabled()
    assert len(held) == 1
    with page.expect_response(_is_put(record)) as response_info:
        held[0].continue_()
    response = response_info.value
    assert response.ok
    # PUT несёт только статус.
    assert response.request.post_data_json == {"status": "in_progress"}

    expect(status).to_have_value("in_progress")
    expect(status).to_be_enabled()
    assert _status_in_db(e2e_db, record) == "in_progress"


@pytest.mark.parametrize("kind", ["deal", "task"])
def test_failed_status_change_restores_value(admin_page: Page, e2e_db, make_status_record, kind):
    page = admin_page
    record = make_status_record(kind)

    def abort_put(route: Route) -> None:
        if route.request.method == "PUT":
            route.abort()
        else:
            route.continue_()

    page.route(lambda url: url.endswith(f"/{record.section}/{record.id}"), abort_put)
    row = _row(page, record)
    status = row.locator("select")

    status.select_option("completed")

    expect(page.locator("#toast")).to_contain_text("Сервер недоступен")
    expect(status).to_have_value("new")
    expect(status).to_be_enabled()
    assert _status_in_db(e2e_db, record) == "new"


# Исполнитель: update нет (только can_update_own на свои задачи — фронт его пока не учитывает).
def test_without_update_permission_status_is_a_badge(
    page: Page, e2e_servers, make_e2e_user, make_status_record
):
    user = make_e2e_user("executor")
    records = [make_status_record("deal"), make_status_record("task")]
    login(page, e2e_servers, user.email, user.password)

    for record in records:
        # Строка уже отрисована: «списка нет» проверяется на заполненной таблице.
        row = _row(page, record)
        expect(row.locator(".badge")).to_have_text("Новая")
        expect(row.locator("select")).to_have_count(0)


def test_manager_with_update_permission_sees_status_select(
    page: Page, e2e_servers, make_e2e_user, make_status_record
):
    manager = make_e2e_user("manager")
    records = [make_status_record("deal"), make_status_record("task")]
    login(page, e2e_servers, manager.email, manager.password)

    for record in records:
        row = _row(page, record)
        expect(row.locator("select")).to_have_value("new")
        expect(row.locator(".badge")).to_have_count(0)
