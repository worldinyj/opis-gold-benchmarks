#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""p_weak 보정(Platt) 과 사전확률 기반 임계.

배경(2026-12-08): v1/v2 어댑터의 p_weak 는 항목 순위(AUC 0.82~0.86)는 좋지만 0.1 아래로 눌려 있다. mlx-lm 이 예시마다 손실을
정답 토큰 수로 나누므로 판정 토큰의 실효 가중이 (가중치/답 길이) 가 되어, 긴 답(취약)이 짧은 답(비취약)보다 약 10배 약하게 학습되기 때문이다
(decision_loss.py 머리말). 눌린 정도는 학습 데이터만으로 계산된다 → `implied` 가 그 값(v2: 0.084)을 준다. 최적 F1 임계는 관측상 0.07~0.09.

  python calibrate_gold.py implied --data sft_data/single_s2048_sample_v2_inf/fold_0 [--weight 16]
  python calibrate_gold.py fit   --pred preds/<score>.jsonl --cases fold_0 [--out results/calib/fold_0.json]
  python calibrate_gold.py apply --pred preds/<score>.jsonl --a A --b B --out preds/<score>-platt.jsonl [--threshold 0.5]

fit: fold 검증 점수로 p' = sigmoid(a·logit(p)+b) 를 최대우도로 적합(순위는 a>0 이면 그대로). apply: 시험 점수에 같은 (a,b) 를 적용하고
원래 값은 p_weak_raw 에 남긴다. 그 파일을 --decide-from(하이브리드) 이나 eval_gold.py --threshold 에 그대로 쓸 수 있다."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

EPS = 1e-6


def logit(p: float) -> float:
    p = min(max(p, EPS), 1 - EPS)
    return math.log(p / (1 - p))


def sigmoid(z: float) -> float:
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


def logloss(points: Sequence[Tuple[float, bool]], a: float = 1.0, b: float = 0.0) -> float:
    s = 0.0
    for p, y in points:
        q = min(max(sigmoid(a * logit(p) + b), EPS), 1 - EPS)
        s -= math.log(q if y else 1 - q)
    return s / len(points)


def fit_platt(points: Sequence[Tuple[float, bool]], l2: float = 1e-3, iters: int = 200) -> Tuple[float, float]:
    """Newton 법(2 모수) 최대우도. a 에 약한 L2(1 쪽으로) 를 둬 완전 분리에서도 발산하지 않게 한다."""
    if not any(y for _, y in points) or all(y for _, y in points):
        raise ValueError("양성과 음성이 모두 필요합니다")
    xs = [logit(p) for p, _ in points]
    ys = [1.0 if y else 0.0 for _, y in points]
    def nll(a, b):
        t = 0.0
        for x, y in zip(xs, ys):
            z = a * x + b
            t += (math.log1p(math.exp(-abs(z))) + max(-z, 0.0)) if y else (math.log1p(math.exp(-abs(z))) + max(z, 0.0))
        return t + 0.5 * l2 * (a - 1.0) ** 2

    a, b = 1.0, 0.0
    cur = nll(a, b)
    for _ in range(iters):
        ga = gb = haa = hab = hbb = 0.0
        for x, y in zip(xs, ys):
            q = sigmoid(a * x + b)
            r = q - y
            w = q * (1 - q)
            ga += r * x
            gb += r
            haa += w * x * x
            hab += w * x
            hbb += w
        ga += l2 * (a - 1.0)
        haa += l2
        det = haa * hbb - hab * hab
        if abs(det) < 1e-12:
            break
        da = (ga * hbb - gb * hab) / det
        db = (haa * gb - hab * ga) / det
        t = 1.0                                                         # 역추적 직선 탐색(발산 방지)
        while t > 1e-6:
            n = nll(a - t * da, b - t * db)
            if n <= cur:
                break
            t /= 2
        else:
            break
        a, b, cur = a - t * da, b - t * db, n
        if max(abs(t * da), abs(t * db)) < 1e-9:
            break
    return a, b


def implied_prior(data_dir: Path, weight: float = 1.0) -> dict:
    """token 모드 판정 손실의 실효 사전확률: 예시마다 판정 토큰 가중 = weight/정답토큰수."""
    meta = [m for m in (json.loads(l) for l in open(data_dir / "meta_train.jsonl", encoding="utf-8")) if not m.get("dropped")]
    mw = sum(m.get("copies", 1) * weight / m["answer_tokens"] for m in meta if m["labels"][0])
    mn = sum(m.get("copies", 1) * weight / m["answer_tokens"] for m in meta if not m["labels"][0])
    cw = sum(m.get("copies", 1) for m in meta if m["labels"][0])
    cn = sum(m.get("copies", 1) for m in meta if not m["labels"][0])
    imp = mw / (mw + mn)
    cnt = cw / (cw + cn)
    return {"implied_prior": round(imp, 4), "count_prior": round(cnt, 4), "rows_weak": cw, "rows_neg": cn,
            "logit_shift_to_count_prior": round(logit(cnt) - logit(imp), 3)}


def load_points(pred: Path, cases: str) -> List[Tuple[float, bool]]:
    import eval_gold as E
    import gold_source as G
    gold = E.Gold(G.resolve_repo(), None)
    preds = E.load_preds([str(pred)])
    pts = []
    for cid in gold.cases(cases):
        pa = {a["attribute"]: a for a in (preds.get(cid) or {}).get("attributes", [])}
        for code, g in gold.attr_gold(cid).items():
            a = pa.get(code)
            if a is not None and a.get("p_weak") is not None:
                pts.append((a["p_weak"], bool(g)))
    return pts


def apply_platt(pred: Path, a: float, b: float, out: Path, threshold: float = 0.5) -> int:
    n = 0
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for line in open(pred, encoding="utf-8"):
            r = json.loads(line)
            for x in r["attributes"]:
                if x.get("p_weak") is not None:
                    x["p_weak_raw"] = x["p_weak"]
                    x["p_weak"] = sigmoid(a * logit(x["p_weak"]) + b)
                    x["vulnerable"] = x["p_weak"] >= threshold
                    n += 1
            r.setdefault("config", {})["platt"] = {"a": a, "b": b, "threshold": threshold}
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return n


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("implied")
    p1.add_argument("--data", required=True)
    p1.add_argument("--weight", type=float, default=1.0)
    p2 = sub.add_parser("fit")
    p2.add_argument("--pred", required=True)
    p2.add_argument("--cases", default="fold_0")
    p2.add_argument("--out")
    p3 = sub.add_parser("apply")
    p3.add_argument("--pred", required=True)
    p3.add_argument("--a", type=float, required=True)
    p3.add_argument("--b", type=float, required=True)
    p3.add_argument("--out", required=True)
    p3.add_argument("--threshold", type=float, default=0.5)
    a = ap.parse_args(argv)
    if a.cmd == "implied":
        r = implied_prior(Path(a.data), a.weight)
        print(json.dumps(r, ensure_ascii=False))
        print(f"→ 눌린 사전확률(정보 없는 항목의 p_weak) ≈ {r['implied_prior']}. 사전 임계로 THRESHOLD={r['implied_prior']} 를 쓰거나, "
              f"logit 에 {r['logit_shift_to_count_prior']:+} 를 더해(=apply --a 1 --b {r['logit_shift_to_count_prior']}) 0.5 임계를 쓰세요.")
    elif a.cmd == "fit":
        pts = load_points(Path(a.pred), a.cases)
        aa, bb = fit_platt(pts)
        res = {"a": round(aa, 4), "b": round(bb, 4), "n": len(pts), "n_weak": sum(y for _, y in pts),
               "logloss_before": round(logloss(pts), 4), "logloss_after": round(logloss(pts, aa, bb), 4),
               "note": "같은 검증에서 적합한 (a,b) 는 낙관적입니다. 시험에는 이 값을 고정해 apply 하세요."}
        print(json.dumps(res, ensure_ascii=False))
        if a.out:
            Path(a.out).parent.mkdir(parents=True, exist_ok=True)
            Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    else:
        n = apply_platt(Path(a.pred), a.a, a.b, Path(a.out), a.threshold)
        print(f"{n}행 보정 → {a.out} (a={a.a}, b={a.b}, 임계 {a.threshold})")


if __name__ == "__main__":
    main()
