#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""새 골드(opis-gold-benchmarks)로 채점 + 기준선.

  python eval_gold.py --pred preds/test.jsonl --cases test --out results/test
  python eval_gold.py --baselines --out results/baselines          # test 8 + 각 fold 검증의 기준선
예측 형식(기존 mac_mlx infer.py 출력과 호환): 사건당 1줄 {"case_id", "attributes":[{"attribute","vulnerable","evidence":[{"span_id","quote"}], "parse_ok"?}]}

채점 대상 = CONFIRMED_WEAK/NOT_WEAK & 등급 A/B (전문가 덮어쓰기 반영). EXPERT_REVIEW·MASKED(X) 는 채점 제외(예측은 받되 점수에 안 씀).
지표:
  attribute micro P/R/F1(취약=양성), accuracy, 속성별 macro F1(골드 양성 있는 속성만), 원칙별 macro(원칙 안 속성 micro F1 → 원칙 평균),
  원칙 rollup F1(원칙 골드: 라벨된 속성 중 하나라도 취약이면 취약 / 모두 라벨됐고 비취약이면 비취약 / 그 외 제외; 예측: 원칙 속성 중 하나라도 취약),
  근거 검증(취약 예측 행): 근거 있음 비율, span_id 가 그 사건 문단인 비율, 인용이 그 문단 안에 글자 그대로 있는 비율, TP 의 골드 근거 문단 적중률,
  JSON 파싱 실패율, 사건 단위 bootstrap 95% CI(micro F1).
기준선: all_negative, frequency_prior(학습 사건의 속성별 취약 비율 ≥ 0.5 이면 항상 취약; 기존 키트와 같은 정의),
        frequency_prior_tuned(임계값을 학습 사건 F1 최대로 고름), random(p=학습 양성비율, seed 고정), gold_oracle(점검용, F1=1).
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gold_source as G  # noqa: E402

FREQ_THRESHOLD = 0.5
SEED = 20261206


def prf(tp, fp, fn) -> Tuple[float, float, float]:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def r4(x):
    return round(x, 4)


class Gold:
    def __init__(self, repo: Path, overrides: Optional[Path] = G.DEFAULT_OVERRIDES):
        self.repo = repo
        self.tax = G.load_taxonomy(repo)
        self.splits = G.load_splits(repo)
        self.labels = G.load_labels(repo, overrides)
        self.paras = G.Paragraphs(repo)

    def cases(self, spec: str) -> List[str]:
        if spec in ("test",) + tuple(G.FOLDS) or spec == "cv_pool":
            return list(self.splits[spec])
        return [c.strip() for c in spec.split(",") if c.strip()]

    def train_cases_for(self, spec: str) -> List[str]:
        if spec == "test":
            return list(self.splits["cv_pool"])
        if spec in G.FOLDS:
            return G.split_cases(self.splits, spec)[0]
        return [c for c in self.splits["cv_pool"] if c not in self.cases(spec)]

    def attr_gold(self, cid: str) -> Dict[str, bool]:
        return {code: lab.vulnerable for code in self.tax.codes
                if (lab := self.labels.get((cid, code))) and lab.usable}

    def principle_gold(self, cid: str) -> Dict[str, bool]:
        ga = self.attr_gold(cid)
        out = {}
        for p in self.tax.principles:
            codes = self.tax.attrs_of(p)
            if any(ga.get(c) for c in codes):
                out[p] = True
            elif all(c in ga for c in codes):
                out[p] = False
        return out

    def weak_rates(self, case_ids: Sequence[str]) -> Dict[str, float]:
        num, den = defaultdict(int), defaultdict(int)
        for cid in case_ids:
            for code, v in self.attr_gold(cid).items():
                den[code] += 1
                num[code] += int(v)
        return {c: (num[c] / den[c] if den[c] else 0.0) for c in self.tax.codes}


def load_preds(paths: Sequence[str]) -> Dict[str, dict]:
    out = {}
    for p in paths:
        for r in G.read_jsonl(Path(p)):
            out[r["case_id"]] = r
    return out


def apply_threshold(preds: Dict[str, dict], thr: float) -> int:
    """p_weak 가 있는 예측의 vulnerable 을 p_weak >= thr 로 다시 정한다(제자리). 바꾼 행 수를 돌려준다."""
    n = 0
    for r in preds.values():
        for a in r.get("attributes", []):
            if a.get("p_weak") is not None:
                a["vulnerable"] = a["p_weak"] >= thr
                n += 1
    return n


def auc_of(pos: Sequence[float], neg: Sequence[float]) -> Optional[float]:
    if not pos or not neg:
        return None
    allv = sorted([(v, 1) for v in pos] + [(v, 0) for v in neg])
    # 순위합(동점은 평균 순위)
    ranks, i = {}, 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1][0] == allv[i][0]:
            j += 1
        ranks[allv[i][0]] = (i + j) / 2 + 1
        i = j + 1
    r_pos = sum(ranks[v] for v in pos)
    return (r_pos - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def sweep(gold: Gold, preds: Dict[str, dict], case_ids: Sequence[str], max_rows: int = 25,
          neg_keep: float = 1.0, at: Sequence[float] = (0.5,)) -> Optional[dict]:
    """p_weak 로 임계값을 훑는다: AUC 와 임계별 micro P/R/F1(채점 대상 속성만). p_weak 가 없으면 None.
    neg_keep<1: 체크포인트 점수화용 부분집합(취약 전부 + 비취약 일부). 같은 부분집합만 보고, FP 는 1/neg_keep 배로 환산해
    정밀도·F1 이 전체 분포에 가깝게 나오게 한다(AUC 는 영향 없음)."""
    pts = []
    for cid in case_ids:
        pa = {a["attribute"]: a for a in (preds.get(cid) or {}).get("attributes", [])}
        for code, g in gold.attr_gold(cid).items():
            a = pa.get(code)
            if a is not None and a.get("p_weak") is not None and G.keep_in_subset(cid, code, bool(g), neg_keep):
                pts.append((a["p_weak"], bool(g)))
    if not pts:
        return None
    fpw = 1.0 / neg_keep if 0 < neg_keep < 1 else 1.0
    pos = [p for p, g in pts if g]
    neg = [p for p, g in pts if not g]

    def row_at(t):
        tp = sum(1 for p, g in pts if p >= t and g)
        fp = sum(1 for p, g in pts if p >= t and not g)
        fn = len(pos) - tp
        fpe = fp * fpw
        pr = tp / (tp + fpe) if tp + fpe else 0.0
        rc = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * pr * rc / (pr + rc) if pr + rc else 0.0
        return {"threshold": t, "precision": r4(pr), "recall": r4(rc), "f1": r4(f1), "tp": tp, "fp": fp, "fn": fn}

    vals = sorted({p for p, _ in pts})
    cands = [vals[0] - 1e-9] + [(a + b) / 2 for a, b in zip(vals, vals[1:])] + [vals[-1] + 1e-9]
    rows = [row_at(t) for t in cands]
    best = max(rows, key=lambda x: (x["f1"], -x["threshold"]))
    step = max(1, len(rows) // max_rows)
    shown = rows[::step]
    if best not in shown:
        shown.append(best)
        shown.sort(key=lambda x: x["threshold"])
    note = "임계를 같은 검증에서 골랐으므로 낙관적입니다. 다른 fold/test 에는 --threshold 로 고정해 적용하세요."
    if fpw != 1.0:
        note += f" (부분집합: 비취약 {neg_keep:g} 비율만, FP 는 {fpw:g}배로 환산)"
    return {"n": len(pts), "n_weak": len(pos), "auc": r4(auc_of(pos, neg)), "best": best, "table": shown,
            "at": {f"{t:g}": row_at(t) for t in at}, "neg_keep": neg_keep, "note": note}


def score(gold: Gold, preds: Dict[str, dict], case_ids: Sequence[str], n_boot: int = 1000) -> dict:
    tax = gold.tax
    attr_cnt = defaultdict(lambda: [0, 0, 0, 0])      # tp fp fn tn
    princ_cnt = defaultdict(lambda: [0, 0, 0, 0])
    per_case = {}
    ev = defaultdict(int)
    missing_cases, missing_rows, parse_fail, n_pred_rows = [], 0, 0, 0
    for cid in case_ids:
        pr = preds.get(cid)
        if pr is None:
            missing_cases.append(cid)
        pa = {}
        for a in (pr or {}).get("attributes", []):
            pa[a["attribute"]] = a
        n_pred_rows += len(pa)
        parse_fail += sum(1 for a in pa.values() if a.get("parse_ok") is False)
        ga = gold.attr_gold(cid)
        c_case = [0, 0, 0, 0]
        for code, g in ga.items():
            a = pa.get(code)
            if a is None:
                missing_rows += 1
            p = bool(a and a.get("vulnerable"))
            i = 0 if (p and g) else 1 if (p and not g) else 2 if (g and not p) else 3
            attr_cnt[code][i] += 1
            c_case[i] += 1
            if p and g:     # TP 근거 문단 적중
                gold_pids = set(G.evidence_para_ids(gold.repo, cid, code))
                pred_pids = {e.get("span_id") for e in (a.get("evidence") or [])}
                ev["tp_rows"] += 1
                ev["tp_with_gold_para_hit"] += int(bool(gold_pids & pred_pids))
        per_case[cid] = c_case
        # 근거 검증: 이 사건의 모든 취약 예측(채점 제외 행 포함)
        for code, a in pa.items():
            if not a.get("vulnerable"):
                continue
            ev["pred_weak_rows"] += 1
            items = a.get("evidence") or []
            ev["pred_weak_with_evidence"] += int(bool(items))
            row_ok = bool(items)
            for e in items:
                ev["items"] += 1
                exists, inside = gold.paras.quote_ok(cid, e.get("span_id") or "", e.get("quote") or "")
                ev["items_span_exists"] += int(exists)
                ev["items_quote_in_span"] += int(inside)
                ev["items_quote_in_case"] += int(inside or gold.paras.quote_anywhere(cid, e.get("quote") or ""))
                row_ok = row_ok and inside
            ev["pred_weak_all_quotes_valid"] += int(row_ok)
        pred_p = defaultdict(bool)
        for code, a in pa.items():
            if a.get("vulnerable"):
                pred_p[tax.principle_of(code)] = True
        for p, g in gold.principle_gold(cid).items():
            pp = pred_p[p]
            princ_cnt[p][0 if (pp and g) else 1 if (pp and not g) else 2 if (g and not pp) else 3] += 1

    def micro(cnts):
        tp = sum(v[0] for v in cnts); fp = sum(v[1] for v in cnts); fn = sum(v[2] for v in cnts); tn = sum(v[3] for v in cnts)
        p, r, f = prf(tp, fp, fn)
        n = tp + fp + fn + tn
        return {"precision": r4(p), "recall": r4(r), "f1": r4(f), "accuracy": r4((tp + tn) / n if n else 0), "tp": tp, "fp": fp, "fn": fn, "tn": tn, "n": n}

    attr_micro = micro(attr_cnt.values())
    per_attr = {c: {"f1": r4(prf(*v[:3])[2]), "tp": v[0], "fp": v[1], "fn": v[2], "tn": v[3]} for c, v in sorted(attr_cnt.items())}
    sup = [c for c, v in attr_cnt.items() if v[0] + v[2] > 0]
    macro_attr = r4(sum(prf(*attr_cnt[c][:3])[2] for c in sup) / len(sup)) if sup else 0.0
    per_princ_attr = {}
    for p in tax.principles:
        cs = [attr_cnt[c] for c in tax.attrs_of(p) if c in attr_cnt]
        if cs and sum(v[0] + v[2] for v in cs) > 0:
            per_princ_attr[p] = micro(cs)["f1"]
    macro_princ_attr = r4(sum(per_princ_attr.values()) / len(per_princ_attr)) if per_princ_attr else 0.0
    princ_micro = micro(princ_cnt.values())
    psup = [p for p, v in princ_cnt.items() if v[0] + v[2] > 0]
    princ_macro = r4(sum(prf(*princ_cnt[p][:3])[2] for p in psup) / len(psup)) if psup else 0.0

    # bootstrap (사건 단위)
    rng = random.Random(SEED)
    cids = list(per_case)
    fs = []
    for _ in range(n_boot if len(cids) > 1 else 0):
        s = [rng.choice(cids) for _ in cids]
        tp = sum(per_case[c][0] for c in s); fp = sum(per_case[c][1] for c in s); fn = sum(per_case[c][2] for c in s)
        fs.append(prf(tp, fp, fn)[2])
    fs.sort()
    ci = [r4(fs[int(0.025 * len(fs))]), r4(fs[int(0.975 * len(fs)) - 1])] if fs else None

    d = lambda a, b: r4(ev[a] / ev[b]) if ev[b] else None
    return {
        "cases": list(case_ids), "missing_cases": missing_cases, "missing_rows": missing_rows,
        "attribute_micro": attr_micro, "attribute_micro_f1_ci95_case_bootstrap": ci,
        "attribute_macro_f1": macro_attr, "attribute_macro_n": len(sup),
        "principle_macro_of_attribute_f1": macro_princ_attr, "per_principle_attribute_f1": per_princ_attr,
        "principle_rollup_micro": princ_micro, "principle_rollup_macro_f1": princ_macro,
        "evidence": {"pred_weak_rows": ev["pred_weak_rows"], "with_evidence_rate": d("pred_weak_with_evidence", "pred_weak_rows"),
                     "all_quotes_valid_rate": d("pred_weak_all_quotes_valid", "pred_weak_rows"),
                     "items": ev["items"], "span_exists_rate": d("items_span_exists", "items"),
                     "quote_in_span_rate": d("items_quote_in_span", "items"), "quote_in_case_rate": d("items_quote_in_case", "items"),
                     "tp_rows": ev["tp_rows"], "tp_gold_para_hit_rate": d("tp_with_gold_para_hit", "tp_rows")},
        "json_parse_fail_rate": r4(parse_fail / n_pred_rows) if n_pred_rows else None,
        "per_attribute": per_attr,
    }


# ---------------------------------------------------------------- 기준선
def rec(cid, flags: Dict[str, bool], model: str, ev: Optional[Dict[str, List[dict]]] = None) -> dict:
    return {"case_id": cid, "model": model, "attributes": [
        {"attribute": c, "vulnerable": bool(v), "rationale": "", "evidence": (ev or {}).get(c, []), "parse_ok": True} for c, v in flags.items()]}


def tune_threshold(gold: Gold, train_ids: Sequence[str], rates: Dict[str, float]) -> float:
    best = (-1.0, FREQ_THRESHOLD)
    for t in sorted(set(rates.values()) | {0.5}):
        if t <= 0:
            continue
        preds = {cid: rec(cid, {c: rates[c] >= t for c in gold.tax.codes}, "") for cid in train_ids}
        f = score(gold, preds, train_ids, n_boot=0)["attribute_micro"]["f1"]
        if f > best[0] + 1e-12:
            best = (f, t)
    return best[1]


def baselines(gold: Gold, spec: str) -> dict:
    eval_ids, train_ids = gold.cases(spec), gold.train_cases_for(spec)
    rates = gold.weak_rates(train_ids)
    tax = gold.tax
    t_best = tune_threshold(gold, train_ids, rates)
    pos_rate = (sum(sum(gold.attr_gold(c).values()) for c in train_ids) / max(1, sum(len(gold.attr_gold(c)) for c in train_ids)))
    rng = random.Random(SEED)
    out = {}
    runs = {
        "all_negative": {cid: rec(cid, {c: False for c in tax.codes}, "all_negative") for cid in eval_ids},
        "frequency_prior": {cid: rec(cid, {c: rates[c] >= FREQ_THRESHOLD for c in tax.codes}, "freq") for cid in eval_ids},
        "frequency_prior_tuned": {cid: rec(cid, {c: rates[c] >= t_best for c in tax.codes}, "freq_t") for cid in eval_ids},
        "random": {cid: rec(cid, {c: rng.random() < pos_rate for c in tax.codes}, "random") for cid in eval_ids},
    }
    oracle = {}
    for cid in eval_ids:
        ga = gold.attr_gold(cid)
        bp = gold.paras.by_id(cid)
        ev = {c: [{"span_id": pid, "quote": bp[pid]["text"][:80]} for pid in G.evidence_para_ids(gold.repo, cid, c)[:1] if pid in bp]
              for c, v in ga.items() if v}
        oracle[cid] = rec(cid, {c: ga.get(c, False) for c in tax.codes}, "gold_oracle", ev)
    runs["gold_oracle"] = oracle
    for name, preds in runs.items():
        s = score(gold, preds, eval_ids)
        out[name] = {k: s[k] for k in ("attribute_micro", "attribute_micro_f1_ci95_case_bootstrap", "attribute_macro_f1",
                                        "principle_macro_of_attribute_f1", "principle_rollup_micro", "principle_rollup_macro_f1")}
    out["_info"] = {"eval_cases": eval_ids, "train_cases": train_ids, "train_positive_rate": r4(pos_rate),
                    "frequency_prior_positive_attributes": [c for c in tax.codes if rates[c] >= FREQ_THRESHOLD],
                    "tuned_threshold": r4(t_best),
                    "tuned_positive_attributes": [c for c in tax.codes if rates[c] >= t_best]}
    return out


def fmt_line(name, s) -> str:
    m = s["attribute_micro"]
    return (f"| {name} | {m['f1']:.3f} | {m['precision']:.3f} | {m['recall']:.3f} | {s['attribute_macro_f1']:.3f} | "
            f"{s['principle_macro_of_attribute_f1']:.3f} | {s['principle_rollup_micro']['f1']:.3f} | {s['attribute_micro_f1_ci95_case_bootstrap']} |")


HDR = "| 이름 | 속성 micro F1 | P | R | 속성 macro F1 | 원칙별 macro | 원칙 rollup F1 | micro F1 95% CI |\n|---|---|---|---|---|---|---|---|"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo")
    ap.add_argument("--allow-unpinned", action="store_true")
    ap.add_argument("--overrides", default=str(G.DEFAULT_OVERRIDES))
    ap.add_argument("--pred", nargs="*", default=[])
    ap.add_argument("--cases", default="test", help="test | fold_0..3 | cv_pool | 쉼표 구분")
    ap.add_argument("--baselines", action="store_true")
    ap.add_argument("--threshold", type=float, help="p_weak(--score-only 추론 결과) 가 있으면 p_weak >= 값 을 취약으로 다시 채점")
    ap.add_argument("--sweep", action="store_true", help="p_weak 가 있으면 AUC 와 임계값별 P/R/F1 표를 함께 출력")
    ap.add_argument("--neg-keep", type=float, default=1.0, help="--sweep 을 infer_gold.py --neg-keep 과 같은 부분집합(취약 전부+비취약 일부)에서 계산")
    ap.add_argument("--sweep-at", default="0.5", help="--sweep 에서 따로 보고할 고정 임계들(쉼표 구분, 기본 0.5)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    repo = G.resolve_repo(a.repo)
    commit = G.check_pin(repo, a.allow_unpinned)
    gold = Gold(repo, Path(a.overrides) if a.overrides else None)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.baselines:
        res = {"gold_commit": commit}
        lines = [f"# 기준선 (gold {commit[:10]})\n"]
        for spec in ["test"] + G.FOLDS:
            b = baselines(gold, spec)
            res[spec] = b
            lines += [f"\n## {spec} ({len(b['_info']['eval_cases'])}건, 학습 {len(b['_info']['train_cases'])}건, "
                      f"빈도사전 양성속성 {b['_info']['frequency_prior_positive_attributes']}, 조정 임계 {b['_info']['tuned_threshold']})\n", HDR]
            lines += [fmt_line(k, v) for k, v in b.items() if not k.startswith("_")]
        (out / "baselines.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
        (out / "baselines.md").write_text("\n".join(lines) + "\n")
        print("\n".join(lines))
    if a.pred:
        preds = load_preds(a.pred)
        ids = gold.cases(a.cases)
        sw = sweep(gold, preds, ids, neg_keep=a.neg_keep, at=[float(x) for x in a.sweep_at.split(",") if x]) if a.sweep else None
        if a.threshold is not None:
            print(f"임계 {a.threshold} 적용: p_weak 있는 {apply_threshold(preds, a.threshold)}행 다시 판정")
        s = score(gold, preds, ids)
        if a.threshold is not None:
            s["threshold_applied"] = a.threshold
        s["gold_commit"] = commit
        s["pred_files"] = a.pred
        b = baselines(gold, a.cases) if a.cases in ("test",) + tuple(G.FOLDS) else None
        (out / "metrics.json").write_text(json.dumps({"model": s, "baselines": b, "sweep": sw}, ensure_ascii=False, indent=1))
        lines = [f"# 채점 {a.cases} (gold {commit[:10]})\n", HDR, fmt_line("모델", s)]
        if b:
            lines += [fmt_line(k, v) for k, v in b.items() if not k.startswith("_")]
        e = s["evidence"]
        lines += ["", f"- 근거: 취약 예측 {e['pred_weak_rows']}행, 근거 있음 {e['with_evidence_rate']}, 인용 전부 유효 {e['all_quotes_valid_rate']}, "
                  f"span 존재 {e['span_exists_rate']}, 인용∈span {e['quote_in_span_rate']}, 인용∈사건 {e['quote_in_case_rate']}, "
                  f"TP 골드문단 적중 {e['tp_gold_para_hit_rate']} ({e['tp_rows']} TP)",
                  f"- JSON 실패율 {s['json_parse_fail_rate']}, 누락 사건 {s['missing_cases']}, 누락 행 {s['missing_rows']}"]
        if sw:
            b0 = sw["best"]
            lines += ["", f"## p_weak 임계 스윕 (속성 {sw['n']}개, 취약 {sw['n_weak']}개, AUC {sw['auc']})",
                      f"- 최적 F1 {b0['f1']} @ 임계 {b0['threshold']:.4f} (P {b0['precision']}, R {b0['recall']}). {sw['note']}",
                      "", "| 임계 | P | R | F1 | TP | FP | FN |", "|---|---|---|---|---|---|---|"]
            lines += [f"| {x['threshold']:.4f} | {x['precision']} | {x['recall']} | {x['f1']} | {x['tp']} | {x['fp']} | {x['fn']} |" for x in sw["table"]]
        elif a.sweep:
            lines += ["", "- --sweep: 예측에 p_weak 가 없습니다(./run.sh infer 를 SCORE=1 로 돌렸는지 확인)."]
        (out / "metrics.md").write_text("\n".join(lines) + "\n")
        print("\n".join(lines))


if __name__ == "__main__":
    main()
