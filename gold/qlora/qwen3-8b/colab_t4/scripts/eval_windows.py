"""조각(창) 채점: build_windows.py가 만든 조각마다 p_weak를 내고, 예제별로 모아(최댓값 등) 지표를 낸다.

- 조각 결과는 --rows-out(JSONL)에 --save-every개마다 '열고-쓰고-닫기'로 추가 저장(Colab의 Drive 연결은
  파일을 닫아야 Drive에 올리므로) → 세션이 끊겨도 같은 명령으로 이어서 채점. 잘린 마지막 줄은 버린다.
- --aggregate-only: 이미 채점한 조각 결과로 집계만(GPU 불필요). --partial: 다 끝나지 않았어도 조각이
  모두 채점된 예제만으로 중간 집계.

사용 예:
  python scripts/eval_windows.py --adapter .../checkpoint-92 --data valid_windows.jsonl \
      --rows-out windows_rows.jsonl --out windows_summary.json
"""
import argparse
import json
import os
import sys
import time

from metrics import metrics


def aggregate(win_rows, threshold):
    by = {}
    for r in win_rows:
        by.setdefault(r["parent_id"], []).append(r)
    agg = {}
    for pid, ws in by.items():
        ps = sorted((w["p_weak"] for w in ws), reverse=True)
        ev = [w["p_weak"] for w in ws if w.get("has_evidence")]
        agg[pid] = {
            "example_id": pid, "case_id": ws[0]["case_id"], "attribute": ws[0]["attribute"], "label": ws[0]["label"],
            "n_windows": len(ws), "max": ps[0], "second": ps[1] if len(ps) > 1 else ps[0],
            "top2_mean": (ps[0] + (ps[1] if len(ps) > 1 else ps[0])) / 2,
            "n_over": sum(p >= threshold for p in ps),
            "ev_max": max(ev) if ev else None,
            "argmax_window": max(ws, key=lambda w: w["p_weak"])["window"],
        }
    out = {}
    for rule in ("max", "second", "top2_mean"):
        rows = [{"example_id": a["example_id"], "case_id": a["case_id"], "label": a["label"], "p_weak": a[rule]}
                for a in agg.values()]
        out[rule] = metrics(rows, threshold)
    return agg, out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base-model", default=None)
    ap.add_argument("--adapter")
    ap.add_argument("--data", required=True)
    ap.add_argument("--rows-out", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--threshold", type=float, default=0.5)
    ap.add_argument("--embed-on-cpu", action="store_true")
    ap.add_argument("--aggregate-only", action="store_true")
    ap.add_argument("--partial", action="store_true", help="미완료여도 조각이 다 채점된 예제만으로 집계")
    ap.add_argument("--save-every", type=int, default=20)
    args = ap.parse_args()

    data = [json.loads(l) for l in open(args.data, encoding="utf-8")]
    done = {}
    if os.path.exists(args.rows_out):
        bad = 0
        for l in open(args.rows_out, encoding="utf-8"):
            if l.strip():
                try:
                    r = json.loads(l)
                except json.JSONDecodeError:  # 끊길 때 잘린 줄
                    bad += 1
                    continue
                done[r["example_id"]] = r
        if bad:
            print(f"[rows] 잘린 줄 {bad}개 무시(다시 채점됨)")
    todo = [d for d in data if d["example_id"] not in done]
    print(f"[data] 조각 {len(data)}개 (이미 채점 {len(done)}, 남음 {len(todo)})", flush=True)

    if todo and not args.aggregate_only:
        import torch
        from transformers import AutoTokenizer

        from common import DECISION_PREFIX, DEFAULT_BASE, check_tokenizer, decision_token_ids, load_4bit_model, render_prompt

        base = args.base_model or DEFAULT_BASE
        tok = AutoTokenizer.from_pretrained(base)
        check_tokenizer(tok)
        t_id, f_id = decision_token_ids(tok)
        pre = tok(DECISION_PREFIX, add_special_tokens=False).input_ids
        model = load_4bit_model(base, embed_on_cpu=args.embed_on_cpu)
        if args.adapter:
            from peft import PeftModel

            model = PeftModel.from_pretrained(model, args.adapter)
        model.eval()
        t0 = time.time()
        buf = []

        def save():
            if buf:
                with open(args.rows_out, "a", encoding="utf-8") as f:
                    f.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in buf))
                buf.clear()

        with torch.no_grad():
            for i, ex in enumerate(todo):
                ids = tok(render_prompt(tok, ex["messages"]), add_special_tokens=False).input_ids + pre
                x = torch.tensor([ids], device="cuda")
                with torch.autocast("cuda", dtype=torch.float16):
                    lg = model(input_ids=x, logits_to_keep=1, use_cache=False).logits[0, -1].float()
                two = torch.softmax(lg[[t_id, f_id]], dim=-1)
                r = {k: ex[k] for k in ("example_id", "parent_id", "window", "case_id", "attribute", "label", "has_evidence")}
                r["p_weak"] = two[0].item()
                r["decision_mass"] = torch.softmax(lg, dim=-1)[[t_id, f_id]].sum().item()
                r["tokens"] = len(ids)
                buf.append(r)
                done[r["example_id"]] = r
                if len(buf) >= args.save_every:
                    save()
                if (i + 1) % 50 == 0:
                    el = (time.time() - t0) / (i + 1)
                    print(f"  {len(done)}/{len(data)}  {el:.1f}s/조각  남은 시간 약 {el * (len(todo) - i - 1) / 60:.0f}분", flush=True)

            save()

    rows = [done[d["example_id"]] for d in data if d["example_id"] in done]
    if len(rows) < len(data):
        if not args.partial:
            print(f"아직 {len(data) - len(rows)}개가 남아 집계하지 않습니다(--partial이면 중간 집계).")
            return 1
        need = {}
        for d in data:
            need.setdefault(d["parent_id"], []).append(d["example_id"] in done)
        full = {k for k, v in need.items() if all(v)}
        rows = [r for r in rows if r["parent_id"] in full]
        print(f"[중간 집계] 조각 {len(done)}/{len(data)} · 조각이 다 채점된 예제 {len(full)}/{len(need)}건만 집계"
              f"(취약 {sum(1 for r in rows if r['label'] and r['window'] == 0)}건)")
        if not rows:
            return 1
    agg, res = aggregate(rows, args.threshold)
    print("\n규칙          AUC     F1   정밀도  재현율  pred+  최적F1(임계)")
    for rule, m in res.items():
        print(f"{rule:<11}{m['auc']:>7}{m['micro_f1']:>7}{m['precision']:>8}{m['recall']:>8}{m['predicted_positive']:>7}"
              f"   {m['sweep_best_f1']} ({m['sweep_best_thr']:.3f})")
    json.dump({"data": args.data, "adapter": args.adapter, "threshold": args.threshold,
               "complete": len(rows) == len(data), "metrics": res,
               "examples": list(agg.values())}, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→", args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
