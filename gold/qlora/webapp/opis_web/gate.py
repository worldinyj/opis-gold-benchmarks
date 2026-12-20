"""모든 요청이 지나는 관문: 본문 크기 제한, 로그인, CSRF, 보안 헤더. 기본은 거부이고 OPEN 에 있는 것만 열어 둔다."""
from __future__ import annotations

import hmac
from http.cookies import CookieError, SimpleCookie

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse

from . import security as S
from .db import open_db

COOKIE = "opis_session"
OPEN = {("GET", "/"), ("GET", "/healthz"), ("POST", "/api/login")}
BEFORE_CHANGE = {"/api/me", "/api/password", "/api/logout"}  # 임시 비밀번호 상태에서 쓸 수 있는 것
CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; "
       "form-action 'self'; base-uri 'none'; frame-ancestors 'none'")


class TooBig(Exception):
    pass


def read_cookie(headers):
    try:
        m = SimpleCookie(headers.get(b"cookie", b"").decode("latin-1")).get(COOKIE)
    except CookieError:
        return ""
    return m.value if m else ""


class Gate:
    def __init__(self, app, settings):
        self.app, self.s = app, settings

    def _session(self, token):
        with open_db(self.s.db_path) as c:
            r = S.find_session(c, token, self.s.session_hours, self.s.idle_minutes)
            return dict(r) if r else None

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            if scope["type"] == "lifespan":
                await self.app(scope, receive, send)
            return
        method, path, headers = scope["method"], scope["path"], dict(scope["headers"])
        started = False

        async def send2(msg):
            nonlocal started
            if msg["type"] == "http.response.start":
                started = True
                h = MutableHeaders(scope=msg)
                h["Content-Security-Policy"] = CSP
                h["X-Content-Type-Options"] = "nosniff"
                h["X-Frame-Options"] = "DENY"
                h["Referrer-Policy"] = "no-referrer"
                h["Cross-Origin-Opener-Policy"] = "same-origin"
                h["Cache-Control"] = "no-cache" if path == "/" or path.startswith("/static/") else "no-store"
                if self.s.https:
                    h["Strict-Transport-Security"] = "max-age=31536000"
            await send(msg)

        async def deny(code, text):
            await JSONResponse({"detail": text}, status_code=code)(scope, receive, send2)

        if not ((method, path) in OPEN or (method in ("GET", "HEAD") and path.startswith("/static/"))):
            token = read_cookie(headers)
            user = await run_in_threadpool(self._session, token) if token else None
            if not user:
                return await deny(401, "로그인이 필요합니다.")
            if method not in ("GET", "HEAD") and not hmac.compare_digest(headers.get(b"x-csrf-token", b""), user["csrf"].encode()):
                return await deny(403, "요청을 확인할 수 없습니다. 화면을 새로 고친 뒤 다시 시도하세요.")
            if user["must_change"] and path not in BEFORE_CHANGE:
                return await deny(403, "임시 비밀번호를 먼저 바꾸세요.")
            scope.setdefault("state", {})["user"] = user

        limit = self.s.max_upload_mb * 1024 * 1024 + 65536 if (method, path) == ("POST", "/api/cases") else 1024 * 1024
        too_big = f"파일이 너무 큽니다({self.s.max_upload_mb}MB까지)." if limit > 2 ** 20 else "요청이 너무 큽니다."
        try:
            declared = int(headers.get(b"content-length", b"0"))
        except ValueError:
            return await deny(400, "잘못된 요청입니다.")
        if declared > limit:
            return await deny(413, too_big)
        size = 0

        async def receive2():
            nonlocal size
            msg = await receive()
            size += len(msg.get("body", b""))
            if size > limit:
                raise TooBig
            return msg

        try:
            await self.app(scope, receive2, send2)
        except TooBig:
            if not started:
                await deny(413, too_big)
