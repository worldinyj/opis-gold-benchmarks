"""G2 벤치마크: 실제 학습과 같은 경로(fp16 compute, fp16 AMP, completion 손실, 옵티마이저)로
피크 VRAM·tok/s를 측정한다. T-A 데이터는 약 2,300~3,072토큰이므로 그 구간을 잰다.

사용 예 (PowerShell):
  python scripts/bench_qlora.py                                               # 8B, seq 2048/2560/3072
  $env:EMBED_ON_CPU="1"; python scripts/bench_qlora.py                        # 임베딩 CPU 이동(8B 실험)
  $env:BASE_MODEL="unsloth/Qwen3-4B-Instruct-2507-unsloth-bnb-4bit"; python scripts/bench_qlora.py
  $env:SEQS="3072"; $env:SOAK_MINUTES="30"; python scripts/bench_qlora.py     # 2-4 연속 안정성 테스트

환경 변수: BASE_MODEL, SEQS(쉼표 구분), KEEP(completion 길이 가정, 기본 160), OPTIM(adamw_bnb_8bit|adamw_torch),
  LORA_R, EMBED_ON_CPU, SOAK_MINUTES
"""
import time

import torch
from peft import LoraConfig, get_peft_model

from common import DEFAULT_BASE, completion_loss, ensure_trainable_fp32, env, load_4bit_model

BASE = env("BASE_MODEL", DEFAULT_BASE)
SEQS = [int(s) for s in env("SEQS", "2048,2560,3072").split(",")]
KEEP = env("KEEP", 160, int)
OPTIM = env("OPTIM", "adamw_bnb_8bit")
LORA_R = env("LORA_R", 16, int)
EMBED_ON_CPU = bool(env("EMBED_ON_CPU", 0, int))
SOAK_MINUTES = env("SOAK_MINUTES", 0, float)
TARGETS = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]
GB = 2**30


def mem_report(tag):
    free, total = torch.cuda.mem_get_info()
    print(
        f"[{tag}] allocated peak {torch.cuda.max_memory_allocated() / GB:.2f}GB | "
        f"reserved peak {torch.cuda.max_memory_reserved() / GB:.2f}GB | "
        f"device free {free / GB:.2f}/{total / GB:.2f}GB",
        flush=True,
    )


model = load_4bit_model(BASE, embed_on_cpu=EMBED_ON_CPU)
model.config.use_cache = False
model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
model.enable_input_require_grads()
model = get_peft_model(
    model,
    LoraConfig(r=LORA_R, lora_alpha=2 * LORA_R, lora_dropout=0.0, task_type="CAUSAL_LM", target_modules=TARGETS),
)
ensure_trainable_fp32(model)
model.print_trainable_parameters()
# 그래디언트 체크포인팅은 training 모드에서만 동작한다(from_pretrained는 eval 모드로 반환). Trainer는 자동 호출하지만 벤치는 직접 호출해야 한다.
model.train()
params = [p for p in model.parameters() if p.requires_grad]

if OPTIM == "adamw_bnb_8bit":
    import bitsandbytes as bnb

    opt = bnb.optim.AdamW8bit(params, lr=1e-4)
else:
    opt = torch.optim.AdamW(params, lr=1e-4)
scaler = torch.amp.GradScaler("cuda")
mem_report("load")

# 짧은 forward로 NaN 확인(G1b 최종 조건의 일부)
with torch.no_grad(), torch.autocast("cuda", dtype=torch.float16):
    logits = model(input_ids=torch.tensor([[9707, 11, 1879, 0]], device="cuda"), logits_to_keep=1).logits
print("forward nan:", torch.isnan(logits).any().item())


def step(ids):
    w = torch.ones(1, KEEP, device="cuda")
    w[0, 3] = 16.0  # 판정 토큰 가중 흉내
    with torch.autocast("cuda", dtype=torch.float16):
        loss, _ = completion_loss(model, ids, KEEP, w)
    scaler.scale(loss).backward()
    scaler.unscale_(opt)
    torch.nn.utils.clip_grad_norm_(params, 0.3)
    scaler.step(opt)
    scaler.update()
    opt.zero_grad(set_to_none=True)
    return loss.item()


print(
    "※ 작업 관리자 → 성능 → GPU 에서 '공유 GPU 메모리'가 늘어나는지 함께 보세요. "
    "늘어난다면 OOM 대신 시스템 메모리로 넘친 것이며 tok/s가 비정상적으로 낮게 나옵니다."
)
best = None
for seq in SEQS:
    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats()
    ids = torch.randint(0, 100000, (1, seq), device="cuda")
    try:
        step(ids)
        torch.cuda.synchronize()  # 워밍업
        n = 3
        t = time.time()
        for _ in range(n):
            loss = step(ids)
        torch.cuda.synchronize()
        dt = time.time() - t
        print(f"seq={seq} tok/s={n * seq / dt:.1f} s/예제={dt / n:.1f} loss={loss:.3f}", flush=True)
        mem_report(f"seq={seq}")
        best = seq
    except torch.cuda.OutOfMemoryError:
        print(f"seq={seq} OOM")
        break

if SOAK_MINUTES > 0 and best:
    print(f"--- 연속 안정성 테스트: seq={best}, {SOAK_MINUTES}분 ---")
    ids = torch.randint(0, 100000, (1, best), device="cuda")
    t0 = last = time.time()
    steps = 0
    while time.time() - t0 < SOAK_MINUTES * 60:
        loss = step(ids)
        steps += 1
        if time.time() - last > 60:
            torch.cuda.synchronize()
            el = time.time() - t0
            print(
                f"{el / 60:5.1f}분 steps={steps} tok/s={steps * best / el:.1f} loss={loss:.3f} "
                f"alloc={torch.cuda.memory_allocated() / GB:.2f}GB",
                flush=True,
            )
            last = time.time()
    print("연속 테스트 완료. 1분 단위 tok/s가 떨어졌다면 스로틀링, alloc이 늘었다면 메모리 누수를 의심하세요.")
