import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import main


class CircularFlow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for context in (patch.object(main, "DB", tmp.name + "/test.db"),
                        patch.dict(os.environ, SCHOOL_CIRCULARS="1", SCHOOL_ENV="test",
                                   SCHOOL_ADMIN_KEY="fictional", SCHOOL_DEMO_MODE="0",
                                   SCHOOL_DATABASE_BACKEND="sqlite")):
            context.start()
            self.addCleanup(context.stop)
        main.setup()
        self.client = TestClient(main.app)
        self.addCleanup(self.client.close)
        with main.db() as c:
            c.execute("INSERT INTO schools(id,slug,name) VALUES(2,'east','East')")
        self.admin = self.account("director", "school_admin")
        self.teacher = self.account("teacher", "staff")
        self.parent = self.account("family", "parent")
        self.other = self.account("second", "parent")
        self.body = dict(title="Sports Day", source="Bring shoes", tasks=["Bring shoes"],
                         section="5a", deadline="2027-01-15")

    def account(self, name, role, school=1):
        base = "/api/auth" if role == "parent" else "/api/staff-auth"
        creds = dict(username=name, password="Fictional#12345")
        obj = dict(creds, display_name=name, school_id=school)
        if role != "parent":
            obj["role"] = role
        result = self.client.post(base + ("/parents" if role == "parent" else "/accounts"),
                                  json=obj, headers={"X-Admin-Key": "fictional"})
        self.assertEqual(result.status_code, 201, result.text)
        result = self.client.post(base + "/login", json=creds)
        self.assertEqual(result.status_code, 200, result.text)
        return {"Authorization": "Bearer " + result.json()["access_token"]}

    def call(self, method, path, headers, code=200, **kwargs):
        if path.endswith("/publish") and "If-Match" not in headers:
            headers = dict(headers, **{"If-Match": self.call("GET", "staff", self.admin)[0]["digest"]})
        res = self.client.request(method, "/api/circulars/" + path, headers=headers, **kwargs)
        self.assertEqual(res.status_code, code, res.text)
        return res.json()

    def test_evening_reminders(self):
        from datetime import datetime
        from scripts.family_reminders import INDIA, run
        from app.reminders import Preferences, upcoming

        today = datetime(2027, 1, 14, 18, tzinfo=INDIA)
        contacts = {"1:1": {"email": "test@example.invalid", "whatsapp": "10000000000"}}
        sent = []

        def send(channel, address):
            sent.append(channel)
            if channel == "whatsapp":
                raise TimeoutError()

        self.call("GET", "reminders", self.teacher, 401)
        self.call("PUT", "reminders", self.parent, 422, json={"hour": 21})
        self.call("PUT", "reminders", self.parent, 422, json={"parent": 2})
        self.call("POST", "groups", self.admin, json=dict(username="family", section="5A"))
        self.call("POST", "groups", self.admin, json=dict(username="second", section="5B"))
        notice = dict(self.body, event_date="2027-01-15", bring_on="2027-01-15", bag=["Bottle"])
        self.call("POST", "drafts", self.admin, 201, json=notice)
        self.call("POST", "1/publish", self.admin)
        self.assertFalse(run(main.db, today, contacts, send)["eligible"])
        settings = dict(email=True, whatsapp=True)
        self.call("PUT", "reminders", self.parent, json=settings)
        self.assertFalse(self.call("GET", "reminders", self.other)["email"])
        self.call("PUT", "reminders", self.other, json=settings)
        with main.db() as c:
            self.assertEqual(upcoming(c, 1, 1, Preferences(), today.date()),
                             [(1, ["event", "deadline", "packing"])])
            self.assertFalse(upcoming(c, 2, 1, Preferences(), today.date()))
            self.assertFalse(upcoming(c, 1, 2, Preferences(), today.date()))
        for hour in (17, 21):
            self.assertFalse(run(main.db, today.replace(hour=hour), contacts, send)["eligible"])
        self.assertEqual(run(main.db, today, {}, send)["unavailable"], 2)
        self.assertEqual(run(main.db, today, contacts)["eligible"], 2)
        report = run(main.db, today, contacts, send)
        self.assertEqual((report["accepted"], report["uncertain"]), (1, 1))
        run(main.db, today, contacts, send)
        self.assertEqual(sent, ["email", "whatsapp"])
        self.call("PUT", "1/bag", self.parent, json={"packed": [0]})
        self.call("PUT", "1/progress", self.parent, json=dict(done=[0], acknowledge=False))
        with main.db() as c:
            self.assertFalse(upcoming(c, 1, 1, Preferences(events=False), today.date()))
        self.call("POST", "groups", self.admin, json=dict(username="family", section="5A", remove=True))
        with main.db() as c:
            self.assertFalse(upcoming(c, 1, 1, Preferences(), today.date()))

    def test_sibling_dashboard(self):
        from datetime import date
        from app.reminders import Preferences, upcoming

        link = dict(username="family", section="5A", student="Aanya", student_code="S-1")
        self.call("POST", "groups", self.teacher, 403, json=link)
        self.call("POST", "groups", self.parent, 401, json=link)
        other_admin = self.account("eastadmin", "school_admin", 2)
        self.call("POST", "groups", other_admin, 404, json=link)
        self.call("POST", "groups", self.admin, json=link)
        self.call("POST", "groups", self.admin, 409, json=dict(link, section="6B"))
        self.call("POST", "groups", self.admin, json=dict(link, student="Ira", student_code="S-2"))
        self.call("POST", "groups", self.admin, json=dict(link, section="2B", student="Arun", student_code="S-3"))
        self.call("POST", "groups", self.admin, json=dict(link, username="second", student="Zoe", student_code="S-4"))
        for i, section in enumerate(["5A", "2B"], 1):
            notice = dict(self.body, section=section, title=section+" Maths exam",
                          bag=["Pencil"], bring_on=self.body["deadline"])
            self.call("POST", "drafts", self.teacher, 201, json=notice)
            self.call("POST", f"{i}/publish", self.admin)
        def board(headers):
            return self.call("GET", "dashboard", headers)
        ids = {s["student"]: s["id"] for s in board(self.parent)["children"]}
        self.assertEqual(set(ids), {"Aanya", "Ira", "Arun"})
        self.assertEqual([x["student"] for x in board(self.other)["items"]], ["Zoe"])
        done = dict(child=ids["Aanya"], done=[0], acknowledge=True)
        self.call("PUT", "1/progress", self.other, 404, json=done)
        self.call("PUT", "2/progress", self.parent, 404, json=done)
        self.call("PUT", "1/progress", self.parent, 409, json=dict(done=[0]))
        self.call("PUT", "1/progress", self.parent, json=done)
        self.call("PUT", "1/bag", self.parent, json=dict(child=ids["Aanya"], packed=[0]))
        rows = {x["student"]: x for x in board(self.parent)["items"]}
        self.assertEqual(rows["Aanya"]["done"], [0])
        self.assertEqual(rows["Aanya"]["packed"], [0])
        self.assertTrue(rows["Ira"]["acknowledged"])
        self.assertFalse(rows["Ira"]["done"] or rows["Ira"]["packed"])
        for name in ["Ira", "Arun"]:
            path = f"children/{ids[name]}/alerts"
            self.call("PUT", path, self.other, 404, json=dict(enabled=False))
            self.call("PUT", path, self.parent, json=dict(enabled=False))
        with main.db() as c:
            self.assertFalse(upcoming(c, 1, 1, Preferences(), date(2027, 1, 14)))
        report = dict(username="family", section="5A", student="Aanya", term="T1",
                      assessed="2027-01-01", marks=[dict(subject="Maths", score=90)])
        self.call("POST", "reports", self.admin, 409, json=dict(report, student_code="S-2"))
        self.call("POST", "reports", self.admin, 201, json=dict(report, student_code="S-1"))
        self.call("POST", "groups", self.admin, json=dict(username="family", section="5A", remove=True))
        self.assertEqual([x["student"] for x in board(self.parent)["children"]], ["Arun"])
        self.assertFalse(self.call("GET", "reports", self.parent))
        self.assertEqual(len(board(self.other)["children"]), 1)

    def test_publication(self):
        other_admin = self.account("another", "school_admin", 2)
        group = dict(username="family", section="5A")
        self.call("POST", "groups", other_admin, 404, json=group)
        self.call("POST", "groups", self.teacher, 403, json=group)
        self.call("POST", "drafts", self.parent, 401, json=self.body)
        self.call("POST", "drafts", self.teacher, 201, json=self.body)
        self.call("POST", "drafts", self.teacher, 409, json=self.body)
        self.assertEqual(self.call("GET", "staff", other_admin), [])
        self.call("POST", "1/publish", self.teacher, 403)
        self.call("POST", "1/publish", self.admin, 409)
        self.call("POST", "groups", self.admin, json=group)
        self.call("POST", "groups", self.admin, json=dict(username="second", section="5B"))
        self.assertFalse(self.call("GET", "mine", self.parent))
        self.call("POST", "1/publish", other_admin, 409)
        self.call("POST", "1/publish", self.admin)
        self.call("POST", "1/publish", self.admin, 409)
        self.assertFalse(self.call("GET", "mine", self.other))
        self.call("PUT", "1/progress", self.other, 404, json={"done": []})
        self.call("PUT", "1/progress", self.parent, 422, json={"done": [1]})
        self.call("PUT", "1/progress", self.parent, json={"done": [0], "acknowledge": True})
        self.assertEqual(self.call("GET", "mine", self.parent)[0]["done"], [0])
        self.assertEqual(self.call("GET", "staff", self.admin)[0]["acknowledged"], 1)
        self.call("POST", "drafts", self.admin, 201, json=dict(self.body, replaces=1, title="Updated"))
        self.call("POST", "2/publish", self.admin)
        self.assertEqual([n["id"] for n in self.call("GET", "mine", self.parent)], [2])
        self.call("POST", "groups", self.admin, json=dict(group, remove=True))
        self.assertFalse(self.call("GET", "mine", self.parent))

    def test_preview(self):
        data = {"text": "Sports Day\nPay ₹500 by 10 January 2027\nBring shoes"}
        self.call("POST", "preview", {}, 401, data=data)
        result = self.call("POST", "preview", self.teacher, data=data)
        self.assertEqual(result["dates"], ["10 January 2027"])
        self.assertEqual(result["amounts"], ["₹500"])
        self.assertEqual(len(result["tasks"]), 2)
        self.call("POST", "preview", self.teacher, 415, files={"file": ("fake.pdf", b"bad")})
        self.call("POST", "preview", self.teacher, 413, files={"file": ("big.png", b"x"*5300000)})
        for settings in [dict(SCHOOL_ENV="production"), dict(SCHOOL_CIRCULARS="0"),
                         dict(SCHOOL_DATABASE_BACKEND="postgres"), dict(SCHOOL_DEMO_MODE="1")]:
            with patch.dict(os.environ, **settings):
                self.call("GET", "staff", self.admin, 404)

    def test_model_review(self):
        import json
        with patch.dict(os.environ, SCHOOL_CIRCULAR_OLLAMA="1"), patch("httpx.post") as post:
            post.return_value.json.return_value = {"response": json.dumps({
                "tasks": ["Bring shoes", "Pay a made-up fee"], "translation": "जूते लाएँ"})}
            data = {"language": "Hindi", "text": "Sports Day\nBring shoes"}
            preview = self.call("POST", "preview", self.teacher, data=data)
            self.assertEqual(preview["tasks"], ["Bring shoes"])
            self.assertIn("जूते", preview["translation"])
            post.return_value.json.return_value = {"response": "invalid"}
            self.assertEqual(self.call("POST", "preview", self.teacher, data=data)["method"],
                             "Keyword suggestions")
        self.assertEqual(self.client.get("/circulars").status_code, 200)
        self.assertIn('/circulars', self.client.get("/").text)

    def test_review_version_and_discard(self):
        self.call("POST", "drafts", self.teacher, 201, json=self.body)
        old = self.call("GET", "staff", self.admin)[0]["digest"]
        admin = {**self.admin, "If-Match": old}
        another = self.account("outside", "school_admin", 2)
        updated = dict(self.body, title="New date")
        self.call("PUT", "drafts/1", {**another, "If-Match": old}, 409, json=updated)
        self.call("PUT", "drafts/1", admin, json=updated)
        self.call("POST", "groups", self.admin, json=dict(username="family", section="5A"))
        self.call("POST", "1/publish", admin, 409)
        self.call("DELETE", "drafts/1", admin, 409)
        self.call("PUT", "drafts/1", admin, 409, json=self.body)
        new = self.call("GET", "staff", self.admin)[0]["digest"]
        self.call("DELETE", "drafts/1", {**self.teacher, "If-Match": new}, 403)
        self.call("DELETE", "drafts/1", {**self.admin, "If-Match": new})
        self.assertFalse(self.call("GET", "staff", self.admin))
        self.call("POST", "1/publish", {**self.admin, "If-Match": new}, 409)
        self.call("POST", "drafts", self.teacher, 201, json=updated)

    def test_school_bag_and_opened(self):
        body = dict(self.body, bag=["Shoes", "Cap"])
        self.call("POST", "drafts", self.teacher, 422, json=body)
        body["bring_on"] = "2027-01-16"
        self.call("POST", "drafts", self.teacher, 422, json=dict(body, bag=["Cap", "cap"]))
        self.call("POST", "drafts", self.teacher, 201, json=body)
        self.call("POST", "groups", self.admin, json=dict(username="family", section="5A"))
        self.call("POST", "groups", self.admin, json=dict(username="second", section="5B"))
        self.call("POST", "1/publish", self.admin)
        for user in (self.other, self.account("outsider", "parent", 2)):
            self.call("PUT", "1/bag", user, 404, json={"packed": [0]})
            self.call("PUT", "1/opened", user, 404)
        self.call("PUT", "1/bag", self.parent, 422, json={"packed": [-1]})
        self.call("PUT", "1/bag", self.parent, json={"packed": [1]})
        self.call("PUT", "1/opened", self.parent)
        mine = self.call("GET", "mine", self.parent)[0]
        self.assertEqual(mine["packed"], [1])
        self.assertEqual(mine["done"], [])
        self.assertFalse(mine["acknowledged"])
        self.assertEqual(self.call("GET", "staff", self.admin)[0]["opened"], 1)
        self.call("POST", "drafts", self.teacher, 201, json=dict(body, replaces=1, bag=["Hat"]))
        self.call("POST", "2/publish", self.admin)
        self.call("PUT", "1/bag", self.parent, 404, json={"packed": [0]})
        self.assertEqual(self.call("GET", "mine", self.parent)[0]["packed"], [])

    def test_reports_and_private_meetings(self):
        another = self.account("eastadmin", "school_admin", 2)
        group = dict(username="family", section="5A")
        report = dict(**group, term="Term 1", student="Sample", assessed="2026-08-01",
                      marks=[dict(subject="Maths", score=72, topic="Fractions"),
                             dict(subject="English", score=88)])
        self.call("POST", "reports", self.teacher, 403, json=report)
        self.call("POST", "reports", self.admin, 409, json=report)
        self.call("POST", "groups", self.admin, json=group)
        self.call("POST", "reports", another, 409, json=report)
        self.call("POST", "reports", self.admin, 409, json=dict(report, section="5B"))
        self.call("POST", "reports", self.admin, 201, json=report)
        self.call("POST", "reports", self.admin, 409, json=report)
        self.call("POST", "reports", self.admin, 422, json=dict(report, marks=report["marks"]*2))
        self.call("POST", "reports", self.admin, 422,
                  json=dict(report, marks=[dict(subject="Maths", score=101)]))
        report.update(term="Term 2", assessed="2026-11-01")
        report["marks"][0]["score"] = 80
        self.call("POST", "reports", self.admin, 201, json=report)
        latest = self.call("GET", "reports", self.parent)[0]
        self.assertEqual((latest["average"], latest["change"]), (84, 4))
        self.assertIn("Fractions", latest["practice"])
        plan = dict(questions=["Which exercises?"], notes="Personal note")
        self.call("PUT", "reports/2/meeting", self.parent, json=plan)
        for user in (self.other, self.account("eastparent", "parent", 2)):
            self.assertEqual(self.call("GET", "reports", user), [])
            self.call("PUT", "reports/2/meeting", user, 404, json=plan)
        self.assertEqual(self.call("GET", "reports", self.parent)[0]["meeting"]["notes"], "Personal note")
        self.call("POST", "groups", self.admin, json=dict(group, remove=True))
        self.assertEqual(self.call("GET", "reports", self.parent), [])

    def test_inbox_and_lesson_validation(self):
        self.call("GET", "insights", self.teacher, 403)
        self.call("GET", "insights", self.parent, 401)
        self.call("POST", "drafts", self.teacher, 422, json=dict(self.body, lesson="Read chapter 4"))
        self.call("POST", "drafts", self.teacher, 201, json=dict(
            self.body, lesson="Read chapter 4", lesson_date="2026-12-18", event_date="2026-12-22"))
        with main.db() as c:
            c.executemany("INSERT INTO escalations(school_id,parent_id,question) VALUES(?,?,?)",
                          [(1, 1, "Private fee question"), (2, 1, "Bus route?"), (1, None, "Uniform?")])
            c.execute("""INSERT INTO escalations(school_id,parent_id,question,created_at)
                         VALUES(1,1,'Transport',datetime('now','-8 days'))""")
        data = self.call("GET", "insights", self.admin)
        self.assertEqual(data["topics"], {"Fees": 1})
        self.assertNotIn("Private", str(data))
