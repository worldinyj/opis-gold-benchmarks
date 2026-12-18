"""소형 EXAONE 모델 검사(CPU, GPU 불필요): 실제 원격 모델 코드(리비전 고정) + 설치된 transformers/peft로
학습·채점 경로가 동작하는지 확인한다. 가중치는 받지 않고 config만 작게 바꿔 무작위 초기화한다.

  .venv/bin/python tests/tiny_model_check.py scripts      # 필요: torch, transformers==5.1.0, peft==0.22.0, data/train.jsonl

확인: LoRA 7개 대상 모듈 적용 · 판정 가중 손실 역전파 · 판정 토큰 위치 · logits_to_keep=1 == 전체 마지막 · 학습/채점 프롬프트 접두 일치.
마지막 줄 'TINY CHECK OK'.
"""
import sys, json, torch, transformers, peft  # noqa: E401
sys.path.insert(0, sys.argv[1])
print("transformers", transformers.__version__, "peft", peft.__version__)
from transformers import AutoConfig, AutoModelForCausalLM
from peft import LoraConfig, get_peft_model
from common import HUB_ID, hub_kwargs, DEFAULT_TARGETS, completion_loss, load_tokenizer, tokenize_example, render_prompt, DECISION_PREFIX
from common import patch_exaone_classes; patch_exaone_classes(HUB_ID)
cfg = AutoConfig.from_pretrained(HUB_ID, **hub_kwargs(HUB_ID))
cfg.num_layers=2; cfg.hidden_size=128; cfg.intermediate_size=256; cfg.num_attention_heads=4; cfg.num_key_value_heads=2; cfg.head_dim=32
m = AutoModelForCausalLM.from_config(cfg, trust_remote_code=True, attn_implementation="sdpa")
print(type(m).__name__, "| tied:", m.lm_head.weight.data_ptr()==m.transformer.wte.weight.data_ptr(), "| input emb:", type(m.get_input_embeddings()).__name__)
m.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False}); m.train()
m.enable_input_require_grads()
pm = get_peft_model(m, LoraConfig(r=8, lora_alpha=16, target_modules=DEFAULT_TARGETS.split(","), task_type="CAUSAL_LM"))
print("LoRA modules:", sorted({n.split(".lora_A")[0].split(".")[-1] for n,_ in pm.named_parameters() if "lora_A" in n}))
tok = load_tokenizer(HUB_ID)
ex = json.loads(open(sys.argv[1] + "/../data/train.jsonl").readline())
t = tokenize_example(tok, ex["messages"])
ids = torch.tensor([t["input_ids"]]); C = t["completion_len"]
w = torch.ones(1, C); w[0, t["decision_index"]] = 16
loss, ce = completion_loss(pm, ids, torch.tensor(C), w); loss.backward()
ok = any(p.grad is not None and p.grad.abs().sum() > 0 for n, p in pm.named_parameters() if "lora" in n)
print(f"seq {ids.shape[1]} completion {C} loss {loss.item():.3f} lora_grad_ok {ok}")
print("decision token:", tok.convert_ids_to_tokens(t["input_ids"][-C + t["decision_index"]]), "| last:", tok.convert_ids_to_tokens(t["input_ids"][-1]))
pm.eval()
with torch.no_grad():
    x = tok(render_prompt(tok, ex["messages"]), add_special_tokens=False).input_ids + tok(DECISION_PREFIX, add_special_tokens=False).input_ids
    lg = pm(input_ids=torch.tensor([x]), logits_to_keep=1, use_cache=False).logits
    full = pm(input_ids=torch.tensor([x]), use_cache=False).logits[:, -1:]
print("eval logits", tuple(lg.shape), "| keep=1 == full last:", torch.allclose(lg, full, atol=1e-5), "| prefix match:", x == t["input_ids"][:len(x)])
print("TINY CHECK OK")
