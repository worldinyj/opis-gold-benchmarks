"""기준(이전) 경로가 첫 순전파에서 비결정적이라, 새 경로(메모리 절약 + add_lora)를 자기 자신과 반복 비교하고,
기준 경로는 여러 번 돌려 새 경로 값과 일치하는 실행이 있는지 본다."""
import sys, gc
sys.path.insert(0, "/workspace/colab_qlora")
import torch
from transformers import AutoConfig, Gemma4ForConditionalGeneration, AutoTokenizer
from peft import LoraConfig, get_peft_model, PeftModel
import colab_qlora_lib as C, tempfile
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
vr = C.read_jsonl("/workspace/khnp-safety-culture/training/gold_bench/sft_data/single_s2048_sample_v2_inf/fold_0/valid.jsonl")[:4]
common, tid, fid = C.decision_ids(tok)

def train_steps(new):
    torch.manual_seed(1)
    m = make_base()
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
    m.eval(); lg = []
    with torch.no_grad():
        for v in vr:
            lg.append(m(input_ids=torch.tensor([C.encode_score_prompt(tok, v["messages"], common)]), use_cache=False).logits[0, -1].clone())
    del m; gc.collect()
    return losses, w, lg

def dl(a, b): return max(abs(x - y) for x, y in zip(a, b))
def dw(a, b): return max(float((a[n] - b[n]).abs().max()) for n in a)
def dg(a, b): return max(float((x - y).abs().max()) for x, y in zip(a, b))

news = [train_steps(True) for _ in range(2)]
for i in (1,):
    print(f"new vs new rep{i}: loss diff {dl(news[0][0], news[i][0]):.3e}; LoRA weight diff {dw(news[0][1], news[i][1]):.3e}; score logit diff {dg(news[0][2], news[i][2]):.3e}")
print("new losses:", [round(x, 5) for x in news[0][0]])
olds = [train_steps(False) for _ in range(3)]
for i, o in enumerate(olds):
    print(f"old rep{i}: first loss {o[0][0]:.5f}; vs new: loss diff {dl(o[0], news[0][0]):.3e}; weight diff {dw(o[1], news[0][1]):.3e}; score logit diff {dg(o[2], news[0][2]):.3e}")

# 어댑터 저장/재로드 + 수동 로짓 (새 경로)
torch.manual_seed(1)
m = make_base(); C.drop_multimodal(m, log=lambda *a: None); C.offload_ple_to_cpu(m, log=lambda *a: None)
m = C.add_lora(m, grad_ckpt=True); m.eval()
d = tempfile.mkdtemp(); m.save_pretrained(d)
ref = []
with torch.no_grad():
    for v in vr:
        x = torch.tensor([C.encode_score_prompt(tok, v["messages"], common)])
        ref.append((m(input_ids=x, use_cache=False).logits[0, -1].clone(), C.project_logits(m, C.hidden_states(m, x)[:, -1:, :], force_fp32=True)[0, -1].clone()))
fresh = make_base(); C.drop_multimodal(fresh, log=lambda *a: None); C.offload_ple_to_cpu(fresh, log=lambda *a: None)
sc = PeftModel.from_pretrained(fresh, d).eval()
mx1 = mx2 = 0
with torch.no_grad():
    for v, (a, c0) in zip(vr, ref):
        x = torch.tensor([C.encode_score_prompt(tok, v["messages"], common)])
        b = sc(input_ids=x, use_cache=False).logits[0, -1]
        c = C.project_logits(sc, C.hidden_states(sc, x)[:, -1:, :], force_fp32=True)[0, -1]
        mx1 = max(mx1, float((a - b).abs().max())); mx2 = max(mx2, float((b - c).abs().max()))
print(f"reload: saved vs reloaded logits diff {mx1:.3e}; reloaded model vs manual answer-position logits diff {mx2:.3e}")
