#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""골드 키트 추론: 사건마다 40개 속성(single) 또는 원칙 묶음 18개(group)를 판정 → predictions jsonl (eval_gold.py 입력).

  python infer_gold.py --cases test --adapter adapters/single_s2048_sample-all30 --format single --max-seq 2048 --out preds/test.jsonl
  python infer_gold.py --paragraphs new_report.paragraphs.jsonl --case-id NEW-001 --adapter ... --out preds/new.jsonl
  python infer_gold.py --mock oracle --cases test --out /tmp/p.jsonl      # MLX 없이 경로 점검(정답을 그대로 내는 가짜 모델)
학습과 같은 --format / --max-seq / --body-cap 을 줘야 프롬프트가 학습과 같아진다(run.sh 가 자동으로 맞춤).
정지 토큰: Gemma 4 <turn|>(106)와 <eos>(1). 생각(thinking) 모드는 켜지 않는다(시스템 프롬프트에 <|think|> 없음).
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
import tempfile
import time
from pathlib import Path
from typing import Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gold_source as G  # noqa: E402
import prompts as P  # noqa: E402

DEFAULT_MODEL = "mlx-community/gemma-4-E4B-it-qat-4bit"
MAX_NEW_TOKENS = 1024
FORCE_WEAK_PREFIX = '{"vulnerable": true, '


class MLXGenerator:
    def __init__(self, model: str, adapter: Optional[str], seed: int = 0, score_fp32: bool = False):
        import mlx.core as mx
        from mlx_lm import generate, load
        from mlx_lm.sample_utils import make_sampler
        self.mx, self._gen, self._sampler = mx, generate, make_sampler
        mx.random.seed(seed)
        self.model, self.tokenizer = load(model, adapter_path=adapter)
        for t in ("<turn|>", "<eos>"):
            try:
                self.tokenizer.add_eos_token(t)
            except Exception:
                pass
        self.name = f"mlx:{model}+{adapter or 'base'}"
        self.score_fp32 = score_fp32
        if score_fp32:
            fp32_head(self.model)   # 지원하지 않는 모델이면 여기서 바로 멈춤(점수 파일을 만들기 전에)
            print("[score-fp32] 판정 토큰 로짓을 float32 로 계산합니다(마지막 위치만). 기본(bf16) 점수와 값이 조금 다를 수 있습니다.", flush=True)

    def chat(self, messages: List[dict], max_tokens: int, temp: float = 0.0, prefix: str = "") -> str:
        """prefix: 답의 앞부분을 미리 채워 이어서 생성(하이브리드: 판정을 고정). 돌려주는 값은 prefix 를 포함한 전체 답."""
        prompt = self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True) + prefix
        out = self._gen(self.model, self.tokenizer, prompt=prompt, max_tokens=max_tokens,
                        sampler=self._sampler(temp=temp), verbose=False)
        self.mx.clear_cache()
        return prefix + out

    def score(self, messages: List[dict]) -> dict:
        """생성 없이 순전파 1회: 답 JSON 의 판정 자리에서 true/false 토큰 로그확률 -> p_weak(0~1)."""
        mx, hf = self.mx, getattr(self.tokenizer, "_tokenizer", self.tokenizer)
        if not hasattr(self, "_dec"):
            self._dec = decision_ids(hf)
        common, tid, fid = self._dec
        ids = chat_prompt_ids(hf, messages) + common
        if self.score_fp32:
            logits = fp32_last_logits(self.model, ids, mx)
        else:
            logits = self.model(mx.array(ids)[None])[:, -1, :].astype(mx.float32)
        lp = logits - mx.logsumexp(logits, axis=-1, keepdims=True)
        lt, lf = lp[0, tid].item(), lp[0, fid].item()
        mx.clear_cache()
        return {"p_weak": p_weak_from_logps(lt, lf), "logp_true": round(lt, 4), "logp_false": round(lf, 4)}


def fp32_head(model):
    """SCORE_FP32 용: (텍스트 모델, 출력 투영 함수) 를 돌려준다. Gemma 4(mlx_lm gemma4 / gemma4_text)만 지원."""
    lm = getattr(model, "language_model", model)
    inner = getattr(lm, "model", None)
    if inner is None or not hasattr(inner, "embed_tokens") or not hasattr(lm, "tie_word_embeddings"):
        raise SystemExit("SCORE_FP32 는 Gemma 4 모델(mlx_lm gemma4)에서만 쓸 수 있습니다")
    if lm.tie_word_embeddings:
        proj = inner.embed_tokens.as_linear
    elif hasattr(lm, "lm_head"):
        proj = lm.lm_head
    else:
        raise SystemExit("SCORE_FP32: 출력 투영(lm_head)을 찾지 못했습니다")
    return lm, proj


def fp32_last_logits(model, ids, mx):
    """마지막 위치의 로짓만 float32 로 계산(1 x vocab).
    기본 경로는 모델이 bf16 로짓(embed_tokens.as_linear → tanh(x/30)*30)을 모든 위치에서 만든 뒤 마지막 줄만 float32 로 바꾼다.
    bf16 은 [16, 32) 구간에서 간격이 0.125 라 판정 토큰 로짓 차 d 가 0.125 격자에 떨어진다.
    여기서는 마지막 위치 은닉 상태(bf16)를 float32 로 바꾼 뒤 출력 투영과 softcap 을 float32 로 계산한다.
    은닉 상태 자체의 bf16 반올림은 남으므로 모든 잡음이 사라지지는 않는다."""
    lm, proj = fp32_head(model)
    h = lm.model(mx.array(ids)[None])[:, -1:, :]
    logits = proj(h.astype(mx.float32))
    cap = getattr(lm, "final_logit_softcapping", None)
    if cap is not None:
        logits = mx.tanh(logits / cap) * cap
    return logits[:, -1, :].astype(mx.float32)


def decision_ids(hf):
    """'{"vulnerable": true' / 'false' 두 토큰열의 공통 접두와 갈라지는 토큰 id."""
    t = hf.encode('{"vulnerable": true', add_special_tokens=False)
    f = hf.encode('{"vulnerable": false', add_special_tokens=False)
    k = 0
    while k < min(len(t), len(f)) and t[k] == f[k]:
        k += 1
    if k == 0 or k >= min(len(t), len(f)):
        raise ValueError("판정 토큰 위치를 찾지 못함")
    return t[:k], t[k], f[k]


def chat_prompt_ids(hf, messages: List[dict]) -> List[int]:
    ids = hf.apply_chat_template(messages, add_generation_prompt=True, tokenize=True, return_dict=False)
    if hasattr(ids, "keys"):
        ids = ids["input_ids"]
    return list(ids)


def p_weak_from_logps(lt: float, lf: float) -> float:
    """true/false 두 토큰만의 정규화 확률 P(true)."""
    d = lf - lt
    if d > 700:
        return 0.0
    if d < -700:
        return 1.0
    return 1.0 / (1.0 + math.exp(d))


class MockGenerator:
    """오프라인 점검용. oracle: 골드 라벨대로(근거 = 골드 근거 문단 원문 앞부분) / fence: oracle 을 ```json 으로 감쌈 /
    negative: 항상 비취약 / garbage: JSON 아님."""

    def __init__(self, mode: str, gold_labels: Dict, paras: G.Paragraphs, repo: Path):
        self.mode, self.labels, self.paras, self.repo = mode, gold_labels, paras, repo
        self.name = f"mock:{mode}"

    def _item(self, cid, code):
        lab = self.labels.get((cid, code))
        v = bool(lab and lab.usable and lab.vulnerable)
        ev = []
        if v:
            bp = self.paras.by_id(cid)
            for pid in G.evidence_para_ids(self.repo, cid, code)[:1]:
                if pid in bp:
                    ev.append({"span_id": pid, "quote": bp[pid]["text"][:60]})
        return {"attribute": code, "vulnerable": v, "rationale": "모의 응답", "evidence": ev}

    def score(self, messages: List[dict]) -> dict:
        """오프라인 점검용 p_weak: oracle 은 취약 0.8 / 비취약 0.1, negative 는 전부 0.02."""
        u = messages[-1]["content"]
        cid = u.split("\n", 1)[0].replace("[사건]", "").strip()
        code = u.split("[평가 속성] ", 1)[1].split(" ", 1)[0]
        v = self._item(cid, code)["vulnerable"]
        p = 0.02 if self.mode == "negative" else (0.8 if v else 0.1)
        return {"p_weak": p, "logp_true": round(math.log(p), 4), "logp_false": round(math.log(1 - p), 4)}

    def chat(self, messages: List[dict], max_tokens: int, temp: float = 0.0, prefix: str = "") -> str:
        out = self._chat(messages)
        if prefix and '"vulnerable": true' in prefix:       # 판정 고정(true): 골드 근거가 있으면 그대로, 없으면 근거 없는 취약 답
            try:
                obj = json.loads(out.strip().strip("`").replace("json\n", "", 1))
            except Exception:
                return prefix + "}"
            obj["vulnerable"] = True
            full = json.dumps(obj, ensure_ascii=False)
            return full if full.startswith(prefix) else prefix + "}"
        return out

    def _chat(self, messages: List[dict]) -> str:
        u = messages[-1]["content"]
        cid = u.split("\n", 1)[0].replace("[사건]", "").strip()
        if self.mode == "garbage":
            return "판정할 수 없습니다."
        if "[평가 원칙]" in u:
            codes = [ln[2:].split(" ", 1)[0] for ln in u.split("[평가 속성]\n", 1)[1].split("\n\n", 1)[0].splitlines()]
            items = [self._item(cid, c) for c in codes]
            if self.mode == "negative":
                for it in items:
                    it.update(vulnerable=False, evidence=[])
            s = json.dumps({"principle": codes[0][:2], "attributes": items}, ensure_ascii=False)
        else:
            code = u.split("[평가 속성] ", 1)[1].split(" ", 1)[0]
            it = self._item(cid, code)
            if self.mode == "negative":
                it.update(vulnerable=False, evidence=[])
            it.pop("attribute")
            s = json.dumps(it, ensure_ascii=False)
        return f"```json\n{s}\n```" if self.mode == "fence" else s


def resolve_adapter(adapter: Optional[str], checkpoint: Optional[int]) -> Optional[str]:
    if not adapter or checkpoint is None:
        return adapter
    f = Path(adapter) / f"{checkpoint:07d}_adapters.safetensors"
    if not f.exists():
        raise SystemExit(f"체크포인트 없음: {f}")
    tmp = Path(tempfile.mkdtemp(prefix="adapter_ckpt_"))
    shutil.copy(Path(adapter) / "adapter_config.json", tmp / "adapter_config.json")
    shutil.copy(f, tmp / "adapters.safetensors")
    return str(tmp)


def run_case(gen, tc: P.TokenCounter, tax: G.Taxonomy, cid: str, paras: List[dict], *, fmt: str, max_seq: int, body_cap: int,
             codes: Optional[List[str]] = None, retries: int = 1, score_only: bool = False, threshold: float = 0.5,
             decide: Optional[Dict] = None, decide_thr: float = 0.5, fill: Optional[str] = None) -> dict:
    t0 = time.time()
    want = codes or tax.codes
    results, raws, calls = {}, {}, 0
    if fmt == "single":
        units = [[c] for c in want]
    else:
        units = []
        for p in tax.principles:
            for ch in P.group_chunks(tax.attrs_of(p), P.GROUP_MAX_ATTRS):
                u = [c for c in ch if c in want]
                if u:
                    units.append(u)
    for u in units:
        if fmt == "single":
            msgs, info = P.build_single(cid, tax.by_code[u[0]], paras, tc, max_seq=max_seq, body_cap=body_cap, fill=fill)
        else:
            p = tax.principle_of(u[0])
            msgs, info = P.build_group(cid, p, tax.principle_def[p], [tax.by_code[c] for c in u], paras, tc, max_seq=max_seq, body_cap=body_cap)
        if score_only:      # 생성 없이 판정 토큰 확률만(단일 속성 형식 전용)
            sc = gen.score(msgs)
            calls += 1
            it = {"attribute": u[0], "vulnerable": sc["p_weak"] >= threshold, "rationale": "", "evidence": [], "parse_ok": True, **sc,
                  "principle": tax.principle_of(u[0]), "prompt_tokens": info["prompt_tokens"], "context_para_ids": info["para_ids"]}
            results[u[0]] = it
            raws[u[0]] = ""
            continue
        mt = max(64, min(MAX_NEW_TOKENS * len(u), max_seq - info["prompt_tokens"]))
        forced = None
        if decide is not None and fmt == "single" and (cid, u[0]) in decide:
            pw = decide[(cid, u[0])]
            forced = pw >= decide_thr
            if not forced:      # 하이브리드: 판정(기본 모델 p_weak, 고정 임계) = 비취약 → 생성 생략
                it = {"attribute": u[0], "vulnerable": False, "rationale": "", "evidence": [], "parse_ok": True, "p_weak": pw,
                      "decided_by": "base_score", "principle": tax.principle_of(u[0]), "prompt_tokens": info["prompt_tokens"],
                      "context_para_ids": info["para_ids"]}
                results[u[0]] = it
                raws[u[0]] = ""
                continue
        for attempt in range(retries + 1):
            if forced:      # 판정 = 취약 → 답 앞부분을 취약으로 고정하고 사유·근거만 어댑터가 생성
                raw = gen.chat(msgs, max_tokens=mt, temp=0.0 if attempt == 0 else 0.3, prefix=FORCE_WEAK_PREFIX)
            else:
                raw = gen.chat(msgs, max_tokens=mt, temp=0.0 if attempt == 0 else 0.3)
            calls += 1
            items = [P.parse_single(u[0], raw)] if fmt == "single" else P.parse_group(u, raw)
            if all(it["parse_ok"] for it in items):
                break
        if forced:
            items[0]["gen_parse_ok"] = items[0]["parse_ok"]
            items[0]["vulnerable"] = True
            items[0]["parse_ok"] = True
            items[0]["p_weak"] = decide[(cid, u[0])]
            items[0]["decided_by"] = "base_score"
        for it in items:
            it["principle"] = tax.principle_of(it["attribute"])
            it["prompt_tokens"] = info["prompt_tokens"]
            it["context_para_ids"] = info["para_ids"]
            results[it["attribute"]] = it
        raws["+".join(u)] = raw
    return {"case_id": cid, "model": gen.name, "attributes": [results[c] for c in want if c in results],
            "n_llm_calls": calls, "seconds": round(time.time() - t0, 1), "raw": raws}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo")
    ap.add_argument("--allow-unpinned", action="store_true")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--adapter")
    ap.add_argument("--checkpoint", type=int)
    ap.add_argument("--mock", choices=["oracle", "fence", "negative", "garbage"])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--cases", help="test | fold_0..3 | 쉼표 구분 case_id")
    g.add_argument("--paragraphs", help="새 보고서 문단 jsonl (para_id, header, text, pdf_page)")
    ap.add_argument("--case-id", default="NEW-001")
    ap.add_argument("--format", choices=["single", "group"], default="single")
    ap.add_argument("--max-seq", type=int, default=2048)
    ap.add_argument("--body-cap", type=int, default=2048)
    ap.add_argument("--only-labeled", action="store_true", help="골드 확정 라벨이 있는 속성만 추론(평가 시간 절약)")
    ap.add_argument("--attrs", help="쉼표 구분 속성만(스모크용)")
    ap.add_argument("--retries", type=int, default=1)
    ap.add_argument("--decide-from", help="하이브리드: 이 예측 파일의 p_weak(기본 모델 --score-only 결과)로 판정하고, 취약으로 판정된 항목만 어댑터가 사유·근거를 생성")
    ap.add_argument("--decide-threshold", type=float, help="--decide-from 의 고정 임계(검증에서 고른 값)")
    ap.add_argument("--neg-keep", type=float, default=1.0,
                    help="--only-labeled 와 함께: 정답 취약 속성은 전부, 비취약은 이 비율만 추론(체크포인트 점수화 속도용; 채점 때 eval_gold.py --neg-keep 같은 값)")
    ap.add_argument("--score-fp32", action="store_true",
                    help="--score-only 와 함께: 판정 토큰 로짓을 마지막 위치에서 float32 로 계산(기본 꺼짐 = 기존 bf16 경로 그대로). run.sh 는 SCORE_FP32=1")
    ap.add_argument("--score-only", action="store_true",
                    help="생성 없이 판정 토큰 확률 p_weak 만 기록(속성당 순전파 1회, 단일 형식 전용). --threshold 이상이면 취약")
    ap.add_argument("--threshold", type=float, default=0.5, help="--score-only 의 취약 판정 임계(채점 때 eval_gold.py --threshold 로 바꿀 수 있음)")
    ap.add_argument("--excerpt-fill", choices=["stop", "greedy"], default="stop",
                    help="stop(기본) = 첫 초과 문단에서 멈춤. greedy = 안 들어가는 문단을 건너뛰고 뒤의 작은 문단으로 예산을 채움(선택 실험)")
    ap.add_argument("--tokenizer", help="토큰 계산용 HF 토크나이저(기본: MLX 모델의 것 / mock 이면 키트 tokenizer/)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    if (a.decide_from or a.neg_keep < 1.0) and a.format != "single":
        raise SystemExit("--decide-from / --neg-keep 은 --format single 에서만 쓸 수 있습니다")
    if bool(a.decide_from) != (a.decide_threshold is not None):
        raise SystemExit("--decide-from 과 --decide-threshold 는 함께 지정하세요")
    if a.neg_keep < 1.0 and not a.only_labeled:
        raise SystemExit("--neg-keep 은 --only-labeled 와 함께 쓰세요")
    if a.score_fp32 and not a.score_only:
        raise SystemExit("--score-fp32 는 --score-only 와 함께 쓰세요(생성 경로에는 영향 없음)")
    if a.score_only and a.format != "single":
        raise SystemExit("--score-only 는 --format single 에서만 쓸 수 있습니다")
    repo = G.resolve_repo(a.repo)
    commit = G.check_pin(repo, a.allow_unpinned)
    tax = G.load_taxonomy(repo)
    paras = G.Paragraphs(repo)
    labels = G.load_labels(repo)
    if a.mock:
        gen = MockGenerator(a.mock, labels, paras, repo)
        from build_data import resolve_tokenizer
        tc = P.TokenCounter(P.load_hf_tokenizer(resolve_tokenizer(a.tokenizer)))
    else:
        ad = resolve_adapter(a.adapter, a.checkpoint)
        print(f"모델 {a.model}  어댑터 {ad or '(없음)'}", flush=True)
        gen = MLXGenerator(a.model, ad, score_fp32=a.score_fp32)
        tc = P.TokenCounter(P.load_hf_tokenizer(a.tokenizer) if a.tokenizer else gen.tokenizer)

    if a.cases:
        sp = G.load_splits(repo)
        ids = sp[a.cases] if a.cases in sp else [c.strip() for c in a.cases.split(",")]
        jobs = [(cid, paras.of(cid)) for cid in ids]
    else:
        jobs = [(a.case_id, G.read_jsonl(Path(a.paragraphs)))]
    attrs = [x.strip() for x in a.attrs.split(",")] if a.attrs else None
    decide = None
    if a.decide_from:
        decide = {}
        for r in G.read_jsonl(Path(a.decide_from)):
            for x in r["attributes"]:
                if x.get("p_weak") is not None:
                    decide[(r["case_id"], x["attribute"])] = x["p_weak"]
        if not decide:
            raise SystemExit(f"{a.decide_from} 에 p_weak 가 없습니다(--score-only 로 만든 예측이어야 합니다)")

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = {json.loads(l)["case_id"] for l in open(out, encoding="utf-8")} if out.exists() else set()
    if done:
        print(f"이미 끝난 사건 건너뜀: {sorted(done)} (처음부터 하려면 {out} 삭제)")
    with open(out, "a", encoding="utf-8") as f:
        for cid, plist in jobs:
            if cid in done:
                continue
            codes = attrs
            if a.only_labeled:
                codes = [c for c in (attrs or tax.codes) if (lab := labels.get((cid, c))) and lab.usable
                         and G.keep_in_subset(cid, c, lab.vulnerable, a.neg_keep)]
            res = run_case(gen, tc, tax, cid, plist, fmt=a.format, max_seq=a.max_seq, body_cap=a.body_cap, codes=codes, retries=a.retries,
                           score_only=a.score_only, threshold=a.threshold,
                           decide=decide, decide_thr=a.decide_threshold if a.decide_threshold is not None else 0.5,
                           fill=a.excerpt_fill)
            res["config"] = {"gold_commit": commit, "model": a.model, "adapter": a.adapter, "checkpoint": a.checkpoint,
                             "format": a.format, "max_seq": a.max_seq, "body_cap": a.body_cap, "only_labeled": a.only_labeled,
                             "score_only": a.score_only, "threshold": a.threshold, "neg_keep": a.neg_keep,
                             "decide_from": a.decide_from, "decide_threshold": a.decide_threshold,
                             "excerpt_fill": a.excerpt_fill}
            if a.score_fp32:
                res["config"]["score_fp32"] = True
            f.write(json.dumps(res, ensure_ascii=False) + "\n")
            f.flush()
            nweak = sum(x["vulnerable"] for x in res["attributes"])
            bad = sum(not x["parse_ok"] for x in res["attributes"])
            print(f"{cid}: {len(res['attributes'])}속성, 호출 {res['n_llm_calls']}회, {res['seconds']}초, 취약 {nweak}, JSON 실패 {bad}", flush=True)


if __name__ == "__main__":
    main()
