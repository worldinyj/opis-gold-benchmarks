"""소형 Qwen3 모델 검사(CPU, GPU 불필요). 마지막 줄 'TINY CHECK OK'.

  GC_PROFILE=qwen3-8b <venv>/bin/python tests/tiny_model_check.py

확인
  1. 원본 Gemma 코드(gemma4-e4b/colab_t4/colab_qlora_lib.py)와 데이터 순서·학습률 스케줄·손실 함수가 같은 값을 낸다
  2. 실제 Qwen 토크나이저로 fold_0~2 모든 예제가 잘리지 않고, 판정 토큰이 정답 시작 + 4 위치에 있다
  3. 무작위 소형 Qwen3 + LoRA(프로필 정규식): 7종 projection에만 붙고, 손실 역전파가 LoRA에 닿는다
  4. 점수 경로(hidden_states → project_logits fp32)의 마지막 로짓 == 모델 forward 마지막 로짓
"""
import importlib.util
import json
import math
import os
import sys
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scripts"))
import gc_lib as C  # noqa: E402

assert C.PROFILE_NAME == "qwen3-8b", C.PROFILE_NAME

# 1. 원본과 같은 계산
orig_path = HERE.parent.parent / "gemma4-e4b" / "colab_t4" / "colab_qlora_lib.py"
spec = importlib.util.spec_from_file_location("orig", orig_path)
O = importlib.util.module_from_spec(spec)
spec.loader.exec_module(O)
lens = [100 + (i * 37) % 900 for i in range(269)]
assert C.mlx_training_order(lens, 0, 544) == O.mlx_training_order(lens, 0, 544)
assert C.plan_iters(269) == O.plan_iters(269) == (544, 68, 3), C.plan_iters(269)
assert all(C.mlx_lr(u, 2e-5, 68, 3) == O.mlx_lr(u, 2e-5, 68, 3) for u in range(70))
torch.manual_seed(0)
lg, tg = torch.randn(30, 50), torch.randint(0, 50, (30,))
tg[4] = 7
a = C.balanced_loss_from_logits(lg, tg, 1, 2.0, 4, 7, 9)
b = O.balanced_loss_from_logits(lg, tg, 1, 2.0, 4, 7, 9)
assert torch.equal(a[0], b[0]) and a[2] == b[2] == 1
print("[1] 원본 Gemma 코드와 데이터 순서·학습률·손실 동일")

# 2. 실제 토크나이저로 데이터 점검
from transformers import AutoTokenizer  # noqa: E402

tok = AutoTokenizer.from_pretrained(C.DEFAULT_BASE_MODEL, **C.hub_kwargs(C.DEFAULT_BASE_MODEL))
common, tid, fid = C.decision_ids(tok)
assert (len(common), tid, fid) == (C.DECISION_OFFSET, C.TRUE_ID, C.FALSE_ID), (common, tid, fid)
D = HERE / "data" / C.VARIANT
mx = 0
for fold in C.FOLDS:
    for sp in ("train", "valid", "test"):
        for r in C.read_jsonl(D / fold / f"{sp}.jsonl"):
            ids, off = C.encode_train_example(tok, r["messages"], C.PROFILE["max_seq"])
            assert ids[off + C.DECISION_OFFSET] in (tid, fid)
            sp_ids = C.encode_score_prompt(tok, r["messages"], common)
            assert ids[: len(sp_ids)] == sp_ids, "점수 프롬프트가 학습 토큰의 접두가 아님"
            mx = max(mx, len(ids))
print(f"[2] fold_0~2 전 예제: 판정 토큰 위치 OK, 점수 프롬프트 접두 일치, 최대 {mx}토큰 (max_seq {C.PROFILE['max_seq']})")

# 3·4. 소형 무작위 모델
from transformers import AutoConfig, AutoModelForCausalLM  # noqa: E402

cfg = AutoConfig.from_pretrained(C.DEFAULT_BASE_MODEL, **C.hub_kwargs(C.DEFAULT_BASE_MODEL))
d = cfg.to_dict()
d.pop("quantization_config", None)
d.update(num_hidden_layers=2, hidden_size=64, intermediate_size=128, num_attention_heads=2, num_key_value_heads=1,
         head_dim=32, max_window_layers=2, layer_types=["full_attention"] * 2)
cfg = type(cfg).from_dict(d)
m = AutoModelForCausalLM.from_config(cfg, attn_implementation="sdpa").float()  # config 기본 dtype이 bf16이라 fp32로 맞춰 비교
r = C.read_jsonl(D / "fold_0" / "valid.jsonl")[0]
m.eval()
x = torch.tensor([C.encode_score_prompt(tok, r["messages"], common)])
with torch.no_grad():
    full = m(input_ids=x, use_cache=False).logits[0, -1].float()
    mine = C.project_logits(m, C.hidden_states(m, x)[:, -1:, :], force_fp32=True)[0, -1]
print("logit 크기", float(full.abs().max()), "최대 차", float((full - mine).abs().max()), "argmax 같음", int(full.argmax()) == int(mine.argmax()))
assert torch.allclose(full, mine, atol=1e-5), (full - mine).abs().max()
print("[4] 점수 경로 마지막 로짓 == forward 로짓")
pm = C.add_lora(m)
kinds = sorted({n.split(".lora_A")[0].rsplit(".", 1)[-1] for n, _ in pm.named_parameters() if "lora_A" in n})
outside = [n for n, _ in pm.named_parameters() if "lora_" in n and C.PROFILE["lora_scope"] not in n]
assert kinds == sorted(["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]) and not outside, kinds
pm.train()
ids, off = C.encode_train_example(tok, C.read_jsonl(D / "fold_0" / "train.jsonl")[0]["messages"], C.PROFILE["max_seq"])
loss, n, nd = C.example_loss(pm, ids, off, 2.0, torch.device("cpu"))
loss.backward()
g = sum(float(p.grad.abs().sum()) for nme, p in pm.named_parameters() if "lora_B" in nme and p.grad is not None)
assert nd == 1 and math.isfinite(float(loss)) and g > 0, (nd, loss, g)
print(f"[3] LoRA {kinds} 언어 모델 층에만, 손실 {float(loss):.3f}, 판정 토큰 {nd}개, LoRA 기울기 OK")
print("TINY CHECK OK")
