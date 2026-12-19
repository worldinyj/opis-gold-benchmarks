#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Colab: Gemma 학습 조건으로 4bit(NF4) + LoRA 학습. 원본 gemma4-e4b/colab_t4/train_colab.py 와 같은 루프이고 모델만 프로필(GC_PROFILE)로 바꾼다.
맥의  SEED=.. LR=2e-5 EPOCHS=2 RUN_TAG=lr2e5e2s.. SPLIT=fold_k V=31 ./run.sh train  에 대응.

예)  GC_PROFILE=exaone3.5-7.8b python scripts/train_gc.py --root <작업폴더> --fold fold_0 --seed 0
끊긴 뒤 이어서: 같은 명령을 다시 실행하면 Drive 의 마지막 체크포인트(24 iters 마다)에서 자동으로 이어감.
"""
from __future__ import annotations

import os
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")  # torch import 전에

import argparse
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gc_lib as C  # noqa: E402


def log_factory(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    f = open(path, "a", encoding="utf-8")

    def log(*a):
        s = " ".join(str(x) for x in a)
        print(s, flush=True)
        f.write(s + "\n")
        f.flush()
        try:
            os.fsync(f.fileno())
        except Exception:
            pass
    return log


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="<DRIVE_ROOT>")
    ap.add_argument("--fold", required=True, choices=C.FOLDS)
    ap.add_argument("--seed", type=int, required=True, choices=[0, 1])
    ap.add_argument("--model", "--base-model", dest="model", default=C.DEFAULT_BASE_MODEL,
                    help=f"기반 모델 HF id (기본 {C.DEFAULT_BASE_MODEL}, 프로필 {C.PROFILE_NAME})")
    ap.add_argument("--tag-prefix", default=C.default_tag_prefix())
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--epochs", type=float, default=2.0)
    ap.add_argument("--grad-accum", type=int, default=8)
    ap.add_argument("--save-every", type=int, default=24)
    ap.add_argument("--eval-every", type=int, default=96)
    ap.add_argument("--decision-weight", type=float, default=2.0)
    ap.add_argument("--max-seq", type=int, default=C.PROFILE["max_seq"])
    ap.add_argument("--max-iters", type=int, default=0, help="시험용: 이 iter 에서 멈춤(0 = 끝까지)")
    ap.add_argument("--fresh", action="store_true", help="체크포인트가 있어도 처음부터 (기존 폴더는 덮어쓰지 않고 멈춤)")
    ap.add_argument("--no-grad-ckpt", action="store_true")
    ap.add_argument("--keep-states", type=int, default=2, help="옵티마이저 상태를 남길 최근 체크포인트 수(이전 것은 state.pt 삭제)")
    a = ap.parse_args()

    import torch
    from transformers import AutoTokenizer

    root = Path(a.root)
    data = root / "data" / C.VARIANT / a.fold
    name = C.run_name(a.seed, a.fold, a.tag_prefix)
    adir = root / "adapters" / name
    adir.mkdir(parents=True, exist_ok=True)
    log = log_factory(root / "logs" / f"train_{name}.log")
    log(f"\n===== train 시작 {time.strftime('%Y-%m-%d %H:%M:%S')} (Colab 시각은 보통 UTC) name={name} =====")

    if not torch.cuda.is_available():
        raise SystemExit("GPU 가 없습니다. 런타임 > 런타임 유형 변경 > GPU 를 고르세요.")
    gpu = torch.cuda.get_device_name(0)
    log(f"GPU: {gpu}  VRAM {torch.cuda.get_device_properties(0).total_memory/2**30:.1f} GiB")

    train_rows = C.read_jsonl(data / "train.jsonl")
    valid_rows = C.read_jsonl(data / "valid.jsonl")
    tok = AutoTokenizer.from_pretrained(a.model, **C.hub_kwargs(a.model))
    common, tid, fid = C.decision_ids(tok)
    if (len(common), tid, fid) != (C.DECISION_OFFSET, C.TRUE_ID, C.FALSE_ID):
        raise SystemExit(f"판정 토큰이 프로필과 다름: offset={len(common)} true={tid} false={fid}")
    train = [C.encode_train_example(tok, r["messages"], a.max_seq) for r in train_rows]
    valid = [C.encode_train_example(tok, r["messages"], a.max_seq) for r in valid_rows]
    for ids, off in train + valid:
        if not (0 < off < len(ids)) or ids[off + C.DECISION_OFFSET] not in (tid, fid):
            raise SystemExit("판정 토큰 위치가 예상과 다른 예시가 있습니다")
    ga = a.grad_accum
    iters, updates, warm = C.plan_iters(len(train), a.epochs, 1, ga)
    order = C.mlx_training_order([len(x[0]) for x in train], a.seed, iters)
    log(f"[config] 예시 {len(train)} x {a.epochs}에폭 → iters {iters}, 갱신 {updates}회(유효배치 {ga}), warmup {warm}, "
        f"lr {a.lr}, 저장 {a.save_every} / 검증 {a.eval_every} iters 마다, 검증 {len(valid)}개")
    lens = [len(x[0]) for x in train + valid]
    log(f"[data] {data}  프로필 {C.PROFILE_NAME}  토큰 최대 {max(lens)} (max_seq {a.max_seq})  판정 토큰 위치 확인 완료")
    log(f"[decision-loss] mode=balanced weight={a.decision_weight:g} offset={len(common)} true={tid} false={fid}")

    device = torch.device("cuda")
    C.set_all_seeds(a.seed)
    try:
        model, tok2, cdt = C.load_quantized_model(a.model)
    except Exception as e:
        log(f"[error] 모델 로드 실패: {type(e).__name__}: {e}")
        log("HF 로그인(토큰)과 모델 접근 권한, 패키지 버전을 확인하세요.")
        raise
    C.memory_report(model, log)
    model = C.add_lora(model, grad_ckpt=not a.no_grad_ckpt)
    C.memory_report(model, log)
    model.config.use_cache = False
    trainable = [p for p in model.parameters() if p.requires_grad]
    n_tr = sum(p.numel() for p in trainable)
    lora_mods = sorted({n.split(".lora_")[0] for n, p in model.named_parameters() if "lora_" in n})
    log(f"compute dtype={cdt}  trainable params {n_tr/1e6:.3f}M  LoRA 모듈 {len(lora_mods)}개")
    bad = [n for n in lora_mods if C.PROFILE["lora_scope"] not in n]
    if bad:
        raise SystemExit(f"언어 모델 층 밖 모듈에 LoRA 가 붙었습니다: {bad[:5]}")
    kinds = sorted({n.rsplit(".", 1)[-1] for n in lora_mods})
    log(f"LoRA 대상 종류 {kinds}")

    opt = torch.optim.AdamW(trainable, lr=a.lr, betas=(0.9, 0.999), eps=1e-8, weight_decay=0.01)
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda u: C.mlx_lr(u, a.lr, updates, warm) / a.lr)
    scaler = torch.amp.GradScaler("cuda", enabled=(cdt == torch.float16))

    start_it = 0
    cks = C.list_ckpts(adir)
    if (adir / "DONE").exists() and not a.max_iters:
        log(f"이미 학습이 끝난 실행입니다: {adir}. 점수화로 넘어가세요.")
        log(f"===== train 종료 {time.strftime('%Y-%m-%d %H:%M:%S')} (이미 끝남) =====")
        return
    cks_with_state = [c for c in cks if (adir / f"ckpt_{c:07d}" / "state.pt").exists()]
    if cks and a.fresh:
        raise SystemExit(f"이미 체크포인트가 있습니다: {adir}. 덮어쓰지 않습니다. 새로 하려면 다른 --tag-prefix 를 쓰세요.")
    if not cks and (adir / "adapter_model.safetensors").exists() and not (adir / "DONE").exists():
        log("[warn] 체크포인트 폴더는 없지만 어댑터 파일이 있습니다. 처음부터 학습합니다.")
    if cks_with_state:
        c = cks_with_state[-1]
        cd = adir / f"ckpt_{c:07d}"
        from peft import set_peft_model_state_dict
        from safetensors.torch import load_file
        set_peft_model_state_dict(model, load_file(str(cd / "adapter_model.safetensors")))
        st = torch.load(cd / "state.pt", map_location="cpu", weights_only=False)
        opt.load_state_dict(st["optimizer"])
        sched.load_state_dict(st["scheduler"])
        if st.get("scaler") is not None:
            scaler.load_state_dict(st["scaler"])
        torch.set_rng_state(st["torch_rng"])
        if st.get("cuda_rng") is not None:
            torch.cuda.set_rng_state_all(st["cuda_rng"])
        start_it = int(st["iter"])
        log(f"[resume] {cd} 에서 이어감 → iter {start_it} 다음부터")
    elif cks:
        raise SystemExit(f"체크포인트는 있지만 옵티마이저 상태(state.pt)가 없습니다: {adir}")

    def save(it: int):
        cd = adir / f"ckpt_{it:07d}"

        def w(tmp):
            model.save_pretrained(str(tmp), safe_serialization=True)
            torch.save({"iter": it, "optimizer": opt.state_dict(), "scheduler": sched.state_dict(),
                        "scaler": scaler.state_dict() if scaler.is_enabled() else None,
                        "torch_rng": torch.get_rng_state(),
                        "cuda_rng": torch.cuda.get_rng_state_all() if torch.cuda.is_available() else None,
                        "seed": a.seed, "fold": a.fold, "name": name}, tmp / "state.pt")
        C.atomic_save_dir(w, cd)
        # 오래된 체크포인트의 옵티마이저 상태만 지움(어댑터 가중치는 남겨 ckscore 비교에 쓸 수 있게)
        ks = [k for k in C.list_ckpts(adir) if (adir / f"ckpt_{k:07d}" / "state.pt").exists()]
        for k in ks[:-a.keep_states] if a.keep_states > 0 else []:
            try:
                (adir / f"ckpt_{k:07d}" / "state.pt").unlink()
            except Exception:
                pass
        log(f"  save  {cd.name}")

    @torch.no_grad()
    def evaluate() -> float:
        model.eval()
        tot_l, tot_n = 0.0, 0
        t0 = time.time()
        for ids, off in valid:  # mlx evaluate: seed 없는 iterate_batches → 길이순, 손실×토큰 합 / 토큰 합
            l, n, _ = C.example_loss(model, ids, off, a.decision_weight, device, cdt)
            tot_l += float(l) * int(n)
            tot_n += int(n)
        model.train()
        return tot_l / max(tot_n, 1), time.time() - t0

    stop_at = min(iters, a.max_iters) if a.max_iters else iters
    model.train()
    opt.zero_grad(set_to_none=True)
    losses, ntok, steps = 0.0, 0, 0
    t_train = time.time()
    done_since_save = 0
    skipped_updates = []
    for it in range(start_it + 1, stop_at + 1):
        if it == 1 or (it - 1) % a.eval_every == 0:
            vl, vt = evaluate()
            log(f"[mem] iter {it-1}  val_loss={vl:.4f}  val_time={vt:.1f}s  peak_mem={torch.cuda.max_memory_allocated()/1e9:.2f}GB")
            t_train = time.time()
        ids, off = train[order[it - 1]]
        loss, n, nd = C.example_loss(model, ids, off, a.decision_weight, device, cdt)
        scaler.scale(loss / ga).backward()
        losses += float(loss.detach()); ntok += int(n); steps += 1
        if it % ga == 0:
            if scaler.is_enabled():
                scaler.unscale_(opt)
            lr_now = sched.get_last_lr()[0]
            scale_before = scaler.get_scale()
            scaler.step(opt)
            scaler.update()
            # I5: fp16 GradScaler 가 overflow 로 optimizer 갱신을 건너뛰면(scale 이 줄어듦) 학습률도 진행하지 않는다.
            # 단, 건너뛴 갱신의 lr 이 0 이면(첫 갱신, warmup 시작) 맥에서도 가중치가 바뀌지 않으므로 진행한다.
            skipped = scaler.is_enabled() and scaler.get_scale() < scale_before
            if skipped:
                skipped_updates.append((it, lr_now, scale_before, scaler.get_scale()))
            if (not skipped) or lr_now == 0.0:
                sched.step()
            if skipped:
                log(f"[scaler] iter {it}  갱신 건너뜀 (overflow)  lr={lr_now:.3e}  scale {scale_before:.0f}->{scaler.get_scale():.0f}  "
                    f"scheduler {'진행(lr 0)' if lr_now == 0.0 else '유지'}  누적 {len(skipped_updates)}회")
            opt.zero_grad(set_to_none=True)
        if it % 8 == 0 or it == stop_at:
            dt = time.time() - t_train
            log(f"[mem] iter {it}  train_loss={losses/max(steps,1):.4f}  lr={sched.get_last_lr()[0]:.3e}  "
                f"sec/iter={dt/max(steps,1):.2f}  peak_mem={torch.cuda.max_memory_allocated()/1e9:.2f}GB")
            losses, ntok, steps = 0.0, 0, 0
            t_train = time.time()
        if it % a.save_every == 0:
            save(it)
            t_train = time.time()
    if stop_at == iters:
        if iters % a.save_every:
            save(iters)
        model.save_pretrained(str(adir), safe_serialization=True)
        (adir / "DONE").write_text(time.strftime("%Y-%m-%d %H:%M:%S") + "\n")
        log(f"[scaler] 건너뛴 갱신 {len(skipped_updates)}회: {[(i, f'{lr:.3e}') for i, lr, _, _ in skipped_updates]}")
        log(f"최종 어댑터 저장: {adir}")
    log(f"===== train 종료 {time.strftime('%Y-%m-%d %H:%M:%S')} =====")


if __name__ == "__main__":
    main()
