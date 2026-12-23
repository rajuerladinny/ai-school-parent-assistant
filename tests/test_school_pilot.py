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
