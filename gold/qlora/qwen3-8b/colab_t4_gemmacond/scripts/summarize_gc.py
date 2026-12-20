#!/usr/bin/env python3
"""점수 파일 요약 + Gemma(같은 조건)와 비교. GPU 불필요.

  python scripts/summarize_gc.py --root <작업폴더> [--fold fold_0] [--out logs/summary_fold_0.json]

비교 집합
  - 196건: Gemma fold_0 valid 전체(같은 조건 직접 비교)
  - 183건: 그중 T-A valid와 겹치는 행(이전 Qwen·EXAONE T-A 학습 체크포인트의 BM25만 점수와 비교)
지표: AUC, F1@0.5(TP/FP/FN), 최적 F1, 그리고 Gemma와의 F1@0.5·AUC 차이의 사건 단위 bootstrap 95% 구간(2000회, seed 0).
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gc_lib as C  # noqa: E402

HERE = Path(__file__).resolve().parent.parent


def load_scores(path):
    out = {}
    for d in C.read_jsonl(path):
        for a in d["attributes"]:
            out[f"{d['case_id']}|{a['attribute']}"] = float(a["p_weak"])
    return out


def stats(keys, p, lab):
    y = np.array([lab[k] for k in keys], dtype=bool)
    s = np.array([p[k] for k in keys])
    f1, pr, rc, tp, fp, fn = C.prf(s >= 0.5, y)
    _, bf = C.best_threshold(s, y)
    return {"n": len(keys), "weak": int(y.sum()), "auc": C.auc_rank(s[y], s[~y]), "f1_05": f1,
            "tp": tp, "fp": fp, "fn": fn, "best_f1": bf}


def paired_boot(keys, pa, pb, lab, n=2000, seed=0):
    """사건 단위 재표집. (A−B) F1@0.5 와 AUC 차이의 95% 구간."""
    cases = sorted({k.split("|")[0] for k in keys})
    by = {c: [k for k in keys if k.startswith(c + "|")] for c in cases}
    rng = np.random.RandomState(seed)
    df, da = [], []
    for _ in range(n):
        ks = [k for c in rng.choice(cases, len(cases)) for k in by[c]]
        a, b = stats(ks, pa, lab), stats(ks, pb, lab)
        df.append(a["f1_05"] - b["f1_05"])
        if a["auc"] is not None and b["auc"] is not None:
            da.append(a["auc"] - b["auc"])
    q = lambda v: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]
    return {"f1_diff_ci": q(df), "auc_diff_ci": q(da)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--fold", default="fold_0")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    root = Path(a.root)
    lab = {f"{m['case_id']}|{m['attributes'][0]}": bool(m["labels"][0])
           for m in C.read_jsonl(root / "data" / C.VARIANT / a.fold / "meta_valid.jsonl")}
    keys196 = sorted(lab)
    refs = json.load(open(HERE / "refs" / "prev_ta_models_bm25only_183.json", encoding="utf-8"))
    keys183 = sorted(set(refs["ta_valid_keys"]) & set(lab))

    runs = {}
    if a.fold == "fold_0":
        runs["Gemma4-E4B QAT s0 (Colab, 같은 조건)"] = load_scores(HERE / "refs" / "gemma4-e4b_qat_colab_s0-fold_0.jsonl")
    for f in sorted((root / "preds").glob(f"*-score-{a.fold}-fp32.jsonl")):
        sc = load_scores(f)
        if set(keys196) <= set(sc):
            runs[f.name.replace(f"-score-{a.fold}-fp32.jsonl", "")] = sc
        else:
            print(f"[건너뜀] 덜 끝난 점수 파일: {f.name} ({len(set(keys196) & set(sc))}/{len(keys196)})")
    prev = {f"(이전 T-A 학습) {k}": v for k, v in refs["scores"].items()}

    res = {"fold": a.fold, "profile": C.PROFILE_NAME, "n196": {}, "n183": {}, "vs_gemma": {}}
    print(f"\n== {a.fold} valid {len(keys196)}건(Gemma 조건 전체) ==")
    for n, sc in runs.items():
        r = stats(keys196, sc, lab); res["n196"][n] = r
        print(f"{n:60s} AUC {r['auc']:.3f}  F1@0.5 {r['f1_05']:.3f} ({r['tp']}/{r['fp']}/{r['fn']})  최적F1 {r['best_f1']:.3f}")
    if keys183:
        print(f"\n== 그중 T-A valid와 겹치는 {len(keys183)}건 ==")
        for n, sc in {**runs, **prev}.items():
            r = stats(keys183, sc, lab); res["n183"][n] = r
            print(f"{n:60s} AUC {r['auc']:.3f}  F1@0.5 {r['f1_05']:.3f} ({r['tp']}/{r['fp']}/{r['fn']})  최적F1 {r['best_f1']:.3f}")
    gname = next((n for n in runs if n.startswith("Gemma")), None)
    if gname:
        print(f"\n== Gemma 대비 차이(196건, 사건 단위 bootstrap 95%) ==")
        for n, sc in runs.items():
            if n == gname:
                continue
            b = paired_boot(keys196, sc, runs[gname], lab); res["vs_gemma"][n] = b
            r, g = res["n196"][n], res["n196"][gname]
            print(f"{n:60s} F1 차 {r['f1_05']-g['f1_05']:+.3f} [{b['f1_diff_ci'][0]:+.3f}, {b['f1_diff_ci'][1]:+.3f}]  "
                  f"AUC 차 {r['auc']-g['auc']:+.3f} [{b['auc_diff_ci'][0]:+.3f}, {b['auc_diff_ci'][1]:+.3f}]")
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        json.dump(res, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"\n→ {a.out}")


if __name__ == "__main__":
    main()
