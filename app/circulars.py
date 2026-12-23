"""Opt-in, fictional-data school circular pilot."""
import hashlib
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Annotated

from . import file_scan
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from . import children, reminders, family, auth, database_config, demo, staff_auth
from .circular_extract import extract, review_draft


def enabled(postgres=False):
    return (os.getenv("SCHOOL_CIRCULARS") == "1" and not demo.enabled()
            and os.getenv("SCHOOL_ENV", "development") in ("development", "test")
            and database_config.backend() == ("postgres" if postgres else "sqlite"))


def setup(c):
    if not enabled():
        return
    c.execute("""CREATE TABLE IF NOT EXISTS circular_groups(
        school INTEGER, parent INTEGER REFERENCES parent_accounts(id), section TEXT,
        PRIMARY KEY(school,parent,section))""")
    c.execute("""CREATE TABLE IF NOT EXISTS circulars(
        id INTEGER PRIMARY KEY, school INTEGER, author INTEGER, section TEXT,
        digest TEXT, body TEXT, replaces INTEGER, publisher INTEGER,
        published TEXT, retired INTEGER DEFAULT 0, UNIQUE(school,section,digest))""")
    c.execute("""CREATE TABLE IF NOT EXISTS circular_receipts(
        notice INTEGER REFERENCES circulars(id), parent INTEGER REFERENCES parent_accounts(id),
        acknowledged INTEGER DEFAULT 0, done TEXT DEFAULT '[]', PRIMARY KEY(notice,parent))""")

    family.setup(c)
    reminders.setup(c)
    children.setup(c)
    columns = {r[1] for r in c.execute("PRAGMA table_info(circular_receipts)")}
    if "packed" not in columns:
        c.execute("ALTER TABLE circular_receipts ADD COLUMN packed TEXT NOT NULL DEFAULT '[]'")
    if "opened" not in columns:
        c.execute("ALTER TABLE circular_receipts ADD COLUMN opened INTEGER NOT NULL DEFAULT 0")


Section = Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True,
                                          pattern=r"^[a-zA-Z0-9-]{1,20}$")]


class Membership(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    section: Section
    remove: bool = False
    student: str = Field(default="", max_length=100)
    student_code: str = Field(default="", pattern=r"^[A-Za-z0-9-]{0,40}$")

    @model_validator(mode="after")
    def check_link(self):
        self.student = self.student.strip()
        if bool(self.student) != bool(self.student_code) or (self.student and self.remove):
            raise ValueError("Supply both name and student code when linking a child.")
        return self


class Notice(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    section: Section
    title: str = Field(min_length=1, max_length=120)
    source: str = Field(min_length=1, max_length=20000)
    tasks: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]] = Field(max_length=30)
    deadline: date | None = None
    translation: str = Field(default="", max_length=20000)
    replaces: int | None = Field(default=None, gt=0)


    lesson_date: date | None = None
    lesson: str = Field(default="", max_length=1500)
    event_date: date | None = None
    bring_on: date | None = None
    bag: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]] = Field(default_factory=list, max_length=30)

    @model_validator(mode="after")
    def check_bag(self):
        if "[Insert verified guidance" in self.source:
            raise ValueError("Replace the FAQ placeholder before saving.")
        if bool(self.lesson_date) != bool(self.lesson):
            raise ValueError("Supply both lesson notes and a lesson date.")
        if bool(self.bag) != bool(self.bring_on):
            raise ValueError("Supply both a school day and a packing list.")
        if len({item.casefold() for item in self.bag}) != len(self.bag):
            raise ValueError("Remove duplicate packing items.")
        return self


class Packing(BaseModel):
    child: int | None = Field(default=None, gt=0)
    packed: list[int] = Field(max_length=30)


class Progress(BaseModel):
    child: int | None = Field(default=None, gt=0)
    done: list[int] = Field(max_length=30)
    acknowledge: bool = False


def router(db, *, postgres=False, pilot_guard=None):
    def guard():
        if not (pilot_guard() if pilot_guard else enabled(postgres)):
            raise HTTPException(404)

    routes = APIRouter(dependencies=[Depends(guard)], tags=["circulars"])

    @routes.get("/circulars", include_in_schema=False)
    def page():
        if pilot_guard:
            root = Path(__file__).parent
            page = (root / "circulars.html").read_text()
            page = page.replace('<!-- public-demo -->', (root / 'pilot.html').read_text())
            page = page.replace('<!-- demo-logic -->', '<script>' + (root / 'pilot.js').read_text() + '</script>')
            panel = (root / "assistant.html").read_text().replace('<button id="askFloat"', '<button hidden id="askFloat"')
            script = (root / "assistant.js").read_text()
            return HTMLResponse(page.replace("</main>", "</main>" + panel + "<script>" + script + "</script>"))
        return FileResponse(Path(__file__).with_name("circulars.html"))

    @routes.get("/family.js", include_in_schema=False)
    def family_script():
        return FileResponse(Path(__file__).with_name("family.js"), media_type="text/javascript")

    @routes.post("/api/circulars/preview")
    def preview(authorization: str | None = Header(None), text: str = Form(""),
                ocr_language: str = Form("English", pattern="^(English|Hindi|Kannada|Telugu|Tamil)$"),
                language: str = Form("", pattern="^(Hindi|Kannada|Telugu|Tamil)?$"),
                file: UploadFile | None = File(None)):
        with db() as c:
            staff_auth.principal(c, authorization)
        if file and file.filename:
            if pilot_guard:
                raise HTTPException(403, "Text-only fictional pilot.")
            data = file.file.read(5 * 1024 * 1024 + 1)
            if len(data) > 5 * 1024 * 1024:
                raise HTTPException(413, "Maximum file size is 5 MB.")
            file_scan.check(data)
            text = extract(file.filename, data, ocr_language)
        if not 1 <= len(text.strip()) <= 20000:
            raise HTTPException(422, "Provide 1–20,000 readable characters.")
        return review_draft(text.strip(), language)

    @routes.post("/api/circulars/groups")
    def group(item: Membership, authorization: str | None = Header(None)):
        with db() as c:
            school = staff_auth.principal(c, authorization, ("school_admin",))["school_id"]
            row = c.execute("SELECT id FROM parent_accounts WHERE school_id=? AND username=? AND enabled=TRUE",
                            (school, item.username.strip().lower())).fetchone()
            if not row:
                raise HTTPException(404, "Parent account not found.")
            args = (school, row["id"], item.section)
            if item.remove:
                c.execute("DELETE FROM circular_groups WHERE school=? AND parent=? AND section=?", args)
                c.execute("""DELETE FROM circular_receipts WHERE parent=? AND notice IN
                          (SELECT id FROM circulars WHERE school=? AND section=?)""",
                          (row["id"], school, item.section))
            else:
                c.execute("INSERT INTO circular_groups VALUES(?,?,?) ON CONFLICT DO NOTHING", args)
                if item.student:
                    children.link(c, args, item.student, item.student_code.upper())
            return {"section": item.section}

    @routes.post("/api/circulars/drafts", status_code=201)
    def draft(item: Notice, authorization: str | None = Header(None)):
        return save(item, authorization)

    @routes.put("/api/circulars/drafts/{notice}")
    def edit(notice: int, item: Notice, if_match: str = Header(),
             authorization: str | None = Header(None)):
        return save(item, authorization, notice, if_match)

    def save(item, authorization, notice=None, expected=None):
        with db() as c:
            user = staff_auth.principal(c, authorization)
            school = user["school_id"]
            if pilot_guard and user["role"] == "staff":
                if not c.execute("""SELECT 1 FROM pilot.assignments
                       WHERE school=? AND teacher=? AND section=?""",
                       (school, user["id"], item.section)).fetchone():
                    raise HTTPException(403, "Class not assigned")
            payload = item.model_dump(mode="json")
            if not item.lesson:
                del payload["lesson_date"], payload["lesson"]
            if not item.event_date:
                del payload["event_date"]
            if not item.bag:
                # Keep fingerprints compatible with existing pilot notices.
                del payload["bag"], payload["bring_on"]
            body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
            digest = hashlib.sha256(body.encode()).hexdigest()
            if item.replaces and not c.execute("""SELECT id FROM circulars WHERE school=? AND section=?
                    AND id=? AND published IS NOT NULL AND retired=0""",
                    (school, item.section, item.replaces)).fetchone():
                raise HTTPException(409, "Choose a current circular for this section.")
            if notice is not None:
                if item.replaces == notice:
                    raise HTTPException(409, "A draft cannot replace itself.")
                if c.execute("""SELECT id FROM circulars WHERE school=? AND section=?
                             AND digest=? AND id<>?""", (school, item.section, digest, notice)).fetchone():
                    raise HTTPException(409, "This exact circular already exists.")
                changed = c.execute("""UPDATE circulars SET section=?,digest=?,body=?,replaces=?
                    WHERE school=? AND id=? AND digest=? AND published IS NULL AND retired=0
                    AND (author=? OR ?='school_admin')""",
                    (item.section, digest, body, item.replaces, school, notice, expected,
                     user["id"], user["role"])).rowcount
                if not changed:
                    raise HTTPException(409, "Draft changed, unavailable or duplicate. Refresh before editing.")
                return {"id": notice}
            row = c.execute("""INSERT INTO circulars(school,author,section,digest,body,replaces)
                           VALUES(?,?,?,?,?,?) ON CONFLICT DO NOTHING RETURNING id""",
                            (school, user["id"], item.section, digest, body, item.replaces)).fetchone()
            if not row:
                raise HTTPException(409, "This exact circular already exists.")
            return {"id": row["id"]}

    @routes.delete("/api/circulars/drafts/{notice}")
    def discard(notice: int, if_match: str = Header(), authorization: str | None = Header(None)):
        with db() as c:
            user = staff_auth.principal(c, authorization, ("school_admin",))
            changed = c.execute("""UPDATE circulars SET retired=1,digest=NULL
                WHERE school=? AND id=? AND digest=? AND published IS NULL AND retired=0""",
                (user["school_id"], notice, if_match)).rowcount
            if not changed:
                raise HTTPException(409, "Draft unavailable or changed.")
            return {"discarded": notice}

    @routes.get("/api/circulars/staff")
    def staff_list(authorization: str | None = Header(None)):
        with db() as c:
            user = staff_auth.principal(c, authorization)
            assignment = ""
            if pilot_guard and user["role"] == "staff":
                assignment = """ AND EXISTS (SELECT 1 FROM pilot.assignments a WHERE a.school=n.school
                               AND a.teacher=n.author AND a.section=n.section) """
            rows = c.execute("""SELECT n.id,n.body,n.digest,n.published,coalesce(sum(r.opened),0) AS opened,count(r.parent) AS total,
                coalesce(sum(r.acknowledged),0) AS acknowledged,
                (SELECT count(*) FROM circular_groups g JOIN parent_accounts p ON p.id=g.parent
                 WHERE g.school=n.school AND g.section=n.section AND p.school_id=n.school AND p.enabled=TRUE) AS audience
                FROM circulars n LEFT JOIN circular_receipts r ON r.notice=n.id
                WHERE n.school=? AND n.retired=0 AND (?='school_admin' OR n.author=?)
                """ + assignment + """ GROUP BY n.id ORDER BY n.id DESC""", (user["school_id"], user["role"], user["id"]))
            return [dict(row) | json.loads(row["body"]) for row in rows]

    @routes.post("/api/circulars/{notice}/publish")
    def publish(notice: int, if_match: str = Header(), authorization: str | None = Header(None)):
        with db() as c:
            user = staff_auth.principal(c, authorization, ("school_admin",))
            school = user["school_id"]
            row = c.execute("""UPDATE circulars SET publisher=?,published=CURRENT_TIMESTAMP
                WHERE school=? AND id=? AND published IS NULL AND retired=0 AND digest=? RETURNING section,replaces""",
                (user["id"], school, notice, if_match)).fetchone()
            if not row:
                raise HTTPException(409, "Draft unavailable.")
            if row["replaces"] and not c.execute("""UPDATE circulars SET retired=1 WHERE school=?
                    AND id=? AND section=? AND retired=0 AND published IS NOT NULL""",
                    (school, row["replaces"], row["section"])).rowcount:
                raise HTTPException(409, "The original has already changed.")
            columns = "notice,parent,school,section" if postgres else "notice,parent"
            values = "?,p.id,g.school,g.section" if postgres else "?,p.id"
            count = c.execute(f"""INSERT INTO circular_receipts({columns})
                SELECT {values} FROM circular_groups g JOIN parent_accounts p ON g.parent=p.id
                WHERE g.school=? AND p.school_id=? AND g.section=? AND p.enabled=TRUE""",
                (notice, school, school, row["section"])).rowcount
            if not count:
                raise HTTPException(409, "Assign parents to this section before publishing.")
            return {"recipients": count}

    @routes.get("/api/circulars/reminders")
    def preferences(authorization: str | None = Header(None)):
        with db() as c:
            return reminders.read(c, auth.parent(c, authorization))

    @routes.put("/api/circulars/reminders")
    def update_preferences(prefs: reminders.Preferences, authorization: str | None = Header(None)):
        with db() as c:
            reminders.save(c, auth.parent(c, authorization), prefs)
        return prefs

    @routes.get("/api/circulars/mine")
    def mine(authorization: str | None = Header(None)):
        with db() as c:
            user = auth.parent(c, authorization)
            rows = c.execute("""SELECT n.id,n.body,n.published,r.done,r.packed,r.opened,r.acknowledged
                FROM circular_receipts r JOIN circulars n ON n.id=r.notice
                WHERE r.parent=? AND n.school=? AND n.published IS NOT NULL AND n.retired=0
                ORDER BY n.published DESC,n.id DESC""", (user["id"], user["school_id"]))
            return [json.loads(r["body"]) | {"id": r["id"], "published": (r["published"].astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
                        if isinstance(r["published"], datetime) else r["published"]),
                    "packed": json.loads(r["packed"]), "opened": bool(r["opened"]),
                    "done": json.loads(r["done"]), "acknowledged": bool(r["acknowledged"])} for r in rows]

    def current(c, notice, authorization):
        user = auth.parent(c, authorization)
        row = c.execute("""SELECT n.body FROM circulars n JOIN circular_receipts r ON n.id=r.notice
            WHERE n.id=? AND n.school=? AND r.parent=? AND n.published IS NOT NULL AND n.retired=0""",
            (notice, user["school_id"], user["id"])).fetchone()
        if not row:
            raise HTTPException(404, "Circular unavailable.")
        return user["id"], json.loads(row["body"])

    @routes.put("/api/circulars/{notice}/opened")
    def opened(notice: int, authorization: str | None = Header(None)):
        with db() as c:
            parent, _ = current(c, notice, authorization)
            c.execute("UPDATE circular_receipts SET opened=1 WHERE notice=? AND parent=?", (notice, parent))
            return {"opened": True}

    @routes.put("/api/circulars/{notice}/bag")
    def pack(notice: int, item: Packing, authorization: str | None = Header(None)):
        with db() as c:
            parent, body = current(c, notice, authorization)
            if not body.get("bag") or not set(item.packed) <= set(range(len(body["bag"]))):
                raise HTTPException(422, "Invalid packing list.")
            children.save(c, parent, body["section"], item.child, notice, "packed", item.packed)
            if item.child is not None:
                return {"saved": True}
            c.execute("UPDATE circular_receipts SET packed=? WHERE notice=? AND parent=?",
                      (json.dumps(sorted(set(item.packed))), notice, parent))
            return {"saved": True}

    @routes.put("/api/circulars/{notice}/progress")
    def progress(notice: int, item: Progress, authorization: str | None = Header(None)):
        with db() as c:
            parent, body = current(c, notice, authorization)
            if not set(item.done) <= set(range(len(body["tasks"]))):
                raise HTTPException(422, "Invalid task.")
            children.save(c, parent, body["section"], item.child, notice, "done", item.done)
            if item.child is not None:
                if item.acknowledge:
                    c.execute("UPDATE circular_receipts SET acknowledged=1 WHERE notice=? AND parent=?", (notice, parent))
                return {"saved": True}
            c.execute("""UPDATE circular_receipts SET done=?,acknowledged=CASE WHEN ?=1 THEN 1 ELSE acknowledged END
                       WHERE notice=? AND parent=?""",
                      (json.dumps(sorted(set(item.done))), int(item.acknowledge), notice, parent))
            return {"saved": True}

    children.install(routes, db)
    family.install(routes, db, postgres=postgres, assigned_only=bool(pilot_guard))
    return routes
