"""Settings for existing pilot schools. No account or role changes."""
import json
from typing import Literal

from fastapi import Header, HTTPException
from pydantic import BaseModel, Field, field_validator

from . import staff_auth
from .circulars import Section


class Profile(BaseModel):
    title: str = Field(min_length=2, max_length=80)
    emblem: Literal["Book", "Sun", "Leaf"]
    sections: list[Section] = Field(min_length=1, max_length=50)

    @field_validator("title")
    @classmethod
    def clean(cls, title):
        if len(title.strip()) < 2 or not title.isprintable():
            raise ValueError("Enter a school name")
        return title.strip()

    @field_validator("sections")
    @classmethod
    def unique(cls, values):
        if len(set(values)) != len(values):
            raise ValueError("Duplicate section")
        return values


def profile(c, school):
    row = c.execute("SELECT title,emblem,sections FROM pilot.profiles WHERE school=?", (school,)).fetchone()
    if row:
        return dict(title=row[0], emblem=row[1], sections=json.loads(row[2]))
    title = c.execute("SELECT name FROM schools WHERE id=?", (school,)).fetchone()[0]
    return dict(title=title, emblem="Book", sections=[])


def register(app, db):
    @app.put("/api/pilot/profile")
    def save(item: Profile, authorization: str | None = Header(None)):
        with db() as c:
            school = staff_auth.principal(c, authorization, ("school_admin",))["school_id"]
            c.execute("""INSERT INTO pilot.profiles(school,title,emblem,sections) VALUES(?,?,?,?)
                ON CONFLICT(school) DO UPDATE SET title=excluded.title,
                emblem=excluded.emblem,sections=excluded.sections""",
                (school, item.title, item.emblem, json.dumps(item.sections)))
            return profile(c, school)
