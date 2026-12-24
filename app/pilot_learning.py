"""Family-only weekly review. Source dates and scores stay visible."""
import json
from datetime import timedelta
from statistics import linear_regression

from fastapi import Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .classroom import roster, today


class Plan(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    minutes: int = Field(strict=True, ge=5, le=60)
    focus: str = Field(min_length=1, max_length=120)


def insights(rows):
    series = {}
    for report in rows:
        for mark in json.loads(report["marks"]):
            series.setdefault(mark["subject"].casefold(), {})[report["assessed"]] = mark
    output = []
    for history in series.values():
        dates = sorted(history)
        latest = history[dates[-1]]
        scores = [history[d]["score"] for d in dates]
        trend = None
        if len(dates) >= 3:
            elapsed = [(d-dates[0]).days for d in dates]
            trend = round(7*linear_regression(elapsed, scores).slope, 1)
        output.append(dict(subject=latest["subject"],topic=latest.get("topic") or "",
                           score=scores[-1], assessed=dates[-1], observations=len(dates),
                           change=scores[-1]-scores[-2] if len(scores)>1 else None,
                           points_per_week=trend))
    return sorted(output,key=lambda item:item["score"])


def family(c, identity, authorization, child):
    user = identity(c, authorization)
    if user["role"] != "parent":
        raise HTTPException(403)
    student = roster(c,user).get(child)
    if not student:
        raise HTTPException(404)
    return (user["school_id"],user["id"],student["section"],student["student"])


def register(app, db, identity):
    @app.get("/api/pilot/learning/{child}")
    def review(child: int, authorization: str | None = Header(None)):
        with db() as c:
            key = family(c,identity,authorization,child)
            day = today()
            week = day-timedelta(days=day.weekday())
            records = c.execute("""SELECT assessed,marks FROM family_reports
                  WHERE school=? AND parent=? AND section=? AND student=? AND assessed<=?
                  ORDER BY assessed,id""", (*key,day))
            summary = insights(records)
            plan = c.execute("SELECT focus,minutes FROM pilot.plans WHERE child=? AND week=?",
                             (child,week)).fetchone()
            due = c.execute("""SELECT assignment,due FROM pilot.homework WHERE child=?
                AND submission IS NULL AND due BETWEEN ? AND ? ORDER BY due,id""",
                (child,day,day+timedelta(days=6))).fetchall()
            topic = (summary[0]["topic"] or summary[0]["subject"]) if summary else ""
            suggestion = due[0]["assignment"] if due else topic
            return dict(week=week,subjects=summary,due=due,plan=plan,suggestion=suggestion[:120])

    @app.put("/api/pilot/learning/{child}")
    def save(child: int, item: Plan, authorization: str | None = Header(None)):
        with db() as c:
            key = family(c,identity,authorization,child)
            day = today()
            c.execute("""INSERT INTO pilot.plans VALUES(?,?,?,?,?,?,?)
                ON CONFLICT(child,week) DO UPDATE SET minutes=excluded.minutes,focus=excluded.focus""",
                (*key[:3],child,day-timedelta(days=day.weekday()),item.minutes,item.focus))
            return {"saved":True}
