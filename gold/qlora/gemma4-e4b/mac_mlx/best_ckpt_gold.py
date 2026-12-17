#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""학습 로그에서 검증 손실이 가장 낮은 저장 체크포인트를 고른다.

  python best_ckpt_gold.py logs/xxx.log adapters/<name>

mlx-lm 0.32 TrainUI 형식(공백+iter+val+손실+초, ANSI 색 코드 포함 가능)과
예전 'Iter N: Val loss X' 형식을 모두 읽는다. iter 1(학습 시작 직전)도 기록하지만,
실제로 저장된 체크포인트와 짝이 맞는 값만 고른다.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
# mlx-lm 0.32 cli_ui.report_val: "     8    val 0.923    22.19s"
RE_NEW = re.compile(r"^\s*(\d+)\s+val\s+([0-9.]+)\s")
# 예전 mlx-lm: "Iter 160: Val loss 0.923"
RE_OLD = re.compile(r"Iter (\d+): Val loss ([0-9.]+)")


def parse_val_losses(text: str) -> list[tuple[int, float]]:
    rows: list[tuple[int, float]] = []
    seen: set[tuple[int, float]] = set()
    for line in text.splitlines():
        line = ANSI.sub("", line)
        m = RE_NEW.search(line) or RE_OLD.search(line)
        if not m:
            continue
        item = (int(m.group(1)), float(m.group(2)))
        if item not in seen:
            seen.add(item)
            rows.append(item)
    return rows


def pick_best(vals: list[tuple[int, float]], saved: set[int]) -> tuple[int, float] | None:
    cand = [(v, it) for it, v in vals if it in saved]
    if not cand:
        # 저장 파일 목록이 비었으면, 시작 직전(iter 1)을 제외한 최저
        cand = [(v, it) for it, v in vals if it > 1]
    if not cand:
        return None
    v, it = min(cand)
    return it, v


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 1:
        print("사용: python best_ckpt_gold.py <학습로그> [adapters폴더]", file=sys.stderr)
        return 2
    log = Path(argv[0])
    ad = Path(argv[1]) if len(argv) > 1 else None
    vals = parse_val_losses(log.read_text(encoding="utf-8", errors="ignore"))
    if not vals:
        print("로그에서 검증 손실 줄을 찾지 못했습니다. 형식을 확인해 주세요.")
        return 1
    saved: set[int] = set()
    if ad and ad.exists():
        for p in ad.glob("*_adapters.safetensors"):
            try:
                saved.add(int(p.name.split("_")[0]))
            except ValueError:
                pass
    best = pick_best(vals, saved)
    print("iter  val_loss")
    for it, v in vals:
        mark = ""
        if best and it == best[0]:
            mark = "  *"
        if saved and it in saved:
            mark += "  (저장됨)"
        print(f"  {it:>5}  {v:.4f}{mark}")
    if not best:
        print("저장된 체크포인트와 맞는 검증 손실이 없습니다. 최종 adapters.safetensors 를 쓰세요.")
        return 0
    it, v = best
    print(f"검증 손실 최저: iter {it} (val loss {v:.4f})  →  CKPT={it}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
