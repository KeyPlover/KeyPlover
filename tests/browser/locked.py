"""Hold a real synthetic web vault locked throughout the workload checks."""

import os
import time
import traceback
from pathlib import Path

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright


def exercise():
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch()
        page = browser.new_page(ignore_https_errors=True, locale="en-US")
        page.set_default_timeout(12000)
        restore = os.getenv("KP_RESTORE") == "1"
        page.goto("https://localhost:8443/#/" + ("login" if restore else "register"))

        def click(text):
            page.get_by_text(text, exact=True).first.click()

        page.locator("input[type=email]:visible").fill("trial@example.com")
        click("Continue")
        password = Path("/tmp/password").read_text()
        Path("/tmp/password").unlink()
        if restore:
            page.locator("input[type=password]:visible").first.fill(password)
            page.get_by_role("button", name="Log in", exact=True).click()
        else:
            page.locator("input[type=password]:visible").first.wait_for()
            for field in page.locator("input[type=password]:visible").all():
                field.fill(password)
            page.locator("input[type=checkbox]").uncheck()
            page.get_by_role("button", name="Create account").click()
        extension = page.get_by_text("Add it later", exact=True)
        account = page.get_by_text("TR", exact=True).filter(visible=True).first
        extension.or_(account).first.wait_for()
        if extension.is_visible():
            click("Add it later")
            click("Skip to web app")
        account.wait_for()
        try:
            page.get_by_text("Skip", exact=True).click(timeout=3000)
        except PlaywrightTimeout:
            pass
        item = "KeyPlover recovery check"
        note = "Synthetic recovery note"
        if restore:
            click(item)
        else:
            click("Add item")
            page.get_by_label("Item name").first.fill(item)
            page.locator("textarea:visible").fill(note)
            click("Save")
        page.get_by_text("View login", exact=True).first.wait_for()
        if page.locator("textarea:visible").first.input_value() != note:
            raise RuntimeError("item mismatch")
        page.get_by_role("button", name="Close").first.click()
        click("TR")
        click("Lock now")
        locked = (
            page.get_by_text("Your vault is locked", exact=True)
            .filter(visible=True)
            .first
        )
        locked.wait_for()
        Path("/tmp/locked").touch()
        deadline = time.monotonic() + 350
        while not Path("/tmp/finish").exists():
            if time.monotonic() > deadline or not locked.is_visible():
                raise RuntimeError("lost lock")
            page.wait_for_timeout(250)
        locked.wait_for()
        browser.close()
        Path("/tmp/verified").touch()


try:
    exercise()
except Exception as error:  # noqa: BLE001 - prevent raw errors crossing the lab boundary
    # Browser diagnostics can include form input. Only expose a failure marker.
    frames = [
        f for f in traceback.extract_tb(error.__traceback__) if f.filename == __file__
    ]
    Path("/tmp/failed").write_text(
        f"{type(error).__name__} at line {frames[-1].lineno}"
    )
    raise SystemExit(1)
