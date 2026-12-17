#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.3 combine: 점수 파일(p_weak)과 빈도 사전확률(속성 취약 비율)을 로지스틱 회귀로 합친다. 모델 실행 없음(수 초).

  ./run.sh combine
  python combine_gold.py --oof fold_0=preds/A-fold_0-score-fold_0.jsonl --oof fold_1=... [--test preds/A-fold_0-score-test.jsonl --test-adapter-fold fold_0]

방법 (cv 분석의 (a) 와 같음):
  특징 = [logit(p_weak) (1e-3 로 자름), logit(빈도 사전확률) (0.03 으로 자름)]
  빈도 사전확률 = 그 점수 파일을 만든 어댑터가 학습한 사건들의 속성 취약 비율(fold_k 어댑터 → 나머지 fold, test 는 --test-adapter-fold 의 학습 사건)
  fold k 를 평가할 때: 회귀 계수와 임계는 '다른 fold 들의 OOF 점수 파일'에서만 적합(임계 = 적합 fold 들을 합친 micro F1 최대 구간의 가운데).
  test: 주어진 OOF fold 전부로 적합.
  비교: freq_prior(비율>=0.5), freq_prior_tuned(학습 사건에서 고른 임계), 모델 p_weak>=0.5.
--oof 는 2개 이상. 출력: 표(stdout) + results/combine/combine.md, combine.json
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import eval_gold as E  # noqa: E402
import gold_source as G  # noqa: E402

PRIOR_EPS = 0.03


def clip_logit(p, eps):
    p = np.clip(np.asarray(p, float), eps, 1 - eps)
    return np.log(p / (1 - p))


def sigmoid(z):
    return 1 / (1 + np.exp(-z))


def fit_lr(X, y, l2=1e-2, iters=100):
    """표준화 로지스틱 회귀(뉴턴법). 원래 척도의 (coef, b) 를 돌려준다."""
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = np.c_[np.ones(len(X)), (X - mu) / sd]
    w = np.zeros(Z.shape[1]); yy = y.astype(float)
    R = np.eye(Z.shape[1]) * l2; R[0, 0] = 0
    for _ in range(iters):
        p = sigmoid(Z @ w)
        g = Z.T @ (p - yy) + R @ w
        H = (Z.T * (p * (1 - p))) @ Z + R + 1e-9 * np.eye(Z.shape[1])
        step = np.linalg.solve(H, g)
        w -= step
        if np.abs(step).max() < 1e-9:
            break
    coef = w[1:] / sd
    b = w[0] - (coef * mu).sum()
    return coef, b


def best_threshold(s, y):
    """micro F1 최대 임계(동점 구간이면 가운데). 판정 = s >= t."""
    order = np.argsort(-s, kind="stable")
    ss, yy = s[order], y[order]
    tp = np.cumsum(yy); fp = np.cumsum(~yy)
    last = np.r_[ss[1:] != ss[:-1], True]
    P = y.sum()
    f1 = 2 * tp / (tp + fp + P)
    idx = np.where(last)[0]
    best = f1[idx].max()
    ok = idx[f1[idx] >= best - 1e-12]
    k = ok[len(ok) // 2]
    nxt = ss[k + 1] if k + 1 < len(ss) else ss[k] - 1.0
    return float((ss[k] + nxt) / 2)


class Items:
    def __init__(self, gold, name, path, adapter_fold):
        self.name, self.path, self.adapter_fold = name, path, adapter_fold
        self.eval_ids = gold.cases(name)
        train_ids = G.split_cases(gold.splits, adapter_fold)[0]
        rates = gold.weak_rates(train_ids)
        self.t_tuned = E.tune_threshold(gold, train_ids, rates)
        preds = E.load_preds([str(path)])
        rows, missing = [], []
        for cid in self.eval_ids:
            if cid not in preds:
                missing.append(cid); continue
            pa = {a["attribute"]: a for a in preds[cid]["attributes"]}
            for code, yv in gold.attr_gold(cid).items():
                a = pa.get(code)
                if a is None or a.get("p_weak") is None:
                    missing.append(f"{cid}/{code}"); continue
                rows.append((cid, code, float(a["p_weak"]), bool(yv), float(rates[code])))
        if not rows:
            raise SystemExit(f"{path}: {name} 의 점수 행이 없습니다")
        self.missing = missing
        self.cid = np.array([r[0] for r in rows])
        self.p = np.array([r[2] for r in rows])
        self.y = np.array([r[3] for r in rows])
        self.rate = np.array([r[4] for r in rows])
        self.X = np.c_[clip_logit(self.p, 1e-3), clip_logit(self.rate, PRIOR_EPS)]


def prf(dec, y):
    tp = int((dec & y).sum()); fp = int((dec & ~y).sum()); fn = int((~dec & y).sum())
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return (2 * p * r / (p + r) if p + r else 0.0), p, r, tp, fp, fn


def auc(score, y):
    pos, neg = list(score[y]), list(score[~y])
    a = E.auc_of(pos, neg)
    return float("nan") if a is None else a


def cat(items, attr):
    return np.concatenate([getattr(s, attr) for s in items])


def evaluate(gold, name, ev: Items, fit: list):
    Xf, yf = np.concatenate([s.X for s in fit]), cat(fit, "y")
    coef, b = fit_lr(Xf, yf)
    thr = best_threshold(Xf @ coef + b, yf)
    sc = ev.X @ coef + b
    dec = sc >= thr
    f1, p, r, *_ = prf(dec, ev.y)
    out = {"setting": name, "fit_on": [s.name for s in fit], "n": int(len(ev.y)), "weak": int(ev.y.sum()),
           "coef": [round(float(c), 3) for c in coef], "b": round(float(b), 3), "thr": round(thr, 3),
           "combine": {"f1": f1, "p": p, "r": r, "auc": auc(sc, ev.y)}, "missing": len(ev.missing)}
    for key, d in (("freq_prior", ev.rate >= E.FREQ_THRESHOLD), ("freq_prior_tuned", ev.rate >= ev.t_tuned), ("model_0.5", ev.p >= 0.5)):
        f, pp, rr, *_ = prf(d, ev.y)
        out[key] = {"f1": f, "p": pp, "r": rr}
    out["model_auc"] = auc(ev.p, ev.y)
    out["prior_auc"] = auc(ev.rate, ev.y)
    return out, dec, sc


def parse_oof(vals):
    out = {}
    for v in vals:
        if "=" not in v:
            raise SystemExit(f"--oof 는 fold_k=파일 형식: {v}")
        k, f = v.split("=", 1)
        if k not in G.FOLDS:
            raise SystemExit(f"fold 이름이 아닙니다: {k}")
        if not Path(f).exists():
            raise SystemExit(f"점수 파일이 없습니다: {f}")
        out[k] = f
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--oof", action="append", default=[], help="fold_k=점수파일 (2개 이상)")
    ap.add_argument("--test", help="test 점수 파일(선택). OOF fold 전부로 적합한 결합기를 적용")
    ap.add_argument("--test-adapter-fold", default="fold_0", help="test 점수 파일을 만든 어댑터의 fold(기본 fold_0)")
    ap.add_argument("--repo")
    ap.add_argument("--out", default="results/combine")
    a = ap.parse_args(argv)
    oof = parse_oof(a.oof)
    if len(oof) < 2:
        raise SystemExit("--oof fold_k=파일 을 2개 이상 주세요")
    repo = G.resolve_repo(a.repo)
    G.check_pin(repo)
    gold = E.Gold(repo, None)
    S = {k: Items(gold, k, f, k) for k, f in oof.items()}
    order = [k for k in G.FOLDS if k in S]
    res, pooled_dec, pooled_y = [], [], []
    for k in order:
        fit = [S[j] for j in order if j != k]
        r, dec, _ = evaluate(gold, k, S[k], fit)
        res.append(r); pooled_dec.append(dec); pooled_y.append(S[k].y)
    if a.test:
        if not Path(a.test).exists():
            raise SystemExit(f"점수 파일이 없습니다: {a.test}")
        T = Items(gold, "test", a.test, a.test_adapter_fold)
        r, _, _ = evaluate(gold, "test", T, [S[j] for j in order])
        res.append(r)
    # pooled = 각 fold 의 held-out 판정을 이어 붙임
    if len(order) >= 2:
        dec, y = np.concatenate(pooled_dec), np.concatenate(pooled_y)
        f1, p, rr, *_ = prf(dec, y)
        pool = {"setting": "pooled", "fit_on": [], "n": int(len(y)), "weak": int(y.sum()), "combine": {"f1": f1, "p": p, "r": rr}}
        for key in ("freq_prior", "freq_prior_tuned", "model_0.5"):
            tp = fp = fn = 0
            for k in order:
                s = S[k]
                d = {"freq_prior": s.rate >= E.FREQ_THRESHOLD, "freq_prior_tuned": s.rate >= s.t_tuned, "model_0.5": s.p >= 0.5}[key]
                _, _, _, t_, f_, n_ = prf(d, s.y); tp += t_; fp += f_; fn += n_
            pp = tp / (tp + fp) if tp + fp else 0.0; r_ = tp / (tp + fn) if tp + fn else 0.0
            pool[key] = {"f1": 2 * pp * r_ / (pp + r_) if pp + r_ else 0.0, "p": pp, "r": r_}
        res.append(pool)

    L = ["# combine: LR[logit p_weak, logit 빈도 사전확률], 다른 fold 에서 적합 (모델 실행 없음)", "",
         "| 평가 | 적합에 쓴 fold | 취약/속성 | 결합 F1 (P/R) | freq_prior F1 | freq_prior_tuned F1 | 모델 p>=0.5 F1 | 결합 AUC | 모델 AUC | 사전확률 AUC | 계수 [p, prior] 절편 임계 |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in res:
        c = r["combine"]
        info = f"{r['coef']} {r['b']} {r['thr']}" if "coef" in r else "-"
        L.append(f"| {r['setting']} | {','.join(r['fit_on']) or '-'} | {r['weak']}/{r['n']} | {c['f1']:.3f} ({c['p']:.2f}/{c['r']:.2f}) | "
                 f"{r['freq_prior']['f1']:.3f} | {r['freq_prior_tuned']['f1']:.3f} | {r['model_0.5']['f1']:.3f} | "
                 f"{c.get('auc', float('nan')):.3f} | {r.get('model_auc', float('nan')):.3f} | {r.get('prior_auc', float('nan')):.3f} | {info} |"
                 if "model_auc" in r else
                 f"| {r['setting']} | - | {r['weak']}/{r['n']} | {c['f1']:.3f} ({c['p']:.2f}/{c['r']:.2f}) | "
                 f"{r['freq_prior']['f1']:.3f} | {r['freq_prior_tuned']['f1']:.3f} | {r['model_0.5']['f1']:.3f} | - | - | - | - |")
        if r.get("missing"):
            L.append(f"\n주의: {r['setting']} 점수 파일에 없는 행 {r['missing']}개(ONLY_LABELED 부분집합이면 정상일 수 있음)")
    L += ["", "주의: fold 가 적으면(적합에 1~3 fold) 계수·임계가 불안정합니다. 결합 F1 이 기준선보다 높은지는 fold 별로 보세요."]
    txt = "\n".join(L)
    print(txt)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    (out / "combine.md").write_text(txt + "\n", encoding="utf-8")
    (out / "combine.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
