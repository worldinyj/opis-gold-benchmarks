import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from opis_web.app import create_app  # noqa: E402
from opis_web.cli import create_admin  # noqa: E402
from opis_web.config import Settings  # noqa: E402

PW = "test-Only-pass-91"  # 검사용 임시 자료에서만 쓰는 값


def make_pdf(pages=("Report body text number one. " * 6,), tail=b""):
    """외부 도구 없이 만드는 작은 PDF."""
    objs = [b"<</Type/Catalog/Pages 2 0 R>>", None, b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    kids = []
    for t in pages:
        lines = [t[i:i + 80] for i in range(0, len(t), 80)]
        body = ("BT /F1 10 Tf 40 780 Td 14 TL " + " ".join(f"({x}) Tj T*" for x in lines) + " ET").encode()
        objs.append(b"<</Length %d>>stream\n%s\nendstream" % (len(body), body))
        objs.append(b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Resources<</Font<</F1 3 0 R>>>>/Contents %d 0 R>>" % len(objs))
        kids.append(len(objs))
    objs[1] = b"<</Type/Pages/Kids[%s]/Count %d>>" % (b" ".join(b"%d 0 R" % k for k in kids), len(kids))
    out, off = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        off.append(len(out))
        out += b"%d 0 obj%s endobj\n" % (i, o)
    x = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % n for n in off)
    return out + b"trailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x) + tail


class FakeModel:
    """공용 HTTP 방식의 가짜 모델 서버. 값과 고장을 검사마다 정한다."""

    def __init__(self):
        self.decides, self.generates, self.delay, self.down, self.p, self.mass, self.info = [], 0, 0, False, None, 1.0, {"adapter_sha256": "a1"}
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def send(self, d, code=200):
                b = json.dumps(d).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                self.send({"status": "ok", **outer.info})

            def do_POST(self):
                d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if outer.down:
                    return self.send({"error": "down"}, 503)
                if self.path == "/count":
                    return self.send({"texts": [len(t) for t in d["texts"]], "chats": [sum(len(m["content"]) for m in c) for c in d["chats"]]})
                user = d["messages"][-1]["content"]
                code = user.split("[평가 속성] ", 1)[1].split(" ", 1)[0]
                time.sleep(outer.delay)
                if self.path == "/decide":
                    outer.decides.append(code)
                    p = outer.p(code) if outer.p else (0.9 if code in ("PA1", "QA1", "CL1") else 0.1)
                    return self.send({"p_weak": p, "mass": outer.mass, "prompt_tokens": 100})
                outer.generates += 1
                pid = user.split("[보고서 발췌]\n[", 1)[1].split("]", 1)[0]
                self.send({"text": json.dumps({"vulnerable": True, "rationale": "=1+1 사유", "evidence": [{"span_id": pid, "quote": "Report body"}]})})

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_port}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()


@pytest.fixture
def model():
    m = FakeModel()
    yield m
    m.srv.shutdown()
    m.srv.server_close()


@pytest.fixture
def cfg(tmp_path, model):
    prof = tmp_path / "profiles"
    prof.mkdir()
    for key in ("fake", "fake2"):
        (prof / f"{key}.json").write_text(json.dumps({"key": key, "label": f"가짜 {key}", "backend": "http", "url": model.url, "threshold": 0.5,
                                                      "max_tokens": 50, "max_prompt_tokens": 4096, "excerpt": {"mode": "estimate", "budget": 2048}}))
    return Settings(data_dir=tmp_path / "data", profiles_dir=prof, models=["fake", "fake2"], ocr=False, retry_waits=(0.01, 0.01))


class User:
    def __init__(self, app, username, pw=PW):
        self.c = TestClient(app, base_url="http://127.0.0.1")
        r = self.c.post("/api/login", json={"username": username, "password": pw})
        assert r.status_code == 200, r.text
        self.c.headers["X-CSRF-Token"] = r.json()["csrf"]

    def get(self, path, **kw):
        return self.c.get(path, **kw)

    def post(self, path, body=None, **kw):
        return self.c.post(path, json={} if body is None else body, **kw) if "files" not in kw else self.c.post(path, **kw)

    def upload(self, data=None, name="2024-01-02_월성2발_3호기_시험_사건.pdf", **form):
        return self.c.post("/api/cases", files={"file": (name, data or make_pdf(), "application/pdf")}, data=form)

    def wait(self, cid, status=("done",), timeout=20):
        end = time.time() + timeout
        while time.time() < end:
            s = self.get(f"/api/cases/{cid}").json()
            if s["runs"][0]["status"] in status:
                return s
            time.sleep(0.01)
        raise AssertionError(s["runs"][0])

    def ready(self, **kw):
        r = self.upload(**kw)
        assert r.status_code == 200, r.text
        return self.wait(r.json()["id"])

    def review(self, s, code, action, seen=None, **kw):
        return self.post(f"/api/cases/{s['id']}/review/{code}", {"run_id": s["run"]["id"], "seen": seen, "action": action, **kw})

    def review_all(self, s):
        for a in s["attributes"]:
            if a["vulnerable"]:
                assert self.review(s, a["code"], "confirm").status_code == 200


@pytest.fixture
def env(cfg):
    """관리자 boss, 검토자 rev·rev2, 열람자 view 가 있는 앱."""
    create_admin(cfg, "boss", "관리자", PW)
    app = create_app(cfg)
    with TestClient(app, base_url="http://127.0.0.1"):
        boss = User(app, "boss")
        for n, role in (("rev", "reviewer"), ("rev2", "reviewer"), ("view", "viewer")):
            assert boss.post("/api/users", {"username": n, "name": f"이름{n}", "role": role, "password": "temporary-pass-1"}).status_code == 200
            u = User(app, n, "temporary-pass-1")
            assert u.post("/api/password", {"current": "temporary-pass-1", "new": PW}).status_code == 200
        yield type("Env", (), {"app": app, "cfg": cfg, "boss": boss, "rev": User(app, "rev"), "rev2": User(app, "rev2"), "view": User(app, "view"),
                               "login": staticmethod(lambda n, pw=PW: User(app, n, pw))})
