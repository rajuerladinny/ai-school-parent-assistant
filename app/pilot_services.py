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
