#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""opis-gold-benchmarks 골드 읽기 (커밋 고정·확정 라벨·전문가(A) 덮어쓰기 훅·BM25).

읽는 파일(골드 저장소 기준 상대경로) — 이것만 있으면 된다(gold_snapshot/ 에 같은 구조로 복사됨):
  index/splits.json                         test 8 + fold_0..3 (그대로 사용)
  gold/consensus/three_ai_matrix.json       1,520행 상태·등급·가중치
  gold/qlora/gemini_t_a.jsonl               T-A 정답 문장(근거·사유) — Gemini 가 합의와 일치한 행
  models/{claude,chatgpt}/cases/*/s3b_attributes.verified.json   T-A 에 없는 확정 행의 사유·근거 보충(합의와 같은 판정만)
  data/preprocessed/ROOT-XXX/paragraphs.jsonl, meta.json         문단(para_id)
  standards/taxonomy.json                    10원칙·40속성
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
PIN_FILE = HERE / "gold_pin.json"
SNAPSHOT_DIR = HERE / "gold_snapshot"
DEFAULT_OVERRIDES = HERE / "expert_overrides.jsonl"
BOX_REPO = Path("/workspace/opis-gold-benchmarks-readonly")

SNAPSHOT_FILES = [
    "index/splits.json",
    "gold/consensus/three_ai_matrix.json",
    "gold/qlora/gemini_t_a.jsonl",
    "standards/taxonomy.json",
]
SNAPSHOT_GLOBS = [
    "data/preprocessed/ROOT-*/paragraphs.jsonl",
    "data/preprocessed/ROOT-*/meta.json",
    "models/claude/cases/ROOT-*/s3b_attributes.verified.json",
    "models/chatgpt/cases/ROOT-*/s3b_attributes.verified.json",
    "models/gemini/cases/ROOT-*/s3b_attributes.verified.json",
]
FOLDS = ["fold_0", "fold_1", "fold_2", "fold_3"]
CONFIRMED = {"CONFIRMED_WEAK": True, "CONFIRMED_NOT_WEAK": False}
USABLE_GRADES = {"A", "B"}


# ---------------------------------------------------------------- 공통
def keep_in_subset(case_id: str, attribute: str, is_weak: bool, neg_keep: float = 1.0, seed: str = "ckscore") -> bool:
    """체크포인트 점수화용 부분집합: 취약 항목은 전부, 비취약은 neg_keep 비율만(사건·속성 해시로 고정)."""
    if is_weak or neg_keep >= 1.0:
        return True
    import hashlib
    h = hashlib.sha256(f"{seed}|{case_id}|{attribute}".encode()).hexdigest()
    return int(h[:12], 16) / float(1 << 48) < neg_keep


def read_json(p: Path) -> Any:
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def read_jsonl(p: Path) -> List[dict]:
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def write_jsonl(p: Path, rows) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def norm_match(text: str) -> str:
    """골드 저장소 common.normalize_for_match 와 같음: NFC + 모든 공백 제거."""
    return re.sub(r"\s+", "", unicodedata.normalize("NFC", text or ""))


# ---------------------------------------------------------------- BM25 (골드 저장소 scripts/build_qlora_dataset.py @619ed32e 에서 그대로 복사)
def tokenize_korean(text: str) -> List[str]:
    words = re.findall(r"[가-힣a-zA-Z0-9]+", text.lower())
    tokens: List[str] = []
    for w in words:
        tokens.append(w)
        if len(w) >= 2 and any("\uac00" <= ch <= "\ud7a3" for ch in w):
            for i in range(len(w) - 1):
                tokens.append(w[i: i + 2])
    return tokens


def rank_paragraphs_bm25(query: str, paragraphs: List[Dict[str, Any]]) -> List[Tuple[float, Dict[str, Any]]]:
    if not paragraphs:
        return []
    q_tokens = tokenize_korean(query)
    docs_tokens = [tokenize_korean(p["text"]) for p in paragraphs]
    n_docs = len(paragraphs)
    avgdl = sum(len(dt) for dt in docs_tokens) / max(1, n_docs)
    df: Counter = Counter()
    for dt in docs_tokens:
        for tok in set(dt):
            df[tok] += 1
    k1, b = 1.5, 0.75
    scored: List[Tuple[float, Dict[str, Any]]] = []
    for p, dt in zip(paragraphs, docs_tokens):
        tf = Counter(dt)
        dl = len(dt)
        score = 0.0
        for q in q_tokens:
            if q not in tf:
                continue
            idf = math.log(1.0 + (n_docs - df[q] + 0.5) / (df[q] + 0.5))
            freq = tf[q]
            denom = freq + k1 * (1.0 - b + b * (dl / max(1.0, avgdl)))
            score += idf * ((freq * (k1 + 1.0)) / max(1e-9, denom))
        scored.append((score, p))
    scored.sort(key=lambda item: (-item[0], item[1]["pdf_page"], item[1]["para_id"]))
    return scored


# ---------------------------------------------------------------- 저장소 위치·커밋 고정
def load_pin() -> dict:
    return read_json(PIN_FILE) if PIN_FILE.exists() else {}


def git_head(repo: Path) -> Optional[str]:
    if not (repo / ".git").exists():
        return None
    try:
        return subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        return None


def resolve_repo(arg: Optional[str] = None) -> Path:
    for cand in [arg, os.environ.get("GOLD_REPO"), str(SNAPSHOT_DIR), str(BOX_REPO)]:
        if cand and (Path(cand) / "index" / "splits.json").exists():
            return Path(cand)
    raise SystemExit("골드 저장소를 찾지 못했습니다. --repo 또는 GOLD_REPO 를 지정하거나 python gold_sync.py snapshot 을 먼저 실행하세요.")


def repo_commit(repo: Path) -> Optional[str]:
    h = git_head(repo)
    if h:
        return h
    f = repo / "COMMIT"
    return f.read_text().strip() if f.exists() else None


def check_pin(repo: Path, allow_unpinned: bool = False) -> str:
    pin = load_pin().get("commit")
    have = repo_commit(repo)
    if pin and have and have != pin:
        msg = f"골드 커밋 불일치: 고정={pin[:10]} 실제={have[:10]} ({repo}). python gold_sync.py pin --commit <sha> 로 고정을 바꾸거나 --allow-unpinned"
        if not allow_unpinned:
            raise SystemExit(msg)
        print("[경고] " + msg)
    return have or "unknown"


# ---------------------------------------------------------------- 분류 체계
@dataclass
class Taxonomy:
    codes: List[str]
    by_code: Dict[str, dict]
    principles: List[str]
    principle_def: Dict[str, str]

    def principle_of(self, code: str) -> str:
        return self.by_code[code]["principle"]

    def attrs_of(self, p: str) -> List[str]:
        return [c for c in self.codes if self.by_code[c]["principle"] == p]


def load_taxonomy(repo: Path) -> Taxonomy:
    data = read_json(repo / "standards" / "taxonomy.json")
    codes, by, pr, pdef = [], {}, [], {}
    for p in data["principles"]:
        pr.append(p["code"])
        pdef[p["code"]] = p["definition"]
        for a in p["attributes"]:
            codes.append(a["code"])
            by[a["code"]] = {"code": a["code"], "name": a["name"], "definition": a["definition"], "principle": p["code"]}
    return Taxonomy(codes, by, pr, pdef)


# ---------------------------------------------------------------- 분할
def load_splits(repo: Path) -> Dict[str, List[str]]:
    s = read_json(repo / "index" / "splits.json")
    out = {"test": list(s["test"])}
    folds = s["folds"]
    for f in FOLDS:
        out[f] = list(folds[f] if isinstance(folds, dict) else s[f])
    c2s = s.get("case_to_split") or {}
    for name, cases in out.items():   # case_to_split 와 교차 확인
        for c in cases:
            if c2s and c2s.get(c) != name:
                raise SystemExit(f"splits.json 불일치: {c} {name} vs {c2s.get(c)}")
    if len(set(c for v in out.values() for c in v)) != sum(len(v) for v in out.values()):
        raise SystemExit("splits.json: 사건이 두 분할에 중복")
    out["cv_pool"] = [c for f in FOLDS for c in out[f]]
    return out


def split_cases(splits: Dict[str, List[str]], split: str) -> Tuple[List[str], List[str]]:
    """(train_cases, valid_cases). foldN: 나머지 3 fold 로 학습, foldN 으로 검증. all30: cv 30건 전부 학습(검증은 예시 단위 홀드아웃)."""
    if split in FOLDS:
        return [c for f in FOLDS if f != split for c in splits[f]], list(splits[split])
    if split == "all30":
        return list(splits["cv_pool"]), []
    raise SystemExit(f"알 수 없는 split: {split} (fold_0..fold_3 | all30)")


# ---------------------------------------------------------------- 문단
class Paragraphs:
    def __init__(self, repo: Path):
        self.repo = repo
        self._cache: Dict[str, List[dict]] = {}

    def of(self, case_id: str) -> List[dict]:
        if case_id not in self._cache:
            self._cache[case_id] = read_jsonl(self.repo / "data" / "preprocessed" / case_id / "paragraphs.jsonl")
        return self._cache[case_id]

    def by_id(self, case_id: str) -> Dict[str, dict]:
        return {p["para_id"]: p for p in self.of(case_id)}

    def quote_ok(self, case_id: str, span_id: str, quote: str) -> Tuple[bool, bool]:
        """(span_id 가 이 사건 문단인가, 인용이 그 문단 안에 글자 그대로 있는가)."""
        p = self.by_id(case_id).get(span_id)
        if p is None:
            return False, False
        q = norm_match(quote)
        return True, bool(q) and q in norm_match(p["text"])

    def quote_anywhere(self, case_id: str, quote: str) -> bool:
        q = norm_match(quote)
        return bool(q) and any(q in norm_match(p["text"]) for p in self.of(case_id))


# ---------------------------------------------------------------- 라벨
@dataclass
class Label:
    case_id: str
    attribute: str
    principle: str
    status: str            # CONFIRMED_WEAK | CONFIRMED_NOT_WEAK | EXPERT_REVIEW | MASKED_INSUFFICIENT | PENDING_MULTI_AI
    grade: str             # A | B | C | X
    loss_weight: float
    votes: Dict[str, str] = field(default_factory=dict)
    source: str = "consensus"          # consensus | expert_override
    override: Optional[dict] = None

    @property
    def usable(self) -> bool:
        return self.status in CONFIRMED and self.grade in USABLE_GRADES and self.loss_weight > 0

    @property
    def vulnerable(self) -> Optional[bool]:
        return CONFIRMED.get(self.status)


def load_overrides(path: Optional[Path]) -> Dict[Tuple[str, str], dict]:
    """전문가(A) 기록 훅. 한 줄 = {"case_id","attribute","decision":"weak|not_weak|insufficient",
    "rationale"(선택),"evidence":[{"para_id","quote"}](선택),"loss_weight"(선택,기본 1.0),"reviewer","date"}"""
    out: Dict[Tuple[str, str], dict] = {}
    if path and Path(path).exists():
        for r in read_jsonl(Path(path)):
            if r.get("decision") not in ("weak", "not_weak", "insufficient"):
                raise SystemExit(f"전문가 기록 decision 값 오류: {r}")
            out[(r["case_id"], r["attribute"])] = r
    return out


def load_labels(repo: Path, overrides_path: Optional[Path] = DEFAULT_OVERRIDES) -> Dict[Tuple[str, str], Label]:
    m = read_json(repo / "gold" / "consensus" / "three_ai_matrix.json")
    labels: Dict[Tuple[str, str], Label] = {}
    for r in m["rows"]:
        labels[(r["case_id"], r["attribute"])] = Label(
            r["case_id"], r["attribute"], r["principle"], r["final_status"], r["grade"], float(r["loss_weight"]),
            dict(r.get("votes") or {}), "consensus")
    for key, o in load_overrides(overrides_path).items():
        lab = labels.get(key)
        if lab is None:
            raise SystemExit(f"전문가 기록의 (사건, 속성)이 매트릭스에 없음: {key}")
        st = {"weak": "CONFIRMED_WEAK", "not_weak": "CONFIRMED_NOT_WEAK", "insufficient": "MASKED_INSUFFICIENT"}[o["decision"]]
        w = float(o.get("loss_weight", 1.0)) if o["decision"] != "insufficient" else 0.0
        labels[key] = Label(lab.case_id, lab.attribute, lab.principle, st, "A" if o["decision"] != "insufficient" else "X", w,
                            lab.votes, "expert_override", o)
    return labels


# ---------------------------------------------------------------- 정답 문장(사유·근거)
def load_ta(repo: Path) -> Dict[Tuple[str, str], dict]:
    return {(r["case_id"], r["attribute"]): r for r in read_jsonl(repo / "gold" / "qlora" / "gemini_t_a.jsonl")}


def load_model_rows(repo: Path, model: str, case_id: str) -> Dict[str, dict]:
    p = repo / "models" / model / "cases" / case_id / "s3b_attributes.verified.json"
    if not p.exists():
        return {}
    return {a["attribute"]: a for a in read_json(p).get("attributes", [])}


def evidence_para_ids(repo: Path, case_id: str, attribute: str) -> List[str]:
    """평가용: 3개 모델 중 'weak' 로 답한 모델들의 근거 para_id 합집합."""
    out: List[str] = []
    for m in ("gemini", "claude", "chatgpt"):
        r = load_model_rows(repo, m, case_id).get(attribute)
        if r and r.get("decision") == "weak":
            for ev in r.get("evidence") or []:
                if ev.get("para_id") and ev["para_id"] not in out:
                    out.append(ev["para_id"])
    return out
