#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""공식 Gemma 4 QLoRA 가이드에 맞춘 mlx_lm.lora 설정 생성 (JSON 으로 씀 — YAML 의 부분집합이라 -c 로 그대로 읽힘).
근거·차이는 OFFICIAL_ALIGNMENT_ko.md.  iters 는 마이크로배치(=예시) 단위, 옵티마이저 갱신 = iters / grad_accumulation_steps."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

OFFICIAL = {
    "model": "mlx-community/gemma-4-E4B-it-qat-4bit",   # -it 체크포인트(공식: instruction-tuned 에서 시작). 4bit = QAT(공식 NF4 대신)
    "train": True,
    "fine_tune_type": "lora",
    "optimizer": "adamw",
    "optimizer_config": {"adamw": {"weight_decay": 0.01}},   # 공식 weight_decay 0.01 (8bit AdamW 는 MLX 에 없음)
    "mask_prompt": True,            # 공식: 답(assistant) 토큰에만 손실
    "num_layers": -1,               # 모든 디코더 층
    "batch_size": 1,
    "grad_accumulation_steps": 16,  # 유효 배치 16 (공식 예 2x8=16, 권장 16~32)
    "grad_checkpoint": True,
    "learning_rate": 2.0e-4,        # 공식 예 2e-4 (권장 1e-4~2e-4)
    "lora_parameters": {
        "rank": 16, "scale": 2.0, "dropout": 0.0,      # 공식 r=16, alpha=32(scale=alpha/r=2), dropout 0.0
        "keys": ["self_attn.q_proj", "self_attn.k_proj", "self_attn.v_proj", "self_attn.o_proj",
                 "mlp.gate_proj", "mlp.up_proj", "mlp.down_proj"],
    },
    "steps_per_report": 8,
    "val_batches": -1,            # 검증 전체를 매번 사용(무작위 40개면 체크포인트 비교가 시끄러움)
    "seed": 0,
}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", required=True)
    ap.add_argument("--adapter-path", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-seq", type=int, required=True)
    ap.add_argument("--epochs", type=float, default=2.0)
    ap.add_argument("--iters", type=int, help="스모크: 고정 반복 수")
    ap.add_argument("--model")
    ap.add_argument("--lr", type=float)
    ap.add_argument("--rank", type=int)
    ap.add_argument("--grad-accum", type=int)
    ap.add_argument("--val-batches", type=int, help="검증 배치 수. 기본 -1(전체). 스모크는 2")
    ap.add_argument("--save-every", type=int, help="체크포인트 저장 간격(iters, grad-accum 배수로 올림). 기본: 에폭의 절반")
    ap.add_argument("--eval-every", type=int, help="검증 간격(iters). 기본: 저장 간격과 같음(검증 40배치면 한 번에 약 7분)")
    ap.add_argument("--seed", type=int, help="데이터 순서 시드(기본 0)")
    ap.add_argument("--warmup", type=int, help="워밍업 갱신 수. 지정하지 않으면 본 학습은 5%, 스모크(--iters)는 0")
    a = ap.parse_args()

    cfg = json.loads(json.dumps(OFFICIAL))
    n_train = sum(1 for l in open(Path(a.data) / "train.jsonl", encoding="utf-8") if l.strip())
    if a.model:
        cfg["model"] = a.model
    if a.lr:
        cfg["learning_rate"] = a.lr
    if a.rank:
        cfg["lora_parameters"]["rank"] = a.rank
        cfg["lora_parameters"]["scale"] = 2.0       # alpha = 2r 유지
    if a.seed is not None:
        cfg["seed"] = a.seed
    if a.grad_accum:
        cfg["grad_accumulation_steps"] = a.grad_accum
    if a.val_batches is not None:
        cfg["val_batches"] = a.val_batches
    ga, bs = cfg["grad_accumulation_steps"], cfg["batch_size"]
    cfg.update(data=str(a.data), adapter_path=str(a.adapter_path), max_seq_length=a.max_seq)
    iters = a.iters or int(math.ceil(n_train * a.epochs / bs))
    iters = max(ga, int(math.ceil(iters / ga)) * ga)
    updates = iters // ga
    lr = float(cfg["learning_rate"])
    if a.warmup is not None:
        warm = max(0, a.warmup)
    elif a.iters:
        warm = 0    # 스모크: 워밍업이 있으면 첫 갱신 학습률이 0이 되어 어댑터가 안 바뀜
    else:
        warm = max(1, int(round(0.05 * updates)))       # 공식: warmup 3~5%
    cfg["iters"] = iters
    cfg["lr_schedule"] = {"name": "cosine_decay", "arguments": [lr, max(1, updates - warm), 0.0],   # 공식 cosine(→0)
                          "warmup": warm, "warmup_init": 0.0 if warm else lr}
    per_epoch = max(ga, int(round(n_train / bs / ga)) * ga)
    every = max(ga, (per_epoch // 2 // ga) * ga)        # 에폭당 2번 평가·저장 (공식: 에폭마다 + 시작 때; mlx 는 1번째 iter 에도 평가)
    if a.iters:
        every = max(ga, (iters // 2 // ga) * ga) if iters >= 2 * ga else iters
    up = lambda v: max(ga, int(math.ceil(v / ga)) * ga)
    save_every = up(a.save_every) if a.save_every else every
    eval_every = up(a.eval_every) if a.eval_every else save_every
    cfg["steps_per_eval"], cfg["save_every"] = eval_every, save_every
    Path(a.out).write_text(json.dumps(cfg, ensure_ascii=False, indent=1) + "\n")
    print(f"[config] 예시 {n_train} x {a.epochs}에폭 → iters {iters}, 갱신 {updates}회(유효배치 {bs*ga}), warmup {warm}, "
          f"lr {lr}, 저장 {save_every} / 검증 {eval_every} iters 마다 → {a.out}")


if __name__ == "__main__":
    main()
