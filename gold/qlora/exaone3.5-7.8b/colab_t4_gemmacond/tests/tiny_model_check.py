"""소형 EXAONE 3.5 모델 검사(CPU, GPU 불필요). 마지막 줄 'TINY CHECK OK'.

  GC_PROFILE=exaone3.5-7.8b <venv>/bin/python tests/tiny_model_check.py

확인
  1. 원본 Gemma 코드(gemma4-e4b/colab_t4/colab_qlora_lib.py)와 데이터 순서·학습률 스케줄·손실 함수가 같은 값을 낸다
  2. 실제 EXAONE 토크나이저로 fold_0~2 모든 예제가 잘리지 않고, 판정 토큰이 정답 시작 + 6 위치에 있으며, 토큰을 되돌리면 채팅 템플릿(NFKC 정규화)과 같다
  3. 무작위 소형 EXAONE(실제 원격 코드) + LoRA(프로필 정규식): 7종 projection에만 붙고, 손실 역전파가 LoRA에 닿는다
  4. 점수 경로(hidden_states → project_logits fp32)의 마지막 로짓 == 모델 forward 마지막 로짓
  5. 4bit 사본 검사(prequantize.problem)가 정상 사본은 받고, 덜 복사된 사본과 다른 리비전은 거른다
  6. 저장한 로컬 사본에서 원격 코드로 다시 불러와도 로짓이 같고 임베딩 훅(enable_input_require_grads)이 걸린다
"""
import importlib.util
import json
import math
import os
import sys
import unicodedata
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scripts"))
import gc_lib as C  # noqa: E402

assert C.PROFILE_NAME == "exaone3.5-7.8b", C.PROFILE_NAME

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
            want = unicodedata.normalize("NFKC", tok.apply_chat_template(r["messages"], tokenize=False))  # EXAONE 토크나이저는 NFKC 정규화
            assert tok.decode(ids, clean_up_tokenization_spaces=False) == want, "토큰을 되돌린 글이 템플릿(NFKC)과 다름"
            mx = max(mx, len(ids))
print(f"[2] fold_0~2 전 예제: 판정 토큰 위치 OK, 점수 프롬프트 접두 일치, 최대 {mx}토큰 (max_seq {C.PROFILE['max_seq']})")

# 3·4. 소형 무작위 모델
from transformers import AutoConfig, AutoModelForCausalLM  # noqa: E402

C.patch_remote_classes(C.DEFAULT_BASE_MODEL)
cfg = AutoConfig.from_pretrained(C.DEFAULT_BASE_MODEL, **C.hub_kwargs(C.DEFAULT_BASE_MODEL))
cfg.num_layers = 2; cfg.hidden_size = 128; cfg.intermediate_size = 256
cfg.num_attention_heads = 4; cfg.num_key_value_heads = 2; cfg.head_dim = 32
m = AutoModelForCausalLM.from_config(cfg, trust_remote_code=True, attn_implementation="sdpa").float()
r = C.read_jsonl(D / "fold_0" / "valid.jsonl")[0]
m.eval()
x = torch.tensor([C.encode_score_prompt(tok, r["messages"], common)])
with torch.no_grad():
    full = m(input_ids=x, use_cache=False).logits[0, -1].float()
    mine = C.project_logits(m, C.hidden_states(m, x)[:, -1:, :], force_fp32=True)[0, -1]
print("logit 크기", float(full.abs().max()), "최대 차", float((full - mine).abs().max()), "argmax 같음", int(full.argmax()) == int(mine.argmax()))
assert torch.allclose(full, mine, atol=1e-5), (full - mine).abs().max()
print("[4] 점수 경로 마지막 로짓 == forward 로짓")
# 6. 로컬 사본 경로(Colab 4번 셀 이후와 같은 로드 방식, 양자화만 뺌)
import shutil  # noqa: E402
import tempfile  # noqa: E402
from huggingface_hub import hf_hub_download  # noqa: E402

with tempfile.TemporaryDirectory() as td:
    loc = os.path.join(td, "tiny-exaone-local")
    m.save_pretrained(loc, safe_serialization=True); tok.save_pretrained(loc)
    for f in ("modeling_exaone.py", "configuration_exaone.py"):
        if not os.path.exists(os.path.join(loc, f)):
            shutil.copy(hf_hub_download(C.DEFAULT_BASE_MODEL, f, revision=C.PROFILE["revision"]), os.path.join(loc, f))
    C.patch_remote_classes(loc)
    assert "revision" not in C.hub_kwargs(loc)
    m2 = AutoModelForCausalLM.from_pretrained(loc, dtype=torch.float32, **C.hub_kwargs(loc), **C.PROFILE["load_kwargs"]).eval()
    tok2 = AutoTokenizer.from_pretrained(loc, **C.hub_kwargs(loc))
    assert C.encode_score_prompt(tok2, r["messages"], common) == x[0].tolist()
    with torch.no_grad():
        assert torch.allclose(m2(input_ids=x, use_cache=False).logits[0, -1], full, atol=1e-5)
    m2.enable_input_require_grads()
print("[6] 로컬 사본 로드: 토큰·로짓 동일, 임베딩 훅 OK")
pm = C.add_lora(m)
kinds = sorted({n.split(".lora_A")[0].rsplit(".", 1)[-1] for n, _ in pm.named_parameters() if "lora_A" in n})
outside = [n for n, _ in pm.named_parameters() if "lora_" in n and C.PROFILE["lora_scope"] not in n]
assert kinds == sorted(["q_proj", "k_proj", "v_proj", "out_proj", "c_fc_0", "c_fc_1", "c_proj"]) and not outside, kinds
pm.train()
ids, off = C.encode_train_example(tok, C.read_jsonl(D / "fold_0" / "train.jsonl")[0]["messages"], C.PROFILE["max_seq"])
loss, n, nd = C.example_loss(pm, ids, off, 2.0, torch.device("cpu"))
loss.backward()
g = sum(float(p.grad.abs().sum()) for nme, p in pm.named_parameters() if "lora_B" in nme and p.grad is not None)
assert nd == 1 and math.isfinite(float(loss)) and g > 0, (nd, loss, g)
print(f"[3] LoRA {kinds} 언어 모델 층에만, 손실 {float(loss):.3f}, 판정 토큰 {nd}개, LoRA 기울기 OK")

# 5. 4bit 사본 검사
import prequantize as P  # noqa: E402

with tempfile.TemporaryDirectory() as td:
    q = Path(td) / "m"; q.mkdir()
    (q / "a.bin").write_bytes(b"12345")
    info = {"source": C.PROFILE["base"], "revision": C.PROFILE["revision"], "files": ["a.bin"], "bytes": 5}
    (q / P.INFO).write_text(json.dumps(info))
    assert P.problem(q) == ""
    P.copy_dir(q, Path(td) / "n"); assert P.problem(Path(td) / "n") == ""
    (q / "a.bin").write_bytes(b"123"); assert "크기" in P.problem(q)
    (q / P.INFO).write_text(json.dumps(dict(info, revision="x"))); assert "리비전" in P.problem(q)
print("[5] 4bit 사본 검사 OK")
print("TINY CHECK OK")
