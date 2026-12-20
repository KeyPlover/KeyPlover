"""Cross-service browser drill. Out-of-band codes enter only through test stdin."""

import sys
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from lab.web import serve


def issue(service, name):
    if service == "factor" and time.time() % 30 > 27:
        time.sleep(3)
    print("ISSUE", service, name, flush=True)
    return input()


def run():
    with serve() as (home, url, pin), sync_playwright() as runtime:
        browser = runtime.chromium.launch(
            args=["--ignore-certificate-errors-spki-list=" + pin]
        )

        def click(page, key):
            page.locator(f'[data-a="{key}"]:visible').first.click()

        def signin(name, width=1350):
            context = browser.new_context(
                viewport={"width": width, "height": 850}, locale="en-US"
            )
            page = context.new_page()
            page.set_default_timeout(60000)
            page.goto(url)
            page.locator("#name").fill(name)
            page.locator("#password").fill((home / "passwords" / name).read_text())
            page.locator("#code").fill(issue("factor", name))
            page.locator("#login button").click()
            page.locator("#grant").wait_for()
            cookie = context.cookies()[0]
            assert (
                cookie["secure"]
                and cookie["httpOnly"]
                and cookie["sameSite"] == "Strict"
            )
            return page

        def unlock(page, who):
            page.locator("#grant").fill(issue("personal", who))
            page.locator("#unlock button").click()
            page.locator('[data-a="new"]').wait_for()

        def shot(page, name):
            if Path("/shots").is_dir():
                page.screenshot(path="/shots/" + name + ".png")

        alice = signin("alice")
        shot(alice, "locked")
        assert (
            alice.request.post(
                url + "/api/state",
                data={},
                headers={"Origin": "https://other.invalid"},
                ignore_https_errors=True,
            ).status
            == 403
        )
        assert (
            alice.request.get(url + "/lab.db", ignore_https_errors=True).status == 404
        )
        assert not alice.evaluate(
            "document.cookie || localStorage.length || sessionStorage.length"
        )
        unlock(alice, "alice")
        click(alice, "new")
        alice.locator("#title").fill("Fieldwork")
        alice.locator("#username").fill("alice@keyplover.test")
        alice.locator("#site").fill("fieldwork.test")
        alice.locator("#notes").fill("Synthetic vault interoperability check")
        alice.locator("#tag").fill("Design")
        alice.locator("#itemForm .primary").click()
        alice.get_by_role("heading", name="Fieldwork").wait_for()
        click(alice, "favorite")
        alice.locator('[aria-label="Remove favorite"]').wait_for()
        click(alice, "reveal")
        alice.locator(".password.reveal").wait_for()
        first = alice.locator(".password").inner_text()
        click(alice, "reveal")
        alice.on("dialog", lambda dialog: dialog.accept())
        click(alice, "editItem")
        click(alice, "rotate")
        alice.get_by_text("New password generated", exact=True).wait_for()
        click(alice, "reveal")
        alice.locator(".password.reveal").wait_for()
        rotated = alice.locator(".password").inner_text()
        assert rotated and first != rotated
        click(alice, "reveal")
        click(alice, "nav:lock")
        alice.locator("#grant").wait_for()
        assert "Fieldwork" not in alice.locator("body").inner_text()
        unlock(alice, "alice")
        alice.get_by_role("heading", name="Fieldwork").wait_for()
        click(alice, "reveal")
        alice.locator(".password.reveal").wait_for()
        assert alice.locator(".password").inner_text() == rotated
        click(alice, "reveal")
        click(alice, "sync")
        alice.get_by_text("Vault synchronized", exact=True).wait_for()
        alice.locator("#toast").wait_for(state="hidden")
        shot(alice, "vault")
        for path in home.glob("lab.db*"):
            raw = path.read_bytes()
            assert all(
                v.encode() not in raw
                for v in (
                    "Fieldwork",
                    "Synthetic vault interoperability check",
                    first,
                    rotated,
                )
            )
        print(
            "PASS  fresh client recovered rotated Vaultwarden item and workspace database contains no item markers"
        )
        click(alice, "nav:star")
        alice.locator("input[type=search]").fill("Field")
        assert alice.locator(".item").count() == 1
        click(alice, "nav:folder")
        alice.locator('[data-a="editProject"]').wait_for()
        assert alice.locator('[data-a="nav:lock"]').count() == 0
        click(alice, "editProject")
        alice.locator("#LABEL").fill("Browser trial")
        alice.locator("#projectForm .primary").click()
        alice.get_by_text("Browser trial", exact=True).wait_for()
        click(alice, "submit")
        alice.get_by_text("Pending", exact=True).wait_for()
        assert alice.locator('[data-a="nav:history"]').count() == 0
        reviewer = signin("casey")
        click(reviewer, "nav:folder")
        click(reviewer, "review")
        click(reviewer, "approve")
        reviewer.get_by_text("Approved", exact=True).wait_for()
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
        unlock(mobile, "bob")
        assert "Fieldwork" not in mobile.locator("body").inner_text()
        assert mobile.evaluate("document.documentElement.scrollWidth<=innerWidth")
        click(mobile, "new")
        mobile.locator("#title").fill("Disposable")
        mobile.locator("#itemForm .primary").click()
        mobile.get_by_role("heading", name="Disposable").wait_for()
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
            "PASS  personal lock, separate account, MFA, review, revocation, mobile and logout"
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
