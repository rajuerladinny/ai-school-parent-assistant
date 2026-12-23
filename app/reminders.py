"""One evening digest per family, channel and Indian school day."""
from . import children
from datetime import timedelta

from pydantic import BaseModel, ConfigDict, Field


class Preferences(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    tasks: bool = True
    events: bool = True
    packing: bool = True
    email: bool = False
    whatsapp: bool = False
    hour: int = Field(default=18, ge=16, le=20)


def setup(c):
    c.execute("""CREATE TABLE IF NOT EXISTS reminder_preferences (
        school INTEGER NOT NULL, parent INTEGER NOT NULL REFERENCES parent_accounts(id) ON DELETE CASCADE,
        settings TEXT NOT NULL, PRIMARY KEY(school,parent))""")
    c.execute("""CREATE TABLE IF NOT EXISTS reminder_attempts (
        school INTEGER NOT NULL, parent INTEGER NOT NULL, school_day TEXT NOT NULL,
        channel TEXT NOT NULL, outcome TEXT NOT NULL, PRIMARY KEY(school,parent,school_day,channel),
        FOREIGN KEY(school,parent) REFERENCES reminder_preferences(school,parent) ON DELETE CASCADE)""")


def read(c, user):
    row = c.execute("SELECT settings FROM reminder_preferences WHERE school=? AND parent=?",
                    (user["school_id"], user["id"])).fetchone()
    return Preferences.model_validate_json(row["settings"]) if row else Preferences()


def save(c, user, prefs):
    c.execute("""INSERT INTO reminder_preferences(school,parent,settings) VALUES(?,?,?)
        ON CONFLICT(school,parent) DO UPDATE SET settings=excluded.settings""",
        (user["school_id"], user["id"], prefs.model_dump_json()))


def upcoming(c, school, parent, prefs, today):
    tomorrow = (today + timedelta(days=1)).isoformat()
    reminders = []
    for n in children.items(c, school, parent):
        if not n["alerts"]:
            continue
        kinds = []
        if prefs.events and n.get("event_date") == tomorrow:
            kinds.append("event")
        if prefs.tasks and n.get("deadline") == tomorrow and (
                not n["tasks"] or len(n["done"]) < len(n["tasks"])):
            kinds.append("deadline")
        if prefs.packing and n.get("bring_on") == tomorrow and len(n["packed"]) < len(n["bag"]):
            kinds.append("packing")
        if kinds:
            reminders.append((n["id"], kinds))
    return reminders
