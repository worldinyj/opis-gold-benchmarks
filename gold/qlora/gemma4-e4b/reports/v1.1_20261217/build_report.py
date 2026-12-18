#!/usr/bin/env python3
"""KHNP sLLM QLoRA 중간 결과보고서(.docx) 생성기.
- 수치 표(성적표, 레시피 결과, Colab, 업데이트 이력/슬롯, 실행 단계)는 data/report_data.json에서 읽습니다.
- 그림은 build_charts.py가 만든 assets/*.png(300 DPI)를 넣습니다.
- 서술 문장은 이 파일의 각 장 함수(ch1~ch7)에 있습니다. 새 결과가 나오면 JSON을 고친 뒤 해당 장 문장을 고칩니다.
실행: /workspace/.venv-report/bin/python build_charts.py && /workspace/.venv-report/bin/python build_report.py
"""
import json, re
from pathlib import Path
from docx import Document
from docx.shared import Pt, Cm, RGBColor, Inches, Emu
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.section import WD_ORIENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

ROOT = Path(__file__).resolve().parent
D = json.loads((ROOT / "data" / "report_data.json").read_text(encoding="utf-8"))
A = ROOT / "assets"
OUT = ROOT / D["meta"]["output_docx"]

NAVY, SLATE, TEAL, AMBER, LIGHT = "1B365D", "3B6998", "2A9D8F", "E76F51", "F4F6F9"
TXT, MUTED, BORDER = "1F2A37", "5B6675", "C9D3E0"
KFONT = "맑은 고딕"; LFONT = "Malgun Gothic"
RUNS = {r["id"]: r for r in D["runs_current"]}
FOLDS = ["fold_0", "fold_1", "fold_2"]
FIG_N = {"n": 0}

# ------------------------------------------------------------------ 저수준 도우미
def rgb(h): return RGBColor.from_string(h)

def set_font(run, size=None, bold=None, color=None, italic=None, mono=False):
    f = run.font
    name = "Consolas" if mono else LFONT
    f.name = name
    rpr = run._element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts"); rpr.insert(0, rf)
    for k in ("w:ascii", "w:hAnsi", "w:cs"): rf.set(qn(k), name)
    rf.set(qn("w:eastAsia"), KFONT)
    if size: f.size = Pt(size)
    if bold is not None: f.bold = bold
    if italic is not None: f.italic = italic
    if color: f.color.rgb = rgb(color)

def shade(cell, hexcolor):
    tcPr = cell._element.get_or_add_tcPr()
    for old in tcPr.findall(qn("w:shd")): tcPr.remove(old)
    shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), hexcolor)
    tcPr.append(shd)

def cell_borders(cell, **kw):
    tcPr = cell._element.get_or_add_tcPr()
    b = tcPr.find(qn("w:tcBorders"))
    if b is None:
        b = OxmlElement("w:tcBorders"); tcPr.append(b)
    for edge, (sz, color, val) in kw.items():
        e = OxmlElement(f"w:{edge}"); e.set(qn("w:val"), val); e.set(qn("w:sz"), str(sz)); e.set(qn("w:space"), "0"); e.set(qn("w:color"), color)
        b.append(e)

def cell_margins(cell, top=60, bottom=60, left=100, right=100):
    tcPr = cell._element.get_or_add_tcPr()
    m = OxmlElement("w:tcMar")
    for k, v in (("top", top), ("bottom", bottom), ("start", left), ("end", right), ("left", left), ("right", right)):
        e = OxmlElement(f"w:{k}"); e.set(qn("w:w"), str(v)); e.set(qn("w:type"), "dxa"); m.append(e)
    tcPr.append(m)

def table_borders(tbl, color=BORDER, sz=4):
    tblPr = tbl._element.tblPr
    b = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{edge}"); e.set(qn("w:val"), "single"); e.set(qn("w:sz"), str(sz)); e.set(qn("w:space"), "0"); e.set(qn("w:color"), color)
        b.append(e)
    tblPr.append(b)

def fix_widths(t, widths_cm):
    """Word/LibreOffice/Pages 모두 같은 열 너비를 쓰도록 고정 레이아웃 + tblGrid + 셀 너비를 함께 지정."""
    tblPr = t._element.tblPr
    lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tblPr.append(lay)
    tw = tblPr.find(qn("w:tblW"))
    if tw is None: tw = OxmlElement("w:tblW"); tblPr.append(tw)
    tw.set(qn("w:w"), str(int(sum(widths_cm) * 567))); tw.set(qn("w:type"), "dxa")
    grid = t._element.tblGrid
    for i, gc in enumerate(grid.findall(qn("w:gridCol"))):
        gc.set(qn("w:w"), str(int(widths_cm[i] * 567)))
    for i, col in enumerate(t.columns): col.width = Cm(widths_cm[i])
    for row in t.rows:
        for i, w in enumerate(widths_cm): row.cells[i].width = Cm(w)

def repeat_header(row):
    trPr = row._tr.get_or_add_trPr(); e = OxmlElement("w:tblHeader"); e.set(qn("w:val"), "true"); trPr.append(e)

def cant_split(row):
    trPr = row._tr.get_or_add_trPr(); e = OxmlElement("w:cantSplit"); e.set(qn("w:val"), "true"); trPr.append(e)

def para_fmt(p, before=0, after=4, line=1.25, keep=False, align=None, indent_cm=None):
    pf = p.paragraph_format; pf.space_before = Pt(before); pf.space_after = Pt(after); pf.line_spacing = line
    if keep: pf.keep_with_next = True
    if align is not None: p.alignment = align
    if indent_cm is not None: pf.left_indent = Cm(indent_cm)

TOKEN = re.compile(r"(\*\*.+?\*\*|`.+?`)")
def add_rich(p, text, size=10, color=TXT, bold=False):
    """**굵게**, `코드` 표기를 해석해 run으로 넣는다."""
    for part in TOKEN.split(text):
        if not part: continue
        if part.startswith("**") and part.endswith("**"):
            r = p.add_run(part[2:-2]); set_font(r, size, True, NAVY if color == TXT else color)
        elif part.startswith("`") and part.endswith("`"):
            r = p.add_run(part[1:-1]); set_font(r, size - 0.5, bold, "2B4C7E", mono=True)
        else:
            r = p.add_run(part); set_font(r, size, bold, color)
    return p

# ------------------------------------------------------------------ 문서 요소
def H(doc, level, text, new_page=None):
    if level == 1:
        # 직전 요소가 표 뒤 여백용 빈 문단이면 지움(쪽 끝에서 빈 페이지가 생기는 것 방지)
        body = doc.element.body; last = body[-2] if body[-1].tag == qn("w:sectPr") else body[-1]
        if last.tag == qn("w:p") and not "".join(last.itertext()).strip() and not last.findall(".//" + qn("w:drawing")):
            prev = last.getprevious()
            if prev is not None and prev.tag == qn("w:tbl"):
                body.remove(last)
    p = doc.add_paragraph(style=f"Heading {level}")
    if new_page or (new_page is None and level == 1):
        p.paragraph_format.page_break_before = True   # 빈 페이지가 생기지 않도록 '쪽 나눔 문단' 대신 제목에 속성으로 지정
    r = p.add_run(text)
    size = {1: 17, 2: 13, 3: 11.2}[level]; color = {1: NAVY, 2: SLATE, 3: NAVY}[level]
    set_font(r, size, True, color)
    para_fmt(p, before={1: 6, 2: 12, 3: 8}[level], after={1: 8, 2: 5, 3: 3}[level], line=1.15, keep=True)
    if level == 1:
        pPr = p._p.get_or_add_pPr(); bdr = OxmlElement("w:pBdr"); bt = OxmlElement("w:bottom")
        bt.set(qn("w:val"), "single"); bt.set(qn("w:sz"), "12"); bt.set(qn("w:space"), "4"); bt.set(qn("w:color"), TEAL); bdr.append(bt); pPr.append(bdr)
    return p

def P(doc, text, size=10, after=5, keep=False, color=TXT, align=None, indent=None):
    p = doc.add_paragraph(); add_rich(p, text, size, color); para_fmt(p, after=after, keep=keep, align=align, indent_cm=indent); return p

def B(doc, items, size=10, indent=0.4, after=2.5):
    for it in items:
        p = doc.add_paragraph(); para_fmt(p, after=after, indent_cm=indent + 0.35)
        p.paragraph_format.first_line_indent = Cm(-0.35)
        r = p.add_run("• "); set_font(r, size, True, TEAL); add_rich(p, it, size)

def T(doc, headers, rows, widths_cm, size=8.8, header_bg=NAVY, align_center_cols=(), keep_together=True, status_col=None, first_col_bold=True):
    t = doc.add_table(rows=1, cols=len(headers)); t.alignment = WD_TABLE_ALIGNMENT.CENTER; t.autofit = False
    table_borders(t)
    for i, h in enumerate(headers):
        c = t.rows[0].cells[i]; shade(c, header_bg); c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        p = c.paragraphs[0]; r = p.add_run(h); set_font(r, size, True, "FFFFFF"); para_fmt(p, after=0, line=1.0, align=WD_ALIGN_PARAGRAPH.CENTER, keep=keep_together)
    repeat_header(t.rows[0])
    for ri, row in enumerate(rows):
        cells = t.add_row().cells; cant_split(t.rows[-1])
        for i, val in enumerate(row):
            c = cells[i]; c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if ri % 2 == 1: shade(c, LIGHT)
            p = c.paragraphs[0]
            txt = "—" if val is None else str(val)
            col = TXT
            if status_col is not None and i == status_col:
                col = TEAL if txt.startswith("통과") or txt.startswith("완료") else (AMBER if txt.startswith("미달") else MUTED)
                r = p.add_run(txt); set_font(r, size, True, col)
            elif "\n" in txt:
                for li, line in enumerate(txt.split("\n")):
                    if li: p.add_run().add_break()
                    lc = TEAL if line.startswith("통과") else (AMBER if line.startswith("미달") else None)
                    if lc: r = p.add_run(line); set_font(r, size, True, lc)
                    else: add_rich(p, line, size, col, bold=(first_col_bold and i == 0))
            else:
                add_rich(p, txt, size, col, bold=(first_col_bold and i == 0))
            para_fmt(p, after=0, line=1.05, align=WD_ALIGN_PARAGRAPH.CENTER if i in align_center_cols else WD_ALIGN_PARAGRAPH.LEFT,
                     keep=(keep_together and ri < len(rows) - 1))
    fix_widths(t, widths_cm)
    for row in t.rows:
        for i, w in enumerate(widths_cm):
            cell_margins(row.cells[i], 45, 45, 80, 80)
    sp = doc.add_paragraph(); para_fmt(sp, after=4, line=1.0)
    return t

def TABLE_TITLE(doc, text):
    p = doc.add_paragraph(); r = p.add_run(text); set_font(r, 9.5, True, SLATE); para_fmt(p, before=4, after=3, keep=True)

def CALLOUT(doc, title, items, kind="interp"):
    color = TEAL if kind == "interp" else (AMBER if kind == "warn" else SLATE)
    t = doc.add_table(rows=1, cols=1); t.alignment = WD_TABLE_ALIGNMENT.CENTER; t.autofit = False
    c = t.rows[0].cells[0]; fix_widths(t, [16.4]); shade(c, LIGHT)
    cell_borders(c, left=(36, color, "single"), top=(4, LIGHT, "single"), bottom=(4, LIGHT, "single"), right=(4, LIGHT, "single"))
    cell_margins(c, 110, 110, 200, 160)
    p = c.paragraphs[0]; r = p.add_run(title); set_font(r, 10, True, color); para_fmt(p, after=4, keep=True)
    for k, it in enumerate(items):
        q = c.add_paragraph(); para_fmt(q, after=2.5, line=1.22, indent_cm=0.35, keep=(k < len(items) - 1))
        q.paragraph_format.first_line_indent = Cm(-0.35)
        if isinstance(it, tuple):
            r = q.add_run("▸ " + it[0] + "  "); set_font(r, 9.4, True, NAVY); add_rich(q, it[1], 9.4)
        else:
            r = q.add_run("• "); set_font(r, 9.4, True, color); add_rich(q, it, 9.4)
    sp = doc.add_paragraph(); para_fmt(sp, after=6, line=1.0)

def FIG(doc, png, caption, width_cm=16.2):
    if doc.paragraphs: doc.paragraphs[-1].paragraph_format.keep_with_next = True   # 그림 소개 문장이 그림과 떨어지지 않게
    p = doc.add_paragraph(); para_fmt(p, before=4, after=2, line=1.0, keep=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    p.add_run().add_picture(str(A / png), width=Cm(width_cm))
    q = doc.add_paragraph(); para_fmt(q, after=5, line=1.2, keep=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    m = re.match(r"(\[그림 [^\]]+\])\s*(.*)", caption)
    r = q.add_run(m.group(1) + " "); set_font(r, 9.6, True, NAVY)
    r = q.add_run(m.group(2)); set_font(r, 9.6, False, TXT)
    s = doc.add_paragraph(); para_fmt(s, after=3, line=1.0, keep=False, align=WD_ALIGN_PARAGRAPH.CENTER)
    r = s.add_run(f"원본: assets/{png.replace('.png', '.svg')} (벡터) · 삽입본: assets/{png} (300 DPI)"); set_font(r, 7.6, False, MUTED)

def page_break(doc):
    p = doc.add_paragraph(); p.add_run().add_break(WD_BREAK.PAGE); para_fmt(p, after=0, line=1.0)

def field(run, instr):
    f1 = OxmlElement("w:fldChar"); f1.set(qn("w:fldCharType"), "begin")
    it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = instr
    f2 = OxmlElement("w:fldChar"); f2.set(qn("w:fldCharType"), "separate")
    t = OxmlElement("w:t"); t.text = "1"
    f3 = OxmlElement("w:fldChar"); f3.set(qn("w:fldCharType"), "end")
    for e in (f1, it, f2, t, f3): run._r.append(e)

# ------------------------------------------------------------------ 숫자 포맷
def f3(x): return "—" if x is None else f"{x:.3f}"
def f4(x): return "—" if x is None else f"{x:.4f}"
def verdict(r):
    if r["auc"] is None: return "예정"
    prior = D["folds"][r["fold"]]["prior_auc"]; sd_ok = r["sd_logit_p"] >= D["adoption"]["sd_min"]
    if r["auc"] > prior and sd_ok: return "통과"
    why = []
    if r["auc"] <= prior: why.append(f"AUC {r['auc'] - prior:+.4f}")
    if not sd_ok: why.append("sd<1")
    return "미달 (" + ", ".join(why) + ")"
def run_for(platform, seed, fold):
    return next((r for r in D["runs_current"] if r["platform"] == platform and r["seed"] == seed and r["fold"] == fold), None)

# ================================================================== 문서 설정
def setup():
    doc = Document()
    sec = doc.sections[0]
    sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
    sec.top_margin, sec.bottom_margin, sec.left_margin, sec.right_margin = Cm(2.2), Cm(2.0), Cm(2.3), Cm(2.3)
    sec.header_distance, sec.footer_distance = Cm(1.0), Cm(1.0)
    st = doc.styles["Normal"]; st.font.name = LFONT; st.font.size = Pt(10)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), KFONT)
    for lvl in (1, 2, 3):
        hs = doc.styles[f"Heading {lvl}"]; hs.font.name = LFONT
        rpr = hs.element.get_or_add_rPr(); rf = rpr.find(qn("w:rFonts"))
        if rf is None: rf = OxmlElement("w:rFonts"); rpr.insert(0, rf)
        for k in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"): rf.set(qn(k), KFONT if k == "w:eastAsia" else LFONT)
        hs.paragraph_format.keep_with_next = True
    # 머리말/꼬리말 (표지 제외)
    sec.different_first_page_header_footer = True
    hp = sec.header.paragraphs[0]; hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = hp.add_run(f"KHNP 안전문화 sLLM QLoRA 중간 결과보고서  |  {D['meta']['version']}  |  기준일 {D['meta']['base_date']} KST"); set_font(r, 8, False, MUTED)
    pPr = hp._p.get_or_add_pPr(); bdr = OxmlElement("w:pBdr"); bt = OxmlElement("w:bottom")
    bt.set(qn("w:val"), "single"); bt.set(qn("w:sz"), "4"); bt.set(qn("w:space"), "3"); bt.set(qn("w:color"), BORDER); bdr.append(bt); pPr.append(bdr)
    fp = sec.footer.paragraphs[0]; fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = fp.add_run("— "); set_font(r, 8.5, False, MUTED)
    r = fp.add_run(); set_font(r, 8.5, True, NAVY); field(r, "PAGE")
    r = fp.add_run(" / "); set_font(r, 8.5, False, MUTED)
    r = fp.add_run(); set_font(r, 8.5, False, MUTED); field(r, "NUMPAGES")
    r = fp.add_run(" —"); set_font(r, 8.5, False, MUTED)
    return doc

# ================================================================== 표지 + 문서 정보
def cover(doc):
    m = D["meta"]
    for _ in range(2): para_fmt(doc.add_paragraph(), after=6)
    p = doc.add_paragraph(); r = p.add_run("중간 결과보고서  ·  " + m["version"]); set_font(r, 11, True, TEAL); para_fmt(p, after=6)
    for k, line in enumerate(["KHNP 안전문화 평가용 sLLM", "(Gemma 4 E4B) QLoRA 파인튜닝", "중간 결과보고서"]):
        p = doc.add_paragraph(); r = p.add_run(line); set_font(r, 23, True, NAVY); para_fmt(p, after=(10 if k == 2 else 0), line=1.05)
    p = doc.add_paragraph(); r = p.add_run(m["subtitle"]); set_font(r, 12.5, False, SLATE); para_fmt(p, after=4)
    p = doc.add_paragraph(); para_fmt(p, after=18)
    pPr = p._p.get_or_add_pPr(); bdr = OxmlElement("w:pBdr"); bt = OxmlElement("w:bottom")
    bt.set(qn("w:val"), "single"); bt.set(qn("w:sz"), "18"); bt.set(qn("w:space"), "1"); bt.set(qn("w:color"), TEAL); bdr.append(bt); pPr.append(bdr)
    rows = [
        ("문서 버전", f"{m['version']}  (누적 업데이트형 '살아있는 문서')"),
        ("기준일", f"{m['base_date']} ({m['timezone']})"),
        ("반영 범위", m["scope"]),
        ("모델", "Mac: mlx-community/gemma-4-E4B-it-qat-4bit  /  Colab: 1차 google/gemma-4-E4B-it(NF4), 재실행 google/gemma-4-E4B-it-qat-q4_0-unquantized (맥과 같은 QAT 가중치)"),
        ("데이터 출처", "Mac 실험 로그(R1~R28, 3-fold OOF 요약), Colab 병렬 실험 기록(S1~S9, I1~I5, QAT s0 fold_0), fp32 점수 파일 8개(그림 4·5와 OOF 수치는 실제 점수로 다시 계산해 대조)"),
        ("표기 규약", "시각은 모두 KST. 표준편차는 로그와 같게 모집단 표준편차(ddof=0). 소수점은 로그 표기 자릿수를 따름"),
        ("작성", m["author"]),
    ]
    T(doc, ["항목", "내용"], rows, [3.4, 13.0], size=9.2)
    p = doc.add_paragraph(); para_fmt(p, before=6, after=2)
    r = p.add_run("이 문서를 읽는 법"); set_font(r, 10.5, True, NAVY)
    B(doc, ["1장 요약만 읽어도 현재 상황을 알 수 있도록 성적표와 결론을 먼저 둡니다.",
            "모든 그림 바로 아래에 회색 **[그림 해석]** 상자가 있습니다. 축·색·선이 무엇을 뜻하고, 무엇을 읽어야 하는지 초급자 눈높이로 풀었습니다.",
            "낯선 용어는 마지막 **7장 기술용어 풀이**에서 ① 쉬운 비유, ② 정확한 의미, ③ 이 보고서의 실제 수치 순서로 찾을 수 있습니다."], size=9.4)

def doc_info(doc):
    H(doc, 2, "문서 정보 및 누적 업데이트 이력", new_page=True)
    P(doc, "이 보고서는 실험이 이어질 때마다 같은 틀에 결과를 덧붙이는 **누적형 문서**입니다. 버전이 올라갈 때마다 아래 이력표에 한 줄을 추가하고, '업데이트 예정 슬롯'의 상태를 바꿉니다.", 9.6)
    TABLE_TITLE(doc, "표 0-1. 누적 업데이트 이력")
    T(doc, ["버전", "날짜(KST)", "반영 범위", "주요 변경"], [(h["version"], h["date"], h["scope"], h["changes"]) for h in D["update_history"]], [1.6, 2.2, 5.6, 7.0], size=8.8)
    TABLE_TITLE(doc, "표 0-2. 향후 업데이트 예정 슬롯")
    T(doc, ["슬롯", "반영 버전", "추가될 실험·분석", "왜 필요한가", "상태"],
      [(s["slot"], s["target"], s["item"], s["why"], s["status"]) for s in D["planned_updates"]], [1.8, 1.6, 6.2, 4.8, 2.0], size=8.5, status_col=4)
    H(doc, 2, "목차", new_page=False)
    toc = ["1장. 요약 (Executive Summary)", "2장. 프로젝트 배경 및 실험 설계", "3장. 실험 진화 과정: 시행착오에서 현행 레시피까지",
           "4장. 현행 레시피(LR 2e-5, 2 Epochs) 결과 분석 (Mac)", "5장. Colab 무료 T4 병렬 실험 결과 및 환경 정렬",
           "6장. 종합 진단 및 향후 로드맵", "7장. 초급 이상 AI 활용자를 위한 기술용어 풀이"]
    for t_ in toc:
        p = doc.add_paragraph(); r = p.add_run(t_); set_font(r, 10, True, NAVY); para_fmt(p, after=2, indent_cm=0.3)
    p = doc.add_paragraph(); r = p.add_run("그림 목록"); set_font(r, 10, True, SLATE); para_fmt(p, before=8, after=2)
    figs = ["[그림 1] 전체 학습·평가 파이프라인 아키텍처", "[그림 2] Fold별 AUC 성능 비교와 점수 퍼짐(sd) 기준 달성 현황",
            "[그림 3] 검증 손실(Validation Loss) 학습 곡선 비교", "[그림 4-1] 예측 확률(p_weak)·로짓(logit p) 분포 (실제 점수 파일)",
            "[그림 4-2] 임계값에 따른 F1 변화 (임계값 스윕)", "[그림 5] 시드 간·플랫폼 간 예측 로짓 일치도 산점도", "[그림 6] Colab T4 메모리 예산: OOM 원인과 해결"]
    for t_ in figs:
        p = doc.add_paragraph(); r = p.add_run(t_); set_font(r, 9.3, False, TXT); para_fmt(p, after=1, indent_cm=0.5)

# ================================================================== 1장
def ch1(doc):
    H(doc, 1, "1장. 요약 (Executive Summary)")
    H(doc, 2, "1.1 핵심 결론")
    s0f0, s0f1, s0f2 = RUNS["R26"], RUNS["R27"], RUNS["R28"]; s1f2 = RUNS["R25"]; col = RUNS["C-S7"]; q = RUNS["C-QAT-s0f0"]
    O = D["oof_3fold"]; PO = {r["method"]: r for r in O["pooled"]}
    ep, el = PO["s0+s1 앙상블 (평균 p)"], PO["s0+s1 앙상블 (평균 logit)"]
    ens_q = next(e for e in D["colab_qat"]["ensembles_fold0"] if e["name"] == "Colab QAT s0 + Mac s0")
    ag = {a["pair"]: a for a in D["agreement"]}
    CALLOUT(doc, "핵심 결론 (2026-12-17 KST 기준, v1.1)", [
        ("① 붕괴 해소 유지:", f"현행 레시피(LR 2e-5 × 2에폭)는 이전 레시피의 '확률 붕괴'(전부 취약 또는 전부 비취약 예측)를 없앴습니다. R28(s0 fold_2)까지 완료된 Mac 실행 **6개 모두** 점수 퍼짐 sd(logit p) ≥ 1을 충족했습니다(1.184 ~ 8.147)."),
        ("② 채택 기준 (두 시드 3-fold 완성):", f"fold별 'AUC > 기준선 그리고 sd ≥ 1'을 통과한 것은 **6개 중 2개**입니다. Mac s0 fold_0(AUC {s0f0['auc']:.4f} > {D['folds']['fold_0']['prior_auc']:.4f})과 Mac s1 fold_2({s1f2['auc']:.4f} > {D['folds']['fold_2']['prior_auc']:.4f}). R28 s0 fold_2는 AUC {s0f2['auc']:.4f}로 기준선 {D['folds']['fold_2']['prior_auc']:.4f}에 −0.0043, s0 fold_1은 {s0f1['auc']:.4f}로 −0.0021 차이로 못 미쳤습니다. 두 시드 모두 '세 fold 모두 통과'는 아니며, fold_1·fold_2는 빈도사전만으로도 AUC가 0.93을 넘는 어려운 기준선입니다."),
        ("③ 3-fold OOF 합산 (n=563):", f"두 시드를 평균한 앙상블이 가장 좋습니다. 앙상블(평균 p) 합산 AUC **{ep['auc']:.4f}**(빈도사전 {PO['빈도사전']['auc']:.4f} 대비 +{O['ens_p_gain_auc']:.4f}), 합산 F1@0.5 **{ep['f1_05']:.4f}**(빈도사전 {PO['빈도사전']['f1_05']:.4f} 대비 +{O['ens_p_gain_f1']:.4f}). s0 단독 {PO['s0']['auc']:.4f}, s1 단독 {PO['s1']['auc']:.4f}보다 높습니다. fold 평균 AUC는 앙상블(평균 logit) **{O['fold_auc']['ens_logit'][3]:.4f}**이 가장 높습니다."),
        ("④ 보정 문제:", f"최적 임계는 여전히 fold마다 다릅니다(s0: fold_0 {s0f0['best_thr']:.3f}, fold_1 {s0f1['best_thr']:.3f}, fold_2 {s0f2['best_thr']:.3f}). 앙상블의 합산 최적 임계는 {ep['best_thr']:.3f}(평균 p)로 0.5에 가까워졌지만, fold 밖 임계 전이(LOFO)와 결합/보정(combine)은 아직 실행하지 않았습니다."),
        ("⑤ Colab QAT 재실행:", f"맥과 같은 QAT 가중치로 다시 돌린 Colab s0 fold_0은 AUC **{q['auc']:.4f}**(기준선 대비 +0.0183), sd {q['sd_logit_p']:.3f}로 **채택 기준을 통과**했습니다. 구 베이스(NF4, {col['auc']:.4f})보다 AUC +0.0196이지만 Mac s0({s0f0['auc']:.4f})보다는 −0.0361 낮습니다. Mac s0와의 순위 상관(Spearman)은 구 베이스 {ag['Mac s0 vs Colab 구 베이스 s0 (fold_0)']['spearman_logit']:.3f}에서 {ag['Mac s0 vs Colab QAT s0 (fold_0)']['spearman_logit']:.3f}로 올랐고, 맥 시드끼리({ag['Mac s0 vs Mac s1 (fold_0)']['spearman_logit']:.3f})보다는 낮습니다. Colab QAT + Mac s0 앙상블은 평균 logit AUC {ens_q['auc_logit']:.4f}, F1@0.5 {ens_q['f1_05']:.4f}(Mac s0 단독 {s0f0['f1_05']:.4f})입니다."),
    ], kind="summary")
    H(doc, 2, "1.2 한눈에 보는 현재 성적표")
    P(doc, "아래 표는 현행 레시피(`lr2e5e2`) 결과를 fold별로 모은 것입니다. 각 칸은 'AUC (sd)'이며, 판정은 채택 기준(AUC > 기준선 AUC, sd(logit p) ≥ 1)에 따른 것입니다. Colab 열은 QAT 베이스 재실행 결과이고, 구 베이스 결과는 5.2절에 비교 기록으로 남겼습니다.", 9.6)
    rows = []
    for f in FOLDS:
        fd = D["folds"][f]; cells = [f, f"{fd['n_attr']} / {fd['weak']}", f4(fd["prior_auc"])]
        for plat, seed in (("Mac", 0), ("Mac", 1), ("Colab", 0)):
            r = run_for(plat, seed, f)
            if r is None: cells.append("미실행")
            elif r["auc"] is None: cells.append(f"{r['id']} 예정")
            else: cells.append(f"{r['auc']:.4f} ({r['sd_logit_p']:.3f})\n{verdict(r)}")
        rows.append(cells)
    TABLE_TITLE(doc, "표 1-1. Fold별 AUC (sd) 및 채택 판정 — Mac s0 / Mac s1 / Colab QAT s0 / 기준선")
    T(doc, ["Fold", "속성 / 취약", "기준선 AUC", "Mac s0", "Mac s1", "Colab QAT s0"], rows, [1.7, 2.2, 2.2, 3.5, 3.5, 3.3], size=8.6, align_center_cols=(1, 2, 3, 4, 5))
    rows = []
    for f in FOLDS:
        fd = D["folds"][f]; c = [f, f"{fd['freq_prior_f1']:.3f} / {fd['freq_prior_tuned_f1']:.3f}"]
        for plat, seed in (("Mac", 0), ("Mac", 1), ("Colab", 0)):
            r = run_for(plat, seed, f)
            c.append("미실행" if r is None else ("예정" if r["auc"] is None else f"{r['f1_05']:.3f}  |  {r['best_f1']:.3f} @ {r['best_thr']:.3f}"))
        rows.append(c)
    TABLE_TITLE(doc, "표 1-2. 고정 임계 0.5의 micro F1  |  같은 fold에서 고른 최적 F1 @ 임계 (낙관적 참고값)")
    T(doc, ["Fold", "빈도사전 F1 / 조정", "Mac s0", "Mac s1", "Colab QAT s0"], rows, [1.7, 3.0, 3.9, 3.9, 3.9], size=8.6, align_center_cols=(1, 2, 3, 4))
    P(doc, f"**3-fold OOF 합산(n={O['n_attr']}, 취약 {O['weak']}):** 빈도사전 AUC {PO['빈도사전']['auc']:.4f} / F1@0.5 {PO['빈도사전']['f1_05']:.4f}, s0 {PO['s0']['auc']:.4f} / {PO['s0']['f1_05']:.4f}, s1 {PO['s1']['auc']:.4f} / {PO['s1']['f1_05']:.4f}, **s0+s1 앙상블(평균 p) {ep['auc']:.4f} / {ep['f1_05']:.4f}**, 앙상블(평균 logit) {el['auc']:.4f} / {el['f1_05']:.4f}. 자세한 표는 4.2절(표 4-2·4-3)에 있습니다.", 9.6)
    H(doc, 2, "1.3 채택 기준 달성 현황과 남은 핵심 과제")
    T(doc, ["구분", "내용", "상태"], [
        ("퍼짐 기준 sd ≥ 1", "Mac 6개 실행 모두 충족 (1.184 ~ 8.147). Colab QAT s0 fold_0도 1.982로 충족", "통과"),
        ("AUC > 기준선", "s0 fold_0, s1 fold_2만 충족. s0 fold_1 −0.0021, s0 fold_2 −0.0043, s1 fold_0 −0.0137, s1 fold_1 −0.0140", "미달 (일부)"),
        ("3-fold OOF 합산", f"s0+s1 앙상블(평균 p) AUC {ep['auc']:.4f}, F1@0.5 {ep['f1_05']:.4f}로 빈도사전({PO['빈도사전']['auc']:.4f} / {PO['빈도사전']['f1_05']:.4f})과 단일 시드보다 높음", "완료"),
        ("보정·임계값 편차", "최적 임계 s0 기준 fold_0 0.078 ↔ fold_1 0.993 ↔ fold_2 0.892. 고정 0.5로는 fold_1에서 빈도사전보다 낮음. LOFO·combine 미실행", "미해결"),
        ("s0 fold_2 (R28)", f"s0 3-fold 완성. AUC {s0f2['auc']:.4f} (기준선 {D['folds']['fold_2']['prior_auc']:.4f}), sd {s0f2['sd_logit_p']:.3f}", "완료 (AUC 근소 미달)"),
        ("Colab QAT 재실행", f"맥과 같은 원본 가중치 + I5 수정으로 s0 fold_0 재실행 → AUC {q['auc']:.4f}, 기준 통과. 나머지 seed × fold는 대기", "완료 (fold_0 통과)"),
    ], [3.4, 10.6, 2.4], size=8.8, status_col=2)

# ================================================================== 2장
def ch2(doc):
    H(doc, 1, "2장. 프로젝트 배경 및 실험 설계")
    H(doc, 2, "2.1 무엇을 자동화하려는가")
    P(doc, "원자력발전소에서 사건이 생기면 사건보고서가 작성됩니다. 전문가는 이 보고서를 읽고 KHNP **10원칙·40개 안전문화 속성** 각각이 이번 사건에서 '취약했는지'를 판정합니다. 이 프로젝트의 목표는 이 판정을 언어모델이 돕게 하는 것입니다.")
    B(doc, ["**입력:** 사건보고서에서 해당 속성과 관련된 문단을 골라낸 발췌(BM25 검색, 최대 2048 토큰)와 속성 질문",
            "**출력:** JSON 형식 판정 `{\"vulnerable\": true/false, \"rationale\": ..., \"evidence\": ...}`. 이 보고서의 점수는 판정 토큰(true/false)의 확률만 씁니다.",
            "**정답(골드):** `opis-gold-benchmarks` 커밋 `619ed32ee7`의 합의 라벨(확정 취약 166, 확정 비취약 796). 등급 A/B인 확정 라벨만 학습·채점에 씁니다.",
            "**범위 밖:** 근본원인·기여원인 추출은 다루지 않습니다."])
    H(doc, 2, "2.2 왜 sLLM + QLoRA인가")
    P(doc, "보고서 내용이 민감하고 비용 제약이 있어, 큰 상용 모델 대신 **개인 장비에서 돌릴 수 있는 작은 모델(sLLM)** 을 골랐습니다. 모델 전체를 다시 학습할 메모리가 없으므로, 4비트로 압축한 기본 모델은 그대로 두고 작은 보조 가중치(LoRA)만 학습하는 **QLoRA** 방식을 씁니다.")
    TABLE_TITLE(doc, "표 2-1. 두 실행 환경 비교")
    T(doc, ["항목", "Mac M2 MacBook Pro 24GB (주 실험)", "Google Colab 무료 Tesla T4 16GB (병렬 검증)"], [
        ("프레임워크", "Apple MLX (`mlx-lm` 0.32.2)", "PyTorch + CUDA + transformers / peft / bitsandbytes"),
        ("기본 모델", "`mlx-community/gemma-4-E4B-it-qat-4bit` (QAT 4bit)", "1차 `google/gemma-4-E4B-it` → NF4 / 재실행 `…-qat-q4_0-unquantized`"),
        ("연산 정밀도", "bf16", "fp16 + GradScaler (T4는 bf16 미지원)"),
        ("최대 메모리", "10.87GB (통합 메모리 24GB 중)", "peak 9.30GB (VRAM 14.6GiB 중, PLE는 CPU로)"),
        ("fold당 시간", "5시간 29분 ~ 7시간 51분 (`./run.sh all`: 학습+fp32 점수화)", "fold_0: 학습 82분 + 점수화 약 5분"),
        ("장점", "무료·로컬, 데이터가 밖으로 나가지 않음, 메모리 여유", "무료, 빠름(fold_0 기준 약 1.5시간), 맥과 독립된 재현성 확인"),
        ("단점", "느림, 노트북 잠자기·디스크 부족에 취약", "세션 끊김, 메모리 빠듯(OOM), 수치 구현 차이"),
    ], [2.6, 6.9, 6.9], size=8.6)
    H(doc, 2, "2.3 3-Fold 교차검증 데이터 구조와 채택 기준")
    P(doc, "같은 사건이 학습과 평가에 동시에 들어가지 않도록 **사건 단위**로 나눕니다. 38건 중 8건은 최종 시험(test)용으로 봉인하고, 나머지 30건을 4개 fold로 나눴습니다(fold_0·1은 8건, fold_2·3은 7건). 현재 교차검증은 fold_0~2를 쓰고 fold_3는 보류 중입니다.")
    rows = []
    for f, ncase in zip(FOLDS, (8, 8, 7)):
        fd = D["folds"][f]
        rows.append((f, ncase, fd["n_attr"], fd["weak"], f"{fd['weak']/fd['n_attr']*100:.1f}%", fd["train_examples"], f"{fd['iters']} / {fd['updates']}", f4(fd["prior_auc"]), f"{fd['freq_prior_f1']:.3f}"))
    TABLE_TITLE(doc, "표 2-2. Fold별 데이터와 기준선")
    T(doc, ["Fold", "사건", "평가 속성", "골드 취약", "취약 비율", "학습 예시", "iter / 갱신(2에폭)", "기준선 AUC", "빈도사전 F1"], rows,
      [1.5, 1.1, 1.7, 1.7, 1.7, 1.7, 2.6, 2.1, 2.1], size=8.5, align_center_cols=tuple(range(1, 9)))
    P(doc, "**채택 기준**은 두 가지를 동시에 봅니다.", 10, after=2)
    B(doc, ["**AUC > 기준선(사전 AUC):** '과거 사건에서 이 속성이 얼마나 자주 취약했나'라는 빈도만으로 매긴 순위(빈도사전)보다 모델의 순위가 나아야 합니다. 모델이 사건 내용을 실제로 읽고 있다는 증거입니다.",
       "**sd(logit p) ≥ 1:** 모델 점수가 충분히 넓게 퍼져 있어야 합니다. 점수가 0.45~0.54처럼 한곳에 몰리면(R20, sd 0.064) 순위가 좋아도 임계값 하나로 취약/비취약을 가를 수 없습니다."])
    FIG(doc, "fig1_pipeline.png", "[그림 1] 전체 학습·평가 파이프라인 아키텍처 (데이터 준비 → QLoRA 학습 → fp32 점수화·평가·채택 판정)")
    CALLOUT(doc, "[그림 해석]  그림 1. 파이프라인 한눈에 보기", [
        ("읽는 순서:", "위에서 아래로 세 줄(①→②→③)이며, 각 줄은 왼쪽에서 오른쪽으로 진행합니다. 색은 역할을 뜻합니다. 남색·파랑 = 데이터와 평가, 청록 = 학습 장비, 주황 = 합격선(채택 기준), 흰 상자 = 공통 설정 또는 다음 단계."),
        ("① 데이터 준비:", "골드 라벨이 붙은 사건보고서를 사건 단위로 3개 fold로 나누고, 속성마다 관련 문단을 BM25로 골라 2048 토큰 안에 담습니다. 학습 때와 추론 때 발췌 방식을 똑같이 맞춘 것이 중요합니다(R9에서 학습 발췌에 정답 문단을 넣어 '정답이 새는' 문제를 고쳤습니다)."),
        ("② 학습:", "Mac과 Colab은 **같은 데이터·같은 하이퍼파라미터**(가운데 흰 상자)를 쓰고 장비와 기본 모델 파일만 다릅니다. 그래서 두 결과를 비교하면 '레시피 자체의 효과'와 '장비·구현 차이'를 구분할 수 있습니다."),
        ("③ 평가:", "글을 생성하지 않고, 모델이 다음 토큰으로 'true'와 'false'를 낼 로그확률 차이(logit)를 fp32로 계산해 취약 확률 p_weak를 얻습니다. 이 점수로 AUC·F1·최적 임계·sd를 구하고 주황 상자의 두 조건을 모두 넘으면 채택입니다."),
        ("현재 위치:", "오른쪽 아래 흰 상자 중 3-fold OOF 합산과 두 시드 앙상블은 v1.1에서 끝났습니다(4.2절). 남은 것은 앙상블의 fold 밖 임계 전이(LOFO)·보정 판단과 test 8건 1회 채점입니다."),
    ])

# ================================================================== 3장
def ch3(doc):
    H(doc, 1, "3장. 실험 진화 과정: 시행착오에서 현행 레시피까지")
    P(doc, "현행 레시피는 처음부터 정해진 것이 아니라 28번의 실행(R1~R28)을 거치며 문제를 하나씩 찾아 고친 결과입니다. 이 장은 그 과정을 '무엇이 잘못됐고, 왜 그랬고, 어떻게 고쳤나'의 이야기로 정리합니다.")
    H(doc, 2, "3.1 이야기로 보는 8단계")
    story = [
        ("1막 · '손실은 내려가는데 아무것도 못 맞힌다' (R1–R3).", "공식 가이드대로 학습률 2e-4로 2에폭 학습하자 검증 손실이 1.135 → 0.504로 보기 좋게 내려갔습니다. 그런데 실제로 판정을 시키니 **취약 예측이 0개, micro F1 0.000**이었습니다. 원인을 파 보니 답안의 대부분이 긴 사유·근거 문장이라, 정작 중요한 판정 토큰은 **손실의 약 1%** 밖에 차지하지 않았습니다. 모델은 '문장 베껴 쓰기'만 열심히 배운 셈입니다. 교훈: 검증 손실 하락은 성공 신호가 아닙니다."),
        ("2막 · 채점 방식 바꾸기 (R4–R6).", "생성된 글 대신 판정 토큰 확률 p_weak로 채점하기 시작했습니다. 그러자 v1 어댑터도 순위(AUC 0.7543)는 어느 정도 있었고, 아무것도 학습하지 않은 기본 모델은 생성 F1 0.569 / AUC 0.7687이었습니다. 다만 fold_0에서 고른 임계 0.9603을 test에 쓰자 통하지 않았습니다. 여기서 '순위(AUC)'와 '임계값(보정)'을 따로 봐야 한다는 원칙이 생겼습니다."),
        ("3막 · 확률이 바닥에 눌리다 (R7–R10).", "답을 짧게 하고 취약 예시를 늘리고 판정 토큰 가중을 16으로 올렸습니다. 학습 발췌에 정답 문단이 새던 문제도 고쳐 부분집합 AUC가 0.8201 → 0.8633으로 올랐습니다. 하지만 p_weak가 대부분 약 0.1 아래로 눌려 **임계 0.5에서는 F1 = 0** 이었습니다. 원인은 손실을 '답 길이'로 나누는 기본 구현이었습니다. 짧은 비취약 답(18토큰)은 판정 토큰의 실효 가중이 0.889인데 긴 취약 답(195토큰)은 0.085라서, 모델은 '취약 확률은 원래 약 0.084'라고 배웠습니다(계산값 0.0843)."),
        ("4막 · 균형 판정 손실 (R11–R12).", "손실을 '판정 외 토큰의 평균 + 2 × 판정 토큰'으로 바꿔 답 길이와 무관하게 만들었습니다(balanced decision loss). fold_0 AUC 0.9031, test micro F1 0.651로 처음으로 조정 빈도사전(0.563)을 넘었습니다."),
        ("5막 · 학습률을 낮춰 안정화 (R13–R15).", "체크포인트마다 판정 편향이 흔들려 학습률을 5e-5 → 3e-5로 낮췄습니다(V=31). fold_0 F1@0.5 0.748 / AUC 0.8965, test 0.675 / 0.9137로 그때까지 최고였습니다."),
        ("6막 · 교차검증의 충격 (R16–R17).", "같은 설정을 fold_1·fold_2에 적용하자 **거의 전부를 취약으로 예측**했습니다(F1 0.228 / 0.263, 빈도사전보다 낮음). bf16 출력층 때문에 로짓이 0.125 간격 격자에 놓이는 문제를 발견해 fp32 점수화(`SCORE_FP32`)를 도입했지만, AUC는 거의 그대로였습니다. 정밀도 문제가 아니라 **어댑터 자체가 학습 사전(취약 비율)으로 무너진 것**이었습니다."),
        ("7막 · 시드를 바꿔 보다 (R18–R22).", "SEED=1로 다시 학습하자 fold_1·fold_2 AUC가 0.9052 / 0.9128로 회복됐지만, 이번엔 fold_0 s1의 p가 0.449~0.538에 몰렸습니다(sd 0.064). 시드 앙상블·표준화도 효과가 없었습니다. 결론은 '시드 운'이 아니라 **덜 학습되어 점수 퍼짐이 좁은 레시피 불안정**이었고, 이때 sd(logit p) ≥ 1 기준이 도입됐습니다."),
        ("8막 · 현행 레시피 (R23–R28).", "학습률을 2e-5로 더 낮추고 에폭을 2로 늘려 '천천히 오래' 학습하게 했습니다. 전부 취약/전부 비취약 붕괴가 사라지고 6개 실행 모두 sd ≥ 1을 넘었습니다. 새로 드러난 과제는 fold마다 최적 임계가 반대로 가는 **보정 편차**입니다(4장). R28로 s0의 3-fold가 채워진 뒤 3-fold OOF를 합산하니, 두 시드 앙상블(평균 p)이 합산 AUC 0.8883, F1@0.5 0.6641로 단일 시드와 빈도사전을 모두 넘었습니다."),
    ]
    for t_, body in story:
        p = doc.add_paragraph(); para_fmt(p, after=5, line=1.28)
        r = p.add_run(t_ + " "); set_font(r, 10, True, NAVY); add_rich(p, body, 10)
    TABLE_TITLE(doc, "표 3-1. 단계별 변경·결과·교훈 요약 (data/report_data.json → history_phases)")
    T(doc, ["단계", "실행", "무엇을 바꿨나", "결과", "교훈"], [(h["phase"], h["runs"], h["change"], h["result"], h["lesson"]) for h in D["history_phases"]],
      [2.6, 1.5, 3.9, 4.6, 3.8], size=8.0, keep_together=False)
    H(doc, 2, "3.2 레시피별 Fold 성능 비교")
    P(doc, "아래 그림은 같은 3개 fold에서 이전 레시피(LR 3e-5, 1에폭)와 현행 레시피(LR 2e-5, 2에폭)를 시드별로 비교합니다. 위 그래프(a)는 순위 성능(AUC), 아래 그래프(b)는 점수 퍼짐(sd)입니다.")
    FIG(doc, "fig2_auc_by_fold.png", "[그림 2] Fold별 AUC 성능 비교 및 기준선 달성 현황 (a) AUC, (b) sd(logit p) 퍼짐 기준", width_cm=12.6)
    leg = D["legacy_by_fold"]
    CALLOUT(doc, "[그림 해석]  그림 2. 레시피가 바뀌며 무엇이 좋아졌나", [
        ("축과 색:", "(a)의 세로축은 AUC(0.75부터 시작하도록 잘라 차이를 키웠습니다), 막대 아래 숫자가 실제 AUC입니다. 주황 점선이 각 fold의 기준선(빈도사전 AUC)이고 ✓는 기준선을 넘었다는 뜻입니다. 연한 회색 두 막대는 이전 레시피, 진한 파랑·남색은 현행 레시피, 빗금 청록은 Colab QAT 베이스, 옅은 격자 청록은 Colab 구 베이스(NF4)입니다. v1.0에서 비어 있던 fold_2의 Mac s0 자리(R28)가 채워졌습니다."),
        ("이전 레시피의 문제:", f"연한 막대를 보면 같은 레시피인데 시드에 따라 결과가 크게 갈립니다. s0는 fold_0에서 {leg['lr3e5 s0']['auc'][0]:.3f}로 좋지만 fold_2에서 {leg['lr3e5 s0']['auc'][2]:.3f}로 무너졌고, s1은 반대로 fold_0이 {leg['lr3e5 s1']['auc'][0]:.3f}로 낮습니다. (b)에서 이 막대들 대부분이 주황 음영(sd < 1) 안에 있다는 것이 핵심입니다. 점수가 한곳에 몰린 '붕괴' 상태였다는 뜻입니다."),
        ("현행 레시피의 개선:", "진한 막대는 (b)에서 모두 sd = 1 선 위에 있습니다(1.18~8.15). 즉 모든 실행이 취약/비취약을 넓게 벌려 놓습니다. (a)에서도 fold_1·fold_2의 AUC가 이전보다 올라 기준선 근처(0.92~0.94)까지 왔습니다."),
        ("기준선 통과:", f"Mac 기준선을 넘은 막대(✓)는 fold_0의 Mac s0({RUNS['R26']['auc']:.3f})와 fold_2의 Mac s1({RUNS['R25']['auc']:.3f})뿐입니다. R28(fold_2 Mac s0, {RUNS['R28']['auc']:.3f})은 기준선 {D['folds']['fold_2']['prior_auc']:.4f}에 0.0043 모자랍니다. fold_0의 Colab QAT s0({RUNS['C-QAT-s0f0']['auc']:.3f})는 기준선을 넘어 ✓가 붙었습니다. fold_1은 Mac s0({RUNS['R27']['auc']:.3f})이 기준선 {D['folds']['fold_1']['prior_auc']:.4f}에 거의 닿았지만 0.0021 모자랍니다. fold_1·fold_2는 취약 비율이 낮아(11.8%, 15.1%) 빈도사전만으로도 AUC가 0.93 이상 나오는 '어려운 상대'입니다."),
        ("시드 영향과 앙상블:", "fold_0의 s0와 s1 차이(0.897 vs 0.829), fold_2의 s0와 s1 차이(0.934 vs 0.944)처럼 같은 레시피에서도 시드 영향이 남아 있습니다. 두 시드 × 3 fold가 모두 채워졌으므로, 시드 영향을 줄이는 방법으로 두 시드 평균 앙상블을 3-fold OOF로 비교했습니다(4.2절)."),
    ])

# ================================================================== 4장
def ch4(doc):
    H(doc, 1, "4장. 현행 레시피(LR 2e-5, 2 Epochs) 결과 분석 (Mac)")
    rc = D["recipe"]
    H(doc, 2, "4.1 현행 레시피 설정")
    T(doc, ["항목", "값"], [
        ("프로파일 / 이름", f"`{rc['profile']}` / `RUN_TAG=lr2e5e2s{{시드}}`"),
        ("학습률 / 에폭", f"{rc['lr']} / {rc['epochs']} 에폭"),
        ("손실", rc["loss"]), ("LoRA", rc["lora"]), ("입력 길이 / 배치", f"max_seq {rc['max_seq']} / 유효 배치 {rc['effective_batch']}"),
        ("학습률 스케줄", rc["schedule"]), ("저장 / 검증", rc["save_eval"]), ("점수화", rc["scoring"]),
    ], [3.4, 13.0], size=8.8)
    H(doc, 2, "4.2 실행별 상세 결과 (s1: R23~R25, s0: R26~R28)와 3-fold OOF 합산")
    rows = []
    for rid in ("R23", "R24", "R25", "R26", "R27", "R28"):
        r = RUNS[rid]; fd = D["folds"][r["fold"]]
        if r["auc"] is None:
            rows.append((rid, f"s{r['seed']}", r["fold"], "—", f4(fd["prior_auc"]), "—", "—", "—", "—", "예정")); continue
        rows.append((rid, f"s{r['seed']}", r["fold"], f4(r["auc"]), f4(fd["prior_auc"]),
                     f"{r['f1_05']:.3f}\nP {r['precision']:.3f} / R {r['recall']:.3f}", f"{r['best_f1']:.3f} @ {r['best_thr']:.4f}",
                     f"{r['sd_logit_p']:.3f}", f"{r['pred_weak']} / {fd['weak']}", verdict(r)))
    TABLE_TITLE(doc, "표 4-1. 현행 레시피 실행별 결과 (fp32 점수, sd는 모집단 표준편차)")
    T(doc, ["ID", "시드", "Fold", "AUC", "기준선", "F1@0.5 (P / R)", "최적 F1 @ 임계", "sd", "취약 예측/골드", "판정"], rows,
      [1.0, 0.9, 1.3, 1.4, 1.4, 3.2, 2.5, 1.2, 1.6, 2.1], size=7.9, align_center_cols=tuple(range(0, 9)), status_col=9)
    pool = D["pooled_s1"]
    r28 = RUNS["R28"]
    P(doc, f"**R28 (s0 fold_2, {r28['date_kst']} KST, {r28['duration']}):** AUC **{r28['auc']:.4f}**(사전 {D['folds']['fold_2']['prior_auc']:.4f}, −0.0043)로 AUC 기준은 근소하게 미달이고, sd {r28['sd_logit_p']:.3f}으로 퍼짐 기준은 충족합니다. F1@0.5 {r28['f1_05']:.3f}(P {r28['precision']:.3f} / R {r28['recall']:.3f}, TP {r28['tp']} / FP {r28['fp']} / FN {r28['fn']})는 빈도사전 {D['folds']['fold_2']['freq_prior_f1']:.3f}와 거의 같고 조정 빈도사전 {D['folds']['fold_2']['freq_prior_tuned_f1']:.3f}보다 낮습니다. 최적 임계 {r28['best_thr']:.4f}(F1 {r28['best_f1']:.4f})는 fold_1(0.9932)과 같은 '높은 임계' 방향입니다. 같은 fold의 s1(R25)은 AUC {RUNS['R25']['auc']:.4f}, F1@0.5 {RUNS['R25']['f1_05']:.3f}이었고, 두 시드 앙상블의 fold_2 AUC는 0.9463으로 두 시드 각각과 사전보다 높습니다.", 9.8)
    P(doc, f"**s1 3-fold 합산(R23+R24+R25, {pool['n_attr']}속성 / 취약 {pool['weak']}):** AUC {pool['auc']:.4f}(기준 {pool['prior_auc']:.3f}), F1@0.5 {pool['f1_05']:.3f}(빈도사전 {pool['freq_prior_f1']:.3f}, 조정 {pool['freq_prior_tuned_f1']:.3f}). 이전 어댑터들의 합산(AUC 0.7817 / 0.6646)보다 크게 좋아졌습니다. 다만 '다른 두 fold에서 고른 임계를 나머지 fold에 적용'(LOFO)하면 합산 F1이 {pool['lofo_threshold_f1']:.3f}로 떨어집니다. fold_1의 최적 임계(0.9942)가 끌어올린 임계를 fold_0(최대 p 0.663)에 적용하면 취약 예측이 0개가 되기 때문입니다.", 9.8)
    O = D["oof_3fold"]; FA = O["fold_auc"]
    H(doc, 3, "4.2.1 3-fold OOF 합산 (n=563)")
    P(doc, "R28로 s0의 3-fold가 채워져 두 시드 모두 3-fold OOF를 만들 수 있게 됐습니다. 각 fold 모델이 학습에 쓰지 않은 fold에 낸 예측을 이어 붙인 것이 OOF이며, 세 fold를 합쳐 563속성(취약 111)입니다. 앙상블(평균 p)은 두 시드의 p_weak 평균, 앙상블(평균 logit)은 두 시드 logit의 평균입니다. 아래 수치는 박스에서 fp32 점수 파일 6개로 다시 계산해 실험 기록과 일치함을 확인했습니다.", 9.8)
    names = [("prior", "빈도사전"), ("s0", "Mac s0"), ("s1", "Mac s1"), ("ens_p", "앙상블 (평균 p)"), ("ens_logit", "앙상블 (평균 logit)")]
    rows = []
    for i, lab in enumerate(["fold_0 (196/62)", "fold_1 (195/23)", "fold_2 (172/26)", "fold 평균"]):
        best = max(FA[k][i] for k, _ in names[1:])
        rows.append(tuple([lab] + [(f"**{FA[k][i]:.4f}**" if (k != "prior" and abs(FA[k][i] - best) < 1e-9) else f"{FA[k][i]:.4f}") for k, _ in names]))
    TABLE_TITLE(doc, "표 4-2. fold별 AUC — 빈도사전 / s0 / s1 / 두 시드 앙상블")
    T(doc, ["fold (속성/취약)"] + [n for _, n in names], rows, [3.4, 2.6, 2.6, 2.6, 2.6, 2.6], size=8.4, align_center_cols=(1, 2, 3, 4, 5))
    rows = []
    for r in O["pooled"]:
        rows.append((r["method"], f"{r['auc']:.4f}", f"{r['f1_05']:.4f}", f"{r['precision']:.3f} / {r['recall']:.3f}", str(r["pred_weak"]), f"{r['best_f1']:.4f} @ {r['best_thr']:.4f}"))
    TABLE_TITLE(doc, f"표 4-3. 3-fold 합산 OOF (n={O['n_attr']}, 취약 {O['weak']})")
    T(doc, ["방법", "합산 AUC", "F1@0.5", "P / R", "취약 예측", "합산 최적 F1 @ 임계 (낙관적)"], rows, [4.2, 2.0, 2.0, 2.6, 2.0, 3.6], size=8.4, align_center_cols=(1, 2, 3, 4, 5))
    PO = {r["method"]: r for r in O["pooled"]}; ep = PO["s0+s1 앙상블 (평균 p)"]; el = PO["s0+s1 앙상블 (평균 logit)"]
    B(doc, [f"**앙상블 효과:** 두 시드를 평균(평균 p)하면 합산 AUC가 s0 {PO['s0']['auc']:.4f}, s1 {PO['s1']['auc']:.4f}에서 **{ep['auc']:.4f}**으로 오르고, F1@0.5도 약 0.64에서 **{ep['f1_05']:.4f}**로 오릅니다. 빈도사전 대비 합산 AUC +{O['ens_p_gain_auc']:.4f}, 합산 F1@0.5 +{O['ens_p_gain_f1']:.4f}입니다.",
            f"**평균 방식:** 합산 AUC는 평균 p({ep['auc']:.4f})가 평균 logit({el['auc']:.4f})보다 높고, fold 평균 AUC는 평균 logit({FA['ens_logit'][3]:.4f})이 가장 높습니다. F1@0.5는 두 방식 모두 {ep['f1_05']:.4f}입니다.",
            f"**fold별:** 앙상블이 기준선을 넘은 fold는 fold_2(평균 p {FA['ens_p'][2]:.4f} > 0.9384)뿐이고, fold_1은 {FA['ens_p'][1]:.4f}로 기준선 0.9354에 못 미칩니다. fold_0에서는 평균 p 앙상블({FA['ens_p'][0]:.4f})이 s0 단독({FA['s0'][0]:.4f})보다 낮은데, s1 fold_0(AUC {FA['s1'][0]:.4f})이 약하기 때문입니다. 평균 logit 앙상블은 fold_0에서 {FA['ens_logit'][0]:.4f}로 s0 단독과 비슷합니다.",
            f"**임계:** 앙상블의 합산 최적 임계는 {ep['best_thr']:.4f}(평균 p)로 0.5에서 멀지 않고, 고정 0.5의 F1 {ep['f1_05']:.4f}도 합산 최적 {ep['best_f1']:.4f}과 차이가 작습니다. 다만 앙상블은 학습을 두 번 해야 하고, 앙상블의 LOFO 임계 전이와 결합/보정(combine)은 아직 실행하지 않았으므로 채택 여부는 사용자 판단이 필요합니다.",
            f"**최적 임계 표기:** {O['threshold_note']}."])
    H(doc, 2, "4.3 학습 안정성과 검증 손실 추이")
    P(doc, "검증 손실은 '학습이 정상적으로 진행되는가'를 보는 건강검진용 지표입니다. 1막에서 배웠듯 판정 품질을 직접 말해 주지는 않으므로, AUC·sd와 함께 봅니다.")
    FIG(doc, "fig3_val_loss.png", "[그림 3] 검증 손실(Validation Loss) 학습 곡선 비교 — (a) Mac s0 fold_0·fold_1·fold_2(+ s1 참고), (b) Colab s0 fold_0 QAT vs 구 베이스", width_cm=14.2)
    r26, r27, c7 = RUNS["R26"], RUNS["R27"], RUNS["C-S7"]
    CALLOUT(doc, "[그림 해석]  그림 3. 학습 곡선에서 읽을 것", [
        ("축:", "가로축은 학습 반복(iter, 예시 1개 처리 = 1 iter), 세로축은 검증 데이터에서 잰 균형 판정 손실(낮을수록 정답을 잘 맞힘)입니다. 점선 세로줄은 1에폭이 끝나는 지점(fold_0 272, fold_1 328, fold_2 340)이고, 주황 원은 최저점입니다."),
        ("Mac s0 fold_0 (남색):", f"iter 96에서 최저 {min(r26['val_loss']['values']):.3f}를 찍은 뒤 2에폭에 들어가며 계속 올라 최종 {r26['val_loss']['values'][-1]:.3f}가 됩니다. 전형적인 **과적합(학습 데이터를 외우기 시작)** 신호입니다. 그런데도 이 실행의 AUC는 {r26['auc']:.4f}로 가장 좋습니다. 손실이 오른 이유는 정답을 못 맞혀서라기보다, 틀린 몇 개에 대해 지나치게 확신(p≈0 또는 1)해서 벌점이 커졌기 때문으로 해석됩니다(그림 4-1의 과신 분포와 같은 현상)."),
        ("Mac s0 fold_1 (청록):", f"288까지 내려간 뒤 384~576에서 1.78~1.92로 살짝 오르고, 마지막에 {r27['val_loss']['values'][-1]:.3f}로 최저가 됩니다. 과적합 신호가 약하고 안정적입니다. 이 실행은 12-16 디스크 부족으로 iter 288에서 멈췄다가 처음부터 다시 돌렸는데, 288까지의 값이 첫 실행과 똑같아 재현성도 확인됐습니다."),
        ("Mac s0 fold_2 (주황, R28):", f"288(3.074)과 480(2.340)에서 튀었지만 마지막 iter 680에서 {RUNS['R28']['val_loss']['values'][-1]:.3f}로 최저가 됩니다. 같은 fold의 s1(R25)처럼 끝부분의 2에폭 과적합 신호는 없습니다."),
        ("s1 얇은 점선(참고):", "같은 레시피라도 시드에 따라 곡선 모양이 꽤 다릅니다(s1 fold_0은 384에서 4.908로 급등했다가 끝에서 2.516으로 내려감). 곡선 한 개만 보고 레시피를 판단하면 안 되는 이유입니다."),
        ("Colab (b):", f"QAT 베이스(실선)는 iter 0에서 {RUNS['C-QAT-s0f0']['val_loss']['values'][0]:.4f}로 시작해 288에서 최저 {min(RUNS['C-QAT-s0f0']['val_loss']['values']):.4f}, 480에서 {RUNS['C-QAT-s0f0']['val_loss']['values'][-1]:.4f}입니다. 구 베이스(점선)는 iter 0 {c7['val_loss']['values'][0]:.4f}, 288 최저 {min(c7['val_loss']['values']):.4f}, 480 {c7['val_loss']['values'][-1]:.4f}입니다(둘 다 544 최종값은 로그에 없음). 두 곡선 모두 '중간 최저 → 2에폭에서 조금 상승' 모양이고, QAT 쪽이 처음부터 낮고 상승 폭도 작습니다. 시작값부터 다르므로(Mac s0 fold_0 4.553) 플랫폼 사이의 **절대값은 비교하지 않고 모양만** 비교합니다. Colab은 검증 196개 전체로 잽니다."),
        ("실무적 의미:", "2에폭 후반 과적합이 있으므로, 중간 체크포인트(ck288, ck480)가 덜 과신하는지 확인해 볼 가치가 있습니다(선택 과제)."),
    ])
    H(doc, 2, "4.4 확률 분포와 보정(Calibration) 문제")
    P(doc, "AUC가 0.89~0.93으로 높은데 왜 임계 0.5의 F1은 낮을까요? 비유하자면, AUC는 '키 순서대로 줄 세우기'를 얼마나 잘하는지이고, 임계값은 '몇 cm부터 농구부에 뽑을지' 선을 긋는 일입니다. 줄은 잘 세웠는데(높은 AUC) 반마다 자의 눈금이 다르면(보정 불일치), 같은 선(0.5)을 그어도 어떤 반은 너무 많이, 어떤 반은 너무 적게 뽑힙니다.")
    B(doc, [f"**fold_0 s0 (R26):** 모델이 '비취약' 쪽으로 강하게 확신합니다. p < 0.01인 속성이 121개, p > 0.99가 23개이고 logit 평균이 −6.73입니다. 골드 취약 62개 중 18개가 p < 0.5에 남아 있어, 이들을 조금이라도 더 잡으려고 최적 임계가 **{r26['best_thr']:.4f}**까지 내려갑니다.",
       f"**fold_1 s0 (R27):** 반대로 취약 쪽 점수가 부풀어 있습니다. 골드 취약은 23개뿐인데 p ≥ 0.5가 55개입니다(TP 20 / FP 35 / FN 3). 최적 임계는 **{r27['best_thr']:.4f}**로 올라가야 합니다.",
       "**왜 fold마다 다른가:** fold별 취약 비율이 31.6% / 11.8% / 15.1%로 크게 다르고, 어댑터는 학습한 fold들의 분포에 맞춰 점수의 '영점'을 잡습니다. R21에서도 이 취약 비율 차이가 임계 전이를 깨뜨린다고 기록했습니다.",
       f"**fold_2 s0 (R28):** 골드 취약 26개인데 p ≥ 0.5가 42개입니다(TP 21 / FP 21 / FN 5). 최적 임계는 **{RUNS['R28']['best_thr']:.4f}**로, fold_1과 같은 방향으로 높습니다.",
       "**OOF 합산 결과:** 3-fold OOF 합산에서 두 시드 앙상블(평균 p)은 고정 0.5에서 F1 0.6641로 빈도사전 0.5635를 넘었습니다(4.2.1절). 결합/보정(combine, 예: 로지스틱 회귀 LR[logit p, logit prior])은 현행 레시피에서 아직 실행하지 않았습니다. 이전 레시피에서 이 결합은 합산 F1 0.680으로 빈도사전 0.564를 넘었습니다(R17)."])
    FIG(doc, "fig4_score_distribution.png", "[그림 4-1] 예측 확률(p_weak, 위) 및 로짓(logit p, 아래) 분포 비교 — 실제 fp32 점수 파일 기반")
    CALLOUT(doc, "[그림 해석]  그림 4-1. 점수 분포로 보는 과신과 보정 편차", [
        ("구성:", "네 열은 Mac s0 fold_0(R26), Mac s0 fold_1(R27), Mac s0 fold_2(R28), Colab QAT s0 fold_0입니다. 위 줄은 취약 확률 p_weak(0~1), 아래 줄은 같은 점수를 logit(−∞~+∞)으로 펼친 것입니다. 막대는 쌓은 히스토그램이며 파랑 = 골드 비취약, 주황 = 골드 취약입니다. 회색 점선은 고정 임계 0.5(logit 0), 청록 실선은 그 fold에서 F1이 가장 높았던 임계입니다."),
        ("왼쪽 열 (Mac s0 fold_0):", "p가 0과 1 양 끝에 몰린 'U자' 분포입니다. 모델이 매우 확신에 차 있다는 뜻입니다. logit 그림을 보면 −18부터 +9까지 넓게 퍼져 sd = 8.147입니다. 골드 취약 62개 중 18개가 0선(=p 0.5) 왼쪽에 있고, 그중 6개는 logit −5 ~ 0 구간에 있습니다. 선을 왼쪽(최적 0.078 = logit 약 −2.5)으로 옮기면 이 중 일부를 더 잡을 수 있습니다."),
        ("가운데 열 (Mac s0 fold_1):", "비취약 대부분은 0 근처에 잘 모였지만, p 0.5~0.99 구간에 골드 비취약 25개(가짜 취약)가 섞여 있습니다. 반면 골드 취약 23개 중 17개는 p ≥ 0.99에 몰려 있어, 선을 0.993까지 올리면 가짜 취약이 많이 빠집니다. 왼쪽 열과 **정반대 방향**의 보정 문제입니다."),
        ("셋째 열 (Mac s0 fold_2, R28):", "p < 0.01인 속성이 70개, p > 0.99가 17개인 양 끝 몰림 분포입니다(sd 3.770, logit 범위 −6.4 ~ 7.0). 골드 취약 26개 중 13개가 p ≥ 0.99에 있지만, p 0.5~0.99 구간에 골드 비취약 17개(가짜 취약)가 섞여 있어 선을 0.892까지 올려야 F1이 가장 높습니다. fold_1과 같은 방향의 보정 문제입니다."),
        ("오른쪽 열 (Colab QAT s0 fold_0):", "분포가 0.03~1.0에 퍼지고 양 끝 몰림이 약합니다(sd 1.982). 맥 s0보다 '덜 확신'하는 모델이며, 0.5 기준으로는 취약 62개 중 37개를 잡습니다(재현율 0.597, 구 베이스 0.516). 최적 임계 0.266이 0.5보다 낮은 것도 이 때문입니다."),
        ("핵심 메시지:", "네 모델 모두 주황이 오른쪽에, 파랑이 왼쪽에 모이는 경향(=좋은 순위, 높은 AUC)은 분명합니다. 문제는 '어디에 선을 긋느냐'가 모델·fold마다 다르다는 것이며, 이것이 보정(calibration) 과제입니다."),
    ])
    FIG(doc, "fig4b_threshold_sweep.png", "[그림 4-2] 임계값에 따른 micro F1 변화 (임계값 스윕) — 최적 임계가 fold마다 반대 방향")
    CALLOUT(doc, "[그림 해석]  그림 4-2. 선을 어디에 그어야 할까", [
        ("축:", "가로축은 판정 임계값입니다. 0.01과 0.99 같은 양 끝 차이를 잘 보이도록 logit 눈금을 써서 가운데(0.5)는 좁게, 양 끝은 넓게 그렸습니다. 세로축은 그 임계로 판정했을 때의 micro F1이고, 점은 각 곡선의 최고점입니다."),
        ("남색(Mac s0 fold_0):", "0.005~0.8 사이에서 F1 0.72~0.76으로 평평하게 높고, 0.9에서 0.68로 떨어집니다. 최고점은 0.078이지만 0.5에서도 0.740이라 선 위치에 덜 민감한 '관대한' 모델입니다."),
        ("청록 실선·점선(fold_1, s0와 s1):", "0.5에서는 0.51 부근에 머물다가 0.95~0.995 구간에서 0.64~0.69로 올라가고, 최고점은 0.993~0.994입니다. 두 시드 곡선이 거의 겹쳐, 이 보정 편향이 시드 우연이 아니라 fold_1의 체계적 특성임을 보여 줍니다."),
        ("주황(Mac s0 fold_2, R28):", "0.5에서는 0.618이고 0.85~0.97 구간에서 0.69~0.71로 올라가 최고점은 0.892입니다. fold_1보다는 완만하지만 같은 '높은 임계' 방향입니다."),
        ("파랑 일점쇄선(Colab QAT)·회색 점선(Colab 구 베이스):", "Colab QAT는 0.27 부근에서 최고(0.692), 구 베이스는 0.35 부근에서 최고(0.711)이고 둘 다 0.9 이후 급격히 떨어집니다. 맥 모델들과 또 다른 모양입니다."),
        ("결론:", "모든 fold에 맞는 하나의 고정 임계는 없습니다. 주황 세로선(0.5)은 fold_0에서는 괜찮지만 fold_1에서는 최고점보다 F1이 약 0.18 낮습니다. 그래서 다음 단계는 임계를 '고르는' 것이 아니라 점수 자체를 fold 밖 데이터로 '보정'하는 것입니다. 참고로 같은 fold에서 고른 최적값은 그 fold를 이미 본 값이라 실제보다 낙관적입니다."),
    ])
    H(doc, 2, "4.5 시드 간 재현성")
    ag = {a["pair"]: a for a in D["agreement"]}
    rows = [(a["pair"], a["n"], f"{a['pearson_logit']:.4f}", f"{a['spearman_logit']:.4f}", f"{a['agree_05']*100:.1f}%") for a in D["agreement"]]
    TABLE_TITLE(doc, "표 4-4. 속성 단위 예측 일치도 ((사건, 속성)으로 맞춘 같은 항목 비교)")
    T(doc, ["비교", "n", "Pearson (logit p)", "Spearman (logit p)", "0.5 판정 일치율"], rows, [6.2, 1.2, 3.0, 3.0, 3.0], size=8.6, align_center_cols=(1, 2, 3, 4))
    P(doc, f"fold_2의 두 시드(R28 vs R25)는 판정 일치 {ag['Mac s0 vs Mac s1 (fold_2)']['agree_05']*100:.1f}%, Pearson {ag['Mac s0 vs Mac s1 (fold_2)']['pearson_logit']:.3f}, Spearman {ag['Mac s0 vs Mac s1 (fold_2)']['spearman_logit']:.3f}로 fold_1보다 덜 맞습니다. Colab QAT s0와 Mac s0의 순위 상관(Spearman {ag['Mac s0 vs Colab QAT s0 (fold_0)']['spearman_logit']:.3f})은 구 베이스({ag['Mac s0 vs Colab 구 베이스 s0 (fold_0)']['spearman_logit']:.3f})보다 높아졌습니다.", 9.8)
    P(doc, "fold_1에서는 두 시드가 거의 같은 모델이 됐습니다(판정 일치 94.4%, Pearson 0.959). 반면 fold_0에서는 순위 상관(Spearman 0.910)은 높지만 값 자체의 상관(Pearson 0.761)은 낮습니다. 두 시드가 '누가 더 취약한지' 순서는 비슷하게 매기지만, 점수의 크기(퍼짐 sd 8.147 vs 1.184)가 크게 다르다는 뜻입니다.", 9.8)
    FIG(doc, "fig5_agreement_scatter.png", "[그림 5] 시드 간 및 플랫폼 간 예측 로짓 일치도 산점도 — (a) Mac s0 vs s1 fold_1, (b) Mac s0 vs s1 fold_2, (c) Mac s0 vs Colab QAT s0 fold_0")
    CALLOUT(doc, "[그림 해석]  그림 5. 두 모델이 같은 판단을 하는가", [
        ("읽는 법:", "점 하나가 (사건, 속성) 한 항목입니다. 가로축은 첫 모델의 logit, 세로축은 둘째 모델의 logit입니다. 점이 대각선(y = x)에 붙어 있을수록 두 모델의 점수가 같습니다. 가로·세로 0선(=p 0.5)으로 나뉜 네 칸 중 오른쪽 위는 '둘 다 취약', 왼쪽 아래는 '둘 다 비취약' 판정입니다. 주황 마름모는 정답이 취약인 항목입니다."),
        ("(a) 시드 간, fold_1:", "점들이 대각선을 따라 좁은 띠를 이룹니다(Pearson 0.959). 시드(난수)만 바꿔서는 판단이 거의 바뀌지 않는 안정된 상태라는 뜻입니다. 골드 취약 23개 중 19개가 오른쪽 위(둘 다 취약 판정)에 있고, 가짜 취약(0.5 기준 s0 35개, s1 36개) 중 31개는 두 모델이 똑같이 틀립니다. 즉 fold_1의 오판은 우연이 아니라 체계적이며, 보정으로 다뤄야 할 부분입니다."),
        ("(b) 시드 간, fold_2:", f"점들이 대각선을 따라 모이지만 (a)보다 흩어져 있습니다(Pearson {ag['Mac s0 vs Mac s1 (fold_2)']['pearson_logit']:.3f}, Spearman {ag['Mac s0 vs Mac s1 (fold_2)']['spearman_logit']:.3f}, 판정 일치 {ag['Mac s0 vs Mac s1 (fold_2)']['agree_05']*100:.1f}%). fold_2에서는 시드에 따라 판단이 조금 달라지며, 이것이 두 시드 앙상블이 fold_2에서 이득(AUC 0.9463)을 낸 이유 중 하나로 볼 수 있습니다."),
        ("(c) 플랫폼 간, fold_0 (QAT 베이스):", f"점들이 대각선보다 평평하게 누워 있습니다. Mac의 logit은 −18 ~ +9로 넓은데 Colab QAT는 −3.4 ~ +6.2로 좁기 때문입니다(sd 8.147 vs 1.982). 순위 상관은 Spearman {ag['Mac s0 vs Colab QAT s0 (fold_0)']['spearman_logit']:.3f}, 판정 일치는 {ag['Mac s0 vs Colab QAT s0 (fold_0)']['agree_05']*100:.1f}%({ag['Mac s0 vs Colab QAT s0 (fold_0)']['agree_count']})로, 구 베이스(Spearman {ag['Mac s0 vs Colab 구 베이스 s0 (fold_0)']['spearman_logit']:.3f}, 판정 일치 85.2%)보다 순위는 더 맞지만 판정 일치는 비슷합니다. 맥 시드끼리(Spearman {ag['Mac s0 vs Mac s1 (fold_0)']['spearman_logit']:.3f})에는 아직 못 미칩니다."),
        ("남은 차이:", "QAT 가중치로 바꿔 기본 모델 차이는 없어졌지만, T4 fp16 연산, 옵티마이저·LoRA 초기화 차이, 점수 퍼짐(sd) 차이가 남아 있습니다. Colab의 점수 퍼짐은 QAT로 바꿔도 커지지 않았습니다(구 베이스 1.945 → QAT 1.982)."),
    ])

# ================================================================== 5장
def ch5(doc):
    c = D["colab"]; o, fx = c["oom"], c["after_fix"]; col, r26, r23 = RUNS["C-S7"], RUNS["R26"], RUNS["R23"]
    H(doc, 1, "5장. Colab 무료 T4 병렬 실험 결과 및 환경 정렬")
    P(doc, "Mac 한 대로는 fold 하나에 5~8시간이 걸립니다. 같은 실험을 무료 Google Colab GPU에서 병렬로 돌리면 (1) 시간을 아끼고, (2) 결과가 특정 장비에 묶인 우연이 아닌지 독립적으로 확인할 수 있습니다. 데이터, fold, 하이퍼파라미터, 판정 손실, 점수 계산은 맥과 같게 맞췄습니다(박스 CPU 검증: 손실 차이 ≤ 1.1e-5, 데이터 순서 완전 일치, 학습률 스케줄 차이 ≤ 2e-12, LoRA 34.88M 파라미터 일치).")
    TABLE_TITLE(doc, "표 5-1. 맥과 Colab의 남은 차이 (숫자가 똑같지 않은 이유)")
    T(doc, ["항목", "Mac (MLX)", "Colab (CUDA)"], [
        ("모델 / 양자화", "`mlx-community/gemma-4-E4B-it-qat-4bit` (QAT 4bit)", "1차: `google/gemma-4-E4B-it` bf16 → bitsandbytes NF4(double quant) / 재실행: `google/gemma-4-E4B-it-qat-q4_0-unquantized` (맥과 같은 QAT 가중치)"),
        ("연산 정밀도", "bf16", "fp16 + GradScaler (T4는 bf16 미지원)"),
        ("옵티마이저", "MLX AdamW, 기본 bias correction 없음", "PyTorch AdamW, bias correction 있음"),
        ("LoRA 초기값·난수", "MLX 초기화", "다른 초기화·난수 생성기 → 같은 시드라도 초기값이 다름"),
        ("warmup", "전체 갱신의 5% (fold_0 3회, fold_1·2 4회)", "같음 (MLX 스케줄 식을 그대로 계산)"),
        ("커널", "MLX", "attention 구현, 누적 순서 등 수치 차이"),
    ], [3.0, 6.7, 6.7], size=8.6)
    H(doc, 2, "5.1 T4 16GB 메모리 초과(OOM)와 해결")
    P(doc, f"첫 시험 실행(2026-12-16 19:48 KST)은 모델에 LoRA를 붙이는 단계에서 `CUDA out of memory`로 멈췄습니다. 범인은 Gemma 4의 **층별 임베딩 표(PLE)**(`embed_tokens_per_layer`)였습니다. 이 표는 bf16으로 {o['ple_bf16_gib']:.2f}GiB인데, `peft`의 `prepare_model_for_kbit_training` 함수가 이를 fp32로 바꾸며 **{o['requested_gib']:.2f}GiB**를 한 번에 요청했습니다. 이미 {o['already_allocated_gib']:.2f}GiB가 쓰이던 {o['vram_gib']}GiB GPU에는 들어갈 자리가 없었습니다.")
    TABLE_TITLE(doc, "표 5-2. 메모리 절약 조치 (20:12 적용, 20:19 2차 시험 성공)")
    T(doc, ["조치", "쉬운 설명", "효과"], [
        ("kbit 준비 함수 제거 + 수동 gradient checkpointing", "PLE를 fp32로 바꾸는 자동 준비를 빼고, 기본 모델은 얼린 채 LoRA 가중치만 fp32로 둠. 중간 계산값은 저장 대신 필요할 때 다시 계산", "10.50GiB 캐스팅 요청 자체를 없앰"),
        ("vision/audio 타워 제거", "이 과제는 글만 다루므로 이미지·음성 처리 부품을 떼어 냄", f"약 {fx['vision_audio_removed_gib']:.2f}GiB 절약"),
        ("PLE CPU 오프로딩", "VRAM이 20GiB 미만이면 PLE 표를 CPU 메모리에 두고 필요한 행만 조회", f"GPU에서 {fx['ple_on_cpu_gib']:.2f}GiB 절약"),
        ("expandable_segments", "PyTorch 메모리 조각화를 줄이는 설정", "할당 실패 위험 감소"),
    ], [4.6, 8.0, 3.8], size=8.6)
    P(doc, f"결과: 로드 후 GPU {fx['gpu_after_load_gib']:.2f}GiB, LoRA 부착 후 {fx['gpu_after_lora_gib']:.2f}GiB, 학습 중 peak {fx['peak_mem_gb']:.2f}GB, {fx['sec_per_iter']:.2f}초/iter. 학습 파라미터 {fx['lora_params_m']}M, LoRA 모듈 {fx['lora_modules']}개로 맥과 같습니다.", 9.8)
    FIG(doc, "fig6_colab_memory.png", "[그림 6] Colab T4 메모리 예산 — 1차 OOM 원인과 2차 수정 후 메모리 사용량")
    CALLOUT(doc, "[그림 해석]  그림 6. GPU 메모리를 '가방'으로 보면", [
        ("읽는 법:", f"가로 막대 길이가 GPU 메모리 사용량이고, 주황 세로 점선이 T4에서 실제로 쓸 수 있는 한도({o['vram_gib']}GiB)입니다. 막대가 점선을 넘으면 가방이 터지는 것(OOM)입니다."),
        ("위 막대 (1차 실패):", f"이미 {o['already_allocated_gib']:.2f}GiB를 쓰는 상태에서 PLE를 fp32로 바꾸느라 {o['requested_gib']:.2f}GiB를 더 요청해 합계가 약 20.45GiB가 됐습니다. 한도를 6GiB 가까이 넘습니다."),
        ("아래 막대 (2차 성공):", f"짙은 청록은 모델과 LoRA가 상주하는 {fx['gpu_after_lora_gib']:.2f}GiB, 옅은 청록은 학습 중 계산값 등으로 늘어난 부분으로 peak {fx['peak_mem_gb']:.2f}GB입니다. 한도까지 약 5GiB 여유가 생겼습니다."),
        ("대가:", "PLE를 CPU에 두고 중간값을 다시 계산하므로 속도는 조금 느려지지만, 실측 5.1초/iter로 fold_0 학습이 82분에 끝났습니다. 처음 추정(6~12시간)보다 훨씬 짧습니다."),
        ("단위 주의:", "peak 9.30은 로그에 'GB'로 찍힌 값이고 나머지는 GiB입니다(1GiB ≈ 1.074GB). 그림의 결론에는 영향이 없습니다."),
    ])
    H(doc, 2, "5.2 구 베이스(NF4) fold_0 결과: Mac과 비교")
    TABLE_TITLE(doc, "표 5-3. fold_0 비교 (196속성, 취약 62, 기준선 AUC 0.8423)")
    rows = []
    for r in (col, r26, r23):
        rows.append((r["label"] + f" ({r['id']})", f4(r["auc"]), f"{r['f1_05']:.4f}", f"{r['precision']:.3f} / {r['recall']:.3f}", f"{r['tp']} / {r['fp']} / {r['fn']}",
                     f"{r['best_f1']:.4f} @ {r['best_thr']:.3f}", f"{r['sd_logit_p']:.3f}", r["p_range"], verdict(r)))
    T(doc, ["실행", "AUC", "F1@0.5", "P / R", "TP/FP/FN", "최적 F1 @ 임계", "sd", "p 범위", "판정"], rows,
      [3.6, 1.3, 1.3, 1.9, 1.7, 2.1, 1.1, 1.9, 1.9], size=7.9, align_center_cols=tuple(range(1, 8)), status_col=8)
    B(doc, [f"Colab s0(구 베이스)는 AUC {col['auc']:.4f}로 기준선보다 **0.0013** 낮아 미달입니다. sd는 {col['sd_logit_p']:.3f}로 기준을 넘습니다.",
            f"Mac s0 대비 AUC −0.056, F1@0.5 −0.112이고, Mac s1 대비로는 AUC +0.012, F1@0.5 −0.064입니다. 0.5 기준으로 재현율이 {col['recall']:.3f}로 낮습니다(맥 s0 {r26['recall']:.3f}).",
            "같은 seed 0인데도 Colab–맥 순위 상관(Spearman 0.815)이 맥 시드끼리(0.910)보다 낮습니다. 원인 후보는 기본 모델 차이(NF4 vs QAT), T4 fp16, I5(첫 갱신 건너뜀), 288 이후 검증 손실 상승이며 아직 가리지 않았습니다."])
    H(doc, 2, "5.3 정렬 조치 (2026-12-16 23:20 KST)와 QAT 베이스 재실행 결과")
    bs = c["base_switch"]
    T(doc, ["조치", "내용", "근거·검증"], [
        ("① 기본 모델을 QAT 가중치로 전환", f"`{bs['new_base']}` (transformers용 bf16 safetensors 15.88GB, gated 아님, Apache-2.0)", bs["evidence"]),
        ("② GradScaler–스케줄러 보정 (I5)", "fp16 overflow로 optimizer 갱신이 건너뛰어지면 학습률 스케줄러도 멈춤. 단, 건너뛴 갱신의 lr이 0(맥의 첫 갱신 u=0)이면 진행해 맥 스케줄과 같게 함", "CPU 모의 시험: 중간 건너뜀(5번째, 10·11번째)에서 실제 적용 lr이 맥 순서와 일치. 이어하기 시험 max diff 0.0"),
    ], [3.6, 6.6, 6.2], size=8.4)
    P(doc, f"**재실행 계획:** 기반 모델이 바뀌었으므로 구 베이스 fold_0 결과는 비교 대상에서 빠집니다. 새 기반 모델로 seed 0 fold_0부터 다시 학습·점수화하며, 이전 결과와 섞이지 않도록 `{bs['rerun_tag']}` 접두어를 씁니다. 예상 소요는 fold당 {c['time_per_fold_est']}입니다. 재실행은 2026-12-17에 끝났고, 결과는 아래 5.4절과 그림 3(b)·그림 5(c)에 반영했습니다.", 9.8)
    TABLE_TITLE(doc, "표 5-4. Colab 이슈 기록 (I1~I5)")
    T(doc, ["ID", "일시(KST)", "내용", "조치", "상태"], [(i["id"], i["time"], i["issue"], i["action"], i["status"]) for i in c["issues"]],
      [1.0, 2.6, 5.0, 5.6, 2.2], size=8.0, keep_together=False)

    H(doc, 2, "5.4 QAT 베이스 s0 fold_0 재실행 결과 (2026-12-17 KST)")
    q = RUNS["C-QAT-s0f0"]; tr = D["colab_qat"]["train"]; ag = {a["pair"]: a for a in D["agreement"]}
    P(doc, f"QAT 베이스(`{q['base_model']}`)와 I5 수정이 반영된 코드로 seed 0 fold_0을 다시 학습했습니다. 학습은 {tr['start_end_kst']} KST(약 {tr['minutes']}분), peak 메모리 {tr['peak_mem_gb']:.2f}GB였고, 점수화는 최종 어댑터로 fp32 판정 로짓을 계산했습니다(약 5분, 점수 파일 Drive 수정 시각 {tr['score_file_drive_mtime_kst']} KST). GradScaler가 overflow로 갱신을 {tr['skipped_updates']}회 건너뛰었고(iter {', '.join(map(str, tr['skipped_iters']))}), iter 8은 lr 0이라 스케줄러가 진행하고 나머지 4회는 스케줄러를 유지해 I5 수정이 의도대로 동작했습니다. 검증 손실은 iter 288에서 최저 2.9062였습니다.", 9.8)
    TABLE_TITLE(doc, "표 5-5. fold_0 비교 — Colab QAT 베이스 vs 구 베이스 vs Mac (196속성, 취약 62, 기준선 AUC 0.8423)")
    rows = [("빈도사전 (기준선)", "0.8423", "0.5000", "0.846 / 0.355", "22 / 4 / 40", "0.7143 @ 0.084", "—", "—", "기준")]
    for r in (q, col, RUNS["R26"], RUNS["R23"]):
        rows.append((r["label"] + f" ({r['id']})", f4(r["auc"]), f"{r['f1_05']:.4f}", f"{r['precision']:.3f} / {r['recall']:.3f}", f"{r['tp']} / {r['fp']} / {r['fn']}",
                     f"{r['best_f1']:.4f} @ {r['best_thr']:.3f}", f"{r['sd_logit_p']:.3f}", r["p_range"], verdict(r)))
    T(doc, ["실행", "AUC", "F1@0.5", "P / R", "TP/FP/FN", "최적 F1 @ 임계", "sd", "p 범위", "판정"], rows,
      [3.6, 1.3, 1.3, 1.9, 1.7, 2.1, 1.1, 1.9, 1.9], size=7.9, align_center_cols=tuple(range(1, 8)), status_col=8)
    B(doc, [f"Colab QAT s0는 AUC **{q['auc']:.4f}**으로 기준선보다 **+0.0183** 높고 sd {q['sd_logit_p']:.3f}로, **채택 기준을 통과**합니다. 구 베이스({col['auc']:.4f}, 미달)보다 AUC +0.0196, F1@0.5 +0.0392입니다.",
            f"Mac s0보다는 AUC −0.0361, F1@0.5 −0.0728이고, Mac s1보다는 AUC +0.0320, F1@0.5 −0.0245입니다. 0.5 기준 재현율은 {q['recall']:.3f}로 구 베이스({col['recall']:.3f})보다 올랐지만 Mac s0({RUNS['R26']['recall']:.3f})보다 낮습니다.",
            f"속성 macro F1은 {q['macro_f1']:.3f}(구 베이스 0.506, Mac s0 0.644)입니다. 점수 퍼짐(sd {q['sd_logit_p']:.3f})은 구 베이스({col['sd_logit_p']:.3f})와 비슷하고 Mac s0({RUNS['R26']['sd_logit_p']:.3f})보다 훨씬 작아, 기반 모델을 QAT로 바꿔도 Colab의 점수 퍼짐은 커지지 않았습니다."])
    TABLE_TITLE(doc, "표 5-6. fold_0 속성 단위 일치도 (같은 196개 속성)")
    order = ["Mac s0 vs Colab QAT s0 (fold_0)", "Colab QAT s0 vs Mac s1 (fold_0)", "Colab QAT s0 vs Colab 구 베이스 s0 (fold_0)",
             "Mac s0 vs Colab 구 베이스 s0 (fold_0)", "Mac s0 vs Mac s1 (fold_0)"]
    rows = [(k, f"{ag[k]['pearson_logit']:.3f}", f"{ag[k]['spearman_logit']:.3f}", f"{ag[k]['agree_05']:.3f} ({ag[k]['agree_count']})") for k in order]
    T(doc, ["비교", "Pearson (logit p)", "Spearman (logit p)", "0.5 판정 일치율"], rows, [7.4, 3.0, 3.0, 3.0], size=8.4, align_center_cols=(1, 2, 3))
    TABLE_TITLE(doc, "표 5-7. fold_0 앙상블 (같은 196개 속성, 평균)")
    rows = [(e["name"], f"{e['auc_p']:.4f}", f"**{e['auc_logit']:.4f}**" if e["name"] == "Colab QAT s0 + Mac s0" else f"{e['auc_logit']:.4f}",
             f"**{e['f1_05']:.4f}**" if e["name"] == "Colab QAT s0 + Mac s0" else f"{e['f1_05']:.4f}", e["best"]) for e in D["colab_qat"]["ensembles_fold0"]]
    T(doc, ["앙상블", "AUC (평균 p)", "AUC (평균 logit)", "F1@0.5", "최적 F1 @ 임계 (평균 p)"], rows, [6.4, 2.5, 2.7, 2.2, 2.6], size=8.4, align_center_cols=(1, 2, 3, 4))
    ens_q = next(e for e in D["colab_qat"]["ensembles_fold0"] if e["name"] == "Colab QAT s0 + Mac s0")
    B(doc, [f"**일치도:** QAT 베이스로 바꾼 뒤 Mac s0와의 순위 상관(Spearman {ag['Mac s0 vs Colab QAT s0 (fold_0)']['spearman_logit']:.3f})이 구 베이스({ag['Mac s0 vs Colab 구 베이스 s0 (fold_0)']['spearman_logit']:.3f})보다 높아졌습니다. 다만 맥 시드끼리({ag['Mac s0 vs Mac s1 (fold_0)']['spearman_logit']:.3f})보다는 낮습니다.",
            f"**앙상블:** Colab QAT s0를 Mac s0와 평균 logit으로 묶으면 fold_0 AUC **{ens_q['auc_logit']:.4f}**으로 Mac s0 단독({RUNS['R26']['auc']:.4f})과 비슷하고, F1@0.5는 **{ens_q['f1_05']:.4f}**으로 Mac s0 단독({RUNS['R26']['f1_05']:.4f})보다 높습니다. 평균 p로 묶으면 AUC {ens_q['auc_p']:.4f}입니다.",
            "**주의:** fold_0 하나의 결과이므로, 앙상블 이득과 플랫폼 간 일치도는 Colab의 나머지 seed × fold(fold_1·fold_2)에서도 확인해야 합니다."])

# ================================================================== 6장
def ch6(doc):
    H(doc, 1, "6장. 종합 진단 및 향후 로드맵")
    H(doc, 2, "6.1 확보한 성과 vs 미해결 과제")
    T(doc, ["확보한 성과", "미해결 과제"], [
        ("확률 붕괴(전부 취약·전부 비취약) 해소: 현행 레시피 Mac 6개 실행 모두 sd ≥ 1", "fold 간 보정 편차: s0 최적 임계 0.078(fold_0) ↔ 0.993(fold_1) ↔ 0.892(fold_2)"),
        ("두 시드 3-fold 완성(R23~R28): s0 fold_2 AUC 0.9341, sd 3.770", "fold별 채택 기준은 6개 중 2개만 통과 (s0 fold_1 −0.0021, s0 fold_2 −0.0043 근소 미달)"),
        ("3-fold OOF(n=563): s0+s1 앙상블(평균 p) AUC 0.8883 > 빈도사전 0.8532, F1@0.5 0.6641 > 빈도사전 0.5635", "고정 0.5로는 fold_1 F1(0.51)이 빈도사전 0.625보다 낮음. 앙상블 LOFO·combine 미실행"),
        ("fold_1 시드 재현성 확인: 판정 일치 94.4%, Pearson 0.959", "fold_2 시드 일치도는 판정 일치 90.7%, Pearson 0.899로 fold_1보다 낮음"),
        ("Colab QAT s0 fold_0 채택 기준 통과: AUC 0.8606, sd 1.982, Mac s0와 Spearman 0.861", "Colab QAT는 Mac s0(0.8967)보다 AUC −0.0361, 나머지 seed × fold 미실행"),
        ("Colab QAT + Mac s0 앙상블(평균 logit) fold_0 AUC 0.8983, F1@0.5 0.7563 > Mac s0 단독 0.7395", "앙상블 이득은 fold_0 하나의 결과"),
        ("fp32 점수화로 bf16 0.125 로짓 격자(동점) 문제 제거", "2에폭 후반 과적합·과신 (s0 fold_0 검증 손실 2.389 → 5.614)"),
    ], [8.2, 8.2], size=8.8, first_col_bold=False)
    H(doc, 2, "6.2 다음 판단 순서")
    B(doc, ["**① (완료) R28 (Mac s0 fold_2)** → s0 3-fold 완성. 두 시드 모두 세 fold 중 1개씩만 통과했습니다(s0 fold_0, s1 fold_2).",
            "**② (합산 완료) 두 시드 OOF 합산 분석** → 앙상블(평균 p)이 합산 AUC·F1에서 가장 좋았습니다. 남은 것은 앙상블의 LOFO 임계 전이와 결합/보정(combine)이 고정 0.5보다 나은지 비교하는 것입니다.",
            "**③ (fold_0 완료) Colab QAT 재실행** → fold_0은 기준을 통과했고 Mac s0와의 순위 상관이 0.815 → 0.861로 올랐습니다. 나머지 seed × fold를 QAT 베이스로 돌릴지, Colab QAT + Mac 앙상블을 쓸지 결정이 필요합니다.",
            "**④ (선택) 중간 체크포인트 ckscore** → ck288/ck480이 과신을 줄이면서 AUC를 유지하는지 확인합니다.",
            "**⑤ 레시피 확정 후 test 8건 1회 채점** → 봉인한 test는 마지막에 한 번만 씁니다."])
    H(doc, 2, "6.3 업데이트 체크리스트 (v1.1 반영 결과와 v1.2 예정)")
    T(doc, ["버전", "체크 항목", "갱신될 곳", "완료"], [
        ("v1.1", "R28 s0 fold_2 결과(AUC, F1@0.5, 최적 임계, sd, 검증 손실) 입력", "JSON runs_current R28 → 표 1-1·1-2·4-1, 그림 2·3", "☑"),
        ("v1.1", "두 시드 3-fold OOF 합산·앙상블 결과 (LOFO·combine은 미실행)", "JSON oof_3fold → 1.2절, 4.2.1절·6장", "☑ (합산)"),
        ("v1.1", "R28 점수 파일로 분포·산점도 추가", "build_charts.py fig4(R28 열)·fig4b(R28 곡선)·fig5(b)", "☑"),
        ("v1.1", "Colab QAT 베이스 s0 fold_0 재실행 결과", "JSON runs_current C-QAT-s0f0 → 표 1-1·1-2·5-5~5-7, 그림 2·3(b)·4·5(c)", "☑"),
        ("v1.2", "Colab 나머지 seed × fold (QAT 베이스)", "표 1-1 Colab 열", "☐"),
        ("v1.2", "앙상블 LOFO 임계 전이·combine, (선택) ckscore", "4.2.1절·4.4절·6장", "☐"),
        ("공통", "update_history에 한 줄 추가, planned_updates 상태 변경, 파일명 버전·날짜 변경", "JSON meta·update_history·planned_updates", "☑"),
    ], [1.4, 6.6, 7.2, 1.2], size=8.5, align_center_cols=(0, 3))

# ================================================================== 7장 용어
GLOSSARY = {
 "7.1 모델 · 파인튜닝 · 양자화": [
  ("sLLM (소형 언어모델)", "대형 백과사전 대신 들고 다니는 전문 사전. 작지만 개인 장비에서 바로 펼쳐 볼 수 있습니다.", "수십억 파라미터 규모로, 서버 없이 노트북·무료 GPU에서 실행·학습할 수 있는 언어모델.", "Gemma 4 E4B를 Mac 24GB(peak 10.87GB)와 Colab T4(peak 9.30GB)에서 학습."),
  ("파인튜닝 (Fine-tuning)", "일반 교양을 갖춘 신입에게 우리 회사 업무 매뉴얼을 가르치는 일.", "사전학습된 모델을 특정 과제 데이터로 추가 학습해 가중치를 조정하는 것.", "사건 발췌 → JSON 판정 데이터로 학습. 학습 예시 fold_0 269 / fold_1 327 / fold_2 340개."),
  ("LoRA & QLoRA", "두꺼운 책(원래 모델)은 그대로 두고 포스트잇만 붙여 고치는 방식. QLoRA는 그 책을 압축본(4비트)으로 두고 포스트잇을 붙입니다.", "LoRA: 원 가중치 W를 고정하고 저랭크 행렬 곱 ΔW = B·A만 학습. QLoRA: 기본 모델을 4비트로 양자화해 고정한 상태에서 LoRA를 학습해 메모리를 크게 줄임.", "학습 파라미터 34.882M, LoRA 모듈 258개(맥·Colab 동일). 기본 모델은 4비트로 고정."),
  ("LoRA Rank (r = 16)", "포스트잇의 칸 수. 칸이 많을수록 더 많이 적을 수 있지만 무겁습니다.", "ΔW = B·A에서 B, A의 내부 차원 r. 표현력과 메모리의 균형점. alpha는 ΔW의 크기 배율(alpha/r).", "r 16, alpha 32, 모든 층에 적용."),
  ("4비트 양자화: QAT vs NF4", "고화질 사진을 압축 JPEG로 바꾸기. QAT는 '압축될 것을 알고 찍은 사진', NF4는 '다 찍은 뒤 압축한 사진'.", "QAT(Quantization-Aware Training): 학습 중 양자화 오차를 반영해 4비트 변환 손실을 줄인 가중치. NF4(NormalFloat4): bitsandbytes가 가중치를 정규분포 가정 4비트 격자로 사후 양자화(double quant는 양자화 상수도 다시 압축).", "Mac은 QAT 4bit, Colab 1차는 google/gemma-4-E4B-it → NF4. QAT unquantized 가중치는 mlx qat-bf16과 최대 차이 0.0, 구 베이스와는 0.09–0.21 차이 → QAT로 전환."),
  ("Gradient Checkpointing", "시험 공부 때 풀이 과정을 전부 적어 두지 않고 핵심만 적었다가, 필요하면 다시 풀어 보기.", "순전파 중간값(활성값) 일부만 저장하고 역전파 때 다시 계산해 메모리를 아끼는 대신 계산 시간을 더 씀.", "Colab OOM 해결에 use_reentrant=False로 직접 적용(5.1절)."),
  ("Effective Batch & Gradient Accumulation", "8인분 냄비가 없으면 1인분씩 8번 끓여 한 번에 맛보고 간을 고치기.", "미니배치 1의 기울기를 8번 누적한 뒤 한 번 가중치를 갱신 → 유효 배치 8.", "fold_0: 544 iter ÷ 8 = 갱신 68회, fold_1 82회, fold_2 85회."),
  ("Learning Rate / Warmup / Cosine Decay", "학습률은 '보폭'. 처음엔 살살 걷고(warmup), 가다가 끝으로 갈수록 보폭을 줄여 목적지에 사뿐히 착지(cosine).", "학습률: 한 번 갱신할 때 가중치를 움직이는 크기. warmup: 처음 몇 번은 0에서 목표값까지 선형 증가. cosine decay: 이후 코사인 곡선으로 0까지 감소.", "LR 2e-5, warmup 전체 갱신의 5%(fold_0 3회, fold_1·2 4회) → 0까지 감소. 레시피 변천: 2e-4(v1) → 5e-5 → 3e-5 → 2e-5."),
  ("Balanced Decision Loss", "긴 서술형 답안에서 '결론 한 줄'의 배점을 따로 정해, 답안 길이와 상관없이 결론이 제대로 채점되게 하는 규칙.", "손실 = (판정 외 토큰 평균 CE) + 2 × (판정 토큰 CE). 답 길이로 나누는 기본 손실 대신 판정 토큰(true id 1847 / false id 2416)에 고정 가중을 줌. offset 4는 키트 설정값으로 로그에 함께 기록됨.", "도입 전(R10): 실효 가중 비취약 0.889 vs 취약 0.085 → 함의 사전 p ≈ 0.0843로 확률 눌림. 도입 후(R11): fold_0 AUC 0.9031."),
  ("Token / Context Window (max_seq 2048)", "토큰은 글자 조각, 컨텍스트 창은 한 번에 펼쳐 볼 수 있는 책상 크기.", "모델이 한 번에 처리하는 최대 토큰 수. 넘치면 잘라야 하므로 발췌가 필요.", "발췌 포함 프롬프트 약 1.6k 토큰(예: 1606). 4096으로 늘려도 판정 이득 없음(R14) → 2048 고정."),
 ],
 "7.2 평가 지표 · 통계 · 보정": [
  ("교차검증 (3-Fold CV)", "문제집을 세 묶음으로 나눠 두 묶음으로 공부하고 남은 묶음으로 모의고사, 이를 돌아가며 반복.", "데이터를 k개로 나눠 각각을 한 번씩 평가용으로 쓰는 방법. 여기서는 같은 사건이 학습·평가에 섞이지 않게 사건 단위로 나눔.", "fold_0 / 1 / 2 = 196 / 195 / 172 속성. fold_3 보류, test 8건은 마지막 1회."),
  ("OOF (Out-of-Fold)", "학생마다 '본 적 없는 시험'에서 받은 점수만 모아 만든 성적표.", "각 fold 모델이 학습에 쓰지 않은 fold에 낸 예측을 이어 붙인 것. 전체 평가와 보정 모델 학습에 씀.", "3-fold OOF 563속성: s1 AUC 0.8747, s0 0.8574, s0+s1 앙상블(평균 p) 0.8883 / F1@0.5 0.6641."),
  ("ROC-AUC", "취약 1개와 비취약 1개를 무작위로 뽑아 보여 줬을 때, 모델이 취약 쪽에 더 높은 점수를 줄 확률. 0.5는 동전 던지기, 1.0은 완벽.", "임계값을 바꿔 가며 그린 ROC 곡선 아래 면적. 임계와 무관한 '순위' 지표.", "Mac s0 fold_0 0.8967, s1 fold_2 0.9436, s0 fold_1 0.9333."),
  ("Precision / Recall / F1 (Micro vs Macro)", "정밀도 = '취약이라고 한 것 중 진짜 비율', 재현율 = '진짜 취약 중 찾아낸 비율', F1 = 둘의 조화평균.", "micro F1: 모든 행의 TP/FP/FN을 합쳐 한 번에 계산(주 지표). macro F1: 골드 양성이 있는 속성별 F1의 평균(드문 속성도 같은 비중).", "s0 fold_1 @0.5: P 0.364, R 0.870, micro F1 0.513 (TP 20 / FP 35 / FN 3), macro 0.618."),
  ("임계값 (Threshold) 스윕", "농구부 선발 키 기준을 160cm부터 190cm까지 바꿔 보며 가장 잘 뽑히는 기준 찾기.", "p ≥ t이면 취약으로 판정할 때, t를 바꿔 가며 F1이 최대가 되는 t를 찾는 것. 같은 fold에서 고른 t는 낙관적.", "최적 임계: s0 fold_0 0.0781(F1 0.7619), s0 fold_1 0.9932(F1 0.6939). 그림 4-2."),
  ("확률 보정 (Calibration)", "'비 올 확률 70%'라고 예보한 날들 중 실제로 약 70%에 비가 와야 보정이 잘 된 일기예보.", "예측 확률이 실제 빈도와 맞는 정도. 사후에 로지스틱 회귀·온도 조정 등으로 맞출 수 있음.", "s0 fold_0: p < 0.01이 121개, p > 0.99가 23개(과신). 결합 LR[logit p, logit prior]는 이전 레시피에서 합산 F1 0.680(R17)."),
  ("Logit(p)와 표준편차 (sd ≥ 1)", "0~1의 확률을 −∞~+∞ 자로 펼친 눈금. sd는 점수들이 그 자 위에 얼마나 넓게 흩어져 있는지.", "logit p = ln(p / (1 − p)). 두 판정 토큰만 볼 때 log p(true) − log p(false)와 같음. sd는 이 값의 모집단 표준편차(ddof=0). 1 미만이면 점수가 몰려 임계로 가르기 어려움.", "R26 8.147, R27 4.817(표본 sd 4.829), R24 4.522(표본 sd 4.534). 붕괴 예: R20 s1 fold_0 sd 0.064(p 0.449–0.538)."),
  ("Seed (시드)와 재현성", "같은 레시피로 요리해도 재료를 넣는 순서(주사위)가 바뀌면 맛이 조금 달라짐.", "난수 시드는 LoRA 초기값과 데이터 순서 등을 정함. 시드 간 결과 차이가 크면 레시피가 불안정하다는 신호.", "fold_0 AUC s0 0.8967 vs s1 0.8286 (차이 큼), fold_1은 판정 일치 94.4%·Pearson 0.959 (안정)."),
  ("Frequency Prior (빈도 기준선)", "'이 속성은 과거 사건에서 자주 취약했으니 이번에도 취약일 것'이라는 경험칙.", "학습 사건에서의 속성별 취약 비율을 점수로 쓴 기준선. 그 AUC가 '기준선(사전) AUC', 임계로 판정한 F1이 '빈도사전 F1'(임계를 조정하면 '조정 빈도사전').", "기준선 AUC 0.8423 / 0.9354 / 0.9384, 빈도사전 F1 0.500 / 0.625 / 0.622."),
  ("Pearson / Spearman 상관계수", "Pearson은 '두 값이 직선으로 함께 움직이나', Spearman은 '순위가 같은가'를 봄.", "Pearson r: 값의 선형 상관(−1~1). Spearman ρ: 순위로 바꾼 뒤의 상관. 척도가 달라도 순서가 같으면 Spearman은 높음.", "Mac s0 vs s1 fold_0: Pearson 0.761, Spearman 0.910 → 순서는 비슷, 점수 크기는 다름."),
 ],
 "7.3 실행 환경 · 하드웨어": [
  ("Apple Silicon MLX & 통합 메모리", "CPU와 GPU가 한 책상(메모리)을 같이 쓰는 사무실. 서류를 옮길 필요가 없습니다.", "MLX는 Apple이 만든 머신러닝 프레임워크. 통합 메모리 구조라 CPU·GPU가 같은 메모리를 공유.", "M2 24GB, mlx-lm 0.32.2. peak 10.87GB, fold당 5시간 29분 ~ 7시간 51분."),
  ("CUDA / bitsandbytes", "CUDA는 NVIDIA GPU를 부리는 공용어, bitsandbytes는 그 위에서 모델을 4비트로 압축해 주는 도구.", "CUDA: NVIDIA GPU 연산 플랫폼. bitsandbytes: 4/8비트 양자화 라이브러리(NF4, double quant).", "Colab: transformers 5.25.1, peft 0.22.0, bitsandbytes 0.51.0, accelerate 1.16.0."),
  ("FP16 · BF16 · FP32", "숫자를 적는 칸 수. 칸이 적으면 가볍고 빠르지만 덜 정밀하거나 큰 수를 못 적습니다.", "FP32: 32비트 표준 정밀도. FP16: 16비트, 정밀도는 괜찮지만 표현 범위가 좁아 overflow 위험. BF16: 16비트, FP32와 같은 범위·낮은 정밀도.", "Mac bf16 연산. T4는 bf16 미지원 → fp16. 점수화는 fp32(bf16 출력층은 로짓이 0.125 격자에 놓여 동점 다수, R16)."),
  ("GradScaler", "아주 작은 숫자는 확대경으로 키워서 계산하고 결과를 다시 줄임. 너무 커져 넘치면 그 회차는 건너뜀.", "fp16 학습에서 손실에 큰 배율을 곱해 기울기 underflow를 막고, overflow가 나면 그 optimizer 갱신을 건너뛰고 배율을 줄임.", "I5: 첫 갱신이 건너뛰어져 스케줄러 경고 → 건너뛴 갱신에서는 스케줄러도 멈추도록 수정(lr 0 갱신만 예외)."),
  ("OOM (Out of Memory) & CPU 오프로딩", "가방에 짐이 다 안 들어가 터진 상황(OOM). 무거운 짐 하나를 옆 사람(CPU)에게 맡기면 해결(오프로딩).", "GPU 메모리 부족으로 할당이 실패하는 오류. 오프로딩은 일부 텐서를 CPU 메모리에 두고 필요할 때만 조회·전송하는 기법.", "10.50GiB 요청 실패(이미 9.95GiB 사용, VRAM 14.6GiB) → PLE 5.25GiB를 CPU로 옮겨 peak 9.30GB."),
  ("PLE (Per-Layer Embedding)", "층마다 따로 붙어 있는 단어 사전. 크지만 한 번에 몇 줄만 찾아봅니다.", "Gemma 4의 층별 임베딩 표(`embed_tokens_per_layer`). 전체 14.79GiB(bf16) 중 5.25GiB를 차지.", "Colab OOM의 직접 원인이자, CPU 오프로딩 대상."),
 ],
}

def ch7(doc):
    H(doc, 1, "7장. 초급 이상 AI 활용자를 위한 기술용어 풀이")
    P(doc, "이 장은 보고서에 나온 핵심 용어를 세 범주로 묶어 풀이합니다. 각 용어는 **① 한 줄 쉬운 설명(비유)**, **② 정확한 기술 의미**, **③ 이 보고서에서의 실제 적용·수치** 순서로 읽으면 됩니다.")
    for sec, items in GLOSSARY.items():
        H(doc, 2, sec)
        T(doc, ["용어", "① 쉬운 설명 (비유)", "② 정확한 기술 의미", "③ 이 보고서의 실제 예"], items, [2.9, 4.3, 4.9, 4.3], size=8.2, header_bg=SLATE, keep_together=False)
    p = doc.add_paragraph(); para_fmt(p, before=10, after=0, align=WD_ALIGN_PARAGRAPH.CENTER)
    r = p.add_run(f"— 보고서 끝 ({D['meta']['version']}, {D['meta']['base_date']} KST). 다음 버전(v1.2)은 Colab 나머지 seed × fold 결과를 반영할 예정 —"); set_font(r, 8.5, False, MUTED)

def main():
    doc = setup()
    cover(doc); doc_info(doc); ch1(doc); ch2(doc); ch3(doc); ch4(doc); ch5(doc); ch6(doc); ch7(doc)
    cp = doc.core_properties; cp.title = D["meta"]["title"]; cp.author = D["meta"]["author"]; cp.subject = "Gemma 4 E4B QLoRA 학습 결과"; cp.keywords = "QLoRA, Gemma 4, KHNP, 안전문화"
    doc.save(OUT); print("saved", OUT, OUT.stat().st_size)

if __name__ == "__main__":
    main()
