"""Понятные сообщения об ошибках: вход, недоступный сервер, истёкшая сессия."""

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.conftest import login

pytestmark = pytest.mark.e2e


@pytest.fixture
def page_errors(page: Page) -> list[str]:
    """Необработанные ошибки JS на странице (в том числе неперехваченные promise)."""
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    return errors


def test_inactive_user_sees_account_disabled(page: Page, e2e_servers, make_e2e_user):
    user = make_e2e_user("manager", is_active=False)

    login(page, e2e_servers, user.email, user.password)

    error = page.locator("#login-error")
    expect(error).to_be_visible()
    expect(error).to_contain_text("Аккаунт отключён")
    expect(error).not_to_contain_text("Неверный")
    expect(page.locator("#app")).to_be_hidden()


def test_server_unavailable_on_login(page: Page, e2e_servers, page_errors):
    page.route("**/login", lambda route: route.abort())

    login(page, e2e_servers, e2e_servers.admin_email, e2e_servers.admin_password)

    error = page.locator("#login-error")
    expect(error).to_be_visible()
    expect(error).to_contain_text("Сервер недоступен")
    expect(page.locator("#app")).to_be_hidden()
    assert page_errors == []


def test_server_unavailable_when_loading_list(page: Page, e2e_servers, page_errors):
    # Вход проходит, а список клиентов, который грузится сразу после входа, — нет.
    page.route("**/clients/**", lambda route: route.abort())

    login(page, e2e_servers, e2e_servers.admin_email, e2e_servers.admin_password)

    expect(page.locator("#app")).to_be_visible()
    expect(page.locator("#toast")).to_contain_text("Сервер недоступен")
    assert page_errors == []


def test_expired_session_returns_to_login_with_message(page: Page, e2e_servers):
    login(page, e2e_servers, e2e_servers.admin_email, e2e_servers.admin_password)
    expect(page.locator("#nav-users")).to_be_visible()

    # Токен, который сервер больше не принимает. Страница держит его и в переменной token,
    # и в localStorage (оттуда он читается при загрузке) — меняем оба.
    page.evaluate("() => { token = 'expired-token'; localStorage.setItem('crm_token', token); }")
    page.locator(".nav-item", has_text="Сделки").click()

    expect(page.locator("#login-screen")).to_be_visible()
    expect(page.locator("#app")).to_be_hidden()
    expect(page.locator("#login-error")).to_contain_text("Сессия истекла")
