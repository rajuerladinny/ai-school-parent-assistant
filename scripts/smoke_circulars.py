"""Optional Playwright smoke test. Uses an isolated SQLite DB and fictional users."""
import os
import socket
import tempfile
import threading
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
import uvicorn
from playwright.sync_api import sync_playwright


def check(url, *, bootstrap=True):
    if bootstrap:
        provision(url)
    walk(url)


def provision(url):
    with httpx.Client(base_url=url, trust_env=False) as client:
        for who, endpoint, role in [("family", "auth/parents", {}),
                                    ("director", "staff-auth/accounts", {"role": "school_admin"})]:
            client.post("/api/" + endpoint, json=dict(username=who, display_name=who,
                        password="Fictional#12345", **role), headers={"X-Admin-Key": "fictional"}).raise_for_status()


def check_local_speech(page):
    """Simulate on-device callbacks only. Never request real microphone access."""
    page.evaluate("""() => {
        window.originalItems = familyNotices
        window.SpeechRecognition = class {
            get processLocally(){return this.local}
            set processLocally(value){this.local=value}
            start(){window.recorder=this}
            abort(){this.aborted=true;this.onend()}
        }
        Object.defineProperty(window, 'speechSynthesis', {configurable:true, value:{
            getVoices:()=>[{lang:'kn-IN',localService:false},{lang:'kn-IN',localService:true}],
            speak:u=>window.spoken=u, cancel:()=>window.cancelled=true
        }})
        window.SpeechSynthesisUtterance = class {constructor(text){this.text=text}}
    }""")
    for locale, name, question, answer in [
        ("te-IN", "Telugu", "క్రీడా దినోత్సవం ఎప్పుడు?", "క్రీడా దినోత్సవం రేపు"),
        ("kn-IN", "Kannada", "ಕ್ರೀಡಾ ದಿನ ಯಾವಾಗ?", "ಕ್ರೀಡಾ ದಿನ ನಾಳೆ"),
    ]:
        page.select_option("#locale", locale)
        assert not page.locator("#answer article").count()
        page.evaluate("""([name,answer]) => {
            familyNotices=[{...originalItems[0],translation:name+'\\n'+answer}]
        }""", [name, answer])
        page.click("#listen")
        assert page.evaluate("recorder.processLocally && recorder.lang") == locale
        page.evaluate("q=>recorder.onresult({results:[[{transcript:q}]]})", question)
        assert page.input_value("#question") == question
        assert not page.locator("#answer article").count()
        page.click("#ask")
        assert page.inner_text("#answer pre") == answer
        assert page.get_attribute("#answer pre", "lang") == locale
        page.click("#answer button")
        if locale == "te-IN":
            assert "No local voice" in page.inner_text("#voiceStatus")
        else:
            assert page.evaluate("spoken.voice.localService && spoken.text.includes('ನಾಳೆ')")
            page.click("#stopVoice")
            assert page.evaluate("cancelled")
    page.click("#listen")
    page.click("#stopVoice")
    page.evaluate("recorder.onresult({results:[[{transcript:'late result'}]]})")
    assert page.input_value("#question") == question
    page.evaluate("window.SpeechRecognition=window.webkitSpeechRecognition=undefined")
    page.click("#listen")
    assert "Type your question" in page.inner_text("#voiceStatus")
    page.evaluate("familyNotices=originalItems")
    page.fill("#question", "Sports Day")
    page.click("#ask")
    assert "Showing the original" in page.inner_text("#answer")
    assert page.get_attribute("#answer pre", "lang") == "en-IN"


def check_siblings(url, page, tomorrow):
    with httpx.Client(base_url=url, trust_env=False) as client:
        token = client.post("/api/staff-auth/login", json={
            "username": "director", "password": "Fictional#12345"}).raise_for_status().json()["access_token"]
        client.headers["Authorization"] = "Bearer " + token
        base = "/api/circulars/"
        for student, code, section in [("Aanya", "S1", "5A"), ("Arun", "S2", "2B")]:
            client.post(base + "groups", json=dict(username="family", student=student,
                        student_code=code, section=section)).raise_for_status()
        client.post(base + "reports", json=dict(username="family", student="Arun", student_code="S2",
                    section="2B", term="Term 1", assessed="2026-12-01",
                    marks=[dict(subject="Maths", score=89, topic="Addition")])).raise_for_status()
        client.post(base + "drafts", json=dict(section="2B", title="Maths quiz",
                    source="Finish page 12 before the quiz.", tasks=["Finish page 12"],
                    deadline=tomorrow, event_date=tomorrow, bring_on=tomorrow,
                    bag=["Pencil case", "Maths workbook"])).raise_for_status()
        draft = next(n for n in client.get(base + "staff").raise_for_status().json() if not n["published"])
        client.post(base + str(draft["id"]) + "/publish", headers={"If-Match": draft["digest"]}).raise_for_status()
    page.click("#refresh")
    page.wait_for_selector("#profiles button:has-text('Arun')")
    page.wait_for_selector("#agenda .dateRow:nth-of-type(2)")
    assert "Aanya" in page.inner_text("#brief") and "Arun" in page.inner_text("#brief")
    page.click("#profiles button:has-text('Arun')")
    page.wait_for_selector("#profiles button[aria-pressed=true]:has-text('Arun')")
    assert "Aanya" not in page.inner_text("#brief")
    assert page.locator("#agenda .dateRow").count() == 1
    assert "Maths quiz" in page.inner_text("#agenda")
    page.click("[data-view=results]")
    page.wait_for_selector("#reportList >> text=89% overall")
    assert "Aanya" not in page.inner_text("#reportList")
    page.click("#profiles button:has-text('Aanya')")
    page.wait_for_selector("#reportList >> text=84% overall")
    assert "Arun" not in page.inner_text("#reportList")
    page.click("[data-view=home]")
    page.wait_for_selector("#bags >> text=1 of 4 packed")
    page.click("#profiles button:has-text('Everyone')")
    page.wait_for_selector("#agenda .dateRow:nth-of-type(2)")


def walk(url):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.set_default_timeout(15000)
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.on("dialog", lambda dialog: dialog.accept())
        tomorrow = (datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1)).isoformat()
        for who in ["director", "family"]:
            page.goto(url + "/circulars")
            if who == "director":
                page.select_option("select", "staff-auth")
            page.fill("#login [name=username]", who)
            page.fill("[name=password]", "Fictional#12345")
            page.click("#login button")
            if who == "director":
                page.click("#groups summary")
                page.fill("#assign [name=username]", "family")
                page.fill("#assign [name=section]", "5A")
                with page.expect_response(lambda response: response.url.endswith("/api/circulars/groups")
                                          and response.request.method == "POST") as update:
                    page.click("#assign button")
                assert update.value.ok, update.value.status
                page.wait_for_selector('#msg:text-is("Membership updated.")')
                page.click("#insightBox summary")
                page.wait_for_selector("text=0 parent escalations")
                page.click("#reportBox summary")
                for field, value in dict(username="family", section="5A", student="Aanya",
                                         term="Term 1", assessed="2026-12-01",
                                         marks="Maths, 76, Fractions\nEnglish, 92, Poetry").items():
                    page.fill(f"#marksForm [name={field}]", value)
                page.click("#marksForm button")
                page.wait_for_selector("text=Report card sent.")
                page.fill("[name=text]", "Sports Day\nBring shoes\nPay INR 500 by 15 January 2027")
                page.click("#upload button")
                page.fill("#draft [name=section]", "5A")
                page.fill("[name=event_date]", tomorrow)
                page.fill("[name=lesson_date]", "2026-12-01")
                page.fill("[name=lesson]", "Read chapter four")
                page.fill("[name=translation]", "Hindi\nखेल दिवस कल है")
                page.fill("[name=deadline]", tomorrow)
                page.fill("[name=bring_on]", tomorrow)
                page.fill("[name=bag]", "Sports shoes\nWater bottle")
                page.fill("[name=books]", "Maths textbook")
                page.fill("[name=homework]", "Worksheet")
                page.click("#draft button")
                page.click("text=Edit draft")
                page.fill("#draft [name=title]", "Annual Sports Day")
                page.click("#draft button")
                page.wait_for_selector("text=Annual Sports Day")
                page.click("text=Review & publish")
                page.wait_for_selector("text=Published to 1")
            else:
                page.wait_for_selector("text=Tomorrow’s bag")
                page.click("#reminders summary")
                assert not page.is_checked("#preferences [name=email]")
                page.select_option("#preferences [name=hour]", "19")
                page.uncheck("#preferences [name=packing]")
                page.click("#preferences button")
                page.wait_for_selector("text=Reminder preferences saved.")
                page.click("#refresh")
                page.wait_for_selector("#msg:empty", state="attached")
                assert not page.is_checked("#preferences [name=packing]")
                assert page.input_value("#preferences [name=hour]") == "19"
                page.click("#reminders summary")
                page.check("#bags label:first-of-type input")
                page.click("text=Save packing list")
                page.wait_for_selector("text=Packing list saved.")
                page.click("#cards summary")
                page.check("#cards label:first-of-type input")
                page.click("text=Save checklist")
                page.wait_for_selector("text=Saved.")
                page.click("text=Acknowledge notice")
                page.wait_for_selector("text=✓ Acknowledged")
                page.click("#refresh")
                page.wait_for_selector("text=1 of 4 packed")
                page.wait_for_selector("text=Timetable · Maths textbook")
                page.wait_for_selector("text=Homework · Worksheet")
                page.wait_for_selector("#brief >> text=Tomorrow")
                assert page.locator("#brief .reminder").count() == 1
                assert page.locator("#brief strong").all_text_contents() == ["Annual Sports Day"]
                assert "Event & tasks due" in page.inner_text("#brief")
                assert page.locator("#brief li").all_text_contents() == ["Pay INR 500 by 15 January 2027"]
                with page.expect_download() as download:
                    page.click("text=Download calendar")
                assert tomorrow.replace("-", "") in download.value.path().read_text()
                page.click("[data-view=catchup]")
                page.fill("[name=start]", "2026-12-01")
                page.fill("[name=end]", "2026-12-02")
                page.click("#absence button")
                page.wait_for_selector("#plan >> text=Read chapter four")
                page.click("[data-view=results]")
                page.wait_for_selector("text=84% overall")
                page.click("[data-view=meeting]")
                page.fill("#meetings textarea:last-of-type >> nth=1", "Follow up on fractions")
                page.click("#meetings button")
                page.wait_for_selector("text=Meeting plan saved.")
                page.click("[data-view=voice]")
                page.fill("#question", "When is Sports Day?")
                page.click("#ask")
                page.wait_for_selector("#answer >> text=" + tomorrow)
                page.select_option("#locale", "hi-IN")
                page.fill("#question", "खेल दिवस कब है")
                page.click("#ask")
                page.wait_for_selector("#answer >> text=खेल दिवस कल है")
                check_local_speech(page)
                page.evaluate("""() => {
                    familyNotices=[{...originalItems[0],title:'Annual Day',source:'School concert',
                                    tasks:[],translation:'',done:[],acknowledged:true}]
                    suggestTopics()
                }""")
                assert "Sports Day" not in page.inner_text("#topics")
                page.fill("#question", "When is Sports Day?")
                page.click("#ask")
                page.wait_for_selector("#answer >> text=matching announcement")
                assert page.locator("#answer article").count() == 0
                page.click("#topics button")
                assert page.inner_text("#answer h2") == "Annual Day"
                page.evaluate("familyNotices=[];suggestTopics()")
                assert not page.locator("#topics button").count()
                page.evaluate("familyNotices=originalItems;suggestTopics()")

                page.click("[data-view=home]")
                # A different date or section must still get its own entry.
                page.evaluate("""() => {
                    const first = familyNotices[0]
                    showBrief([{...first, deadline:'2026-12-21', event_date:'2026-12-23'},
                               {...first, id:42, section:'5B', deadline:'2026-12-23',
                                event_date:'2026-12-23', done:[0,1]}], {today:'2026-12-22', tomorrow:'2026-12-23'})
                }""")
                assert page.locator("#brief .reminder").count() == 3
                assert page.locator("#brief .late li").count() == 1
                assert page.locator("#brief li").count() == 1
                assert "5B" in page.inner_text("#brief")
                check_siblings(url, page, tomorrow)
            for width in (320, 390, 768):
                page.set_viewport_size({"width": width, "height": 844})
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.set_viewport_size({"width": 390, "height": 844})
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        os.environ.update(SCHOOL_DB=tmp + "/test.db", SCHOOL_CIRCULARS="1", SCHOOL_ADMIN_KEY="fictional",
                          SCHOOL_ENV="test", SCHOOL_DEMO_MODE="0", SCHOOL_DATABASE_BACKEND="sqlite",
                          SCHOOL_CIRCULAR_OLLAMA="0", RAG_AUTO_LOAD="0")
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config("app.main:app", log_level="error"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.1)
            assert server.started
            check("http://127.0.0.1:" + str(sock.getsockname()[1]))
            print("Mobile circular flow passed.")
        finally:
            server.should_exit = True
            thread.join(timeout=5)
