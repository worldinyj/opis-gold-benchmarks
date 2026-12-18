#!/usr/bin/env python3
import re, sys, zipfile, hashlib
import docx
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

"""Word 보고서(.docx) -> GitHub용 마크다운(.md) 동반본 변환기.
사용: python docx_to_md.py <보고서.docx> <출력.md>
그림은 같은 폴더의 assets/*.svg 를 상대 경로로 연결합니다(삽입된 PNG와 해시로 짝을 맞춤).
"""
SRC = sys.argv[1]; DST = sys.argv[2]
SVGS = ["fig1_pipeline.svg", "fig2_auc_by_fold.svg", "fig3_val_loss.svg", "fig4_score_distribution.svg",
        "fig4b_threshold_sweep.svg", "fig5_agreement_scatter.svg", "fig6_colab_memory.svg"]
PNGS = [s.replace('.svg', '.png') for s in SVGS]

d = docx.Document(SRC)
# map embedded images -> svg by hash
z = zipfile.ZipFile(SRC)
import os
asset_dir = os.path.join(os.path.dirname(os.path.abspath(SRC)), 'assets')
# 삽입 PNG가 assets/에 있으면 해시로 SVG와 짝을 맞추고, 없으면(저장소에는 SVG만 둠) 삽입 순서로 짝을 맞춘다.
png_hash = {}
for p_, s_ in zip(PNGS, SVGS):
    fp = os.path.join(asset_dir, p_)
    if os.path.exists(fp):
        png_hash[hashlib.md5(open(fp, 'rb').read()).hexdigest()] = s_
_seq = {"n": 0}
def img_svg(el):
    blips = el.findall('.//' + qn('a:blip'))
    rid = blips[0].get(qn('r:embed'))
    part = d.part.rels[rid].target_part
    h = hashlib.md5(part.blob).hexdigest()
    svg = png_hash.get(h, SVGS[_seq["n"]])
    _seq["n"] += 1
    assert (ROOT_ASSETS := os.path.join(asset_dir, svg)) and os.path.exists(ROOT_ASSETS), svg
    return svg

def runs_md(p, strip_bold=False):
    """runs -> markdown; returns list of (kind,text)."""
    segs = []
    for r in p.runs:
        t = r.text
        if t == '':
            # line breaks
            if r._r.findall(qn('w:br')): segs.append(('t', '<br>'))
            continue
        rpr = r._r.find(qn('w:rPr'))
        fonts = rpr.find(qn('w:rFonts')) if rpr is not None else None
        mono = fonts is not None and (fonts.get(qn('w:ascii')) or '') == 'Consolas'
        segs.append(('code' if mono else ('b' if (r.bold and not strip_bold) else 't'), t))
        if r._r.findall(qn('w:br')): segs.append(('t', '<br>'))
    # merge adjacent same kind
    merged = []
    for k, t in segs:
        if merged and merged[-1][0] == k: merged[-1][1] += t
        else: merged.append([k, t])
    out = ''
    for k, t in merged:
        if k == 'code':
            out += '`' + t.replace('<br>', ' ') + '`'
        elif k == 'b':
            lead = t[:len(t) - len(t.lstrip())]; trail = t[len(t.rstrip()):]
            core = t.strip()
            out += f'{lead}**{core}**{trail}' if core else t
        else:
            out += t
    out = out.replace('****', '')
    return out

def cell_md(c):
    parts = [runs_md(p).strip() for p in c.paragraphs]
    parts = [x for x in parts if x]
    return '<br>'.join(parts).replace('|', '\\|')

lines = []
def emit(s=''):
    lines.append(s)

body = list(d.element.body.iterchildren())
state = 'cover'
cover_title = []
fig_i = 0
pending_img = None
await_src = False
in_toc = False

def is_blank_p(el):
    return el.tag == qn('w:p') and not ''.join(el.itertext()).strip() and not el.findall('.//' + qn('a:blip'))

for idx, el in enumerate(body):
    tag = el.tag.split('}')[1]
    if tag == 'sectPr': continue
    if tag == 'p':
        p = Paragraph(el, d)
        if el.findall('.//' + qn('a:blip')):
            pending_img = img_svg(el); continue
        txt = runs_md(p).strip()
        plain = p.text.strip()
        if not plain:
            continue
        st = p.style.name
        if state == 'cover':
            if st == 'Heading 2':
                state = 'body'
            else:
                if plain.startswith('•'):
                    emit('- ' + txt.replace('•', '', 1).strip())
                elif plain == '이 문서를 읽는 법':
                    emit(''); emit('**이 문서를 읽는 법**'); emit('')
                else:
                    cover_title.append(plain)
                    if plain.startswith('원전 사건보고서'):
                        _ver = re.search(r'_(v[\d.]+)_\d{8}\.docx$', os.path.basename(SRC))
                        emit('# KHNP 안전문화 평가용 sLLM (Gemma 4 E4B) QLoRA 파인튜닝 중간 결과보고서 (' + (_ver.group(1) if _ver else 'v1.0') + ')')
                        emit('')
                        emit('> ' + plain)
                        emit('>')
                        emit('> 이 문서는 같은 이름의 Word 파일(`' + os.path.basename(SRC) + '`)과 내용이 같은 마크다운 동반본입니다.')
                        emit('')
                continue
        if st.startswith('Heading'):
            lvl = int(st.split()[-1])
            if plain == '목차':
                in_toc = True
                emit('## 목차'); emit(''); continue
            in_toc = False
            emit(''); emit('#' * lvl + ' ' + plain); emit('')
            continue
        if in_toc:
            if plain == '그림 목록':
                emit(''); emit('**그림 목록**'); emit('')
            elif plain.startswith('['):
                emit('- ' + plain)
            else:
                n = plain.split('장.')[0]
                emit(f'{n}. ' + plain.split('. ', 1)[1] if '. ' in plain else plain)
            continue
        if await_src and plain.startswith('원본: assets/'):
            emit(f'<sub>{plain}</sub>'); emit('')
            await_src = False
            continue
        if pending_img:
            # caption line
            m = re.match(r'(\[그림 [^\]]+\])\s*(.*)', plain)
            cap = f'**{m.group(1)}** {m.group(2)}' if m else plain
            alt = plain.replace('[', '').replace(']', '')
            if lines and lines[-1].strip(): emit('')
            emit(f'![{alt}](assets/{pending_img})'); emit('')
            emit(cap); emit('')
            await_src = True; pending_img = None
            continue
        if plain.startswith('•'):
            if lines and lines[-1].startswith('!['): emit('')
            emit('- ' + txt.replace('•', '', 1).strip())
            continue
        if re.match(r'^표 \d', plain):
            # close list if open
            if lines and lines[-1].startswith('- '): emit('')
            emit('**' + plain + '**'); emit('')
            continue
        if lines and lines[-1].startswith('- '): emit('')
        emit(txt); emit('')
    elif tag == 'tbl':
        t = Table(el, d)
        if state == 'cover':
            pass
        if lines and lines[-1].startswith('- '): emit('')
        if len(t.rows) == 1 and len(t.columns) == 1:
            c = t.rows[0].cells[0]
            paras = [p for p in c.paragraphs if p.text.strip()]
            title = runs_md(paras[0], strip_bold=True).strip()
            emit('> **' + title + '**'); emit('>')
            for p in paras[1:]:
                s = runs_md(p).strip()
                s = re.sub(r'^\*\*•\s*\*\*\s*', '', s)
                s = re.sub(r'^•\s*', '', s)
                m = re.match(r'^\*\*(▸ [^*]+?)\s*\*\*\s*(.*)$', s)
                if m:
                    s = f'**{m.group(1).strip()}** {m.group(2)}'
                emit('> - ' + s)
            emit('')
            continue
        rows = []
        for row in t.rows:
            prev = None; cells = []
            for c in row.cells:
                if c._tc is prev: continue
                prev = c._tc
                cells.append(cell_md(c))
            rows.append(cells)
        hdr = [re.sub(r'^\*\*(.*)\*\*$', r'\1', h) for h in rows[0]]
        emit('| ' + ' | '.join(hdr) + ' |')
        emit('|' + '|'.join(['---'] * len(hdr)) + '|')
        for r_ in rows[1:]:
            emit('| ' + ' | '.join(r_) + ' |')
        emit('')

md = '\n'.join(lines)
md = re.sub(r'\n(?=<br>)', '', md)                 # 표 칸 안 줄바꿈이 줄을 쪼개지 않게
md = md.replace('- **** ', '- ')                      # 글머리 기호(•)만 굵게 표시된 경우
md = re.sub(r'^- \*\* ', '- **', md, flags=re.M)   # '• ' 뒤 공백이 굵게 남은 경우
md = re.sub(r'\n{3,}', '\n\n', md).strip() + '\n'
open(DST, 'w', encoding='utf-8').write(md)
print('wrote', DST, len(md))
