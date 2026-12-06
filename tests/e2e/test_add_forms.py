"""Формы добавления: очистка после успешного сохранения и защита от двойной отправки."""

import uuid

import pytest
from playwright.sync_api import Locator, Page, Route, expect
from sqlalchemy import func, select

from models import Client, Deal, User
from tests.e2e.conftest import unique_suffix

pytestmark = pytest.mark.e2e


def _phone() -> str:
    return f"+7{uuid.uuid4().int % 10**10:010d}"


def _open(page: Page, section: str, title: str, modal_id: str) -> Locator:
    page.locator(".nav-item", has_text=title).click()
    page.locator(f"#section-{section}").get_by_role("button", name="+ Добавить").click()
    modal = page.locator(f"#{modal_id}")
    expect(modal).to_be_visible()
    return modal


def _save(modal: Locator) -> None:
    modal.get_by_role("button", name="Сохранить").click()


def _client_in_db(e2e_db, e2e_servers, suffix: str) -> Client:
    admin_id = e2e_db.query(User.id).filter(User.email == e2e_servers.admin_email).scalar()
    client = Client(
        firstname="Forms",
        lastname=suffix,
        email=f"forms-{suffix}@example.com",
        phone=_phone(),
        assigned_to=admin_id,
    )
    e2e_db.add(client)
    e2e_db.commit()
    return client


def test_client_form_is_cleared_after_save(admin_page: Page):
    page = admin_page
    suffix = unique_suffix()
    email = f"clear-{suffix}@example.com"
    modal = _open(page, "clients", "Клиенты", "modal-add-client")
    modal.locator("#c-firstname").fill("Clear")
    modal.locator("#c-lastname").fill(suffix)
    modal.locator("#c-email").fill(email)
    modal.locator("#c-phone").fill(_phone())
    _save(modal)
    expect(modal).to_be_hidden()
    expect(page.locator("#clients-tbody tr", has_text=email)).to_be_visible()

    modal = _open(page, "clients", "Клиенты", "modal-add-client")
    for field in ("#c-firstname", "#c-lastname", "#c-email", "#c-phone"):
        expect(modal.locator(field)).to_have_value("")


def test_deal_form_is_cleared_after_save(admin_page: Page, e2e_db, e2e_servers):
    page = admin_page
    suffix = unique_suffix()
    client = _client_in_db(e2e_db, e2e_servers, suffix)
    title = f"Clear deal {suffix}"

    modal = _open(page, "deals", "Сделки", "modal-add-deal")
    modal.locator("#d-title").fill(title)
    modal.locator("#d-client").select_option(label=f"{client.firstname} {client.lastname}")
    _save(modal)
    expect(modal).to_be_hidden()
    expect(page.locator("#deals-tbody tr", has_text=title)).to_be_visible()

    modal = _open(page, "deals", "Сделки", "modal-add-deal")
    expect(modal.locator("#d-title")).to_have_value("")


def test_task_form_is_cleared_after_save(admin_page: Page, make_e2e_deal):
    page = admin_page
    deal = make_e2e_deal()
    description = f"Clear task {unique_suffix()}"

    modal = _open(page, "tasks", "Задачи", "modal-add-task")
    modal.locator("#t-desc").fill(description)
    modal.locator("#t-deal").select_option(label=deal.title)
    modal.locator("#t-status").select_option("completed")
    _save(modal)
    expect(modal).to_be_hidden()
    expect(page.locator("#tasks-tbody tr", has_text=description)).to_be_visible()

    modal = _open(page, "tasks", "Задачи", "modal-add-task")
    expect(modal.locator("#t-desc")).to_have_value("")
    expect(modal.locator("#t-status")).to_have_value("new")


def test_client_form_keeps_values_after_error(admin_page: Page, e2e_db, e2e_servers):
    page = admin_page
    suffix = unique_suffix()
    existing = _client_in_db(e2e_db, e2e_servers, suffix)
    values = {
        "#c-firstname": "Duplicate",
        "#c-lastname": suffix,
        "#c-email": existing.email,  # такой email уже есть -> 409
        "#c-phone": _phone(),
    }

    modal = _open(page, "clients", "Клиенты", "modal-add-client")
    for field, value in values.items():
        modal.locator(field).fill(value)
    _save(modal)

    expect(page.locator("#toast")).to_have_text("Client with this email already exists")
    expect(modal).to_be_visible()
    for field, value in values.items():
        expect(modal.locator(field)).to_have_value(value)

    # «Отмена» тоже ничего не очищает: введённое остаётся до следующего открытия.
    modal.get_by_role("button", name="Отмена").click()
    expect(modal).to_be_hidden()
    modal = _open(page, "clients", "Клиенты", "modal-add-client")
    for field, value in values.items():
        expect(modal.locator(field)).to_have_value(value)


def test_double_click_on_save_creates_one_deal(admin_page: Page, e2e_db, e2e_servers):
    page = admin_page
    suffix = unique_suffix()
    client = _client_in_db(e2e_db, e2e_servers, suffix)
    title = f"Double click {suffix}"
    posts: list[str] = []

    def count_posts(route: Route) -> None:
        if route.request.method == "POST":
            posts.append(route.request.url)
        route.continue_()

    # Только сам список /deals/: GET страниц идёт с ?skip=&limit=, POST — без них.
    page.route(lambda url: url.split("?")[0].endswith("/deals/"), count_posts)

    modal = _open(page, "deals", "Сделки", "modal-add-deal")
    modal.locator("#d-title").fill(title)
    modal.locator("#d-client").select_option(label=f"{client.firstname} {client.lastname}")
    modal.get_by_role("button", name="Сохранить").dblclick()
    expect(modal).to_be_hidden()
    expect(page.locator("#deals-tbody tr", has_text=title).first).to_be_visible()

    # Оба клика двойного клика отрабатывают сразу, до ответа на первый запрос:
    # к моменту, когда сделка появилась в таблице, второй POST уже был бы перехвачен.
    assert len(posts) == 1, posts
    count = e2e_db.scalar(select(func.count()).select_from(Deal).where(Deal.title == title))
    assert count == 1


def test_save_button_is_enabled_again_after_error(admin_page: Page, e2e_db, e2e_servers):
    page = admin_page
    suffix = unique_suffix()
    existing = _client_in_db(e2e_db, e2e_servers, suffix)

    modal = _open(page, "clients", "Клиенты", "modal-add-client")
    modal.locator("#c-firstname").fill("Retry")
    modal.locator("#c-lastname").fill(suffix)
    modal.locator("#c-email").fill(existing.email)  # такой email уже есть -> 409
    modal.locator("#c-phone").fill(_phone())
    save = modal.get_by_role("button", name="Сохранить")
    save.click()

    expect(page.locator("#toast")).to_have_text("Client with this email already exists")
    expect(save).to_be_enabled()
