"""Exercise the public landing page with fictional records and no backend writes."""
import os
import re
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
            expect(page.locator("#aiTip")).to_contain_text("Complete page 12")
            page.click('#aiTip button:has-text("Review task")')
            task = page.locator('#cards article:has-text("Maths quiz")')
            task.locator('input[type=checkbox]').check()
            task.get_by_text("Save checklist").click()
            expect(page.locator("#aiTip")).not_to_contain_text("Complete page 12")
            expect(page.locator("#aiTip")).to_contain_text("Aanya")
            page.click("#askFloat")
            expect(page.locator("#assistant")).to_be_visible()
            assert page.locator("main").evaluate("el => el.inert")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            for width in (320, 390, 900, 1280, 390):
                page.set_viewport_size({"width": width, "height": 800})
                page.wait_for_function("() => document.querySelector('main').inert === (innerWidth <= 850)")
                bounds = page.evaluate("""() => {
                    const panel = document.querySelector('#assistant')
                    return [innerWidth, document.documentElement.scrollWidth, panel.clientWidth, panel.scrollWidth]
                }""")
                assert bounds[1] <= bounds[0] and bounds[3] <= bounds[2], bounds
            page.fill("#aiInput", "Is the school nut-free?")
            page.click("#aiSend")
            expect(page.locator("#aiThread .reply small").first).to_be_visible(timeout=30000)
            page.keyboard.press("Escape")
            page.set_viewport_size({"width": 1280, "height": 800})
            page.click("#askTop")
            expect(page.locator("#aiThread .sent")).to_contain_text("nut-free")
            assert not page.locator("main").evaluate("el => el.inert")
            page.click("#aiExpand")
            assert page.locator("main").evaluate("el => el.inert")
            page.click("#aiExpand")
            page.click("#aiClear")
            expect(page.locator("#aiThread .sent")).to_have_count(0)
            page.click('#profiles button:has-text("Aanya")')
            page.click('[data-view="results"]')
            page.click('#aiPrompts button:has-text("subject")')
            expect(page.locator("#aiThread")).to_contain_text("fractions")
            page.click('#profiles button:has-text("Arun")')
            expect(page.locator("#aiThread")).not_to_contain_text("fractions")
            page.click('#aiPrompts button:has-text("subject")')
            expect(page.locator("#aiThread")).to_contain_text("reading aloud")
            page.click('#aiPrompts button:has-text("revision plan")')
            expect(page.locator(".reply").last).to_contain_text("Day 7")
            page.click('[data-view="meeting"]')
            page.click('#aiPrompts button:has-text("Prepare meeting")')
            page.click('#aiThread button:has-text("Add to meeting")')
            expect(page.locator("#meetings textarea").first).to_have_value(
                re.compile("next two weeks"))
            page.click('[data-view="home"]')
            page.click('#aiPrompts button:has-text("calendar")')
            with page.expect_download() as result:
                page.click('#aiThread button:has-text("Maths quiz") >> nth=0')
            assert "Maths quiz" in result.value.path().read_text()
            page.click('#aiPrompts button:has-text("evening reminder")')
            page.select_option('#aiThread select', '19')
            assert page.locator('#preferences select').input_value() == "18"
            page.click('#aiThread button:has-text("Save demo time")')
            assert page.locator('#preferences select').input_value() == "19"
            for code, phrase in [("kn-IN", "ರಸಪ್ರಶ್ನೆ"), ("ta-IN", "மொழிபெயர்ப்பு இல்லை"),
                                 ("te-IN", "అనువాదం లేదు"), ("hi-IN", "अनुवाद उपलब्ध नहीं")]:
                page.select_option("#aiLang", code)
                page.locator("#aiPrompts button").last.click()
                expect(page.locator(".reply").last).to_contain_text(phrase)
            page.select_option("#aiLang", "en-IN")
            page.click("#tryAdmin")
            expect(page.locator("#aiThread")).not_to_contain_text("reading aloud")
            page.click('#aiPrompts button:has-text("parents asking")')
            expect(page.locator("#aiThread")).to_contain_text("Transport")
            assert writes == [url + "/api/chat"]
            page.click("#tryParent")
            page.click("#aiClose")
            page.goto(url + "/chat")
            expect(page.locator("#chatForm")).to_be_visible()
            page.click("#aiClose")
            expect(page.locator("#profiles")).to_be_visible()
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
