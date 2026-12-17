"""방안 B: 조각(창) 형식 학습 데이터 만들기 — 운영(보고서 전체를 조각마다 판정 → 최댓값)과 같은 입력 형식.

정답셋(T-A)의 라벨·근거는 build_dataset.py와 같은 규칙(등급 A·B, 확정 상태, 정답 JSON 일치)으로 거른 뒤,
사건 보고서 전체를 eval과 같은 조각(실제 토큰 --budget, 문단 --overlap개 겹침)으로 나눠 행을 만든다.

  취약 예제:   정답 근거 문단이 든 조각 → '취약'(근거는 그 조각 안의 것만 ≤2개, 사유는 원래 한 문장).
               근거가 없는 조각은 쓰지 않음(라벨이 애매 — 정답셋 근거가 전부가 아닐 수 있음).
  비취약 예제: 조각 --neg-per개 → '비취약'(빈 사유·근거). 그중 --hard-frac 비율은 '같은 사건의 다른 속성
               근거 문단이 든 조각'(사건의 핵심 내용 → 오탐이 나기 쉬운 곳)에서, 나머지는 무작위.
  취약 조각은 --pos-repeat배 반복. valid·test는 만들지 않음(평가는 build_windows.py의 valid_windows.jsonl).

사용 예:
  python scripts/build_windows_train.py --gold-dir C:/ft/opis-gold-benchmarks --out C:/ft/winB/data/train.jsonl \
      --tokenizer C:/ft/runs/qwen3-8b-ta-4096-full-ep2/final_adapter [--stats-only] [--train-on-valid]
"""
import argparse
import json
import os
import random
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "webapp"))
import pipeline as P  # noqa: E402
from build_dataset import CONFIRMED, EXCERPT_HEAD, TASK_HEAD, shorten_target  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gold-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tokenizer", required=True)
    ap.add_argument("--budget", type=int, default=3000)
    ap.add_argument("--overlap", type=int, default=2)
    ap.add_argument("--val-fold", default="fold_0")
    ap.add_argument("--train-on-valid", action="store_true")
    ap.add_argument("--grades", default="A,B")
    ap.add_argument("--neg-per", type=int, default=2)
    ap.add_argument("--hard-frac", type=float, default=0.5)
    ap.add_argument("--pos-repeat", type=int, default=2)
    ap.add_argument("--max-len", type=int, default=4096)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--stats-only", action="store_true")
    args = ap.parse_args()

    from transformers import AutoTokenizer

    from common import check_tokenizer, tokenize_example

    tok = AutoTokenizer.from_pretrained(args.tokenizer)
    check_tokenizer(tok)
    measure = lambda t: len(tok(t, add_special_tokens=False).input_ids)  # noqa: E731
    rng = random.Random(args.seed)
    g = args.gold_dir
    case_to_split = json.load(open(f"{g}/index/splits.json", encoding="utf-8"))["case_to_split"]
    matrix = {f"{r['case_id']}-{r['attribute']}": r
              for r in json.load(open(f"{g}/gold/consensus/three_ai_matrix.json", encoding="utf-8"))["rows"]}
    grades = set(args.grades.split(","))
    use = {s for s in set(case_to_split.values()) if s.startswith("fold_") and (args.train_on_valid or s != args.val_fold)}

    exs, drops = [], Counter()
    for line in open(f"{g}/gold/qlora/gemini_t_a.jsonl", encoding="utf-8-sig"):
        ex = json.loads(line)
        if case_to_split[ex["case_id"]] not in use:
            continue
        cons = matrix.get(f"{ex['case_id']}-{ex['attribute']}")
        if cons is None or cons.get("grade") not in grades or cons.get("final_status") not in CONFIRMED:
            drops["등급·확정 제외"] += 1
            continue
        if CONFIRMED[cons["final_status"]] != bool(ex["target_json"]["vulnerable"]):
            drops["합의 불일치"] += 1
            continue
        exs.append(ex)

    # 사건별 조각
    wins, ev_by_case = {}, {}
    for ex in exs:
        c = ex["case_id"]
        if c not in wins:
            paras = [json.loads(l) for l in open(f"{g}/data/preprocessed/{c}/paragraphs.jsonl", encoding="utf-8")]
            wins[c] = [(t, set(ids)) for t, ids in P.windows(paras, args.budget, args.overlap, measure)]
        if ex["target_json"]["vulnerable"]:
            ev_by_case.setdefault(c, set()).update(e["span_id"] for e in ex["target_json"].get("evidence", []))

    out, stat = [], Counter()
    for ex in exs:
        c, tgt = ex["case_id"], ex["target_json"]
        system, user = ex["messages"][0]["content"], ex["messages"][1]["content"]
        head = user[:user.index(EXCERPT_HEAD) + len(EXCERPT_HEAD)]
        tail = user[user.rindex(TASK_HEAD):]
        W = wins[c]
        if tgt["vulnerable"]:
            ev = {e["span_id"]: e for e in tgt.get("evidence", [])}
            picks = [(i, True) for i, (_, ids) in enumerate(W) if ids & ev.keys()]
            if not picks:
                stat["취약인데 근거 조각 없음(제외)"] += 1
                continue
        else:
            # 다른 속성 근거가 든 조각 = 어려운 비취약
            hard = [i for i, (_, ids) in enumerate(W) if ids & ev_by_case.get(c, set())]
            easy = [i for i in range(len(W)) if i not in hard]
            x = args.neg_per * args.hard_frac  # 소수부는 확률로(neg-per 1이면 절반의 예제에서 어려운 조각)
            k_hard = min(len(hard), int(x) + (rng.random() < x - int(x)))
            sel = rng.sample(hard, k_hard)
            sel += rng.sample(easy, min(len(easy), args.neg_per - k_hard))
            if len(sel) < args.neg_per:
                rest = [i for i in range(len(W)) if i not in sel]
                sel += rng.sample(rest, min(len(rest), args.neg_per - len(sel)))
            picks = [(i, False) for i in sel]
            stat["비취약 어려운 조각"] += k_hard
        for i, lab in picks:
            text, ids = W[i]
            if lab:
                short = shorten_target(tgt)
                inwin = [{"span_id": e["span_id"], "quote": e["quote"]} for e in tgt["evidence"] if e["span_id"] in ids][:2]
                target = {"vulnerable": True, "rationale": short["rationale"], "evidence": inwin}
            else:
                target = {"vulnerable": False, "rationale": "", "evidence": []}
            msgs = [{"role": "system", "content": system}, {"role": "user", "content": head + text + tail},
                    {"role": "assistant", "content": json.dumps(target, ensure_ascii=False)}]
            t = tokenize_example(tok, msgs)
            n = len(t["input_ids"])
            if n > args.max_len:
                stat["길이 초과(제외)"] += 1
                continue
            if t["decision_index"] < 0:
                stat["판정 위치 실패(제외)"] += 1
                continue
            row = {"example_id": f"{ex['example_id']}#w{i:02d}", "case_id": c, "attribute": ex["attribute"],
                   "principle": ex["attribute"][:2], "label": lab, "window": i, "n_windows": len(W),
                   "loss_weight": 1.0, "n_tokens": n, "messages": msgs}
            for r in range(args.pos_repeat if lab else 1):
                out.append(dict(row, repeat=r))
            stat["취약 조각" if lab else "비취약 조각"] += 1

    rng.shuffle(out)
    ns = sorted(r["n_tokens"] for r in out)
    pos_ex = sum(1 for e in exs if e["target_json"]["vulnerable"])
    print(f"사건 {len(wins)}건(조각 {sum(len(w) for w in wins.values())}개) · 예제 {len(exs)}건(취약 {pos_ex}) · 제외 {dict(drops)}")
    print(f"행 구성: {dict(stat)}")
    print(f"학습 행 {len(out)}개(취약 {sum(r['label'] for r in out)} = 조각 × {args.pos_repeat}) · "
          f"토큰 중앙값 {ns[len(ns)//2]} · 최대 {ns[-1]}")
    print(f"예상 학습 시간(Colab T4, 행당 약 13초): 1에폭 {len(out) * 13 / 3600:.1f}시간")
    if not args.stats_only:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            for r in out:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print("→", args.out)


if __name__ == "__main__":
    main()
