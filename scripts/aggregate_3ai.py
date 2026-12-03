"""Aggregate Gemini/Claude/ChatGPT 40-attribute reviews using 3-AI consensus rules."""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

from common import (
    GOLD_DIR,
    MODELS_DIR,
    RARE_ATTRIBUTES,
    dump_json,
    load_drive_sources,
    load_json,
    load_taxonomy,
)


def _load_optional(path: Path) -> Optional[Dict[str, Any]]:
    return load_json(path) if path.exists() else None


def adjudicate_row(
    case_id: str,
    attr_code: str,
    model_rows: Dict[str, Optional[Dict[str, Any]]],
    model_s5a_passed: Dict[str, bool],
    s5b_flagged_attrs: Dict[str, Dict[str, Dict[str, Any]]],
    expert_override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Compute consensus status and QLoRA grade/weight for one (case_id, attribute) pair."""
    votes: Dict[str, Optional[str]] = {}
    valid_decisions: List[str] = []
    valid_bases: List[str] = []
    deciding_quote: Optional[str] = None
    notes: List[str] = []

    for m in ("gemini", "claude", "chatgpt"):
        row = model_rows.get(m)
        if row is None:
            votes[m] = None
            continue
        votes[m] = row["decision"]
        if not model_s5a_passed.get(m, False):
            notes.append(f"{m}:s5a_failed")
            continue
        s5b_item = s5b_flagged_attrs.get(m, {}).get(attr_code)
        if s5b_item and s5b_item.get("route") in ("s6_queue", "retry_s3b"):
            notes.append(f"{m}:s5b_{s5b_item['route']}")
        if row["decision"] != "insufficient":
            valid_decisions.append(row["decision"])
            valid_bases.append(row["basis"])
            if row["decision"] == "weak" and not deciding_quote and row.get("evidence"):
                deciding_quote = row["evidence"][0]["quote"]

    weak_votes = sum(1 for v in votes.values() if v == "weak")
    completed_models = sum(1 for v in votes.values() if v is not None)
    all_three_present = completed_models == 3
    all_three_valid_non_insuff = all_three_present and len(valid_decisions) == 3

    # Expert adjudication overrides everything when present
    if expert_override is not None:
        exp_dec = expert_override["decision"]
        if exp_dec == "weak":
            return {
                "case_id": case_id,
                "attribute": attr_code,
                "votes": votes,
                "weak_votes": weak_votes,
                "completed_models": completed_models,
                "final_status": "CONFIRMED_WEAK",
                "grade": "A",
                "loss_weight": 1.0,
                "deciding_quote": expert_override.get("deciding_quote") or deciding_quote,
                "expert_required": False,
                "qlora_sft_v1_ready": True,
                "note": "전문가 확정(취약)",
            }
        if exp_dec == "not_weak":
            return {
                "case_id": case_id,
                "attribute": attr_code,
                "votes": votes,
                "weak_votes": weak_votes,
                "completed_models": completed_models,
                "final_status": "CONFIRMED_NOT_WEAK",
                "grade": "A",
                "loss_weight": 1.0,
                "deciding_quote": None,
                "expert_required": False,
                "qlora_sft_v1_ready": True,
                "note": "전문가 확정(비취약)",
            }
        return {
            "case_id": case_id,
            "attribute": attr_code,
            "votes": votes,
            "weak_votes": weak_votes,
            "completed_models": completed_models,
            "final_status": "MASKED_INSUFFICIENT",
            "grade": "X",
            "loss_weight": 0.0,
            "deciding_quote": None,
            "expert_required": True,
            "qlora_sft_v1_ready": False,
            "note": "전문가 보류(학습 마스크)",
        }

    # Check if every available model answered insufficient or failed S5a
    if completed_models > 0 and all(v == "insufficient" for v in votes.values() if v is not None):
        return {
            "case_id": case_id,
            "attribute": attr_code,
            "votes": votes,
            "weak_votes": weak_votes,
            "completed_models": completed_models,
            "final_status": "MASKED_INSUFFICIENT",
            "grade": "X",
            "loss_weight": 0.0,
            "deciding_quote": None,
            "expert_required": True,
            "qlora_sft_v1_ready": False,
            "note": "근거 부족(학습 마스크)",
        }

    # Full 3-AI voting rule: >=2 weak -> CONFIRMED_WEAK; 0 weak -> CONFIRMED_NOT_WEAK; 1 weak -> EXPERT_REVIEW
    if all_three_valid_non_insuff:
        if weak_votes >= 2:
            return {
                "case_id": case_id,
                "attribute": attr_code,
                "votes": votes,
                "weak_votes": weak_votes,
                "completed_models": 3,
                "final_status": "CONFIRMED_WEAK",
                "grade": "B",
                "loss_weight": 1.0,
                "deciding_quote": deciding_quote,
                "expert_required": False,
                "qlora_sft_v1_ready": True,
                "note": f"3-AI {weak_votes}/3 취약 확정" + (f" ({';'.join(notes)})" if notes else ""),
            }
        if weak_votes == 0:
            # not_covered negatives get loss_weight 0.5 per training spec
            has_reviewed_ok = any(b == "reviewed_ok" for b in valid_bases)
            lw = 1.0 if has_reviewed_ok else 0.5
            return {
                "case_id": case_id,
                "attribute": attr_code,
                "votes": votes,
                "weak_votes": 0,
                "completed_models": 3,
                "final_status": "CONFIRMED_NOT_WEAK",
                "grade": "B",
                "loss_weight": lw,
                "deciding_quote": None,
                "expert_required": False,
                "qlora_sft_v1_ready": True,
                "note": "3-AI 0/3 비취약 확정" + (" (not_covered 0.5)" if lw == 0.5 else ""),
            }
        return {
            "case_id": case_id,
            "attribute": attr_code,
            "votes": votes,
            "weak_votes": 1,
            "completed_models": 3,
            "final_status": "EXPERT_REVIEW",
            "grade": "C",
            "loss_weight": 0.0,
            "deciding_quote": deciding_quote,
            "expert_required": True,
            "qlora_sft_v1_ready": False,
            "note": "3-AI 1/3 선정 -> 전문가 직접 검토 대상",
        }

    # Fewer than 3 models completed (e.g., Gemini pioneer only) -> Grade C provisional
    lw = 0.0
    if completed_models == 1 and votes.get("gemini") == "not_weak":
        g_basis = model_rows["gemini"]["basis"] if model_rows.get("gemini") else "not_covered"
        lw = 1.0 if g_basis == "reviewed_ok" else 0.5
    elif completed_models >= 1 and weak_votes >= 1:
        lw = 1.0

    return {
        "case_id": case_id,
        "attribute": attr_code,
        "votes": votes,
        "weak_votes": weak_votes,
        "completed_models": completed_models,
        "final_status": "PENDING_MULTI_AI",
        "grade": "C" if completed_models > 0 else "X",
        "loss_weight": lw,
        "deciding_quote": deciding_quote,
        "expert_required": bool(notes) or (attr_code in RARE_ATTRIBUTES and weak_votes > 0),
        "qlora_sft_v1_ready": False,
        "note": (
            f"다중 AI 대기({completed_models}/3 완료)"
            + (f" [{';'.join(notes)}]" if notes else "")
        ),
    }


def aggregate_all(
    models_root: Path = MODELS_DIR,
    gold_root: Path = GOLD_DIR,
) -> Dict[str, Any]:
    """Build 38x40=1,520 row consensus matrix and expert review queue."""
    registry = load_drive_sources()
    _, ordered_codes, attr_meta = load_taxonomy()

    matrix_rows: List[Dict[str, Any]] = []
    expert_queue: List[Dict[str, Any]] = []
    status_counter: Counter[str] = Counter()
    grade_counter: Counter[str] = Counter()
    model_completed_cases: Counter[str] = Counter()

    for case in registry["cases"]:
        qid = case["queue_id"]
        model_attrs: Dict[str, Dict[str, Dict[str, Any]]] = {}
        model_s5a: Dict[str, bool] = {}
        model_s5b: Dict[str, Dict[str, Dict[str, Any]]] = {}

        for m in ("gemini", "claude", "chatgpt"):
            cdir = models_root / m / "cases" / qid
            s3b = _load_optional(cdir / "s3b_attributes.verified.json")
            s5a = _load_optional(cdir / "s5a_verify.json")
            s5b = _load_optional(cdir / "s5b_audit.json")
            if s3b is not None:
                model_completed_cases[m] += 1
                model_attrs[m] = {a["attribute"]: a for a in s3b["attributes"]}
                model_s5a[m] = bool(s5a and s5a.get("s5a_deterministic", {}).get("passed"))
                if s5b is not None:
                    model_s5b[m] = {it["attribute"]: it for it in s5b.get("items", [])}
                else:
                    model_s5b[m] = {}
            else:
                model_attrs[m] = {}
                model_s5a[m] = False
                model_s5b[m] = {}

        expert_file = gold_root / "experts" / f"{qid}.json"
        expert_data = _load_optional(expert_file) or {}

        for code in ordered_codes:
            per_model_row = {m: model_attrs[m].get(code) for m in ("gemini", "claude", "chatgpt")}
            res = adjudicate_row(
                qid,
                code,
                per_model_row,
                model_s5a,
                model_s5b,
                expert_override=expert_data.get(code),
            )
            res["review_key"] = f"{qid}-{code}"
            res["event_id"] = case["event_id"]
            res["principle"] = attr_meta[code]["principle"]
            res["attribute_name"] = attr_meta[code]["name"]
            res["is_rare_attribute"] = code in RARE_ATTRIBUTES
            matrix_rows.append(res)
            status_counter[res["final_status"]] += 1
            grade_counter[res["grade"]] += 1

            # Populate expert queue for S5b flags, split 1-votes, insufficient, or rare positives
            s5b_flags = [
                f"{m}:{model_s5b[m][code]['support_level']}"
                for m in ("gemini", "claude", "chatgpt")
                if code in model_s5b[m] and model_s5b[m][code].get("route") != "pass"
            ]
            if (
                res["final_status"] in ("EXPERT_REVIEW", "MASKED_INSUFFICIENT")
                or s5b_flags
                or (res["is_rare_attribute"] and res["weak_votes"] > 0)
            ):
                priority = (
                    1
                    if s5b_flags
                    else (2 if res["final_status"] == "EXPERT_REVIEW" else (3 if res["is_rare_attribute"] else 4))
                )
                expert_queue.append({
                    "priority": priority,
                    "review_key": res["review_key"],
                    "case_id": qid,
                    "event_id": case["event_id"],
                    "attribute": code,
                    "attribute_name": res["attribute_name"],
                    "votes": res["votes"],
                    "final_status": res["final_status"],
                    "s5b_flags": s5b_flags,
                    "deciding_quote": res["deciding_quote"],
                })

    expert_queue.sort(key=lambda x: (x["priority"], x["case_id"], x["attribute"]))
    matrix_doc = {
        "schema_version": "1.0",
        "approved": False,
        "can_ship": False,
        "total_cases": len(registry["cases"]),
        "total_rows": len(matrix_rows),
        "model_completed_cases": dict(model_completed_cases),
        "status_counts": dict(status_counter),
        "grade_counts": dict(grade_counter),
        "rows": matrix_rows,
    }
    queue_doc = {
        "schema_version": "1.0",
        "total_queue_items": len(expert_queue),
        "items": expert_queue,
    }
    dump_json(gold_root / "consensus" / "three_ai_matrix.json", matrix_doc)
    dump_json(gold_root / "consensus" / "expert_queue.json", queue_doc)
    return matrix_doc


def main() -> int:
    parser = argparse.ArgumentParser(description="Aggregate 3-AI reviews into 1,520-row consensus matrix.")
    parser.parse_args()
    res = aggregate_all()
    print(
        f"Aggregated {res['total_rows']} rows | completed={res['model_completed_cases']} | "
        f"status={res['status_counts']} | grades={res['grade_counts']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
