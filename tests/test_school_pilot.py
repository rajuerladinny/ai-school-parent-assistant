import secrets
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
            c.execute(Path("pilot/audit.sql").read_text())
            c.execute(Path("pilot/setup.sql").read_text().replace("school_pilot_runtime", role))
            c.execute(Path("pilot/enrol.sql").read_text().replace("school_pilot_runtime", role))
            c.execute(Path("pilot/classroom.sql").read_text().replace("school_pilot_runtime", role))
            c.execute(Path("pilot/learning.sql").read_text().replace("school_pilot_runtime", role))
            c.execute(Path("pilot/contact.sql").read_text().replace("school_pilot_runtime", role))
            c.execute(Path("pilot/services.sql").read_text().replace("school_pilot_runtime", role))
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


def test_policy_and_recovery(school):
    from scripts.pilot_setup import issue, connect
    codes, other = bootstrap(school)
    with TestClient(school_pilot.app) as client:
        family = sign_in(client,"parent/family",codes["parent/family"])
        east = sign_in(client,"parent/family",other["parent/family"],"east")
        with connect(school) as c:
            c.execute("""INSERT INTO knowledge(school_id,topic,answer,source) VALUES
                        (1,'Timings','8:30 AM','Handbook'),(2,'Timings','9 AM','East handbook')""")
        q = {"question":"What are school timings?"}
        assert client.post("/api/chat",json=q).status_code == 401
        for headers, expected in [(family,"8:30 AM"),(east,"9 AM")]:
            assert client.post("/api/chat",headers=headers,json=q).json()["answer"] == expected
        prefs = "/api/circulars/reminders"
        assert client.put(prefs,headers=family,json={"hour":19,"email":True}).status_code==200
        preview = "/api/pilot/notifications"
        assert client.get(preview,headers=family).json()["channels"]==["email"]
        assert client.get(preview,headers=east).json()["channels"]==[]
        with connect(school) as c:
            code = issue(c,1,"parent",1)
        assert client.post("/api/pilot/activate",json={"code":code,"password":"Replaced!Pass234"}).status_code==200
        assert client.get(preview,headers=family).status_code==401
        assert client.get(preview,headers=east).status_code==200


@pytest.mark.parametrize("width",[390,1440])
def test_walk(school,width):
    import os
    import socket
    import threading
    import time
    import uvicorn
    if os.getenv("SCHOOL_TEST_MOBILE") != "1":
        pytest.skip("Enable the Chromium pilot test")
    from playwright.sync_api import sync_playwright, expect

    codes,_ = bootstrap(school)
    with TestClient(school_pilot.app) as client:
        for key in ("staff/director","staff/teacher","parent/family"):
            sign_in(client,key,codes[key])
    out = os.getenv("SCHOOL_SHOTS")
    with socket.socket() as sock, sync_playwright() as pw:
        sock.bind(("127.0.0.1",0))
        server = uvicorn.Server(uvicorn.Config(school_pilot.app,log_level="error"))
        thread = threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
        thread.start()
        try:
            for _ in range(150):
                if server.started:
                    break
                time.sleep(.1)
            assert server.started
            url="http://127.0.0.1:"+str(sock.getsockname()[1])
            browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
            page=browser.new_page(viewport={"width":width,"height":844 if width==390 else 960})
            page.set_default_timeout(8000)
            errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.on("dialog",lambda d:d.accept())

            def shot(name):
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                if out:
                    page.screenshot(path=out+"/M31-"+str(width)+"-"+name+".png",animations="disabled")

            def login(name):
                page.goto(url)
                expect(page.locator("#login")).to_be_visible()
                if name!="family":
                    page.select_option("#login select","staff-auth")
                page.fill("#login [name=username]",name)
                page.fill("#login [name=password]","Example!"+name+"2026")
                page.click("#login button")
                expect(page.locator("#askFloat")).to_be_visible()
                expect(page.locator("#msg")).to_have_text("")

            page.goto(url)
            shot("Login")
            login("teacher")
            expect(page.locator("#teacherBox")).to_contain_text("5A")
            shot("Teacher")
            page.click("#lesson summary")
            page.fill("#lesson input","Explore a plant life cycle")
            page.click("#lesson form button")
            expect(page.locator("#lesson")).to_contain_text("Exit ticket")
            shot("Lesson")
            page.click("#lesson summary")
            page.click("#classBox > summary")
            page.select_option("#attendance select","Absent")
            page.click("#attendance button")
            expect(page.locator("#history")).to_contain_text("Absent")
            page.fill("#assignment textarea","Draw a seedling")
            page.click("#assignment button")
            expect(page.locator("#workList")).to_contain_text("Draw a seedling")
            page.locator("#classBox").scroll_into_view_if_needed()
            shot("Attendance")
            page.click("#classBox > summary")
            page.fill("#upload textarea","Garden club\nBring a seed packet")
            page.click("#upload button")
            page.fill("#draft [name=section]","5A")
            page.fill("#draft [name=title]","Garden club")
            page.fill("#draft [name=tasks]","Bring a seed packet")
            page.click("#draft button")
            expect(page.locator("#cards")).to_contain_text("Garden club")
            expect(page.locator('#cards button:has-text("Review & publish")')).to_have_count(0)
            login("family")
            expect(page.locator("#cards")).not_to_contain_text("Garden club")
            login("director")
            shot("Admin")
            page.click("#classBox > summary")
            page.click("#services summary")
            page.fill("#services [name=route]","School bus 5")
            page.fill("#services [name=stop]","Park")
            page.click('#services button:has-text("Update bus")')
            expect(page.locator("#services strong")).to_contain_text("Park")
            shot("Services")
            page.click("#classBox > summary")
            page.click("#setupBox summary")
            page.fill("#schoolSetup [name=sections]","5A, 2B")
            page.select_option("#schoolSetup [name=emblem]","Sun")
            page.click("#schoolSetup button:not([type])")
            expect(page.locator("#schoolReview")).to_be_visible()
            shot("Setup")
            page.click("#schoolSave")
            expect(page.locator("#msg")).to_have_text("School settings saved.")
            page.click("#setupBox summary")
            page.click("#enrolBox summary")
            page.fill("#enrolForm textarea","username\tsection\tstudent\tstudent_code\nnewfamily\t2B\tRavi\tS50")
            page.click("#enrolForm button:not([type])")
            expect(page.locator("#enrolReview")).to_contain_text("newfamily")
            shot("Enrol")
            page.click("#confirmEnrol")
            expect(page.locator("#newCodes")).to_be_visible()
            page.click("#clearCodes")
            expect(page.locator("#newCodes")).to_have_value("")
            page.click("#enrolBox summary")
            page.click('#cards button:has-text("Review & publish")')
            expect(page.locator("#msg")).to_contain_text("Published")
            login("family")
            expect(page.locator("#cards")).to_contain_text("Garden club")
            shot("Family")
            expect(page.locator("#classBox > summary")).to_contain_text("absent today")
            page.click("#classBox > summary")
            page.select_option("#classStudent",index=1)
            expect(page.locator("#workList")).to_contain_text("Draw a seedling")
            page.fill("#workList textarea","My drawing shows the roots.")
            page.click("#workList button")
            expect(page.locator("#workList")).to_contain_text("Submitted")
            shot("Homework")
            page.click("#weekly > summary")
            page.fill("#studyFocus","Plant roots")
            page.click("#savePlan")
            expect(page.locator("#weekly")).to_contain_text("Your study plan")
            shot("Plan")
            page.click("#practice summary")
            expect(page.locator("#practice article")).to_have_count(5)
            question=page.locator("#practice article").first
            question.locator('button:has-text("Hint")').click()
            expect(question).to_contain_text("Split the total")
            import re
            divisor,total=map(int,re.search(r"1/(\d+) of (\d+)",question.inner_text()).groups())
            question.locator("input").fill(str(total//divisor))
            question.locator('button:has-text("Check answer")').click()
            expect(question).to_contain_text("Correct")
            shot("Worksheet")
            page.click("#weekly > summary")
            page.click("#team summary")
            page.fill("#team textarea","Can we discuss the garden project?")
            page.click('#team button:has-text("Send message")')
            expect(page.locator("#team p").nth(1)).to_have_text("Can we discuss the garden project?")
            shot("Team")
            page.click("#classBox > summary")
            page.click("#askFloat")
            page.click('#aiPrompts button:has-text("Summarise")')
            expect(page.locator(".reply").last).to_contain_text("Garden club")
            shot("Assistant")
            page.select_option("#aiLang","te-IN")
            page.click('#aiPrompts button:has-text("నేటి హాజరు")')
            expect(page.locator(".reply").last).to_contain_text("గైర్హాజరు")
            shot("Telugu")
            page.click("#aiClose")
            page.locator("#cards input[type=checkbox]").first.check()
            page.click('#cards button:has-text("Save checklist")')
            expect(page.locator("#msg")).to_have_text("Saved.")
            page.click("#logout")
            expect(page.locator("#login")).to_be_visible()
            login("family")
            expect(page.locator("#cards input[type=checkbox]").first).to_be_checked()
            ack=page.locator("#cards [data-ack]").first
            expect(ack).to_be_visible()
            ack.click()
            expect(page.locator("#cards")).to_contain_text("✓ Acknowledged")
            login("director")
            expect(page.locator("#cards")).to_contain_text("1 of 1 acknowledged")
            shot("Receipt")
            page.click("#overview summary")
            expect(page.locator("#overview")).to_contain_text("Acknowledged · 1 of 1")
            shot("Overview")
            assert not errors,errors
            browser.close()
        finally:
            server.should_exit=True
            thread.join(timeout=8)


def test_rehearsal_and_restore(school):
    import psycopg
    from scripts.postgres_restore_verify import verify
    from test_postgres_versioned_restore import empty_restore_database
    from scripts.pilot_setup import connect,issue
    with connect(school) as c:
        c.execute(Path("pilot/fictional.sql").read_text())
        code = issue(c,1,"parent",1)
    with TestClient(school_pilot.app) as client:
        family = sign_in(client,"parent/family",code)
        board = client.get("/api/circulars/dashboard",headers=family).json()
        assert board['items'][0]['title']=="Garden club"
        assert client.get("/api/circulars/reports",headers=family).json()[0]["strongest"]=="English"
        assert client.get("/api/pilot/notifications",headers=family).json()["circulars"]==[1]
        assert client.post("/api/auth/logout",headers=family).status_code==200
        assert client.get("/api/circulars/dashboard",headers=family).status_code==401
    with empty_restore_database(school) as copy:
        counts=verify(school,copy)
        assert counts['family_children']==counts['circular_receipts']==20
        with psycopg.connect(copy) as c:
            for relation in ("profiles","attendance","homework","plans","contact","meetings","services"):
                assert c.execute("SELECT to_regclass(%s)",("pilot."+relation,)).fetchone()[0]
            assert c.execute("SELECT count(*) FROM pilot.assignments").fetchone()[0]==2
            assert c.execute("SELECT count(*) FROM pilot.invites").fetchone()[0]==0


def test_privacy(school):
    import os
    import psycopg
    with psycopg.connect(school) as c:
        c.execute("UPDATE pilot.invites SET expires=now()-interval '1 day'")
    codes,_ = bootstrap(school)
    with psycopg.connect(school) as c:
        c.execute("UPDATE pilot.invites SET expires=now()-interval '1 day' WHERE kind='parent'")
        assert c.execute("SELECT count(*) FROM pilot.changes WHERE entity='family_children'").fetchone()[0]==6
    with psycopg.connect(os.environ['SCHOOL_POSTGRES_DSN']) as c:
        for table in ["changes","invites"]:
            with pytest.raises(psycopg.errors.InsufficientPrivilege),c.transaction():
                c.execute(f"SELECT * FROM pilot.{table}")
    with TestClient(school_pilot.app) as client:
        result=client.post("/api/pilot/activate",json={"code":codes["parent/family"],"password":secrets.token_urlsafe(24)})
        assert result.status_code==400 and codes["parent/family"] not in result.text
        assert client.get("/circulars").headers["cache-control"]=="no-store"
        assert client.get("/api/pilot/session").status_code==401
        assert client.get("/api/pilot/notifications").status_code==401
        for _ in range(25):
            response=client.post("/api/pilot/activate",json={})
        assert response.status_code==429


def test_profile(school):
    codes, other = bootstrap(school)
    with TestClient(school_pilot.app) as client:
        teacher, admin, parent = [sign_in(client,n,codes[n])
                                  for n in ("staff/teacher","staff/director","parent/family")]
        east = sign_in(client,"parent/family",other["parent/family"],"east")
        url = "/api/pilot/profile"
        data = dict(title="Oak School", emblem="Leaf", sections=["5A","2B"])
        for who,status in ((teacher,403),(parent,401)):
            assert client.put(url,headers=who,json=data).status_code == status
        assert client.put(url,headers=admin,json=dict(data,sections=["5A","5a"])).status_code==422
        assert client.put(url,headers=admin,json=data).json()==data
        session = "/api/pilot/session"
        assert client.get(session,headers=parent).json()["profile"]==data
        assert client.get(session,headers=east).json()["school"]=="East Academy"
        assert client.get(session,headers=teacher).json()["sections"]==["5A"]


def test_bulk_families(school):
    codes, other = bootstrap(school)
    with TestClient(school_pilot.app) as client:
        admin = sign_in(client,"staff/director",codes["staff/director"])
        teacher = sign_in(client,"staff/teacher",codes["staff/teacher"])
        url = "/api/pilot/enrol"
        data = "username\tsection\tstudent\tstudent_code\nnewfamily\t5A\tBen\tS8\nnewfamily\t2B\tAda\tS9"
        def submit(body, apply=True, who=admin):
            return client.post(url,headers=who,json={"content":body,"apply":apply})
        assert submit(data,who=teacher).status_code==403
        assert submit(data+"\nfamily\t5A\tLeo\tS10").status_code==409
        assert submit(data+"\nother\t5A\t=SUM()\tS10").status_code==422
        assert submit(data,False).json()==dict(count=2,families=["newfamily"],applied=False)
        code=submit(data).json()["invitations"]["newfamily"]
        assert submit(data).status_code==409
        parent=sign_in(client,"parent/newfamily",code)
        board=client.get("/api/circulars/dashboard",headers=parent).json()
        assert len(board["children"])==2
        east=sign_in(client,"staff/eastadmin",other["staff/eastadmin"],"east")
        assert submit(data,False,east).status_code==200


def test_classroom(school):
    codes, other = bootstrap(school)
    with TestClient(school_pilot.app) as client:
        teacher,parent,second=[sign_in(client,n,codes[n]) for n in ("staff/teacher","parent/family","parent/second")]
        east=sign_in(client,"staff/eastadmin",other["staff/eastadmin"],"east")
        base="/api/pilot/"
        def view(who):
            return client.get(base+"classroom",headers=who).json()
        def post(who,route,**data):
            return client.post(base+route,headers=who,json=data)
        board=view(teacher)
        assert len(board["students"])==1
        child=board["students"][0]["id"]
        day=board["today"]
        args=dict(child=child,day=day)
        for who in (east, parent):
            assert post(who,"attendance",**args,status="Present").status_code in (403,404)
        assert post(teacher,"attendance",child=view(second)["students"][0]["id"],day=day,status="Late").status_code==404
        assert post(teacher,"attendance",**args,status="Absent").status_code==200
        assert view(parent)["attendance"][0]["status"]=="Absent"
        assert post(teacher,"attendance",**args,status="Late").status_code==200
        assert len(view(parent)["attendance"])==1
        route="homework/"+str(post(teacher,"homework",**args,assignment="Read").json()["id"])
        for who in (east,second,teacher):
            assert post(who,route,text="Wrong").status_code==404
        assert post(parent,route,text="Done").status_code==200
        assert post(parent,route,text="Again").status_code==404
        assert post(teacher,route,text="Great").status_code==200
        assert view(parent)["homework"][0]["feedback"]=="Great"
        for who in (east,second):
            assert not view(who)["homework"] and not view(who)["attendance"]


def test_weekly_learning(school):
    from datetime import date
    import json
    from app.pilot_learning import insights
    series=insights([dict(assessed=date(2026,2,day),marks=json.dumps([dict(subject="Maths",score=score)]))
                     for day,score in [(1,61),(8,64),(15,67)]])
    assert series[0]["points_per_week"]==3 and series[0]["change"]==3
    codes, other = bootstrap(school)
    with TestClient(school_pilot.app) as client:
        teacher,parent,second=[sign_in(client,n,codes[n]) for n in ("staff/teacher","parent/family","parent/second")]
        east=sign_in(client,"parent/family",other["parent/family"],"east")
        child=client.get("/api/pilot/classroom",headers=teacher).json()["students"][0]["id"]
        path=f"/api/pilot/learning/{child}"
        review=lambda:client.get(path,headers=parent).json()
        assert review()["subjects"]==[]
        marks=dict(username="family",section="5A",student="Aanya",student_code="S1",
                   term="Term 1",assessed="2026-01-01",marks=[dict(subject="Maths",topic="Fractions",score=72)])
        assert client.post("/api/circulars/reports",headers=teacher,json=marks).status_code==201
        assert review()["suggestion"]=="Fractions"
        assert review()["subjects"][0]["points_per_week"] is None
        plan=dict(minutes=20,focus="Practice halves")
        for who in (teacher,east,second):
            assert client.get(path,headers=who).status_code in (403,404)
            assert client.put(path,headers=who,json=plan).status_code in (403,404)
        assert client.put(path,headers=parent,json=plan).status_code==200
        assert review()["plan"]==plan


def test_meetings(school):
    from datetime import datetime,timedelta
    from app.pilot_contact import IST
    codes, other = bootstrap(school)
    with TestClient(school_pilot.app) as client:
        teacher,parent,second=[sign_in(client,n,codes[n]) for n in ("staff/teacher","parent/family","parent/second")]
        east=sign_in(client,"staff/eaststaff",other["staff/eaststaff"],"east")
        child=client.get("/api/pilot/classroom",headers=teacher).json()["students"][0]["id"]
        path=f"/api/pilot/team/{child}"
        start=(datetime.now(IST)+timedelta(days=1)).strftime("%Y-%m-%dT10:15")
        for who in [second,east]:
            assert client.get(path,headers=who).status_code==404
            assert client.post(path,headers=who,json=dict(body="Hello")).status_code==404
        for who in [parent,teacher]:
            assert client.post(path,headers=who,json=dict(body="Hello")).status_code==200
        assert len(client.get(path,headers=teacher).json()["messages"])==2
        offers=path+"/slots"
        assert client.post(offers,headers=parent,json=dict(starts=start)).status_code==403
        slot=client.post(offers,headers=teacher,json=dict(starts=start)).json()["id"]
        assert client.post(offers,headers=teacher,json=dict(starts=start)).status_code==409
        book=offers+"/"+str(slot)
        assert client.post(book,headers=second,json={}).status_code==404
        assert client.post(book,headers=parent,json={}).status_code==200
        assert client.post(book,headers=parent,json={}).status_code==409
        assert client.get(path,headers=teacher).json()["slots"][0]["booked"]


def test_notification_rehearsal(school,monkeypatch):
    from scripts import family_reminders as sender
    from scripts.pilot_setup import connect,issue
    from datetime import datetime
    monkeypatch.setenv("SCHOOL_CIRCULARS","1")
    with connect(school) as c:
        c.execute(Path("pilot/fictional.sql").read_text())
        code=issue(c,1,"parent",1)
    with TestClient(school_pilot.app) as client:
        user=sign_in(client,"parent/family",code)
        prefs="/api/circulars/reminders"
        assert client.put(prefs,headers=user,json={"email":True,"whatsapp":True,"hour":16}).status_code==200
        data=client.get("/api/pilot/notifications",headers=user).json()
        assert data["outbound"] is False
        assert len(data["previews"])==2 and "Aanya" not in str(data)
        now=datetime.now(sender.INDIA).replace(hour=18)
        directory={"1:1":{"email":"demo@example.invalid","whatsapp":"10000000000"}}
        calls=[]
        def fake(channel,address):
            calls.append(channel)
            if channel=="whatsapp":
                raise TimeoutError()
        result=sender.run(school_pilot.main.db,now,directory,fake)
        assert result["accepted"]==result["uncertain"]==1
        sender.run(school_pilot.main.db,now,directory,fake)
        assert calls==["email","whatsapp"]


def test_school_services(school):
    codes,other=bootstrap(school)
    with TestClient(school_pilot.app) as client:
        teacher,parent,second,admin=[sign_in(client,n,codes[n]) for n in ("staff/teacher","parent/family","parent/second","staff/director")]
        east=sign_in(client,"staff/eastadmin",other["staff/eastadmin"],"east")
        child=client.get("/api/pilot/classroom",headers=teacher).json()["students"][0]["id"]
        url="/api/pilot/services"
        target=url+"/"+str(child)
        bus=dict(route="Garden",stop="Park",stage="Approaching")
        fees=dict(reference="Term one",amount=1200,due="2026-12-31")
        for who in (teacher,parent,second,east):
            assert client.put(target,headers=who,json=fees).status_code in (403,404)
        for body in (bus,fees):
            assert client.put(target,headers=admin,json=body).status_code==200
        overview="/api/pilot/overview"
        for who in (parent,teacher):
            assert client.get(overview,headers=who).status_code==403
        assert client.get(overview,headers=admin).json()["families"]==2
        item=client.get(url,headers=parent).json()["items"][0]
        assert item["stop"]=="Park" and item["amount"]==1200
        for who in (second,east):
            assert client.get(url,headers=who).json()["items"]==[]
