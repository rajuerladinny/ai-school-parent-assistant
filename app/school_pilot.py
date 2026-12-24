"""Dedicated authenticated fictional staging application. No legacy admin routes."""
import hashlib
import os
import secrets
from contextlib import asynccontextmanager
from urllib.parse import parse_qs, urlsplit

from fastapi import FastAPI, Depends, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field, SecretStr
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import auth, circulars, database_config, demo, main, pilot_roster, staff_auth
from . import pilot_setup_ui, classroom, pilot_learning, pilot_contact, pilot_services
from .pilot_limits import PreviewLimit


def active():
    return (os.getenv("SCHOOL_ENV") in ("test", "fictional-pilot")
            and os.getenv("SCHOOL_PILOT") == "fictional-v1"
            and database_config.backend() == "postgres" and not demo.enabled())


def ready():
    if not active():
        raise RuntimeError("Requires an isolated fictional pilot")
    with main.db() as c:
        row = c.execute("""SELECT rolsuper OR rolcreatedb OR rolcreaterole OR rolbypassrls
            OR has_schema_privilege('public','CREATE') OR has_schema_privilege('pilot','CREATE')
            OR has_table_privilege('public.schools','UPDATE')
            OR has_table_privilege('pilot.invites','SELECT')
            OR has_table_privilege('public.staff_accounts','UPDATE')
            OR has_table_privilege('public.parent_accounts','UPDATE') AS privileged
            FROM pg_roles WHERE rolname=current_user""").fetchone()
        if not row or row["privileged"]:
            raise RuntimeError("Requires a restricted pilot role")
        if not c.execute("SELECT version FROM pilot.release WHERE version=1").fetchone():
            raise RuntimeError("Invalid pilot schema")
        if c.execute("SELECT has_table_privilege('pilot.changes','SELECT')").fetchone()[0]:
            raise RuntimeError("Audit access must be restricted")
        for table in ("profiles","assignments","attendance","homework","plans","contact","meetings","services"):
            c.execute(f"SELECT * FROM pilot.{table} LIMIT 0")
        if not c.execute("""SELECT has_function_privilege('pilot.enrol(bigint,text,text)','EXECUTE')
                    AND has_function_privilege('pilot.redeem(text,text,text)','EXECUTE')""").fetchone()[0]:
            raise RuntimeError("Missing pilot grants")
        for table in ("circulars", "family_children", "child_progress", "family_reports",
                      "circular_groups", "circular_receipts", "reminder_preferences", "knowledge",
                      "parent_accounts", "staff_accounts", "parent_sessions", "staff_sessions"):
            c.execute(f"SELECT * FROM public.{table} LIMIT 0")


@asynccontextmanager
async def lifespan(app):
    if os.getenv("SCHOOL_ENV") != "test":
        dsn = urlsplit(os.getenv("SCHOOL_POSTGRES_DSN", ""))
        if not host or "*" in host or not dsn.hostname or parse_qs(dsn.query).get("sslmode") != ["verify-full"]:
            raise RuntimeError("Set an explicit host and verified PostgreSQL TLS")
    ready()
    yield


host = os.getenv("RENDER_EXTERNAL_HOSTNAME") or os.getenv("SCHOOL_PILOT_HOST")
app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_exception_handler(RequestValidationError, main.private_validation_error)
app.add_middleware(PreviewLimit, db=main.db, enabled=active)
app.middleware("http")(main.response_headers)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=[host] if host else ["testserver", "localhost", "127.0.0.1"])


@app.middleware("http")
async def guard(request, call_next):
    if not active():
        return JSONResponse({}, 404)
    if os.getenv("SCHOOL_ENV") != "test" and request.url.scheme != "https" and request.url.path != "/api/live":
        return JSONResponse({"detail":"Use HTTPS"}, 403)
    if request.method not in ("GET", "HEAD") and not request.url.path.endswith("/logout"):
        length = request.headers.get("content-length", "")
        if not length.isdecimal() or len(length)>8 or int(length)>131072:
            return JSONResponse({"detail": "Request size invalid"}, 413)
    return await call_next(request)


@app.get("/api/live")
def liveness():
    # Do not keep the free database awake with a continuous idle probe.
    return {"mode":"fictional-pilot","status":"live"}


@app.get("/api/ready")
def health():
    ready()
    return {"status": "ready", "mode": "fictional-pilot"}


@app.get("/")
def root():
    return RedirectResponse("/circulars")


def budget(request: Request):
    key = hashlib.sha256(request.client.host.encode()).hexdigest()
    with main.db() as c:
        c.execute("DELETE FROM pilot.attempts WHERE start_at < now()-interval '5 minutes'")
        count = c.execute("""INSERT INTO pilot.attempts VALUES(?,now(),1)
            ON CONFLICT(bucket) DO UPDATE SET attempts=pilot.attempts.attempts+1
            RETURNING attempts""", (key,)).fetchone()[0]
    if count > 25:
        raise HTTPException(429, "Try again later")


class Activation(BaseModel):
    code: SecretStr = Field(min_length=40, max_length=80)
    password: SecretStr = Field(min_length=12, max_length=128)


@app.post("/api/pilot/activate", dependencies=[Depends(budget)])
def activate(item: Activation):
    salt = secrets.token_hex(16)
    code = hashlib.sha256(item.code.get_secret_value().encode()).hexdigest()
    with main.db() as c:
        if not c.execute("SELECT pilot.redeem(?,?,?)",
                         (code, salt, auth.digest(item.password.get_secret_value(), salt))).fetchone()[0]:
            raise HTTPException(400, "Invalid or expired invitation")
    return {"activated": True}


for path, module in (("auth", auth), ("staff-auth", staff_auth)):
    app.post(f"/api/{path}/login", dependencies=[Depends(budget)])(module.login)
    app.post(f"/api/{path}/logout")(module.logout)
    app.get(f"/api/{path}/me")(module.me)
app.include_router(circulars.router(main.db, postgres=True, pilot_guard=active))




pilot_setup_ui.register(app, main.db)


class Roster(BaseModel):
    content: str = Field(max_length=60000)
    apply: bool = Field(default=False, strict=True)


@app.post("/api/pilot/roster")
def import_links(item: Roster, authorization: str | None = Header(None)):
    with main.db() as c:
        admin = staff_auth.principal(c, authorization, ("school_admin",))
        return pilot_roster.link(c, admin["school_id"], item.content, item.apply)


@app.post("/api/pilot/enrol")
def enrol(item: Roster, authorization: str | None = Header(None)):
    with main.db() as c:
        admin = staff_auth.principal(c, authorization, ("school_admin",))
        return pilot_roster.enrol(c, admin["school_id"], item.content, item.apply)


def identity(c, authorization):
    try:
        return dict(auth.parent(c, authorization), role="parent")
    except HTTPException as exc:
        if exc.status_code != 401:
            raise
    return staff_auth.principal(c, authorization)


classroom.register(app, main.db, identity)
pilot_learning.register(app, main.db, identity)
pilot_contact.register(app, main.db, identity)
pilot_services.register(app, main.db, identity)


@app.get("/api/pilot/session")
def session(authorization: str | None = Header(None)):
    with main.db() as c:
        user = identity(c, authorization)
        settings = pilot_setup_ui.profile(c, user["school_id"])
        sections = []
        if user["role"] == "staff":
            sections = [x[0] for x in c.execute("""SELECT section FROM pilot.assignments
                        WHERE school=? AND teacher=? ORDER BY section""", (user["school_id"], user["id"]))]
        return {"school": settings["title"], "profile": settings, "name": user["display_name"], "role": user["role"], "sections": sections}


@app.post("/api/chat")
def policy_answer(item: main.Question, authorization: str | None = Header(None)):
    with main.db() as c:
        user = identity(c, authorization)
    result = main.fallback_search(item.question, school_id=user["school_id"])
    return result or {"answer":"No approved answer found. Please contact your school.",
                      "needs_staff":True}


@app.get("/api/pilot/notifications")
def notifications(authorization: str | None = Header(None)):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from . import reminders
    with main.db() as c:
        user = auth.parent(c, authorization)
        prefs = reminders.read(c, user)
        today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
        due = reminders.upcoming(c, user["school_id"], user["id"], prefs, today)
        channels = [name for name in ("email","whatsapp") if getattr(prefs, name)]
        digest = "Open School Assistant to check tomorrow’s reminders."
        previews = [{"channel": channel, "message": digest,
                     "status": "preview" if due else "nothing due"} for channel in channels]
        return {"previews":previews,"outbound":False,"channels":channels,"hour":prefs.hour,"delivery":"preview",
                "circulars":sorted({notice for notice,_ in due})}
