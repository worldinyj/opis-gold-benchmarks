#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""검색(발췌) 진단 — 모델 없이 수 초. 골드 근거 문단이 프롬프트 발췌에 들어 있었는지, 모델이 그것을 인용했는지, 발췌를 키우면 어떻게 되는지.

  python diag_retrieval.py [--pred preds/<hybrid>.jsonl] [--cases test] [--sizes 2048,3072,4096] [--out results/diag_retrieval-<이름>.md]

입력 예측 형식(infer_gold.py): attributes[].vulnerable / context_para_ids(프롬프트 발췌의 para_id, BM25 순위 순서) / prompt_tokens /
evidence[].span_id(=인용한 para_id) . 골드 근거 = gold_source.evidence_para_ids(세 모델 중 weak 로 답한 모델들의 근거 문단 합집합 — eval_gold 의 'TP 골드문단 적중'과 같은 정의).
(d) 는 prompts.build_single 을 다시 불러 (max_seq, body_cap) = (n, n) 으로 발췌를 재계산한다(재학습/재추론 없이 상한만 추정). 토큰은 키트 tokenizer 로 센다."""
from __future__ import annotations

import argparse
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Sequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import eval_gold as E  # noqa: E402
import gold_source as G  # noqa: E402
import prompts as P  # noqa: E402

DEFAULT_PRED = "preds/single_s2048_sample_v2_inf_bal-fold_0-hybrid-test.jsonl"
KS = (5, 10, 15, 20, 30)


def frac(k: int, n: int) -> str:
    return f"{k}/{n} ({k / n:.3f})" if n else f"0/0 (-)"


def med(xs: Sequence[float]) -> str:
    return f"{statistics.median(xs):.0f}" if xs else "-"


def analyze(gold: "E.Gold", preds: Dict[str, dict], cases: Sequence[str], tc: "P.TokenCounter", sizes: Sequence[int],
            max_seq: int = 2048, body_cap: int = 2048, fill: Optional[str] = None) -> dict:
    rows = []
    size_cfg = [(max_seq, body_cap)] + [(s, s) for s in sizes if (s, s) != (max_seq, body_cap)]
    for cid in cases:
        paras = gold.paras.of(cid)
        pa = {a["attribute"]: a for a in (preds.get(cid) or {}).get("attributes", [])}
        for code, g in gold.attr_gold(cid).items():
            if not g:
                continue
            a = pa.get(code)
            gp = G.evidence_para_ids(gold.repo, cid, code)
            attr = gold.tax.by_code[code]
            ranked = [p["para_id"] for p in P.rank_single(P.attr_query(attr), paras)]
            r = {"case": cid, "code": code, "gold": gp, "pred_row": a is not None, "tp": bool(a and a.get("vulnerable")),
                 "n_case_paras": len(paras), "ctx_from": "pred", "sizes": {}}
            ctx = (a or {}).get("context_para_ids")
            ptoks = (a or {}).get("prompt_tokens")
            for ms, bc in size_cfg:
                _m, info = P.build_single(cid, attr, paras, tc, max_seq=ms, body_cap=bc, fill=fill if (ms, bc) == (max_seq, body_cap) else None)
                r["sizes"][(ms, bc)] = {"para_ids": info["para_ids"], "prompt_tokens": info["prompt_tokens"]}
            base = r["sizes"][(max_seq, body_cap)]
            if ctx is None:
                ctx, ptoks, r["ctx_from"] = base["para_ids"], base["prompt_tokens"], "recomputed"
            r["ctx"], r["prompt_tokens"] = list(ctx), ptoks
            r["recomputed_same"] = list(ctx) == base["para_ids"]
            gs = set(gp)
            r["any"] = bool(gs & set(ctx))
            r["all"] = bool(gs) and gs <= set(ctx)
            ranks = [ranked.index(x) + 1 for x in gp if x in ranked]
            r["best_rank"] = min(ranks) if ranks else None
            r["recall_k"] = {k: bool(gs & set(ranked[:k])) for k in KS}
            cited = [e.get("span_id") for e in ((a or {}).get("evidence") or [])]
            r["cited"] = cited
            r["cited_gold"] = bool(gs & set(cited))
            r["cited_in_ctx"] = [c in set(ctx) for c in cited]
            rows.append(r)
    return {"rows": rows, "size_cfg": size_cfg, "max_seq": max_seq, "body_cap": body_cap, "fill": fill or "stop"}


def summarize(res: dict, name: str) -> tuple:
    rows = res["rows"]
    L: List[str] = []
    out: Dict[str, object] = {}
    weak = [r for r in rows]
    tp = [r for r in rows if r["tp"]]
    fn = [r for r in rows if not r["tp"]]
    no_ev = [r for r in rows if not r["gold"]]
    out["n_weak"], out["n_tp"], out["n_fn"] = len(weak), len(tp), len(fn)

    def line(group, label):
        n = len(group)
        return f"| {label} | {n} | {frac(sum(r['any'] for r in group), n)} | {frac(sum(r['all'] for r in group), n)} |"

    L += [f"# 검색 진단 — {name}", "",
          f"골드 취약 속성 {len(weak)}개 (TP {len(tp)}, FN {len(fn)}). 골드 근거 문단 정의 = 세 모델 중 weak 응답 근거의 합집합(eval_gold 와 동일). "
          f"골드 근거 문단이 없는 취약 속성 {len(no_ev)}개는 모든 비율에서 '없음'으로 셉니다.", "",
          "## (a) 골드 근거 문단이 프롬프트 발췌에 있었는가", "",
          "| 구분 | n | 하나라도 포함 | 전부 포함 |", "|---|---|---|---|",
          line(weak, "골드 취약 전체"), line(tp, "TP"), line(fn, "FN"), ""]
    out["ctx_any_all"] = (sum(r["any"] for r in weak), len(weak))
    out["ctx_any_tp"] = (sum(r["any"] for r in tp), len(tp))
    out["ctx_any_fn"] = (sum(r["any"] for r in fn), len(fn))

    tp_in = [r for r in tp if r["any"]]
    tp_out = [r for r in tp if not r["any"]]
    hit = sum(r["cited_gold"] for r in tp)
    hit_in = sum(r["cited_gold"] for r in tp_in)
    L += ["## (b) TP 에서 골드 문단 인용(적중)", "",
          "| 구분 | n | 골드 문단 인용 |", "|---|---|---|",
          f"| TP 전체 | {len(tp)} | {frac(hit, len(tp))} |",
          f"| 발췌에 골드 있음 | {len(tp_in)} | {frac(hit_in, len(tp_in))} |",
          f"| 발췌에 골드 없음(적중 불가) | {len(tp_out)} | {frac(sum(r['cited_gold'] for r in tp_out), len(tp_out))} |", "",
          f"- 적중 상한(발췌에 골드가 있는 TP 비율) = {frac(len(tp_in), len(tp))}. 실제 적중 = {frac(hit, len(tp))}. "
          f"상한 대비 {hit_in / len(tp_in):.3f}" if tp_in else "- 발췌에 골드가 있는 TP 없음", ""]
    n_cit = sum(len(r["cited_in_ctx"]) for r in tp)
    n_out = sum(1 for r in tp for x in r["cited_in_ctx"] if not x)
    L += [f"- TP 인용 {n_cit}개 중 발췌 밖 para_id 인용 {n_out}개 ({n_out / n_cit:.3f})" if n_cit else "- TP 인용 없음", ""]
    out["tp_hit"], out["tp_hit_in"], out["tp_in"] = hit, hit_in, len(tp_in)

    L += ["## (c) 발췌 크기와 골드 문단 순위", ""]
    allp = [r["prompt_tokens"] for r in weak if r["prompt_tokens"]]
    nps = [len(r["ctx"]) for r in weak]
    L += [f"- 발췌 문단 수(골드 취약 행): 중앙 {med(nps)}, 최소 {min(nps) if nps else '-'}, 최대 {max(nps) if nps else '-'}; 사건 전체 문단 수 중앙 {med([r['n_case_paras'] for r in weak])}",
          f"- 프롬프트 토큰: 중앙 {med(allp)}, 최대 {max(allp) if allp else '-'}",
          f"- 골드 문단 중 BM25 최고 순위(1=가장 높음): 중앙 {med([r['best_rank'] for r in weak if r['best_rank']])}; "
          f"발췌에 든 행 {med([r['best_rank'] for r in weak if r['best_rank'] and r['any']])}, 못 든 행 {med([r['best_rank'] for r in weak if r['best_rank'] and not r['any']])}",
          ""]
    L += ["| 순위 컷 | 골드 하나라도 top-k | 비율 |", "|---|---|---|"]
    for k in KS:
        c = sum(r["recall_k"][k] for r in weak)
        L.append(f"| top-{k} | {c}/{len(weak)} | {c / len(weak):.3f} |" if weak else f"| top-{k} | 0/0 | - |")
    L.append("")
    same = sum(r["recomputed_same"] for r in weak)
    L += [f"- 재계산 검증: 예측의 context_para_ids 와 이 스크립트의 재계산(키트 tokenizer)이 같은 행 {frac(same, len(weak))}. "
          f"다르면 키트 tokenizer 와 실제 모델 tokenizer 의 토큰 수 차이(예측 쪽이 정답)", ""]
    out["recomputed_same"] = (same, len(weak))

    L += ["## (d) 발췌를 키우면(재계산, max_seq=body_cap=n)", "",
          "| max_seq | 골드 하나라도 | 골드 전부 | 발췌 문단 수 중앙 | 프롬프트 토큰 중앙 | 최대 |", "|---|---|---|---|---|---|"]
    d = {}
    for cfg in res["size_cfg"]:
        a_ = sum(bool(set(r["gold"]) & set(r["sizes"][cfg]["para_ids"])) for r in weak)
        al = sum(bool(r["gold"]) and set(r["gold"]) <= set(r["sizes"][cfg]["para_ids"]) for r in weak)
        n_ = [len(r["sizes"][cfg]["para_ids"]) for r in weak]
        t_ = [r["sizes"][cfg]["prompt_tokens"] for r in weak]
        tag = f"{cfg[0]}" + ("" if cfg[0] == cfg[1] else f" (body_cap {cfg[1]}, 현재)")
        L.append(f"| {tag} | {frac(a_, len(weak))} | {frac(al, len(weak))} | {med(n_)} | {med(t_)} | {max(t_) if t_ else '-'} |")
        d[cfg] = (a_, len(weak))
    L += ["", "- 키우려면 `MAX_SEQ=<n> BODY_CAP=<n>` 로 build 부터 다시(학습 메모리·시간이 커짐). 이 표는 상한(골드가 보이는 비율)일 뿐 적중을 보장하지 않습니다.", ""]
    out["sizes"] = d
    # 한국어 요약(터미널용)
    s = [f"[검색 진단] 골드 취약 {len(weak)} (TP {len(tp)}, FN {len(fn)})",
         f"  (a) 골드 문단이 발췌에 있음: 전체 {frac(*out['ctx_any_all'])}, TP {frac(*out['ctx_any_tp'])}, FN {frac(*out['ctx_any_fn'])}",
         f"  (b) TP 골드 인용 {frac(hit, len(tp))} — 발췌에 골드가 있던 TP {len(tp_in)}개 중 {frac(hit_in, len(tp_in))}; 없던 TP {len(tp_out)}개는 적중 불가",
         f"  (c) 발췌 문단 중앙 {med(nps)}개, 프롬프트 토큰 중앙 {med(allp)}; 골드 BM25 최고순위 중앙 {med([r['best_rank'] for r in weak if r['best_rank']])}"]
    s.append("  (d) 골드가 보이는 비율(하나라도): " + ", ".join(f"{c[0]}→{v[0] / v[1]:.3f}" if v[1] else f"{c[0]}→-" for c, v in d.items()))
    return "\n".join(L) + "\n", "\n".join(s), out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pred", default=DEFAULT_PRED)
    ap.add_argument("--cases", default="test")
    ap.add_argument("--sizes", default="3072,4096", help="비교할 max_seq(=body_cap) 목록, 쉼표")
    ap.add_argument("--max-seq", type=int, help="예측을 만들 때 쓴 발췌 max_seq. 생략하면 예측 파일의 config 에서 읽음(없으면 2048)")
    ap.add_argument("--body-cap", type=int, help="예측을 만들 때 쓴 body_cap. 생략하면 예측 파일의 config(없으면 2048)")
    ap.add_argument("--repo")
    ap.add_argument("--tokenizer")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    from build_data import resolve_tokenizer
    repo = G.resolve_repo(a.repo)
    gold = E.Gold(repo)
    pp = Path(a.pred)
    if not pp.exists():
        raise SystemExit(f"예측 파일이 없습니다: {pp}")
    preds = E.load_preds([str(pp)])
    cases = gold.cases(a.cases)
    tc = P.TokenCounter(P.load_hf_tokenizer(resolve_tokenizer(a.tokenizer)))
    sizes = [int(x) for x in a.sizes.split(",") if x.strip()]
    cfg = next((r.get("config") or {} for r in preds.values() if r.get("config")), {})
    ms = a.max_seq or int(cfg.get("max_seq") or 2048)
    bc = a.body_cap or int(cfg.get("body_cap") or 2048)
    fill = cfg.get("excerpt_fill") or "stop"
    print(f"예측 파일 발췌 설정: max_seq={ms} body_cap={bc} fill={fill}")
    res = analyze(gold, preds, cases, tc, sizes, ms, bc, fill)
    name = pp.stem
    md, summary, _ = summarize(res, name)
    out = Path(a.out) if a.out else Path("results") / f"diag_retrieval-{name}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(summary)
    print(f"→ {out}")


if __name__ == "__main__":
    main()
