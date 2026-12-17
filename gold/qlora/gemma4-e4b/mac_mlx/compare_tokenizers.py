#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HF 토크나이저(데이터 생성에 사용)와 MLX 토크나이저(학습에 사용)의 길이 차이.

  python compare_tokenizers.py --data sft_data/single_s2048_sample/fold_0 --limit 50
박스에는 mlx 가 없을 수 있다. Mac 에서 실행해 차이를 확인한다.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import prompts as P
from build_data import resolve_tokenizer
import gold_source as G


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="sft_data/single_s2048_sample/fold_0")
    ap.add_argument("--model", default="mlx-community/gemma-4-E4B-it-qat-4bit")
    ap.add_argument("--limit", type=int, default=0, help="0=전부")
    a = ap.parse_args()
    data = Path(a.data)
    rows = G.read_jsonl(data / "train.jsonl")
    if a.limit:
        rows = rows[: a.limit]
    hf = P.TokenCounter(P.load_hf_tokenizer(resolve_tokenizer(None)))
    mlx_tc = None
    try:
        from pathlib import Path as _P
        from mlx_lm.utils import load_tokenizer
        snap = None
        cache = _P.home() / ".cache/huggingface/hub/models--mlx-community--gemma-4-E4B-it-qat-4bit/snapshots"
        if cache.exists():
            snaps = [d for d in cache.iterdir() if d.is_dir()]
            if snaps:
                snap = snaps[0]
        tok = load_tokenizer(snap or a.model)
        mlx_tc = P.TokenCounter(tok)
        print(f"MLX 토크나이저 로드: {snap or a.model} (가중치 없이)")
    except Exception as e:
        print(f"MLX 로드 실패(HF만 비교): {e}")
    diffs = []
    mx_max = hf_max = 0
    for r in rows:
        msgs = r["messages"]
        n_hf = hf.chat(msgs)
        hf_max = max(hf_max, n_hf)
        if mlx_tc is not None:
            n_mx = mlx_tc.chat(msgs)
            mx_max = max(mx_max, n_mx)
            diffs.append(n_mx - n_hf)
        else:
            diffs.append(0)
    if mlx_tc is None:
        print(f"HF만: n={len(rows)} max={hf_max}")
        return
    print(f"n={len(rows)}  HF max={hf_max}  MLX max={mx_max}  "
          f"diff min={min(diffs)} max={max(diffs)} "
          f"nonzero={sum(1 for d in diffs if d)}  all_diff={sorted(set(diffs))}")
    if mx_max > 2040:
        print(f"경고: MLX 최대 {mx_max} > 2040 (학습 max_seq 2048에서 잘릴 수 있음)")
    else:
        print("MLX 최대가 2040 이하: 학습 때 길이 잘림 경고가 나지 않아야 합니다.")


if __name__ == "__main__":
    main()
