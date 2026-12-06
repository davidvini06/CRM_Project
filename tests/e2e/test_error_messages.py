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


def test_server_unavailable_on_register(page: Page, e2e_servers, page_errors):
    page.route("**/register", lambda route: route.abort())
    page.goto(e2e_servers.frontend_url)
    page.get_by_text("Зарегистрироваться", exact=True).click()
    form = page.locator("#form-register")
    expect(form).to_be_visible()
    form.locator("#reg-firstname").fill("Offline")
    form.locator("#reg-lastname").fill("User")
    form.locator("#reg-email").fill("offline@example.com")
    form.locator("#reg-password").fill("offline-password")
    form.locator("#reg-password2").fill("offline-password")
    form.get_by_role("button", name="Создать аккаунт").click()

    error = page.locator("#reg-error")
    expect(error).to_be_visible()
    expect(error).to_contain_text("Сервер недоступен")
    assert page_errors == []


def test_stored_expired_token_stops_at_login_screen(page: Page, e2e_servers):
    # Токен лежит в localStorage ещё до загрузки страницы — как у вернувшегося пользователя.
    page.add_init_script("localStorage.setItem('crm_token', 'expired-token')")
    clients_requests: list[str] = []
    page.on("request", lambda r: clients_requests.append(r.url) if "/clients/" in r.url else None)

    page.goto(e2e_servers.frontend_url)

    expect(page.locator("#login-screen")).to_be_visible()
    expect(page.locator("#login-error")).to_contain_text("Сессия истекла")
    # enterApp продолжил бы в той же цепочке микрозадач, что и показ сообщения:
    # дожидаемся следующей макрозадачи страницы — к ней запрос к /clients/ уже ушёл бы.
    page.evaluate("() => new Promise(resolve => setTimeout(resolve, 0))")
    assert clients_requests == []


def test_broken_success_body_is_handled_like_network_error(page: Page, e2e_servers, page_errors):
    page.route(
        "**/clients/**",
        lambda route: route.fulfill(status=200, body="not json", content_type="application/json"),
    )

    login(page, e2e_servers, e2e_servers.admin_email, e2e_servers.admin_password)

    expect(page.locator("#app")).to_be_visible()
    expect(page.locator("#toast")).to_contain_text("Сервер недоступен")
    assert page_errors == []
