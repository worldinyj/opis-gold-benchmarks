#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mac MLX Gemma 4 E4B QLoRA (lr2e5e2 s0/s1) 3-fold OOF: 엄격 LOFO 임계 전이 · 확률 보정 · 빈도사전 결합 분석.

모델 실행 없음. 입력: s0/s1 × fold_0..2 fp32 점수 파일 6개 + 골드 라벨(eval_gold.Gold).
정의는 기존 프로젝트와 동일:
  - logit p = logp_true - logp_false (fp32), p = p_weak
  - 앙상블(평균 p) = (p0+p1)/2, 앙상블(평균 logit) = sigmoid((d0+d1)/2)
  - 빈도사전 = fold_k 어댑터의 학습 사건(= cv_pool - fold_k, fold_3 포함)의 속성별 취약 비율 (combine_gold.py/eval_gold.py 와 동일)
  - AUC = 동점 평균순위 기반, micro F1 = 속성 행 합산, 판정 = score >= t
  - macro F1 = 골드 양성이 있는 속성별 F1 의 평균
  - sd(logit p) = 모집단 표준편차(ddof=0)
LOFO: 보류 fold k 를 평가할 때 임계·T·Platt·결합 계수는 j != k 두 fold 에서만 적합.
"""
from __future__ import annotations
import json, sys, math, datetime
from pathlib import Path
import numpy as np
from scipy.optimize import minimize

import argparse
import os

# 경로: 환경변수 REPO / SCORES / OUT 로 바꿀 수 있음(기본값은 박스 경로). 저장소 사본은 REPO=. 로 실행 가능.
REPO = Path(os.environ.get("REPO", "/workspace/ogb-push"))
sys.path.insert(0, str(REPO / "gold/qlora/gemma4-e4b/mac_mlx"))
import eval_gold as E  # noqa
import gold_source as G  # noqa

SCORES = Path(os.environ.get("SCORES", "/workspace/reports/qlora_report_v1_1/data/scores"))
OUT = Path(os.environ.get("OUT", "/workspace/reports/lofo_calibration"))
PRIOR_EPS = 0.03
EPS = 1e-12


def sigmoid(z):
    z = np.asarray(z, float)
    return np.where(z >= 0, 1 / (1 + np.exp(-np.abs(z))), np.exp(-np.abs(z)) / (1 + np.exp(-np.abs(z))))


def logit_clip(p, eps):
    p = np.clip(np.asarray(p, float), eps, 1 - eps)
    return np.log(p / (1 - p))


def auc(s, y):
    s = np.asarray(s, float); y = np.asarray(y, bool)
    pos, neg = s[y], s[~y]
    allv = np.concatenate([pos, neg]); o = np.argsort(allv, kind="stable"); r = np.empty(len(allv)); v = allv[o]; i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[j + 1] == v[i]:
            j += 1
        r[o[i:j + 1]] = (i + j) / 2 + 1; i = j + 1
    rp = r[:len(pos)].sum()
    return float((rp - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def prf_counts(dec, y):
    dec = np.asarray(dec, bool); y = np.asarray(y, bool)
    return int((dec & y).sum()), int((dec & ~y).sum()), int((~dec & y).sum())


def f1_from(tp, fp, fn):
    P = tp / (tp + fp) if tp + fp else 0.0
    R = tp / (tp + fn) if tp + fn else 0.0
    return (2 * P * R / (P + R) if P + R else 0.0), P, R


def macro_f1(dec, y, attr):
    dec = np.asarray(dec, bool); y = np.asarray(y, bool); attr = np.asarray(attr)
    fs = []
    for c in sorted(set(attr)):
        m = attr == c
        if y[m].sum() == 0:
            continue
        fs.append(f1_from(*prf_counts(dec[m], y[m]))[0])
    return float(np.mean(fs)) if fs else 0.0, len(fs)


def metrics_dec(dec, y, attr):
    tp, fp, fn = prf_counts(dec, y)
    f, P, R = f1_from(tp, fp, fn)
    mf, nsup = macro_f1(dec, y, attr)
    return {"f1": f, "precision": P, "recall": R, "macro_f1": mf, "macro_n": nsup,
            "tp": tp, "fp": fp, "fn": fn, "pred_weak": int(np.sum(dec))}


def candidates(s):
    u = np.unique(np.asarray(s, float))
    # 후보 임계: 각 고유 점수값(>= t 판정) + 모두 음성으로 만드는 값
    return np.r_[u, u[-1] + 1e-9]


def best_threshold(s, y, objective="f1", min_recall=None):
    """objective 최대 임계. 동점 구간이면 combine_gold.py 처럼 가운데 후보, 그 후보와 다음 고유값의 중간값."""
    s = np.asarray(s, float); y = np.asarray(y, bool)
    order = np.argsort(-s, kind="stable")
    ss, yy = s[order], y[order]
    tp = np.cumsum(yy); fp = np.cumsum(~yy); P = y.sum()
    prec = tp / np.maximum(tp + fp, 1); rec = tp / P
    if objective == "f1":
        val = 2 * tp / (tp + fp + P)
    elif objective == "f2":
        val = 5 * prec * rec / np.maximum(4 * prec + rec, 1e-12)
    else:
        raise ValueError(objective)
    last = np.r_[ss[1:] != ss[:-1], True]
    idx = np.where(last)[0]
    if min_recall is not None:
        idx_ok = idx[rec[idx] >= min_recall - 1e-12]
        if len(idx_ok) == 0:
            idx_ok = idx
        idx = idx_ok
    best = val[idx].max()
    ok = idx[val[idx] >= best - 1e-12]
    k = ok[len(ok) // 2]
    nxt = ss[k + 1] if k + 1 < len(ss) else ss[k] - 1.0
    return float((ss[k] + nxt) / 2), float(best)


def oracle_best(s, y):
    """합산 표본 내 최적 F1 과 최적 F1 을 내는 실제 점수값 범위(기록 문서 방식)."""
    s = np.asarray(s, float); y = np.asarray(y, bool)
    cand = np.unique(s)
    vals = []
    for t in cand:
        vals.append(f1_from(*prf_counts(s >= t, y))[0])
    vals = np.array(vals); m = vals.max(); ts = cand[vals >= m - 1e-12]
    return float(m), float(ts[0]), float(ts[-1])


def brier(p, y):
    return float(np.mean((np.asarray(p) - np.asarray(y, float)) ** 2))


def nll(p, y):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS); y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece(p, y, bins=10):
    p = np.asarray(p, float); y = np.asarray(y, float)
    edges = np.linspace(0, 1, bins + 1); e = 0.0
    for b in range(bins):
        m = (p >= edges[b]) & ((p < edges[b + 1]) if b < bins - 1 else (p <= edges[b + 1]))
        if m.any():
            e += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(e)


def fit_temperature(z, y):
    z = np.asarray(z, float); y = np.asarray(y, float)
    def obj(lt):
        T = np.exp(lt[0]); q = np.clip(sigmoid(z / T), EPS, 1 - EPS)
        return -np.mean(y * np.log(q) + (1 - y) * np.log(1 - q))
    r = minimize(obj, [0.0], method="Nelder-Mead", options={"xatol": 1e-8, "fatol": 1e-12, "maxiter": 2000})
    return float(np.exp(r.x[0]))


def fit_platt(z, y, l2=1e-3):
    """sigmoid(a*z + b) NLL + l2*(a^2)/2 (약한 L2)."""
    z = np.asarray(z, float); y = np.asarray(y, float)
    def obj(w):
        q = np.clip(sigmoid(w[0] * z + w[1]), EPS, 1 - EPS)
        return -np.mean(y * np.log(q) + (1 - y) * np.log(1 - q)) + 0.5 * l2 * w[0] ** 2
    r = minimize(obj, [1.0, 0.0], method="BFGS")
    return float(r.x[0]), float(r.x[1])


def fit_lr(X, y, C=1.0):
    """표준화 로지스틱 회귀. 목적 = 평균 NLL + ||w||^2/(2*C*n). 절편 무규제. 원래 척도 (coef, b)."""
    X = np.asarray(X, float); n = len(X)
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = np.c_[np.ones(n), (X - mu) / sd]
    yy = np.asarray(y, float); lam = 1.0 / (C * n)

    def obj(w):
        zz = Z @ w
        ll = np.mean(np.logaddexp(0, zz) - yy * zz)
        g = Z.T @ (sigmoid(zz) - yy) / n
        reg = 0.5 * lam * np.sum(w[1:] ** 2)
        g = g + lam * np.r_[0.0, w[1:]]
        return ll + reg, g
    r = minimize(obj, np.zeros(Z.shape[1]), jac=True, method="L-BFGS-B")
    w = r.x
    coef = w[1:] / sd
    b = w[0] - (coef * mu).sum()
    return coef, float(b)


# ------------------------------------------------------------------ 데이터 적재
def load():
    gold = E.Gold(REPO)
    rows = []
    data = {s: {} for s in ("s0", "s1")}
    for k in range(3):
        for s in ("s0", "s1"):
            preds = E.load_preds([str(SCORES / f"single_s2048_sample_v2_inf_bal_lr2e5e2{s}-fold_{k}-score-fold_{k}-fp32.jsonl")])
            d = {}
            for cid in gold.cases(f"fold_{k}"):
                pa = {a["attribute"]: a for a in preds[cid]["attributes"]}
                for code, g in gold.attr_gold(cid).items():
                    a = pa[code]
                    d[(cid, code)] = (float(a["p_weak"]), float(a["logp_true"]) - float(a["logp_false"]), bool(g))
            data[s][k] = d
    prior, prior_strict = {}, {}
    for k in range(3):
        tr = G.split_cases(gold.splits, f"fold_{k}")[0]
        rates = gold.weak_rates(tr)
        # 엄격판: 적합 fold j 의 사전이 보류 fold k 라벨을 보지 않도록, j 의 학습 사건에서 보류 fold 사건을 뺀 비율 (뒤에서 fold 별로 계산)
        prior[k] = {}
        for cid in gold.cases(f"fold_{k}"):
            for code in gold.attr_gold(cid):
                prior[k][(cid, code)] = float(rates[code])
    keys = [(k, q) for k in range(3) for q in sorted(data["s0"][k])]
    fold = np.array([k for k, q in keys]); case = np.array([q[0] for k, q in keys]); attr = np.array([q[1] for k, q in keys])
    y = np.array([data["s0"][k][q][2] for k, q in keys])
    for k in range(3):
        assert all(data["s0"][k][q][2] == data["s1"][k][q][2] for q in data["s0"][k])
    p0 = np.array([data["s0"][k][q][0] for k, q in keys]); d0 = np.array([data["s0"][k][q][1] for k, q in keys])
    p1 = np.array([data["s1"][k][q][0] for k, q in keys]); d1 = np.array([data["s1"][k][q][1] for k, q in keys])
    pr = np.array([prior[k][q] for k, q in keys])
    # 엄격 사전: (보류 fold h, 행의 fold j) 별 비율. h == j 이면 기존 정의와 같음.
    strict = {}
    for h in range(3):
        held = set(gold.cases(f"fold_{h}"))
        for j in range(3):
            tr = [c for c in G.split_cases(gold.splits, f"fold_{j}")[0] if c not in held]
            strict[(h, j)] = gold.weak_rates(tr)
    return dict(fold=fold, case=case, attr=attr, y=y, p0=p0, d0=d0, p1=p1, d1=d1, prior=pr, keys=keys, strict=strict, gold=gold)


def strict_prior_for(D, h):
    """보류 fold h 기준 엄격 사전 벡터: 행 fold j 에 대해 j 학습사건 - fold h 사건."""
    out = np.empty(len(D["y"]))
    for i, (k, q) in enumerate(D["keys"]):
        out[i] = D["strict"][(h, k)][q[1]]
    return out


def fold_aucs(score, y, fold):
    return [auc(score[fold == k], y[fold == k]) for k in range(3)]


def prob_metrics(p, y, fold, d=None):
    fa = fold_aucs(p, y, fold)
    out = {"pooled_auc": auc(p, y), "fold_auc": fa, "mean_fold_auc": float(np.mean(fa)),
           "brier": brier(p, y), "nll": nll(p, y), "ece10": ece(p, y)}
    if d is not None:
        out["sd_logit"] = float(np.std(d))
        out["sd_logit_fold"] = [float(np.std(d[fold == k])) for k in range(3)]
    return out


def lofo_threshold(score, y, fold, attr, objective="f1", min_recall=None):
    """score 는 확률이 아니어도 됨(단조). 반환: 보류 fold 별 임계, 보류 판정 합산."""
    dec = np.zeros(len(y), bool); thrs = []; per_fold = []
    for k in range(3):
        tr = fold != k; te = fold == k
        t, _ = best_threshold(score[tr], y[tr], objective, min_recall)
        thrs.append(t)
        dec[te] = score[te] >= t
        per_fold.append(metrics_dec(dec[te], y[te], attr[te]))
    m = metrics_dec(dec, y, attr)
    m.update({"thresholds": thrs, "per_fold": per_fold, "thr_range": float(max(thrs) - min(thrs)),
              "thr_sd": float(np.std(thrs))})
    return m, dec


def fixed_threshold(score, y, fold, attr, t=0.5):
    dec = score >= t
    m = metrics_dec(dec, y, attr)
    m["per_fold"] = [metrics_dec(dec[fold == k], y[fold == k], attr[fold == k]) for k in range(3)]
    return m, dec


def case_bootstrap(decs: dict, y, case, n_boot=2000, seed=0):
    """사건 단위 부트스트랩. 각 판정의 F1 과 기준 대비 차이 CI."""
    rng = np.random.default_rng(seed)
    cases = np.unique(case); idx_by = {c: np.where(case == c)[0] for c in cases}
    names = list(decs)
    vals = {n: [] for n in names}
    for _ in range(n_boot):
        samp = rng.choice(cases, len(cases))
        ii = np.concatenate([idx_by[c] for c in samp])
        for n in names:
            vals[n].append(f1_from(*prf_counts(decs[n][ii], y[ii]))[0])
    return {n: np.array(v) for n, v in vals.items()}, len(cases)


def ci(a):
    return [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))]


def r6(o):
    if isinstance(o, dict):
        return {k: r6(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [r6(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return round(float(o), 6)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, np.ndarray):
        return r6(o.tolist())
    return o


def main():
    D = load()
    y, fold, attr, case = D["y"], D["fold"], D["attr"], D["case"]
    p0, d0, p1, d1, pr = D["p0"], D["d0"], D["p1"], D["d1"], D["prior"]
    res = {"generated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M KST"),
           "n": int(len(y)), "weak": int(y.sum()), "n_cases": int(len(set(case))),
           "fold_sizes": {f"fold_{k}": {"n": int((fold == k).sum()), "weak": int(y[fold == k].sum())} for k in range(3)}}
    mp = (p0 + p1) / 2
    ml = (d0 + d1) / 2
    scores = {
        "prior": (pr, logit_clip(pr, PRIOR_EPS)),
        "s0": (p0, d0),
        "s1": (p1, d1),
        "ens_mean_p": (mp, logit_clip(mp, 1e-300)),
        "ens_mean_logit": (sigmoid(ml), ml),
    }
    # ---------------- 1. 기준선 재현
    base = {}
    for n, (p, d) in scores.items():
        m = prob_metrics(p, y, fold, d)
        f, _ = fixed_threshold(p, y, fold, attr, 0.5)
        ob, t1, t2 = oracle_best(p, y)
        m.update({"f1_at_0.5": f, "oracle_best_f1": ob, "oracle_thr_range": [t1, t2]})
        base[n] = m
    res["baseline"] = base

    # ---------------- 2. LOFO 임계 전이
    thr_res = {}; decs = {}
    for n in ("s0", "s1", "ens_mean_p", "ens_mean_logit", "prior"):
        p, d = scores[n]
        fx, dfix = fixed_threshold(p, y, fold, attr, 0.5)
        lo, dlo = lofo_threshold(p, y, fold, attr, "f1")
        hr, dhr = lofo_threshold(p, y, fold, attr, "f1", min_recall=0.75)
        f2, df2 = lofo_threshold(p, y, fold, attr, "f2")
        ob, t1, t2 = oracle_best(p, y)
        # fold 별 표본 내 최적 임계(참고)
        in_fold = []
        for k in range(3):
            t, _ = best_threshold(p[fold == k], y[fold == k]); in_fold.append(t)
        thr_res[n] = {"fixed_0.5": fx, "lofo_f1": lo, "lofo_f1_recall75": hr, "lofo_f2": f2,
                      "oracle_best_f1": ob, "oracle_thr_range": [t1, t2], "in_fold_opt_thresholds": in_fold,
                      "optimism_gap_oracle_minus_lofo": ob - lo["f1"],
                      "delta_lofo_minus_fixed": lo["f1"] - fx["f1"]}
        decs[f"{n}|fixed"] = dfix; decs[f"{n}|lofo"] = dlo; decs[f"{n}|hr75"] = dhr; decs[f"{n}|f2"] = df2
    res["threshold_transfer"] = thr_res

    # ---------------- 3. LOFO 확률 보정
    cal_inputs = {"s0": d0, "s1": d1, "ens_mean_logit": ml, "ens_mean_p": logit_clip(mp, 1e-300)}
    cal = {}
    for n, z in cal_inputs.items():
        entry = {}
        raw_p = sigmoid(z)
        variants = {"raw": (raw_p, z, {})}
        for meth in ("temperature", "platt"):
            pc = np.empty(len(y)); zc = np.empty(len(y)); params = []
            for k in range(3):
                tr = fold != k; te = fold == k
                if meth == "temperature":
                    T = fit_temperature(z[tr], y[tr]); zz = z[te] / T; params.append({"T": T})
                else:
                    a, b = fit_platt(z[tr], y[tr]); zz = a * z[te] + b; params.append({"a": a, "b": b})
                zc[te] = zz; pc[te] = sigmoid(zz)
            variants[meth] = (pc, zc, {"params_by_heldout_fold": params})
        for meth, (pc, zc, extra) in variants.items():
            m = prob_metrics(pc, y, fold, zc)
            fx, dfix = fixed_threshold(pc, y, fold, attr, 0.5)
            lo, dlo = lofo_threshold(pc, y, fold, attr, "f1")
            hr, dhr = lofo_threshold(pc, y, fold, attr, "f1", min_recall=0.75)
            m.update(extra)
            m.update({"f1_at_0.5": fx, "lofo_f1_threshold": lo, "lofo_f1_recall75": hr})
            entry[meth] = m
            decs[f"{n}|{meth}|fixed"] = dfix; decs[f"{n}|{meth}|lofo"] = dlo; decs[f"{n}|{meth}|hr75"] = dhr
        cal[n] = entry
    res["calibration"] = cal

    # ---------------- 4. LOFO 결합
    lp = logit_clip(pr, PRIOR_EPS)
    combos = {
        "logit_s0+logit_s1": lambda h: np.c_[d0, d1],
        "logit_s0+logit_s1+logit_prior": lambda h: np.c_[d0, d1, lp],
        "mean_logit+logit_prior": lambda h: np.c_[ml, lp],
        "logit_mean_p+logit_prior": lambda h: np.c_[logit_clip(mp, 1e-300), lp],
        "s0_logit+logit_prior": lambda h: np.c_[d0, lp],
        "logit_s0+logit_s1+logit_prior_strict": lambda h: np.c_[d0, d1, logit_clip(strict_prior_for(D, h), PRIOR_EPS)],
        "mean_logit+logit_prior_strict": lambda h: np.c_[ml, logit_clip(strict_prior_for(D, h), PRIOR_EPS)],
    }
    comb = {}
    for C in (0.1, 1.0, 10.0):
        for cname, fn in combos.items():
            zc = np.empty(len(y)); weights = []
            for k in range(3):
                X = fn(k)
                tr = fold != k; te = fold == k
                coef, b = fit_lr(X[tr], y[tr], C=C)
                zc[te] = X[te] @ coef + b
                weights.append({"heldout": k, "coef": [float(c) for c in coef], "intercept": b})
            pc = sigmoid(zc)
            m = prob_metrics(pc, y, fold, zc)
            fx, dfix = fixed_threshold(pc, y, fold, attr, 0.5)
            lo, dlo = lofo_threshold(pc, y, fold, attr, "f1")
            hr, dhr = lofo_threshold(pc, y, fold, attr, "f1", min_recall=0.75)
            f2, df2 = lofo_threshold(pc, y, fold, attr, "f2")
            m.update({"C": C, "weights_by_heldout_fold": weights, "f1_at_0.5": fx, "lofo_f1_threshold": lo,
                      "lofo_f1_recall75": hr, "lofo_f2": f2})
            comb[f"{cname}|C={C}"] = m
            decs[f"{cname}|C={C}|fixed"] = dfix; decs[f"{cname}|C={C}|lofo"] = dlo; decs[f"{cname}|C={C}|hr75"] = dhr
    res["combine"] = comb


    # ---------------- 5. 최종 운영 파라미터 (3 fold 전체 OOF 로 적합 → 봉인 test 적용용)
    final = {}
    for n, z in cal_inputs.items():
        T = fit_temperature(z, y)
        a_, b_ = fit_platt(z, y)
        e = {"temperature_T": T, "platt_a": a_, "platt_b": b_}
        for lab, zz in (("raw", z), ("temperature", z / T), ("platt", a_ * z + b_)):
            pp = sigmoid(zz)
            e[f"{lab}_thr_f1"] = best_threshold(pp, y, "f1")[0]
            e[f"{lab}_thr_f1_recall75"] = best_threshold(pp, y, "f1", 0.75)[0]
            e[f"{lab}_thr_f2"] = best_threshold(pp, y, "f2")[0]
        final[n] = e
    for n in ("ens_mean_p",):
        p = scores[n][0]
        final[n].update({"raw_p_thr_f1": best_threshold(p, y, "f1")[0], "raw_p_thr_f1_recall75": best_threshold(p, y, "f1", 0.75)[0]})
    fin_combos = {
        "logit_s0+logit_s1": np.c_[d0, d1],
        "logit_s0+logit_s1+logit_prior": np.c_[d0, d1, lp],
        "mean_logit+logit_prior": np.c_[ml, lp],
        "logit_mean_p+logit_prior": np.c_[logit_clip(mp, 1e-300), lp],
        "s0_logit+logit_prior": np.c_[d0, lp],
    }
    for C in (0.1, 1.0, 10.0):
        for cname, X in fin_combos.items():
            coef, b = fit_lr(X, y, C=C)
            zz = X @ coef + b; pp = sigmoid(zz)
            final[f"{cname}|C={C}"] = {"coef": [float(c) for c in coef], "intercept": b,
                                    "thr_f1": best_threshold(pp, y, "f1")[0],
                                    "thr_f1_recall75": best_threshold(pp, y, "f1", 0.75)[0],
                                    "thr_f2": best_threshold(pp, y, "f2")[0],
                                    "in_sample_auc": auc(pp, y), "note": "표본 내 적합값(낙관적). 기대 성능은 LOFO 값 사용"}
    res["final_fit_all_oof"] = final

    # ---------------- 부트스트랩 (사건 단위)
    bs, nc = case_bootstrap(decs, y, case)
    boot = {"n_cases": nc, "n_boot": 2000, "f1_ci95": {n: ci(v) for n, v in bs.items()}}
    ref = "ens_mean_p|fixed"
    boot["delta_vs_ens_mean_p_fixed"] = {n: {"delta": float(f1_from(*prf_counts(decs[n], y))[0] - f1_from(*prf_counts(decs[ref], y))[0]),
                                          "ci95": ci(bs[n] - bs[ref])} for n in bs}
    res["bootstrap"] = boot
    # 판정 저장(재현용)
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez(OUT / "lofo_decisions.npz", **{k.replace("|", "__"): v for k, v in decs.items()}, y=y, fold=fold)
    (OUT / "lofo_calibration_results.json").write_text(json.dumps(r6(res), ensure_ascii=False, indent=1), encoding="utf-8")
    print("saved", OUT / "lofo_calibration_results.json")


if __name__ == "__main__":
    main()
