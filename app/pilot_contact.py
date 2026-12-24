"""Class team conversations and 15-minute school appointments."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .classroom import roster

IST = ZoneInfo("Asia/Kolkata")


class Message(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    body: str = Field(min_length=1,max_length=600)


class Slot(BaseModel):
    starts: datetime


def member(c, identity, authorization, child):
    user = identity(c, authorization)
    if user["role"] not in ("staff","parent"):
        raise HTTPException(403)
    student = roster(c,user).get(child)
    if not student:
        raise HTTPException(404)
    key = (user["school_id"],student["parent"],student["section"],child)
    return key, user


def register(app,db,identity):
    route = "/api/pilot/team/{child}"

    @app.get(route)
    def thread(child:int,authorization:str|None=Header(None)):
        with db() as c:
            key,user=member(c,identity,authorization,child)
            messages=c.execute("""SELECT from_family,body,sent FROM pilot.contact
                       WHERE school=? AND child=? ORDER BY id DESC LIMIT 50""",(key[0],child)).fetchall()
            slots=c.execute("""SELECT m.id,m.starts,m.booked,s.display_name FROM pilot.meetings m
                JOIN staff_accounts s ON s.id=m.teacher AND s.enabled
                JOIN pilot.assignments a ON a.school=m.school AND a.teacher=m.teacher AND a.section=m.section
                WHERE m.school=? AND m.child=? AND m.starts>now() ORDER BY m.starts""",(key[0],child)).fetchall()
            return dict(messages=messages[::-1],slots=slots)

    @app.post(route)
    def send(child:int,item:Message,authorization:str|None=Header(None)):
        with db() as c:
            key,user=member(c,identity,authorization,child)
            family=user["role"]=="parent"
            c.execute("""INSERT INTO pilot.contact(school,parent,section,child,teacher,from_family,body)
                VALUES(?,?,?,?,?,?,?)""",(*key,None if family else user["id"],family,item.body))
            return {"sent":True}

    @app.post(route+"/slots")
    def offer(child:int,item:Slot,authorization:str|None=Header(None)):
        with db() as c:
            key,user=member(c,identity,authorization,child)
            if user["role"]!="staff":
                raise HTTPException(403)
            start=item.starts
            if start.tzinfo is not None:
                raise HTTPException(422,"Use school local time.")
            start=start.replace(tzinfo=IST)
            now=datetime.now(IST)
            if (not now<start<=now+timedelta(days=90) or start.minute%15 or start.second or start.microsecond):
                raise HTTPException(422,"Choose a quarter hour in the next 90 days.")
            slot=c.execute("""INSERT INTO pilot.meetings(school,parent,section,child,teacher,starts)
                VALUES(?,?,?,?,?,?) ON CONFLICT DO NOTHING RETURNING id""",(*key,user["id"],start)).fetchone()
            if not slot:
                raise HTTPException(409,"This time is taken.")
            return {"id":slot[0]}

    @app.post(route+"/slots/{slot}")
    def book(child:int,slot:int,authorization:str|None=Header(None)):
        from psycopg.errors import UniqueViolation
        try:
            with db() as c:
                key,user=member(c,identity,authorization,child)
                if user["role"]!="parent":
                    raise HTTPException(403)
                changed=c.execute("""UPDATE pilot.meetings m SET booked=true
                    WHERE m.school=? AND m.parent=? AND m.section=? AND m.child=? AND m.id=?
                    AND NOT m.booked AND m.starts>now() AND EXISTS (
                     SELECT 1 FROM pilot.assignments a JOIN staff_accounts s ON s.id=a.teacher AND s.enabled
                     WHERE a.school=m.school AND a.teacher=m.teacher AND a.section=m.section)
                    RETURNING id""",(*key,slot)).fetchone()
                if not changed:
                    raise HTTPException(409,"Appointment unavailable.")
                return {"booked":True}
        except UniqueViolation:
            raise HTTPException(409,"Family already booked at that time.") from None
