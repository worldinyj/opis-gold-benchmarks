#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""학습 시간 어림. mlx-lm 로그의 tok/s 는 정답(마스킹되지 않은) 토큰만 센다.

  python estimate_time.py --data sft_data/single_s2048_sample/fold_0 --epochs 2
  python estimate_time.py --data ... --toks 15          # 스모크에서 읽은 tok/s 로 계산
  python estimate_time.py --log logs/train_....log --data ... --epochs 2

fold_0, 2에폭, 권장 데이터(single 2048 sample)의 정답 토큰 합은 34,202 × 2 = 68,404
(검토 메모의 68,400 은 이 값을 반올림한 것). 공식:

  시간(시간) = 68,404 / (로그 tok/s) / 3600
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
# MemCallback 줄
RE_MEM_TOKS = re.compile(r"tok/s=([0-9.]+)\s+\(정답 토큰만\)")
# TrainUI: "     8     0.923 ▼       15      1.2k"  — tok/s 는 세 번째 숫자 열. 불안정해서 mem 줄을 우선.


def answer_tokens_per_epoch(data: Path) -> int:
    st = data / "stats.json"
    if st.exists():
        t = json.loads(st.read_text(encoding="utf-8"))["train"]
        if t.get("answer_tokens", {}).get("sum"):
            return int(t["answer_tokens"]["sum"])
    # fallback: meta
    s = 0
    meta = data / "meta_train.jsonl"
    for line in open(meta, encoding="utf-8"):
        m = json.loads(line)
        if m.get("dropped"):
            continue
        s += int(m.get("answer_tokens") or 0) * int(m.get("copies") or 1)
    return s


def toks_from_log(text: str) -> list[float]:
    vals = []
    for line in text.splitlines():
        line = ANSI.sub("", line)
        m = RE_MEM_TOKS.search(line)
        if m:
            vals.append(float(m.group(1)))
    return vals


def hours(n_answer: int, toks: float, epochs: float) -> float:
    return (n_answer * epochs) / toks / 3600.0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", help="sft_data/.../fold_0 처럼 train 통계가 있는 폴더")
    ap.add_argument("--epochs", type=float, default=2.0)
    ap.add_argument("--toks", type=float, help="로그에 찍힌 tok/s (정답 토큰)")
    ap.add_argument("--log", help="학습 로그에서 [mem] tok/s 를 읽음")
    ap.add_argument("--sec-per-example", type=float, help="예시 1개(마이크로배치) 처리 초. v1 실측 ≈ 29초(2048). 짧은 답(v2)은 정답 tok/s 가 시간을 못 말해 이 방식을 씀")
    a = ap.parse_args()
    data = Path(a.data) if a.data else None
    n = answer_tokens_per_epoch(data) if data else 34202
    total = int(round(n * a.epochs))
    print(f"데이터 {data or '(기본 fold_0 권장값)'}  에폭당 정답 토큰 {n:,}  × {a.epochs:g}에폭 = {total:,}")
    print(f"공식: 시간(시간) = {total:,} ÷ (로그 tok/s) ÷ 3600")
    print("  (로그 tok/s 는 정답 토큰만. 전체 시퀀스의 약 6~8%라서 전체 토큰으로 나누면 시간이 약 12~16배 크게 나옵니다.)")
    samples = [10, 12, 15, 20, 30]
    logged = []
    if a.log:
        logged = toks_from_log(Path(a.log).read_text(encoding="utf-8", errors="ignore"))
        if logged:
            a.toks = a.toks or (sum(logged) / len(logged))
            print(f"로그에서 읽은 tok/s: {logged}  평균 {a.toks:.1f}")
    if data and (data / "stats.json").exists():
        ex = json.loads((data / "stats.json").read_text(encoding="utf-8"))["train"]["examples"]
        sec = a.sec_per_example or 29.0
        print(f"예시 기준: 에폭당 {ex}개 × {a.epochs:g}에폭 × {sec:g}초 = {ex * a.epochs * sec / 3600:.2f}시간 (+ 검증 40배치 ≈ 7분/회)")
    if a.toks:
        print(f"→ {a.toks:g} tok/s 이면 약 {hours(n, a.toks, a.epochs):.2f}시간")
    print("참고 (tok/s → 시간): " + ", ".join(f"{r}→{hours(n, r, a.epochs):.2f}h" for r in samples))


if __name__ == "__main__":
    main()
