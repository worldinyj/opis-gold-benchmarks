"""채점 지표(순수 파이썬, torch 불필요): AUC, P/R/F1, 사건 단위 bootstrap."""
import random


def auc(scores, labels):
    """Mann-Whitney U 기반 AUC(동점은 평균 순위)."""
    pairs = sorted(zip(scores, labels))
    ranks = [0.0] * len(pairs)
    i = 0
    while i < len(pairs):
        j = i
        while j + 1 < len(pairs) and pairs[j + 1][0] == pairs[i][0]:
            j += 1
        for k in range(i, j + 1):
            ranks[k] = (i + j) / 2 + 1
        i = j + 1
    npos = sum(labels)
    nneg = len(labels) - npos
    if npos == 0 or nneg == 0:
        return float("nan")
    rpos = sum(r for r, (_, y) in zip(ranks, pairs) if y)
    return (rpos - npos * (npos + 1) / 2) / (npos * nneg)


def prf(preds, labels):
    tp = sum(p and y for p, y in zip(preds, labels))
    fp = sum(p and not y for p, y in zip(preds, labels))
    fn = sum((not p) and y for p, y in zip(preds, labels))
    pr = tp / (tp + fp) if tp + fp else 0.0
    rc = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * pr * rc / (pr + rc) if pr + rc else 0.0
    return pr, rc, f1


def metrics(rows, thr, n_boot=1000, seed=42):
    s = [r["p_weak"] for r in rows]
    y = [r["label"] for r in rows]
    p, r, f = prf([x >= thr for x in s], y)
    best = max(((prf([x >= t for x in s], y)[2], t) for t in sorted(set(s))), default=(0.0, None))
    # 사건 단위 bootstrap
    by_case = {}
    for row in rows:
        by_case.setdefault(row["case_id"], []).append(row)
    cases = sorted(by_case)
    rng = random.Random(seed)
    boots = []
    for _ in range(n_boot):
        sample = [row for c in (rng.choice(cases) for _ in cases) for row in by_case[c]]
        boots.append(prf([x["p_weak"] >= thr for x in sample], [x["label"] for x in sample])[2])
    boots.sort()
    return {
        "n": len(rows),
        "positives": sum(y),
        "threshold": thr,
        "precision": round(p, 4),
        "recall": round(r, 4),
        "micro_f1": round(f, 4),
        "f1_ci95": [round(boots[int(0.025 * n_boot)], 4), round(boots[int(0.975 * n_boot) - 1], 4)],
        "auc": round(auc(s, y), 4),
        "sweep_best_f1": round(best[0], 4),
        "sweep_best_thr": best[1],
        "predicted_positive": sum(x >= thr for x in s),
    }
