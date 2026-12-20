"""모델 없이 Gemma 서버의 HTTP 부분과 tokens 발췌 규칙을 확인."""
import http.client
import json
import sys
import threading

import pytest
from conftest import ROOT

sys.path.insert(0, str(ROOT / "model_servers/gemma_mlx"))
import server as GS  # noqa: E402

from opis_web import backends as B  # noqa: E402
from opis_web.jobs import TAX  # noqa: E402
from opis_web.prompting import Prompter  # noqa: E402


class Fake:
    info = {"adapter_sha256": "abc"}

    def __init__(self):
        self.hold, self.threads = threading.Event(), set()

    def count(self, d):
        return {"texts": [len(t) for t in d["texts"]], "chats": [sum(len(m["content"]) for m in c) for c in d["chats"]]}

    def decide(self, d):
        self.threads.add(threading.get_ident())
        if d["messages"] == "slow":
            self.hold.wait(10)
        if d["messages"] == "boom":
            raise RuntimeError
        return {"p_weak": 0.7, "mass": 1.0, "prompt_tokens": 3}

    def generate(self, d):
        return {"text": d["prefix"] + "x"}


@pytest.fixture
def gs():
    eng = Fake()
    s = GS.Server(eng, 0)
    t = threading.Thread(target=s.run)
    t.start()
    port = s.http.server_port
    yield eng, port, B.make({"backend": "http", "url": f"http://127.0.0.1:{port}", "expect_adapter_sha256": "abc", "generate_prefix": "P"})
    eng.hold.set()
    s.stop()
    t.join(5)


def raw(port, method, path, body=None, **headers):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request(method, path, body, headers)
    r = c.getresponse()
    r.read()
    return r.status


def test_protocol(gs):
    eng, port, be = gs
    assert be.health()["status"] == "ok" and be.decide([]) == (0.7, 1.0, 3) and be.generate([], 5) == "Px"
    with pytest.raises(B.BackendDown):
        be.decide("boom")
    assert be.decide([])[0] == 0.7  # 오류 뒤에도 계속 동작
    with pytest.raises(B.BackendBad):
        B.make({"backend": "http", "url": be.p["url"], "expect_adapter_sha256": "other"}).health()
    js = {"Content-Type": "application/json"}
    assert raw(port, "POST", "/decide", b"{}", **js) == 400 and raw(port, "POST", "/decide", b"[", **js) == 400
    assert raw(port, "POST", "/decide", b"{}") == 400 and raw(port, "POST", "/info", b"{}", **js) == 404
    assert raw(port, "GET", "/health", Host="evil.example") == 404


def test_health_answers_while_busy_and_one_model_thread(gs):
    eng, port, be = gs
    t = threading.Thread(target=be.decide, args=("slow",))
    t.start()
    while not eng.threads:
        pass
    assert be.health()["status"] == "ok"
    eng.hold.set()
    t.join(5)
    be.decide([])
    assert len(eng.threads) == 1


def test_token_excerpt_stops_at_budget():
    class Count:
        def count(self, texts=(), chats=()):
            return [len(t) for t in texts], [len(json.dumps(c, ensure_ascii=False)) for c in chats]
    paras = [{"para_id": f"X-p001-{i:02d}", "header": f"[X-p001-{i:02d}]", "section": "표지", "pdf_page": 1, "text": "규정 절차 준수 " * (5 + i)} for i in range(30)]
    base = Prompter({"excerpt": {"mode": "tokens", "max_seq": 10 ** 6, "body_cap": 900}}, Count(), "X", paras)
    _, ids = base.build(TAX[0])
    used = sum(base.cost[i] for i in ids)
    order = [p["para_id"] for _, p in base.index.rank(f"{TAX[0]['code']} {TAX[0]['name']} {TAX[0]['definition']}")]
    assert ids == order[:len(ids)] and used <= 900 < used + base.cost[order[len(ids)]]
