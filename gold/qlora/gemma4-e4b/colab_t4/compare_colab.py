#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""점수 파일 요약: AUC, F1@0.5, 최적 임계, sd(logit p), p 범위. cv_lib / r25 pooled.py 와 같은 정의.
라벨은 fold 의 meta_valid.jsonl 에서 읽는다(골드와 동일함을 확인함).

예)  python compare_colab.py --root <DRIVE_ROOT>
     python compare_colab.py --root ... --mac-preds <DRIVE_ROOT>/mac_preds
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import colab_qlora_lib as C  # noqa: E402


def fmt(tag, fold, s):
    prior = C.PRIOR_AUC[fold]
    ok = "통과" if (s["auc"] >= prior and s["sd_logit_p"] >= 1.0) else "미달"
    return (f"| {tag} | {fold} | {s['n']} | {s['weak']} | {s['auc']:.4f} | {prior:.4f} | {s["f1_05"]:.4f} | "
            f"{s['precision_05']:.3f} | {s['recall_05']:.3f} | {s["best_f1"]:.4f} @ {s['best_thr']:.3f} | "
            f"{s['sd_logit_p']:.3f} | {s['p_min']:.4f}–{s['p_max']:.4f} | {s['pred_weak_05']} | {ok} |")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="<DRIVE_ROOT>")
    ap.add_argument("--preds", default=None, help="점수 파일 폴더(기본 <root>/preds)")
    ap.add_argument("--mac-preds", default=None, help="맥 fp32 점수 파일을 올린 폴더(선택)")
    ap.add_argument("--tag-prefix", default="colab_lr2e5e2")
    a = ap.parse_args()
    root = Path(a.root)
    preds = Path(a.preds) if a.preds else root / "preds"
    hdr = ("| 실행 | fold | 속성 | 취약 | AUC | 이전 AUC | F1@0.5 | P | R | 최적 F1 @ 임계 | sd logit p | p 범위 | 0.5 이상 | 기준 |\n"
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    lines = [hdr]
    pooled = {}
    sources = [("colab", preds, lambda s, f: C.score_filename(s, f, a.tag_prefix), [0, 1])]
    if a.mac_preds:
        mp = Path(a.mac_preds)
        sources.append(("mac", mp, lambda s, f: f"{C.VARIANT}_bal_lr2e5e2s{s}-{f}-score-{f}-fp32.jsonl", [0, 1]))
    for label, folder, fn, seeds in sources:
        for s in seeds:
            allrows = []
            tag = f"{label} s{s}"
            for f in C.FOLDS:
                p = folder / fn(s, f)
                if not p.exists():
                    continue
                rows = C.load_score_rows(p, root / "data" / C.VARIANT / f / "meta_valid.jsonl")
                lines.append(fmt(tag, f, C.summarize(rows)))
                allrows += rows
            if len(allrows) and len({f for f in C.FOLDS if (folder / fn(s, f)).exists()}) == 3:
                sm = C.summarize(allrows)
                lines.append(f"| {tag} | pooled | {sm['n']} | {sm['weak']} | {sm['auc']:.4f} | 0.8530 | {sm["f1_05"]:.4f} | "
                             f"{sm['precision_05']:.3f} | {sm['recall_05']:.3f} | {sm["best_f1"]:.4f} @ {sm['best_thr']:.3f} | "
                             f"{sm['sd_logit_p']:.3f} | {sm['p_min']:.4f}–{sm['p_max']:.4f} | {sm['pred_weak_05']} | |")
    txt = "\n".join(lines)
    print(txt)
    outp = root / "logs" / "compare_summary.md"
    try:
        outp.write_text(txt + "\n", encoding="utf-8")
        print(f"\n저장: {outp}")
    except Exception:
        pass


if __name__ == "__main__":
    main()
