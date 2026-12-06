"""После выхода не должно оставаться данных и прав предыдущего пользователя."""

import re

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.conftest import login

pytestmark = pytest.mark.e2e


def _logout(page: Page) -> None:
    page.get_by_role("button", name="Выйти").click()
    expect(page.locator("#login-screen")).to_be_visible()


def test_manager_after_admin_logout_sees_only_own_session(page: Page, e2e_servers, make_e2e_user):
    manager = make_e2e_user("manager")
    other = make_e2e_user("executor")

    # Админ открывает «Пользователи» и дожидается таблицы с пользователями.
    login(page, e2e_servers, e2e_servers.admin_email, e2e_servers.admin_password)
    page.locator("#nav-users").click()
    expect(page.locator("#users-tbody tr", has_text=other.email)).to_be_visible()
    _logout(page)

    # Права менеджера обработаны до запроса клиентов: enterApp загружает клиентов
    # только после /permissions. Ждём этот запрос — иначе «скрыт» прошло бы всегда.
    with page.expect_response(lambda r: r.request.method == "GET" and "/clients/" in r.url):
        # Та же страница, без перезагрузки — как у пользователя после «Выйти».
        login(page, e2e_servers, manager.email, manager.password, open_page=False)

    expect(page.locator("#nav-users")).to_be_hidden()
    expect(page.locator("#section-users")).to_be_hidden()
    expect(page.locator("#section-clients")).to_be_visible()
    expect(page.locator(".nav-item", has_text="Клиенты")).to_have_class(re.compile(r"\bactive\b"))
    # textContent всей страницы, включая скрытые элементы: старых данных нет нигде.
    body = page.locator("body")
    expect(body).not_to_contain_text(e2e_servers.admin_email)
    expect(body).not_to_contain_text(other.email)


def test_password_field_is_empty_after_logout(page: Page, e2e_servers):
    login(page, e2e_servers, e2e_servers.admin_email, e2e_servers.admin_password)
    expect(page.locator("#app")).to_be_visible()

    _logout(page)

    expect(page.locator("#login-password")).to_have_value("")
