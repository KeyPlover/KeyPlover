"""Real, isolated Chromium profiles. Never log inputs or browser traces."""

import base64
import sys
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from lab.sessions import totp
from lab.web import serve


def run():
    with serve() as (home, url, pin), sync_playwright() as runtime:
        browser = runtime.chromium.launch(
            args=["--ignore-certificate-errors-spki-list=" + pin]
        )

        def signin(name, width=1350):
            context = browser.new_context(
                viewport={"width": width, "height": 850}, locale="en-US"
            )
            page = context.new_page()
            page.set_default_timeout(5500)
            page.goto(url)
            page.locator("#name").fill(name)
            page.locator("#password").fill((home / "passwords" / name).read_text())
            seed = base64.b32decode((home / "authenticators" / name).read_bytes())
            if time.time() % 30 > 28:
                time.sleep(2)
            page.locator("#code").fill(totp(seed, time.time()))
            page.locator("#login button").click()
            page.locator(".item").first.wait_for()
            cookie = context.cookies()[0]
            assert (
                cookie["secure"]
                and cookie["httpOnly"]
                and cookie["sameSite"] == "Strict"
            )
            return page

        def click(page, key):
            page.locator(f'[data-a="{key}"]:visible').first.click()

        def shot(page, name):
            if Path("/shots").is_dir():
                page.screenshot(path="/shots/" + name + ".png")

        alice = signin("alice")
        shot(alice, "vault")
        response = alice.request.post(
            url + "/api/state",
            data={},
            headers={"Origin": "https://other.invalid"},
            ignore_https_errors=True,
        )
        assert response.status == 403
        assert (
            alice.request.get(url + "/lab.db", ignore_https_errors=True).status == 404
        )
        assert not alice.evaluate("document.cookie")
        assert not alice.evaluate("localStorage.length || sessionStorage.length")
        click(alice, "reveal")
        alice.locator(".password.reveal").wait_for()
        click(alice, "reveal")
        alice.on("dialog", lambda dialog: dialog.accept())
        click(alice, "editItem")
        click(alice, "rotate")
        alice.get_by_text("New password generated", exact=True).wait_for()
        click(alice, "new")
        alice.locator("#title").fill("Alice private test")
        alice.locator("#username").fill("synthetic@example.test")
        alice.locator("#itemForm .primary").click()
        alice.get_by_role("heading", name="Alice private test").wait_for()
        click(alice, "favorite")
        alice.locator('[aria-label="Remove favorite"]').wait_for()
        click(alice, "nav:star")
        alice.locator("input[type=search]").fill("private test")
        assert alice.locator(".item").count() == 1
        click(alice, "nav:folder")
        click(alice, "editProject")
        alice.locator("#LABEL").fill("Browser trial")
        alice.locator("#projectForm .primary").click()
        alice.get_by_text("Browser trial", exact=True).wait_for()
        click(alice, "submit")
        alice.get_by_text("Pending", exact=True).wait_for()
        assert alice.locator('[data-a="nav:history"]').count() == 0
        reviewer = signin("casey")
        assert "Alice private test" not in reviewer.locator("body").inner_text()
        click(reviewer, "nav:folder")
        click(reviewer, "review")
        click(reviewer, "approve")
        reviewer.get_by_text("Approved", exact=True).wait_for()
        shot(reviewer, "review")
        admin = signin("admin")
        click(admin, "nav:users")
        admin.on("dialog", lambda dialog: dialog.accept())
        click(admin, "revoke:casey")
        admin.get_by_text("Revoked", exact=True).wait_for()
        click(reviewer, "refresh")
        reviewer.locator("#login").wait_for()
        click(admin, "nav:history")
        admin.get_by_text("Admin · revoke", exact=False).first.wait_for()
        click(alice, "refresh")
        alice.get_by_text("Pending", exact=True).wait_for()
        mobile = signin("bob", 390)
        shot(mobile, "mobile")
        mobile.locator(".item").first.click()
        mobile.locator(".summary").wait_for()
        assert mobile.evaluate("document.documentElement.scrollWidth<=innerWidth")
        shot(mobile, "detail")
        mobile.on("dialog", lambda dialog: dialog.accept())
        click(mobile, "editItem")
        click(mobile, "delete")
        mobile.get_by_text("Login deleted", exact=True).wait_for()
        click(mobile, "menu")
        click(mobile, "nav:device")
        mobile.get_by_text("This browser").wait_for()
        click(mobile, "menu")
        click(mobile, "logout")
        mobile.locator("#login").wait_for()
        browser.close()
        print(
            "PASS  isolated HTTPS, MFA, vault editing, review, revocation, mobile and logout"
        )


if __name__ == "__main__":
    try:
        run()
    except Exception as exc:  # noqa: BLE001
        print(
            type(exc).__name__,
            [
                (Path(x.filename).name, x.lineno)
                for x in traceback.extract_tb(exc.__traceback__)
                if "/app/" in x.filename
            ],
        )
        sys.exit(1)
