"""Opt-in, fictional-data school circular pilot."""
import hashlib
import json
import os
from datetime import date
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from . import auth, database_config, demo, staff_auth
from .circular_extract import extract, review_draft


def enabled():
    return (os.getenv("SCHOOL_CIRCULARS") == "1" and not demo.enabled()
            and os.getenv("SCHOOL_ENV", "development") in ("development", "test")
            and database_config.backend() == "sqlite")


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


Section = Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True,
                                          pattern=r"^[a-zA-Z0-9-]{1,20}$")]


class Membership(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    section: Section
    remove: bool = False


class Notice(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    section: Section
    title: str = Field(min_length=1, max_length=120)
    source: str = Field(min_length=1, max_length=20000)
    tasks: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]] = Field(max_length=30)
    deadline: date | None = None
    translation: str = Field(default="", max_length=20000)
    replaces: int | None = Field(default=None, gt=0)


class Progress(BaseModel):
    done: list[int] = Field(max_length=30)
    acknowledge: bool = False


def guard():
    if not enabled():
        raise HTTPException(404)


def router(db):
    routes = APIRouter(dependencies=[Depends(guard)], tags=["circulars"])

    @routes.get("/circulars", include_in_schema=False)
    def page():
        return FileResponse(Path(__file__).with_name("circulars.html"))

    @routes.post("/api/circulars/preview")
    def preview(authorization: str | None = Header(None), text: str = Form(""),
                language: str = Form("", pattern="^(Hindi|Kannada|Telugu|Tamil)?$"),
                file: UploadFile | None = File(None)):
        with db() as c:
            staff_auth.principal(c, authorization)
        if file and file.filename:
            data = file.file.read(5 * 1024 * 1024 + 1)
            if len(data) > 5 * 1024 * 1024:
                raise HTTPException(413, "Maximum file size is 5 MB.")
            text = extract(file.filename, data)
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
                c.execute("INSERT OR IGNORE INTO circular_groups VALUES(?,?,?)", args)
            return {"section": item.section}

    @routes.post("/api/circulars/drafts", status_code=201)
    def draft(item: Notice, authorization: str | None = Header(None)):
        with db() as c:
            user = staff_auth.principal(c, authorization)
            school = user["school_id"]
            body = item.model_dump_json()
            digest = hashlib.sha256(body.encode()).hexdigest()
            if item.replaces and not c.execute("""SELECT id FROM circulars WHERE school=? AND section=?
                    AND id=? AND published IS NOT NULL AND retired=0""",
                    (school, item.section, item.replaces)).fetchone():
                raise HTTPException(409, "Choose a current circular for this section.")
            row = c.execute("""INSERT OR IGNORE INTO circulars(school,author,section,digest,body,replaces)
                           VALUES(?,?,?,?,?,?) RETURNING id""",
                            (school, user["id"], item.section, digest, body, item.replaces)).fetchone()
            if not row:
                raise HTTPException(409, "This exact circular already exists.")
            return {"id": row["id"]}

    @routes.get("/api/circulars/staff")
    def staff_list(authorization: str | None = Header(None)):
        with db() as c:
            user = staff_auth.principal(c, authorization)
            rows = c.execute("""SELECT n.id,n.body,n.published,count(r.parent) AS total,
                coalesce(sum(r.acknowledged),0) AS acknowledged,
                (SELECT count(*) FROM circular_groups g JOIN parent_accounts p ON p.id=g.parent
                 WHERE g.school=n.school AND g.section=n.section AND p.school_id=n.school AND p.enabled=1) AS audience
                FROM circulars n LEFT JOIN circular_receipts r ON r.notice=n.id
                WHERE n.school=? AND n.retired=0 AND (?='school_admin' OR n.author=?)
                GROUP BY n.id ORDER BY n.id DESC""", (user["school_id"], user["role"], user["id"]))
            return [dict(row) | json.loads(row["body"]) for row in rows]

    @routes.post("/api/circulars/{notice}/publish")
    def publish(notice: int, authorization: str | None = Header(None)):
        with db() as c:
            user = staff_auth.principal(c, authorization, ("school_admin",))
            school = user["school_id"]
            row = c.execute("""UPDATE circulars SET publisher=?,published=CURRENT_TIMESTAMP
                WHERE school=? AND id=? AND published IS NULL RETURNING section,replaces""",
                (user["id"], school, notice)).fetchone()
            if not row:
                raise HTTPException(409, "Draft unavailable.")
            if row["replaces"] and not c.execute("""UPDATE circulars SET retired=1 WHERE school=?
                    AND id=? AND section=? AND retired=0 AND published IS NOT NULL""",
                    (school, row["replaces"], row["section"])).rowcount:
                raise HTTPException(409, "The original has already changed.")
            count = c.execute("""INSERT INTO circular_receipts(notice,parent)
                SELECT ?,p.id FROM circular_groups g JOIN parent_accounts p ON g.parent=p.id
                WHERE g.school=? AND p.school_id=? AND g.section=? AND p.enabled=1""",
                (notice, school, school, row["section"])).rowcount
            if not count:
                raise HTTPException(409, "Assign parents to this section before publishing.")
            return {"recipients": count}

    @routes.get("/api/circulars/mine")
    def mine(authorization: str | None = Header(None)):
        with db() as c:
            user = auth.parent(c, authorization)
            rows = c.execute("""SELECT n.id,n.body,n.published,r.done,r.acknowledged
                FROM circular_receipts r JOIN circulars n ON n.id=r.notice
                WHERE r.parent=? AND n.school=? AND n.published IS NOT NULL AND n.retired=0
                ORDER BY n.published DESC,n.id DESC""", (user["id"], user["school_id"]))
            return [json.loads(r["body"]) | {"id": r["id"], "published": r["published"],
                    "done": json.loads(r["done"]), "acknowledged": bool(r["acknowledged"])} for r in rows]

    @routes.put("/api/circulars/{notice}/progress")
    def progress(notice: int, item: Progress, authorization: str | None = Header(None)):
        with db() as c:
            user = auth.parent(c, authorization)
            row = c.execute("""SELECT body FROM circulars WHERE id=? AND school=?
                AND published IS NOT NULL AND retired=0""", (notice, user["school_id"])).fetchone()
            if not row or not c.execute("SELECT 1 FROM circular_receipts WHERE notice=? AND parent=?",
                                        (notice, user["id"])).fetchone():
                raise HTTPException(404, "Circular unavailable.")
            if not set(item.done) <= set(range(len(json.loads(row["body"])["tasks"]))):
                raise HTTPException(422, "Invalid task.")
            c.execute("""UPDATE circular_receipts SET done=?,acknowledged=max(acknowledged,?)
                       WHERE notice=? AND parent=?""",
                      (json.dumps(sorted(set(item.done))), int(item.acknowledge), notice, user["id"]))
            return {"saved": True}

    return routes
