"""Pure-stdlib OOXML (.xlsx) workbook and UTF-8 BOM CSV generator for human & 3-AI review."""
from __future__ import annotations

import argparse
import csv
import datetime
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape

from common import (
    EXPORTS_DIR,
    GOLD_DIR,
    INDEX_DIR,
    MODELS_DIR,
    RARE_ATTRIBUTES,
    load_drive_sources,
    load_json,
    load_taxonomy,
    sanitize_formula_cell,
)

# Style indices in styles.xml
STYLE_DEFAULT = 0
STYLE_TITLE = 1
STYLE_HEADER = 2
STYLE_WRAP = 3
STYLE_WEAK = 4
STYLE_NOT_WEAK = 5
STYLE_INSUFF = 6
STYLE_PENDING = 7
STYLE_CENTER = 8


def _col_letter(col_idx_1based: int) -> str:
    """Convert 1-based column index to Excel column letters (1 -> A, 27 -> AA)."""
    out = []
    n = col_idx_1based
    while n > 0:
        n, rem = divmod(n - 1, 26)
        out.append(chr(65 + rem))
    return "".join(reversed(out))


def _xml_cell(
    ref: str,
    val: Any,
    style: int = STYLE_DEFAULT,
    is_formula: bool = False,
) -> str:
    """Serialize one OOXML <c> element safely."""
    if is_formula:
        formula_str = escape(str(val).lstrip("="))
        return f'<c r="{ref}" s="{style}"><f>{formula_str}</f></c>'
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return f'<c r="{ref}" s="{style}"><v>{val}</v></c>'
    safe_txt = sanitize_formula_cell(val)
    return f'<c r="{ref}" t="inlineStr" s="{style}"><is><t xml:space="preserve">{escape(safe_txt)}</t></is></c>'


def _build_sheet_xml(
    rows: List[List[Tuple[Any, int, bool]]],
    col_widths: List[int],
    freeze_row: int = 1,
) -> str:
    """Build OOXML worksheet XML with column widths, optional freeze pane, and typed cells."""
    cols_xml = "".join(
        f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>'
        for i, w in enumerate(col_widths, 1)
    )
    sheet_views = ""
    if freeze_row > 0:
        sheet_views = (
            '<sheetViews><sheetView workbookViewId="0">'
            f'<pane ySplit="{freeze_row}" topLeftCell="A{freeze_row + 1}" activePane="bottomLeft" state="frozen"/>'
            '</sheetView></sheetViews>'
        )

    row_xml_parts: List[str] = []
    for r_idx, row_cells in enumerate(rows, 1):
        cells_xml = "".join(
            _xml_cell(f"{_col_letter(c_idx)}{r_idx}", val, style=st, is_formula=is_f)
            for c_idx, (val, st, is_f) in enumerate(row_cells, 1)
        )
        row_xml_parts.append(f'<row r="{r_idx}">{cells_xml}</row>')

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"{sheet_views}"
        f"<cols>{cols_xml}</cols>"
        f"<sheetData>{''.join(row_xml_parts)}</sheetData>"
        "</worksheet>"
    )


def _styles_xml() -> str:
    """Generate clean styles.xml with 9 cell formats."""
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="4">'
        '<font><sz val="10"/><name val="Malgun Gothic"/></font>'
        '<font><b/><sz val="13"/><color rgb="FF1F3864"/><name val="Malgun Gothic"/></font>'
        '<font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Malgun Gothic"/></font>'
        '<font><b/><sz val="10"/><color rgb="FF1F1F1F"/><name val="Malgun Gothic"/></font>'
        '</fonts>'
        '<fills count="7">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF1F3864"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFFCE4D6"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFE2EFDA"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFFFF2CC"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFEDEDED"/></patternFill></fill>'
        '</fills>'
        '<borders count="2">'
        '<border><left/><right/><top/><bottom/><diagonal/></border>'
        '<border>'
        '<left style="thin"><color rgb="FFD9D9D9"/></left>'
        '<right style="thin"><color rgb="FFD9D9D9"/></right>'
        '<top style="thin"><color rgb="FFD9D9D9"/></top>'
        '<bottom style="thin"><color rgb="FFD9D9D9"/></bottom>'
        '<diagonal/>'
        '</border>'
        '</borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="9">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" applyBorder="1"><alignment vertical="top"/></xf>'
        '<xf numFmtId="0" fontId="1" fillId="0" borderId="0"><alignment vertical="center"/></xf>'
        '<xf numFmtId="0" fontId="2" fillId="2" borderId="1" applyFill="1" applyBorder="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" applyBorder="1"><alignment vertical="top" wrapText="1"/></xf>'
        '<xf numFmtId="0" fontId="3" fillId="3" borderId="1" applyFill="1" applyBorder="1"><alignment horizontal="center" vertical="top"/></xf>'
        '<xf numFmtId="0" fontId="0" fillId="4" borderId="1" applyFill="1" applyBorder="1"><alignment horizontal="center" vertical="top"/></xf>'
        '<xf numFmtId="0" fontId="0" fillId="5" borderId="1" applyFill="1" applyBorder="1"><alignment horizontal="center" vertical="top"/></xf>'
        '<xf numFmtId="0" fontId="0" fillId="6" borderId="1" applyFill="1" applyBorder="1"><alignment horizontal="center" vertical="top"/></xf>'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" applyBorder="1"><alignment horizontal="center" vertical="top"/></xf>'
        '</cellXfs>'
        '</styleSheet>'
    )


def write_xlsx(sheets: List[Tuple[str, List[List[Tuple[Any, int, bool]]], List[int], int]], out_path: Path) -> None:
    """Write a complete valid OOXML .xlsx file from structured sheet rows."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        + "".join(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            for i in range(1, len(sheets) + 1)
        )
        + "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    wb_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        "<sheets>"
        + "".join(
            f'<sheet name="{escape(name)}" sheetId="{i}" r:id="rId{i}"/>'
            for i, (name, _, _, _) in enumerate(sheets, 1)
        )
        + "</sheets></workbook>"
    )
    wb_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(
            f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>'
            for i in range(1, len(sheets) + 1)
        )
        + f'<Relationship Id="rId{len(sheets) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        + "</Relationships>"
    )

    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", wb_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        zf.writestr("xl/styles.xml", _styles_xml())
        for idx, (_name, rows, widths, freeze) in enumerate(sheets, 1):
            zf.writestr(f"xl/worksheets/sheet{idx}.xml", _build_sheet_xml(rows, widths, freeze))


def _decision_style(dec: Optional[str]) -> int:
    if dec == "weak":
        return STYLE_WEAK
    if dec == "not_weak":
        return STYLE_NOT_WEAK
    if dec == "insufficient":
        return STYLE_INSUFF
    return STYLE_PENDING


def build_master_excel(
    models_root: Path = MODELS_DIR,
    gold_root: Path = GOLD_DIR,
    index_root: Path = INDEX_DIR,
    exports_root: Path = EXPORTS_DIR,
) -> Path:
    """Generate the 5-sheet human review workbook + UTF-8 BOM CSV mirror."""
    registry = load_drive_sources()
    splits = load_json(index_root / "splits.json")["case_to_split"] if (index_root / "splits.json").exists() else {}
    manifest = load_json(index_root / "manifest.json") if (index_root / "manifest.json").exists() else {"cases": []}
    manifest_by_qid = {c["queue_id"]: c for c in manifest.get("cases", [])}
    matrix = load_json(gold_root / "consensus" / "three_ai_matrix.json")
    expert_q = load_json(gold_root / "consensus" / "expert_queue.json")
    _, ordered_codes, attr_meta = load_taxonomy()

    # Load per-model attribute dictionaries
    model_case_data: Dict[str, Dict[str, Dict[str, Any]]] = {"gemini": {}, "claude": {}, "chatgpt": {}}
    model_s5a: Dict[str, Dict[str, Any]] = {"gemini": {}, "claude": {}, "chatgpt": {}}
    model_s5b: Dict[str, Dict[str, Dict[str, Any]]] = {"gemini": {}, "claude": {}, "chatgpt": {}}
    for c in registry["cases"]:
        qid = c["queue_id"]
        for m in ("gemini", "claude", "chatgpt"):
            cdir = models_root / m / "cases" / qid
            s3b_p = cdir / "s3b_attributes.verified.json"
            if s3b_p.exists():
                s3b_doc = load_json(s3b_p)
                model_case_data[m][qid] = {a["attribute"]: a for a in s3b_doc["attributes"]}
                s5a_p = cdir / "s5a_verify.json"
                if s5a_p.exists():
                    model_s5a[m][qid] = load_json(s5a_p).get("s5a_deterministic", {})
                s5b_p = cdir / "s5b_audit.json"
                if s5b_p.exists():
                    model_s5b[m][qid] = {it["attribute"]: it for it in load_json(s5b_p).get("items", [])}

    # Sheet 3: 3AI_40속성_통합판정 (build first so row count = 1,520 is known for Sheet 1 formulas)
    s3_headers = [
        "검토키", "관리번호", "사건ID", "원칙", "속성코드", "속성명", "희귀속성",
        "Gemini_판정", "Gemini_근거유형", "Gemini_근거수준", "Gemini_사유", "Gemini_인용위치", "Gemini_S5a",
        "Claude_판정", "Claude_사유", "Claude_인용위치",
        "ChatGPT_판정", "ChatGPT_사유", "ChatGPT_인용위치",
        "완료모델수", "선정표수(weak)", "근거부족수", "1차_통합분류",
        "전문가_판정", "전문가_사유", "검토자", "검토일", "최종_QLoRA등급",
    ]
    s3_rows: List[List[Tuple[Any, int, bool]]] = [
        [(h, STYLE_HEADER, False) for h in s3_headers]
    ]
    csv_rows: List[List[str]] = [s3_headers]

    for idx, row in enumerate(matrix["rows"], 2):
        qid = row["case_id"]
        code = row["attribute"]
        g_row = model_case_data["gemini"].get(qid, {}).get(code)
        c_row = model_case_data["claude"].get(qid, {}).get(code)
        o_row = model_case_data["chatgpt"].get(qid, {}).get(code)

        def _loc_str(r: Optional[Dict[str, Any]]) -> str:
            if not r or not r.get("evidence"):
                return ""
            return "; ".join(f"{e['para_id']} (§{e['section']}, p.{e['print_page']})" for e in r["evidence"])

        g_dec = g_row["decision"] if g_row else ""
        g_basis = g_row["basis"] if g_row else ""
        g_evlvl = g_row["evidence_level"] if g_row else ""
        g_reason = g_row["reason"] if g_row else ""
        g_loc = _loc_str(g_row)
        g_s5a = "PASS" if model_s5a["gemini"].get(qid, {}).get("passed") else ("" if not g_row else "FAIL")

        c_dec = c_row["decision"] if c_row else ""
        c_reason = c_row["reason"] if c_row else ""
        c_loc = _loc_str(c_row)

        o_dec = o_row["decision"] if o_row else ""
        o_reason = o_row["reason"] if o_row else ""
        o_loc = _loc_str(o_row)

        # Live Excel formulas across H(Gemini), N(Claude), Q(ChatGPT)
        f_completed = f'=COUNTIF(H{idx},"<>")+COUNTIF(N{idx},"<>")+COUNTIF(Q{idx},"<>")'
        f_weak = f'=COUNTIF(H{idx},"weak")+COUNTIF(N{idx},"weak")+COUNTIF(Q{idx},"weak")'
        f_insuff = f'=COUNTIF(H{idx},"insufficient")+COUNTIF(N{idx},"insufficient")+COUNTIF(Q{idx},"insufficient")'
        f_class = (
            f'=IF(T{idx}<3,"대기(다중AI 미완)",'
            f'IF(V{idx}=3,"근거부족(마스크)",'
            f'IF(U{idx}>=2,"취약 확정",IF(U{idx}=0,"비취약 확정","전문가 검토"))))'
        )
        f_grade = (
            f'=IF(X{idx}<>"",IF(OR(X{idx}="weak",X{idx}="not_weak"),"A","X"),'
            f'IF(T{idx}<3,IF(T{idx}=0,"X","C"),IF(V{idx}=3,"X",IF(OR(U{idx}>=2,U{idx}=0),"B","C"))))'
        )

        excel_row: List[Tuple[Any, int, bool]] = [
            (row["review_key"], STYLE_CENTER, False),
            (qid, STYLE_CENTER, False),
            (row["event_id"], STYLE_CENTER, False),
            (row["principle"], STYLE_CENTER, False),
            (code, STYLE_CENTER, False),
            (row["attribute_name"], STYLE_DEFAULT, False),
            ("Y" if row["is_rare_attribute"] else "N", STYLE_CENTER, False),
            (g_dec, _decision_style(g_dec or None), False),
            (g_basis, STYLE_CENTER, False),
            (g_evlvl, STYLE_CENTER, False),
            (g_reason, STYLE_WRAP, False),
            (g_loc, STYLE_WRAP, False),
            (g_s5a, STYLE_CENTER, False),
            (c_dec, _decision_style(c_dec or None), False),
            (c_reason, STYLE_WRAP, False),
            (c_loc, STYLE_WRAP, False),
            (o_dec, _decision_style(o_dec or None), False),
            (o_reason, STYLE_WRAP, False),
            (o_loc, STYLE_WRAP, False),
            (f_completed, STYLE_CENTER, True),
            (f_weak, STYLE_CENTER, True),
            (f_insuff, STYLE_CENTER, True),
            (f_class, STYLE_CENTER, True),
            ("", STYLE_PENDING, False),
            ("", STYLE_WRAP, False),
            ("", STYLE_CENTER, False),
            ("", STYLE_CENTER, False),
            (f_grade, STYLE_CENTER, True),
        ]
        s3_rows.append(excel_row)
        csv_rows.append([
            row["review_key"], qid, row["event_id"], row["principle"], code, row["attribute_name"],
            "Y" if row["is_rare_attribute"] else "N",
            g_dec, g_basis, g_evlvl, g_reason, g_loc, g_s5a,
            c_dec, c_reason, c_loc,
            o_dec, o_reason, o_loc,
            str(row["completed_models"]), str(row["weak_votes"]),
            str(sum(1 for v in row["votes"].values() if v == "insufficient")),
            row["final_status"], "", "", "", "", row["grade"],
        ])

    s3_widths = [18, 11, 13, 8, 10, 18, 9, 13, 13, 12, 46, 32, 11, 13, 30, 24, 13, 30, 24, 11, 13, 11, 18, 13, 30, 12, 12, 13]

    # Sheet 1: 요약_대시보드
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    s1_rows: List[List[Tuple[Any, int, bool]]] = [
        [("OPIS Gold Benchmarks — 3-AI 안전문화 통합 대시보드", STYLE_TITLE, False)],
        [(f"생성 시각: {now_str} | 승인 상태: approved=false / can_ship=false (전문가 확정 전)", STYLE_DEFAULT, False)],
        [("항목", STYLE_HEADER, False), ("값 / 수식", STYLE_HEADER, False), ("설명", STYLE_HEADER, False)],
        [("총 대상 사건 수", STYLE_DEFAULT, False), (38, STYLE_CENTER, False), ("Google Drive 중복본(19dpYCGMAgVJ4fblVnIHewHCF9FSdHDTj) 제외 38건", STYLE_DEFAULT, False)],
        [("총 평가 행 수 (38×40)", STYLE_DEFAULT, False), ('=COUNTA(\'3AI_40속성_통합판정\'!A2:A1521)', STYLE_CENTER, True), ("사건 38건 × KHNP 40속성", STYLE_DEFAULT, False)],
        [("Gemini 완료 행 수", STYLE_DEFAULT, False), ('=COUNTIF(\'3AI_40속성_통합판정\'!H2:H1521,"<>")', STYLE_CENTER, True), ("선봉 Gemini 분석 적재 행 수", STYLE_DEFAULT, False)],
        [("Gemini 취약(weak) 행 수", STYLE_DEFAULT, False), ('=COUNTIF(\'3AI_40속성_통합판정\'!H2:H1521,"weak")', STYLE_CENTER, True), ("S5a/S5b 검증 통과 취약 판정", STYLE_DEFAULT, False)],
        [("Claude 완료 행 수", STYLE_DEFAULT, False), ('=COUNTIF(\'3AI_40속성_통합판정\'!N2:N1521,"<>")', STYLE_CENTER, True), ("동일 스키마 대기 슬롯", STYLE_DEFAULT, False)],
        [("ChatGPT 완료 행 수", STYLE_DEFAULT, False), ('=COUNTIF(\'3AI_40속성_통합판정\'!Q2:Q1521,"<>")', STYLE_CENTER, True), ("동일 스키마 대기 슬롯", STYLE_DEFAULT, False)],
        [("1차 취약 확정 (≥2표)", STYLE_DEFAULT, False), ('=COUNTIF(\'3AI_40속성_통합판정\'!W2:W1521,"취약 확정")', STYLE_CENTER, True), ("3개 AI 중 2표 이상 weak", STYLE_DEFAULT, False)],
        [("1차 비취약 확정 (0표)", STYLE_DEFAULT, False), ('=COUNTIF(\'3AI_40속성_통합판정\'!W2:W1521,"비취약 확정")', STYLE_CENTER, True), ("3개 AI 모두 0표", STYLE_DEFAULT, False)],
        [("전문가 직접 검토 (1표)", STYLE_DEFAULT, False), ('=COUNTIF(\'3AI_40속성_통합판정\'!W2:W1521,"전문가 검토")', STYLE_CENTER, True), ("3개 AI 중 1표만 weak 선정", STYLE_DEFAULT, False)],
        [("다중 AI 대기 행 수", STYLE_DEFAULT, False), ('=COUNTIF(\'3AI_40속성_통합판정\'!W2:W1521,"대기(다중AI 미완)")', STYLE_CENTER, True), ("3개 모델 모두 적재 전 잠정 상태", STYLE_DEFAULT, False)],
        [("QLoRA 등급 A (전문가 확정)", STYLE_DEFAULT, False), ('=COUNTIF(\'3AI_40속성_통합판정\'!AB2:AB1521,"A")', STYLE_CENTER, True), ("SFT v1 가중치 1.0", STYLE_DEFAULT, False)],
        [("QLoRA 등급 B (3-AI 합의)", STYLE_DEFAULT, False), ('=COUNTIF(\'3AI_40속성_통합판정\'!AB2:AB1521,"B")', STYLE_CENTER, True), ("SFT v1 가중치 1.0 (not_covered 0.5)", STYLE_DEFAULT, False)],
        [("QLoRA 등급 C (단독/검토대기)", STYLE_DEFAULT, False), ('=COUNTIF(\'3AI_40속성_통합판정\'!AB2:AB1521,"C")', STYLE_CENTER, True), ("선봉 잠정 데이터", STYLE_DEFAULT, False)],
        [("희귀 속성 목록 (10종)", STYLE_DEFAULT, False), (", ".join(RARE_ATTRIBUTES), STYLE_DEFAULT, False), ("3건 이하 문맥 변형 증강 후보(가짜 양성 합성 금지)", STYLE_DEFAULT, False)],
    ]
    s1_widths = [30, 26, 62]

    # Sheet 2: 사건_메타_원장 (38 rows)
    s2_headers = [
        "관리번호", "사건ID", "보고서번호", "발생일", "Split", "PDF쪽수", "OCR쪽수",
        "한글비율", "문단수", "PDF_SHA256", "Gemini_상태", "Gemini_weak", "Gemini_S5a",
        "report_md_글자수", "Claude_상태", "ChatGPT_상태",
    ]
    s2_rows: List[List[Tuple[Any, int, bool]]] = [[(h, STYLE_HEADER, False) for h in s2_headers]]
    for c in registry["cases"]:
        qid = c["queue_id"]
        m_info = manifest_by_qid.get(qid, {})
        g_map = model_case_data["gemini"].get(qid)
        g_status = "COMPLETED" if g_map else "PENDING"
        g_weak = sum(1 for a in g_map.values() if a["decision"] == "weak") if g_map else ""
        g_s5a_ok = "PASS" if model_s5a["gemini"].get(qid, {}).get("passed") else ("" if not g_map else "FAIL")
        rep_path = models_root / "gemini" / "cases" / qid / "report.md"
        rep_chars = len(rep_path.read_text(encoding="utf-8")) if rep_path.exists() else ""
        c_status = "COMPLETED" if qid in model_case_data["claude"] else "PENDING"
        o_status = "COMPLETED" if qid in model_case_data["chatgpt"] else "PENDING"

        s2_rows.append([
            (qid, STYLE_CENTER, False),
            (c["event_id"], STYLE_CENTER, False),
            (c["report_number"], STYLE_CENTER, False),
            (c["event_date"], STYLE_CENTER, False),
            (splits.get(qid, ""), STYLE_CENTER, False),
            (m_info.get("actual_pdf_pages", c["expected_pdf_pages"]), STYLE_CENTER, False),
            (m_info.get("ocr_page_count", 0), STYLE_CENTER, False),
            (m_info.get("hangul_ratio", ""), STYLE_CENTER, False),
            (m_info.get("paragraph_count", ""), STYLE_CENTER, False),
            (m_info.get("actual_sha256", c["expected_sha256"]), STYLE_DEFAULT, False),
            (g_status, STYLE_NOT_WEAK if g_status == "COMPLETED" else STYLE_PENDING, False),
            (g_weak, STYLE_CENTER, False),
            (g_s5a_ok, STYLE_CENTER, False),
            (rep_chars, STYLE_CENTER, False),
            (c_status, STYLE_PENDING, False),
            (o_status, STYLE_PENDING, False),
        ])
    s2_widths = [11, 13, 14, 12, 10, 10, 10, 10, 10, 66, 13, 12, 12, 16, 13, 13]

    # Sheet 4: Gemini_상세근거
    s4_headers = [
        "관리번호", "사건ID", "속성코드", "속성명", "판정", "근거수준", "연결원인ID",
        "문단ID", "절", "인쇄쪽", "PDF쪽", "원문인용(quote)", "판정사유(reason)",
    ]
    s4_rows: List[List[Tuple[Any, int, bool]]] = [[(h, STYLE_HEADER, False) for h in s4_headers]]
    for c in registry["cases"]:
        qid = c["queue_id"]
        g_map = model_case_data["gemini"].get(qid)
        if not g_map:
            continue
        for code in ordered_codes:
            row = g_map[code]
            if row["decision"] == "not_weak" and not row.get("evidence"):
                continue
            evs = row.get("evidence") or [{"para_id": "", "section": "", "print_page": "", "pdf_page": "", "quote": ""}]
            for ev in evs:
                s4_rows.append([
                    (qid, STYLE_CENTER, False),
                    (c["event_id"], STYLE_CENTER, False),
                    (code, STYLE_CENTER, False),
                    (attr_meta[code]["name"], STYLE_DEFAULT, False),
                    (row["decision"], _decision_style(row["decision"]), False),
                    (row["evidence_level"], STYLE_CENTER, False),
                    (", ".join(row.get("cause_ids", [])), STYLE_CENTER, False),
                    (ev.get("para_id", ""), STYLE_CENTER, False),
                    (ev.get("section", ""), STYLE_CENTER, False),
                    (ev.get("print_page", ""), STYLE_CENTER, False),
                    (ev.get("pdf_page", ""), STYLE_CENTER, False),
                    (ev.get("quote", ""), STYLE_WRAP, False),
                    (row["reason"], STYLE_WRAP, False),
                ])
    s4_widths = [11, 13, 10, 18, 13, 12, 13, 19, 12, 9, 9, 52, 46]

    # Sheet 5: 전문가_검토큐
    s5_headers = [
        "우선순위", "검토키", "관리번호", "사건ID", "속성코드", "속성명",
        "Gemini", "Claude", "ChatGPT", "현재분류", "S5b플래그", "대표인용",
    ]
    s5_rows: List[List[Tuple[Any, int, bool]]] = [[(h, STYLE_HEADER, False) for h in s5_headers]]
    for it in expert_q.get("items", []):
        s5_rows.append([
            (it["priority"], STYLE_CENTER, False),
            (it["review_key"], STYLE_CENTER, False),
            (it["case_id"], STYLE_CENTER, False),
            (it["event_id"], STYLE_CENTER, False),
            (it["attribute"], STYLE_CENTER, False),
            (it["attribute_name"], STYLE_DEFAULT, False),
            (it["votes"].get("gemini") or "", STYLE_CENTER, False),
            (it["votes"].get("claude") or "", STYLE_CENTER, False),
            (it["votes"].get("chatgpt") or "", STYLE_CENTER, False),
            (it["final_status"], STYLE_INSUFF, False),
            (", ".join(it["s5b_flags"]), STYLE_WRAP, False),
            (it.get("deciding_quote") or "", STYLE_WRAP, False),
        ])
    s5_widths = [10, 18, 11, 13, 10, 18, 12, 12, 12, 20, 26, 52]

    exports_root.mkdir(parents=True, exist_ok=True)
    xlsx_path = exports_root / "OPIS_Gold_Benchmarks_3AI_Master.xlsx"
    write_xlsx(
        [
            ("요약_대시보드", s1_rows, s1_widths, 3),
            ("사건_메타_원장", s2_rows, s2_widths, 1),
            ("3AI_40속성_통합판정", s3_rows, s3_widths, 1),
            ("Gemini_상세근거", s4_rows, s4_widths, 1),
            ("전문가_검토큐", s5_rows, s5_widths, 1),
        ],
        xlsx_path,
    )

    csv_path = exports_root / "three_ai_matrix.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        for r in csv_rows:
            writer.writerow([sanitize_formula_cell(c) for c in r])

    return xlsx_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Build 5-sheet 3-AI Master Excel workbook.")
    parser.parse_args()
    out = build_master_excel()
    print(f"Generated Excel workbook: {out} ({out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
