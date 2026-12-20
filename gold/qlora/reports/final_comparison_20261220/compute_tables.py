#!/usr/bin/env python3
"""최종 비교 보고서의 모든 성능 수치를 data/scores.json(사건·속성별 정답과 확률)에서 계산한다. 표준 라이브러리만 사용.

  python3 compute_tables.py   → data/summary.json 과 화면 출력. 임계값 0.5 고정, 사건 단위 재표집 2,000회(seed 0)
"""
import itertools, json, random
from pathlib import Path

HERE = Path(__file__).resolve().parent


def stats(rows):
    pos = [p for y, p in rows if y]; neg = [p for y, p in rows if not y]
    tp = sum(p >= .5 for p in pos); fp = sum(p >= .5 for p in neg); fn = len(pos) - tp
    auc = sum((a > b) + .5 * (a == b) for a in pos for b in neg) / (len(pos) * len(neg)) if pos and neg else None
    return {"auc": auc, "f1": 2 * tp / max(1, 2 * tp + fp + fn), "tp": tp, "fp": fp, "fn": fn,
            "precision": tp / max(1, tp + fp), "recall": tp / max(1, len(pos))}


def ci(v):
    v = sorted(x for x in v if x is not None)
    return [v[int(.025 * len(v))], v[int(.975 * len(v)) - 1]]


res = {}
for cond, models in json.load(open(HERE / "data/scores.json", encoding="utf-8")).items():
    first = next(iter(models.values())); cases = sorted({k.split("|")[0] for k in first})
    by = {n: {c: [v for k, v in m.items() if k.startswith(c + "|")] for c in cases} for n, m in models.items()}
    rng = random.Random(0); boot = {n: [] for n in models}
    for _ in range(2000):
        pick = rng.choices(cases, k=len(cases))
        for n in models:
            boot[n].append(stats([r for c in pick for r in by[n][c]]))
    out = {"n": len(first), "weak": sum(v[0] for v in first.values()), "cases": len(cases), "models": {}, "diff": {}, "drop_one_case_auc": {}}
    print(f"\n== {cond}: {out['n']}건, 취약 {out['weak']}, 사건 {out['cases']}, 모두 취약으로 판정하면 F1 {2*out['weak']/(out['n']+out['weak']):.3f}")
    for n, m in models.items():
        s = stats(list(m.values())); s["auc_ci"], s["f1_ci"] = ci([b["auc"] for b in boot[n]]), ci([b["f1"] for b in boot[n]]); out["models"][n] = s
        print(f"{n:10s} AUC {s['auc']:.3f} ({s['auc_ci'][0]:.3f}~{s['auc_ci'][1]:.3f}) F1 {s['f1']:.3f} ({s['f1_ci'][0]:.3f}~{s['f1_ci'][1]:.3f}) P {s['precision']:.3f} R {s['recall']:.3f} {s['tp']}/{s['fp']}/{s['fn']}")
    pairs = list(itertools.combinations([n for n in models if "기본" not in n], 2)) + [(n, n + " 기본") for n in models if n + " 기본" in models]
    for a, b in pairs:
        d = {}
        for k in ("auc", "f1"):
            d[k] = out["models"][a][k] - out["models"][b][k]
            d[k + "_ci"] = ci([x[k] - y[k] for x, y in zip(boot[a], boot[b]) if x[k] is not None and y[k] is not None])
        out["diff"][f"{a} - {b}"] = d
        print(f"  {a} − {b}: AUC {d['auc']:+.3f} ({d['auc_ci'][0]:+.3f}~{d['auc_ci'][1]:+.3f}) F1 {d['f1']:+.3f} ({d['f1_ci'][0]:+.3f}~{d['f1_ci'][1]:+.3f})")
    for c in cases:
        out["drop_one_case_auc"][c] = {n: stats([r for x in cases if x != c for r in by[n][x]])["auc"] for n in models if "기본" not in n}
    print("  사건 하나 제외 시 AUC 순서:", sorted({" > ".join(sorted(v, key=v.get, reverse=True)) for v in out["drop_one_case_auc"].values()}))
    res[cond] = out
json.dump(res, open(HERE / "data/summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
