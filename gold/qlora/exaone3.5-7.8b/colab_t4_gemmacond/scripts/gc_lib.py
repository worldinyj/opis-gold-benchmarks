#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gemma 학습 조건(gold_bench single_s2048_sample_v2_inf, 레시피 lr2e5e2 balanced)으로 다른 모델을 학습하는 공통 함수.

원본: gold/qlora/gemma4-e4b/colab_t4/colab_qlora_lib.py (Gemma 4 E4B Colab QAT 실행에 쓴 코드).
학습·점수화 동작(토큰화 방식, 데이터 순서, 손실, 학습률 스케줄, 점수 계산)은 원본과 같고,
모델마다 다른 부분(기반 모델, 로드 방식, 채팅 템플릿 인자, 판정 토큰 id, LoRA 대상 경로, 최대 길이)만 PROFILES로 뺐다.

맞춘 것:
- 토큰화: mlx_lm ChatDataset(mask_prompt=True) 와 같은 방식. 전체 = chat template(system,user,assistant),
  손실 시작 offset = chat template(system,user, add_generation_prompt=True) 길이.
- 데이터 순서: mlx_lm iterate_batches(batch 1). 길이순 정렬 후 에폭마다 np.random.permutation (np.random.seed(seed)).
- 손실: decision_loss.py 의 balanced 모드. (판정 외 정답 토큰 평균 CE) + weight × (판정 토큰 CE).
  판정 토큰 = 정답 첫 토큰 + 공통 접두 길이(Gemma·Qwen 4, EXAONE 6), 그 자리 정답이 true/false 토큰일 때만.
- 학습률: make_config_gold.py + mlx join_schedules(linear warmup, cosine_decay) 를 그대로 계산.
- 점수: infer_gold.py --score-only --score-fp32. 프롬프트 + 공통 접두({"vulnerable":)를 넣고 마지막 위치 로짓을 fp32 로 계산,
  p_weak = softmax(logp_true, logp_false) 중 true 쪽.
"""
from __future__ import annotations

import os as _os
# torch 를 처음 import 하기 전에 설정해야 효과가 있다(단편화로 인한 메모리 부족 완화). train/score 스크립트도 torch import 전에 이 모듈을 import 한다.
_os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

import json
import math
import os
import random
import shutil
import time
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

# 기본 기반 모델: Google QAT(q4_0) 의 양자화 전 bf16 가중치. 맥 mlx-community/gemma-4-E4B-it-qat-4bit 의 원본과 같은 가중치.
_MODS = r"(self_attn\.(q_proj|k_proj|v_proj|o_proj)|mlp\.(gate_proj|up_proj|down_proj))$"

# 모델별 설정. max_seq: 같은 텍스트가 잘리지 않는 길이(Gemma는 원래 2048, 데이터 최대 1941토큰).
#   Qwen3 토크나이저로는 같은 텍스트가 최대 2121토큰이라 2048이면 일부 예제의 정답 끝이 잘린다 → 2560(텍스트는 그대로).
PROFILES = {
    "gemma4-e4b": dict(
        base="google/gemma-4-E4B-it-qat-q4_0-unquantized", revision=None, loader="image_text", text_only=True,
        trust_remote_code=False, chat_kwargs={}, decision=(4, 1847, 2416), max_seq=2048,
        lora_regex=r".*language_model\.layers\.\d+\." + _MODS, lora_scope="language_model.layers"),
    "qwen3-8b": dict(
        # Qwen T-A 실험(colab_t4)과 같은 기반 모델(unsloth 사전 양자화 NF4). 리비전 고정(2026-12-18 확인).
        base="unsloth/Qwen3-8B-unsloth-bnb-4bit", revision="62efd7f9d748e394734a7adae2adf96e13a2abc8", loader="causal",
        text_only=False, trust_remote_code=False, chat_kwargs={"enable_thinking": False}, decision=(4, 830, 895),
        max_seq=2560, lora_regex=r".*model\.layers\.\d+\." + _MODS, lora_scope="model.layers"),
    "exaone3.5-7.8b": dict(
        # EXAONE T-A 실험(colab_t4)과 같은 원본·리비전. 원격 코드(modeling_exaone.py)도 이 리비전으로 고정된다.
        # 허브 원본은 fp32 31GB라, Colab에서는 scripts/prequantize.py 가 만든 4bit 사본 경로를 --model 로 준다.
        base="LGAI-EXAONE/EXAONE-3.5-7.8B-Instruct", revision="553ea250b9a5317231459279d5847d6cf955b9aa", loader="causal",
        text_only=False, trust_remote_code=True, chat_kwargs={}, decision=(6, 3424, 5207), max_seq=2048,
        # 전체 문장을 한 번에 토큰화하면 "[|assistant|]" 의 "]" 와 정답의 "{" 가 한 토큰("]{")으로 붙어
        # 추론 프롬프트와 달라진다 → 프롬프트와 정답을 따로 토큰화해 잇는다(T-A 실험과 같은 방식).
        split_answer=True,
        # use_kernels=False: transformers 5.x 가 허브의 사전 컴파일 커널을 내려받아 실행하지 않게 한다.
        load_kwargs={"attn_implementation": "sdpa", "use_kernels": False}, input_embed_layer="wte",
        lora_regex=r".*transformer\.h\.\d+\.(attn\.attention\.(q_proj|k_proj|v_proj|out_proj)|mlp\.(c_fc_0|c_fc_1|c_proj))$",
        lora_scope="transformer.h."),
}
PROFILE_NAME = os.environ.get("GC_PROFILE", "exaone3.5-7.8b")
PROFILE = PROFILES[PROFILE_NAME]
DEFAULT_BASE_MODEL = PROFILE["base"]
CHAT_KW = PROFILE["chat_kwargs"]

VARIANT = "single_s2048_sample_v2_inf"
DECISION_OFFSET, TRUE_ID, FALSE_ID = PROFILE["decision"]
FOLDS = ["fold_0", "fold_1", "fold_2"]
LORA_TARGET_REGEX = PROFILE["lora_regex"]


def hub_kwargs(model_id: str) -> dict:
    kw = {}
    if model_id == PROFILE["base"] and PROFILE["revision"]:
        kw["revision"] = PROFILE["revision"]
    if PROFILE["trust_remote_code"]:
        kw["trust_remote_code"] = True
    return kw


def default_tag_prefix() -> str:
    return f"colab_{PROFILE_NAME}_lr2e5e2"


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
    add_gen = messages[-1].get("role") == "assistant"
    if PROFILE.get("split_answer"):
        full_s = tok.apply_chat_template(messages, tokenize=False, **CHAT_KW)
        prompt_s = tok.apply_chat_template(messages[:-1], add_generation_prompt=add_gen, tokenize=False, **CHAT_KW)
        if not full_s.startswith(prompt_s):
            raise ValueError("채팅 템플릿: 학습용 전체 문장이 추론 프롬프트로 시작하지 않습니다")
        full = (_ids(tok(prompt_s, add_special_tokens=False).input_ids)
                + _ids(tok(full_s[len(prompt_s):], add_special_tokens=False).input_ids))
    else:
        full = _ids(tok.apply_chat_template(messages, tokenize=True, return_dict=False, **CHAT_KW))
    prompt = _ids(tok.apply_chat_template(messages[:-1], add_generation_prompt=add_gen, tokenize=True, return_dict=False, **CHAT_KW))
    if full[:len(prompt)] != prompt:
        raise ValueError("채팅 템플릿: 학습용 전체 토큰이 추론 프롬프트로 시작하지 않습니다")
    offset = len(prompt)
    if len(full) > max_seq:  # 원본(mlx)은 뒤를 잘랐지만 여기서는 멈춘다: 정답이 잘리면 조건이 달라진다
        raise ValueError(f"예제 길이 {len(full)} > max_seq {max_seq}. 프로필의 max_seq를 늘리세요(텍스트는 그대로).")
    return full, offset


def encode_score_prompt(tok, messages: List[dict], common: Sequence[int]) -> List[int]:
    """infer_gold: chat_prompt_ids(system,user) + 공통 접두."""
    p = _ids(tok.apply_chat_template(messages[:2], add_generation_prompt=True, tokenize=True, return_dict=False, **CHAT_KW))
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
    inner = base.model if hasattr(base, "model") else getattr(base, "transformer", base)  # EXAONE 3.5: .transformer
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


def load_quantized_model(model_id: str, compute_dtype=None, token: Optional[str] = None, text_only: Optional[bool] = None,
                        ple_offload: str = "auto", log=print):
    """4bit NF4 로 읽는다(사전 양자화 모델이면 저장된 양자화를 그대로 쓰고 compute dtype만 맞춘다).
    text_only: 멀티모달 모델(Gemma 4)이면 비전·오디오 타워를 지운다. 기본은 프로필 값.
    ple_offload: Gemma 4 의 embed_tokens_per_layer 를 CPU 에 둘지("auto" = VRAM < 20 GiB 이면 CPU). 다른 모델은 해당 없음."""
    import gc
    import torch
    from transformers import AutoConfig, AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    compute_dtype = compute_dtype or pick_compute_dtype()
    text_only = PROFILE["text_only"] if text_only is None else text_only
    hk = hub_kwargs(model_id)
    tok = AutoTokenizer.from_pretrained(model_id, token=token, **hk)
    cfg = AutoConfig.from_pretrained(model_id, token=token, **hk)
    kw = dict(dtype=compute_dtype, device_map={"": 0} if torch.cuda.is_available() else None, token=token, **hk)
    if getattr(cfg, "quantization_config", None) is None:
        kw["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                                       bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=compute_dtype)
    if PROFILE["loader"] == "image_text":
        from transformers import AutoModelForImageTextToText as Auto
    else:
        Auto = AutoModelForCausalLM
    patch_remote_classes(model_id)
    kw.update(PROFILE.get("load_kwargs", {}))
    model = Auto.from_pretrained(model_id, **kw)
    n = force_compute_dtype(model, compute_dtype)
    log(f"[load] {model_id} ({type(model).__name__}) 4bit 층 {n}개 compute dtype {compute_dtype}")
    if text_only:
        drop_multimodal(model, log)
    if ple_offload == "auto":
        small = torch.cuda.is_available() and torch.cuda.get_device_properties(0).total_memory < 20 * 2**30
        ple_offload = "cpu" if small else "gpu"
    if ple_offload == "cpu":
        offload_ple_to_cpu(model, log)
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return model, tok, compute_dtype


def patch_remote_classes(model_id: str):
    """EXAONE 원격 코드의 ExaoneModel 은 입력 임베딩 이름이 `wte` 인데 get_input_embeddings 를 정의하지 않아
    transformers 5.x 에서 enable_input_require_grads() 가 실패한다. 클래스 속성으로 이름만 알려준다(가중치·연산은 그대로)."""
    name = PROFILE.get("input_embed_layer")
    if not name:
        return
    from transformers.dynamic_module_utils import get_class_from_dynamic_module
    kw = {"revision": PROFILE["revision"]} if model_id == PROFILE["base"] else {}
    get_class_from_dynamic_module("modeling_exaone.ExaoneModel", model_id, **kw)._input_embed_layer = name


def force_compute_dtype(model, dtype) -> int:
    """사전 양자화본(unsloth 등)은 compute dtype 이 bf16 으로 저장돼 있다. T4(bf16 미지원)에 맞춰 모든 4bit 층을 같은 dtype 으로."""
    try:
        import bitsandbytes as bnb
    except ImportError:
        return 0
    n = 0
    for m in model.modules():
        if isinstance(m, bnb.nn.Linear4bit):
            m.compute_dtype = dtype
            n += 1
    return n


def _inner(model):
    base = model.get_base_model() if hasattr(model, "get_base_model") else model
    return base.model if hasattr(base, "model") else base


def drop_multimodal(model, log=print):
    inner = _inner(model)
    dropped = []
    for name in ["vision_tower", "audio_tower", "embed_vision", "embed_audio"]:
        if getattr(inner, name, None) is not None:
            setattr(inner, name, None)
            dropped.append(name)
    log(f"[mem] 텍스트 전용: 제거한 모듈 {dropped}")


def offload_ple_to_cpu(model, log=print):
    """embed_tokens_per_layer 를 CPU 로 옮기고, 입력 id 를 CPU 로 보내 조회한 뒤 결과를 원래 장치로 되돌리는 훅을 단다."""
    import torch
    lm, _, _ = lm_parts(model)
    emb = getattr(lm, "embed_tokens_per_layer", None)
    if emb is None:
        log("[mem] embed_tokens_per_layer 없음: CPU 이동 생략")
        return
    target = lm.embed_tokens.weight.device
    emb.to("cpu")

    def pre_hook(module, args, kwargs):
        args = tuple(a.to("cpu") if torch.is_tensor(a) else a for a in args)
        kwargs = {k: (v.to("cpu") if torch.is_tensor(v) else v) for k, v in kwargs.items()}
        return args, kwargs

    def post_hook(module, args, output):
        return output.to(target)

    emb.register_forward_pre_hook(pre_hook, with_kwargs=True)
    emb.register_forward_hook(post_hook)
    size = emb.weight.numel() * emb.weight.element_size() / 2**30
    log(f"[mem] embed_tokens_per_layer 를 CPU 에 둠 ({size:.2f} GiB, {emb.weight.dtype}), 조회 결과만 {target} 로 이동")


def memory_report(model, log=print, top: int = 10):
    """로드 뒤 메모리 내역: GPU 할당량과 가장 큰 파라미터/버퍼 top개(장치·dtype)."""
    import torch
    rows = []
    seen = set()
    base = model.get_base_model() if hasattr(model, "get_base_model") else model
    for kind, it in (("param", base.named_parameters()), ("buffer", base.named_buffers())):
        for n, p in it:
            if id(p) in seen:
                continue
            seen.add(id(p))
            nbytes = p.numel() * p.element_size()
            if p.__class__.__name__ == "Params4bit" and getattr(p, "quant_state", None) is not None:
                pass
            rows.append((nbytes, n, kind, str(p.device), str(p.dtype), p.__class__.__name__))
    rows.sort(reverse=True)
    by_dev: Dict[str, int] = {}
    for r in rows:
        by_dev[r[3]] = by_dev.get(r[3], 0) + r[0]
    log("[mem] 파라미터+버퍼 합계(장치별): " + ", ".join(f"{d} {b/2**30:.2f} GiB" for d, b in sorted(by_dev.items())))
    if torch.cuda.is_available():
        log(f"[mem] GPU allocated {torch.cuda.memory_allocated()/2**30:.2f} GiB, reserved {torch.cuda.memory_reserved()/2**30:.2f} GiB, "
            f"total {torch.cuda.get_device_properties(0).total_memory/2**30:.2f} GiB")
    for nbytes, n, kind, dev, dt, cls in rows[:top]:
        log(f"[mem]   {nbytes/2**30:7.3f} GiB  {dev:8s} {dt:15s} {kind:6s} {n}")


def add_lora(model, r: int = 16, alpha: int = 32, dropout: float = 0.0, grad_ckpt: bool = True):
    """prepare_model_for_kbit_training 을 쓰지 않는다(그 함수는 fp16/bf16 파라미터를 전부 fp32 로 바꿔
    embed_tokens_per_layer 5.25 GiB → 10.5 GiB 가 되어 T4 에서 메모리 부족). 대신:
    - 기본 모델 파라미터 동결, gradient checkpointing(use_reentrant=False) 켜기, 입력 임베딩 출력에 requires_grad 설정
    - 정규화·임베딩은 로드한 dtype 그대로 두고, LoRA 파라미터만 fp32 로 둔다."""
    import torch
    from peft import LoraConfig, get_peft_model
    for p in model.parameters():
        p.requires_grad = False
    if grad_ckpt:
        kw = {"use_reentrant": False}
        if hasattr(model, "activation_checkpointing_enable"):
            model.activation_checkpointing_enable(activation_checkpointing_kwargs=kw)
        else:
            model.gradient_checkpointing_enable(gradient_checkpointing_kwargs=kw)
        model.enable_input_require_grads()
    cfg = LoraConfig(r=r, lora_alpha=alpha, lora_dropout=dropout, bias="none", target_modules=LORA_TARGET_REGEX)
    model = get_peft_model(model, cfg)
    for n, p in model.named_parameters():
        if p.requires_grad and "lora_" in n and p.dtype != torch.float32:
            p.data = p.data.to(torch.float32)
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
