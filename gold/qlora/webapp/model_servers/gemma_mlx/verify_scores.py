"""앱의 발췌·프롬프트와 모델 서버가 골드 키트의 저장된 valid 점수를 재현하는지 확인한다(계획서 G2·G3).

  python verify_scores.py --profile gemma4-e4b-mlx --preds <..-score-fold_0-fp32.jsonl> --cases-dir <data/preprocessed> [--limit 60] [--out 결과.json]

G2: 문단 선택과 프롬프트 토큰 수가 모든 행에서 같아야 한다.  G3: 확률 차이 평균 0.02, 최대 0.10 이하.
test 사건은 1회 채점 원칙 때문에 거부한다. 사용하는 것은 앱과 같은 코드(opis_web.prompting, backends)다.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from opis_web import backends as B  # noqa: E402
from opis_web.jobs import TAX  # noqa: E402
from opis_web.prompting import Prompter  # noqa: E402

TEST = {f"ROOT-{n:03d}" for n in (4, 5, 7, 13, 14, 20, 25, 37)}
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--profile", required=True)
ap.add_argument("--preds", type=Path, required=True)
ap.add_argument("--cases-dir", type=Path, required=True)
ap.add_argument("--limit", type=int, default=0, help="점수를 비교할 행 수(0 = 전체). 사건과 확률 구간에 고르게 고른다")
ap.add_argument("--out", type=Path)
a = ap.parse_args()

be = B.make(B.load_profile(ROOT / "profiles", a.profile))
info = be.health()
print(info)
tax = {t["code"]: t for t in TAX}
saved = [json.loads(x) for x in open(a.preds, encoding="utf-8")]
if TEST & {r["case_id"] for r in saved}:
    raise SystemExit("test 사건이 들어 있는 파일은 쓰지 않습니다.")

rows, bad = [], []
for r in saved:
    paras = [json.loads(x) for x in open(a.cases_dir / r["case_id"] / "paragraphs.jsonl", encoding="utf-8")]
    pr = Prompter(B.load_profile(ROOT / "profiles", a.profile), be, r["case_id"], paras)
    for it in r["attributes"]:
        msgs, ids = pr.build(tax[it["attribute"]])
        n = be.count(chats=[msgs])[1][0]
        if ids != it["context_para_ids"] or n != it["prompt_tokens"]:
            bad.append((r["case_id"], it["attribute"], n, it["prompt_tokens"]))
        rows.append((r["case_id"], it["attribute"], msgs, it["p_weak"]))
print(f"G2 프롬프트 일치 {len(rows) - len(bad)}/{len(rows)}", bad[:5])

pick = sorted(rows, key=lambda x: (x[3], x[0], x[1]))
if a.limit and a.limit < len(pick):
    pick = [pick[round(i * (len(pick) - 1) / (a.limit - 1))] for i in range(a.limit)]
out, t0 = [], time.time()
for cid, code, msgs, want in pick:
    p, mass, _ = be.decide(msgs)
    out.append({"case_id": cid, "attribute": code, "saved": want, "now": p, "mass": mass})
diff = [abs(x["saved"] - x["now"]) for x in out]
flip = sum((x["saved"] >= .5) != (x["now"] >= .5) for x in out)
res = {"g2_rows": len(rows), "g2_mismatch": len(bad), "g3_rows": len(out), "mean_diff": sum(diff) / len(diff), "max_diff": max(diff), "flips": flip,
       "min_mass": min(x["mass"] for x in out), "seconds_per_row": (time.time() - t0) / len(out), "server": info}
ok = not bad and res["mean_diff"] <= 0.02 and res["max_diff"] <= 0.10
print(json.dumps(res, ensure_ascii=False, indent=1), "\n통과" if ok else "\n실패")
if a.out:
    a.out.write_text(json.dumps({**res, "pass": ok, "rows": out}, ensure_ascii=False, indent=1), encoding="utf-8")
sys.exit(0 if ok else 1)
