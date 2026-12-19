"""운영 조건 평가 데이터: valid(또는 test) 예제의 발췌를 'BM25만으로 고른 발췌'로 바꾼다.

정답셋(T-A)의 발췌는 취약 예제에만 정답 근거 문단을 맨 앞에 넣었다. 실제 보고서를 넣을 때는 근거를 모르므로
웹 앱(webapp/pipeline.py)과 같은 BM25 검색만으로 발췌한다. Qwen 실험에서 이 차이로 valid F1이 0.895 → 0.651로
떨어졌으므로(진행현황 §5.1 0단계), EXAONE·Gemma는 처음부터 이 조건을 함께 채점한다.

- 질의: "<속성코드> <속성명> <정의>", 예산 2,048 추정 토큰(webapp BUDGET 기본값과 같음).
- 비취약 예제는 원래 발췌와 글자까지 같아야 한다(정답셋도 같은 BM25로 만들었음) → 다르면 경고로 알림.
- 정답 JSON(assistant)은 그대로 둔다. 채점은 판정(p_weak)만 쓴다.

사용 예:
  python scripts/build_bm25only.py --input data/valid.jsonl \
      --preprocessed ../opis-gold-1921921a/data/preprocessed --out data_bm25/valid_bm25only.jsonl
"""
import argparse
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "webapp"))
import pipeline as P  # noqa: E402

EXCERPT_HEAD = "[보고서 발췌]\n"
TASK_HEAD = "\n\n[과제]"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True)
    ap.add_argument("--preprocessed", required=True, help="정답셋 data/preprocessed (사건별 paragraphs.jsonl)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--budget", type=int, default=2048)
    args = ap.parse_args()

    tax = {a["code"]: a for a in P.load_taxonomy()}
    idx_cache, out = {}, []
    changed = {True: 0, False: 0}
    neg_mismatch = []
    pos_ev_in, pos_total = 0, 0
    for line in open(args.input, encoding="utf-8"):
        r = json.loads(line)
        c = r["case_id"]
        if c not in idx_cache:
            paras = [json.loads(l) for l in open(os.path.join(args.preprocessed, c, "paragraphs.jsonl"), encoding="utf-8")]
            idx_cache[c] = P.BM25Index(paras)
        a = tax[r["attribute"]]
        excerpt, ids = idx_cache[c].excerpt(f"{a['code']} {a['name']} {a['definition']}", args.budget)

        user = r["messages"][1]["content"]
        s = user.index(EXCERPT_HEAD) + len(EXCERPT_HEAD)
        e = user.rindex(TASK_HEAD)
        new_user = user[:s] + excerpt + user[e:]
        if new_user != user:
            changed[bool(r["label"])] += 1
            if not r["label"]:
                neg_mismatch.append(r["example_id"])
        if r["label"]:
            pos_total += 1
            ev = [x["span_id"] for x in json.loads(r["messages"][2]["content"]).get("evidence", [])]
            pos_ev_in += bool(ev) and any(x in ids for x in ev)
        out.append({**r, "messages": [r["messages"][0], {"role": "user", "content": new_user}, r["messages"][2]],
                    "excerpt_ids": ids, "condition": "bm25only"})

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        for o in out:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
    sha = hashlib.sha256(open(args.out, "rb").read()).hexdigest()
    print(f"예제 {len(out)}건 | 발췌가 바뀐 예제: 취약 {changed[True]}건, 비취약 {changed[False]}건")
    print(f"취약 {pos_total}건 중 정답 근거 문단이 BM25 발췌에 들어간 예제 {pos_ev_in}건")
    if neg_mismatch:
        print(f"[경고] 비취약인데 원래 발췌와 다른 예제 {len(neg_mismatch)}건(정답셋 BM25 재현 불일치): {neg_mismatch[:5]}")
    print(f"→ {args.out} (SHA-256 {sha})")


if __name__ == "__main__":
    main()
