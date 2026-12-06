import pytest
from playwright.sync_api import Dialog, Page, expect

from tests.e2e.conftest import unique_suffix

pytestmark = pytest.mark.e2e

XSS_PAYLOAD = "<img src=x onerror=alert(1)>"


def test_task_description_is_rendered_as_text(admin_page: Page, make_e2e_deal):
    page = admin_page
    dialogs: list[str] = []

    def on_dialog(dialog: Dialog) -> None:
        # Любой alert/confirm/prompt — значит, сработал внедрённый код.
        dialogs.append(f"{dialog.type}: {dialog.message}")
        dialog.dismiss()

    page.on("dialog", on_dialog)
    deal = make_e2e_deal()
    marker = f"xss-{unique_suffix()}"
    description = f"{XSS_PAYLOAD} {marker}"

    page.locator(".nav-item", has_text="Задачи").click()
    page.locator("#section-tasks").get_by_role("button", name="+ Добавить").click()
    modal = page.locator("#modal-add-task")
    modal.locator("#t-desc").fill(description)
    modal.locator("#t-deal").select_option(label=deal.title)
    modal.get_by_role("button", name="Сохранить").click()
    expect(modal).to_be_hidden()

    tasks = page.locator("#tasks-tbody")
    row = tasks.locator("tr", has_text=marker)
    # Описание показано буквально, вместе с тегом.
    expect(row.locator("td").first).to_have_text(description)
    # Тег не превратился в элемент.
    expect(tasks.locator("img")).to_have_count(0)
    # onerror срабатывает после неудачной загрузки картинки: ждём, пока сеть затихнет,
    # и только потом проверяем, что диалогов не было.
    page.wait_for_load_state("networkidle")
    assert dialogs == []
