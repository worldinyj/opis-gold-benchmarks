"""비밀번호, 세션, 로그인 시도 제한."""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time

ROLES = {"admin": 3, "reviewer": 2, "viewer": 1}
ROLE_KO = {"admin": "관리자", "reviewer": "검토자", "viewer": "열람자"}
MIN_PASSWORD, MAX_PASSWORD = 10, 200
FAIL_WINDOW, FAIL_LIMIT, IP_LIMIT = 15 * 60, 5, 30
_N, _R, _P = 2 ** 15, 8, 1


def hash_password(pw: str) -> str:
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=_N, r=_R, p=_P, maxmem=2 ** 27)
    return f"scrypt${_N}${_R}${_P}${base64.b64encode(salt).decode()}${base64.b64encode(h).decode()}"


def check_password(pw: str, stored: str) -> bool:
    _, n, r, p, salt, h = stored.split("$")
    got = hashlib.scrypt(pw.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p), maxmem=2 ** 27)
    return hmac.compare_digest(got, base64.b64decode(h))


_DUMMY = hash_password(secrets.token_hex(16))  # 없는 계정도 같은 시간이 걸리게 한다


def password_problem(pw: str, username: str = "") -> str:
    if len(pw) < MIN_PASSWORD:
        return f"비밀번호는 {MIN_PASSWORD}자 이상이어야 합니다."
    if len(pw) > MAX_PASSWORD:
        return "비밀번호가 너무 깁니다."
    if len(set(pw)) < 5:
        return "같은 글자가 너무 많습니다."
    if username and username.lower() in pw.lower():
        return "비밀번호에 아이디를 넣을 수 없습니다."
    return ""


def _h(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def blocked(c, username, ip) -> bool:
    since = time.time() - FAIL_WINDOW
    same = c.execute("SELECT COUNT(*) FROM login_failures WHERE username=? AND ip=? AND at>?", (username.lower(), ip, since)).fetchone()[0]
    addr = c.execute("SELECT COUNT(*) FROM login_failures WHERE ip=? AND at>?", (ip, since)).fetchone()[0]
    return same >= FAIL_LIMIT or addr >= IP_LIMIT


def note_failure(c, username, ip):
    c.execute("DELETE FROM login_failures WHERE at<?", (time.time() - FAIL_WINDOW,))
    c.execute("INSERT INTO login_failures VALUES(?,?,?)", (username.lower(), ip, time.time()))


def authenticate(c, username, pw):
    u = c.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    ok = check_password(pw, u["pw_hash"] if u else _DUMMY)
    return u if ok and u and u["active"] else None


def start_session(c, user_id):
    token, csrf, t = secrets.token_urlsafe(32), secrets.token_urlsafe(24), time.time()
    c.execute("INSERT INTO sessions VALUES(?,?,?,?,?)", (_h(token), user_id, csrf, t, t))
    return token, csrf


def find_session(c, token, hours, idle_minutes):
    if not token:
        return None
    s = c.execute("""SELECT s.token_hash, s.csrf, s.created, s.last_seen, u.id, u.username, u.name, u.role, u.must_change
                     FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND u.active=1""", (_h(token),)).fetchone()
    t = time.time()
    if not s or t - s["created"] > hours * 3600 or t - s["last_seen"] > idle_minutes * 60:
        return None
    if t - s["last_seen"] > 60:
        c.execute("UPDATE sessions SET last_seen=? WHERE token_hash=?", (t, s["token_hash"]))
    return s


def end_session(c, token):
    c.execute("DELETE FROM sessions WHERE token_hash=?", (_h(token),))


def end_user_sessions(c, user_id, keep=""):
    c.execute("DELETE FROM sessions WHERE user_id=? AND token_hash<>?", (user_id, keep))


def purge_sessions(c, hours):
    c.execute("DELETE FROM sessions WHERE created<?", (time.time() - hours * 3600,))
