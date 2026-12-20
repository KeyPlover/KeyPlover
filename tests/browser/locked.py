"""Hold a real synthetic web vault locked throughout the workload checks."""

import secrets
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright


def exercise():
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch()
        page = browser.new_page(ignore_https_errors=True, locale="en-US")
        page.set_default_timeout(12000)
        page.goto("https://localhost:8443/#/register")

        def click(text):
            page.get_by_text(text, exact=True).first.click()

        page.locator("input[type=email]").fill("trial@example.com")
        click("Continue")
        password = secrets.token_urlsafe(27) + "aA1!"
        page.locator("input[type=password]").first.wait_for()
        for field in page.locator("input[type=password]").all():
            field.fill(password)
        page.locator("input[type=checkbox]").uncheck()
        page.get_by_role("button", name="Create account").click()
        click("Add it later")
        click("Skip to web app")
        click("Skip")
        click("TR")
        click("Lock now")
        locked = (
            page.get_by_text("Your vault is locked", exact=True)
            .filter(visible=True)
            .first
        )
        locked.wait_for()
        Path("/tmp/locked").touch()
        deadline = time.monotonic() + 140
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
