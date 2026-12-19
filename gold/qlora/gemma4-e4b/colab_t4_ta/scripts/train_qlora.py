"""T-A(속성 취약 판정) QLoRA 학습.

사용 (PowerShell):
  python scripts/build_dataset.py --gold-dir <정답셋 clone>      # 먼저 data/ 생성
  python scripts/train_qlora.py 2>&1 | tee train.log          # Colab에서는 노트북이 실행

설계 (opis-gold-benchmarks의 Gemma 4 실험 R1~R7 교훈 반영)
  - 손실은 completion(정답 JSON)에만, 그리고 판정 토큰(true/false)에 DECISION_WEIGHT 가중.
    v1(일반 SFT)은 판정 토큰이 손실의 약 1%라 검증 손실은 내려가도 F1이 0이 됐다.
  - 학습 중 검증 손실을 계산하지 않는다(판정 품질의 신호가 아니고 시간이 많이 든다).
    체크포인트는 SAVE_STEPS마다 저장하고, eval_pweak.py로 검증 fold의 p_weak AUC/F1을 재서 고른다.
  - 로짓은 completion 위치만 계산(common.completion_loss) → seq 3,072에서도 로짓 메모리 최소.
  - 배치 1 고정(패딩 없음). 유효 배치 = GRAD_ACCUM.

환경 변수(기본값): BASE_MODEL, DATA_DIR(data), OUT_DIR, MAX_LEN(3072), LR(5e-5), EPOCHS(1),
  GRAD_ACCUM(8), LORA_R(16), TARGET_MODULES(language_model 층 7개 projection, common.DEFAULT_TARGETS), DECISION_WEIGHT(16), USE_SAMPLE_WEIGHT(1),
  OPTIM(adamw_bnb_8bit|adamw_torch), SAVE_STEPS(10), EMBED_ON_CPU(비우면 자동: VRAM<20GB면 PLE를 CPU에), SEED(42)
"""
import dataclasses
import hashlib
import json
import os
import sys

import torch
from datasets import load_dataset
from peft import LoraConfig, get_peft_model
from transformers import Trainer, TrainingArguments

from common import (
    DEFAULT_BASE,
    DEFAULT_TARGETS,
    lora_target_spec,
    check_tokenizer,
    completion_loss,
    ensure_trainable_fp32,
    env,
    load_4bit_model,
    load_tokenizer,
    tokenize_example,
)

DATA_DIR = env("DATA_DIR", "data")
CFG = {
    "base": env("BASE_MODEL", DEFAULT_BASE),
    "train_file": os.path.join(DATA_DIR, "train.jsonl"),
    "max_len": env("MAX_LEN", 3072, int),
    "lr": env("LR", 5e-5, float),
    "epochs": env("EPOCHS", 1.0, float),
    "grad_accum": env("GRAD_ACCUM", 8, int),
    "lora_r": env("LORA_R", 16, int),
    "target_modules": env("TARGET_MODULES", DEFAULT_TARGETS).split(","),
    "decision_weight": env("DECISION_WEIGHT", 16.0, float),
    "use_sample_weight": bool(env("USE_SAMPLE_WEIGHT", 1, int)),
    "optim": env("OPTIM", "adamw_bnb_8bit"),
    "save_steps": env("SAVE_STEPS", 10, int),
    "embed_on_cpu": env("EMBED_ON_CPU", "auto"),
    "seed": env("SEED", 42, int),
}
OUT = env("OUT_DIR", "runs/gemma4-e4b-ta-v1")


def file_sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def check_resume(out_dir, cfg):
    """같은 OUT_DIR에 설정이 다른 이전 실행의 체크포인트가 있으면 중단한다."""
    has_ckpt = os.path.isdir(out_dir) and any(d.startswith("checkpoint-") for d in os.listdir(out_dir))
    path = os.path.join(out_dir, "run_config.json")
    if has_ckpt:
        prev = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else None
        if prev != cfg:
            sys.exit(f"{out_dir}에 설정이 다른 체크포인트가 있습니다. OUT_DIR을 바꾸거나 기존 실행을 정리하세요.")
        print("[resume] 같은 설정의 체크포인트에서 재개합니다.")
    os.makedirs(out_dir, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    return has_ckpt


class WeightedCompletionTrainer(Trainer):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        # 손실을 직접 정규화하므로 Trainer가 항상 GRAD_ACCUM으로 나누게 한다(버전별 동작 차이 제거).
        self.model_accepts_loss_kwargs = False

    def compute_loss(self, model, inputs, return_outputs=False, num_items_in_batch=None):
        loss, _ = completion_loss(model, inputs["input_ids"], inputs["completion_len"], inputs["token_weights"])
        loss = loss * inputs["sample_weight"].to(loss.dtype)
        return (loss, None) if return_outputs else loss


def make_collator(decision_weight, use_sample_weight):
    def collate(batch):
        if len(batch) != 1:
            raise ValueError("배치 1만 지원합니다(per_device_train_batch_size=1).")
        b = batch[0]
        w = torch.ones(1, b["completion_len"])
        if b["decision_index"] >= 0:
            w[0, b["decision_index"]] = decision_weight
        return {
            "input_ids": torch.tensor([b["input_ids"]], dtype=torch.long),
            "completion_len": torch.tensor(b["completion_len"]),
            "token_weights": w,
            "sample_weight": torch.tensor(float(b["loss_weight"]) if use_sample_weight else 1.0),
        }

    return collate


def training_args(cfg):
    """TrainingArguments를 설치된 transformers 버전에 맞게 만든다."""
    fields = {f.name for f in dataclasses.fields(TrainingArguments)}
    kw = dict(
        output_dir=OUT,
        per_device_train_batch_size=1,
        gradient_accumulation_steps=cfg["grad_accum"],
        num_train_epochs=cfg["epochs"],
        learning_rate=cfg["lr"],
        lr_scheduler_type="cosine",
        warmup_ratio=0.05,
        optim=cfg["optim"],
        max_grad_norm=0.3,
        weight_decay=0.0,
        fp16=True,
        bf16=False,
        gradient_checkpointing=True,
        gradient_checkpointing_kwargs={"use_reentrant": False},
        logging_steps=1,
        save_strategy="steps",
        save_steps=cfg["save_steps"],
        report_to="tensorboard",
        seed=cfg["seed"],
        dataloader_num_workers=0,
        remove_unused_columns=False,
    )
    kw["eval_strategy" if "eval_strategy" in fields else "evaluation_strategy"] = "no"
    if "warmup_ratio" not in fields:  # 일부 최신 버전은 warmup_steps에 비율(float<1)을 받는다
        kw["warmup_steps"] = kw.pop("warmup_ratio")
    unknown = sorted(k for k in kw if k not in fields)
    if unknown:
        raise RuntimeError(f"설치된 transformers가 모르는 TrainingArguments 인자: {unknown}. 버전을 확인하세요.")
    return TrainingArguments(**kw)


def main():
    cfg = dict(CFG, train_sha256=file_sha256(CFG["train_file"]))
    resume = check_resume(OUT, cfg)
    print(json.dumps(cfg, ensure_ascii=False, indent=2))

    tok = load_tokenizer(cfg["base"])
    check_tokenizer(tok)

    ds = load_dataset("json", data_files={"train": cfg["train_file"]})["train"]
    ds = ds.map(
        lambda ex: {**tokenize_example(tok, ex["messages"]), "loss_weight": ex.get("loss_weight", 1.0)},
        remove_columns=ds.column_names,
    )
    n0 = len(ds)
    ds = ds.filter(lambda ex: len(ex["input_ids"]) <= cfg["max_len"])
    if len(ds) < n0:
        print(f"[경고] MAX_LEN 초과 {n0 - len(ds)}건 제외(데이터를 다른 토크나이저로 만들었는지 확인)")
    no_dec = sum(1 for d in ds["decision_index"] if d < 0)
    if no_dec:
        print(f"[경고] 판정 토큰 위치를 못 찾은 예제 {no_dec}건(판정 가중 미적용)")
    lens = sorted(len(x) for x in ds["input_ids"])
    print(f"[data] {len(ds)}건, 토큰 중앙값 {lens[len(lens) // 2]}, 최대 {lens[-1]}, 총 {sum(lens):,}")
    steps = -(-len(ds) // cfg["grad_accum"])
    print(f"[data] 에폭당 옵티마이저 스텝 {steps}, 체크포인트 {cfg['save_steps']}스텝마다")

    model = load_4bit_model(cfg["base"], embed_on_cpu=None if cfg["embed_on_cpu"] == "auto" else cfg["embed_on_cpu"] == "1")
    model.config.use_cache = False
    model.enable_input_require_grads()
    model = get_peft_model(
        model,
        LoraConfig(
            r=cfg["lora_r"],
            lora_alpha=2 * cfg["lora_r"],
            lora_dropout=0.05,
            bias="none",
            task_type="CAUSAL_LM",
            target_modules=lora_target_spec(cfg["target_modules"]),
        ),
    )
    ensure_trainable_fp32(model)
    model.print_trainable_parameters()
    hit = {n.rsplit(".", 1)[-1] for n, _ in model.named_modules()} & set(cfg["target_modules"])
    missing = sorted(set(cfg["target_modules"]) - hit)
    if missing:
        sys.exit(f"LoRA 대상 모듈을 모델에서 찾지 못함: {missing}. TARGET_MODULES를 확인하세요.")

    trainer = WeightedCompletionTrainer(
        model=model,
        args=training_args(cfg),
        train_dataset=ds,
        data_collator=make_collator(cfg["decision_weight"], cfg["use_sample_weight"]),
    )
    trainer.train(resume_from_checkpoint=True if resume else None)
    trainer.save_model(os.path.join(OUT, "final_adapter"))
    tok.save_pretrained(os.path.join(OUT, "final_adapter"))
    print(f"완료. 다음: python scripts/eval_pweak.py --checkpoints-dir {OUT}")


if __name__ == "__main__":
    main()
