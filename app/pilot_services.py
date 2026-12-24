"""School office updates. No GPS collection or payment processing."""
from datetime import date
from typing import Literal

from fastapi import Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .classroom import roster, today


class Bus(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True,extra="forbid")
    route: str = Field(min_length=1,max_length=36)
    stop: str = Field(min_length=1,max_length=60)
    stage: Literal["Departed","Approaching","Arrived","Delayed","Cancelled"]


class Fees(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True,extra="forbid")
    amount: int = Field(strict=True,ge=0,le=1000000)
    due: date
    reference: str = Field(min_length=1,max_length=60)


def register(app,db,identity):
    @app.get("/api/pilot/services")
    def services(authorization:str|None=Header(None)):
        with db() as c:
            user=identity(c,authorization)
            if user["role"] not in ("school_admin","parent"):
                raise HTTPException(403)
            ids=list(roster(c,user))
            rows=c.execute("""SELECT child,route,stop,stage,updated,amount,due,reference FROM pilot.services
                               WHERE school=? AND child=ANY(?)""",(user["school_id"],ids))
            return {"today":today(),"items":list(rows)}

    @app.put("/api/pilot/services/{child}")
    def update(child:int,item:Bus|Fees,authorization:str|None=Header(None)):
        with db() as c:
            user=identity(c,authorization)
            if user["role"]!="school_admin":
                raise HTTPException(403)
            student=roster(c,user).get(child)
            if not student:
                raise HTTPException(404)
            args=(user["school_id"],student["parent"],student["section"],child)
            if isinstance(item,Bus):
                c.execute("""INSERT INTO pilot.services(school,parent,section,child,route,stop,stage,updated)
                    VALUES(?,?,?,?,?,?,?,now()) ON CONFLICT(child) DO UPDATE SET
                    route=excluded.route,stop=excluded.stop,stage=excluded.stage,updated=now()""",
                    (*args,item.route,item.stop,item.stage))
            else:
                c.execute("""INSERT INTO pilot.services(school,parent,section,child,amount,due,reference)
                    VALUES(?,?,?,?,?,?,?) ON CONFLICT(child) DO UPDATE SET
                    amount=excluded.amount,due=excluded.due,reference=excluded.reference""",
                    (*args,item.amount,item.due,item.reference))
            return {"saved":True}

    @app.get("/api/pilot/overview")
    def overview(authorization:str|None=Header(None)):
        with db() as c:
            user=identity(c,authorization)
            if user["role"]!="school_admin":
                raise HTTPException(403)
            school=user["school_id"]
            day=today()
            return c.execute("""SELECT
               (SELECT count(*) FROM family_children WHERE school=?) AS links,
               (SELECT count(DISTINCT parent) FROM family_children WHERE school=?) AS families,
               (SELECT count(*) FROM pilot.attendance WHERE school=? AND day=?) AS marked,
               (SELECT count(*) FROM pilot.attendance WHERE school=? AND day=? AND status='Absent') AS absent,
               (SELECT count(*) FROM pilot.homework WHERE school=?) AS assigned,
               (SELECT count(*) FROM pilot.homework WHERE school=? AND submission IS NOT NULL) AS submitted,
               (SELECT count(*) FROM pilot.meetings WHERE school=? AND booked AND starts>now()) AS appointments,
               count(*) AS delivered, coalesce(sum(r.opened),0) AS opened,
               coalesce(sum(r.acknowledged),0) AS acknowledged
               FROM circular_receipts r JOIN circulars n ON n.id=r.notice AND n.school=r.school
               WHERE r.school=? AND n.retired=0 AND n.published>=now()-interval '7 days'""",
               (school,school,school,day,school,day,school,school,school,school)).fetchone()
