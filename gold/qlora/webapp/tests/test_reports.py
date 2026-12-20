"""실제 보고서로 정답셋 전처리와 같은 문단이 나오는지 확인. OPIS_TEST_REPORTS 가 있을 때만 실행(원본 PDF는 저장소에 없음).

  OPIS_TEST_REPORTS=<sources_local 과 data/preprocessed 가 있는 폴더> pytest tests/test_reports.py
"""
import json
import os
from pathlib import Path

import pytest

from opis_web import pipeline as P

BASE = Path(os.environ.get("OPIS_TEST_REPORTS", "/없음"))
PDFS = sorted((BASE / "sources_local").glob("ROOT-*.pdf"))


@pytest.mark.skipif(not PDFS, reason="OPIS_TEST_REPORTS 없음")
@pytest.mark.parametrize("pdf", PDFS, ids=lambda p: p.stem)
def test_same_paragraphs_as_gold(pdf):
    cid = pdf.name[:8]
    gold = [json.loads(x) for x in open(BASE / f"data/preprocessed/{cid}/paragraphs.jsonl", encoding="utf-8")]
    got, meta = P.pdf_to_paragraphs(pdf, cid)
    key = lambda ps: [(p["header"], p["text"]) for p in ps]
    assert key(got) == key(gold), f"문단 {len(got)} / 정답 {len(gold)}, OCR {meta['ocr_pages']}"
