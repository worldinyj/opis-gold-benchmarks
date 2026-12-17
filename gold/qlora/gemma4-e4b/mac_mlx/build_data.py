#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""opis-gold-benchmarks 골드 → MLX 채팅 형식 train/valid/test.jsonl

  python build_data.py --split all --max-seq 2048 --format single --weighting sample
  출력: sft_data/<format>_s<max_seq>_<weighting>/<split>/{train,valid,test}.jsonl (+ meta_*.jsonl, stats.json)
  split: fold_0..fold_3 (나머지 3 fold 학습 / 해당 fold 검증) | all30 (cv 30건 전부 학습, 예시 8% 검증 홀드아웃) | all
  test.jsonl 은 항상 고정 시험 8건(학습에는 절대 안 들어감).

라벨: three_ai_matrix 의 CONFIRMED_WEAK / CONFIRMED_NOT_WEAK 이고 등급 A/B, 가중치>0 인 행만. X(마스킹)·C(전문가 대기) 제외.
      expert_overrides.jsonl(있으면)이 등급 A 로 덮어씀.
정답 문장: T-A(gemini_t_a.jsonl) → 없으면 합의와 같은 판정을 낸 다른 모델(chatgpt→claude)의 s3b 사유·근거(인용 재검증) 로 보충.
가중치: MLX lm.lora 에 예시별 손실 가중치가 없음 →
   sample(기본): 가중치 w<1 예시를 확률 w 로 포함(고정 seed 해시, 기대 손실 = 가중 손실) / dup: 1.0→2부, 0.5→1부 / none: 모두 1부.
   valid·test 는 가중치 없이 전부.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gold_source as G  # noqa: E402
import prompts as P  # noqa: E402

HERE = Path(__file__).resolve().parent
DEFAULT_TOKENIZER_CANDIDATES = [
    HERE / "tokenizer",                                                           # 키트에 동봉
    HERE.parent.parent / "analysis" / "tokens" / "hf-google-gemma-4-E4B-it",      # 상자(box) 프로젝트
]
# 주의: mlx-lm 로그 tok/s 는 정답 토큰만 센다. 아래 사전은 그 로그 값에 그대로 나누기 위한 것.
LOGGED_TOKS_PER_SEC = {"로그10": 10.0, "로그15": 15.0, "로그20": 20.0, "로그30": 30.0}
_REF = re.compile(r"(?<![A-Za-z0-9])[CBF]\d{1,2}(?![0-9])")


def hfrac(*parts) -> float:
    h = hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()
    return int(h[:12], 16) / float(1 << 48)


def clean_rationale(text: str) -> str:
    """보충 모델 사유에 남은 내부 원인·장벽·사실 ID(C2, B3, F06 등) 문장 제거(프롬프트에 없는 정보)."""
    if not _REF.search(text):
        return text
    sents = re.split(r"(?<=[.다])\s+", text.strip())
    keep = [s for s in sents if not _REF.search(s)]
    out = " ".join(keep).strip()
    return out if out else _REF.sub("", text).strip()


def resolve_tokenizer(arg: Optional[str]) -> str:
    if arg:
        return arg
    for c in DEFAULT_TOKENIZER_CANDIDATES:
        if (c / "tokenizer.json").exists():
            return str(c)
    return "google/gemma-4-E4B-it"


class Targets:
    """(case, attr) → 학습 정답 {vulnerable, rationale, evidence[{span_id,quote}], source} 또는 None."""

    def __init__(self, repo: Path, paras: G.Paragraphs, fill: bool = True):
        self.repo, self.paras, self.fill = repo, paras, fill
        self.ta = G.load_ta(repo)
        self.stats = Counter()

    def _valid_ev(self, cid, ev_list) -> List[dict]:
        out = []
        for e in ev_list or []:
            sid = e.get("span_id") or e.get("para_id")
            q = e.get("quote") or ""
            exists, inside = self.paras.quote_ok(cid, sid, q) if sid else (False, False)
            if exists and inside:
                out.append({"span_id": sid, "quote": q})
            else:
                self.stats["evidence_item_dropped_unverified"] += 1
        return out

    def get(self, lab: G.Label) -> Optional[dict]:
        cid, code, want = lab.case_id, lab.attribute, lab.vulnerable
        cands = []
        if lab.override and lab.override.get("rationale"):
            cands.append(("expert", lab.override.get("rationale"), lab.override.get("evidence") or []))
        ta = self.ta.get((cid, code))
        if ta and ta["target_json"]["vulnerable"] == want:
            t = ta["target_json"]
            cands.append(("gemini_t_a", t["rationale"], t["evidence"]))
        if self.fill:
            for m in ("chatgpt", "claude", "gemini"):
                r = G.load_model_rows(self.repo, m, cid).get(code)
                if r and r.get("decision") == ("weak" if want else "not_weak"):
                    cands.append((f"fill_{m}", clean_rationale(r.get("reason") or ""), r.get("evidence") or []))
        for src, rat, ev in cands:
            ev_ok = self._valid_ev(cid, ev) if want else []
            if want and not ev_ok:
                continue
            if not rat:
                continue
            self.stats[f"source_{src}"] += 1
            return {"vulnerable": want, "rationale": rat, "evidence": ev_ok, "source": src}
        self.stats["no_target_text"] += 1
        return None


def tok_stats(vals: List[int]) -> dict:
    if not vals:
        return {}
    s = sorted(vals)
    q = lambda f: s[min(len(s) - 1, int(round(f * (len(s) - 1))))]
    return {"n": len(s), "mean": round(statistics.mean(s), 1), "p50": q(0.5), "p95": q(0.95), "min": s[0], "max": s[-1], "sum": sum(s)}


def make_rows(case_ids, labels, targets, paras, tax, tc, *, fmt, max_seq, body_cap, weighting, seed, train: bool,
              answer: str = "full", weak_copies: int = 1, neg_keep: float = 1.0,
              excerpt: str = "inject"):
    """→ (rows[{messages}], metas)"""
    rows, metas = [], []
    for cid in case_ids:
        plist = paras.of(cid)
        items = []      # (code, label, target)
        for code in tax.codes:
            lab = labels.get((cid, code))
            if not lab or not lab.usable:
                continue
            t = targets.get(lab)
            if t is None:
                continue
            items.append((code, lab, t))
        if answer == "short":
            items = [(c, l, P.shorten_target(t)) for c, l, t in items]
        if train and weighting == "sample":
            items = [it for it in items if it[1].loss_weight >= 1.0 or hfrac(seed, cid, it[0]) < it[1].loss_weight]
        if train and neg_keep < 1.0:      # 비취약만 일부 유지(고정 해시) — 학습 분포의 취약 비율을 올림
            items = [it for it in items if it[2]["vulnerable"] or hfrac(seed, "nk", cid, it[0]) < neg_keep]
        if fmt == "single":
            units = [[it] for it in items]
        else:
            by = {it[0]: it for it in items}
            units = []
            for p in tax.principles:
                for chunk in P.group_chunks(tax.attrs_of(p), P.GROUP_MAX_ATTRS):
                    u = [by[c] for c in chunk if c in by]
                    if u:
                        units.append(u)
        for u in units:
            req = [e["span_id"] for _c, _l, t in u for e in t["evidence"]]
            if excerpt == "infer":
                req = []        # 추론과 같은 발췌: 골드 근거 문단을 억지로 넣지 않음(약한 항목의 학습/검증 프롬프트 = 추론 프롬프트)
            if fmt == "single":
                code, lab, t = u[0]
                ans = P.answer_single(t["vulnerable"], t["rationale"], t["evidence"])
                msgs, info = P.build_single(cid, tax.by_code[code], plist, tc, max_seq=max_seq, body_cap=body_cap, required=req, answer=ans)
            else:
                p = tax.principle_of(u[0][0])
                ans = P.answer_group(p, [{"attribute": c, **t} for c, _l, t in u])
                msgs, info = P.build_group(cid, p, tax.principle_def[p], [tax.by_code[c] for c, _l, _t in u], plist, tc,
                                           max_seq=max_seq, body_cap=body_cap, required=req, answer=ans)
            meta = {"case_id": cid, "attributes": [c for c, _l, _t in u],
                    "labels": [bool(t["vulnerable"]) for _c, _l, t in u],
                    "loss_weights": [l.loss_weight for _c, l, _t in u],
                    "grades": [l.grade for _c, l, _t in u], "target_sources": [t["source"] for _c, _l, t in u],
                    **{k: info[k] for k in ("tokens", "prompt_tokens", "answer_tokens", "required_ok", "fits")},
                    "n_paras": len(info["para_ids"])}
            if not info["fits"]:
                meta["dropped"] = "over_max_seq"
                metas.append(meta)
                continue
            copies = 1
            if train and weighting == "dup":
                copies = 2 if max(meta["loss_weights"]) >= 1.0 else 1
            if train and weak_copies > 1 and any(meta["labels"]):
                copies = max(copies, weak_copies)
            meta["copies"] = copies
            for _ in range(copies):
                rows.append({"messages": msgs})
            metas.append(meta)
    return rows, metas


def summarize(metas, rows_n) -> dict:
    kept = [m for m in metas if not m.get("dropped")]
    pos = sum(sum(m["labels"]) for m in kept)
    neg = sum(len(m["labels"]) - sum(m["labels"]) for m in kept)
    tokens = [m["tokens"] for m in kept for _ in range(m.get("copies", 1))]
    ans = [m["answer_tokens"] for m in kept for _ in range(m.get("copies", 1))]
    out = {"examples": rows_n, "unique_examples": len(kept), "attr_pos": pos, "attr_neg": neg,
           "dropped_over_max_seq": sum(1 for m in metas if m.get("dropped")),
           "required_evidence_missing": sum(1 for m in kept if not m["required_ok"]),
           "tokens": tok_stats(tokens), "answer_tokens": tok_stats(ans),
           "answer_share": round(sum(ans) / max(1, sum(tokens)), 4),
           "target_sources": dict(Counter(s for m in kept for s in m["target_sources"]))}
    ans_sum = sum(ans)
    out["answer_tokens_per_epoch"] = ans_sum
    out["hours_per_epoch_from_logged_toks"] = {k: round(ans_sum / v / 3600, 2) for k, v in LOGGED_TOKS_PER_SEC.items()}
    out["hours_2epoch_from_logged_toks"] = {k: round(2 * ans_sum / v / 3600, 2) for k, v in LOGGED_TOKS_PER_SEC.items()}
    return out


def case_counts(case_ids, labels) -> dict:
    c = Counter()
    for cid in case_ids:
        for (k_c, _a), l in labels.items():
            if k_c != cid:
                continue
            if l.usable:
                c["positive" if l.vulnerable else "negative"] += 1
                c[f"w{l.loss_weight}"] += 1
            elif l.status == "MASKED_INSUFFICIENT" or l.grade == "X":
                c["masked_X"] += 1
            else:
                c["expert_review_C"] += 1
    return dict(c)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo")
    ap.add_argument("--allow-unpinned", action="store_true")
    ap.add_argument("--split", default="all", help="fold_0..fold_3 | all30 | all(=4 fold + all30)")
    ap.add_argument("--max-seq", type=int, default=2048)
    ap.add_argument("--body-cap", type=int, default=2048, help="본문 상한(골드 저장소 EXCERPT_MAX_TOKENS=2048)")
    ap.add_argument("--format", choices=["single", "group"], default="single")
    ap.add_argument("--weighting", choices=["sample", "dup", "none"], default="sample")
    ap.add_argument("--answer", choices=["full", "short"], default="full",
                    help="short: 판정 + 한 문장 사유 + 근거 ≤2개(인용 ≤80자, 사유 ≤80자), 비취약은 사유·근거 없음 (v2)")
    ap.add_argument("--weak-copies", type=int, default=1, help="학습에서 취약 예시를 N부로 반복(검증·시험은 그대로)")
    ap.add_argument("--neg-keep", type=float, default=1.0, help="학습에서 비취약 예시를 이 비율만 유지(고정 해시, 검증·시험은 그대로)")
    ap.add_argument("--excerpt", choices=["inject", "infer"], default="inject",
                    help="inject: 정답 근거 문단을 발췌에 강제로 포함(기존). infer: 추론과 같은 BM25 발췌(약한 항목에서 생기는 학습·추론 불일치 제거)")
    ap.add_argument("--tag", default="", help="변형 이름 뒤에 붙일 꼬리표(예: v2)")
    ap.add_argument("--no-fill", action="store_true", help="T-A 에 없는 확정 행을 다른 모델 문장으로 보충하지 않음")
    ap.add_argument("--overrides", default=str(G.DEFAULT_OVERRIDES))
    ap.add_argument("--tokenizer")
    ap.add_argument("--seed", type=int, default=20261206)
    ap.add_argument("--valid-frac-all30", type=float, default=0.08)
    ap.add_argument("--out", default=str(HERE / "sft_data"))
    ap.add_argument("--cases", help="(테스트용) 쉼표 구분 사건만 사용")
    a = ap.parse_args()

    repo = G.resolve_repo(a.repo)
    commit = G.check_pin(repo, a.allow_unpinned)
    tax = G.load_taxonomy(repo)
    splits = G.load_splits(repo)
    labels = G.load_labels(repo, Path(a.overrides) if a.overrides else None)
    paras = G.Paragraphs(repo)
    targets = Targets(repo, paras, fill=not a.no_fill)
    tok_path = resolve_tokenizer(a.tokenizer)
    tc = P.TokenCounter(P.load_hf_tokenizer(tok_path))
    only = set(a.cases.split(",")) if a.cases else None
    flt = lambda cs: [c for c in cs if not only or c in only]

    variant = f"{a.format}_s{a.max_seq}_{a.weighting}" + ("_nofill" if a.no_fill else "") + (f"_{a.tag}" if a.tag else "") + ("_inf" if a.excerpt == "infer" else "")
    base = Path(a.out) / variant
    split_list = G.FOLDS + ["all30"] if a.split == "all" else [a.split]
    kw = dict(fmt=a.format, max_seq=a.max_seq, body_cap=a.body_cap, weighting=a.weighting, seed=a.seed,
              answer=a.answer, weak_copies=a.weak_copies, neg_keep=a.neg_keep,
              excerpt=a.excerpt)

    test_cases = flt(splits["test"])
    test_rows, test_meta = make_rows(test_cases, labels, targets, paras, tax, tc, train=False, **kw)
    manifest = {"gold_repo": str(repo), "gold_commit": commit, "tokenizer": tok_path, "variant": variant, "args": vars(a),
                "test_cases": test_cases, "test": summarize(test_meta, len(test_rows)),
                "label_counts": {"test": case_counts(test_cases, labels),
                                 **{f: case_counts(flt(splits[f]), labels) for f in G.FOLDS}},
                "splits": {}}
    for sp in split_list:
        tr_c, va_c = split_cases(splits, sp, flt)
        tr_rows, tr_meta = make_rows(tr_c, labels, targets, paras, tax, tc, train=True, **kw)
        if sp == "all30":
            va_rows, va_meta, keep_r, keep_m = [], [], [], []
            # 예시 단위 홀드아웃(사건 누수 있음 — 손실 감시용. 에폭 수는 fold CV 로 정함)
            idx = 0
            for m in tr_meta:
                if m.get("dropped"):
                    keep_m.append(m)
                    continue
                n = m["copies"]
                chunk = tr_rows[idx: idx + n]
                idx += n
                if hfrac(a.seed, "va", m["case_id"], *m["attributes"]) < a.valid_frac_all30:
                    va_rows.append(chunk[0])
                    va_meta.append({**m, "copies": 1})
                else:
                    keep_r += chunk
                    keep_m.append(m)
            tr_rows, tr_meta = keep_r, keep_m
        else:
            va_rows, va_meta = make_rows(va_c, labels, targets, paras, tax, tc, train=False, **kw)
        d = base / sp
        G.write_jsonl(d / "train.jsonl", tr_rows)
        G.write_jsonl(d / "valid.jsonl", va_rows)
        G.write_jsonl(d / "test.jsonl", test_rows)
        G.write_jsonl(d / "meta_train.jsonl", tr_meta)
        G.write_jsonl(d / "meta_valid.jsonl", va_meta)
        G.write_jsonl(d / "meta_test.jsonl", test_meta)
        st = {"split": sp, "train_cases": tr_c, "valid_cases": va_c or "example-holdout",
              "train": summarize(tr_meta, len(tr_rows)), "valid": summarize(va_meta, len(va_rows))}
        (d / "stats.json").write_text(json.dumps({"gold_commit": commit, "variant": variant, **st}, ensure_ascii=False, indent=1))
        manifest["splits"][sp] = st
        t = st["train"]
        h = t.get("hours_2epoch_from_logged_toks") or {}
        print(f"[{variant}/{sp}] train {t['examples']} (속성 +{t['attr_pos']}/-{t['attr_neg']}) tok mean {t['tokens'].get('mean')} "
              f"max {t['tokens'].get('max')} sum {t['tokens'].get('sum'):,} | valid {st['valid']['examples']} | "
              f"2에폭@15tok/s(정답) {h.get('로그15', '?')}h")
    manifest["target_text_stats"] = dict(targets.stats)
    (base / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1))
    print(f"→ {base}  (gold {commit[:10]}, test {len(test_rows)}개)")


def split_cases(splits, sp, flt):
    tr, va = G.split_cases(splits, sp)
    return flt(tr), flt(va)


if __name__ == "__main__":
    main()
