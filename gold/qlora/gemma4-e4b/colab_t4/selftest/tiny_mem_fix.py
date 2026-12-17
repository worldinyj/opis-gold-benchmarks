"""T4 메모리 수정 점검: 작은 무작위 Gemma 4 (비전·오디오 타워 포함) CPU.
- drop_multimodal / offload_ple_to_cpu 뒤에도 은닉 상태·손실·점수 로짓이 원래와 같은지
- prepare_model_for_kbit_training 없이 add_lora: LoRA 파라미터 수, dtype, gradient checkpointing 에서 LoRA gradient 가 흐르는지
- 실제 설정으로 meta 장치에서 LoRA 파라미터 수가 34.88M 인지"""
import sys, json, inspect
sys.path.insert(0, "/workspace/colab_qlora")
import torch
from transformers import AutoConfig, Gemma4ForConditionalGeneration, AutoTokenizer
import colab_qlora_lib as C

print("PYTORCH_CUDA_ALLOC_CONF =", __import__("os").environ.get("PYTORCH_CUDA_ALLOC_CONF"))
torch.manual_seed(0)
cfg = AutoConfig.from_pretrained("/tmp/hf")
t = cfg.text_config
t.hidden_size = 64; t.intermediate_size = 128; t.num_attention_heads = 4; t.num_key_value_heads = 2
t.hidden_size_per_layer_input = 16; t.num_kv_shared_layers = 0
model = Gemma4ForConditionalGeneration(cfg).float().eval()
tok = AutoTokenizer.from_pretrained("/workspace/khnp-safety-culture/training/gold_bench/tokenizer")
rows = C.read_jsonl("/workspace/khnp-safety-culture/training/gold_bench/sft_data/single_s2048_sample_v2_inf/fold_0/train.jsonl")[:3]
ex = [C.encode_train_example(tok, r["messages"]) for r in rows]
common, tid, fid = C.decision_ids(tok)

def snapshot(m):
    hs, ls = [], []
    with torch.no_grad():
        for ids, off in ex:
            hs.append(C.hidden_states(m, torch.tensor([ids])).clone())
            ls.append(float(C.example_loss(m, ids, off, 2.0, torch.device("cpu"))[0]))
        ids = C.encode_score_prompt(tok, rows[0]["messages"][:2], common)
        h = C.hidden_states(m, torch.tensor([ids]))[:, -1:, :]
        lg = C.project_logits(m, h, force_fp32=True).clone()
    return hs, ls, lg

ref_h, ref_l, ref_lg = snapshot(model)
C.drop_multimodal(model)
C.offload_ple_to_cpu(model)
h2, l2, lg2 = snapshot(model)
dh = max(float((a - b).abs().max()) for a, b in zip(ref_h, h2))
dl = max(abs(a - b) for a, b in zip(ref_l, l2))
dlg = float((ref_lg - lg2).abs().max())
ple = C.lm_parts(model)[0].embed_tokens_per_layer
print(f"offload: PLE device={ple.weight.device}; max|hidden diff|={dh:.3e}; max|loss diff|={dl:.3e}; max|score logit diff|={dlg:.3e}")
inner = model.model
print("towers:", {n: getattr(inner, n, 'absent') for n in ['vision_tower','audio_tower','embed_vision','embed_audio']})
C.memory_report(model, top=5)

# add_lora without prepare_model_for_kbit_training
dtypes_before = {n: p.dtype for n, p in model.named_parameters()}
model = C.add_lora(model, grad_ckpt=True)
lora = [(n, p) for n, p in model.named_parameters() if p.requires_grad]
print("trainable tensors", len(lora), "all lora:", all("lora_" in n for n, _ in lora), "dtypes", {str(p.dtype) for _, p in lora})
changed = [n for n, p in model.named_parameters() if not p.requires_grad and n.replace("base_model.model.", "") in dtypes_before and dtypes_before[n.replace("base_model.model.", "")] != p.dtype]
print("non-trainable dtype changed:", changed[:5])
print("gradient_checkpointing:", getattr(model.base_model.model, "is_gradient_checkpointing", None))
model.train()
ids, off = ex[0]
loss = C.example_loss(model, ids, off, 2.0, torch.device("cpu"))[0]
loss.backward()
g = [p.grad for _, p in lora]
nb = [x for x in g if x is not None and float(x.abs().sum()) > 0]
print(f"loss={float(loss):.4f}; LoRA tensors with nonzero grad: {len(nb)}/{len(lora)}; B-matrices nonzero: {sum(1 for n,p in lora if 'lora_B' in n and p.grad is not None and float(p.grad.abs().sum())>0)}")

# real config param count on meta device
from peft import LoraConfig, get_peft_model
cfg = AutoConfig.from_pretrained("/tmp/hf")
with torch.device("meta"):
    real = Gemma4ForConditionalGeneration(cfg)
real = get_peft_model(real, LoraConfig(r=16, lora_alpha=32, target_modules=C.LORA_TARGET_REGEX))
n = sum(p.numel() for p in real.parameters() if p.requires_grad)
mods = {nm.split(".lora_")[0] for nm, p in real.named_parameters() if "lora_" in nm}
print(f"real config: LoRA modules {len(mods)}, trainable {n/1e6:.3f}M (Mac 34.882M)")
