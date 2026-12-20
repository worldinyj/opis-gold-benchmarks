"""opis-gold-benchmarks 정답셋(T-A) → Gemma 4 E4B 학습용 train/valid/test JSONL (Qwen·EXAONE판과 같은 규칙, 토크나이저만 다름).

사용 예 (PowerShell):
  git worktree add --detach ../opis-gold-1921921a 1921921a      # 정답셋 고정 커밋
  python scripts/build_dataset.py --gold-dir ../opis-gold-1921921a --max-len 4096 \\
      --expected-commit 1921921a3e3401b43cd290db08dff348c8ae975a

처리 규칙
  1. 입력: gold/qlora/gemini_t_a.jsonl (T-A 속성 판정), gold/consensus/three_ai_matrix.json, index/splits.json
  2. 라벨: 3-AI 합의 등급이 --grades(기본 A,B)에 속하고 확정 상태(CONFIRMED_WEAK / CONFIRMED_NOT_WEAK)와
     정답 JSON의 vulnerable 값이 일치하는 행만 사용. 전문가 확정 라벨(등급 A)이 정답셋에 반영되면
     정답셋을 갱신한 뒤 이 스크립트를 다시 실행하면 된다(커밋 해시가 build_report.json에 기록됨).
  3. 분할: 사건 단위 고정 분할을 그대로 사용. --val-fold(기본 fold_0)는 검증, 나머지 fold는 학습,
     test 8건은 test.jsonl로만 저장(최종 1회 채점 전까지 열지 않음).
     --train-on-valid: 모델 선택이 끝난 뒤 같은 레시피로 최종판을 재학습할 때 검증 fold도 학습에 넣는다.
  4. 정답 형식(--target): short(기본) = 판정 + 한 문장 사유 + 근거 ≤2, 비취약은 빈 사유·근거.
     full = 원본 그대로. (Gemma 4 실험 R1~R3 교훈: 긴 사유가 손실을 지배해 판정이 무너짐)
  5. 길이: Gemma 4 토크나이저로 실제 토큰 수를 세고, --max-len 초과 시 근거 문단을 제외한 발췌 문단을
     뒤에서부터 제거한다. 그래도 넘으면 제외.
  6. 학습 분포: 취약 --pos-repeat 배 반복, 비취약 --neg-keep 비율만 유지(시드 고정). 검증·시험은 원본 분포.
"""
import argparse
import hashlib
import json
import random
import re
import statistics
import subprocess
import sys
from collections import Counter
from pathlib import Path

PARA_SPLIT = re.compile(r"\n\n(?=\[ROOT-\d{3}-p\d+-\d+\])")
PARA_ID = re.compile(r"^\[(ROOT-\d{3}-p\d+-\d+)\]")
EXCERPT_HEAD = "[보고서 발췌]\n"
TASK_HEAD = "\n\n[과제]"
SENTENCE = re.compile(r"^(.+?[.!?])(\s|$)", re.S)
CONFIRMED = {"CONFIRMED_WEAK": True, "CONFIRMED_NOT_WEAK": False}


# ---------------------------------------------------------------------------
# 순수 함수 (토크나이저 없이 테스트 가능)
# ---------------------------------------------------------------------------
def split_user_content(content):
    """user 메시지 → (머리, 문단 리스트, 꼬리). 형식이 다르면 ValueError."""
    s = content.index(EXCERPT_HEAD) + len(EXCERPT_HEAD)
    e = content.rindex(TASK_HEAD)
    return content[:s], PARA_SPLIT.split(content[s:e]), content[e:]


def drop_last_paragraph(content, keep_ids):
    """근거 문단(keep_ids)이 아닌 발췌 문단 중 가장 뒤의 것을 하나 제거한다. 제거할 게 없으면 None."""
    head, paras, tail = split_user_content(content)
    for i in range(len(paras) - 1, -1, -1):
        m = PARA_ID.match(paras[i])
        if m and m.group(1) in keep_ids:
            continue
        if len(paras) == 1:
            return None
        del paras[i]
        return head + "\n\n".join(paras) + tail
    return None


def shorten_target(target):
    """판정 + 한 문장 사유 + 근거 ≤2. 비취약은 빈 사유·근거. 키 순서(vulnerable 먼저)를 고정한다."""
    vul = bool(target["vulnerable"])
    if not vul:
        return {"vulnerable": False, "rationale": "", "evidence": []}
    r = (target.get("rationale") or "").strip()
    m = SENTENCE.match(r)
    r = m.group(1) if m else r
    ev = [{"span_id": e["span_id"], "quote": e["quote"]} for e in target.get("evidence", [])[:2]]
    return {"vulnerable": True, "rationale": r, "evidence": ev}


def balance_train(rows, pos_repeat, neg_keep, seed):
    rng = random.Random(seed)
    pos = [r for r in rows if r["label"]]
    neg = [r for r in rows if not r["label"]]
    neg = sorted(neg, key=lambda r: r["example_id"])
    rng.shuffle(neg)
    neg = neg[: round(len(neg) * neg_keep)]
    out = []
    for r in pos:
        for k in range(pos_repeat):
            out.append({**r, "repeat": k})
    out += [{**r, "repeat": 0} for r in neg]
    rng.shuffle(out)
    return out


# ---------------------------------------------------------------------------
def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_info(gold_dir):
    def run(*a):
        try:
            return subprocess.run(["git", "-C", str(gold_dir), *a], capture_output=True, text=True, check=True).stdout.strip()
        except Exception:  # noqa: BLE001
            return None

    return {"commit": run("rev-parse", "HEAD"), "dirty": bool(run("status", "--porcelain"))}


def token_stats(xs):
    if not xs:
        return {}
    s = sorted(xs)
    return {"min": s[0], "median": statistics.median(s), "p90": s[int(0.9 * (len(s) - 1))], "max": s[-1]}


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gold-dir", required=True, type=Path)
    ap.add_argument("--out-dir", default=Path("data"), type=Path)
    ap.add_argument("--base-model", default=None, help="토크나이저를 가져올 모델(기본: common.DEFAULT_BASE)")
    ap.add_argument("--max-len", type=int, default=3072)
    ap.add_argument("--val-fold", default="fold_0", choices=["fold_0", "fold_1", "fold_2", "fold_3"])
    ap.add_argument("--grades", default="A,B")
    ap.add_argument("--target", default="short", choices=["short", "full"])
    ap.add_argument("--pos-repeat", type=int, default=2)
    ap.add_argument("--neg-keep", type=float, default=0.5)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--train-on-valid", action="store_true",
                    help="검증 fold도 학습에 포함(모델 선택이 끝난 뒤 최종판 재학습용). valid.jsonl은 점검용으로만 씀")
    ap.add_argument("--expected-commit", default=None, help="정답셋 커밋을 고정하려면 지정(불일치 시 중단)")
    args = ap.parse_args()

    from common import DEFAULT_BASE, check_tokenizer, load_tokenizer, tokenize_example

    gold = args.gold_dir
    f_ta = gold / "gold/qlora/gemini_t_a.jsonl"
    f_mx = gold / "gold/consensus/three_ai_matrix.json"
    f_sp = gold / "index/splits.json"
    for f in (f_ta, f_mx, f_sp):
        if not f.exists():
            sys.exit(f"입력 파일 없음: {f}")
    gi = git_info(gold)
    if args.expected_commit and gi["commit"] != args.expected_commit:
        sys.exit(f"정답셋 커밋 불일치: 기대 {args.expected_commit}, 실제 {gi['commit']}")
    if gi["dirty"]:
        print("[경고] 정답셋 작업 트리에 커밋되지 않은 변경이 있습니다.")

    grades = set(args.grades.split(","))
    case_to_split = json.load(open(f_sp, encoding="utf-8"))["case_to_split"]
    matrix = {
        f"{r['case_id']}-{r['attribute']}": r for r in json.load(open(f_mx, encoding="utf-8"))["rows"]
    }

    base = args.base_model or DEFAULT_BASE
    tok = load_tokenizer(base)
    check_tokenizer(tok)

    drops = Counter()
    trimmed = Counter()
    rows = []
    for line in open(f_ta, encoding="utf-8-sig"):
        ex = json.loads(line)
        cons = matrix.get(f"{ex['case_id']}-{ex['attribute']}")
        if cons is None:
            drops["합의 행 없음"] += 1
            continue
        if cons.get("grade") not in grades:
            drops[f"등급 {cons.get('grade')} 제외"] += 1
            continue
        if cons.get("final_status") not in CONFIRMED:
            drops[f"미확정 {cons.get('final_status')}"] += 1
            continue
        target = ex["target_json"]
        if CONFIRMED[cons["final_status"]] != bool(target["vulnerable"]):
            drops["합의와 정답 JSON 불일치"] += 1
            continue
        split = case_to_split[ex["case_id"]]
        if ex.get("split") and ex["split"] != split:
            sys.exit(f"분할 불일치: {ex['example_id']} {ex['split']} vs splits.json {split}")

        new_target = shorten_target(target) if args.target == "short" else target
        keep_ids = {e["span_id"] for e in target.get("evidence", [])}
        system, user = ex["messages"][0]["content"], ex["messages"][1]["content"]

        n_trim = 0
        while True:
            msgs = [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
                {"role": "assistant", "content": json.dumps(new_target, ensure_ascii=False)},
            ]
            t = tokenize_example(tok, msgs)
            n = len(t["input_ids"])
            if n <= args.max_len:
                break
            user2 = drop_last_paragraph(user, keep_ids)
            if user2 is None:
                break
            user, n_trim = user2, n_trim + 1
        if n > args.max_len:
            drops[f"길이 초과(>{args.max_len})"] += 1
            continue
        if t["decision_index"] < 0:
            drops["판정 토큰 위치 확인 실패"] += 1
            continue
        if n_trim:
            trimmed[split] += 1

        rows.append(
            {
                "example_id": ex["example_id"],
                "case_id": ex["case_id"],
                "attribute": ex["attribute"],
                "principle": ex["principle"],
                "split": split,
                "label": bool(new_target["vulnerable"]),
                "grade": cons["grade"],
                "loss_weight": ex.get("loss_weight", 1.0),
                "is_hard_negative": ex.get("is_hard_negative", False),
                "is_rare_attribute": ex.get("is_rare_attribute", False),
                "n_tokens": n,
                "trimmed_paragraphs": n_trim,
                "messages": msgs,
            }
        )

    held_out = ("test",) if args.train_on_valid else ("test", args.val_fold)
    train = [r for r in rows if r["split"] not in held_out]
    valid = [r for r in rows if r["split"] == args.val_fold]
    test = [r for r in rows if r["split"] == "test"]
    train_bal = balance_train(train, args.pos_repeat, args.neg_keep, args.seed)

    # 누수 점검: 분할 간 사건 중복 없음
    cases = {k: {r["case_id"] for r in v} for k, v in (("train", train), ("valid", valid), ("test", test))}
    assert not (cases["train"] & cases["test"]) and not (cases["valid"] & cases["test"])
    if args.train_on_valid:
        print(f"[주의] --train-on-valid: valid({args.val_fold})가 학습에 포함됨 → valid 점수는 점검용(낙관적)")
    else:
        assert not (cases["train"] & cases["valid"])

    args.out_dir.mkdir(parents=True, exist_ok=True)
    outs = {"train.jsonl": train_bal, "valid.jsonl": valid, "test.jsonl": test}
    for name, data in outs.items():
        write_jsonl(args.out_dir / name, data)

    def summary(data):
        return {
            "n": len(data),
            "cases": len({r["case_id"] for r in data}),
            "positives": sum(r["label"] for r in data),
            "tokens": token_stats([r["n_tokens"] for r in data]),
        }

    report = {
        "gold": {"dir": str(gold), **gi, "inputs_sha256": {str(f.relative_to(gold)): sha256(f) for f in (f_ta, f_mx, f_sp)}},
        "args": {k: str(v) for k, v in vars(args).items()},
        "tokenizer": base,
        "dropped": dict(drops),
        "trimmed_examples_by_split": dict(trimmed),
        "train_before_balance": summary(train),
        "splits": {name: summary(data) for name, data in outs.items()},
        "outputs_sha256": {name: sha256(args.out_dir / name) for name in outs},
    }
    with open(args.out_dir / "build_report.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: report[k] for k in ("dropped", "trimmed_examples_by_split", "splits")}, ensure_ascii=False, indent=2))
    print(f"정답셋 커밋: {gi['commit']}  → {args.out_dir / 'build_report.json'}")


if __name__ == "__main__":
    main()
