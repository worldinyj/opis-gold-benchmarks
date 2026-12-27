"""상용화 계획서 3장의 통과 기준을 확인한다."""
import io
import json
import os
import signal
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import PW, ROOT, User, make_pdf
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from opis_web import cli
from opis_web import security as S
from opis_web.app import create_app
from opis_web.config import Settings
from opis_web.db import audit, connect, migrate, open_db, tx, verify_audit


def routes(app):
    for r in app.routes:
        if isinstance(r, APIRoute):
            path = r.path.format(**{p: "1" if p == "uid" else "x" for p in r.param_convertors})
            for m in r.methods:
                yield m, path


# ---------------------------------------------------------------- P2 보안
def test_every_api_needs_login_and_role(env):
    anon = TestClient(env.app, base_url="http://127.0.0.1")
    seen = 0
    for m, p in routes(env.app):
        if (m, p) in (("GET", "/"), ("GET", "/healthz"), ("POST", "/api/login")):
            continue
        seen += 1
        assert anon.request(m, p).status_code == 401, (m, p)
        if m == "POST" and p not in ("/api/password", "/api/logout"):
            body = {"json": {"archived": True, "run_id": 1, "action": "confirm", "title": "t", "username": "abc", "name": "n", "role": "viewer", "password": "x"}}
            if p == "/api/cases":
                body = {"files": {"file": ("a.pdf", make_pdf())}}
            assert env.view.c.request(m, p, **body).status_code == 403, (m, p)
            assert env.rev.c.request(m, p, headers={"X-CSRF-Token": "wrong"}, **body).status_code == 403, (m, p)
    assert seen > 20
    for p in ("/api/users", "/api/audit", "/api/stats", "/api/feedback.jsonl"):
        assert env.rev.get(p).status_code == 403 and env.boss.get(p).status_code == 200, p


def test_headers_cookie_and_host(env):
    r = env.rev.get("/")
    assert "script-src 'self'" in r.headers["content-security-policy"] and r.headers["x-frame-options"] == "DENY"
    assert env.rev.get("/api/me").headers["cache-control"] == "no-store"
    assert env.rev.get("/docs").status_code == 404 and env.rev.get("/openapi.json").status_code == 404
    r = TestClient(env.app, base_url="http://127.0.0.1").post("/api/login", json={"username": "rev", "password": PW})
    ck = r.headers["set-cookie"].lower()
    assert "httponly" in ck and "samesite=strict" in ck
    assert TestClient(env.app, base_url="http://evil.example").get("/").status_code == 400
    assert env.rev.get("/static/../opis_web/app.py").status_code in (401, 404)


def test_login_limit_and_no_password_leak(env):
    c = TestClient(env.app, base_url="http://127.0.0.1")
    for _ in range(5):
        assert c.post("/api/login", json={"username": "rev", "password": "bad-bad-bad-1"}).status_code == 401
    assert c.post("/api/login", json={"username": "REV", "password": PW}).status_code == 429
    raw = env.cfg.db_path.read_bytes() + env.cfg.db_path.with_name("opis.db-wal").read_bytes()
    assert PW.encode() not in raw and b"bad-bad-bad-1" not in raw


def test_session_expiry_logout_and_disable(env):
    u = env.login("rev")
    with open_db(env.cfg.db_path) as c:
        c.execute("UPDATE sessions SET last_seen=?", (time.time() - env.cfg.idle_minutes * 60 - 5,))
    assert u.get("/api/me").status_code == 401
    u, boss = env.login("rev"), env.login("boss")
    token = u.c.cookies["opis_session"]
    assert u.post("/api/logout").status_code == 200
    assert u.c.get("/api/me", headers={"Cookie": f"opis_session={token}"}).status_code == 401
    u = env.login("rev2")
    uid = {x["username"]: x["id"] for x in boss.get("/api/users").json()}
    assert boss.post(f"/api/users/{uid['rev2']}", {"active": False}).status_code == 200
    assert u.get("/api/me").status_code == 401
    assert boss.post(f"/api/users/{uid['boss']}", {"role": "viewer"}).status_code == 409


def test_temporary_password_must_change(env):
    assert env.boss.post("/api/users", {"username": "newbie", "name": "새", "role": "viewer", "password": "short"}).status_code == 400
    assert env.boss.post("/api/users", {"username": "newbie", "name": "새", "role": "viewer", "password": "temporary-pass-1"}).status_code == 200
    u = env.login("newbie", "temporary-pass-1")
    assert u.get("/api/cases").status_code == 403
    assert u.post("/api/password", {"current": "temporary-pass-1", "new": PW}).status_code == 200 and u.get("/api/cases").status_code == 200


def test_refuses_plain_http_exposure():
    with pytest.raises(SystemExit):
        Settings(host="0.0.0.0").check_exposure()
    Settings(host="0.0.0.0", https=True).check_exposure()


# ---------------------------------------------------------------- P6 입력
def test_upload_limits(env):
    assert env.rev.upload(b"hello").status_code == 400
    assert env.rev.upload(b"%PDF-1.4 broken").status_code == 400
    assert env.rev.upload(event_date="2024-02-31").status_code == 400
    env.cfg.max_pages = 2
    assert env.rev.upload(make_pdf(["page"] * 3)).status_code == 400
    env.cfg.max_upload_mb = 1
    assert env.rev.upload(make_pdf(tail=b"x" * 2 ** 21)).status_code == 413

    def chunks():  # 길이를 알리지 않고 보내도 막는다
        for _ in range(40):
            yield b"x" * 65536
    r = env.rev.c.post("/api/cases", content=chunks(), headers={"Content-Type": "multipart/form-data; boundary=zz"})
    assert r.status_code in (400, 413)
    assert list(env.cfg.files_dir.iterdir()) == [] and env.rev.get("/api/cases").json()["total"] == 0


def test_duplicate_and_names(env):
    s = env.rev.ready()
    assert (s["event_date"], s["plant"], s["unit"], s["title"], s["case_id"]) == ("2024-01-02", "월성2발", "3호기", "시험 사건", "EV-2024010201")
    assert env.rev.upload().status_code == 409
    r = env.rev.upload(allow_duplicate="true")
    assert r.status_code == 200 and r.json()["case_id"] == "EV-2024010202"
    assert env.rev.get("/api/cases", params={"q": "월성2발 시험"}).json()["total"] == 2
    assert env.rev.get("/api/cases", params={"q": "%"}).json()["total"] == 0


# ---------------------------------------------------------------- P4 분석
def test_outage_resume_without_recompute(env, model):
    model.delay = 0.005
    cid = env.rev.upload().json()["id"]
    while len(model.decides) < 10:
        time.sleep(0.002)
    model.down = True
    s = env.rev.wait(cid, ("error",))
    assert "모델 서버" in s["run"]["error"]
    n = s["run"]["done"]
    model.down = False
    assert env.rev.post(f"/api/cases/{cid}/retry").status_code == 200
    s = env.rev.wait(cid)
    assert 10 <= n < 40 and len(model.decides) == 40 == len(set(model.decides)) and model.generates == 3
    assert all(a["judged"] for a in s["attributes"])


def test_resume_refused_if_model_changed(env, model):
    model.delay = 0.005
    cid = env.rev.upload().json()["id"]
    while len(model.decides) < 5:
        time.sleep(0.002)
    assert env.rev.post(f"/api/cases/{cid}/cancel").status_code == 200
    env.rev.wait(cid, ("cancelled",))
    model.info = {"adapter_sha256": "other"}
    env.rev.post(f"/api/cases/{cid}/retry")
    assert "모델이 바뀌어" in env.rev.wait(cid, ("error",))["run"]["error"]


@pytest.mark.parametrize("p,mass", [(0.9, 0.2), (float("nan"), 1.0), (1.7, 1.0)])
def test_bad_model_answer_is_error_not_judgment(env, model, p, mass):
    model.p, model.mass = (lambda code: p), mass
    s = env.rev.wait(env.rev.upload().json()["id"], ("error",))
    assert "true/false" in s["run"]["error"] and not any(a["judged"] for a in s["attributes"])


def test_rerun_keeps_old_run(env, model):
    s = env.rev.ready()
    assert env.rev.review(s, "PA1", "confirm").status_code == 200
    model.p, model.delay = (lambda code: 0.8 if code == "WE1" else 0.1), 0.01
    rid = env.rev.post(f"/api/cases/{s['id']}/rerun", {"model": "fake2"}).json()["run"]
    assert env.rev.post(f"/api/cases/{s['id']}/rerun", {}).status_code == 409
    assert env.rev.review(s, "QA1", "confirm").status_code == 409  # 분석 중에는 검토 불가
    new = env.rev.wait(s["id"])
    assert new["current_run"] == rid and [a["code"] for a in new["attributes"] if a["vulnerable"]] == ["WE1"]
    old = env.rev.get(f"/api/cases/{s['id']}?run={s['run']['id']}").json()
    assert next(a for a in old["attributes"] if a["code"] == "PA1")["review"]["action"] == "confirm"
    assert env.rev.review(s, "QA1", "confirm").status_code == 409  # 옛 분석에는 저장되지 않음


def test_kill_and_restart(cfg, model, tmp_path):
    """앱 프로세스를 강제로 죽여도 다시 켜면 이어서 끝낸다."""
    create = {"OPIS_DATA": str(cfg.data_dir), "OPIS_PROFILES": str(cfg.profiles_dir), "OPIS_MODELS": "fake", "OPIS_OCR": "0"}
    cli.create_admin(cfg, "boss", "관리자", PW)
    with socket.socket() as k:
        k.bind(("127.0.0.1", 0))
        port = k.getsockname()[1]
    env = {**os.environ, **create, "OPIS_PORT": str(port)}

    def start():
        p = subprocess.Popen([sys.executable, "-m", "opis_web", "serve"], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(400):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=1)
                return p
            except OSError:
                assert p.poll() is None
                time.sleep(0.05)
        raise AssertionError("앱이 켜지지 않음")

    import httpx
    model.delay = 0.02
    p = start()
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}") as h:
            h.headers["X-CSRF-Token"] = h.post("/api/login", json={"username": "boss", "password": PW}).json()["csrf"]
            cid = h.post("/api/cases", files={"file": ("a.pdf", make_pdf())}).json()["id"]
            while len(model.decides) < 12:
                time.sleep(0.005)
            p.send_signal(signal.SIGKILL)
            p.wait()
            p = start()
            for _ in range(800):
                s = h.get(f"/api/cases/{cid}").json()  # 로그인도 유지된다
                if s["run"]["status"] == "done":
                    break
                time.sleep(0.02)
            assert s["run"]["status"] == "done" and set(model.decides) == {a["code"] for a in s["attributes"]}
            assert len(model.decides) <= 41  # 죽는 순간 계산하던 하나만 다시 할 수 있다
        twice = subprocess.run([sys.executable, "-m", "opis_web", "serve"], cwd=ROOT, env={**env, "OPIS_PORT": "0" if False else str(port + 1)},
                               capture_output=True, text=True, timeout=30)
        assert twice.returncode != 0 and "이미 실행 중" in twice.stdout + twice.stderr
    finally:
        p.kill()
        p.wait()


# ---------------------------------------------------------------- P5 검토
def test_review_rules_and_conflict(env):
    s = env.rev.ready()
    assert env.rev.review(s, "PA1", "drop").status_code == 400  # 이유 필수
    assert env.rev.review(s, "PA2", "confirm").status_code == 400
    assert env.rev.review(s, "PA1", "add", reason="x", rationale="y").status_code == 400
    assert env.rev.review(s, "PA1", "confirm").status_code == 200
    r = env.rev2.review(s, "PA1", "drop", reason="늦은 저장")
    assert r.status_code == 409 and "이름rev" in r.json()["detail"]
    s = env.rev2.get(f"/api/cases/{s['id']}").json()
    rv = next(a for a in s["attributes"] if a["code"] == "PA1")["review"]
    assert rv["action"] == "confirm" and rv["reviewer"] == "rev"
    pid = s["attributes"][0]["gen"]["evidence"][0]["para_id"]
    ev = [{"para_id": pid, "quote": "Report  body"}, {"para_id": pid, "quote": "없는 말"}, {"para_id": "", "quote": ""}]
    assert env.rev2.review(s, "PA1", "modify", seen=rv["id"], reason="고침", rationale="새 사유", evidence=ev).status_code == 200
    h = env.view.get(f"/api/cases/{s['id']}/history/PA1").json()
    assert [(x["action"], x["reviewer"]) for x in h] == [("confirm", "rev"), ("modify", "rev2")]
    assert [e["found"] for e in h[1]["evidence"]] == [True, False]


def test_evidence_paragraph_is_found_from_quote(env):
    s = env.rev.ready()
    paras = env.view.get(f"/api/cases/{s['id']}/paragraphs").json()
    assert paras and all(p["para_id"] and p["pdf_page"] and p["text"] for p in paras)
    assert env.view.get("/api/cases/none/paragraphs").status_code == 404
    last = paras[-1]
    first = next(p for p in paras if "".join(last["text"].split()) in "".join(p["text"].split()))
    ev = [{"para_id": "", "quote": " ".join(last["text"])}, {"para_id": "", "quote": "보고서에 없는 말"}]
    assert env.rev.review(s, "PA1", "modify", reason="고침", rationale="새 사유", evidence=ev).status_code == 200
    got = env.view.get(f"/api/cases/{s['id']}/history/PA1").json()[0]["evidence"]
    assert (got[0]["para_id"], got[0]["pdf_page"], got[0]["found"]) == (first["para_id"], first["pdf_page"], True)
    assert (got[1]["para_id"], got[1]["found"]) == ("", False)


def test_simultaneous_reviews_only_one_wins(env):
    s = env.rev.ready()
    gate = threading.Barrier(8)

    def go(i):
        u = env.login("rev" if i % 2 else "rev2")
        gate.wait()
        return u.review(s, "PA1", "confirm" if i % 2 else "drop", reason="r").status_code
    with ThreadPoolExecutor(8) as ex:
        codes = sorted(ex.map(go, range(8)))
    assert codes == [200] + [409] * 7


def test_finalize_locks(env):
    s = env.rev.ready()
    fin = lambda u, **kw: u.post(f"/api/cases/{s['id']}/finalize", {"run_id": s["run"]["id"], **kw})
    assert fin(env.rev).status_code == 409 and env.rev.get("/api/results").json() == []
    env.rev.review_all(s)
    assert fin(env.rev).status_code == 200 and len(env.view.get("/api/results").json()) == 1
    assert env.rev.review(s, "PA2", "add", reason="r", rationale="r").status_code == 409
    assert env.rev.post(f"/api/cases/{s['id']}/rerun", {}).status_code == 409
    assert fin(env.rev2, undo=True).status_code == 403
    assert fin(env.rev, undo=True).status_code == 200


# ---------------------------------------------------------------- P1·P3 저장과 감사
def test_parallel_writes_lose_nothing(tmp_path):
    db = tmp_path / "a.db"
    migrate(db)

    def go(i):
        for j in range(25):
            with open_db(db) as c, tx(c):
                audit(c, f"u{i}", "", "동작", str(j))
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(go, range(8)))
    with open_db(db) as c:
        assert verify_audit(c)[:2] == ([], 200)


def test_audit_detects_tampering(env):
    s = env.rev.ready()
    env.rev.review(s, "PA1", "confirm")
    log = env.boss.get("/api/audit").json()
    assert log["ok"] and {"검토", "보고서 올림", "로그인"} <= {x["action"] for x in log["items"]}
    with open_db(env.cfg.db_path) as c:
        c.execute("UPDATE audit SET username='other' WHERE action='검토'")
        assert verify_audit(c)[0]
        c.execute("UPDATE audit SET username='rev' WHERE action='검토'")
        assert not verify_audit(c)[0]
        c.execute("DELETE FROM audit WHERE id=3")
    assert not env.boss.get("/api/audit").json()["ok"]


def test_failed_change_leaves_no_trace(tmp_path):
    db = tmp_path / "a.db"
    migrate(db)
    with open_db(db) as c:
        with pytest.raises(RuntimeError):
            with tx(c):
                audit(c, "a", "", "x")
                raise RuntimeError
        assert c.execute("SELECT COUNT(*) FROM audit").fetchone()[0] == 0


# ---------------------------------------------------------------- P6 출력 · P8 관리
def test_excel_has_no_formula(env):
    s = env.rev.ready(title="=HYPERLINK(\"http://x\")")
    assert env.view.get(f"/api/cases/{s['id']}/export.xlsx").status_code == 409
    env.rev.review_all(s)
    assert env.rev.review(s, "PA2", "add", reason="+cmd", rationale="=2+2\x07").status_code == 200
    env.rev.post(f"/api/cases/{s['id']}/finalize", {"run_id": s["run"]["id"]})
    for url, sheets in ((f"/api/cases/{s['id']}/export.xlsx", 4), ("/api/results.xlsx", 4)):
        r = env.view.get(url)
        wb = load_workbook(io.BytesIO(r.content))
        cells = [c for ws in wb for row in ws.iter_rows() for c in row]
        assert r.status_code == 200 and len(wb.sheetnames) == sheets and not any(c.data_type == "f" for c in cells)
        assert "=2+2" in [c.value for c in cells]


def test_feedback_marks_human_labels(env):
    s = env.rev.ready()
    env.rev.review(s, "PA1", "drop", reason="아님")
    env.rev.review(s, "QA1", "confirm")
    env.rev.review(s, "CL1", "confirm")
    env.rev.review(s, "WE1", "add", reason="놓침", rationale="사유")
    env.rev.post(f"/api/cases/{s['id']}/finalize", {"run_id": s["run"]["id"]})
    rows = {r["attribute"]: r for r in map(json.loads, env.boss.get("/api/feedback.jsonl").text.splitlines())}
    assert len(rows) == 40 and sum(r["label_source"] == "human" for r in rows.values()) == 4
    assert [rows[k]["vulnerable"] for k in ("PA1", "QA1", "WE1", "PA2")] == [False, True, True, False]
    st = env.boss.get("/api/stats").json()["가짜 fake"]
    assert (st["cases"], st["kept"], st["dropped"], st["added"]) == (1, 2, 1, 1)


def test_archive_hides_case(env):
    s = env.rev.ready()
    assert env.boss.post(f"/api/cases/{s['id']}/archive", {"archived": True}).status_code == 200
    assert env.rev.get("/api/cases").json()["total"] == 0 and env.boss.get("/api/cases?archived=true").json()["total"] == 1
    assert env.rev.review(s, "PA1", "confirm").status_code == 409


# ---------------------------------------------------------------- P9 운영
def dump(path):
    with open_db(path) as c:
        return {t: [tuple(r) for r in c.execute(f"SELECT * FROM {t} ORDER BY 1,2")] for t in ("users", "cases", "paragraphs", "runs", "judgments", "reviews", "audit")}


def test_backup_restore_roundtrip(env, tmp_path, capsys):
    s = env.rev.ready()
    env.rev.review_all(s)
    z = cli.backup(env.cfg, tmp_path / "bk")  # 앱이 실행 중인 상태
    cli.restore(z, tmp_path / "new")
    assert dump(tmp_path / "new/opis.db") == dump(env.cfg.db_path)
    assert (tmp_path / f"new/files/{s['id']}.pdf").read_bytes() == make_pdf()
    with pytest.raises(SystemExit):
        cli.restore(z, tmp_path / "new")
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(z) as a, zipfile.ZipFile(bad, "w") as b:
        for n in a.namelist():
            b.writestr(n, a.read(n) + (b"x" if n.startswith("files/") else b""))
    with pytest.raises(SystemExit):
        cli.restore(bad, tmp_path / "new2")
    assert cli.check(env.cfg) == 0
    (env.cfg.files_dir / f"{s['id']}.pdf").write_bytes(b"changed")
    assert cli.check(env.cfg) == 1


def test_import_v1(cfg, tmp_path):
    from opis_web.jobs import TAX
    import hashlib
    d = tmp_path / "v1/cases/0123456789ab"
    d.mkdir(parents=True)
    (d / "report.pdf").write_bytes(make_pdf())
    para = {"para_id": "EV-2020010101-p001-01", "pdf_page": 1, "print_page": None, "section": "표지", "header": "h", "text": "본문"}
    (d / "paragraphs.jsonl").write_text(json.dumps(para, ensure_ascii=False) + "\n")
    attrs = [{"code": t["code"], "p_weak": 0.9 if t["code"] == "PA1" else 0.1, "vulnerable": t["code"] == "PA1", "review": None} for t in TAX]
    attrs[0] |= {"gen": {"parse_ok": True, "rationale": "모델", "evidence": []},
                 "review": {"action": "drop", "reason": "아님", "reviewer": "홍", "at": "2026-01-01 00:00:00", "rationale": None, "evidence": None}}
    st = {"id": "0123456789ab", "case_id": "EV-2020010101", "title": "옛 사건", "filename": "a.pdf", "sha256": hashlib.sha256(make_pdf()).hexdigest(),
          "uploaded_at": "2026-01-01 00:00:00", "status": "검토 대기", "threshold": 0.5, "model": "v1 모델", "meta": {"pages": 1, "paragraphs": 1},
          "attributes": attrs, "finalized_at": "2026-01-02 00:00:00", "finalized_by": "홍"}
    (d / "state.json").write_text(json.dumps(st, ensure_ascii=False))
    assert cli.import_v1(cfg, tmp_path / "v1") == (1, 0) and cli.import_v1(cfg, tmp_path / "v1") == (0, 1)
    cli.create_admin(cfg, "boss", "관리자", PW)
    app = create_app(cfg)
    with TestClient(app):
        u = User(app, "boss")
        r = u.get("/api/results").json()
        assert r[0]["dropped"] == ["PA1"] and r[0]["items"] == []
        full = u.get(f"/api/cases/{r[0]['id']}").json()
        assert full["attributes"][0]["review"]["reviewer_name"] == "홍" and full["attributes"][0]["p_weak"] == 0.9


def test_newer_schema_refused(tmp_path):
    db = tmp_path / "a.db"
    migrate(db)
    c = connect(db)
    c.execute("PRAGMA user_version=999")
    c.close()
    with pytest.raises(SystemExit):
        migrate(db)
    assert sqlite3.connect(db).execute("PRAGMA user_version").fetchone()[0] == 999


def test_password_hash():
    h = S.hash_password(PW)
    assert S.check_password(PW, h) and not S.check_password(PW + "x", h) and h != S.hash_password(PW)
