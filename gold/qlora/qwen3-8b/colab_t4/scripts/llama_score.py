"""llama.cpp(llama-server) 백엔드로 p_weak 판정 — predict.py(PEFT)와 같은 방식을 HTTP로 재현.

서버 실행 예 (어댑터는 convert_lora_to_gguf.py로 만든 GGUF):
  llama-server -m Qwen3-8B-Q4_K_M.gguf --lora lora-full-ep2-f16.gguf -c 4608 -ngl 99 --port 8080

사용 예:
  python scripts/llama_score.py --input data/valid.jsonl --out preds_llama.jsonl
  python scripts/llama_score.py --input x.jsonl --generate          # 사유·근거 JSON도 생성

p_weak = p(" true") / (p(" true") + p(" false")) — 프롬프트 + '{"vulnerable":' 다음 토큰 확률.
transformers 없이 동작한다(Qwen3 채팅 템플릿을 직접 렌더링; HF 렌더와 같음을 확인함).
"""
import argparse
import json
import math
import sys
import time
import urllib.request

DECISION_PREFIX = '{"vulnerable":'


def render_prompt(messages):
    """Qwen3 채팅 템플릿 (enable_thinking=False, add_generation_prompt=True), system+user만."""
    parts = []
    for m in messages:
        if m["role"] == "assistant":
            break
        parts.append(f"<|im_start|>{m['role']}\n{m['content']}<|im_end|>\n")
    return "".join(parts) + "<|im_start|>assistant\n<think>\n\n</think>\n\n"


def _post(url, payload, timeout=1800):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def decide(server, messages, n_probs=20):
    """→ (p_weak, decision_mass). top-n 확률에 true/false가 없으면 그 확률을 0으로 본다."""
    res = _post(
        f"{server}/completion",
        {
            "prompt": render_prompt(messages) + DECISION_PREFIX,
            "n_predict": 1,
            "n_probs": n_probs,
            "temperature": 0,
            "post_sampling_probs": False,
            "cache_prompt": True,
        },
    )
    top = res["completion_probabilities"][0]["top_logprobs"]
    p = {t["token"]: math.exp(t["logprob"]) for t in top}
    pt, pf = p.get(" true", 0.0), p.get(" false", 0.0)
    mass = pt + pf
    return (pt / mass if mass > 0 else float("nan")), mass, res.get("tokens_evaluated")


def generate(server, messages, max_new_tokens=384):
    res = _post(
        f"{server}/completion",
        {
            "prompt": render_prompt(messages),
            "n_predict": max_new_tokens,
            "temperature": 0,
            "stop": ["<|im_end|>"],
            "cache_prompt": True,
        },
    )
    return res["content"].strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True)
    ap.add_argument("--out")
    ap.add_argument("--server", default="http://127.0.0.1:8080")
    ap.add_argument("--threshold", type=float, default=0.5)
    ap.add_argument("--generate", action="store_true")
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()

    rows = [json.loads(l) for l in open(args.input, encoding="utf-8") if l.strip()]
    seen, uniq = set(), []
    for r in rows:
        if r.get("example_id") in seen:
            continue
        seen.add(r.get("example_id"))
        uniq.append(r)
    rows = uniq[: args.limit] if args.limit else uniq
    out = open(args.out, "w", encoding="utf-8") if args.out else None
    t0 = time.time()
    for i, ex in enumerate(rows):
        pw, mass, ntok = decide(args.server, ex["messages"])
        row = {
            "example_id": ex.get("example_id"),
            "case_id": ex.get("case_id"),
            "attribute": ex.get("attribute"),
            "p_weak": round(pw, 6),
            "vulnerable": pw >= args.threshold,
            "decision_mass": round(mass, 4),
            "prompt_tokens": ntok,
        }
        if "label" in ex:
            row["label"] = bool(ex["label"])
        if args.generate:
            row["generated"] = generate(args.server, ex["messages"])
        if out:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()
        el = (time.time() - t0) / (i + 1)
        warn = "  ⚠ decision_mass<0.9" if mass < 0.9 else ""
        print(f"  {i + 1}/{len(rows)} {row['example_id']} p_weak={pw:.3f}  ({el:.1f}s/건){warn}", flush=True)
    if out:
        out.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
