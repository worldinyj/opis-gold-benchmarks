"""소형 Gemma 4 모델 검사(CPU, GPU 불필요): 설치된 transformers/peft의 Gemma 4 코드로 학습·채점 경로가 동작하는지 확인한다.
가중치는 받지 않고 허브 config(리비전 고정)만 작게 바꿔 무작위 초기화한다. 토크나이저는 실제 것을 쓴다.

  .venv/bin/python tests/tiny_model_check.py scripts      # 필요: torch, transformers==5.26.0, peft==0.22.0, data/train.jsonl

확인: 멀티모달 제거 후 LoRA가 language_model 층 7개 projection에만 적용 · 판정 가중 손실 역전파 · 판정 토큰 위치 ·
logits_to_keep=1 == 전체 마지막 · 학습/채점 프롬프트 접두 일치 · PLE CPU 훅 경로의 출력 동일.
마지막 줄 'TINY CHECK OK'.
"""
import json
import sys

import peft
import torch
import transformers

sys.path.insert(0, sys.argv[1])
print("transformers", transformers.__version__, "peft", peft.__version__)
from peft import LoraConfig, get_peft_model  # noqa: E402
from transformers import AutoConfig, AutoModelForImageTextToText  # noqa: E402

from common import (  # noqa: E402
    DECISION_PREFIX, DEFAULT_TARGETS, HUB_ID, _attn_impl, _inner, completion_loss, decision_token_ids, drop_multimodal,
    hub_kwargs, load_tokenizer, lora_target_spec, offload_ple_to_cpu, render_prompt, tokenize_example,
)

torch.manual_seed(0)
cfg0 = AutoConfig.from_pretrained(HUB_ID, **hub_kwargs(HUB_ID))
d = cfg0.to_dict()
tcd = d["text_config"]
L = 2
tcd.update(num_hidden_layers=L, hidden_size=64, intermediate_size=128, num_attention_heads=2, num_key_value_heads=1,
           head_dim=32, hidden_size_per_layer_input=16, num_kv_shared_layers=0)
if tcd.get("global_head_dim"):
    tcd["global_head_dim"] = 32
if tcd.get("layer_types"):
    tcd["layer_types"] = ["sliding_attention", "full_attention"]
if tcd.get("per_layer_config"):  # 원본: 전역 attention 층(5, 11, …, 41)만 head_dim 512 → 소형에서는 1번 층만 64
    tcd["per_layer_config"] = {"01": {"head_dim": 64}}
for sub in ("vision_config", "audio_config"):
    if d.get(sub):
        for k, v in dict(num_hidden_layers=1, hidden_size=32, intermediate_size=64, num_attention_heads=2,
                         num_key_value_heads=1, head_dim=16).items():
            if k in d[sub]:
                d[sub][k] = v
cfg = type(cfg0).from_dict(d)
tc = cfg.text_config
m = AutoModelForImageTextToText.from_config(cfg, attn_implementation=_attn_impl())
print(type(m).__name__, "| 층", tc.num_hidden_layers, "| PLE",
      type(getattr(_inner(m).language_model, "embed_tokens_per_layer", None)).__name__)
drop_multimodal(m)

tok = load_tokenizer(HUB_ID)
print("판정 토큰", decision_token_ids(tok))
ex = json.loads(open(sys.argv[1] + "/../data/train.jsonl", encoding="utf-8").readline())
t = tokenize_example(tok, ex["messages"])
ids = torch.tensor([t["input_ids"]])
C = t["completion_len"]

# 채점 경로(LoRA 전): logits_to_keep=1 == 전체 마지막
m.eval()
x = tok(render_prompt(tok, ex["messages"]), add_special_tokens=False).input_ids
x += tok(DECISION_PREFIX, add_special_tokens=False).input_ids
with torch.no_grad():
    lg = m(input_ids=torch.tensor([x]), logits_to_keep=1, use_cache=False).logits
    full = m(input_ids=torch.tensor([x]), use_cache=False).logits[:, -1:]
keep_ok = torch.allclose(lg, full, atol=1e-4)
prefix_ok = x == t["input_ids"][: len(x)]
print("eval logits", tuple(lg.shape), "| keep=1 == full last:", keep_ok, "| prefix match:", prefix_ok,
      "| bos 1개:", x.count(tok.bos_token_id) == 1)

# PLE CPU 훅: 훅을 거친 출력이 같은지
offload_ple_to_cpu(m)
with torch.no_grad():
    lg2 = m(input_ids=torch.tensor([x]), logits_to_keep=1, use_cache=False).logits
print("PLE 훅 후 동일:", torch.allclose(lg, lg2, atol=1e-6))

# 학습 경로
m.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
m.train()
m.enable_input_require_grads()
pm = get_peft_model(m, LoraConfig(r=8, lora_alpha=16, target_modules=lora_target_spec(DEFAULT_TARGETS.split(",")),
                                  task_type="CAUSAL_LM"))
names = [n for n, _ in pm.named_parameters() if "lora_A" in n]
kinds = sorted({n.split(".lora_A")[0].split(".")[-1] for n in names})
print("LoRA modules:", kinds, "| 모듈 수", len(names), "| language_model 밖:", [n for n in names if "language_model" not in n][:3])
w = torch.ones(1, C)
w[0, t["decision_index"]] = 16
loss, ce = completion_loss(pm, ids, torch.tensor(C), w)
loss.backward()
grad_ok = any(p.grad is not None and p.grad.abs().sum() > 0 for n, p in pm.named_parameters() if "lora" in n)
print(f"seq {ids.shape[1]} completion {C} loss {loss.item():.3f} lora_grad_ok {grad_ok}")
print("decision token:", tok.convert_ids_to_tokens(t["input_ids"][-C + t["decision_index"]]),
      "| last:", tok.convert_ids_to_tokens(t["input_ids"][-1]))

# Trainer와 같은 경로: accelerate prepare_model이 모델 전체를 가속기로 .to() 해도 PLE 표는 CPU에 남고 학습이 돌아야 한다
# (Colab 스모크 오류 재현: index on cpu, weight on cuda:0)
ple_ok = True
from accelerate import Accelerator
acc = Accelerator()
if acc.device.type != "cpu":
    pm.zero_grad()
    pm2 = acc.prepare_model(pm)
    ple = _inner(m).language_model.embed_tokens_per_layer
    with torch.no_grad():
        loss_cpu = loss.item()
    loss2, _ = completion_loss(pm2, ids.to(acc.device), torch.tensor(C), w.to(acc.device))
    loss2.backward()
    ple_ok = ple.weight.device.type == "cpu" and ple.embed_scale.device.type == "cpu" and abs(loss2.item() - loss_cpu) < 1e-2
    print(f"[{acc.device}] prepare 후 PLE 장치 {ple.weight.device} | loss {loss2.item():.3f} (cpu {loss_cpu:.3f}) | ok {ple_ok}")
else:
    print("가속기 없음: prepare_model 장치 점검 생략")
assert kinds == sorted(DEFAULT_TARGETS.split(",")) and grad_ok and keep_ok and prefix_ok and ple_ok
print("TINY CHECK OK")
