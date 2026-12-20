#!/usr/bin/env python3
"""2단계 세 모델 test 채점의 재현 확인(check)과 비교표(report). GPU 불필요.

  python scripts/stage2_test.py check  --ref refs/<valid 점수>.jsonl --new preds/<...-check-fp32.jsonl>
  python scripts/stage2_test.py report --root <작업폴더> --out logs/summary_test.json [--boot 2000]

check : valid 사건 일부를 다시 채점한 값이 이미 기록한 값과 맞는지 본다. 어댑터·기반 모델·환경이 잘못되면 여기서 멈춘다.
report: test 207건. 임계값 0.5 고정. 최적 임계값은 계산하지 않는다(test로 고르지 않기 위해).
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gc_lib as C  # noqa: E402
import summarize_gc as Z  # noqa: E402

# 이름: (GC_PROFILE, 학습 이름의 tag-prefix)
MODELS = {"Gemma4-E4B QAT s0": ("gemma4-e4b", "colab_qat_lr2e5e2"),
          "EXAONE-3.5-7.8B s0": ("exaone3.5-7.8b", "colab_exaone3.5-7.8b_lr2e5e2"),
          "Qwen3-8B s0": ("qwen3-8b", "colab_qwen3-8b_lr2e5e2")}
MAX_MEAN, MAX_ONE = 0.02, 0.10   # |p_weak 차이|의 평균·최대 허용값(같은 어댑터라도 torch 버전·fp16 때문에 조금 다를 수 있음)


def check(a):
    ref, new = Z.load_scores(a.ref), Z.load_scores(a.new)
    cases = {k.split("|")[0] for k in new}
    want = {k for k in ref if k.split("|")[0] in cases}
    if not new or set(new) != want:
        sys.exit(f"재현 확인 실패: 속성 목록이 다릅니다({len(new)}개, 기대 {len(want)}개)")
    d = np.array([abs(new[k] - ref[k]) for k in sorted(want)])
    flip = sum((new[k] >= 0.5) != (ref[k] >= 0.5) for k in want)
    print(f"재현 확인: {sorted(cases)} {len(d)}속성, |p 차이| 평균 {d.mean():.4f} 최대 {d.max():.4f}, 판정이 바뀐 속성 {flip}개")
    if not (d.mean() <= MAX_MEAN and d.max() <= MAX_ONE):   # NaN 도 실패로 본다
        sys.exit(f"재현 확인 실패: 허용값(평균 {MAX_MEAN}, 최대 {MAX_ONE})을 넘었습니다. test를 채점하지 않습니다.")
    print("REPRO OK")


def one_boot(keys, p, lab, n, seed=0):
    cases = sorted({k.split("|")[0] for k in keys})
    by = {c: [k for k in keys if k.startswith(c + "|")] for c in cases}
    rng = np.random.RandomState(seed)
    rs = [Z.stats([k for c in rng.choice(cases, len(cases)) for k in by[c]], p, lab) for _ in range(n)]
    q = lambda v: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]
    return {"auc_ci": q([r["auc"] for r in rs if r["auc"] is not None]), "f1_ci": q([r["f1_05"] for r in rs])}


def report(a):
    root = Path(a.root)
    lab = {f"{m['case_id']}|{m['attributes'][0]}": bool(m["labels"][0])
           for m in C.read_jsonl(root / "data" / C.VARIANT / "fold_0" / "meta_test.jsonl")}
    keys = sorted(lab)
    P = {}
    for n, (_, tag) in MODELS.items():
        f = root / "preds" / C.score_filename(0, "fold_0", tag).replace("-fp32.jsonl", "-test-fp32.jsonl")
        P[n] = Z.load_scores(f)
        bad = [k for k in keys if not np.isfinite(P[n].get(k, np.nan))]
        if bad or set(P[n]) != set(keys):
            sys.exit(f"{n}: 점수가 빠졌거나 잘못된 속성 {len(bad)}개. 비교표를 만들지 않습니다.")
    res = {"split": "test", "threshold": 0.5, "models": {}, "diff": {}, "per_case": {}}
    print(f"\n== test {len(keys)}건(취약 {sum(lab.values())}, 사건 {len({k.split('|')[0] for k in keys})}) 임계값 0.5 ==")
    for n, p in P.items():
        r = Z.stats(keys, p, lab)
        r.pop("best_f1")
        r.update(precision=r["tp"] / max(1, r["tp"] + r["fp"]), recall=r["tp"] / max(1, r["tp"] + r["fn"]), **one_boot(keys, p, lab, a.boot))
        res["models"][n] = r
        print(f"{n:22s} AUC {r['auc']:.3f} [{r['auc_ci'][0]:.3f}, {r['auc_ci'][1]:.3f}]  F1 {r['f1_05']:.3f} [{r['f1_ci'][0]:.3f}, {r['f1_ci'][1]:.3f}]  "
              f"정밀도 {r['precision']:.3f} 재현율 {r['recall']:.3f}  맞힘/오탐/놓침 {r['tp']}/{r['fp']}/{r['fn']}")
    print("\n== 짝지은 차이(사건 단위 bootstrap 95%) ==")
    ns = list(P)
    for i, x in enumerate(ns):
        for y in ns[i + 1:]:
            b = Z.paired_boot(keys, P[x], P[y], lab, n=a.boot)
            rx, ry = res["models"][x], res["models"][y]
            b.update(auc_diff=rx["auc"] - ry["auc"], f1_diff=rx["f1_05"] - ry["f1_05"])
            res["diff"][f"{x} − {y}"] = b
            print(f"{x} − {y}: AUC {b['auc_diff']:+.3f} [{b['auc_diff_ci'][0]:+.3f}, {b['auc_diff_ci'][1]:+.3f}]  "
                  f"F1 {b['f1_diff']:+.3f} [{b['f1_diff_ci'][0]:+.3f}, {b['f1_diff_ci'][1]:+.3f}]")
    print("\n== 사건별 AUC ==")
    for c in sorted({k.split("|")[0] for k in keys}):
        ks = [k for k in keys if k.startswith(c + "|")]
        res["per_case"][c] = {n: Z.stats(ks, p, lab)["auc"] for n, p in P.items()}
        print(c, f"{len(ks)}건 취약 {sum(lab[k] for k in ks)}", {n: round(v, 3) for n, v in res["per_case"][c].items() if v is not None})
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    json.dump(res, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("TEST REPORT OK")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    c = sp.add_parser("check"); c.add_argument("--ref", required=True); c.add_argument("--new", required=True)
    r = sp.add_parser("report"); r.add_argument("--root", required=True); r.add_argument("--out", required=True); r.add_argument("--boot", type=int, default=2000)
    a = ap.parse_args()
    (check if a.cmd == "check" else report)(a)
