"""Gemma 4 E4B(MLX 4bit) + LoRA 모델 서버. 앱의 공용 HTTP 방식(/health /count /decide /generate)을 제공한다. 애플 실리콘 맥 전용.

  python server.py --model <가중치 폴더 또는 HF 이름> --adapter <어댑터 폴더> [--port 8781] [--max-input-tokens 4096]

- 입력 토큰 한도는 --max-input-tokens(기본 4096). 어댑터를 학습한 입력 길이에 맞춘다(sllm-qlora-way r003: 7168).
- 이 컴퓨터(127.0.0.1)에서만 접속된다. 인터넷에 접속하지 않으므로 가중치는 미리 받아 두어야 한다.
- 판정은 생성 없이 순전파 1회로 '{"vulnerable": ' 다음의 true/false 확률을 읽는다. 마지막 위치만 float32 로 계산한다.
  골드 키트(khnp gold_bench infer_gold.py)의 --score-only --score-fp32 와 같은 계산이다.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import queue
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MAX_BODY = 8 * 1024 * 1024
MAX_INPUT_TOKENS = 4096


class Gemma:
    def __init__(self, model, adapter, max_input=MAX_INPUT_TOKENS):
        self.max_input = int(max_input)
        os.environ["HF_HUB_OFFLINE"] = "1"
        import mlx.core as mx
        import mlx_lm
        from mlx_lm.sample_utils import make_sampler
        self.mx, self._generate, self.greedy = mx, mlx_lm.generate, make_sampler(temp=0.0)
        self.model, self.tokenizer = mlx_lm.load(model, adapter_path=adapter)
        for t in ("<turn|>", "<eos>"):
            self.tokenizer.add_eos_token(t)
        self.hf = getattr(self.tokenizer, "_tokenizer", self.tokenizer)
        self.lm = getattr(self.model, "language_model", self.model)
        self.project = self.lm.model.embed_tokens.as_linear if self.lm.tie_word_embeddings else self.lm.lm_head
        t, f = (self.hf.encode('{"vulnerable": ' + w, add_special_tokens=False) for w in ("true", "false"))
        k = next(i for i, (a, b) in enumerate(zip(t, f)) if a != b)
        self.prefix, self.true_id, self.false_id = t[:k], t[k], f[k]
        with open(Path(adapter) / "adapters.safetensors", "rb") as fh:
            sha = hashlib.file_digest(fh, "sha256").hexdigest()
        self.info = {"model": Path(model).name if Path(model).exists() else model, "adapter": Path(adapter).name, "adapter_sha256": sha,
                     "mlx_lm": mlx_lm.__version__, "mlx": mx.__version__, "scoring": "fp32-last",
                     "max_input_tokens": self.max_input}

    def ids(self, messages):
        ids = self.hf.apply_chat_template(messages, add_generation_prompt=True, tokenize=True, return_dict=False)
        return list(ids["input_ids"] if hasattr(ids, "keys") else ids)

    def count(self, d):
        return {"texts": [len(self.hf.encode(t, add_special_tokens=False)) for t in d.get("texts", [])],
                "chats": [len(self.ids(m)) for m in d.get("chats", [])]}

    def decide(self, d):
        mx, ids = self.mx, self.ids(d["messages"])
        if len(ids) > self.max_input:
            raise ValueError(f"입력이 너무 깁니다({len(ids)}토큰)")
        h = self.lm.model(mx.array(ids + self.prefix)[None])[:, -1:, :]
        logits = self.project(h.astype(mx.float32))
        cap = getattr(self.lm, "final_logit_softcapping", None)
        if cap is not None:
            logits = mx.tanh(logits / cap) * cap
        logits = logits[0, -1].astype(mx.float32)
        lp = logits - mx.logsumexp(logits)
        lt, lf = lp[self.true_id].item(), lp[self.false_id].item()
        mx.clear_cache()
        return {"p_weak": 1 / (1 + math.exp(min(700, lf - lt))), "mass": math.exp(lt) + math.exp(lf), "prompt_tokens": len(ids)}

    def generate(self, d):
        prefix, n = str(d.get("prefix", "")), max(1, min(1024, int(d["max_tokens"])))
        if len(self.ids(d["messages"])) > self.max_input:
            raise ValueError("입력이 너무 깁니다")
        # 판정(ids)과 같은 원래 토크나이저로 만든다. mlx-lm 래퍼는 enable_thinking 기본값을 켜서 시스템 줄 앞에 <|think|>가 붙는다(학습 입력과 다름)
        prompt = self.hf.apply_chat_template(d["messages"], tokenize=False, add_generation_prompt=True) + prefix
        out = self._generate(self.model, self.tokenizer, prompt=prompt, max_tokens=n, sampler=self.greedy, verbose=False)
        self.mx.clear_cache()
        return {"text": prefix + out}


class Server:
    """HTTP 는 여러 스레드로 받고, 모델 계산은 한 스레드(run 을 부른 쪽)에서 차례로 한다. 계산 중에도 /health 는 바로 답한다."""

    def __init__(self, engine, port):
        self.engine, self.jobs = engine, queue.Queue(maxsize=8)
        outer = self

        class H(BaseHTTPRequestHandler):
            timeout = 30

            def log_message(self, *a):
                pass

            def reply(self, code, d):
                b = json.dumps(d, ensure_ascii=False).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def local(self):
                return (self.headers.get("Host") or "").rsplit(":", 1)[0] in ("127.0.0.1", "localhost")

            def do_GET(self):
                if not self.local() or self.path != "/health":
                    return self.reply(404, {"error": "없는 주소"})
                self.reply(200, {"status": "ok", **outer.engine.info})

            def do_POST(self):
                name = self.path.lstrip("/")
                if not self.local() or name not in ("count", "decide", "generate"):
                    return self.reply(404, {"error": "없는 주소"})
                try:
                    n = int(self.headers.get("Content-Length", ""))
                    if not 0 < n <= MAX_BODY or not self.headers.get("Content-Type", "").startswith("application/json"):
                        raise ValueError
                    d = json.loads(self.rfile.read(n))
                    if not isinstance(d, dict):
                        raise ValueError
                except ValueError:
                    return self.reply(400, {"error": "잘못된 요청"})
                box, done = {}, threading.Event()
                try:
                    outer.jobs.put_nowait((name, d, box, done))
                except queue.Full:
                    return self.reply(503, {"error": "대기 중인 요청이 많습니다"})
                done.wait()
                self.reply(box["code"], box["body"])

        self.http = ThreadingHTTPServer(("127.0.0.1", port), H)
        self.http.daemon_threads = True

    def run(self):
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        while (job := self.jobs.get()) is not None:
            name, d, box, done = job
            try:
                box.update(code=200, body=getattr(self.engine, name)(d))
            except (KeyError, TypeError, ValueError) as e:
                box.update(code=400, body={"error": f"{type(e).__name__}: {e}"})
            except Exception as e:  # 계산 오류. 앱은 5xx 를 다시 시도한다
                print(f"[오류] {name}: {type(e).__name__}: {e}", flush=True)
                box.update(code=500, body={"error": f"{type(e).__name__}"})
            done.set()
        self.http.shutdown()
        self.http.server_close()

    def stop(self):
        self.jobs.put(None)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default="mlx-community/gemma-4-E4B-it-qat-4bit")
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--port", type=int, default=8781)
    ap.add_argument("--max-input-tokens", type=int, default=MAX_INPUT_TOKENS, help="이보다 긴 입력은 거절(기본 %(default)s)")
    a = ap.parse_args()
    print("모델을 읽는 중…", flush=True)
    if not 256 <= a.max_input_tokens <= 32768:
        raise SystemExit("--max-input-tokens 는 256~32768 사이여야 합니다")
    eng = Gemma(a.model, a.adapter, a.max_input_tokens)
    print(json.dumps(eng.info, ensure_ascii=False), f"\nhttp://127.0.0.1:{a.port} 준비됨", flush=True)
    try:
        Server(eng, a.port).run()
    except KeyboardInterrupt:
        pass
