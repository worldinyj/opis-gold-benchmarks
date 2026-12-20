"""SQLite 저장소. 연결은 요청·작업마다 새로 연다. 쓰기는 tx() 안에서만 한다."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

# 순서를 바꾸거나 이미 배포한 항목을 고치지 말고, 뒤에 추가만 한다.
MIGRATIONS = [
    """
    CREATE TABLE users(
      id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE COLLATE NOCASE, name TEXT NOT NULL,
      role TEXT NOT NULL CHECK(role IN ('admin','reviewer','viewer')), pw_hash TEXT NOT NULL,
      must_change INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL);
    CREATE TABLE sessions(
      token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), csrf TEXT NOT NULL,
      created REAL NOT NULL, last_seen REAL NOT NULL);
    CREATE TABLE login_failures(username TEXT NOT NULL, ip TEXT NOT NULL, at REAL NOT NULL);
    CREATE INDEX login_failures_at ON login_failures(at);
    CREATE TABLE cases(
      id TEXT PRIMARY KEY, case_id TEXT NOT NULL UNIQUE, event_date TEXT NOT NULL, plant TEXT NOT NULL, unit TEXT NOT NULL,
      title TEXT NOT NULL, filename TEXT NOT NULL, sha256 TEXT NOT NULL, size INTEGER NOT NULL,
      uploaded_at TEXT NOT NULL, uploaded_by TEXT NOT NULL, meta TEXT, current_run INTEGER,
      finalized_at TEXT, finalized_by TEXT, archived_at TEXT);
    CREATE INDEX cases_sha ON cases(sha256);
    CREATE TABLE paragraphs(
      case_pk TEXT NOT NULL REFERENCES cases(id), seq INTEGER NOT NULL, para_id TEXT NOT NULL, pdf_page INTEGER NOT NULL,
      print_page INTEGER, section TEXT, header TEXT NOT NULL, text TEXT NOT NULL, method TEXT NOT NULL,
      PRIMARY KEY(case_pk, para_id));
    CREATE TABLE runs(
      id INTEGER PRIMARY KEY, case_pk TEXT NOT NULL REFERENCES cases(id), model_key TEXT NOT NULL, model_label TEXT NOT NULL,
      profile TEXT NOT NULL, threshold REAL NOT NULL, model_info TEXT,
      status TEXT NOT NULL CHECK(status IN ('queued','running','done','error','cancelled')),
      phase TEXT NOT NULL DEFAULT '', done INTEGER NOT NULL DEFAULT 0, total INTEGER NOT NULL DEFAULT 0, phase_started REAL,
      cancel INTEGER NOT NULL DEFAULT 0, error TEXT, created_by TEXT NOT NULL, created_at TEXT NOT NULL, finished_at TEXT);
    CREATE INDEX runs_status ON runs(status);
    CREATE INDEX runs_case ON runs(case_pk);
    CREATE TABLE judgments(
      run_id INTEGER NOT NULL REFERENCES runs(id), code TEXT NOT NULL, p_weak REAL NOT NULL, mass REAL NOT NULL, prompt_tokens INTEGER,
      vulnerable INTEGER NOT NULL, excerpt_ids TEXT NOT NULL, warnings TEXT NOT NULL, gen TEXT, PRIMARY KEY(run_id, code));
    CREATE TABLE reviews(
      id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES runs(id), code TEXT NOT NULL,
      action TEXT NOT NULL CHECK(action IN ('confirm','modify','drop','add','clear')), reason TEXT NOT NULL, rationale TEXT,
      evidence TEXT, reviewer TEXT NOT NULL, reviewer_name TEXT NOT NULL, at TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1);
    CREATE UNIQUE INDEX reviews_active ON reviews(run_id, code) WHERE active=1;
    CREATE TABLE audit(
      id INTEGER PRIMARY KEY, at TEXT NOT NULL, username TEXT NOT NULL, ip TEXT NOT NULL, action TEXT NOT NULL,
      target TEXT NOT NULL, detail TEXT NOT NULL, prev TEXT NOT NULL, hash TEXT NOT NULL);
    """,
]


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def connect(path: Path) -> sqlite3.Connection:
    c = sqlite3.connect(path, timeout=30, isolation_level=None)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.execute("PRAGMA synchronous=FULL")
    return c


@contextmanager
def open_db(path: Path):
    c = connect(path)
    try:
        yield c
    finally:
        c.close()


@contextmanager
def tx(c: sqlite3.Connection):
    """쓰기 잠금을 먼저 얻으므로, 안에서 읽고 판단한 뒤 써도 다른 쓰기가 끼어들지 못한다."""
    c.execute("BEGIN IMMEDIATE")
    try:
        yield c
    except BaseException:
        c.execute("ROLLBACK")
        raise
    c.execute("COMMIT")


def migrate(path: Path):
    with open_db(path) as c:
        c.execute("PRAGMA journal_mode=WAL")
        v = c.execute("PRAGMA user_version").fetchone()[0]
        if v > len(MIGRATIONS):
            raise SystemExit(f"자료가 더 새 버전의 앱으로 만들어졌습니다(자료 {v}, 앱 {len(MIGRATIONS)}). 앱을 업데이트하세요.")
        for i in range(v, len(MIGRATIONS)):
            with tx(c):
                for stmt in MIGRATIONS[i].split(";"):
                    if stmt.strip():
                        c.execute(stmt)
                c.execute(f"PRAGMA user_version={i + 1}")
    if path.exists():
        path.chmod(0o600)


# ---------------------------------------------------------------- 감사 기록(앞 기록의 해시를 이어 붙임)
def _digest(prev, at, username, ip, action, target, detail):
    return hashlib.sha256(json.dumps([prev, at, username, ip, action, target, detail], ensure_ascii=False).encode()).hexdigest()


def audit(c, username, ip, action, target="", detail=None):
    """반드시 tx() 안에서 부른다. 변경과 기록이 함께 저장되거나 함께 취소된다."""
    if not c.in_transaction:
        raise RuntimeError("audit() 는 tx() 안에서만 부를 수 있습니다")
    last = c.execute("SELECT hash FROM audit ORDER BY id DESC LIMIT 1").fetchone()
    prev = last["hash"] if last else ""
    at, d = now(), json.dumps(detail or {}, ensure_ascii=False, sort_keys=True)
    c.execute("INSERT INTO audit(at,username,ip,action,target,detail,prev,hash) VALUES(?,?,?,?,?,?,?,?)",
              (at, username, ip, action, target, d, prev, _digest(prev, at, username, ip, action, target, d)))


def verify_audit(c):
    """(문제 목록, 건수, 마지막 해시). 맨 끝을 잘라낸 경우는 따로 보관한 마지막 해시와 비교해야 알 수 있다."""
    prev, want, bad, n = "", 1, [], 0
    for r in c.execute("SELECT * FROM audit ORDER BY id"):
        n += 1
        if r["id"] != want:
            bad.append(f"{want}번 기록이 없습니다")
        if r["prev"] != prev or r["hash"] != _digest(r["prev"], r["at"], r["username"], r["ip"], r["action"], r["target"], r["detail"]):
            bad.append(f"{r['id']}번 기록이 바뀌었습니다")
        prev, want = r["hash"], r["id"] + 1
    return bad, n, prev
