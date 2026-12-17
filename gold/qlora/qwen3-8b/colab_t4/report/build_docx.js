// 결과보고서.md → Word(.docx). 사용: node report/build_docx.js [출력.docx]
// 지원하는 Markdown: # 제목(표지) / ## 장 / ### 절 / 문단 / - 글머리 / | 표 | / ![](그림.png) / **그림 N.** 캡션 /
//                    > 인용(표지 요약·그림 해석 상자) / **굵게**
// 그림은 같은 이름의 .svg를 본문에, .png를 대체 이미지로 넣는다(SVG를 못 그리는 프로그램은 PNG 표시).
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, ImageRun, Header, Footer,
  AlignmentType, HeadingLevel, LevelFormat, BorderStyle, WidthType, ShadingType, PageNumber,
  TableOfContents, PageBreak,
} = require("docx");

const DIR = __dirname;
const SRC = path.join(DIR, "결과보고서.md");
const OUT = process.argv[2] || path.join(DIR, "..", "docs", "보고서", "sLLM_QLoRA_결과보고서.docx");
const FONT = "맑은 고딕";
const PAGE_W = 11906, MARGIN = 1300, CONTENT_W = PAGE_W - 2 * MARGIN; // A4
const COLOR = { ink: "1F2933", sub: "52606D", accent: "2E6DB4", line: "C9D2DC", head: "E8EEF5", note: "F4F7FB" };

const lines = fs.readFileSync(SRC, "utf8").replace(/\r/g, "").split("\n");

function runs(text, base = {}) {
  // **굵게** 처리
  const out = [];
  text.split(/(\*\*[^*]+\*\*)/).forEach((t) => {
    if (!t) return;
    const b = t.startsWith("**") && t.endsWith("**");
    out.push(new TextRun({ text: b ? t.slice(2, -2) : t, bold: b || base.bold, font: FONT, size: base.size, color: base.color }));
  });
  return out;
}

function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}

function image(rel) {
  const png = path.join(DIR, rel);
  const svg = png.replace(/\.png$/, ".svg");
  const { w, h } = pngSize(png);
  const widthPx = Math.round((CONTENT_W / 1440) * 96); // 본문 폭(픽셀, 96dpi)
  const tr = { width: widthPx, height: Math.round((widthPx * h) / w) };
  const img = fs.existsSync(svg)
    ? new ImageRun({ type: "svg", data: fs.readFileSync(svg), transformation: tr,
                     fallback: { type: "png", data: fs.readFileSync(png) }, altText: { title: rel, description: rel, name: rel } })
    : new ImageRun({ type: "png", data: fs.readFileSync(png), transformation: tr, altText: { title: rel, description: rel, name: rel } });
  return new Paragraph({ children: [img], alignment: AlignmentType.CENTER, spacing: { before: 160, after: 60 }, keepNext: true });
}

function cell(text, width, header, shade) {
  return new TableCell({
    width: { size: width, type: WidthType.DXA },
    shading: header ? { fill: COLOR.head, type: ShadingType.CLEAR, color: "auto" } : shade ? { fill: shade, type: ShadingType.CLEAR, color: "auto" } : undefined,
    margins: { top: 70, bottom: 70, left: 110, right: 110 },
    children: [new Paragraph({ children: runs(text, { bold: header, size: 19 }), spacing: { after: 0, line: 290 } })],
  });
}

function table(rows) {
  const data = rows.filter((r) => !/^\|\s*-{3}/.test(r)).map((r) => r.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim()));
  const n = data[0].length;
  // 열 폭: 글자 수 비례(최소·최대 제한)
  const len = Array.from({ length: n }, (_, j) => Math.max(...data.map((r) => (r[j] || "").length)));
  const weight = len.map((l) => Math.min(Math.max(l, 4), 60));
  const tot = weight.reduce((a, b) => a + b, 0);
  const widths = weight.map((w) => Math.floor((CONTENT_W * w) / tot));
  widths[n - 1] += CONTENT_W - widths.reduce((a, b) => a + b, 0);
  const border = { style: BorderStyle.SINGLE, size: 4, color: COLOR.line };
  return new Table({
    width: { size: CONTENT_W, type: WidthType.DXA },
    columnWidths: widths,
    borders: { top: border, bottom: border, left: border, right: border, insideHorizontal: border, insideVertical: border },
    rows: data.map((r, i) => new TableRow({ tableHeader: i === 0, cantSplit: true,
      children: r.map((c, j) => cell(c, widths[j], i === 0)) })),
  });
}

function noteBox(text, cover) {
  const label = text.match(/^(그림 해석:)\s*/);
  const body = label ? text.slice(label[0].length) : text;
  const children = [];
  if (label) children.push(new TextRun({ text: "그림 해석  ", bold: true, color: COLOR.accent, font: FONT, size: 20 }));
  children.push(...runs(body, { size: cover ? 22 : 20 }));
  return new Paragraph({
    children,
    shading: { fill: cover ? "EAF1FA" : COLOR.note, type: ShadingType.CLEAR, color: "auto" },
    border: { left: { style: BorderStyle.SINGLE, size: 18, color: COLOR.accent, space: 8 } },
    indent: { left: 160, right: 160 },
    spacing: { before: 80, after: 240, line: 340 },
  });
}

// ---------------------------------------------------------------- 본문 변환
const body = [];
let title = "", tableBuf = [], i = 0, seenCover = false;
const flushTable = () => { if (tableBuf.length) { body.push(table(tableBuf)); body.push(new Paragraph({ spacing: { after: 120 }, children: [] })); tableBuf = []; } };

for (; i < lines.length; i++) {
  const l = lines[i];
  if (l.startsWith("|")) { tableBuf.push(l); continue; }
  flushTable();
  if (!l.trim()) continue;
  if (l.startsWith("# ")) {
    title = l.slice(2).trim();
    body.push(new Paragraph({ spacing: { before: 1800, after: 200 }, children: [new TextRun({ text: "결과보고서", font: FONT, size: 24, color: COLOR.sub })] }));
    body.push(new Paragraph({ heading: HeadingLevel.TITLE, children: [new TextRun({ text: title, font: FONT })] }));
    continue;
  }
  if (l.startsWith("## ")) {
    const h = l.slice(3).trim();
    if (!seenCover && /^1\./.test(h)) { // 표지·개정이력 다음에 목차
      seenCover = true;
      body.push(new Paragraph({ children: [new PageBreak()] }));
      body.push(new Paragraph({ children: [new TextRun({ text: "목차", bold: true, font: FONT, size: 30 })], spacing: { after: 200 } }));
      body.push(new TableOfContents("목차", { hyperlink: true, headingStyleRange: "1-2" }));
      body.push(new Paragraph({ children: [new PageBreak()] }));
    } else if (seenCover && /^(10\.|부록)/.test(h)) { // 용어 해설·부록만 새 쪽에서 시작
      body.push(new Paragraph({ children: [new PageBreak()] }));
    }
    body.push(new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun({ text: h, font: FONT })] }));
    continue;
  }
  if (l.startsWith("### ")) { body.push(new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text: l.slice(4).trim(), font: FONT })] })); continue; }
  const im = l.match(/^!\[[^\]]*\]\(([^)]+)\)/);
  if (im) { body.push(image(im[1])); continue; }
  if (/^\*\*그림 \d+\.\*\*/.test(l)) {
    body.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 120 }, children: runs(l, { size: 19, color: COLOR.sub }) }));
    continue;
  }
  if (l.startsWith("> ")) { body.push(noteBox(l.slice(2).trim(), !seenCover)); continue; }
  if (l.startsWith("- ")) {
    body.push(new Paragraph({ numbering: { reference: "bullets", level: 0 }, spacing: { after: 80, line: 340 }, children: runs(l.slice(2)) }));
    continue;
  }
  body.push(new Paragraph({ spacing: { after: 140, line: 340 }, children: runs(l) }));
}
flushTable();

const version = (fs.readFileSync(SRC, "utf8").match(/문서 판 \| ([^|]+)\|/) || [, ""])[1].trim();
const heading = (size, before, after, color) => ({
  run: { font: FONT, size, bold: true, color },
  paragraph: { spacing: { before, after }, keepNext: true, keepLines: true },
});

const doc = new Document({
  creator: "qwen-qlora", title,
  styles: {
    default: { document: { run: { font: FONT, size: 21, color: COLOR.ink } } },
    paragraphStyles: [
      { id: "Title", name: "Title", basedOn: "Normal", next: "Normal", ...heading(40, 0, 600, COLOR.ink) },
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 30, bold: true, color: COLOR.accent },
        paragraph: { spacing: { before: 480, after: 240 }, keepNext: true, outlineLevel: 0,
                     border: { bottom: { style: BorderStyle.SINGLE, size: 8, color: COLOR.accent, space: 4 } } } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        ...heading(25, 300, 140, COLOR.ink), paragraph: { spacing: { before: 300, after: 140 }, keepNext: true, outlineLevel: 1 } },
    ],
  },
  numbering: { config: [{ reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
    style: { paragraph: { indent: { left: 400, hanging: 260 } } } }] }] },
  features: { updateFields: true },
  sections: [{
    properties: { page: { size: { width: PAGE_W, height: 16838 }, margin: { top: 1300, bottom: 1300, left: MARGIN, right: MARGIN } } },
    headers: { default: new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT,
      children: [new TextRun({ text: `sLLM QLoRA 결과보고서 · ${version}`, font: FONT, size: 16, color: COLOR.sub })] })] }) },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER,
      children: [new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 18, color: COLOR.sub })] })] }) },
    children: body,
  }],
});

fs.mkdirSync(path.dirname(OUT), { recursive: true });
Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(OUT, buf); console.log("→", OUT); });
