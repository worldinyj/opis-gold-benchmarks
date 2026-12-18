"""조각(창) 평가 데이터 만들기: 원래 T-A 예제의 발췌를 '보고서 전체를 겹치게 나눈 조각'으로 바꾼다.

예제 1건 → 조각 수만큼의 행. 각 행은 원래 예제와 같은 system·user 형식(발췌 부분만 다름)과 정답 assistant를 가진다.
채점은 scripts/eval_windows.py (예제별 최댓값 p_weak).

사용 예:
  python scripts/build_windows.py --input data/valid.jsonl \
      --preprocessed ../opis-gold-1921921a/data/preprocessed --out data_windows/valid_windows.jsonl
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "webapp"))
import pipeline as P  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True)
    ap.add_argument("--preprocessed", required=True, help="정답셋 data/preprocessed (사건별 paragraphs.jsonl)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--budget", type=int, default=2048)
    ap.add_argument("--overlap", type=int, default=2)
    ap.add_argument("--tokenizer", default=None, help="주면 실제 토큰 수로 조각을 나누고(--budget을 실제 토큰으로 해석) 길이를 확인")
    args = ap.parse_args()
    tok, measure = None, None
    if args.tokenizer:
        from common import load_tokenizer

        tok = load_tokenizer(args.tokenizer)
        measure = lambda t: len(tok(t, add_special_tokens=False).input_ids)  # noqa: E731

    seen, rows = set(), []
    for line in open(args.input, encoding="utf-8"):
        r = json.loads(line)
        if r["example_id"] not in seen:
            seen.add(r["example_id"])
            rows.append(r)

    cache, out, lens = {}, [], []
    for r in rows:
        c = r["case_id"]
        if c not in cache:
            paras = [json.loads(l) for l in open(os.path.join(args.preprocessed, c, "paragraphs.jsonl"), encoding="utf-8")]
            cache[c] = P.windows(paras, args.budget, args.overlap, measure)
        user = r["messages"][1]["content"]
        head, rest = user.split("[보고서 발췌]\n", 1)
        tail = rest[rest.index("\n\n[과제]"):]
        ev = [e["span_id"] for e in json.loads(r["messages"][2]["content"]).get("evidence", [])]
        for i, (text, ids) in enumerate(cache[c]):
            out.append({
                "example_id": f"{r['example_id']}#w{i:02d}",
                "parent_id": r["example_id"], "window": i, "n_windows": len(cache[c]),
                "case_id": c, "attribute": r["attribute"], "label": r["label"],
                "has_evidence": bool(ev) and any(e in ids for e in ev),
                "messages": [r["messages"][0], {"role": "user", "content": head + "[보고서 발췌]\n" + text + tail},
                             r["messages"][2]],
            })
    if tok:
        sys.path.insert(0, os.path.dirname(__file__))
        from common import render_prompt

        lens = [len(tok(render_prompt(tok, o["messages"]), add_special_tokens=False).input_ids) for o in out]
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        for o in out:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
    pos = [r for r in rows if r["label"]]
    covered = sum(1 for r in pos if any(o["has_evidence"] for o in out if o["parent_id"] == r["example_id"]))
    print(f"예제 {len(rows)}건 → 조각 행 {len(out)}개 (사건별 조각 수 {dict((c, len(w)) for c, w in cache.items())})")
    print(f"취약 {len(pos)}건 중 정답 근거가 어느 조각엔가 들어간 예제 {covered}건")
    if lens:
        lens.sort()
        print(f"프롬프트 토큰: 중앙값 {lens[len(lens)//2]}, 최대 {lens[-1]}, 4096 초과 {sum(l > 4096 for l in lens)}개")
    print("→", args.out)


if __name__ == "__main__":
    main()
