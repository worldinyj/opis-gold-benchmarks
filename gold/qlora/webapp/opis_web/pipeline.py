"""보고서 PDF → 문단 → 속성별 발췌 → 프롬프트.

문단 분리·BM25 발췌는 정답셋 저장소(opis-gold-benchmarks @1921921a)의
scripts/s0_preprocess.py, scripts/build_qlora_dataset.py를 옮겨 온 것이다(학습 데이터와 같은 형식을 만들기 위해).
다른 점: 정답 근거 선배치 없음(운영 조건 = BM25만). 글자가 거의 없는 쪽은 정답셋과 같은 설정으로 OCR 한다.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
# 정답셋은 poppler pdftotext로 만들었다. Git에 딸린 xpdf 4.00판은 줄바꿈·문단이 달라진다 → poppler 경로를 지정할 것.
PDFTOTEXT = os.environ.get("PDFTOTEXT", "pdftotext")
_DIR = os.path.dirname(PDFTOTEXT)
PDFINFO = os.environ.get("PDFINFO", os.path.join(_DIR, "pdfinfo"))
PDFTOPPM = os.environ.get("PDFTOPPM", os.path.join(_DIR, "pdftoppm"))
TESSERACT = os.environ.get("TESSERACT", "tesseract")

TA_SYSTEM = (
    "당신은 한국수력원자력(KHNP) 원자력안전문화 10원칙·40속성 기준으로 원전 사건조사보고서를 판정하는 전문가입니다.\n"
    "주어진 속성 정의 1개와 보고서 발췌만 사용하여 이 사건에서 해당 속성이 취약(vulnerable=true)했는지 판정하세요.\n"
    "- 보고서 본문에서 속성 정의에 반하는 행동·조건을 글자 그대로 인용할 수 있고 사건 원인과 연결될 때만 vulnerable=true로 답합니다.\n"
    "- 사건 발생 자체·결과·사후 개선조치만으로는 취약 근거로 삼지 않습니다.\n"
    "- 반드시 JSON 하나({\"vulnerable\": bool, \"rationale\": str, \"evidence\": [{\"span_id\": str, \"quote\": str}]})만 출력하세요."
)
EXCERPT_MIN_TOKENS = 1536

_PRINT_PAGE_FOOTER_RE = re.compile(r"^[-–—\s]*([0-9]{1,3})[-–—\s]*$")
_ROMAN_FOOTER_RE = re.compile(r"^[-–—\s]*([ivxIVX]{1,6})[-–—\s]*$")
_SECTION_HEADING_RE = re.compile(
    r"^(?:"
    r"([1-9][0-9]?(?:\.[0-9]+){0,4})\s+[^\d\s].{1,80}"
    r"|(사건\s*요약|결\s*론|붙\s*임\s*[0-9]+(?:\s*[:.\-]\s*.*)?)"
    r")$"
)


# ---------------------------------------------------------------- 공통
def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def norm_match(s: str) -> str:
    return re.sub(r"\s+", "", nfc(s))


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    h = sum(1 for ch in text if "가" <= ch <= "힣")
    return max(1, int(round(h / 1.5 + (len(text) - h) / 3.5)))


def hangul_ratio(text: str) -> float:
    s = re.sub(r"\s+", "", text)
    return sum(1 for ch in s if "가" <= ch <= "힣") / len(s) if s else 0.0


def load_taxonomy():
    """→ [{code, name, definition, principle, principle_name}] 40개 (택소노미 순서)."""
    t = json.loads((HERE / "taxonomy.json").read_text(encoding="utf-8"))
    out = []
    for p in t["principles"]:
        for a in p["attributes"]:
            out.append({**a, "principle": p["code"], "principle_name": p.get("english", p["code"])})
    return out


# ---------------------------------------------------------------- PDF → 문단
class PdfProblem(Exception):
    """사용자에게 그대로 보여 줄 수 있는 PDF 문제."""


def _tool(cmd, timeout):
    try:
        return subprocess.run(cmd, capture_output=True, check=False, timeout=timeout, stdin=subprocess.DEVNULL)
    except FileNotFoundError:
        raise PdfProblem(f"서버에 {Path(cmd[0]).name} 프로그램이 없습니다. 관리자에게 알려 주세요.") from None
    except subprocess.TimeoutExpired:
        raise PdfProblem("PDF 처리 시간이 너무 오래 걸려 멈췄습니다. 파일이 손상되지 않았는지 확인하세요.") from None


def pdf_page_count(pdf: Path, timeout=60) -> int:
    res = _tool([PDFINFO, str(pdf)], timeout)
    m = re.search(rb"^Pages:\s+(\d+)", res.stdout, re.M)
    if res.returncode or not m:
        if b"password" in res.stderr.lower():
            raise PdfProblem("암호가 걸린 PDF입니다. 암호를 푼 파일을 올려 주세요.")
        raise PdfProblem("PDF를 열 수 없습니다. 파일이 손상되었을 수 있습니다.")
    return int(m.group(1))


def extract_page(pdf: Path, page: int, timeout=60) -> str:
    res = _tool([PDFTOTEXT, "-f", str(page), "-l", str(page), "-enc", "UTF-8", str(pdf), "-"], timeout)
    return nfc(res.stdout.decode("utf-8", errors="replace")) if res.returncode == 0 else ""


def ocr_available() -> bool:
    return bool(shutil.which(PDFTOPPM) and shutil.which(TESSERACT))


def ocr_page(pdf: Path, page: int, timeout=120) -> str:
    """정답셋 S0 와 같은 설정(250dpi, kor+eng, psm 6)."""
    with tempfile.TemporaryDirectory() as td:
        if _tool([PDFTOPPM, "-png", "-r", "250", "-f", str(page), "-l", str(page), str(pdf), f"{td}/p"], timeout).returncode:
            return ""
        img = sorted(Path(td).glob("p*.png"))
        if not img:
            return ""
        res = _tool([TESSERACT, str(img[0]), "stdout", "-l", "kor+eng", "--psm", "6"], timeout)
        return nfc(res.stdout.decode("utf-8", errors="replace")) if res.returncode == 0 else ""


def needs_ocr(text: str) -> bool:
    return len(re.sub(r"\s+", "", text)) < 60 or hangul_ratio(text) < 0.15


def _detect_print_page(lines):
    for raw in reversed(lines[-3:] + lines[:2]):
        m = _PRINT_PAGE_FOOTER_RE.match(raw.strip())
        if m and 1 <= int(m.group(1)) <= 300:
            return int(m.group(1))
    return None


def _infer_print_pages(pages):
    detected, offsets = [], []
    for i, text in enumerate(pages, 1):
        pno = _detect_print_page([ln for ln in text.splitlines() if ln.strip()])
        detected.append(pno)
        if pno is not None:
            offsets.append(i - pno)
    counts = Counter(o for o in offsets if -2 <= o <= 20)
    dom = counts.most_common(1)[0][0] if counts else None
    out = []
    for i, pno in enumerate(detected, 1):
        if pno is not None:
            out.append(pno)
        elif dom is not None and i - dom >= 1:
            out.append(i - dom)
        else:
            out.append(None)
    return out


def _split_paragraphs(page_text, current_section):
    lines = page_text.replace("\f", "").splitlines()
    while lines and (_PRINT_PAGE_FOOTER_RE.match(lines[-1].strip()) or _ROMAN_FOOTER_RE.match(lines[-1].strip())):
        lines.pop()
    while lines and not lines[-1].strip():
        lines.pop()
    blocks, buf, sec = [], [], current_section

    def flush():
        nonlocal buf
        joined = "\n".join(buf).strip()
        buf = []
        if not joined:
            return
        joined = re.sub(r"[ \t]+", " ", joined)
        if len(joined) <= 750:
            blocks.append((sec, joined))
            return
        curr = ""
        for sent in re.split(r"(?<=[.다요\?\!])\s+", joined):
            if curr and len(curr) + 1 + len(sent) > 700:
                blocks.append((sec, curr.strip()))
                curr = sent
            else:
                curr = (curr + " " + sent).strip() if curr else sent
        if curr.strip():
            blocks.append((sec, curr.strip()))

    for line in lines:
        s = line.strip()
        if not s:
            flush()
            continue
        if len(s) <= 90 and _SECTION_HEADING_RE.match(s):
            flush()
            m = re.match(r"^([1-9][0-9]?(?:\.[0-9]+){0,4})\s+", s)
            if m:
                sec = m.group(1)
            elif "사건" in s and "요약" in s:
                sec = "사건요약"
            elif "결론" in s or "결 론" in s:
                sec = "결론"
            elif "붙임" in s or "붙 임" in s:
                sec = re.sub(r"\s+", " ", s[:24])
        buf.append(s)
    flush()
    merged = []
    for b_sec, b_txt in blocks:
        if merged and len(b_txt) < 25 and merged[-1][0] == b_sec and len(merged[-1][1]) < 650:
            merged[-1] = (b_sec, merged[-1][1] + "\n" + b_txt)
        else:
            merged.append((b_sec, b_txt))
    return merged, sec


def pdf_to_paragraphs(pdf: Path, case_id: str, *, ocr=True, max_pages=300, timeout=120, on_page=None):
    """→ (paragraphs, meta). 문단 헤더 형식은 학습 데이터와 같다."""
    n = pdf_page_count(pdf, timeout)
    if n > max_pages:
        raise PdfProblem(f"{n}쪽입니다. {max_pages}쪽까지만 처리할 수 있습니다.")
    can_ocr = ocr and ocr_available()
    pages, ocr_pages = [], []
    for i in range(1, n + 1):
        txt = extract_page(pdf, i, timeout)
        if can_ocr and needs_ocr(txt):
            alt = ocr_page(pdf, i, timeout)
            if len(re.sub(r"\s+", "", alt)) > len(re.sub(r"\s+", "", txt)) or hangul_ratio(alt) > hangul_ratio(txt):
                txt = alt
                ocr_pages.append(i)
        pages.append(txt)
        if on_page:
            on_page(i, n)
    print_pages = _infer_print_pages(pages)
    paras, sec = [], "표지/개요"
    low_text_pages = []
    for pno in range(1, n + 1):
        txt = pages[pno - 1]
        if needs_ocr(txt):
            low_text_pages.append(pno)
        if pno == 1 and "요약" not in txt[:120]:
            sec = "표지"
        blocks, sec = _split_paragraphs(txt, sec)
        for seq, (b_sec, b_txt) in enumerate(blocks, 1):
            pid = f"{case_id}-p{pno:03d}-{seq:02d}"
            pr = print_pages[pno - 1]
            pr_s = f"인쇄 {pr}쪽" if pr is not None else "인쇄 없음"
            paras.append(
                {
                    "para_id": pid,
                    "pdf_page": pno,
                    "print_page": pr,
                    "section": b_sec,
                    "header": f"[{pid}] (PDF {pno}쪽 · {pr_s} · §{b_sec})",
                    "text": b_txt,
                    "method": "ocr" if pno in ocr_pages else "pdftotext",
                }
            )
    full = "\n".join(p["text"] for p in paras)
    meta = {
        "pages": n,
        "paragraphs": len(paras),
        "hangul_ratio": round(hangul_ratio(full), 3),
        "token_estimate": sum(estimate_tokens(p["text"]) for p in paras),
        "low_text_pages": low_text_pages,  # OCR 뒤에도 글자가 거의 없는 쪽(그림 등)
        "ocr_pages": ocr_pages,
    }
    return paras, meta


# ---------------------------------------------------------------- BM25 발췌
def tokenize_korean(text):
    toks = []
    for w in re.findall(r"[가-힣a-zA-Z0-9]+", text.lower()):
        toks.append(w)
        if len(w) >= 2 and any("가" <= ch <= "힣" for ch in w):
            toks.extend(w[i : i + 2] for i in range(len(w) - 1))
    return toks


class BM25Index:
    def __init__(self, paragraphs):
        self.paras = paragraphs
        self.docs = [Counter(tokenize_korean(p["text"])) for p in paragraphs]
        self.lens = [sum(d.values()) for d in self.docs]
        self.avgdl = sum(self.lens) / max(1, len(self.docs))
        self.df = Counter()
        for d in self.docs:
            self.df.update(d.keys())

    def rank(self, query):
        n, k1, b = len(self.paras), 1.5, 0.75
        q = tokenize_korean(query)
        scored = []
        for p, tf, dl in zip(self.paras, self.docs, self.lens):
            s = 0.0
            for t in q:
                if t in tf:
                    idf = math.log(1.0 + (n - self.df[t] + 0.5) / (self.df[t] + 0.5))
                    s += idf * (tf[t] * (k1 + 1.0)) / max(1e-9, tf[t] + k1 * (1.0 - b + b * dl / max(1.0, self.avgdl)))
            scored.append((s, p))
        scored.sort(key=lambda x: (-x[0], x[1]["pdf_page"], x[1]["para_id"]))
        return scored

    def excerpt(self, query, budget_tokens=2048):
        sel, used = [], 0
        for _s, p in self.rank(query):
            t = estimate_tokens(f"{p['header']} {p['text']}")
            if used + t > budget_tokens and (used >= EXCERPT_MIN_TOKENS or sel):
                break
            sel.append(p)
            used += t
        return "\n\n".join(f"{p['header']} {p['text']}" for p in sel), [p["para_id"] for p in sel]


def windows(paragraphs, budget_tokens=2048, overlap=2, measure=None):
    """보고서 전체를 원래 순서대로 겹치는 조각으로 나눈다 → [(발췌 텍스트, [para_id...])].

    조각마다 판정하고 최댓값을 쓰면 BM25가 놓친 근거 문단도 어느 조각엔가 들어간다.
    budget은 학습 발췌와 같은 추정 토큰 예산, overlap은 이전 조각 끝 문단을 몇 개 겹칠지.
    measure(text)->토큰 수: 실제 토크나이저를 주면 그 기준(기본은 글자 수 추정 — 영문·숫자가 많으면 과소 추정).
    """
    measure = measure or estimate_tokens
    out, cur, used = [], [], 0
    for p in paragraphs:
        t = measure(f"{p['header']} {p['text']}") + 1
        if cur and used + t > budget_tokens:
            out.append(cur)
            cur = cur[-overlap:] if overlap else []
            used = sum(measure(f"{x['header']} {x['text']}") + 1 for x in cur)
        cur.append(p)
        used += t
    if cur and (not out or cur[-1] is not out[-1][-1]):
        out.append(cur)
    return [("\n\n".join(f"{p['header']} {p['text']}" for p in w), [p["para_id"] for p in w]) for w in out]


def ta_messages(case_id, attr, excerpt):
    user = (
        f"[사건] {case_id}\n"
        f"[평가 속성] {attr['code']} ({attr['name']}): {attr['definition']}\n\n"
        f"[보고서 발췌]\n{excerpt}\n\n"
        f"[과제] 위 발췌만을 근거로 {attr['code']} 속성의 취약 여부를 JSON으로 판정하세요."
    )
    return [{"role": "system", "content": TA_SYSTEM}, {"role": "user", "content": user}]


def parse_generated(text, para_map):
    """생성 JSON → {rationale, evidence:[{para_id, quote, found, pdf_page, print_page, section, para_text}], parse_ok}."""
    try:
        j = json.loads(text)
    except ValueError:
        m = re.search(r"\{.*\}", text, flags=re.S)
        try:
            j = json.loads(m.group(0)) if m else None
        except ValueError:
            j = None
    if not isinstance(j, dict):
        return {"parse_ok": False, "rationale": text, "evidence": []}
    ev = []
    for e in (j.get("evidence") if isinstance(j.get("evidence"), list) else []):
        if not isinstance(e, dict):
            continue
        pid = str(e.get("span_id", "")).strip()
        q = str(e.get("quote", ""))
        p = para_map.get(pid)
        ev.append(
            {
                "para_id": pid,
                "quote": q,
                "found": bool(p) and bool(norm_match(q)) and norm_match(q) in norm_match(p["text"]),  # 원문 그대로 인용인가
                "pdf_page": p["pdf_page"] if p else None,
                "print_page": p["print_page"] if p else None,
                "section": p["section"] if p else None,
                "para_text": p["text"] if p else None,
            }
        )
    return {"parse_ok": True, "rationale": str(j.get("rationale", "")), "evidence": ev}
