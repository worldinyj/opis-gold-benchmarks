"""취약속성 도출 웹 시스템 (FastAPI + llama-server).

흐름: PDF 업로드 → 문단 분리 → 40속성 각각 BM25 발췌 → llama-server로 p_weak 판정
     → 취약 후보만 사유·근거 생성 → 사람 검토(확정/수정/드랍, 누락 속성 추가) → 엑셀 저장.

실행: webapp/start.ps1 참고. 환경변수
  LLAMA_SERVER   (기본 http://127.0.0.1:8080)
  WEBAPP_DATA    (기본 C:\\ft\\webapp_data) — 업로드 보고서·검토 기록 저장 위치
  THRESHOLD      (기본 0.5)   EXCERPT_BUDGET (기본 2048, 학습과 같은 추정 토큰 예산)
  MODEL_LABEL    엑셀 '정보' 시트에 남길 모델 이름
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import queue
import re
import threading
import time
import traceback
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

import pipeline as P

HERE = Path(__file__).parent
DATA = Path(os.environ.get("WEBAPP_DATA", r"C:\ft\webapp_data"))
SERVER = os.environ.get("LLAMA_SERVER", "http://127.0.0.1:8080")
THRESHOLD = float(os.environ.get("THRESHOLD", "0.5"))
BUDGET = int(os.environ.get("EXCERPT_BUDGET", "2048"))
MODEL_LABEL = os.environ.get("MODEL_LABEL", "qwen3-8b-ta-4096-full-ep2 (LoRA) + Qwen3-8B Q4_K_M")
MAX_PROMPT_TOKENS = 4096
DECISION_PREFIX = '{"vulnerable":'

(DATA / "cases").mkdir(parents=True, exist_ok=True)
TAX = P.load_taxonomy()
_lock = threading.Lock()
_jobs: "queue.Queue[str]" = queue.Queue()

app = FastAPI(title="안전문화 취약속성 도출")


# ---------------------------------------------------------------- 저장
def case_dir(cid):
    if not re.fullmatch(r"[0-9a-f]{12}", cid):
        raise HTTPException(404, "없는 사건")
    return DATA / "cases" / cid


def load_state(cid):
    p = case_dir(cid) / "state.json"
    if not p.exists():
        raise HTTPException(404, "없는 사건")
    return json.loads(p.read_text(encoding="utf-8"))


def save_state(st):
    d = DATA / "cases" / st["id"]
    tmp = d / "state.json.tmp"
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, d / "state.json")


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ---------------------------------------------------------------- llama-server
def render_prompt(messages):
    return "".join(f"<|im_start|>{m['role']}\n{m['content']}<|im_end|>\n" for m in messages) + (
        "<|im_start|>assistant\n<think>\n\n</think>\n\n"
    )


def _post(path, payload, timeout=3600):
    req = urllib.request.Request(
        SERVER + path, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def llm_decide(messages):
    import math

    res = _post(
        "/completion",
        {
            "prompt": render_prompt(messages) + DECISION_PREFIX,
            "n_predict": 1,
            "n_probs": 20,
            "temperature": 0,
            "post_sampling_probs": False,
            "cache_prompt": True,
        },
    )
    top = {t["token"]: math.exp(t["logprob"]) for t in res["completion_probabilities"][0]["top_logprobs"]}
    pt, pf = top.get(" true", 0.0), top.get(" false", 0.0)
    mass = pt + pf
    return (pt / mass if mass > 0 else 0.0), mass, res.get("tokens_evaluated")


def llm_generate(messages, n=384):
    res = _post(
        "/completion",
        {"prompt": render_prompt(messages), "n_predict": n, "temperature": 0, "stop": ["<|im_end|>"], "cache_prompt": True},
    )
    return res["content"].strip()


def llama_health():
    try:
        with urllib.request.urlopen(SERVER + "/health", timeout=3) as r:
            return json.loads(r.read().decode()).get("status", "ok")
    except Exception as e:  # noqa: BLE001
        return f"연결 안 됨 ({type(e).__name__})"


# ---------------------------------------------------------------- 처리 작업
def process(cid):
    st = load_state(cid)
    d = case_dir(cid)
    try:
        st["status"] = "문단 분리"
        save_state(st)
        paras, meta = P.pdf_to_paragraphs(d / "report.pdf", st["case_id"])
        if not paras:
            raise RuntimeError("PDF에서 글자를 뽑지 못했습니다(스캔본일 수 있음 — OCR 미지원).")
        with open(d / "paragraphs.jsonl", "w", encoding="utf-8") as f:
            for p in paras:
                f.write(json.dumps(p, ensure_ascii=False) + "\n")
        st["meta"] = meta
        pmap = {p["para_id"]: p for p in paras}
        idx = P.BM25Index(paras)

        st["status"] = "판정"
        st["progress"] = {"done": 0, "total": len(TAX), "started": time.time()}
        save_state(st)
        msgs = {}
        for a in st["attributes"]:
            attr = next(t for t in TAX if t["code"] == a["code"])
            excerpt, ids = idx.excerpt(f"{attr['code']} {attr['name']} {attr['definition']}", BUDGET)
            msgs[a["code"]] = P.ta_messages(st["case_id"], attr, excerpt)
            pw, mass, ntok = llm_decide(msgs[a["code"]])
            a.update(
                p_weak=round(pw, 6),
                decision_mass=round(mass, 4),
                prompt_tokens=ntok,
                vulnerable=pw >= THRESHOLD,
                excerpt_ids=ids,
                warnings=[w for w in [
                    "판정 토큰 확률 낮음(형식 이탈)" if mass < 0.9 else "",
                    f"프롬프트 {ntok}토큰 > {MAX_PROMPT_TOKENS}" if ntok and ntok > MAX_PROMPT_TOKENS else "",
                ] if w],
            )
            st["progress"]["done"] += 1
            save_state(st)

        cands = [a for a in st["attributes"] if a["vulnerable"]]
        st["status"] = "사유·근거 생성"
        st["progress"] = {"done": 0, "total": len(cands), "started": time.time()}
        save_state(st)
        for a in cands:
            raw = llm_generate(msgs[a["code"]])
            a["gen"] = {"raw": raw, **P.parse_generated(raw, pmap)}
            st["progress"]["done"] += 1
            save_state(st)
        st["status"] = "검토 대기"
        st["finished_at"] = now()
    except Exception as e:  # noqa: BLE001
        st["status"] = "오류"
        st["error"] = f"{type(e).__name__}: {e}"
        (d / "error.log").write_text(traceback.format_exc(), encoding="utf-8")
    save_state(st)


def worker():
    while True:
        cid = _jobs.get()
        try:
            process(cid)
        finally:
            _jobs.task_done()


@app.on_event("startup")
def _startup():
    # 서버가 꺼졌을 때 처리 중이던 사건은 다시 대기열에 넣는다
    for d in sorted((DATA / "cases").iterdir()):
        try:
            st = json.loads((d / "state.json").read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if st["status"] in ("대기", "문단 분리", "판정", "사유·근거 생성"):
            st["status"] = "대기"
            save_state(st)
            _jobs.put(st["id"])
    threading.Thread(target=worker, daemon=True).start()


# ---------------------------------------------------------------- API
@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/health")
def health():
    return {"llama": llama_health(), "server": SERVER, "threshold": THRESHOLD, "model": MODEL_LABEL, "queue": _jobs.qsize()}


FILENAME_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})_([^_]+)_([^_]+)_(.+?)(?:\.pdf)?$", re.I)


def parse_filename(name):
    """'2012-01-01_월성2발_3호기_발전기트립.pdf' → {event_date, plant, unit, event_name}. 형식이 다르면 {}."""
    m = FILENAME_RE.match(P.nfc(Path(name or "").name).strip())
    if not m:
        return {}
    y, mo, d, plant, unit, ev = m.groups()
    try:
        datetime(int(y), int(mo), int(d))
    except ValueError:
        return {}
    return {"event_date": f"{y}-{mo}-{d}", "plant": plant.strip(), "unit": unit.strip(),
            "event_name": ev.replace("_", " ").strip()}


def all_states():
    for d in sorted((DATA / "cases").iterdir()):
        try:
            yield json.loads((d / "state.json").read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue


def new_case_id(event_date):
    """EV-YYYYMMDDNN (NN = 같은 날짜 순번). 문단 ID 접두가 되므로 영문·숫자만."""
    base = "EV-" + (event_date.replace("-", "") if event_date else datetime.now().strftime("%Y%m%d"))
    used = {s["case_id"] for s in all_states()}
    n = 1
    while f"{base}{n:02d}" in used:
        n += 1
    return f"{base}{n:02d}"


@app.get("/api/parse-filename")
def api_parse_filename(name: str):
    return parse_filename(name)


@app.post("/api/cases")
async def upload(file: UploadFile = File(...), event_date: str = Form(""), plant: str = Form(""),
                 unit: str = Form(""), event_name: str = Form("")):
    data = await file.read()
    if not data.startswith(b"%PDF"):
        raise HTTPException(400, "PDF 파일만 올릴 수 있습니다.")
    parsed = parse_filename(file.filename)
    event_date = event_date.strip() or parsed.get("event_date", "")
    if event_date and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", event_date):
        raise HTTPException(400, "사건일자는 YYYY-MM-DD 형식이어야 합니다.")
    plant = plant.strip() or parsed.get("plant", "")
    unit = unit.strip() or parsed.get("unit", "")
    event_name = event_name.strip() or parsed.get("event_name", "") or Path(file.filename or "report.pdf").stem
    cid = uuid.uuid4().hex[:12]
    with _lock:
        case_id = new_case_id(event_date)
        d = DATA / "cases" / cid
        d.mkdir(parents=True)
    (d / "report.pdf").write_bytes(data)
    st = {
        "id": cid,
        "case_id": case_id,
        "event_date": event_date,
        "plant": plant,
        "unit": unit,
        "title": event_name,
        "filename": file.filename,
        "sha256": hashlib.sha256(data).hexdigest(),
        "uploaded_at": now(),
        "status": "대기",
        "threshold": THRESHOLD,
        "model": MODEL_LABEL,
        "excerpt_budget": BUDGET,
        "attributes": [
            {"code": t["code"], "name": t["name"], "definition": t["definition"], "principle": t["principle"],
             "principle_name": t["principle_name"], "review": None}
            for t in TAX
        ],
    }
    save_state(st)
    _jobs.put(cid)
    return {"id": cid}


@app.get("/api/cases")
def list_cases():
    out = []
    for d in sorted((DATA / "cases").iterdir(), reverse=True):
        try:
            st = json.loads((d / "state.json").read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        cands = [a for a in st["attributes"] if a.get("vulnerable")]
        out.append({
            "id": st["id"], "case_id": st["case_id"], "title": st["title"], "status": st["status"],
            "event_date": st.get("event_date", ""), "plant": st.get("plant", ""), "unit": st.get("unit", ""),
            "uploaded_at": st["uploaded_at"], "progress": st.get("progress"),
            "candidates": len(cands), "reviewed": sum(1 for a in cands if a.get("review")),
            "exported_at": st.get("exported_at"), "finalized_at": st.get("finalized_at"),
        })
    out.sort(key=lambda c: c["uploaded_at"], reverse=True)  # 최근 업로드가 위
    return out


@app.get("/api/cases/{cid}")
def get_case(cid: str):
    return load_state(cid)


@app.get("/api/cases/{cid}/paragraphs/{pid}")
def get_paragraph(cid: str, pid: str):
    for line in open(case_dir(cid) / "paragraphs.jsonl", encoding="utf-8"):
        p = json.loads(line)
        if p["para_id"] == pid:
            return p
    raise HTTPException(404, "없는 문단")


class Evidence(BaseModel):
    para_id: str = ""
    quote: str = ""


class Review(BaseModel):
    action: str  # confirm | modify | drop | add | clear
    reason: str = ""
    rationale: str = ""
    evidence: list[Evidence] = []
    reviewer: str = ""


@app.post("/api/cases/{cid}/review/{code}")
def review(cid: str, code: str, r: Review):
    with _lock:
        st = load_state(cid)
        a = next((x for x in st["attributes"] if x["code"] == code), None)
        if a is None:
            raise HTTPException(404, "없는 속성")
        if st["status"] != "검토 대기":
            raise HTTPException(409, "아직 처리 중입니다.")
        if st.get("finalized_at"):
            raise HTTPException(409, "목록에 등록된 사건입니다. '등록 취소' 후 수정하세요.")
        if r.action == "clear":
            a["review"] = None
            save_state(st)
            return a
        if r.action not in ("confirm", "modify", "drop", "add"):
            raise HTTPException(400, "알 수 없는 검토 동작")
        if r.action in ("confirm", "modify", "drop") and not a.get("vulnerable"):
            raise HTTPException(400, "모델이 취약으로 판정한 속성만 확정·수정·드랍할 수 있습니다. 누락은 '추가'를 쓰세요.")
        if r.action == "add" and a.get("vulnerable"):
            raise HTTPException(400, "이미 취약 후보입니다.")
        if r.action != "confirm" and not r.reason.strip():
            raise HTTPException(400, "수정·드랍·추가에는 이유가 필요합니다.")
        if not r.reviewer.strip():
            raise HTTPException(400, "검토자 이름을 입력하세요.")
        pmap = {}
        if r.action in ("modify", "add"):
            for line in open(case_dir(cid) / "paragraphs.jsonl", encoding="utf-8"):
                p = json.loads(line)
                pmap[p["para_id"]] = p
        ev = []
        for e in r.evidence:
            if not (e.para_id.strip() or e.quote.strip()):
                continue
            p = pmap.get(e.para_id.strip())
            ev.append({
                "para_id": e.para_id.strip(), "quote": e.quote,
                "found": bool(p) and P.norm_match(e.quote) in P.norm_match(p["text"]),
                "pdf_page": p["pdf_page"] if p else None, "print_page": p["print_page"] if p else None,
                "section": p["section"] if p else None,
            })
        a["review"] = {
            "action": r.action, "reason": r.reason.strip(), "reviewer": r.reviewer.strip(), "at": now(),
            "rationale": r.rationale.strip() if r.action in ("modify", "add") else None,
            "evidence": ev if r.action in ("modify", "add") else None,
        }
        save_state(st)
        return a


class Finalize(BaseModel):
    reviewer: str = ""
    undo: bool = False


@app.post("/api/cases/{cid}/finalize")
def finalize(cid: str, f: Finalize):
    """검토 완료 → 분석 결과 목록에 등록(이후 검토 잠금). undo=True면 등록 취소."""
    with _lock:
        st = load_state(cid)
        if f.undo:
            st.pop("finalized_at", None)
            st.pop("finalized_by", None)
        else:
            pending = [a["code"] for a in st["attributes"] if a.get("vulnerable") and not a.get("review")]
            if st["status"] != "검토 대기" or pending:
                raise HTTPException(409, f"검토가 끝나지 않았습니다: {', '.join(pending) or st['status']}")
            if not f.reviewer.strip():
                raise HTTPException(400, "검토자 이름을 입력하세요.")
            st["finalized_at"], st["finalized_by"] = now(), f.reviewer.strip()
        save_state(st)
        return {"finalized_at": st.get("finalized_at")}


# ---------------------------------------------------------------- 최종 결과 정리
ACTION_KO = {"confirm": "확정", "modify": "수정", "drop": "드랍", "add": "추가"}


def final_items(st):
    """검토 후 최종 취약 속성(확정·수정·추가) → [{속성 정보, action, rationale, evidence, reviewer, at}]."""
    out = []
    for a in st["attributes"]:
        rv = a.get("review")
        if not rv or rv["action"] not in ("confirm", "modify", "add"):
            continue
        gen = a.get("gen") or {}
        own = rv["action"] in ("modify", "add")
        out.append({
            "code": a["code"], "name": a["name"], "principle": a["principle"], "principle_name": a["principle_name"],
            "p_weak": a.get("p_weak"), "action": rv["action"], "action_ko": ACTION_KO[rv["action"]],
            "rationale": (rv["rationale"] if own else gen.get("rationale")) or "",
            "evidence": [{k: e.get(k) for k in ("para_id", "quote", "found", "pdf_page", "print_page", "section")}
                         for e in ((rv["evidence"] if own else gen.get("evidence")) or [])],
            "reason": rv.get("reason", ""), "reviewer": rv["reviewer"], "at": rv["at"],
        })
    return out


def case_info(st):
    dropped = [a["code"] for a in st["attributes"] if (a.get("review") or {}).get("action") == "drop"]
    return {
        "id": st["id"], "case_id": st["case_id"], "event_date": st.get("event_date", ""), "plant": st.get("plant", ""),
        "unit": st.get("unit", ""), "title": st["title"], "filename": st["filename"],
        "finalized_at": st.get("finalized_at"), "finalized_by": st.get("finalized_by", ""),
        "candidates": sum(1 for a in st["attributes"] if a.get("vulnerable")), "dropped": dropped,
    }


def finalized_results():
    cases = [s for s in all_states() if s.get("finalized_at")]
    cases.sort(key=lambda s: (s.get("event_date") or "", s["case_id"]))
    return [{**case_info(s), "items": final_items(s)} for s in cases]


@app.get("/api/results")
def results():
    return finalized_results()


def _sheet(wb_or_ws, header, rows, widths, title=None):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    ws = wb_or_ws.create_sheet(title) if title else wb_or_ws
    ws.append(header)
    for c in ws[1]:
        c.font, c.fill = Font(bold=True), PatternFill("solid", fgColor="DDE4EE")
    for r in rows:
        ws.append(r)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    return ws


def _src(e):
    if not e.get("pdf_page"):
        return ""
    pr = f"인쇄 {e['print_page']}쪽" if e.get("print_page") else "인쇄 없음"
    return f"PDF {e['pdf_page']}쪽 · {pr} · §{e.get('section') or ''}"


@app.get("/api/results.xlsx")
def results_xlsx():
    from openpyxl import Workbook
    from urllib.parse import quote

    res = finalized_results()
    wb = Workbook()
    head = ["사건일자", "발전소", "호기", "사건명", "사건ID"]
    rows = []
    for c in res:
        for it in c["items"]:
            ev = it["evidence"]
            rows.append([c["event_date"], c["plant"], c["unit"], c["title"], c["case_id"], it["principle"],
                         it["principle_name"], it["code"], it["name"], it["action_ko"], it["rationale"],
                         "\n".join(e["para_id"] or "" for e in ev), "\n".join(e["quote"] or "" for e in ev),
                         "\n".join(_src(e) for e in ev), it["p_weak"], it["reason"], it["reviewer"], c["finalized_at"]])
    _sheet(wb.active, head + ["원칙코드", "원칙", "속성코드", "속성명", "검토결과", "사유", "근거 문단ID", "근거 인용문",
                              "출처", "p_weak", "수정·추가 이유", "검토자", "목록 등록일"],
           rows, [11, 10, 7, 30, 15, 8, 18, 8, 14, 8, 50, 20, 50, 28, 8, 25, 10, 17])
    wb.active.title = "취약속성 목록"
    rows = []
    for c in res:
        for it in c["items"]:
            for i, e in enumerate(it["evidence"], 1):
                rows.append([c["event_date"], c["plant"], c["unit"], c["title"], c["case_id"], it["code"], it["name"], i,
                             e["para_id"], e["quote"], "일치" if e.get("found") else "불일치",
                             e.get("pdf_page"), e.get("print_page"), e.get("section") or ""])
    _sheet(wb, head + ["속성코드", "속성명", "근거순번", "근거 문단ID", "근거 인용문", "인용 원문대조", "출처 PDF쪽",
                       "출처 인쇄쪽", "출처 절"], rows, [11, 10, 7, 30, 15, 8, 14, 6, 20, 60, 8, 7, 7, 10], "근거 상세")
    rows = [[c["event_date"], c["plant"], c["unit"], c["title"], c["case_id"], len(c["items"]),
             ", ".join(it["code"] for it in c["items"]), c["candidates"], ", ".join(c["dropped"]),
             c["finalized_by"], c["finalized_at"], c["filename"]] for c in res]
    _sheet(wb, head + ["취약속성 수", "취약속성", "모델 후보 수", "드랍", "등록자", "목록 등록일", "파일명"],
           rows, [11, 10, 7, 30, 15, 8, 40, 8, 20, 10, 17, 40], "사건 목록")
    # 원칙별 집계: 사건 × 원칙 취약 속성 수
    pcodes = []
    for t in TAX:
        if t["principle"] not in pcodes:
            pcodes.append(t["principle"])
    rows = []
    for c in res:
        cnt = {p: 0 for p in pcodes}
        for it in c["items"]:
            cnt[it["principle"]] += 1
        rows.append([c["event_date"], c["plant"], c["unit"], c["title"], c["case_id"]] + [cnt[p] or None for p in pcodes])
    rows.append(["합계", "", "", "", ""] + [sum(1 for c in res for it in c["items"] if it["principle"] == p) for p in pcodes])
    _sheet(wb, head + pcodes, rows, [11, 10, 7, 30, 15] + [6] * len(pcodes), "원칙별 집계")
    buf = io.BytesIO()
    wb.save(buf)
    name = f"취약속성_분석결과목록_{datetime.now():%Y%m%d_%H%M}.xlsx"
    return StreamingResponse(
        io.BytesIO(buf.getvalue()),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"},
    )


# ---------------------------------------------------------------- 사건별 엑셀


@app.get("/api/cases/{cid}/export.xlsx")
def export(cid: str, force: bool = False):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    with _lock:
        st = load_state(cid)
        cands = [a for a in st["attributes"] if a.get("vulnerable")]
        pending = [a["code"] for a in cands if not a.get("review")]
        if st["status"] != "검토 대기" or (pending and not force):
            raise HTTPException(409, f"검토가 끝나지 않았습니다: {', '.join(pending) or st['status']}")

        wb = Workbook()
        head_fill = PatternFill("solid", fgColor="DDE4EE")

        def sheet(ws, header, rows, widths):
            ws.append(header)
            for c in ws[1]:
                c.font, c.fill = Font(bold=True), head_fill
            for r in rows:
                ws.append(r)
            for i, w in enumerate(widths, 1):
                ws.column_dimensions[get_column_letter(i)].width = w
            for row in ws.iter_rows(min_row=2):
                for c in row:
                    c.alignment = Alignment(wrap_text=True, vertical="top")
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions

        # 1) 검토 결과: 속성 × 근거 1행
        rows = []
        for a in st["attributes"]:
            rv = a.get("review")
            if not (a.get("vulnerable") or (rv and rv["action"] == "add")):
                continue
            gen = a.get("gen") or {}
            final_vuln = bool(rv) and rv["action"] in ("confirm", "modify", "add")
            if rv and rv["action"] in ("modify", "add"):
                rationale, evs = rv["rationale"] or "", rv["evidence"] or []
            else:
                rationale, evs = gen.get("rationale", ""), gen.get("evidence", [])
            base = [
                st["case_id"], st["title"], a["principle"], a["principle_name"], a["code"], a["name"],
                "취약" if a.get("vulnerable") else "비취약", a.get("p_weak"),
                ACTION_KO.get(rv["action"], "") if rv else "미검토", "취약" if final_vuln else "비취약(드랍)",
                rationale, gen.get("rationale", "") if a.get("vulnerable") else "",
            ]
            tail = [rv["reason"] if rv else "", rv["reviewer"] if rv else "", rv["at"] if rv else ""]
            if not evs:
                rows.append(base + [None, "", "", "", None, None, ""] + tail)
            for i, e in enumerate(evs, 1):
                rows.append(base + [
                    i, e.get("para_id"), e.get("quote"), "일치" if e.get("found") else "불일치",
                    e.get("pdf_page"), e.get("print_page"), e.get("section") or "",
                ] + tail)
        ws = wb.active
        ws.title = "검토결과"
        sheet(ws, ["사건ID", "보고서", "원칙코드", "원칙", "속성코드", "속성명", "모델판정", "p_weak", "검토결과", "최종판정",
                   "최종 사유", "모델 사유(원본)", "근거순번", "근거 문단ID", "근거 인용문", "인용 원문대조",
                   "출처 PDF쪽", "출처 인쇄쪽", "출처 절", "수정·드랍·추가 이유", "검토자", "검토일시"],
              rows, [11, 24, 8, 18, 8, 14, 8, 8, 8, 10, 50, 40, 6, 20, 50, 8, 7, 7, 10, 30, 10, 17])

        # 2) 최종 취약속성 목록 (드랍 제외, 속성당 1행)
        rows = []
        for a in st["attributes"]:
            rv = a.get("review")
            if rv and rv["action"] in ("confirm", "modify", "add"):
                gen = a.get("gen") or {}
                evs = rv["evidence"] if rv["action"] in ("modify", "add") else gen.get("evidence", [])
                rationale = rv["rationale"] if rv["action"] in ("modify", "add") else gen.get("rationale", "")
                rows.append([st["case_id"], a["principle"], a["code"], a["name"], ACTION_KO[rv["action"]], rationale,
                             ", ".join(e["para_id"] for e in evs or []),
                             ", ".join(f"PDF {e['pdf_page']}쪽" for e in evs or [] if e.get("pdf_page")),
                             rv["reviewer"], rv["at"]])
        sheet(wb.create_sheet("최종 취약속성"),
              ["사건ID", "원칙코드", "속성코드", "속성명", "검토결과", "사유", "근거 문단ID", "출처", "검토자", "검토일시"],
              rows, [11, 8, 8, 14, 8, 60, 30, 20, 10, 17])

        # 3) 40속성 전체 판정
        rows = [[a["principle"], a["code"], a["name"], a.get("p_weak"), "취약" if a.get("vulnerable") else "비취약",
                 ACTION_KO.get((a.get("review") or {}).get("action"), ""), "; ".join(a.get("warnings") or [])]
                for a in st["attributes"]]
        sheet(wb.create_sheet("전체 판정(40속성)"),
              ["원칙코드", "속성코드", "속성명", "p_weak", "모델판정", "검토결과", "경고"], rows, [8, 8, 16, 9, 8, 8, 30])

        # 4) 정보
        info = [
            ["사건ID", st["case_id"]], ["사건일자", st.get("event_date", "")], ["발전소", st.get("plant", "")],
            ["호기", st.get("unit", "")], ["사건명", st["title"]], ["파일", st["filename"]], ["SHA-256", st["sha256"]],
            ["업로드", st["uploaded_at"]], ["모델 처리 완료", st.get("finished_at", "")], ["내보낸 시각", now()],
            ["모델", st["model"]], ["판정 임계값", st["threshold"]], ["발췌 예산(추정 토큰)", st["excerpt_budget"]],
            ["쪽수 / 문단 수", f"{st['meta']['pages']} / {st['meta']['paragraphs']}"],
            ["미검토 후보", ", ".join(pending) or "없음"],
            ["주의", "모델 판정은 3-AI 합의 라벨(전문가 승인 전)로 학습한 보조 결과입니다. 최종 판단은 검토자에게 있습니다."],
        ]
        sheet(wb.create_sheet("정보"), ["항목", "값"], info, [20, 90])

        buf = io.BytesIO()
        wb.save(buf)
        data = buf.getvalue()
        name = f"취약속성_{st['case_id']}_{datetime.now():%Y%m%d_%H%M}.xlsx"
        (case_dir(cid) / "exports").mkdir(exist_ok=True)
        (case_dir(cid) / "exports" / name).write_bytes(data)
        st["exported_at"] = now()
        save_state(st)
    from urllib.parse import quote

    return StreamingResponse(
        io.BytesIO(data),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"},
    )
