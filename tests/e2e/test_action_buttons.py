"""Кнопки «+ Добавить» и «Удалить» видны только при наличии прав."""

from dataclasses import dataclass

import pytest
from playwright.sync_api import Page, Route, expect

from models import Client, Deal, Task, User
from models.tasks import TaskStatus
from tests.e2e.conftest import login, unique_suffix

pytestmark = pytest.mark.e2e


@dataclass(frozen=True)
class SectionRow:
    section: str  # clients / deals / tasks
    nav_title: str
    label: str  # текст строки, по которому видно, что таблица заполнилась


@pytest.fixture
def section_rows(e2e_db, e2e_servers, make_e2e_deal) -> list[SectionRow]:
    """По записи в каждой таблице (клиент, сделка, задача), созданные в базе."""
    deal = make_e2e_deal()
    client = e2e_db.get(Client, e2e_db.get(Deal, deal.id).client_id)
    admin_id = e2e_db.query(User.id).filter(User.email == e2e_servers.admin_email).scalar()
    description = f"Buttons task {unique_suffix()}"
    e2e_db.add(
        Task(
            deal_id=deal.id, assigned_to_id=admin_id, description=description, status=TaskStatus.NEW
        )
    )
    e2e_db.commit()
    return [
        SectionRow("clients", "Клиенты", f"{client.firstname} {client.lastname}"),
        SectionRow("deals", "Сделки", deal.title),
        SectionRow("tasks", "Задачи", description),
    ]


def _check_buttons(page: Page, rows: list[SectionRow], *, can_add: bool, can_delete: bool):
    for row in rows:
        page.locator(".nav-item", has_text=row.nav_title).click()
        section = page.locator(f"#section-{row.section}")
        # Сначала дожидаемся строки: до отрисовки таблицы «кнопки нет» было бы правдой всегда.
        expect(section.locator("tbody tr", has_text=row.label)).to_be_visible()

        add = section.get_by_role("button", name="+ Добавить")
        delete = section.locator("tbody").get_by_role("button", name="Удалить")
        visible_headers = section.locator("thead th").filter(visible=True)
        if can_add:
            expect(add).to_be_visible()
        else:
            expect(add).to_be_hidden()
        if can_delete:
            expect(delete.first).to_be_visible()
            expect(visible_headers).to_have_count(4)
        else:
            expect(delete).to_have_count(0)
            # Без удаления колонки действий нет: ни заголовка, ни ячеек.
            expect(visible_headers).to_have_count(3)
            expect(section.locator("tbody tr", has_text=row.label).locator("td")).to_have_count(3)


def test_executor_sees_no_add_and_no_delete(page: Page, e2e_servers, make_e2e_user, section_rows):
    executor = make_e2e_user("executor")
    login(page, e2e_servers, executor.email, executor.password)

    _check_buttons(page, section_rows, can_add=False, can_delete=False)

    # Пустые таблицы: общая база не пустая, поэтому списки подменяются пустым ответом.
    page.route("**/clients/?*", _empty_list)
    page.route("**/deals/?*", _empty_list)
    page.route("**/tasks/?*", _empty_list)
    for row, empty_text in zip(section_rows, ["Нет клиентов", "Нет сделок", "Нет задач"]):
        page.locator(".nav-item", has_text=row.nav_title).click()
        # Без права create — без призыва «добавьте…».
        expect(page.locator(f"#{row.section}-tbody .empty-state")).to_have_text(empty_text)


def _empty_list(route: Route) -> None:
    """Пустая страница списка; заголовки CORS — как у бэкенда (фронт на другом порту)."""
    route.fulfill(
        json=[],
        headers={
            "Access-Control-Allow-Origin": route.request.headers.get("origin", "*"),
            "Access-Control-Expose-Headers": "X-Total-Count",
            "X-Total-Count": "0",
        },
    )


def test_manager_sees_add_but_no_delete(page: Page, e2e_servers, make_e2e_user, section_rows):
    manager = make_e2e_user("manager")
    login(page, e2e_servers, manager.email, manager.password)

    _check_buttons(page, section_rows, can_add=True, can_delete=False)


def test_admin_sees_add_and_delete(admin_page: Page, section_rows):
    _check_buttons(admin_page, section_rows, can_add=True, can_delete=True)


def test_executor_after_admin_logout_on_same_page(
    admin_page: Page, e2e_servers, make_e2e_user, section_rows
):
    page = admin_page
    executor = make_e2e_user("executor")
    _check_buttons(page, section_rows, can_add=True, can_delete=True)

    page.get_by_role("button", name="Выйти").click()
    expect(page.locator("#login-screen")).to_be_visible()
    login(page, e2e_servers, executor.email, executor.password, open_page=False)

    _check_buttons(page, section_rows, can_add=False, can_delete=False)
