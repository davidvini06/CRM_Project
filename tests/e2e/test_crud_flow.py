import uuid

import pytest
from playwright.sync_api import Page, expect
from sqlalchemy import select

from models import Client, Deal
from tests.e2e.conftest import unique_suffix

pytestmark = pytest.mark.e2e


def _open_section(page: Page, name: str, title: str) -> None:
    page.locator(".nav-item", has_text=title).click()
    expect(page.locator(f"#section-{name}")).to_be_visible()


def _open_add_modal(page: Page, section: str, modal_id: str):
    page.locator(f"#section-{section}").get_by_role("button", name="+ Добавить").click()
    modal = page.locator(f"#{modal_id}")
    expect(modal).to_be_visible()
    return modal


def test_client_deal_task_flow(admin_page: Page, e2e_db):
    page = admin_page
    suffix = unique_suffix()
    firstname, lastname = "Ivan", f"Flow {suffix}"
    email = f"flow-{suffix}@example.com"
    deal_title = f"Flow deal {suffix}"
    description = f"Flow task {suffix}"

    # Клиент: раздел «Клиенты» открыт сразу после входа.
    expect(page.locator("#section-clients")).to_be_visible()
    modal = _open_add_modal(page, "clients", "modal-add-client")
    modal.locator("#c-firstname").fill(firstname)
    modal.locator("#c-lastname").fill(lastname)
    modal.locator("#c-email").fill(email)
    modal.locator("#c-phone").fill(f"+7{uuid.uuid4().int % 10**10:010d}")
    modal.get_by_role("button", name="Сохранить").click()
    expect(modal).to_be_hidden()
    client_row = page.locator("#clients-tbody tr", has_text=email)
    expect(client_row).to_contain_text(f"{firstname} {lastname}")
    client_id = e2e_db.scalar(select(Client.id).where(Client.email == email))

    # Сделка для этого клиента.
    _open_section(page, "deals", "Сделки")
    modal = _open_add_modal(page, "deals", "modal-add-deal")
    modal.locator("#d-title").fill(deal_title)
    modal.locator("#d-client").select_option(label=f"{firstname} {lastname}")
    modal.get_by_role("button", name="Сохранить").click()
    expect(modal).to_be_hidden()
    deal_row = page.locator("#deals-tbody tr", has_text=deal_title)
    expect(deal_row).to_contain_text(f"#{client_id}")
    expect(deal_row).to_contain_text("Новая")
    deal_id = e2e_db.scalar(select(Deal.id).where(Deal.title == deal_title))

    # Задача по этой сделке.
    _open_section(page, "tasks", "Задачи")
    modal = _open_add_modal(page, "tasks", "modal-add-task")
    modal.locator("#t-desc").fill(description)
    modal.locator("#t-deal").select_option(label=deal_title)
    modal.get_by_role("button", name="Сохранить").click()
    expect(modal).to_be_hidden()
    task_row = page.locator("#tasks-tbody tr", has_text=description)
    expect(task_row).to_contain_text(f"#{deal_id}")
    expect(task_row).to_contain_text("Новая")
