import sys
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
rows = C.read_jsonl("/workspace/khnp-safety-culture/training/gold_bench/sft_data/single_s2048_sample_v2_inf/fold_0/train.jsonl")[:3]
ex = [C.encode_train_example(tok, r["messages"]) for r in rows]
def losses(m):
    m.train(); out = []
    for ids, off in ex:
        out.append(float(C.example_loss(m, ids, off, 2.0, torch.device("cpu"))[0].detach()))
    return out
for rep in range(2):
    torch.manual_seed(1)
    m = get_peft_model(make_base(), LoraConfig(r=16, lora_alpha=32, lora_dropout=0.0, bias="none", target_modules=C.LORA_TARGET_REGEX))
    print("old-style rep", rep, [round(x, 5) for x in losses(m)])
    del m
for rep in range(2):
    torch.manual_seed(1)
    m = make_base(); C.drop_multimodal(m, log=lambda *a: None); C.offload_ple_to_cpu(m, log=lambda *a: None)
    m = C.add_lora(m, grad_ckpt=True)
    print("new-style rep", rep, [round(x, 5) for x in losses(m)])
    del m
# eval mode, no checkpointing effect
torch.manual_seed(1)
m = make_base(); m.eval()
with torch.no_grad():
    a = C.hidden_states(m, torch.tensor([ex[0][0]])).clone()
C.drop_multimodal(m, log=lambda *a: None); C.offload_ple_to_cpu(m, log=lambda *a: None)
with torch.no_grad():
    b = C.hidden_states(m, torch.tensor([ex[0][0]])).clone()
print("eval hidden max diff after offload", float((a - b).abs().max()))
# 기준(old) 경로를 여러 번 돌려 값이 흔들리는지, 새 경로와 같아지는 경우가 있는지
old_first = []
for rep in range(4):
    torch.manual_seed(1)
    m = get_peft_model(make_base(), LoraConfig(r=16, lora_alpha=32, lora_dropout=0.0, bias="none", target_modules=C.LORA_TARGET_REGEX))
    old_first.append(round(losses(m)[0], 5)); del m
print("old-style first loss over 4 reps:", old_first)
# 기준 경로 + gradient checkpointing (같은 체크포인팅 조건에서 비교)
for rep in range(3):
    torch.manual_seed(1)
    m = make_base()
    for p in m.parameters(): p.requires_grad = False
    m.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    m.enable_input_require_grads()
    m = get_peft_model(m, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.0, bias="none", target_modules=C.LORA_TARGET_REGEX))
    print("old-style + ckpt rep", rep, [round(x, 5) for x in losses(m)]); del m

for nth in (None, 1):
    if nth: torch.set_num_threads(nth)
    vals = []
    for rep in range(4):
        torch.manual_seed(1)
        m = make_base(); C.drop_multimodal(m, log=lambda *a: None); C.offload_ple_to_cpu(m, log=lambda *a: None)
        m = C.add_lora(m, grad_ckpt=True)
        vals.append(round(losses(m)[0], 5)); del m
    print("new-style threads", nth or torch.get_num_threads(), "first loss x4:", vals)
    vals = []
    for rep in range(4):
        torch.manual_seed(1)
        m = make_base(); C.drop_multimodal(m, log=lambda *a: None); C.offload_ple_to_cpu(m, log=lambda *a: None)
        m = C.add_lora(m, grad_ckpt=True); m.eval()
        with torch.no_grad():
            vals.append(round(float(C.example_loss(m, ex[0][0], ex[0][1], 2.0, torch.device("cpu"))[0]), 5))
        del m
    print("new-style eval threads", nth or torch.get_num_threads(), "first loss x4:", vals)
