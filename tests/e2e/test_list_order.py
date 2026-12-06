import uuid

import pytest
from playwright.sync_api import Page, expect

from models import Client, User
from tests.e2e.conftest import unique_suffix

pytestmark = pytest.mark.e2e

PAGE_SIZE = 20  # PAGE_SIZE во frontend/crm.html


def test_new_client_is_on_first_page(admin_page: Page, e2e_db, e2e_servers):
    page = admin_page
    suffix = unique_suffix()
    admin_id = e2e_db.query(User.id).filter(User.email == e2e_servers.admin_email).scalar()
    # Больше страницы старых клиентов: при сортировке по возрастанию новый ушёл бы дальше.
    e2e_db.add_all(
        [
            Client(
                firstname="Old",
                lastname=f"{suffix}-{i}",
                email=f"old-{suffix}-{i}@example.com",
                phone=f"+7{uuid.uuid4().int % 10**10:010d}",
                assigned_to=admin_id,
            )
            for i in range(PAGE_SIZE + 5)
        ]
    )
    e2e_db.commit()

    email = f"newest-{suffix}@example.com"
    page.locator("#section-clients").get_by_role("button", name="+ Добавить").click()
    modal = page.locator("#modal-add-client")
    modal.locator("#c-firstname").fill("Newest")
    modal.locator("#c-lastname").fill(suffix)
    modal.locator("#c-email").fill(email)
    modal.locator("#c-phone").fill(f"+7{uuid.uuid4().int % 10**10:010d}")
    modal.get_by_role("button", name="Сохранить").click()
    expect(modal).to_be_hidden()

    # После сохранения таблица перезагружает текущую, то есть первую, страницу.
    expect(page.locator("#clients-tbody tr", has_text=email)).to_be_visible()
