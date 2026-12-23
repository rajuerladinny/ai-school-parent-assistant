"""Fictional-data family features under the circular pilot's access guard."""
import json
import re
from collections import Counter
from datetime import date
from typing import Annotated

from fastapi import Header, HTTPException
from pydantic import BaseModel, Field, StringConstraints, model_validator

from . import auth, staff_auth

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class Mark(BaseModel):
    subject: Label
    score: int = Field(ge=0, le=100, strict=True)
    topic: str = Field(default="", max_length=120)


class Report(BaseModel):
    username: Label
    section: str = Field(pattern=r"^[a-zA-Z0-9-]{1,20}$")
    student: Label
    student_code: str = Field(default="", max_length=40)
    term: Label
    assessed: date
    marks: list[Mark] = Field(min_length=1, max_length=15)

    @model_validator(mode="after")
    def distinct(self):
        if len({m.subject.casefold() for m in self.marks}) != len(self.marks):
            raise ValueError("Enter each subject once.")
        return self


class Meeting(BaseModel):
    questions: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1,
                                                     max_length=350)]] = Field(max_length=15)
    meeting_date: date | None = None
    notes: str = Field(default="", max_length=1500)


def setup(c):
    c.execute("""CREATE TABLE IF NOT EXISTS family_reports(
        id INTEGER PRIMARY KEY, school INTEGER NOT NULL, parent INTEGER NOT NULL,
        section TEXT NOT NULL, student TEXT NOT NULL, term TEXT NOT NULL,
        assessed TEXT NOT NULL, marks TEXT NOT NULL, author INTEGER NOT NULL,
        meeting TEXT, UNIQUE(school,parent,section,student,term),
        FOREIGN KEY(school,parent,section) REFERENCES circular_groups(school,parent,section)
        ON DELETE CASCADE)""")


def analyse(rows):
    history = {}
    result = []
    for r in rows:
        marks = json.loads(r["marks"])
        key = (r["section"], r["student"])
        previous = history.get(key)
        scores = {m["subject"].casefold(): m["score"] for m in marks}
        mean = sum(scores.values()) / len(scores)
        change = None
        if previous and previous.keys() == scores.keys():
            change = round(mean - sum(previous.values()) / len(previous), 1)
        history[key] = scores
        best = max(marks, key=lambda m: m["score"])
        focus = min(marks, key=lambda m: m["score"])
        topic = focus["topic"].strip() or focus["subject"]
        questions = [f"Which {topic} exercises would help at home?",
                     f"What has worked well in {best['subject']}?",
                     "What should we check together at the next meeting?"]
        result.append({"id": r["id"], "student": r["student"], "section": r["section"],
                       "term": r["term"], "assessed": r["assessed"], "marks": marks,
                       "average": round(mean, 1), "change": change, "strongest": best["subject"],
                       "practice": f"Review {topic} for 10 minutes. Try three questions and note any difficulties.",
                       "meeting": json.loads(r["meeting"]) if r["meeting"] else
                                  {"questions": questions, "meeting_date": None, "notes": ""}})
    return result[::-1]


TOPICS = {
    "Fees": r"\b(fees?|payments?|refunds?|tuition|paid)\b",
    "Transport": r"\b(bus(es)?|routes?|transport|pickup|dropoff)\b",
    "Uniform": r"\b(uniforms?|dress|shoes)\b",
    "Assessments": r"\b(exams?|tests?|marks?|grades?|results?)\b",
    "Attendance": r"\b(attendance|absen\w*|leave)\b",
}


def install(routes, db, *, postgres=False, assigned_only=False):
    @routes.post("/api/circulars/reports", status_code=201)
    def publish_report(item: Report, authorization: str | None = Header(None)):
        with db() as c:
            roles = ("school_admin", "staff") if assigned_only else ("school_admin",)
            user = staff_auth.principal(c, authorization, roles)
            section = item.section.upper()
            if assigned_only and user["role"] == "staff":
                if not c.execute("SELECT 1 FROM pilot.assignments WHERE school=? AND teacher=? AND section=?",
                                 (user["school_id"], user["id"], section)).fetchone():
                    raise HTTPException(403, "Class not assigned")
            if assigned_only and not item.student_code:
                raise HTTPException(422, "Supply the verified student code.")
            links = c.execute("""SELECT s.student,s.student_code FROM family_children s
                JOIN parent_accounts p ON p.id=s.parent AND p.school_id=s.school
                WHERE s.school=? AND s.section=? AND p.username=?""",
                (user["school_id"], section, item.username.lower())).fetchall()
            if (links or item.student_code) and not any(
                r["student"] == item.student and r["student_code"] == item.student_code.strip().upper()
                for r in links
            ):
                raise HTTPException(409, "Check the linked student name, code and class.")
            row = c.execute("""INSERT INTO family_reports
                (school,parent,section,student,term,assessed,marks,author)
                SELECT g.school,p.id,g.section,?,?,?,?,? FROM circular_groups g
                JOIN parent_accounts p ON p.id=g.parent AND p.school_id=g.school
                WHERE g.school=? AND g.section=? AND p.username=? AND p.enabled=TRUE
                ON CONFLICT DO NOTHING RETURNING id""",
                (item.student, item.term, item.assessed.isoformat(),
                 json.dumps([m.model_dump() for m in item.marks]), user["id"],
                 user["school_id"], section, item.username.lower())).fetchone()
            if not row:
                raise HTTPException(409, "Verify the parent and section, or check for an existing term.")
            return {"id": row["id"]}

    @routes.get("/api/circulars/reports")
    def reports(authorization: str | None = Header(None)):
        with db() as c:
            user = auth.parent(c, authorization)
            return analyse(c.execute("""SELECT * FROM family_reports WHERE school=? AND parent=?
                                       ORDER BY assessed,id""", (user["school_id"], user["id"])))

    @routes.put("/api/circulars/reports/{report}/meeting")
    def meeting(report: int, item: Meeting, authorization: str | None = Header(None)):
        with db() as c:
            user = auth.parent(c, authorization)
            if not c.execute("""UPDATE family_reports SET meeting=?
                    WHERE id=? AND school=? AND parent=?""",
                    (item.model_dump_json(), report, user["school_id"], user["id"])).rowcount:
                raise HTTPException(404, "Report unavailable.")
            return {"saved": True}

    @routes.get("/api/circulars/insights")
    def insights(authorization: str | None = Header(None)):
        with db() as c:
            school = staff_auth.principal(c, authorization, ("school_admin",))["school_id"]
            counts = Counter()
            cutoff = "CURRENT_TIMESTAMP - INTERVAL '7 days'" if postgres else "datetime('now','-7 days')"
            stamp = "created_at" if postgres else "datetime(created_at)"
            for row in c.execute(f"""SELECT question FROM escalations WHERE school_id=?
                    AND parent_id IS NOT NULL AND {stamp}>={cutoff}""", (school,)):
                counts[next((k for k, pattern in TOPICS.items()
                             if re.search(pattern, row["question"], re.I)), "Other")] += 1
            stats = c.execute(f"""SELECT count(*) AS deliveries, coalesce(sum(r.opened),0) AS opened,
                   coalesce(sum(r.acknowledged),0) AS acknowledged FROM circular_receipts r
                   JOIN circulars n ON n.id=r.notice WHERE n.school=? AND n.retired=0
                   AND n.published>={cutoff}""", (school,)).fetchone()
            return dict(stats) | {"topics": dict(counts.most_common()), "questions": sum(counts.values())}
