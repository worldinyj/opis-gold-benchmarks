#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Colab: 점수화. 맥의  SCORE=1 SCORE_FP32=1 ONLY_LABELED=1 ./run.sh infer  에 대응.

fold 의 valid.jsonl(system,user 부분 = 추론 프롬프트) + meta_valid.jsonl(사건·속성) 로 속성마다 순전파 1회,
p_weak 를 계산해 맥과 같은 형식의 preds/<NAME>-score-<fold>-fp32.jsonl 을 쓴다.
사건 하나를 끝낼 때마다 저장하므로 끊기면 같은 명령을 다시 실행해 남은 사건부터 이어간다.

예)  python score_colab.py --root <DRIVE_ROOT> --fold fold_0 --seed 0
     python score_colab.py ... --checkpoint 288      (중간 체크포인트 ckpt_0000288 로 점수화)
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
import colab_qlora_lib as C  # noqa: E402


def p_weak_from_logps(lt: float, lf: float) -> float:
    d = lf - lt
    if d > 700:
        return 0.0
    if d < -700:
        return 1.0
    return 1.0 / (1.0 + math.exp(d))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="<DRIVE_ROOT>")
    ap.add_argument("--fold", required=True, choices=C.FOLDS)
    ap.add_argument("--seed", type=int, required=True, choices=[0, 1])
    ap.add_argument("--model", "--base-model", dest="model", default=C.DEFAULT_BASE_MODEL,
                    help=f"기반 모델 HF id (기본 {C.DEFAULT_BASE_MODEL}). 학습 때 쓴 기반 모델과 같아야 함")
    ap.add_argument("--tag-prefix", default="colab_lr2e5e2")
    ap.add_argument("--checkpoint", type=int, default=0, help="0 = 최종 어댑터, 그 외 = ckpt_NNNNNNN")
    ap.add_argument("--threshold", type=float, default=0.5)
    ap.add_argument("--limit", type=int, default=0, help="시험용: 앞에서 N개 속성만")
    a = ap.parse_args()

    import torch
    from peft import PeftModel

    root = Path(a.root)
    data = root / "data" / C.VARIANT / a.fold
    name = C.run_name(a.seed, a.fold, a.tag_prefix)
    adir = root / "adapters" / name
    adapter = adir if not a.checkpoint else adir / f"ckpt_{a.checkpoint:07d}"
    if not (adapter / "adapter_model.safetensors").exists():
        raise SystemExit(f"어댑터가 없습니다: {adapter}")
    out = root / "preds" / (C.score_filename(a.seed, a.fold, a.tag_prefix) if not a.checkpoint else
                            f"{name}-ck{a.checkpoint}-score-{a.fold}-fp32.jsonl")
    out.parent.mkdir(parents=True, exist_ok=True)

    valid = C.read_jsonl(data / "valid.jsonl")
    meta = C.read_jsonl(data / "meta_valid.jsonl")
    if len(valid) != len(meta):
        raise SystemExit("valid.jsonl 과 meta_valid.jsonl 줄 수가 다릅니다")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model, tok, cdt = C.load_quantized_model(a.model)
    C.memory_report(model)
    model = PeftModel.from_pretrained(model, str(adapter))
    model.eval()
    common, tid, fid = C.decision_ids(tok)
    print(f"[score-fp32] 판정 토큰 로짓을 float32 로 계산합니다. offset={len(common)} true={tid} false={fid}  어댑터 {adapter}", flush=True)

    jobs = {}
    order_cases = []
    for v, m in zip(valid, meta):
        cid, code = m["case_id"], m["attributes"][0]
        if cid not in jobs:
            jobs[cid] = []
            order_cases.append(cid)
        jobs[cid].append((code, v["messages"], m))
    done = set()
    if out.exists():  # 끊김 때 반쯤 쓰인 마지막 줄은 버리고 다시 계산
        good = []
        for l in open(out, encoding="utf-8"):
            try:
                done.add(json.loads(l)["case_id"]); good.append(l if l.endswith(chr(10)) else l + chr(10))
            except Exception:
                print("불완전한 줄을 버리고 다시 계산합니다")
        with open(out, "w", encoding="utf-8") as f:
            f.writelines(good)
    if done:
        print(f"이미 끝난 사건 건너뜀: {sorted(done)}")

    n_done_attrs = 0
    with open(out, "a", encoding="utf-8") as f:
        for cid in order_cases:
            if cid in done:
                continue
            t0 = time.time()
            attrs = []
            for code, msgs, m in jobs[cid]:
                if a.limit and n_done_attrs >= a.limit:
                    break
                ids = C.encode_score_prompt(tok, msgs, common)
                x = torch.tensor([ids], dtype=torch.long, device=device)
                with torch.no_grad():
                    h = C.hidden_states(model, x)[:, -1:, :]
                    logits = C.project_logits(model, h, force_fp32=True)[0, -1, :].float()
                    lp = torch.log_softmax(logits, dim=-1)
                lt, lf = float(lp[tid]), float(lp[fid])
                pw = p_weak_from_logps(lt, lf)
                attrs.append({"attribute": code, "vulnerable": pw >= a.threshold, "rationale": "", "evidence": [],
                              "parse_ok": True, "p_weak": pw, "logp_true": round(lt, 4), "logp_false": round(lf, 4),
                              "principle": code[:2], "prompt_tokens": len(ids) - len(common), "context_para_ids": []})
                n_done_attrs += 1
            if a.limit and not attrs:
                break
            if a.limit and len(attrs) < len(jobs[cid]):
                print("시험용 --limit: 사건이 덜 끝나 저장하지 않음")
                break
            res = {"case_id": cid, "model": f"colab:{a.model}+{adapter}", "attributes": attrs,
                   "n_llm_calls": len(attrs), "seconds": round(time.time() - t0, 1), "raw": {x["attribute"]: "" for x in attrs},
                   "config": {"model": a.model, "adapter": str(adapter), "checkpoint": a.checkpoint or None,
                              "format": "single", "max_seq": 2048, "body_cap": 2048, "only_labeled": True,
                              "score_only": True, "threshold": a.threshold, "neg_keep": 1.0, "score_fp32": True,
                              "backend": "colab-transformers-peft-bnb"}}
            f.write(json.dumps(res, ensure_ascii=False) + "\n")
            f.flush()
            print(f"{cid}: {len(attrs)}속성, {res['seconds']}초, 취약(0.5) {sum(x['vulnerable'] for x in attrs)}", flush=True)
    print(f"점수 파일: {out}")


if __name__ == "__main__":
    main()
