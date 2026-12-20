"""엑셀 내보내기. 모든 글자는 문자열로 넣어 '=...' 같은 내용이 수식으로 실행되지 않게 한다."""
from __future__ import annotations

import io

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ACTION_KO = {"confirm": "확정", "modify": "수정", "drop": "드랍", "add": "추가"}
NOTICE = "모델 판정은 3-AI 합의 라벨(전문가 승인 전)로 학습한 보조 결과입니다. 최종 판단은 검토자에게 있습니다."


def _sheet(wb, title, header, rows, widths):
    ws = wb.create_sheet(title)
    for i, row in enumerate([header, *rows], 1):
        for j, v in enumerate(row, 1):
            cell = ws.cell(i, j)
            if isinstance(v, str):
                cell.value = ILLEGAL_CHARACTERS_RE.sub("", v)[:32767]
                cell.data_type = "s"
            else:
                cell.value = v
            if i == 1:
                cell.font, cell.fill = Font(bold=True), PatternFill("solid", fgColor="DDE4EE")
            else:
                cell.alignment = Alignment(wrap_text=True, vertical="top")
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def _book():
    wb = Workbook()
    wb.remove(wb.active)
    return wb


def _bytes(wb):
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def src(e):
    if not e.get("pdf_page"):
        return ""
    return f"PDF {e['pdf_page']}쪽 · {'인쇄 %s쪽' % e['print_page'] if e.get('print_page') else '인쇄 없음'} · §{e.get('section') or ''}"


def final_items(st):
    """검토에서 확정·수정·추가된 속성만."""
    out = []
    for a in st["attributes"]:
        rv = a["review"]
        if not rv or rv["action"] not in ("confirm", "modify", "add"):
            continue
        own, gen = rv["action"] != "confirm", a.get("gen") or {}
        out.append({"code": a["code"], "name": a["name"], "principle": a["principle"], "principle_name": a["principle_name"],
                    "p_weak": a["p_weak"], "action": rv["action"], "action_ko": ACTION_KO[rv["action"]],
                    "rationale": (rv["rationale"] if own else gen.get("rationale")) or "",
                    "evidence": (rv["evidence"] if own else gen.get("evidence")) or [],
                    "reason": rv["reason"], "reviewer": rv["reviewer_name"], "at": rv["at"]})
    return out


def case_book(st, exported_at):
    wb, rows, info = _book(), [], st["run"]
    for a in st["attributes"]:
        rv = a["review"]
        if not (a["vulnerable"] or rv):
            continue
        gen, own = a.get("gen") or {}, bool(rv) and rv["action"] in ("modify", "add")
        evs = (rv["evidence"] if own else gen.get("evidence")) or []
        final = "취약" if rv and rv["action"] != "drop" else "비취약(드랍)" if rv else "미검토"
        base = [st["case_id"], st["title"], a["principle"], a["principle_name"], a["code"], a["name"], "취약" if a["vulnerable"] else "비취약",
                a["p_weak"], ACTION_KO[rv["action"]] if rv else "미검토", final, (rv["rationale"] if own else gen.get("rationale")) or "",
                gen.get("rationale") or ""]
        tail = [rv["reason"], rv["reviewer_name"], rv["at"]] if rv else ["", "", ""]
        for i, e in enumerate(evs or [None], 1):
            rows.append(base + ([i, e["para_id"], e["quote"], "일치" if e["found"] else "불일치", e["pdf_page"], e["print_page"], e["section"] or ""]
                                if e else [None, "", "", "", None, None, ""]) + tail)
    _sheet(wb, "검토결과", ["사건ID", "보고서", "원칙코드", "원칙", "속성코드", "속성명", "모델판정", "p_weak", "검토결과", "최종판정", "최종 사유",
                         "모델 사유(원본)", "근거순번", "근거 문단ID", "근거 인용문", "인용 원문대조", "출처 PDF쪽", "출처 인쇄쪽", "출처 절",
                         "수정·드랍·추가 이유", "검토자", "검토일시"], rows, [15, 24, 8, 18, 8, 14, 8, 8, 8, 10, 50, 40, 6, 22, 50, 8, 7, 7, 10, 30, 10, 18])
    _sheet(wb, "최종 취약속성", ["사건ID", "원칙코드", "속성코드", "속성명", "검토결과", "사유", "근거 문단ID", "출처", "검토자", "검토일시"],
           [[st["case_id"], i["principle"], i["code"], i["name"], i["action_ko"], i["rationale"], ", ".join(e["para_id"] for e in i["evidence"]),
             "\n".join(src(e) for e in i["evidence"]), i["reviewer"], i["at"]] for i in final_items(st)], [15, 8, 8, 14, 8, 60, 30, 30, 10, 18])
    _sheet(wb, "전체 판정(40속성)", ["원칙코드", "속성코드", "속성명", "p_weak", "모델판정", "검토결과", "경고"],
           [[a["principle"], a["code"], a["name"], a["p_weak"], "취약" if a["vulnerable"] else "비취약",
             ACTION_KO[a["review"]["action"]] if a["review"] else "", "; ".join(a["warnings"])] for a in st["attributes"]], [8, 8, 16, 9, 8, 8, 30])
    meta = st["meta"] or {}
    _sheet(wb, "정보", ["항목", "값"], [
        ["사건ID", st["case_id"]], ["사건일자", st["event_date"]], ["발전소", st["plant"]], ["호기", st["unit"]], ["사건명", st["title"]],
        ["파일", st["filename"]], ["SHA-256", st["sha256"]], ["업로드", f"{st['uploaded_at']} ({st['uploaded_by']})"],
        ["모델", info["model_label"]], ["모델 정보", info["model_info"] or ""], ["판정 임계값", info["threshold"]],
        ["분석 번호 / 완료", f"{info['id']} / {info['finished_at']}"], ["쪽수 / 문단 수", f"{meta.get('pages')} / {meta.get('paragraphs')}"],
        ["OCR로 읽은 쪽", ", ".join(map(str, meta.get("ocr_pages") or [])) or "없음"],
        ["목록 등록", f"{st['finalized_at']} ({st['finalized_by']})" if st["finalized_at"] else "등록 전"],
        ["내보낸 시각", exported_at], ["주의", NOTICE]], [20, 90])
    return _bytes(wb)


def results_book(cases, principles):
    """cases: 등록된 사건의 상세 목록."""
    wb, head, hw = _book(), ["사건일자", "발전소", "호기", "사건명", "사건ID"], [11, 10, 7, 30, 15]
    key = lambda s: [s["event_date"], s["plant"], s["unit"], s["title"], s["case_id"]]
    items = [(s, final_items(s)) for s in cases]
    _sheet(wb, "취약속성 목록", [*head, "원칙코드", "원칙", "속성코드", "속성명", "검토결과", "사유", "근거 문단ID", "근거 인용문", "출처", "p_weak",
                             "수정·추가 이유", "검토자", "목록 등록일"],
           [[*key(s), i["principle"], i["principle_name"], i["code"], i["name"], i["action_ko"], i["rationale"],
             "\n".join(e["para_id"] for e in i["evidence"]), "\n".join(e["quote"] for e in i["evidence"]), "\n".join(src(e) for e in i["evidence"]),
             i["p_weak"], i["reason"], i["reviewer"], s["finalized_at"]] for s, its in items for i in its],
           [*hw, 8, 18, 8, 14, 8, 50, 20, 50, 28, 8, 25, 10, 18])
    _sheet(wb, "근거 상세", [*head, "속성코드", "속성명", "근거순번", "근거 문단ID", "근거 인용문", "인용 원문대조", "출처 PDF쪽", "출처 인쇄쪽", "출처 절"],
           [[*key(s), i["code"], i["name"], n, e["para_id"], e["quote"], "일치" if e["found"] else "불일치", e["pdf_page"], e["print_page"], e["section"] or ""]
            for s, its in items for i in its for n, e in enumerate(i["evidence"], 1)], [*hw, 8, 14, 6, 22, 60, 8, 7, 7, 10])
    _sheet(wb, "사건 목록", [*head, "취약속성 수", "취약속성", "모델 후보 수", "드랍", "모델", "등록자", "목록 등록일", "파일명"],
           [[*key(s), len(its), ", ".join(i["code"] for i in its), sum(a["vulnerable"] for a in s["attributes"]),
             ", ".join(a["code"] for a in s["attributes"] if a["review"] and a["review"]["action"] == "drop"), s["run"]["model_label"],
             s["finalized_by"], s["finalized_at"], s["filename"]] for s, its in items], [*hw, 8, 40, 8, 20, 30, 10, 18, 40])
    cnt = lambda its, p: sum(i["principle"] == p for i in its)
    _sheet(wb, "원칙별 집계", [*head, *principles], [[*key(s), *[cnt(its, p) or None for p in principles]] for s, its in items]
           + [["합계", "", "", "", "", *[sum(cnt(its, p) for _, its in items) for p in principles]]], [*hw, *[6] * len(principles)])
    return _bytes(wb)
