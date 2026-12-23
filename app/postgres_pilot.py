"""Isolated development-only PostgreSQL surface for the eight family tools."""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import auth, circulars, main, staff_auth
from .pilot_limits import PreviewLimit


def allowed():
    return (os.getenv("SCHOOL_ENV") in ("development", "test")
            and circulars.enabled(postgres=True))


@asynccontextmanager
async def lifespan(app):
    if not allowed():
        raise RuntimeError("Requires an explicit development or test PostgreSQL pilot")
    with main.db() as c:
        user = c.execute("""SELECT rolsuper OR rolcreatedb OR rolcreaterole OR rolbypassrls
            OR has_schema_privilege('public','CREATE')
            OR has_table_privilege('public.schools','UPDATE')
            OR has_table_privilege('public.school_schema_migrations','UPDATE') AS privileged
            FROM pg_roles WHERE rolname=current_user""").fetchone()
        if not user or user["privileged"]:
            raise RuntimeError("Use a restricted family pilot login")
        for table in ("circulars", "circular_groups", "circular_receipts", "family_reports",
                      "family_children", "child_progress", "reminder_preferences", "reminder_attempts"):
            c.execute(f"SELECT * FROM public.{table} LIMIT 0")
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_exception_handler(RequestValidationError, main.private_validation_error)
app.add_middleware(PreviewLimit, db=main.db, enabled=allowed)
app.middleware("http")(main.response_headers)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])


@app.middleware("http")
async def preview_only(request, call_next):
    if not allowed():
        return JSONResponse({"detail": "Pilot unavailable"}, 404)
    return await call_next(request)


@app.get("/")
def root():
    return RedirectResponse("/circulars")


for path, module in (("auth", auth), ("staff-auth", staff_auth)):
    app.post(f"/api/{path}/login")(module.login)
    app.post(f"/api/{path}/logout")(module.logout)
app.include_router(circulars.router(main.db, postgres=True))
