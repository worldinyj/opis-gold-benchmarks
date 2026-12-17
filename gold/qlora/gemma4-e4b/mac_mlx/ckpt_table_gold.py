#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""체크포인트별 판정 품질 표. 검증 손실이 아니라 p_weak AUC / F1 로 체크포인트를 고른다.

  python ckpt_table_gold.py --base results/ckscore/base --out results/ckscore/table.md  ck48=results/ckscore/ck48 ck96=... final=...

각 항목은 eval_gold.py --sweep 결과 폴더(metrics.json). 기준(base)이 있으면 같은 부분집합으로 채점한 값이어야 한다.
추천: AUC 가 가장 높은 체크포인트(동률이면 최적 F1). 기준 AUC 에 못 미치면 하이브리드(판정=기본 모델, 근거=어댑터)를 권한다."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def load(p: str) -> dict | None:
    f = Path(p) / "metrics.json" if Path(p).is_dir() else Path(p)
    if not f.exists():
        return None
    sw = json.loads(f.read_text(encoding="utf-8")).get("sweep")
    return sw


def row(name: str, sw: dict) -> dict:
    at = sw.get("at", {}).get("0.5") or {}
    b = sw["best"]
    return {"name": name, "auc": sw["auc"], "n": sw["n"], "n_weak": sw["n_weak"],
            "f1_at_05": at.get("f1"), "p_at_05": at.get("precision"), "r_at_05": at.get("recall"),
            "best_f1": b["f1"], "best_thr": b["threshold"], "best_p": b["precision"], "best_r": b["recall"]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", help="기본 모델(어댑터 없음) 점수화 결과 폴더(같은 부분집합)")
    ap.add_argument("--out")
    ap.add_argument("items", nargs="+", help="이름=폴더")
    a = ap.parse_args()
    rows, miss = [], []
    base = None
    if a.base:
        sw = load(a.base)
        base = row("base(어댑터 없음)", sw) if sw else None
        if not sw:
            miss.append(a.base)
    for it in a.items:
        name, _, path = it.partition("=")
        sw = load(path)
        if sw:
            rows.append(row(name, sw))
        else:
            miss.append(path)
    f = lambda x: "-" if x is None else (f"{x:.4f}" if isinstance(x, float) else str(x))
    lines = ["| 체크포인트 | AUC | F1@0.5 (P/R) | 최적 F1 (P/R) @임계 | 항목(취약) |", "|---|---|---|---|---|"]
    for r in ([base] if base else []) + rows:
        lines.append(f"| {r['name']} | {f(r['auc'])} | {f(r['f1_at_05'])} ({f(r['p_at_05'])}/{f(r['r_at_05'])}) | "
                     f"{f(r['best_f1'])} ({f(r['best_p'])}/{f(r['best_r'])}) @{r['best_thr']:.4f} | {r['n']} ({r['n_weak']}) |")
    if rows:
        top = max(rows, key=lambda r: (r["auc"] or 0, r["best_f1"] or 0))
        lines += ["", f"- 판정 품질 최고: **{top['name']}** (AUC {f(top['auc'])}, 최적 F1 {f(top['best_f1'])} @임계 {top['best_thr']:.4f})"]
        if base:
            d = (top["auc"] or 0) - (base["auc"] or 0)
            if d >= 0 and (top["f1_at_05"] or 0) > (base["f1_at_05"] or 0):
                lines.append(f"- 기준(base) 대비 AUC {d:+.4f}, 임계 0.5 F1 {f(top['f1_at_05'])} > {f(base['f1_at_05'])}: 목표 충족 → 이 체크포인트로 fold_0 전체 추론·채점")
            else:
                lines.append(f"- 기준(base) 대비 AUC {d:+.4f}, 임계 0.5 F1 {f(top['f1_at_05'])} vs {f(base['f1_at_05'])}: 목표 미달 → "
                             "하이브리드(판정=기본 모델 p_weak 고정 임계, 근거=어댑터) 권장: ./run.sh hybrid")
        lines.append("- 부분집합 점수라 F1/정밀도는 FP 환산값입니다. 최종 수치는 선택한 체크포인트로 전체 fold_0 를 다시 채점하세요.")
    if miss:
        lines.append(f"- 결과 없음: {', '.join(miss)}")
    out = "\n".join(lines) + "\n"
    print(out)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(out, encoding="utf-8")


if __name__ == "__main__":
    main()
