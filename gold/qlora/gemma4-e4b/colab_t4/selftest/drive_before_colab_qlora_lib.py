#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Colab 용 Gemma 4 E4B QLoRA 공통 함수 (맥 gold_bench 키트의 MLX 동작을 최대한 그대로 옮김).

맞춘 것:
- 토큰화: mlx_lm ChatDataset(mask_prompt=True) 와 같은 방식. 전체 = chat template(system,user,assistant),
  손실 시작 offset = chat template(system,user, add_generation_prompt=True) 길이.
- 데이터 순서: mlx_lm iterate_batches(batch 1). 길이순 정렬 후 에폭마다 np.random.permutation (np.random.seed(seed)).
- 손실: decision_loss.py 의 balanced 모드. (판정 외 정답 토큰 평균 CE) + weight × (판정 토큰 CE).
  판정 토큰 = 정답 첫 토큰 + 4 (offset=4), 그 자리 정답이 true(1847)/false(2416) 일 때만.
- 학습률: make_config_gold.py + mlx join_schedules(linear warmup, cosine_decay) 를 그대로 계산.
- 점수: infer_gold.py --score-only --score-fp32. 프롬프트 + 공통 접두 4토큰을 넣고 마지막 위치 로짓을 fp32 로 계산,
  p_weak = softmax(logp_true, logp_false) 중 true 쪽.
"""
from __future__ import annotations

import json
import math
import os
import random
import shutil
import time
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

VARIANT = "single_s2048_sample_v2_inf"
DECISION_OFFSET = 4
TRUE_ID = 1847
FALSE_ID = 2416
PRIOR_AUC = {"fold_0": 0.8423, "fold_1": 0.9354, "fold_2": 0.9384}
FOLDS = ["fold_0", "fold_1", "fold_2"]

# MLX 설정(make_config_gold.py OFFICIAL) 과 같은 LoRA 대상. 언어 모델 층 안의 모듈만(비전·오디오 타워 제외).
LORA_TARGET_REGEX = r".*language_model\.layers\.\d+\.(self_attn\.(q_proj|k_proj|v_proj|o_proj)|mlp\.(gate_proj|up_proj|down_proj))$"


def run_name(seed: int, fold: str, tag_prefix: str = "colab_lr2e5e2") -> str:
    return f"{VARIANT}_bal_{tag_prefix}s{seed}-{fold}"


def score_filename(seed: int, fold: str, tag_prefix: str = "colab_lr2e5e2") -> str:
    return f"{run_name(seed, fold, tag_prefix)}-score-{fold}-fp32.jsonl"


# ---------------------------------------------------------------- data
def read_jsonl(p) -> List[dict]:
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def _ids(x) -> List[int]:
    if hasattr(x, "keys"):
        x = x["input_ids"]
    if len(x) and isinstance(x[0], (list, tuple)):
        x = x[0]
    return [int(i) for i in x]


def decision_ids(tok) -> Tuple[List[int], int, int]:
    """infer_gold.decision_ids 와 같음."""
    t = tok.encode('{"vulnerable": true', add_special_tokens=False)
    f = tok.encode('{"vulnerable": false', add_special_tokens=False)
    k = 0
    while k < min(len(t), len(f)) and t[k] == f[k]:
        k += 1
    if k == 0 or k >= min(len(t), len(f)):
        raise ValueError("판정 토큰 위치를 찾지 못함")
    return list(t[:k]), int(t[k]), int(f[k])


def encode_train_example(tok, messages: List[dict], max_seq: int = 2048) -> Tuple[List[int], int]:
    """mlx_lm ChatDataset.process(mask_prompt=True) 와 같은 (tokens, offset)."""
    full = _ids(tok.apply_chat_template(messages, tokenize=True, return_dict=False))
    add_gen = messages[-1].get("role") == "assistant"
    prompt = _ids(tok.apply_chat_template(messages[:-1], add_generation_prompt=add_gen, tokenize=True, return_dict=False))
    offset = len(prompt)
    if len(full) > max_seq:  # mlx 와 같이 뒤를 자름 (이 데이터는 최대 1941 이라 실제로는 일어나지 않음)
        full = full[:max_seq]
    return full, offset


def encode_score_prompt(tok, messages: List[dict], common: Sequence[int]) -> List[int]:
    """infer_gold: chat_prompt_ids(system,user) + 공통 접두."""
    p = _ids(tok.apply_chat_template(messages[:2], add_generation_prompt=True, tokenize=True, return_dict=False))
    return p + list(common)


def mlx_training_order(lengths: Sequence[int], seed: int, iters: int) -> List[int]:
    """mlx_lm iterate_batches(batch_size=1, loop=True) 가 내는 예시 순서를 그대로 재현."""
    idx = sorted(range(len(lengths)), key=lambda i: lengths[i])
    rng = np.random.RandomState(seed)  # np.random.seed / np.random.permutation 과 같은 MT19937 전역 상태
    out: List[int] = []
    while len(out) < iters:
        for i in rng.permutation(len(idx)):
            out.append(idx[int(i)])
    return out[:iters]


def plan_iters(n_train: int, epochs: float = 2.0, batch: int = 1, ga: int = 8) -> Tuple[int, int, int]:
    """make_config_gold.py: iters = ceil(n*epochs/bs) 를 ga 배수로 올림, updates = iters/ga, warmup = round(0.05*updates)."""
    iters = int(math.ceil(n_train * epochs / batch))
    iters = max(ga, int(math.ceil(iters / ga)) * ga)
    updates = iters // ga
    warm = max(1, int(round(0.05 * updates)))
    return iters, updates, warm


def mlx_lr(u: int, lr: float, updates: int, warm: int) -> float:
    """옵티마이저 갱신 u(0부터) 에 쓰이는 학습률. mlx: linear warmup(0→lr, warm steps) 와 cosine_decay(lr, updates-warm, 0) 를
    boundary warm+1 에서 이음. 두 번째 스케줄은 (step - boundary) 를 받으므로 cosine 은 갱신 warm+1 에서 시작하고 그 값이 lr."""
    if warm and u < warm + 1:
        return lr * (u / warm)
    decay_steps = max(1, updates - warm)
    s = min(u - (warm + 1), decay_steps) if warm else min(u, decay_steps)
    return lr * 0.5 * (1.0 + math.cos(math.pi * s / decay_steps))


# ---------------------------------------------------------------- loss
def balanced_loss_from_logits(logits, targets, offset: int, weight: float = 2.0,
                              dec_offset: int = DECISION_OFFSET, tid: int = TRUE_ID, fid: int = FALSE_ID):
    """decision_loss.make_loss(..., mode='balanced') 의 PyTorch 판.
    logits: [T, V] (위치 j 의 로짓은 targets[j] 를 예측), targets: [T] = tokens[1:].
    mlx 의 steps = arange(1, T+1) 기준 mask = (steps >= offset) & (steps <= length); 여기서 length = T+1 이라 항상 참."""
    import torch
    import torch.nn.functional as F
    T = targets.shape[0]
    steps = torch.arange(1, T + 1, device=targets.device)
    mask = steps >= offset
    is_dec = (steps == offset + dec_offset) & ((targets == tid) | (targets == fid)) & mask
    ce = F.cross_entropy(logits.float(), targets, reduction="none")
    ntoks = mask.sum()
    ndec = is_dec.sum()
    rest = (ce * (mask & ~is_dec)).sum() / torch.clamp(ntoks - ndec, min=1)
    dec = (ce * is_dec).sum() / torch.clamp(ndec, min=1)
    return rest + float(weight) * dec, ntoks, int(ndec.item())


def lm_parts(model):
    """(언어 모델 본체, lm_head, softcap, 최종 norm) 을 돌려준다. PEFT 로 감싼 모델도 처리."""
    base = model.get_base_model() if hasattr(model, "get_base_model") else model
    inner = base.model if hasattr(base, "model") else base
    lm = inner.language_model if hasattr(inner, "language_model") else inner
    head = base.get_output_embeddings()
    cfg = getattr(base.config, "text_config", base.config)
    cap = getattr(cfg, "final_logit_softcapping", None)
    return lm, head, cap


def hidden_states(model, input_ids):
    lm, _, _ = lm_parts(model)
    out = lm(input_ids=input_ids, use_cache=False)
    return out.last_hidden_state


def project_logits(model, h, force_fp32: bool = False):
    _, head, cap = lm_parts(model)
    if force_fp32:
        w = head.weight
        if hasattr(head, "quant_state") and head.quant_state is not None:
            import bitsandbytes.functional as bnbF
            w = bnbF.dequantize_4bit(w.data, head.quant_state)
        logits = h.float() @ w.float().T
        if getattr(head, "bias", None) is not None:
            logits = logits + head.bias.float()
    else:
        logits = head(h)
    if cap is not None:
        logits = torch_tanh(logits / cap) * cap
    return logits


def torch_tanh(x):
    import torch
    return torch.tanh(x)


def example_loss(model, ids: List[int], offset: int, weight: float, device, autocast_dtype=None):
    """예시 1개 손실. lm_head 는 손실이 걸리는 위치(정답 첫 토큰을 예측하는 위치부터)에만 적용해 메모리를 줄인다."""
    import torch
    x = torch.tensor([ids], dtype=torch.long, device=device)
    if autocast_dtype is not None and device.type == "cuda":
        with torch.autocast("cuda", dtype=autocast_dtype):
            h = hidden_states(model, x)
            h_sel = h[:, offset - 1: len(ids) - 1, :]
            logits = project_logits(model, h_sel)
    else:
        h = hidden_states(model, x)
        h_sel = h[:, offset - 1: len(ids) - 1, :]
        logits = project_logits(model, h_sel)
    targets = x[0, offset:]
    return balanced_loss_from_logits(logits[0], targets, offset=1, weight=weight)


# ---------------------------------------------------------------- model
def pick_compute_dtype():
    import torch
    if torch.cuda.is_available() and torch.cuda.get_device_capability(0)[0] >= 8:
        return torch.bfloat16
    return torch.float16


def load_quantized_model(model_id: str, compute_dtype=None, token: Optional[str] = None):
    import torch
    from transformers import AutoModelForImageTextToText, AutoTokenizer, BitsAndBytesConfig
    compute_dtype = compute_dtype or pick_compute_dtype()
    tok = AutoTokenizer.from_pretrained(model_id, token=token)
    bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                             bnb_4bit_compute_dtype=compute_dtype)
    model = AutoModelForImageTextToText.from_pretrained(
        model_id, quantization_config=bnb, dtype=compute_dtype, device_map={"": 0}, token=token)
    return model, tok, compute_dtype


def add_lora(model, r: int = 16, alpha: int = 32, dropout: float = 0.0, grad_ckpt: bool = True):
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    model = prepare_model_for_kbit_training(
        model, use_gradient_checkpointing=grad_ckpt,
        gradient_checkpointing_kwargs={"use_reentrant": False})
    cfg = LoraConfig(r=r, lora_alpha=alpha, lora_dropout=dropout, bias="none", target_modules=LORA_TARGET_REGEX)
    model = get_peft_model(model, cfg)
    return model


# ---------------------------------------------------------------- checkpoints (Drive 안전 저장)
def atomic_save_dir(save_fn, final_dir: Path):
    """save_fn(tmp_dir) 로 임시 폴더에 쓴 뒤 이름을 바꿔 끊김 때 반쯤 쓰인 체크포인트가 남지 않게 한다."""
    final_dir = Path(final_dir)
    tmp = final_dir.parent / (final_dir.name + ".tmp")
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    save_fn(tmp)
    if final_dir.exists():
        shutil.rmtree(final_dir)
    os.replace(tmp, final_dir)


def list_ckpts(adapter_dir: Path) -> List[int]:
    out = []
    for p in Path(adapter_dir).glob("ckpt_*"):
        if p.name.endswith(".tmp"):
            continue
        try:
            n = int(p.name.split("_")[1])
        except Exception:
            continue
        if (p / "state.pt").exists() and (p / "adapter_model.safetensors").exists():
            out.append(n)
    return sorted(out)


# ---------------------------------------------------------------- metrics (cv_lib / eval_gold 와 같은 정의)
def auc_rank(pos: Sequence[float], neg: Sequence[float]) -> Optional[float]:
    if not len(pos) or not len(neg):
        return None
    allv = sorted([(v, 1) for v in pos] + [(v, 0) for v in neg])
    ranks, i = {}, 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1][0] == allv[i][0]:
            j += 1
        ranks[allv[i][0]] = (i + j) / 2 + 1
        i = j + 1
    r_pos = sum(ranks[v] for v in pos)
    return (r_pos - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def prf(dec: np.ndarray, y: np.ndarray):
    tp = int((dec & y).sum()); fp = int((dec & ~y).sum()); fn = int((~dec & y).sum())
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return (2 * p * r / (p + r) if p + r else 0.0), p, r, tp, fp, fn


def best_threshold(s: np.ndarray, y: np.ndarray):
    """cv_lib.best_threshold: micro F1 최대 임계(동점 구간이면 가운데), 판정 = s >= t."""
    order = np.argsort(-s, kind="stable")
    ss, yy = s[order], y[order]
    tp = np.cumsum(yy); fp = np.cumsum(~yy)
    last = np.r_[ss[1:] != ss[:-1], True]
    P = y.sum()
    f1 = 2 * tp / (tp + fp + P)
    idx = np.where(last)[0]
    f1g = f1[idx]
    best = f1g.max()
    ok = idx[f1g >= best - 1e-12]
    k = ok[len(ok) // 2]
    nxt = ss[k + 1] if k + 1 < len(ss) else ss[k] - 1.0
    return float((ss[k] + nxt) / 2), float(best)


def load_score_rows(score_path, meta_valid_path) -> List[Tuple[str, str, float, float, bool]]:
    preds = {}
    for d in read_jsonl(score_path):
        for a in d["attributes"]:
            preds[(d["case_id"], a["attribute"])] = a
    rows = []
    for m in read_jsonl(meta_valid_path):
        key = (m["case_id"], m["attributes"][0])
        if key not in preds:
            raise KeyError(f"점수 파일에 없음: {key}")
        a = preds[key]
        rows.append((key[0], key[1], float(a["p_weak"]), float(a["logp_true"]) - float(a["logp_false"]), bool(m["labels"][0])))
    return rows


def summarize(rows) -> dict:
    p = np.array([r[2] for r in rows]); d = np.array([r[3] for r in rows]); y = np.array([r[4] for r in rows], dtype=bool)
    f1, pr, rc, tp, fp, fn = prf(p >= 0.5, y)
    tb, bf = best_threshold(p, y)
    return {"n": int(len(y)), "weak": int(y.sum()), "auc": auc_rank(p[y], p[~y]),
            "f1_05": f1, "precision_05": pr, "recall_05": rc, "tp": tp, "fp": fp, "fn": fn,
            "pred_weak_05": int((p >= 0.5).sum()),
            "best_f1": bf, "best_thr": tb, "sd_logit_p": float(d.std()),
            "p_min": float(p.min()), "p_max": float(p.max())}


def set_all_seeds(seed: int):
    import torch
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
