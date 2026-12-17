"""p_weak 채점: 생성 없이 판정 토큰 확률로 AUC / F1을 잰다(체크포인트 선택·기준선 측정용).

프롬프트 + '{"vulnerable":' 뒤 다음 토큰의 확률에서 p_weak = p(true) / (p(true) + p(false)).
예제당 forward 1회(logits_to_keep=1)라 생성 채점보다 훨씬 빠르다.

사용 예:
  python scripts/eval_pweak.py --base-only                               # 기본 모델 제로샷 기준선(검증 fold)
  python scripts/eval_pweak.py --checkpoints-dir C:\\ft\\runs\\qwen3-8b-ta-v1 --include-base
  python scripts/eval_pweak.py --adapter C:\\ft\\runs\\...\\checkpoint-30 --data data/test.jsonl --final --threshold 0.5

지표(정답셋 저장소 규칙과 같게): 속성 micro F1(취약=양성) @임계값, p_weak AUC, 스윕 최적 F1(같은 분할에서 고른
임계라 낙관적 — 다른 분할에는 고정 적용), 사건 단위 bootstrap 95% CI.
test.jsonl은 --final 없이는 채점하지 않는다(최종 1회 원칙).
"""
import argparse
import json
import os
import sys
import time

import torch

from metrics import metrics


@torch.no_grad()
def score(model, tok, examples, true_id, false_id):
    from common import DECISION_PREFIX, render_prompt

    pre_ids = tok(DECISION_PREFIX, add_special_tokens=False).input_ids
    out = []
    t0 = time.time()
    for i, ex in enumerate(examples):
        ids = tok(render_prompt(tok, ex["messages"]), add_special_tokens=False).input_ids + pre_ids
        x = torch.tensor([ids], device="cuda")
        with torch.autocast("cuda", dtype=torch.float16):
            logits = model(input_ids=x, logits_to_keep=1, use_cache=False).logits[0, -1].float()
        two = torch.softmax(logits[[true_id, false_id]], dim=-1)
        mass = torch.softmax(logits, dim=-1)[[true_id, false_id]].sum().item()
        out.append(
            {
                "example_id": ex["example_id"],
                "case_id": ex["case_id"],
                "attribute": ex["attribute"],
                "label": bool(ex["label"]),
                "p_weak": two[0].item(),
                "decision_mass": mass,  # true/false 두 토큰의 확률 합: 낮으면 형식을 따르지 않는 것
            }
        )
        if (i + 1) % 20 == 0:
            el = time.time() - t0
            print(f"  {i + 1}/{len(examples)}  {el / (i + 1):.1f}s/예제", flush=True)
    return out


def _same_file(a, b):
    """두 파일의 내용이 같은지(SHA-256). 하나라도 없으면 False."""
    import hashlib

    if not (os.path.isfile(a) and os.path.isfile(b)) or os.path.getsize(a) != os.path.getsize(b):
        return False

    def digest(p):
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.digest()

    return digest(a) == digest(b)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base-model", default=None)
    ap.add_argument("--data", default="data/valid.jsonl")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--adapter")
    g.add_argument("--checkpoints-dir")
    g.add_argument("--base-only", action="store_true")
    ap.add_argument("--include-base", action="store_true", help="--checkpoints-dir와 함께 기본 모델도 채점")
    ap.add_argument("--threshold", type=float, default=0.5)
    ap.add_argument("--final", action="store_true", help="test.jsonl 채점 허용")
    ap.add_argument("--embed-on-cpu", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    if os.path.basename(args.data).startswith("test") and not args.final:
        sys.exit("test 분할은 최종 1회만 채점합니다. 의도한 것이면 --final을 붙이세요.")

    from transformers import AutoTokenizer

    from common import DEFAULT_BASE, check_tokenizer, decision_token_ids, load_4bit_model

    base = args.base_model or DEFAULT_BASE
    tok = AutoTokenizer.from_pretrained(base)
    check_tokenizer(tok)
    true_id, false_id = decision_token_ids(tok)
    examples = [json.loads(l) for l in open(args.data, encoding="utf-8")]
    print(f"[data] {args.data}: {len(examples)}건, 취약 {sum(e['label'] for e in examples)}건")

    model = load_4bit_model(base, embed_on_cpu=args.embed_on_cpu)
    model.eval()

    targets = []
    if args.base_only or args.include_base:
        targets.append(("base", None))
    if args.adapter:
        targets.append((os.path.basename(os.path.normpath(args.adapter)), args.adapter))
    if args.checkpoints_dir:
        cks = [d for d in os.listdir(args.checkpoints_dir) if d.startswith("checkpoint-")]
        for d in sorted(cks, key=lambda d: int(d.split("-")[1])):
            targets.append((d, os.path.join(args.checkpoints_dir, d)))
        fa = os.path.join(args.checkpoints_dir, "final_adapter")
        if os.path.isdir(fa):
            # Trainer는 마지막 스텝에도 체크포인트를 남기므로 final_adapter는 보통 그 복사본이다(v1: checkpoint-46과 동일).
            # 가중치 파일이 마지막 체크포인트와 바이트 단위로 같으면 다시 채점하지 않는다(체크포인트당 약 12분).
            last = targets[-1][1] if cks else None
            if last and _same_file(os.path.join(fa, "adapter_model.safetensors"),
                                   os.path.join(last, "adapter_model.safetensors")):
                print(f"[skip] final_adapter = {os.path.basename(last)} (가중치 동일), 채점 생략")
            else:
                targets.append(("final_adapter", fa))

    results = {}
    peft_model = None
    prev = None
    for name, path in targets:
        print(f"== {name}")
        if path is None:
            if peft_model is None:
                rows = score(model, tok, examples, true_id, false_id)
            else:
                with peft_model.disable_adapter():
                    rows = score(peft_model, tok, examples, true_id, false_id)
        else:
            from peft import PeftModel

            if peft_model is None:
                peft_model = PeftModel.from_pretrained(model, path, adapter_name=name)
            else:
                peft_model.load_adapter(path, adapter_name=name)
            peft_model.set_adapter(name)
            if prev is not None:  # 직전 어댑터를 지워 VRAM을 비운다
                peft_model.delete_adapter(prev)
                torch.cuda.empty_cache()
            prev = name
            peft_model.eval()
            rows = score(peft_model, tok, examples, true_id, false_id)
        m = metrics(rows, args.threshold)
        m["mean_decision_mass"] = round(sum(r["decision_mass"] for r in rows) / len(rows), 4)
        print(json.dumps(m, ensure_ascii=False))
        results[name] = {"metrics": m, "rows": rows}

    print("\n요약 (체크포인트 선택은 AUC와 F1@임계를 함께 보고, 기본 모델보다 나은지 확인)")
    print(f"{'name':<22}{'AUC':>8}{'F1@thr':>9}{'CI95':>18}{'best F1':>9}{'pred+':>7}{'mass':>7}")
    for name, r in results.items():
        m = r["metrics"]
        print(
            f"{name:<22}{m['auc']:>8}{m['micro_f1']:>9}{str(m['f1_ci95']):>18}"
            f"{m['sweep_best_f1']:>9}{m['predicted_positive']:>7}{m['mean_decision_mass']:>7}"
        )

    stem = os.path.splitext(os.path.basename(args.data))[0]
    tag = "base" if args.base_only else os.path.basename(os.path.normpath(args.adapter or args.checkpoints_dir))
    out = args.out or os.path.join("runs", f"eval_pweak_{stem}_{tag}.json")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"data": args.data, "base_model": base, "results": results}, f, ensure_ascii=False, indent=2)
    print(f"→ {out}")


if __name__ == "__main__":
    main()
