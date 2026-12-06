import pytest
from playwright.sync_api import Page, expect
from sqlalchemy import select

from models import Role, User
from tests.e2e.conftest import login

pytestmark = pytest.mark.e2e


def test_admin_assigns_manager_role_to_new_user(admin_page: Page, make_e2e_user, e2e_db):
    page = admin_page
    new_user = make_e2e_user("need_assignment")

    page.locator("#nav-users").click()
    row = page.locator("#users-tbody tr", has_text=new_user.email)
    expect(row).to_contain_text("Need Assignment")

    row.get_by_role("button", name="Сменить роль").click()
    modal = page.locator("#modal-change-role")
    expect(modal).to_be_visible()
    modal.locator("#role-select").select_option(label="Manager")
    modal.get_by_role("button", name="Сохранить").click()
    expect(modal).to_be_hidden()
    expect(row).to_contain_text("Manager")

    role_name = e2e_db.scalar(
        select(Role.name).join(User, User.role_id == Role.id).where(User.id == new_user.id)
    )
    assert role_name == "manager"


def test_manager_does_not_see_users_section(page: Page, e2e_servers, make_e2e_user):
    manager = make_e2e_user("manager")

    login(page, e2e_servers, manager.email, manager.password)

    # #nav-users скрыт и до загрузки прав, поэтому сначала дожидаемся, что права
    # обработаны: enterApp загружает клиентов только после ответа /permissions.
    expect(page.locator("#clients-tbody")).not_to_contain_text("Загрузка")
    expect(page.locator("#nav-users")).to_be_hidden()
