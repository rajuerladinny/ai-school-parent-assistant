"""Exercise the public landing page with fictional records and no backend writes."""
import os
import socket
import tempfile
import threading
import time

import uvicorn
from playwright.sync_api import sync_playwright, expect


def check(url):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.set_default_timeout(15000)
        errors, writes = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("dialog", lambda dialog: dialog.accept())
        page.on("request", lambda r: writes.append(r.url) if r.method != "GET" else None)
        page.goto(url)
        try:
            expect(page.locator("#profiles")).to_contain_text("Aanya")
            for role in ("tryParent", "tryAdmin"):
                page.click("#" + role)
                for width in (320, 390, 1280, 390):
                    page.set_viewport_size({"width": width, "height": 844})
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (role, width)
            page.click("#upload button")
            page.click("#draft button")
            page.click('#cards button:has-text("Review & publish")')
            page.click("#tryParent")
            expect(page.locator("#brief")).to_contain_text("Art workshop")
            page.click('#profiles button:has-text("Arun")')
            expect(page.locator("#brief")).not_to_contain_text("Art workshop")
            page.reload()
            expect(page.locator("#profiles")).to_contain_text("Aanya")
            expect(page.locator("#brief")).not_to_contain_text("Art workshop")
            assert not writes, writes
            with page.expect_popup() as popup:
                page.click('a[href="/chat"]')
            expect(popup.value.locator("#chatForm")).to_be_visible()
            assert not errors, errors
        except Exception:
            print(errors, page.locator("body").inner_text()[:700])
            raise
        finally:
            browser.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        os.environ.update(SCHOOL_DB=tmp + "/test.db", SCHOOL_CIRCULARS="0", SCHOOL_ADMIN_KEY="fictional",
                          SCHOOL_ENV="test", SCHOOL_DEMO_MODE="1", SCHOOL_DATABASE_BACKEND="sqlite",
                          SCHOOL_CIRCULAR_OLLAMA="0", RAG_AUTO_LOAD="0")
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config("app.main:app", log_level="error"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(1200):
                if server.started:
                    break
                time.sleep(0.1)
            assert server.started
            check("http://127.0.0.1:" + str(sock.getsockname()[1]))
            print("Public demo flow passed.")
        finally:
            server.should_exit = True
            thread.join(timeout=5)
