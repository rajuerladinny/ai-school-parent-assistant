"""Exercise the isolated school pilot against a real restricted database login."""
import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import school_pilot
from scripts.postgres_migrations import migrate


@pytest.fixture
def school(postgres_empty_database, postgres_runtime_login, monkeypatch):
    import psycopg
    from psycopg.conninfo import conninfo_to_dict
    owner = postgres_empty_database
    migrate(owner)
    monkeypatch.setenv("SCHOOL_ENV", "test")
    monkeypatch.setenv("SCHOOL_PILOT", "fictional-v1")
    monkeypatch.setenv("SCHOOL_DATABASE_BACKEND", "postgres")
    monkeypatch.setenv("SCHOOL_DEMO_MODE", "0")
    with postgres_runtime_login(owner, family_only=True) as runtime:
        role = conninfo_to_dict(runtime)["user"]
        with psycopg.connect(owner) as c:
            c.execute(Path("pilot/schema.sql").read_text())
            c.execute(Path("pilot/grants.sql").read_text().replace("school_pilot_runtime", role))
        monkeypatch.setenv("SCHOOL_POSTGRES_DSN", owner)
        with pytest.raises(RuntimeError, match="restricted"):
            school_pilot.ready()
        monkeypatch.setenv("SCHOOL_POSTGRES_DSN", runtime)
        yield owner


def test_activation(school, monkeypatch):
    import psycopg
    with psycopg.connect(school) as c:
        c.execute("INSERT INTO schools(slug,name) VALUES ('demo','Sample')")
        c.execute("""INSERT INTO parent_accounts(school_id,username,display_name,salt,password_hash)
                     VALUES (1,'parent','Sample','00','locked')""")
        for token in ["a", "b"]:
            code = token*43
            c.execute("""INSERT INTO pilot.invites(digest,school,kind,account)
                         VALUES(%s,1,'parent',1) ON CONFLICT(school,kind,account)
                         DO UPDATE SET digest=excluded.digest""", (hashlib.sha256(code.encode()).hexdigest(),))
    with TestClient(school_pilot.app) as client:
        assert client.get("/api/ready").status_code == 200
        assert client.get("/api/circulars/dashboard").status_code == 401
        assert client.get("/api/circulars/staff").status_code == 401
        assert client.post("/api/auth/parents", json={}).status_code == 404
        data = dict(password="Sample-Passphrase-123", code=code)
        activate = "/api/pilot/activate"
        assert client.post(activate,json={**data,"code":"a"*43}).status_code == 400
        assert client.post(activate,json=data).status_code == 200
        assert client.post(activate,json=data).status_code == 400
        session = client.post("/api/auth/login",json=dict(username="parent",password=data["password"],school_code="demo"))
        headers = {"Authorization": "Bearer "+session.json()["access_token"]}
        assert client.get("/api/circulars/dashboard", headers=headers).status_code == 200
        assert client.get("/api/circulars/staff", headers=headers).status_code == 401
        monkeypatch.setenv("SCHOOL_ENV","production")
        assert client.get("/api/ready").status_code == 404


def bootstrap(dsn):
    from scripts.pilot_setup import onboard, connect
    with connect(dsn) as c:
        roster = Path("pilot/sample.csv").read_text()
        codes = onboard(c,"sunrise","Sunrise Academy","director","teacher",roster)
        other = onboard(c,"east","East Academy","eastadmin","eaststaff",roster)
    return codes, other


def sign_in(client, name, code=None, school="sunrise"):
    kind, username = name.split("/")
    data = {"username":username, "password":"Example!"+username+"2026"}
    if code:
        response = client.post("/api/pilot/activate",json={"code":code,"password":data["password"]})
        assert response.status_code == 200, response.text
    if kind == "parent":
        data["school_code"] = school
    path = "auth" if kind == "parent" else "staff-auth"
    response = client.post("/api/"+path+"/login",json=data)
    assert response.status_code == 200, response.text
    return {"Authorization":"Bearer "+response.json()["access_token"]}


def test_onboard(school):
    codes, other = bootstrap(school)
    with TestClient(school_pilot.app) as client:
        teacher, admin, parent = [sign_in(client,n,codes[n])
                                  for n in ("staff/teacher","staff/director","parent/family")]
        east = sign_in(client,"parent/family",other["parent/family"],"east")
        assert client.get("/api/pilot/session",headers=teacher).json()["sections"] == ["5A"]
        assert client.get("/api/pilot/session",headers=east).json()["school"] == "East Academy"
        csv = "username,section,student,student_code\nfamily,5A,Sam,S4\n"
        url = "/api/pilot/roster"
        assert client.post(url,headers=teacher,json={"content":csv}).status_code == 403
        assert client.post(url,headers=admin,json={"content":csv}).json()=={"count":1,"applied":False}
        assert client.post(url,headers=admin,json={"content":csv+"unknown,3B,Ada,S5","apply":True}).status_code==409
        assert client.post(url,headers=admin,json={"content":csv,"apply":True}).status_code==200
        assert client.post(url,headers=admin,json={"content":csv,"apply":True}).status_code==409
        url="/api/circulars/"
        draft=dict(section="5A",title="Garden",source="Bring seeds",tasks=["Bring seeds"])
        assert client.post(url+"drafts",headers=teacher,json=dict(draft,section="2B")).status_code==403
        assert client.post(url+"drafts",headers=teacher,json=draft).status_code==201
        item=client.get(url+"staff",headers=teacher).json()[0]
        match={"If-Match":item["digest"]}
        assert client.post(url+"1/publish",headers=teacher|match).status_code==403
        assert client.post(url+"1/publish",headers=admin|match).status_code==200
        marks=dict(username="family",section="5A",student="Aanya",student_code="S1",
                   term="Term 1",assessed="2026-12-01",marks=[dict(subject="Maths",score=82)])
        assert client.post(url+"reports",headers=teacher,json=dict(marks,section="2B")).status_code==403
        assert client.post(url+"reports",headers=teacher,json=marks).status_code==201
        assert client.get(url+"reports",headers=east).json()==[]
        assert client.get(url+"dashboard",headers=east).json()["items"]==[]
    with TestClient(school_pilot.app) as restarted:
        board=restarted.get(url+"dashboard",headers=parent).json()
        assert len(board["children"])==3
        assert {n["student"] for n in board["items"]}=={"Sam","Aanya"}
