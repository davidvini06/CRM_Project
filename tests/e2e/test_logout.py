"""После выхода не должно оставаться данных и прав предыдущего пользователя."""

import re

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.conftest import login, unique_suffix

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


def test_form_open_at_logout_is_closed_and_cleared(page: Page, e2e_servers, make_e2e_user):
    manager = make_e2e_user("manager")
    draft_email = f"draft-{unique_suffix()}@example.com"

    login(page, e2e_servers, e2e_servers.admin_email, e2e_servers.admin_password)
    expect(page.locator("#nav-users")).to_be_visible()
    page.locator("#section-clients").get_by_role("button", name="+ Добавить").click()
    modal = page.locator("#modal-add-client")
    modal.locator("#c-firstname").fill("Draft")
    modal.locator("#c-lastname").fill("Client")
    modal.locator("#c-email").fill(draft_email)
    modal.locator("#c-phone").fill("+70000000000")

    # Сессия истекла: на сохранение сервер отвечает 401, и api() вызывает doLogout,
    # пока форма ещё открыта (кнопку «Выйти» при открытом окне не нажать).
    page.route(
        lambda url: url.split("?")[0].endswith("/clients/"),
        lambda route: (
            route.fulfill(status=401, json={"detail": "Could not validate credentials"})
            if route.request.method == "POST"
            else route.continue_()
        ),
    )
    modal.get_by_role("button", name="Сохранить").click()
    expect(page.locator("#login-screen")).to_be_visible()
    page.unroute_all()

    with page.expect_response(lambda r: r.request.method == "GET" and "/clients/" in r.url):
        login(page, e2e_servers, manager.email, manager.password, open_page=False)

    expect(modal).to_be_hidden()
    expect(page.locator("body")).not_to_contain_text(draft_email)
    # Введённое остаётся в value полей, а не в тексте страницы: открываем форму сами.
    page.locator("#section-clients").get_by_role("button", name="+ Добавить").click()
    expect(modal).to_be_visible()
    for field in ("#c-firstname", "#c-lastname", "#c-email", "#c-phone"):
        expect(modal.locator(field)).to_have_value("")
