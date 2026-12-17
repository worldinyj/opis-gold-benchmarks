"""최종 모델로 T-A 속성 취약 여부를 추론한다(정답 불필요).

입력: JSONL 한 줄 = 예제 1건. 학습·평가 데이터와 같은 형식의 "messages"
      [{"role": "system", ...}, {"role": "user", ...}] (assistant가 있으면 무시)
      + 선택 필드 example_id / case_id / attribute (출력에 그대로 옮김).
      data/*.jsonl 파일을 그대로 넣어도 된다.
출력: JSONL 한 줄 = 예제 1건
      {"example_id", "case_id", "attribute", "p_weak", "vulnerable", "decision_mass", ["generated"]}
      - p_weak: '{"vulnerable":' 다음 토큰의 p(true)/(p(true)+p(false)). 평가와 같은 방식.
      - vulnerable: p_weak >= --threshold (기본 0.5, 최종 모델 확정값)
      - decision_mass: true/false 두 토큰 확률 합. 0.9 미만이면 형식 이탈 의심(경고 출력).
      - generated (--generate일 때만): 모델이 생성한 판정 JSON(사유·근거 인용 포함). 판정은 p_weak 기준을 쓰고,
        생성문은 참고용이다(사유·근거 품질은 평가하지 않았음).

사용 예 (로컬, PowerShell, C:\\ft\\.venv):
  # GPU 없이 입력·토큰 길이만 확인
  python scripts/predict.py --input data/valid.jsonl --limit 3 --dry-run
  # 추론(로컬 8GB GPU는 --embed-on-cpu 권장)
  python scripts/predict.py --input my_cases.jsonl --out preds.jsonl --embed-on-cpu
  # 사유·근거 생성까지
  python scripts/predict.py --input my_cases.jsonl --out preds.jsonl --embed-on-cpu --generate

기본 어댑터: C:\\ft\\runs\\qwen3-8b-ta-4096-full-ep2\\final_adapter (최종판, 2026-12-16)
"""
import argparse
import json
import os
import sys
import time

DEFAULT_ADAPTER = r"C:\ft\runs\qwen3-8b-ta-4096-full-ep2\final_adapter"
MAX_LEN = 4096  # 학습·평가 최대 길이. 넘는 입력은 학습 분포 밖이라 경고한다.


def prompt_messages(ex):
    msgs = [m for m in ex["messages"] if m["role"] != "assistant"]
    if [m["role"] for m in msgs] != ["system", "user"]:
        raise ValueError(f"{ex.get('example_id', '?')}: messages는 system, user 순서의 2개여야 합니다")
    return msgs


def render(tok, msgs):
    # common.render_prompt와 같은 렌더링(enable_thinking=False → 빈 <think></think> 블록 포함)
    return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)


def greedy_generate(model, tok, ids, max_new_tokens, dev):
    """탐욕 디코딩(do_sample=False와 같음)을 직접 돈다.

    model.generate()는 --embed-on-cpu일 때 위치 텐서를 CPU에 만들어 GPU 텐서와 섞여 실패한다
    (임베딩이 CPU라 model.device가 cpu로 보임). position_ids를 GPU에 명시해 피한다.
    """
    import torch

    eos = tok.convert_tokens_to_ids("<|im_end|>")
    x = torch.tensor([ids], device=dev)
    pos = torch.arange(len(ids), device=dev)[None]
    out_ids = []
    past = None
    for _ in range(max_new_tokens):
        with torch.autocast("cuda", dtype=torch.float16):
            o = model(input_ids=x, position_ids=pos, past_key_values=past, use_cache=True, logits_to_keep=1)
        nxt = int(o.logits[0, -1].argmax())
        if nxt == eos:
            break
        out_ids.append(nxt)
        past = o.past_key_values
        x = torch.tensor([[nxt]], device=dev)
        pos = pos[:, -1:] + 1
    return tok.decode(out_ids, skip_special_tokens=True).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", default=None, help="기본: <input 이름>.pred.jsonl")
    ap.add_argument("--adapter", default=DEFAULT_ADAPTER)
    ap.add_argument("--base-model", default=None)
    ap.add_argument("--threshold", type=float, default=0.5)
    ap.add_argument("--generate", action="store_true", help="판정 JSON(사유·근거)도 생성")
    ap.add_argument("--max-new-tokens", type=int, default=384)
    ap.add_argument("--limit", type=int, default=None, help="앞에서 N건만")
    ap.add_argument("--embed-on-cpu", action="store_true", help="입력 임베딩을 CPU로(약 1.2GB VRAM 절약)")
    ap.add_argument("--dry-run", action="store_true", help="모델을 올리지 않고 입력 형식·토큰 길이만 점검")
    args = ap.parse_args()

    from transformers import AutoTokenizer

    from common import DECISION_PREFIX, DEFAULT_BASE, check_tokenizer, decision_token_ids

    base = args.base_model or DEFAULT_BASE
    tok = AutoTokenizer.from_pretrained(args.adapter if os.path.isdir(args.adapter) else base)
    check_tokenizer(tok)
    true_id, false_id = decision_token_ids(tok)
    pre_ids = tok(DECISION_PREFIX, add_special_tokens=False).input_ids

    examples = [json.loads(l) for l in open(args.input, encoding="utf-8") if l.strip()]
    if args.limit:
        examples = examples[: args.limit]
    prompts = []
    for ex in examples:
        ids = tok(render(tok, prompt_messages(ex)), add_special_tokens=False).input_ids
        if len(ids) + len(pre_ids) > MAX_LEN:
            print(f"[경고] {ex.get('example_id', '?')}: 프롬프트 {len(ids)}토큰 > {MAX_LEN} (학습 분포 밖)", file=sys.stderr)
        prompts.append(ids)
    lens = sorted(len(p) for p in prompts)
    print(f"[input] {args.input}: {len(examples)}건, 프롬프트 토큰 중앙값 {lens[len(lens) // 2]}, 최대 {lens[-1]}")
    if args.dry_run:
        print("[dry-run] 형식 점검 통과. 모델은 올리지 않았습니다.")
        return

    import torch
    from peft import PeftModel

    from common import load_4bit_model

    if not os.path.isfile(os.path.join(args.adapter, "adapter_model.safetensors")):
        sys.exit(f"어댑터가 없습니다: {args.adapter}")
    model = load_4bit_model(base, embed_on_cpu=args.embed_on_cpu)
    model = PeftModel.from_pretrained(model, args.adapter)
    model.eval()
    dev = "cuda"

    out_path = args.out or os.path.splitext(args.input)[0] + ".pred.jsonl"
    n_pos = 0
    t0 = time.time()
    with open(out_path, "w", encoding="utf-8") as f, torch.no_grad():
        for i, (ex, ids) in enumerate(zip(examples, prompts)):
            x = torch.tensor([ids + pre_ids], device=dev)
            with torch.autocast("cuda", dtype=torch.float16):
                logits = model(input_ids=x, logits_to_keep=1, use_cache=False).logits[0, -1].float()
            two = torch.softmax(logits[[true_id, false_id]], dim=-1)
            mass = torch.softmax(logits, dim=-1)[[true_id, false_id]].sum().item()
            p = two[0].item()
            row = {
                "example_id": ex.get("example_id"),
                "case_id": ex.get("case_id"),
                "attribute": ex.get("attribute"),
                "p_weak": round(p, 6),
                "vulnerable": p >= args.threshold,
                "decision_mass": round(mass, 4),
            }
            if mass < 0.9:
                print(f"[경고] {row['example_id']}: decision_mass {mass:.3f} (형식 이탈 의심)", file=sys.stderr)
            if args.generate:
                row["generated"] = greedy_generate(model, tok, ids, args.max_new_tokens, dev)
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            n_pos += row["vulnerable"]
            print(f"  {i + 1}/{len(examples)} {row['example_id']} p_weak={p:.3f} → "
                  f"{'취약' if row['vulnerable'] else '비취약'}  ({(time.time() - t0) / (i + 1):.1f}s/건)", flush=True)
    print(f"완료: {len(examples)}건 중 취약 {n_pos}건 (임계 {args.threshold}) → {out_path}")


if __name__ == "__main__":
    main()
