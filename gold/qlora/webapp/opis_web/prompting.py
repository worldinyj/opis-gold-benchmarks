"""속성별 발췌와 프롬프트. 모델을 학습할 때 쓴 방식과 같아야 하므로 프로필의 excerpt.mode 로 고른다.

estimate : 글자 수로 추정한 토큰 예산(Qwen·EXAONE 1단계 방식)
tokens   : 모델의 실제 토큰 수 예산(Gemma 조건. khnp gold_bench prompts.build_single 과 같은 규칙)
"""
from __future__ import annotations

from . import pipeline as P

ANSWER_RESERVE, MARGIN, FIT_MARGIN = 320, 8, 8


def attr_query(a):
    return f"{a['code']} {a['name']} {a['definition']}"


def render(p):
    return f"{p['header']} {p['text']}"


class Prompter:
    def __init__(self, profile, backend, case_id, paragraphs):
        self.ex, self.backend, self.case_id = profile["excerpt"], backend, case_id
        self.index = P.BM25Index(paragraphs)
        if self.ex["mode"] == "tokens":
            if backend.count is None:
                raise ValueError("이 모델 연결 방식은 tokens 발췌를 지원하지 않습니다")
            counts, _ = backend.count(texts=[render(p) for p in paragraphs])
            self.cost = {p["para_id"]: n + 2 for p, n in zip(paragraphs, counts, strict=True)}
        elif self.ex["mode"] != "estimate":
            raise ValueError(f"알 수 없는 발췌 방식: {self.ex['mode']}")

    def build(self, attr):
        """→ (messages, 발췌에 쓴 문단 ID)"""
        if self.ex["mode"] == "estimate":
            text, ids = self.index.excerpt(attr_query(attr), self.ex["budget"])
            return P.ta_messages(self.case_id, attr, text), ids
        ranked = [p for _, p in self.index.rank(attr_query(attr))]
        chat = lambda text: self.backend.count(chats=[P.ta_messages(self.case_id, attr, text)])[1][0]
        max_seq = self.ex["max_seq"]
        budget = min(self.ex["body_cap"], max_seq - chat("") - ANSWER_RESERVE - MARGIN)
        while True:
            used, sel = 0, []
            for p in ranked:
                if used + self.cost[p["para_id"]] > budget:
                    break
                sel.append(p)
                used += self.cost[p["para_id"]]
            text = "\n\n".join(render(p) for p in sel)
            total, cap = chat(text), max_seq - FIT_MARGIN
            if total <= cap or budget <= 200:
                return P.ta_messages(self.case_id, attr, text), [p["para_id"] for p in sel]
            budget -= max(32, total - cap + 8)
