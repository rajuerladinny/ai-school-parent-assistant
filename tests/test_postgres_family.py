"""Real HTTP, relational isolation and backup checks on disposable PostgreSQL."""
import pytest
from fastapi.testclient import TestClient
from app import auth, postgres_pilot
from scripts.postgres_migrations import migrate


def seed(dsn):
    import psycopg
    salt = '01' * 16
    password_hash = auth.digest('Fictional#12345', salt)
    with psycopg.connect(dsn) as c:
        c.execute("""INSERT INTO schools(slug,name) VALUES('demo','Sample'),('east','East')""")
        for school, username in [(1,'family'),(1,'other'),(2,'family')]:
            c.execute("""INSERT INTO parent_accounts(school_id,username,display_name,salt,password_hash)
                         VALUES(%s,%s,'Family',%s,%s)""", (school, username, salt, password_hash))
        c.execute("""INSERT INTO staff_accounts(school_id,username,display_name,salt,password_hash,role)
                     VALUES(1,'director','Director',%s,%s,'school_admin')""", (salt, password_hash))


def test_family_pilot(postgres_empty_database, postgres_runtime_login, monkeypatch):
    import psycopg
    from scripts.postgres_restore_verify import verify
    from test_postgres_versioned_restore import empty_restore_database

    dsn = postgres_empty_database
    assert migrate(dsn) == 5
    seed(dsn)
    monkeypatch.setenv("SCHOOL_ENV", "test")
    monkeypatch.setenv("SCHOOL_CIRCULARS", "1")
    monkeypatch.setenv("SCHOOL_DATABASE_BACKEND", "postgres")
    monkeypatch.setenv("SCHOOL_POSTGRES_DSN", dsn)
    with pytest.raises(RuntimeError, match="restricted family"):
        with TestClient(postgres_pilot.app):
            pass
    with postgres_runtime_login(dsn, family_only=True) as runtime:
        monkeypatch.setenv("SCHOOL_POSTGRES_DSN", runtime)
        with TestClient(postgres_pilot.app) as client:
            def login(name, school='demo'):
                path = 'staff-auth' if name == 'director' else 'auth'
                data = dict(username=name, password='Fictional#12345')
                if path == 'auth':
                    data['school_code'] = school
                result = client.post(f'/api/{path}/login', json=data)
                assert result.status_code == 200, result.text
                return {"Authorization": "Bearer " + result.json()["access_token"]}

            def call(method, path, headers, status=200, **kwargs):
                result = client.request(method, '/api/circulars/' + path, headers=headers, **kwargs)
                assert result.status_code == status, result.text
                return result.json()

            admin, family = login('director'), login('family')
            other, east = login('other'), login('family','east')
            assert client.get('/circulars').status_code == 200
            assert client.post('/api/auth/parents').status_code == 404
            for name, section in [('family','5A'), ('other','5B')]:
                call('POST','groups', admin, json=dict(username=name, section=section))
            notice = dict(title='Sports', section='5A', source='Pack shoes', tasks=['Bring shoes'],
                          bag=['Shoes'], bring_on='2027-02-02', lesson_date='2027-02-01', lesson='Learn rules')
            call('POST','drafts', admin, 201, json=notice)
            digest = call('GET','staff',admin)[0]['digest']
            call('PUT','drafts/1',{**admin,'If-Match':digest},json=dict(notice, title='Sports Day'))
            call('POST','1/publish',{**admin,'If-Match':digest},409)
            digest = call('GET','staff',admin)[0]['digest']
            assert call('POST','1/publish',{**admin,'If-Match':digest})['recipients'] == 1
            call('PUT','1/opened',family)
            call('PUT','1/progress',family,json=dict(done=[0],acknowledge=True))
            call('PUT','1/bag',family,json=dict(packed=[0]))
            row = call('GET','mine',family)[0]
            assert row['opened'] and row['acknowledged'] and row['packed'] == row['done'] == [0]
            assert call('GET','insights',admin)['acknowledged'] == 1
            call('PUT','reminders',family,json=dict(email=True, hour=17))
            assert call('GET','reminders',family)['hour'] == 17
            assert all(not call('GET','reminders',user)['email'] for user in [other,east])
            report = dict(username='family',section='5A',student='Sample',term='Term 1',
                          assessed='2027-02-01',marks=[dict(subject='Maths',score=80)])
            call('POST','reports',admin,201,json=report)
            assert call('GET','reports',family)[0]['average'] == 80
            call('PUT','reports/1/meeting',family,json=dict(questions=['Practice?']))
            for user in [other,east]:
                assert call('GET','reports',user) == call('GET','mine',user) == []
                call('PUT','1/bag',user,404,json=dict(packed=[0]))
                call('PUT','reports/1/meeting',user,404,json=dict(questions=[]))
            call('POST','groups',admin,json=dict(username='family',section='5A',student='Sample',student_code='A1'))
            call('POST','groups',admin,json=dict(username='family',section='5A',student='Sibling',student_code='A2'))
            board = call('GET','dashboard',family)
            assert [x['done'] for x in board['items']] == [[0], []]
            assert [x['packed'] for x in board['items']] == [[0], []]
            child = board['items'][1]['child']
            call('PUT','1/progress',family,json=dict(child=child, done=[0]))
            call('PUT',f'children/{child}/alerts',family,json=dict(enabled=False))
            for user in [other, east]:
                assert call('GET','dashboard',user) == dict(children=[], items=[])
                call('PUT',f'children/{child}/alerts',user,404,json=dict(enabled=True))
            with psycopg.connect(runtime) as c:
                with pytest.raises(psycopg.errors.ForeignKeyViolation), c.transaction():
                    c.execute("INSERT INTO circular_receipts(school,section,notice,parent) VALUES(1,'5A',1,2)")
                with pytest.raises(psycopg.errors.ForeignKeyViolation), c.transaction():
                    c.execute("INSERT INTO circular_groups VALUES(1,3,'5A')")
                with pytest.raises(psycopg.errors.InsufficientPrivilege), c.transaction():
                    c.execute("UPDATE schools SET active=FALSE")
            with empty_restore_database(dsn) as restored:
                counts = verify(dsn, restored)
                assert counts['family_children'] == counts['child_progress'] == 2
                assert counts['reminder_preferences'] == 1
                assert counts['family_reports'] == counts['circular_receipts'] == 1
                assert migrate(restored) == 0
            call('POST','groups',admin,json=dict(username='family',section='5A',remove=True))
            assert not call('GET','reports',family) and not call('GET','mine',family)
            monkeypatch.setenv('SCHOOL_ENV','production')
            assert client.get('/circulars').status_code == 404


def test_family_mobile_when_requested(postgres_empty_database, postgres_runtime_login, monkeypatch):
    """Run only against a fresh disposable database, never a configured school."""
    import os
    import socket
    import threading
    import time

    if os.getenv("SCHOOL_TEST_MOBILE") != "1":
        pytest.skip("Set SCHOOL_TEST_MOBILE=1 with Playwright and Chromium installed")
    import uvicorn
    from scripts.smoke_circulars import walk

    migrate(postgres_empty_database)
    seed(postgres_empty_database)
    monkeypatch.setenv("SCHOOL_ENV", "test")
    monkeypatch.setenv("SCHOOL_CIRCULARS", "1")
    monkeypatch.setenv("SCHOOL_CIRCULAR_OLLAMA", "0")
    monkeypatch.setenv("SCHOOL_DATABASE_BACKEND", "postgres")
    with postgres_runtime_login(postgres_empty_database, family_only=True) as runtime, socket.socket() as sock:
        monkeypatch.setenv("SCHOOL_POSTGRES_DSN", runtime)
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(postgres_pilot.app, log_level="error"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.1)
            assert server.started
            walk("http://127.0.0.1:" + str(sock.getsockname()[1]))
        finally:
            server.should_exit = True
            thread.join(timeout=8)
