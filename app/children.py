"""School-confirmed child profiles. Class membership still controls all deliveries."""
import json
from datetime import datetime, timezone

from fastapi import Header, HTTPException
from pydantic import BaseModel, StrictBool

from . import auth


def setup(c):
    c.execute("""CREATE TABLE IF NOT EXISTS family_children(
        id INTEGER PRIMARY KEY AUTOINCREMENT, school INTEGER NOT NULL, parent INTEGER NOT NULL,
        section TEXT NOT NULL, student TEXT NOT NULL, student_code TEXT NOT NULL,
        alerts INTEGER NOT NULL DEFAULT 1 CHECK(alerts IN (0,1)),
        UNIQUE(school,parent,student_code), UNIQUE(school,parent,section,student),
        UNIQUE(school,parent,section,id),
        FOREIGN KEY(school,parent,section) REFERENCES circular_groups(school,parent,section) ON DELETE CASCADE)""")
    c.execute("""CREATE TABLE IF NOT EXISTS child_progress(
        school INTEGER NOT NULL,parent INTEGER NOT NULL,section TEXT NOT NULL,
        child INTEGER NOT NULL,notice INTEGER NOT NULL,done TEXT NOT NULL DEFAULT '[]',
        packed TEXT NOT NULL DEFAULT '[]',PRIMARY KEY(child,notice),
        FOREIGN KEY(school,parent,section,child) REFERENCES family_children(school,parent,section,id) ON DELETE CASCADE,
        FOREIGN KEY(notice,parent) REFERENCES circular_receipts(notice,parent) ON DELETE CASCADE)""")


def link(c, args, student, code):
    row = c.execute("""INSERT INTO family_children(school,parent,section,student,student_code)
        VALUES(?,?,?,?,?) ON CONFLICT DO NOTHING RETURNING id""", (*args, student, code)).fetchone()
    if not row:
        raise HTTPException(409, "Student code or class name already linked. Check the family roster.")
    # Preserve existing family progress for the first profile only.
    c.execute("""INSERT INTO child_progress(school,parent,section,child,notice,done,packed)
        SELECT n.school,r.parent,n.section,?,r.notice,r.done,r.packed
        FROM circular_receipts r JOIN circulars n ON n.id=r.notice
        WHERE n.school=? AND r.parent=? AND n.section=? AND n.retired=0
        AND NOT EXISTS (SELECT 1 FROM family_children s WHERE s.school=n.school
            AND s.parent=r.parent AND s.section=n.section AND s.id<>?)""",
        (row["id"], *args, row["id"]))


def save(c, parent, section, child, notice, field, values):
    if child is None:
        if c.execute("SELECT 1 FROM family_children WHERE parent=? AND section=?",
                     (parent, section)).fetchone():
            raise HTTPException(409, "Choose a child and try again.")
        return
    if field not in ("done", "packed"):
        raise ValueError("Unknown checklist")
    row = c.execute(f"""INSERT INTO child_progress(school,parent,section,child,notice,{field})
        SELECT s.school,s.parent,s.section,s.id,n.id,? FROM family_children s
        JOIN circulars n ON n.school=s.school AND n.section=s.section
        WHERE n.id=? AND s.id=? AND s.parent=? AND n.retired=0 AND n.published IS NOT NULL
        ON CONFLICT(child,notice) DO UPDATE SET {field}=excluded.{field} RETURNING child""",
        (json.dumps(sorted(set(values))), notice, child, parent)).fetchone()
    if not row:
        raise HTTPException(404, "Child or notice unavailable.")


def items(c, school, parent):
    rows = c.execute("""SELECT n.id,n.body,n.published,r.opened,r.acknowledged,s.id AS child,
        s.student,s.alerts,
        CASE WHEN s.id IS NULL THEN r.done ELSE coalesce(p.done,'[]') END AS done,
        CASE WHEN s.id IS NULL THEN r.packed ELSE coalesce(p.packed,'[]') END AS packed
        FROM circular_receipts r JOIN circulars n ON n.id=r.notice
        JOIN circular_groups g ON g.school=n.school AND g.parent=r.parent AND g.section=n.section
        LEFT JOIN family_children s ON s.school=g.school AND s.parent=g.parent AND s.section=g.section
        LEFT JOIN child_progress p ON p.child=s.id AND p.notice=n.id
        WHERE n.school=? AND r.parent=? AND n.published IS NOT NULL AND n.retired=0
        ORDER BY n.published DESC,n.id DESC,s.id""", (school, parent))
    for r in rows:
        stamp = r["published"]
        if isinstance(stamp, datetime):
            stamp = stamp.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        yield json.loads(r["body"]) | {
            "id": r["id"], "published": stamp, "child": r["child"], "student": r["student"],
            "alerts": r["alerts"] != 0, "done": json.loads(r["done"]), "packed": json.loads(r["packed"]),
            "opened": bool(r["opened"]), "acknowledged": bool(r["acknowledged"])}


class Alerts(BaseModel):
    enabled: StrictBool


def install(routes, db):
    @routes.get("/api/circulars/dashboard")
    def dashboard(authorization: str | None = Header(None)):
        with db() as c:
            user = auth.parent(c, authorization)
            key = (user["school_id"], user["id"])
            profiles = c.execute("""SELECT id,student,section,alerts FROM family_children
                WHERE school=? AND parent=? ORDER BY student,section""", key)
            return {"children": [dict(row) for row in profiles], "items": list(items(c, *key))}

    @routes.put("/api/circulars/children/{child}/alerts")
    def alerts(child: int, data: Alerts, authorization: str | None = Header(None)):
        with db() as c:
            user = auth.parent(c, authorization)
            if not c.execute("""UPDATE family_children SET alerts=? WHERE school=? AND parent=? AND id=?""",
                             (int(data.enabled), user["school_id"], user["id"], child)).rowcount:
                raise HTTPException(404, "Child unavailable.")
        return {"enabled": data.enabled}
