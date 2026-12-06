"""Шапка после перезагрузки страницы: данные берутся из GET /me."""

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.conftest import login

pytestmark = pytest.mark.e2e


def test_header_shows_email_after_reload(page: Page, e2e_servers, make_e2e_user):
    user = make_e2e_user("executor")
    login(page, e2e_servers, user.email, user.password)
    expect(page.locator("#user-label")).to_have_text(user.email)

    page.reload()  # токен остался в localStorage — вход без формы

    expect(page.locator("#app")).to_be_visible()
    expect(page.locator("#user-label")).to_have_text(user.email)
    expect(page.locator("#user-label")).not_to_have_text("Сотрудник")
