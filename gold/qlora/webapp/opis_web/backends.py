"""모델 연결. 프로필(JSON)로 모델을 고르고, 앱은 decide / generate / health / count 만 부른다.

backend = llama : llama.cpp llama-server 의 /completion
        = http  : 공용 방식. POST /decide {messages} → {p_weak, mass, prompt_tokens}, POST /generate {messages, max_tokens, prefix} → {text}(prefix 포함),
                  POST /count {texts, chats} → {texts:[n], chats:[n]}, GET /health → {status, ...모델 정보}
        = mock  : 시험용
"""
from __future__ import annotations

import hashlib
import http.client
import json
import math
import re
import urllib.error
import urllib.request
from pathlib import Path


class BackendDown(Exception):
    """연결이 안 되거나 일시적인 오류. 다시 시도할 만하다."""


class BackendBad(Exception):
    """응답은 왔지만 판정으로 쓸 수 없다. 다시 시도해도 같을 가능성이 크다."""


def _post_json(url, payload=None, timeout=900):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read(500).decode("utf-8", "replace")
        raise (BackendDown if e.code >= 500 or e.code == 429 else BackendBad)(f"모델 서버 응답 {e.code}: {body}") from e
    except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException) as e:
        raise BackendDown(f"모델 서버에 연결하지 못했습니다({getattr(e, 'reason', e)})") from e
    except ValueError as e:
        raise BackendBad("모델 서버 응답이 JSON이 아닙니다") from e


TEMPLATES = {
    "chatml-nothink": lambda ms: "".join(f"<|im_start|>{m['role']}\n{m['content']}<|im_end|>\n" for m in ms)
    + "<|im_start|>assistant\n<think>\n\n</think>\n\n",
}


class Llama:
    def __init__(self, p):
        self.p, self.render = p, TEMPLATES[p["template"]]

    def decide(self, messages):
        r = _post_json(self.p["url"] + "/completion", {
            "prompt": self.render(messages) + self.p["decision_prefix"], "n_predict": 1, "n_probs": 20,
            "temperature": 0, "post_sampling_probs": False, "cache_prompt": True})
        try:
            top = {t["token"]: math.exp(t["logprob"]) for t in r["completion_probabilities"][0]["top_logprobs"]}
        except (KeyError, IndexError, TypeError) as e:
            raise BackendBad("모델 서버가 토큰 확률을 주지 않았습니다(llama.cpp 버전 확인)") from e
        pt, pf = top.get(self.p["true_token"], 0.0), top.get(self.p["false_token"], 0.0)
        return (pt / (pt + pf) if pt + pf > 0 else float("nan")), pt + pf, r.get("tokens_evaluated")

    def generate(self, messages, max_tokens):
        return _post_json(self.p["url"] + "/completion", {
            "prompt": self.render(messages), "n_predict": max_tokens, "temperature": 0, "stop": self.p["stop"],
            "cache_prompt": True}).get("content", "").strip()

    def health(self):
        r = _post_json(self.p["url"] + "/health", timeout=3)
        return {"status": r.get("status", "ok")}

    count = None


class Http:
    def __init__(self, p):
        self.p = p

    def decide(self, messages):
        r = _post_json(self.p["url"] + "/decide", {"messages": messages})
        try:
            return float(r["p_weak"]), float(r["mass"]), r.get("prompt_tokens")
        except (KeyError, TypeError, ValueError) as e:
            raise BackendBad("모델 서버의 판정 응답 형식이 다릅니다") from e

    def generate(self, messages, max_tokens):
        return str(_post_json(self.p["url"] + "/generate", {"messages": messages, "max_tokens": max_tokens, "prefix": self.p.get("generate_prefix", "")}).get("text", "")).strip()

    def count(self, texts=(), chats=()):
        r = _post_json(self.p["url"] + "/count", {"texts": list(texts), "chats": list(chats)})
        return r["texts"], r["chats"]

    def health(self):
        h = _post_json(self.p["url"] + "/health", timeout=3)
        want = self.p.get("expect_adapter_sha256")
        if want and h.get("adapter_sha256") != want:
            raise BackendBad("모델 서버의 어댑터가 프로필에 적힌 것과 다릅니다")
        return h


class Mock:
    """프롬프트 내용으로 정해지는 임의 값. 같은 입력이면 항상 같은 답."""

    def __init__(self, p):
        self.p = p

    @staticmethod
    def _v(messages):
        return int(hashlib.sha256(messages[-1]["content"].encode()).hexdigest()[:8], 16) / 0xFFFFFFFF

    def decide(self, messages):
        return self._v(messages) ** 2, 1.0, sum(len(m["content"]) for m in messages) // 2

    def generate(self, messages, max_tokens):
        m = re.search(r"^\[([^\]\s]+-p\d+-\d+)\] \([^)]*\) (.{0,40})", messages[-1]["content"], re.M)
        ev = [{"span_id": m.group(1), "quote": m.group(2).strip()}] if m else []
        return json.dumps({"vulnerable": True, "rationale": "시험용 사유입니다.", "evidence": ev}, ensure_ascii=False)

    def health(self):
        return {"status": "ok"}

    count = None


BACKENDS = {"llama": Llama, "http": Http, "mock": Mock}
REQUIRED = {"key", "label", "backend", "threshold", "max_tokens", "max_prompt_tokens", "excerpt"}


def load_profile(folder: Path, key: str) -> dict:
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,60}", key):
        raise SystemExit(f"모델 이름이 잘못되었습니다: {key!r}")
    f = folder / f"{key}.json"
    if not f.is_file():
        raise SystemExit(f"모델 프로필이 없습니다: {f}")
    p = json.loads(f.read_text(encoding="utf-8"))
    miss = REQUIRED - set(p)
    if miss or p["key"] != key or p["backend"] not in BACKENDS or not 0 < p["threshold"] < 1:
        raise SystemExit(f"모델 프로필 {f.name} 이 잘못되었습니다" + (f"(빠진 항목 {sorted(miss)})" if miss else ""))
    if p["backend"] != "mock" and not str(p.get("url", "")).startswith(("http://", "https://")):
        raise SystemExit(f"모델 프로필 {f.name} 의 url 이 없습니다")
    return p


def make(profile: dict):
    return BACKENDS[profile["backend"]](profile)
