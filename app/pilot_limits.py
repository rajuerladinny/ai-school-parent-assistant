"""Bound multipart data and authenticate staff before parsing circular previews."""
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from fastapi import HTTPException

from . import staff_auth


class PreviewLimit:
    limit = 5 * 1024 * 1024 + 128 * 1024

    def __init__(self, app, db, enabled):
        self.app, self.db, self.enabled = app, db, enabled

    def check(self, token):
        with self.db() as c:
            staff_auth.principal(c, token)

    async def __call__(self, scope, receive, send):
        if (scope["type"] != "http" or scope["method"] != "POST"
                or scope["path"].rstrip("/") != "/api/circulars/preview" or not self.enabled()):
            return await self.app(scope, receive, send)
        headers = Headers(scope=scope)
        reject = JSONResponse({"detail": "Circular upload exceeds 5 MB plus form overhead."}, 413)
        try:
            if int(headers.get("content-length", "0")) > self.limit:
                return await reject(scope, receive, send)
        except ValueError:
            return await JSONResponse({"detail": "Invalid content length."}, 400)(scope, receive, send)
        try:
            await run_in_threadpool(self.check, headers.get("authorization"))
        except HTTPException as exc:
            return await JSONResponse({"detail": exc.detail}, exc.status_code)(scope, receive, send)
        body = bytearray()
        while True:
            event = await receive()
            if event["type"] == "http.disconnect":
                return
            chunk = event.get("body", b"")
            if len(body) + len(chunk) > self.limit:
                return await reject(scope, receive, send)
            body.extend(chunk)
            if not event.get("more_body"):
                break
        pending = True

        async def replay():
            nonlocal pending
            if not pending:
                return await receive()
            pending = False
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, send)
