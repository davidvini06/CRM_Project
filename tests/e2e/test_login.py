import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.e2e


def _login(page: Page, frontend_url: str, email: str, password: str) -> None:
    page.goto(frontend_url)
    page.locator("#login-email").fill(email)
    page.locator("#login-password").fill(password)
    page.get_by_role("button", name="Войти", exact=True).click()


def test_admin_login_shows_main_interface(page: Page, e2e_servers):
    _login(page, e2e_servers.frontend_url, e2e_servers.admin_email, e2e_servers.admin_password)

    expect(page.locator("#app")).to_be_visible()
    expect(page.locator("#login-screen")).to_be_hidden()
    expect(page.locator("#user-label")).to_have_text(e2e_servers.admin_email)
    # Раздел «Пользователи» показывается только с правом users/update: значит, фронт
    # получил /permissions от бэкенда (CORS и токен работают), а не просто сменил экран.
    expect(page.locator("#nav-users")).to_be_visible()


def test_wrong_password_shows_error_and_keeps_login_screen(page: Page, e2e_servers):
    _login(page, e2e_servers.frontend_url, e2e_servers.admin_email, "wrong-password")

    expect(page.locator("#login-error")).to_be_visible()
    expect(page.locator("#login-error")).to_have_text("Неверный email или пароль")
    expect(page.locator("#login-screen")).to_be_visible()
    expect(page.locator("#app")).to_be_hidden()
