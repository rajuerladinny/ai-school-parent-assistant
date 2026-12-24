"""School pilot class register. Resolve each child against the current session."""
from datetime import date, datetime
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field


class Entry(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    child: int = Field(gt=0)
    day: date


class Attendance(Entry):
    status: Literal["Present", "Absent", "Late"]


class Assignment(Entry):
    assignment: str = Field(min_length=1, max_length=500)


class Response(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=1000)


def roster(c, user):
    sql = """SELECT f.id,f.parent,f.section,f.student FROM family_children f
        JOIN parent_accounts p ON p.id=f.parent AND p.school_id=f.school
        WHERE f.school=? AND p.enabled"""
    params = [user["school_id"]]
    if user["role"] == "parent":
        sql += " AND f.parent=?"
        params.append(user["id"])
    elif user["role"] == "staff":
        sql += """ AND EXISTS(SELECT 1 FROM pilot.assignments a WHERE a.school=f.school
                     AND a.teacher=? AND a.section=f.section)"""
        params.append(user["id"])
    elif user["role"] != "school_admin":
        raise HTTPException(403)
    return {r["id"]: r for r in c.execute(sql+" ORDER BY f.section,f.student,f.id", params)}


def target(c, user, child):
    if user["role"] == "parent":
        raise HTTPException(403)
    row = roster(c, user).get(child)
    if not row:
        raise HTTPException(404, "Student unavailable")
    return (user["school_id"], row["parent"], row["section"], child)


def today():
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()


def register(app, db, identity):
    @app.get("/api/pilot/classroom")
    def classroom(authorization: str | None = Header(None)):
        with db() as c:
            user = identity(c, authorization)
            children = roster(c, user)
            params = (user["school_id"], list(children))
            attendance = c.execute("""SELECT child,day,status FROM pilot.attendance WHERE school=?
                AND child=ANY(?) AND day>=?::date-30 ORDER BY day DESC,child""", (*params,today())).fetchall()
            homework = c.execute("""SELECT id,child,due,assignment,submission,feedback FROM pilot.homework
                WHERE school=? AND child=ANY(?) ORDER BY due DESC,id DESC""", params).fetchall()
            return dict(today=today(), students=[dict(id=r["id"],name=r["student"],section=r["section"])
                        for r in children.values()], attendance=attendance, homework=homework)

    @app.post("/api/pilot/attendance")
    def mark(item: Attendance, authorization: str | None = Header(None)):
        with db() as c:
            user = identity(c, authorization)
            args = target(c, user, item.child)
            if not 0 <= (today()-item.day).days <= 30:
                raise HTTPException(422, "Select today or the previous 30 days.")
            c.execute("""INSERT INTO pilot.attendance VALUES(?,?,?,?,?,?,?)
                ON CONFLICT(child,day) DO UPDATE SET status=excluded.status,author=excluded.author""",
                (*args, item.day, item.status, user["id"]))
            return {"saved":True}

    @app.post("/api/pilot/homework")
    def assign(item: Assignment, authorization: str | None = Header(None)):
        with db() as c:
            user = identity(c, authorization)
            args = target(c, user, item.child)
            if not 0 <= (item.day-today()).days <= 365:
                raise HTTPException(422, "Choose a due date within the next year.")
            row = c.execute("""INSERT INTO pilot.homework(school,parent,section,child,due,assignment,author)
                VALUES(?,?,?,?,?,?,?) ON CONFLICT DO NOTHING RETURNING id""",
                (*args, item.day, item.assignment, user["id"])).fetchone()
            if not row:
                raise HTTPException(409, "Already assigned.")
            return {"id":row[0]}

    @app.post("/api/pilot/homework/{task}")
    def respond(task: int, item: Response, authorization: str | None = Header(None)):
        with db() as c:
            user = identity(c, authorization)
            ids = list(roster(c, user))
            if user["role"] == "parent":
                update = "submission=? WHERE submission IS NULL"
            else:
                update = "feedback=? WHERE submission IS NOT NULL AND feedback IS NULL"
            row = c.execute("UPDATE pilot.homework SET "+update+
                " AND school=? AND child=ANY(?) AND id=? RETURNING id",
                (item.text, user["school_id"], ids, task)).fetchone()
            if not row:
                raise HTTPException(404, "Task unavailable or already updated.")
            return {"saved":True}
