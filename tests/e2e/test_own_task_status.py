"""Исполнитель меняет статус своих задач (can_update_own), чужих — нет."""

import pytest
from playwright.sync_api import Page, expect
from sqlalchemy import select

from models import Task, User
from models.tasks import TaskStatus
from tests.e2e.conftest import login, unique_suffix

pytestmark = pytest.mark.e2e


@pytest.fixture
def own_and_foreign_tasks(e2e_db, e2e_servers, make_e2e_deal, make_e2e_user):
    """Исполнитель, его задача и задача админа — созданы в базе."""
    executor = make_e2e_user("executor")
    admin_id = e2e_db.scalar(select(User.id).where(User.email == e2e_servers.admin_email))
    deal = make_e2e_deal()
    suffix = unique_suffix()
    own = Task(
        deal_id=deal.id,
        assigned_to_id=executor.id,
        description=f"Own task {suffix}",
        status=TaskStatus.NEW,
    )
    foreign = Task(
        deal_id=deal.id,
        assigned_to_id=admin_id,
        description=f"Foreign task {suffix}",
        status=TaskStatus.NEW,
    )
    e2e_db.add_all([own, foreign])
    e2e_db.commit()
    return executor, own, foreign


def _task_rows(page: Page, own: Task, foreign: Task):
    page.locator(".nav-item", has_text="Задачи").click()
    own_row = page.locator("#tasks-tbody tr", has_text=own.description)
    foreign_row = page.locator("#tasks-tbody tr", has_text=foreign.description)
    # Обе строки отрисованы: «списка нет» проверяется на заполненной таблице.
    expect(own_row).to_be_visible()
    expect(foreign_row).to_be_visible()
    return own_row, foreign_row


def _check_only_own_has_select(own_row, foreign_row) -> None:
    expect(own_row.locator("select")).to_have_value("new")
    expect(foreign_row.locator(".badge")).to_have_text("Новая")
    expect(foreign_row.locator("select")).to_have_count(0)


def _status_in_db(e2e_db, task: Task) -> str:
    return e2e_db.scalar(select(Task.status).where(Task.id == task.id)).value


def test_executor_changes_status_of_own_task(
    page: Page, e2e_servers, e2e_db, own_and_foreign_tasks
):
    executor, own, foreign = own_and_foreign_tasks
    login(page, e2e_servers, executor.email, executor.password)
    own_row, foreign_row = _task_rows(page, own, foreign)
    _check_only_own_has_select(own_row, foreign_row)

    status = own_row.locator("select")
    with page.expect_response(
        lambda r: r.request.method == "PUT" and r.url.endswith(f"/tasks/{own.id}")
    ) as response_info:
        status.select_option(label="Завершена")
    assert response_info.value.ok

    expect(status).to_have_value("completed")
    expect(status).to_be_enabled()
    assert _status_in_db(e2e_db, own) == "completed"
    assert _status_in_db(e2e_db, foreign) == "new"


def test_executor_after_admin_logout_on_same_page(
    admin_page: Page, e2e_servers, own_and_foreign_tasks
):
    page = admin_page
    executor, own, foreign = own_and_foreign_tasks
    # Админ (полный update) видит список у обеих задач.
    own_row, foreign_row = _task_rows(page, own, foreign)
    expect(own_row.locator("select")).to_have_count(1)
    expect(foreign_row.locator("select")).to_have_count(1)

    page.get_by_role("button", name="Выйти").click()
    expect(page.locator("#login-screen")).to_be_visible()
    login(page, e2e_servers, executor.email, executor.password, open_page=False)

    own_row, foreign_row = _task_rows(page, own, foreign)
    _check_only_own_has_select(own_row, foreign_row)
