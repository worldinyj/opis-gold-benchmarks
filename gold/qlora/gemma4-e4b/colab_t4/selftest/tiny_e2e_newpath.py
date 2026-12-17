"""tiny_e2e 와 같은 흐름이되, 새 로딩 경로(drop_multimodal + offload_ple_to_cpu + add_lora)를 써서
학습 손실·gradient 가 원래 경로와 같은지, 어댑터 저장/복원·점수화가 되는지 비교."""
import sys, copy, gc
sys.path.insert(0, "/workspace/colab_qlora")
import torch
from transformers import AutoConfig, Gemma4ForConditionalGeneration, AutoTokenizer
from peft import LoraConfig, get_peft_model
import colab_qlora_lib as C

torch.manual_seed(0)
cfg = AutoConfig.from_pretrained("/tmp/hf")
t = cfg.text_config
t.hidden_size = 64; t.intermediate_size = 128; t.num_attention_heads = 4; t.num_key_value_heads = 2
t.hidden_size_per_layer_input = 16; t.num_kv_shared_layers = 0
def make_base():
    torch.manual_seed(0)
    return Gemma4ForConditionalGeneration(cfg).float()
tok = AutoTokenizer.from_pretrained("/workspace/khnp-safety-culture/training/gold_bench/tokenizer")
rows = C.read_jsonl("/workspace/khnp-safety-culture/training/gold_bench/sft_data/single_s2048_sample_v2_inf/fold_0/train.jsonl")[:8]
ex = [C.encode_train_example(tok, r["messages"]) for r in rows]

def train_steps(m, new):
    torch.manual_seed(1)
    if new:
        C.drop_multimodal(m, log=lambda *a: None); C.offload_ple_to_cpu(m, log=lambda *a: None)
        m = C.add_lora(m, grad_ckpt=True)
    else:
        m = get_peft_model(m, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.0, bias="none", target_modules=C.LORA_TARGET_REGEX))
    m.train()
    opt = torch.optim.AdamW([p for p in m.parameters() if p.requires_grad], lr=2e-5, weight_decay=0.01)
    losses = []
    for k, (ids, off) in enumerate(ex):
        loss = C.example_loss(m, ids, off, 2.0, torch.device("cpu"))[0]
        losses.append(float(loss.detach())); (loss / 8).backward()
        if k % 8 == 7:
            opt.step(); opt.zero_grad()
    w = {n: p.detach().clone() for n, p in m.named_parameters() if p.requires_grad}
    return m, losses, w

old_m, old_l, old_w = train_steps(make_base(), False)
old_lg = []
old_m.eval()
vr = C.read_jsonl("/workspace/khnp-safety-culture/training/gold_bench/sft_data/single_s2048_sample_v2_inf/fold_0/valid.jsonl")[:4]
common0, _, _ = C.decision_ids(tok)
with torch.no_grad():
    for v in vr:
        old_lg.append(old_m(input_ids=torch.tensor([C.encode_score_prompt(tok, v["messages"], common0)]), use_cache=False).logits[0, -1].clone())
del old_m
import gc; gc.collect()
new_m, new_l, new_w = train_steps(make_base(), True)

print("same param names:", set(old_w) == set(new_w), "count", sum(v.numel() for v in new_w.values()))
print("losses old:", [round(x, 5) for x in old_l])
print("losses new:", [round(x, 5) for x in new_l])
print("max|loss diff| =", max(abs(a - b) for a, b in zip(old_l, new_l)))
print("max|LoRA weight diff after 1 update| =", max(float((old_w[n] - new_w[n]).abs().max()) for n in old_w))
print("PLE device new:", C.lm_parts(new_m)[0].embed_tokens_per_layer.weight.device)

# 어댑터 저장 → 새 경로로 읽은 기본 모델에 얹기 (score_colab 경로)
from peft import PeftModel
import tempfile, os
d = tempfile.mkdtemp(); new_m.save_pretrained(d)
torch.manual_seed(0); fresh = Gemma4ForConditionalGeneration(cfg).float(); C.drop_multimodal(fresh, log=lambda *a: None); C.offload_ple_to_cpu(fresh, log=lambda *a: None)
sc = PeftModel.from_pretrained(fresh, d).eval()
common, tid, fid = C.decision_ids(tok)
new_m.eval()
mx_ref = mx_manual = 0.0
with torch.no_grad():
    for v in vr:
        ids = C.encode_score_prompt(tok, v["messages"], common); x = torch.tensor([ids])
        a = old_lg[vr.index(v)]
        b = sc(input_ids=x, use_cache=False).logits[0, -1]
        c = C.project_logits(sc, C.hidden_states(sc, x)[:, -1:, :], force_fp32=True)[0, -1]
        mx_ref = max(mx_ref, float((a - b).abs().max())); mx_manual = max(mx_manual, float((b - c).abs().max()))
print(f"score logits: old path vs new path+reload max diff {mx_ref:.3e}; reloaded model logits vs manual answer-position logits max diff {mx_manual:.3e}")
