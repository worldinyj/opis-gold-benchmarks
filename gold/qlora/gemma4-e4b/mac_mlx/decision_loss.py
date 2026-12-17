#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""판정 토큰 가중 손실 (v2).

mlx-lm 의 손실은 정답 토큰 평균이라 `{"vulnerable": true|false` 의 판정 토큰이 답 하나(약 20~220토큰)의 1% 안팎뿐이다.
v1 은 이 때문에 판정이 학습되지 않았다(진단: 학습 예시에서도 p_weak≈0.04). 여기서는 판정 토큰의 교차엔트로피에만
가중치 W 를 곱한다(분모는 그대로 정답 토큰 수). W=1 이면 mlx-lm 기본 손실과 같다.

판정 토큰 위치 = 정답 첫 토큰 + 공통 접두 길이(`{"` `v` `ulnerable` `":` = 4). 그 자리의 정답이 true/false 토큰일 때만 가중한다.
train_gold.py 가 환경변수 GOLD_DECISION_WEIGHT(>1) 가 있을 때 mlx_lm.lora.train 의 loss 로 끼운다.
길이 편향(2026-12-08 진단): mlx-lm 은 예시(배치 1)마다 손실을 그 예시의 정답 토큰 수로 나눈다. 그래서 token 모드에서 판정 토큰의 실효 가중은
weight/정답토큰수 — v2 는 비취약(18토큰) 0.89, 취약(195토큰) 0.085 로 약 10배 차이다. 정보 없는 항목의 확률이 이 비율로 눌려
p_weak ≈ 0.085 (= 0.085/(0.085+0.889), 관측된 최적 임계 0.07~0.09 와 일치). v1 은 0.04. balanced 모드가 이를 없앤다.
참고: 로그의 train_loss/val_loss 도 이 가중 손실이다(판정 토큰이 틀리면 값이 커진다). v1 값과 직접 비교하지 마세요.
"""
from __future__ import annotations


def make_loss(weight: float, dec_offset: int, tid: int, fid: int, mode: str = "token"):
    """mode="token": 판정 토큰 CE 에 weight 배(분모는 정답 토큰 수 — v2. 아래 '길이 편향' 참고).
    mode="balanced": 손실 = (판정 외 정답 토큰 평균 CE) + weight × (판정 토큰 CE). 판정 항이 답 길이와 무관하게 예시당 같은 크기라
    클래스(취약/비취약) 비율이 그대로 사전확률이 된다(v3)."""
    import mlx.core as mx
    import mlx.nn as nn

    if mode == "balanced":
        def loss_balanced(model, batch, lengths):
            inputs = batch[:, :-1]
            targets = batch[:, 1:]
            logits = model(inputs)
            steps = mx.arange(1, targets.shape[1] + 1)
            mask = mx.logical_and(steps >= lengths[:, 0:1], steps <= lengths[:, 1:])
            is_dec = mx.logical_and(mx.logical_and(steps == (lengths[:, 0:1] + dec_offset), mx.logical_or(targets == tid, targets == fid)), mask)
            ce = (nn.losses.cross_entropy(logits, targets)).astype(mx.float32)
            ntoks = mask.sum()
            ndec = is_dec.sum()
            rest = (ce * mx.logical_and(mask, mx.logical_not(is_dec))).sum() / mx.maximum(ntoks - ndec, 1)
            dec = (ce * is_dec).sum() / mx.maximum(ndec, 1)
            return rest + float(weight) * dec, ntoks
        return loss_balanced

    def loss(model, batch, lengths):
        inputs = batch[:, :-1]
        targets = batch[:, 1:]
        logits = model(inputs)
        steps = mx.arange(1, targets.shape[1] + 1)
        mask = mx.logical_and(steps >= lengths[:, 0:1], steps <= lengths[:, 1:])
        is_dec = mx.logical_and(steps == (lengths[:, 0:1] + dec_offset), mx.logical_or(targets == tid, targets == fid))
        w = mx.where(mx.logical_and(is_dec, mask), float(weight), 1.0)
        ce = nn.losses.cross_entropy(logits, targets) * mask * w
        ntoks = mask.sum()
        return ce.astype(mx.float32).sum() / ntoks, ntoks

    return loss


def decision_token_ids(tokenizer_dir: str | None = None):
    import prompts as P
    from build_data import resolve_tokenizer
    from infer_gold import decision_ids
    hf = P.load_hf_tokenizer(resolve_tokenizer(tokenizer_dir))
    common, tid, fid = decision_ids(hf)
    return len(common), tid, fid


def install(lora_module, weight: float, tokenizer_dir: str | None = None, mode: str = "token") -> str:
    """mlx_lm.lora 가 부르는 train() 에 loss= 를 기본 주입."""
    dec_offset, tid, fid = decision_token_ids(tokenizer_dir)
    fn = make_loss(weight, dec_offset, tid, fid, mode)
    orig = lora_module.train

    def train_w(*args, **kwargs):
        kwargs.setdefault("loss", fn)
        return orig(*args, **kwargs)

    lora_module.train = train_w
    return f"[decision-loss] mode={mode} weight={weight:g} offset={dec_offset} true={tid} false={fid}"
