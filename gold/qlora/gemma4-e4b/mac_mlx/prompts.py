#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""학습·추론이 같이 쓰는 프롬프트 조립(단일 속성 / 원칙 묶음), 정확한 Gemma 4 토큰 계산, 답 파싱.

발췌 규칙(학습=추론):
  - 문단 순위 = 골드 저장소와 같은 BM25(질의 "코드 이름 정의"), 문단 표기 = "{header} {text}", 구분 "\\n\\n".
  - 본문 예산 = min(body_cap, max_seq - 프롬프트 고정부 - 답변 예약) 토큰(실제 Gemma 4 토크나이저 기준).
  - 학습만: 정답 근거 문단은 반드시 넣되 **BM25 순위 자리 그대로** 둔다(골드 저장소 T-A 는 근거 문단을 맨 앞에 놓아
    '첫 문단 = 근거' 단서가 생기고 추론 때와 순서가 달라진다 → 여기서는 쓰지 않음).
"""
from __future__ import annotations

import json
import re
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import gold_source as G

# 골드 저장소 scripts/build_qlora_dataset.py _TA_SYSTEM 과 같은 문장(단일 속성)
SYSTEM_SINGLE = (
    "당신은 한국수력원자력(KHNP) 원자력안전문화 10원칙·40속성 기준으로 원전 사건조사보고서를 판정하는 전문가입니다.\n"
    "주어진 속성 정의 1개와 보고서 발췌만 사용하여 이 사건에서 해당 속성이 취약(vulnerable=true)했는지 판정하세요.\n"
    "- 보고서 본문에서 속성 정의에 반하는 행동·조건을 글자 그대로 인용할 수 있고 사건 원인과 연결될 때만 vulnerable=true로 답합니다.\n"
    "- 사건 발생 자체·결과·사후 개선조치만으로는 취약 근거로 삼지 않습니다.\n"
    "- 반드시 JSON 하나({\"vulnerable\": bool, \"rationale\": str, \"evidence\": [{\"span_id\": str, \"quote\": str}]})만 출력하세요."
)
SYSTEM_GROUP = (
    "당신은 한국수력원자력(KHNP) 원자력안전문화 10원칙·40속성 기준으로 원전 사건조사보고서를 판정하는 전문가입니다.\n"
    "주어진 한 원칙의 속성 정의 목록과 보고서 발췌만 사용하여 이 사건에서 각 속성이 취약(vulnerable=true)했는지 판정하세요.\n"
    "- 보고서 본문에서 속성 정의에 반하는 행동·조건을 글자 그대로 인용할 수 있고 사건 원인과 연결될 때만 vulnerable=true로 답합니다.\n"
    "- 사건 발생 자체·결과·사후 개선조치만으로는 취약 근거로 삼지 않습니다.\n"
    "- 반드시 JSON 하나({\"principle\": str, \"attributes\": [{\"attribute\": str, \"vulnerable\": bool, \"rationale\": str, "
    "\"evidence\": [{\"span_id\": str, \"quote\": str}]}]})만 출력하고, 나열된 속성을 같은 순서로 모두 답하세요."
)
ANSWER_RESERVE_SINGLE = 320     # 답변 예약 토큰(학습 정답 p95 근처; build 때 통계로 확인)
ANSWER_RESERVE_PER_ATTR = 300
MARGIN = 8
SEQ_FIT_MARGIN = 8  # 실제 예시 길이를 max_seq-8 이하로: MLX 토크나이저가 HF보다 조금 길어도 학습 때 잘리지 않게
GROUP_MAX_ATTRS = 3


# ---------------------------------------------------------------- 토큰
class TokenCounter:
    """HF tokenizer 로 채팅 템플릿을 실제로 렌더링해서 센다. MLX TokenizerWrapper 도 그대로 받는다."""

    def __init__(self, tokenizer):
        tok = tokenizer
        if not hasattr(tok, "apply_chat_template") or type(tok).__name__ == "TokenizerWrapper":
            tok = getattr(tokenizer, "_tokenizer", tokenizer)      # mlx_lm TokenizerWrapper → HF tokenizer
        self.tok = tok
        self._cache: Dict[str, int] = {}

    def text(self, s: str) -> int:
        n = self._cache.get(s)
        if n is None:
            n = len(self.tok.encode(s, add_special_tokens=False))
            if len(s) < 4000:
                self._cache[s] = n
        return n

    def chat(self, messages: List[dict], add_generation_prompt: bool = False) -> int:
        ids = self.tok.apply_chat_template(messages, tokenize=True, add_generation_prompt=add_generation_prompt)
        if isinstance(ids, dict) or hasattr(ids, "keys"):
            ids = ids["input_ids"]
        return len(ids)


def load_hf_tokenizer(path_or_repo: str):
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(path_or_repo)


# ---------------------------------------------------------------- 메시지
def para_render(p: dict) -> str:
    return f"{p['header']} {p['text']}"


def user_single(case_id: str, attr: dict, excerpt: str) -> str:
    code = attr["code"]
    return (f"[사건] {case_id}\n"
            f"[평가 속성] {code} ({attr['name']}): {attr['definition']}\n\n"
            f"[보고서 발췌]\n{excerpt}\n\n"
            f"[과제] 위 발췌만을 근거로 {code} 속성의 취약 여부를 JSON으로 판정하세요.")


def user_group(case_id: str, principle: str, pdef: str, attrs: List[dict], excerpt: str) -> str:
    lines = "\n".join(f"- {a['code']} ({a['name']}): {a['definition']}" for a in attrs)
    codes = ", ".join(a["code"] for a in attrs)
    return (f"[사건] {case_id}\n"
            f"[평가 원칙] {principle}: {pdef}\n"
            f"[평가 속성]\n{lines}\n\n"
            f"[보고서 발췌]\n{excerpt}\n\n"
            f"[과제] 위 발췌만을 근거로 {codes} 각 속성의 취약 여부를 JSON으로 판정하세요.")


def _cut(text: str, limit: int) -> str:
    """limit 자 이내로 자른다(공백 경계 우선). 원문의 앞부분이므로 인용이면 여전히 원문의 부분 문자열."""
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    k = cut.rfind(" ")
    if k >= limit // 2:
        cut = cut[:k]
    return cut.rstrip()


def shorten_target(t: dict, rat_chars: int = 80, quote_chars: int = 80, max_ev: int = 2) -> dict:
    """v2 짧은 답: 판정 + 한 문장 사유 + 근거 최대 2개(인용은 원문 앞부분). 비취약은 사유·근거 없음(판정 토큰 비중을 키움)."""
    if not t["vulnerable"]:
        return {**t, "rationale": "", "evidence": []}
    first = re.split(r"(?<=[.다])\s+", (t.get("rationale") or "").strip())[0]
    ev = [{"span_id": e["span_id"], "quote": _cut(e["quote"], quote_chars)} for e in (t.get("evidence") or [])[:max_ev]]
    return {**t, "rationale": _cut(first, rat_chars), "evidence": ev}


def answer_single(vulnerable: bool, rationale: str, evidence: List[dict]) -> str:
    return json.dumps({"vulnerable": bool(vulnerable), "rationale": rationale,
                       "evidence": [{"span_id": e["span_id"], "quote": e["quote"]} for e in evidence]}, ensure_ascii=False)


def answer_group(principle: str, items: List[dict]) -> str:
    return json.dumps({"principle": principle, "attributes": [
        {"attribute": it["attribute"], "vulnerable": bool(it["vulnerable"]), "rationale": it["rationale"],
         "evidence": [{"span_id": e["span_id"], "quote": e["quote"]} for e in it["evidence"]]} for it in items]},
        ensure_ascii=False)


# ---------------------------------------------------------------- 묶음 규칙(기존 키트 common.group_chunks 와 같은 균등 분할)
def group_chunks(codes: Sequence[str], max_attrs: int = GROUP_MAX_ATTRS) -> List[List[str]]:
    codes = list(codes)
    n = len(codes)
    k = -(-n // max_attrs)
    base, extra = divmod(n, k)
    out, i = [], 0
    for j in range(k):
        m = base + (1 if j < extra else 0)
        out.append(codes[i:i + m])
        i += m
    return out


# ---------------------------------------------------------------- 발췌 선택
def rank_single(query: str, paras: List[dict]) -> List[dict]:
    return [p for _s, p in G.rank_paragraphs_bm25(query, paras)]


def rank_multi(queries: List[str], paras: List[dict]) -> List[dict]:
    """속성별 BM25 순위를 순위별로 번갈아 합집합."""
    ranks = [rank_single(q, paras) for q in queries]
    out, seen = [], set()
    for i in range(max((len(r) for r in ranks), default=0)):
        for r in ranks:
            if i < len(r) and r[i]["para_id"] not in seen:
                seen.add(r[i]["para_id"])
                out.append(r[i])
    return out


EXCERPT_FILL = "stop"   # 추론 전용 선택 옵션(infer_gold.py --excerpt-fill). "stop" = 기존 규칙(첫 초과에서 멈춤)


def select_excerpt(ranked: List[dict], budget: int, tc: TokenCounter, required: Sequence[str] = (),
                   fill: Optional[str] = None) -> Tuple[str, List[str], bool]:
    """(본문, 선택 para_id, 필수문단 모두 포함?) — 순서는 순위 그대로.
    fill="greedy"(선택): 안 들어가는 문단은 건너뛰고 뒤의 작은 문단으로 예산을 채운다."""
    fill = fill or EXCERPT_FILL
    cost = {p["para_id"]: tc.text(para_render(p)) + 2 for p in ranked}
    req = [pid for pid in dict.fromkeys(required) if pid in cost]
    used = sum(cost[p] for p in req)
    chosen = set(req)
    ok = used <= budget and len(req) == len(set(required))
    for p in ranked:
        pid = p["para_id"]
        if pid in chosen:
            continue
        if used + cost[pid] > budget:
            if fill == "greedy":
                continue
            break                   # 골드 저장소 규칙과 같이 첫 초과에서 멈춤
        chosen.add(pid)
        used += cost[pid]
    sel = [p for p in ranked if p["para_id"] in chosen]
    return "\n\n".join(para_render(p) for p in sel), [p["para_id"] for p in sel], ok


def attr_query(attr: dict) -> str:
    return f"{attr['code']} {attr['name']} {attr['definition']}"


def build_single(case_id: str, attr: dict, paras: List[dict], tc: TokenCounter, *, max_seq: int, body_cap: int,
                 required: Sequence[str] = (), answer: Optional[str] = None, fill: Optional[str] = None) -> Tuple[List[dict], dict]:
    """메시지와 정보 반환. answer 가 있으면 학습 예시(마지막 assistant), 없으면 추론 프롬프트."""
    ranked = rank_single(attr_query(attr), paras)
    fixed = tc.chat([{"role": "system", "content": SYSTEM_SINGLE}, {"role": "user", "content": user_single(case_id, attr, "")}],
                    add_generation_prompt=True)
    budget = min(body_cap, max_seq - fixed - ANSWER_RESERVE_SINGLE - MARGIN)
    return _fit(lambda ex: [{"role": "system", "content": SYSTEM_SINGLE}, {"role": "user", "content": user_single(case_id, attr, ex)}],
                ranked, budget, tc, max_seq, required, answer, fill)


def build_group(case_id: str, principle: str, pdef: str, attrs: List[dict], paras: List[dict], tc: TokenCounter, *,
                max_seq: int, body_cap: int, required: Sequence[str] = (), answer: Optional[str] = None):
    ranked = rank_multi([attr_query(a) for a in attrs], paras)
    mk = lambda ex: [{"role": "system", "content": SYSTEM_GROUP}, {"role": "user", "content": user_group(case_id, principle, pdef, attrs, ex)}]
    fixed = tc.chat(mk(""), add_generation_prompt=True)
    budget = min(body_cap, max_seq - fixed - ANSWER_RESERVE_PER_ATTR * len(attrs) - MARGIN)
    return _fit(mk, ranked, budget, tc, max_seq, required, answer)


def _fit(mk: Callable[[str], List[dict]], ranked, budget, tc, max_seq, required, answer, fill: Optional[str] = None):
    info = {"budget": budget}
    while True:
        ex, pids, ok = select_excerpt(ranked, max(budget, 0), tc, required, fill)
        msgs = mk(ex)
        if answer is not None:
            msgs = msgs + [{"role": "assistant", "content": answer}]
            total = tc.chat(msgs)
            prompt = tc.chat(msgs[:-1], add_generation_prompt=True)
        else:
            total = prompt = tc.chat(msgs, add_generation_prompt=True)
        cap = max_seq - SEQ_FIT_MARGIN
        if total <= cap or budget <= 200:
            break
        budget -= max(32, total - cap + 8)    # 답이 예약보다 긴 드문 경우: 본문을 줄여 다시
    cap = max_seq - SEQ_FIT_MARGIN
    info.update({"para_ids": pids, "required_ok": ok, "tokens": total, "prompt_tokens": prompt,
                 "answer_tokens": total - prompt, "body_budget_final": budget, "fits": total <= cap, "cap": cap})
    return msgs, info


# ---------------------------------------------------------------- 답 파싱
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.M)


def parse_json_obj(text: str) -> Optional[dict]:
    t = _FENCE.sub("", (text or "").strip())
    t = re.sub(r"<\|channel\>.*?<channel\|>", "", t, flags=re.S)   # 생각 채널이 섞여 나오면 제거
    s = t.find("{")
    while s != -1:
        depth, instr, esc = 0, False, False
        for i in range(s, len(t)):
            ch = t[i]
            if instr:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    instr = False
            elif ch == '"':
                instr = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        obj = json.loads(t[s:i + 1])
                        if isinstance(obj, dict):
                            return obj
                    except Exception:
                        pass
                    break
        s = t.find("{", s + 1)
    return None


def _as_bool(v) -> Optional[bool]:
    if isinstance(v, bool):
        return v
    if isinstance(v, str) and v.strip().lower() in ("true", "false"):
        return v.strip().lower() == "true"
    return None


def norm_attr_item(code: str, obj: Optional[dict]) -> dict:
    if not obj or _as_bool(obj.get("vulnerable")) is None:
        return {"attribute": code, "vulnerable": False, "rationale": "", "evidence": [], "parse_ok": False}
    ev = []
    for e in obj.get("evidence") or []:
        if isinstance(e, dict) and (e.get("span_id") or e.get("para_id")):
            ev.append({"span_id": str(e.get("span_id") or e.get("para_id")), "quote": str(e.get("quote") or "")})
    return {"attribute": code, "vulnerable": _as_bool(obj["vulnerable"]), "rationale": str(obj.get("rationale") or ""),
            "evidence": ev, "parse_ok": True}


def parse_single(code: str, text: str) -> dict:
    return norm_attr_item(code, parse_json_obj(text))


def parse_group(codes: List[str], text: str) -> List[dict]:
    obj = parse_json_obj(text)
    items = {}
    if obj and isinstance(obj.get("attributes"), list):
        for it in obj["attributes"]:
            if isinstance(it, dict) and it.get("attribute") in codes and it["attribute"] not in items:
                items[it["attribute"]] = it
    return [norm_attr_item(c, items.get(c)) for c in codes]
