"""작은 무작위 Gemma 4 모델(CPU)로 학습 루프 핵심·체크포인트 저장/복원·점수화 형식·지표를 점검."""
import sys, json, shutil, time
from pathlib import Path
sys.path.insert(0, "/workspace/colab_qlora")
import numpy as np, torch
from transformers import AutoConfig, Gemma4ForConditionalGeneration, AutoTokenizer
import colab_qlora_lib as C
from peft import LoraConfig, get_peft_model, set_peft_model_state_dict
from safetensors.torch import load_file

torch.manual_seed(0)
cfg = AutoConfig.from_pretrained("/tmp/hf")
t = cfg.text_config
t.hidden_size = 64; t.intermediate_size = 128; t.num_attention_heads = 4; t.num_key_value_heads = 2
t.hidden_size_per_layer_input = 16; t.num_kv_shared_layers = 0
model = Gemma4ForConditionalGeneration(cfg).float()
tok = AutoTokenizer.from_pretrained("/workspace/khnp-safety-culture/training/gold_bench/tokenizer")
common, tid, fid = C.decision_ids(tok)
print("decision ids", len(common), tid, fid)
model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.0, bias="none", target_modules=C.LORA_TARGET_REGEX))
lm_mods = sorted({n.split(".lora_")[0] for n, p in model.named_parameters() if "lora_" in n})
print("LoRA modules", len(lm_mods), "non-LM:", [m for m in lm_mods if "language_model.layers" not in m])
print("trainable", sum(p.numel() for p in model.parameters() if p.requires_grad))

root = Path("/workspace/colab_qlora/selftest/fake_root")
if root.exists(): shutil.rmtree(root)
data = root / "data" / C.VARIANT / "fold_0"; data.mkdir(parents=True)
src = Path("/workspace/khnp-safety-culture/training/gold_bench/sft_data/single_s2048_sample_v2_inf/fold_0")
rows = C.read_jsonl(src / "train.jsonl")[:16]
with open(data / "train.jsonl", "w") as f:
    for r in rows: f.write(json.dumps(r, ensure_ascii=False) + "\n")
vr = C.read_jsonl(src / "valid.jsonl"); mr = C.read_jsonl(src / "meta_valid.jsonl")
keep = [i for i, m in enumerate(mr) if m["case_id"] in ("ROOT-001", "ROOT-002")]
with open(data / "valid.jsonl", "w") as f:
    for i in keep: f.write(json.dumps(vr[i], ensure_ascii=False) + "\n")
with open(data / "meta_valid.jsonl", "w") as f:
    for i in keep: f.write(json.dumps(mr[i], ensure_ascii=False) + "\n")

train = [C.encode_train_example(tok, r["messages"]) for r in rows]
iters, updates, warm = C.plan_iters(len(train)); print("plan", iters, updates, warm)
order = C.mlx_training_order([len(x[0]) for x in train], 0, iters)
dev = torch.device("cpu")
params = [p for p in model.parameters() if p.requires_grad]
opt = torch.optim.AdamW(params, lr=2e-5, weight_decay=0.01)
sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda u: C.mlx_lr(u, 2e-5, updates, warm) / 2e-5)
adir = root / "adapters" / C.run_name(0, "fold_0"); adir.mkdir(parents=True)
lrs = []
def run(start, end, save_at):
    model.train(); opt.zero_grad()
    for it in range(start + 1, end + 1):
        ids, off = train[order[it - 1]]
        loss, n, nd = C.example_loss(model, ids, off, 2.0, dev)
        assert nd == 1
        (loss / 8).backward()
        if it % 8 == 0:
            lrs.append(sched.get_last_lr()[0]); opt.step(); sched.step(); opt.zero_grad()
        if it in save_at:
            cd = adir / f"ckpt_{it:07d}"
            def w(tmp, it=it):
                model.save_pretrained(str(tmp)); torch.save({"iter": it, "optimizer": opt.state_dict(), "scheduler": sched.state_dict()}, tmp / "state.pt")
            C.atomic_save_dir(w, cd)
t0 = time.time(); run(0, 8, {8}); print("8 iters sec", round(time.time() - t0, 1), "lrs", [f"{x:.2e}" for x in lrs])
snap = {n: p.detach().clone() for n, p in model.named_parameters() if p.requires_grad}
run(8, 16, set())
cont = {n: p.detach().clone() for n, p in model.named_parameters() if p.requires_grad}
# 복원 후 다시 8 step → 같은 가중치인지
cd = adir / "ckpt_0000008"
set_peft_model_state_dict(model, load_file(str(cd / "adapter_model.safetensors")))
st = torch.load(cd / "state.pt", weights_only=False); opt.load_state_dict(st["optimizer"]); sched.load_state_dict(st["scheduler"])
run(8, 16, set())
diff = max(float((p.detach() - snap[n]).abs().max()) for n, p in model.named_parameters() if p.requires_grad)
diff2 = max(float((p.detach() - snap[n]).abs().max()) for n, p in model.named_parameters() if p.requires_grad)
print("resume: ckpts", C.list_ckpts(adir), "max|uninterrupted - resumed| =", max(float((cont[n]-p.detach()).abs().max()) for n,p in model.named_parameters() if p.requires_grad), "change since ckpt", max(float((cont[n]-snap[n]).abs().max()) for n in cont))
after = {n: p.detach().clone() for n, p in model.named_parameters() if p.requires_grad}
model.save_pretrained(str(adir))

# 점수화 (score_colab 의 계산 부분을 그대로)
valid = C.read_jsonl(data / "valid.jsonl"); meta = C.read_jsonl(data / "meta_valid.jsonl")
model.eval()
out = root / "preds" / C.score_filename(0, "fold_0"); out.parent.mkdir(parents=True)
cases = []
recs = {}
for v, m in zip(valid, meta):
    ids = C.encode_score_prompt(tok, v["messages"], common)
    x = torch.tensor([ids])
    with torch.no_grad():
        h = C.hidden_states(model, x)[:, -1:, :]
        lg_manual = C.project_logits(model, h, force_fp32=True)[0, -1].float()
        lg_model = model(input_ids=x, use_cache=False).logits[0, -1].float()
    assert torch.allclose(lg_manual, lg_model, atol=1e-4), (lg_manual - lg_model).abs().max()
    lp = torch.log_softmax(lg_manual, -1); lt, lf = float(lp[tid]), float(lp[fid])
    import math
    pw = 1 / (1 + math.exp(lf - lt))
    cid, code = m["case_id"], m["attributes"][0]
    if cid not in recs: recs[cid] = []; cases.append(cid)
    recs[cid].append({"attribute": code, "vulnerable": pw >= 0.5, "rationale": "", "evidence": [], "parse_ok": True, "p_weak": pw,
                      "logp_true": round(lt, 4), "logp_false": round(lf, 4), "principle": code[:2], "prompt_tokens": len(ids) - len(common), "context_para_ids": []})
with open(out, "w") as f:
    for cid in cases:
        f.write(json.dumps({"case_id": cid, "model": "colab:tiny", "attributes": recs[cid], "n_llm_calls": len(recs[cid]), "seconds": 0, "raw": {}, "config": {"score_fp32": True}}, ensure_ascii=False) + "\n")
print("manual last-logits == model logits: OK")
rows_ = C.load_score_rows(out, data / "meta_valid.jsonl")
print("summary", {k: (round(v, 4) if isinstance(v, float) else v) for k, v in C.summarize(rows_).items()})

# 실제 맥 점수 파일로 compare 지표가 cv_lib/pooled.py 와 같은지
for k in range(3):
    p = Path(f"/workspace/cv_scores/fp32/single_s2048_sample_v2_inf_bal_lr2e5e2s1-fold_{k}-score-fold_{k}-fp32.jsonl")
    s = C.summarize(C.load_score_rows(p, Path(f"/workspace/khnp-safety-culture/training/gold_bench/sft_data/single_s2048_sample_v2_inf/fold_{k}/meta_valid.jsonl")))
    print(f"mac s1 fold_{k}: n={s['n']} weak={s['weak']} AUC={s['auc']:.4f} F1@0.5={s['f1_05']:.3f} best {s['best_f1']:.3f}@{s['best_thr']:.3f} sd={s['sd_logit_p']:.3f} p {s['p_min']:.4f}-{s['p_max']:.4f}")
