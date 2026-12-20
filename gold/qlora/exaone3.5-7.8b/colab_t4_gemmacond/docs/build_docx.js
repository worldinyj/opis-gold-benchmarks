// 진행현황 md → docx 생성기. md가 원본이고 docx는 항상 여기서 다시 만든다(손으로 고치지 않음).
//   cd docs && npm install && node build_docx.js [입력.md ...]
// 기본 입력: 진행현황_및_결과기록.md, EXAONE_Gemma조건_QLoRA_작업계획서.md → 같은 이름의 .docx
// 지원 문법(이 문서들에 쓰는 것만): # ~ ####, 표(| … |), 글머리 '- '(들여쓰기 2칸 = 2단계), 번호 '1. ',
//   코드 블록(```), 인라인 **굵게**·`코드`, 빈 줄로 문단 구분.
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, HeadingLevel,
  AlignmentType, WidthType, ShadingType, BorderStyle, LevelFormat, Footer, PageNumber,
} = require("docx");

const FONT = "맑은 고딕";
const MONO = "Consolas";
const PAGE_W = 11906, MARGIN = 1134; // A4, 여백 2cm
const CONTENT_W = PAGE_W - 2 * MARGIN;

function inline(text, base = {}) {
  // **굵게**, `코드` 처리
  const runs = [];
  const re = /(\*\*[^*]+\*\*|`[^`]+`)/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) runs.push(new TextRun({ text: text.slice(last, m.index), font: FONT, ...base }));
    const t = m[0];
    if (t.startsWith("**")) runs.push(new TextRun({ text: t.slice(2, -2), bold: true, font: FONT, ...base }));
    else runs.push(new TextRun({ text: t.slice(1, -1), font: MONO, ...base, size: (base.size || 20) - 1 }));
    last = m.index + t.length;
  }
  if (last < text.length) runs.push(new TextRun({ text: text.slice(last), font: FONT, ...base }));
  return runs.length ? runs : [new TextRun({ text: "", font: FONT, ...base })];
}

function splitRow(line) {
  // 표 행 → 셀. `…` 안의 | 는 구분자로 보지 않는다.
  const s = line.trim().replace(/^\|/, "").replace(/\|$/, "");
  const cells = [];
  let cur = "", code = false;
  for (const ch of s) {
    if (ch === "`") code = !code;
    if (ch === "|" && !code) { cells.push(cur.trim()); cur = ""; } else cur += ch;
  }
  cells.push(cur.trim());
  return cells;
}

function table(rows) {
  const header = splitRow(rows[0]);
  const body = rows.slice(2).map(splitRow);
  const n = header.length;
  // 열 너비: 글자 수 비례(최소 8%)
  const lens = header.map((h, i) => Math.max(h.length, ...body.map((r) => (r[i] || "").length)));
  const raw = lens.map((l) => Math.max(l, 6));
  const tot = raw.reduce((a, b) => a + b, 0);
  let widths = raw.map((l) => Math.max(Math.floor((CONTENT_W * l) / tot), Math.floor(CONTENT_W * 0.08)));
  const scale = CONTENT_W / widths.reduce((a, b) => a + b, 0);
  widths = widths.map((w) => Math.floor(w * scale));
  widths[n - 1] += CONTENT_W - widths.reduce((a, b) => a + b, 0);
  const border = { style: BorderStyle.SINGLE, size: 4, color: "BFBFBF" };
  const borders = { top: border, bottom: border, left: border, right: border };
  const cell = (text, i, head) =>
    new TableCell({
      width: { size: widths[i], type: WidthType.DXA },
      borders,
      shading: head ? { type: ShadingType.CLEAR, color: "auto", fill: "E8EEF7" } : undefined,
      margins: { top: 40, bottom: 40, left: 80, right: 80 },
      children: [new Paragraph({ children: inline(text || "", { size: 17, bold: head || undefined }) })],
    });
  return new Table({
    width: { size: CONTENT_W, type: WidthType.DXA },
    columnWidths: widths,
    rows: [
      new TableRow({ tableHeader: true, children: header.map((h, i) => cell(h, i, true)) }),
      ...body.map((r) => new TableRow({ children: header.map((_, i) => cell(r[i], i, false)) })),
    ],
  });
}

function convert(md) {
  const lines = md.replace(/\r/g, "").split("\n");
  const out = [];
  let title = null;
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (!line.trim()) continue;
    if (line.startsWith("```")) {
      const code = [];
      for (i++; i < lines.length && !lines[i].startsWith("```"); i++) code.push(lines[i]);
      for (const c of code)
        out.push(new Paragraph({
          shading: { type: ShadingType.CLEAR, color: "auto", fill: "F4F4F4" },
          spacing: { before: 0, after: 0 },
          children: [new TextRun({ text: c || " ", font: MONO, size: 17 })],
        }));
      out.push(new Paragraph({ children: [] }));
      continue;
    }
    const h = line.match(/^(#{1,4}) (.*)$/);
    if (h) {
      const lvl = h[1].length;
      if (lvl === 1 && !title) { title = h[2]; out.push(new Paragraph({ heading: HeadingLevel.TITLE, children: inline(h[2]) })); continue; }
      const map = { 1: HeadingLevel.HEADING_1, 2: HeadingLevel.HEADING_1, 3: HeadingLevel.HEADING_2, 4: HeadingLevel.HEADING_3 };
      out.push(new Paragraph({ heading: map[lvl], children: inline(h[2]) }));
      continue;
    }
    if (line.trim().startsWith("|")) {
      const rows = [];
      for (; i < lines.length && lines[i].trim().startsWith("|"); i++) rows.push(lines[i]);
      i--;
      out.push(table(rows));
      out.push(new Paragraph({ spacing: { after: 60 }, children: [] }));
      continue;
    }
    const b = line.match(/^(\s*)- (.*)$/);
    if (b) {
      out.push(new Paragraph({ numbering: { reference: "bullets", level: Math.min(Math.floor(b[1].length / 2), 2) }, children: inline(b[2]) }));
      continue;
    }
    const n = line.match(/^(\s*)\d+\. (.*)$/);
    if (n) {
      out.push(new Paragraph({ numbering: { reference: "numbers", level: 0 }, children: inline(n[2]) }));
      continue;
    }
    out.push(new Paragraph({ children: inline(line.trim()) }));
  }
  return { title, children: out };
}

function build(mdPath) {
  const { title, children } = convert(fs.readFileSync(mdPath, "utf8"));
  const heading = (size, before, after) => ({ run: { font: FONT, size, bold: true, color: "1F3864" }, paragraph: { spacing: { before, after }, keepNext: true } });
  const doc = new Document({
    creator: "exaone-qlora",
    title: title || path.basename(mdPath, ".md"),
    styles: {
      default: { document: { run: { font: FONT, size: 20 }, paragraph: { spacing: { after: 80, line: 300 } } } },
      paragraphStyles: [
        { id: "Title", name: "Title", basedOn: "Normal", run: { font: FONT, size: 34, bold: true, color: "1F3864" }, paragraph: { spacing: { before: 0, after: 200 }, keepNext: true } },
        { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, ...heading(28, 320, 120), paragraph: { spacing: { before: 320, after: 120 }, keepNext: true, outlineLevel: 0 } },
        { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, ...heading(24, 240, 100), paragraph: { spacing: { before: 240, after: 100 }, keepNext: true, outlineLevel: 1 } },
        { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true, ...heading(21, 200, 80), paragraph: { spacing: { before: 200, after: 80 }, keepNext: true, outlineLevel: 2 } },
      ],
    },
    numbering: {
      config: [
        { reference: "bullets", levels: [0, 1, 2].map((l) => ({ level: l, format: LevelFormat.BULLET, text: ["•", "◦", "▪"][l], alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 360 * (l + 1), hanging: 260 } } } })) },
        { reference: "numbers", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 360, hanging: 260 } } } }] },
      ],
    },
    sections: [{
      properties: { page: { size: { width: PAGE_W, height: 16838 }, margin: { top: MARGIN, bottom: MARGIN, left: MARGIN, right: MARGIN } } },
      footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 16 })] })] }) },
      children,
    }],
  });
  const out = mdPath.replace(/\.md$/, ".docx");
  return Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(out, buf); console.log("→", out, `${(buf.length / 1024).toFixed(0)}KB`); });
}

const inputs = process.argv.slice(2);
const files = inputs.length ? inputs : ["진행현황_및_결과기록.md", "EXAONE_Gemma조건_QLoRA_작업계획서.md"].map((f) => path.join(__dirname, f));
Promise.all(files.map(build)).catch((e) => { console.error(e); process.exit(1); });
