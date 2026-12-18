"""G1 모델 로드 점검(Colab, GPU 필요): 허브 원본(bf16 15.9GB)을 받아 NF4로 즉석 양자화하고 텍스트 전용으로 줄인 뒤,
valid 첫 예제로 판정 토큰 확률을 한 번 계산해 NaN이 없는지·형식을 따르는지 본다. 마지막 줄 'LOAD OK'.

EXAONE판의 prequantize.py(4bit 사본을 Drive에 저장)를 대신한다. Gemma 4는 층별 임베딩(PLE)이 양자화되지 않아
4bit 사본도 약 10GB라 무료 Drive(15GB)에 두기 부담스럽기 때문이다. 원본은 HF_HOME(로컬 디스크)에 캐시된다.

사용: python scripts/check_load.py
"""
import json
import time

import torch

from common import (
    DECISION_PREFIX,
    DEFAULT_BASE,
    check_tokenizer,
    decision_token_ids,
    load_4bit_model,
    load_tokenizer,
    render_prompt,
)


def main():
    t0 = time.time()
    tok = load_tokenizer(DEFAULT_BASE)
    check_tokenizer(tok)
    t_id, f_id = decision_token_ids(tok)
    print(f"[tok] 판정 토큰 true={t_id} false={f_id}")
    model = load_4bit_model(DEFAULT_BASE)
    model.eval()
    print(f"[load] {time.time() - t0:.0f}초, GPU 최대 할당 {torch.cuda.max_memory_allocated() / 2**30:.2f}GB")

    ex = json.loads(open("data/valid.jsonl", encoding="utf-8").readline())
    ids = tok(render_prompt(tok, ex["messages"]), add_special_tokens=False).input_ids
    ids += tok(DECISION_PREFIX, add_special_tokens=False).input_ids
    with torch.no_grad(), torch.autocast("cuda", dtype=torch.float16):
        logits = model(input_ids=torch.tensor([ids], device="cuda"), logits_to_keep=1, use_cache=False).logits[0, -1].float()
    if not torch.isfinite(logits).all():
        raise SystemExit("로짓에 NaN/Inf가 있습니다(fp16 넘침 의심). 로그를 확인하세요.")
    probs = torch.softmax(logits, dim=-1)
    mass = (probs[t_id] + probs[f_id]).item()
    p_weak = (probs[t_id] / (probs[t_id] + probs[f_id])).item()
    print(f"[check] 토큰 {len(ids)}개, 판정 토큰 확률 합 {mass:.4f}, p_weak {p_weak:.4f}(정답 {ex['label']})")
    print(f"[mem] GPU 최대 할당 {torch.cuda.max_memory_allocated() / 2**30:.2f}GB")
    print("LOAD OK")


if __name__ == "__main__":
    main()
