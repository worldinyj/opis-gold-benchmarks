// 결과보고서.md → 한글(HWPX). 사용: node report/build_hwpx.mjs [출력.hwpx]
// kordoc(https://github.com/chrisryugj/kordoc, MIT)의 Markdown→HWPX 변환(공문서 '보고서' 서식)을 쓴다.
//   설치: report 폴더에서 npm install kordoc
// kordoc 규칙에 맞춘 전처리:
//   - 장(##)·절(###) 번호는 kordoc이 Ⅰ·□ 기호로 붙이므로 원본의 "1." "2.1" 번호를 뗀다.
//   - '개정 이력'은 장이 아닌 굵은 문단으로 바꿔, Ⅰ=1장(요약)부터 번호가 원본과 같게 한다.
//   - 그림은 파일 이름(figures/ 제외)을 키로 PNG 바이트를 images 옵션에 넘긴다.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const DIR = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.resolve(process.argv[2] || path.join(DIR, "..", "docs", "보고서", "sLLM_QLoRA_결과보고서.hwpx"));

let md = fs.readFileSync(path.join(DIR, "결과보고서.md"), "utf8").replace(/\r/g, "");
md = md
  .replace(/^## 개정 이력$/m, "**개정 이력**")
  .replace(/^## (\d+)\.\s+/gm, "## ")
  .replace(/^## 부록\.\s*/m, "## 부록 ")
  .replace(/^### \d+\.\d+\s+/gm, "### ")
  .replace(/!\[([^\]]*)\]\(figures\/([^)]+)\)/g, (_, alt, f) => `![${alt || f}](${f})`);

// 그림 바이트는 images 옵션으로 직접 넘긴다(CLI 경로 해석은 자리표시자만 넣는 경우가 있음).
const images = {};
for (const f of fs.readdirSync(path.join(DIR, "figures")).filter((f) => f.endsWith(".png"))) {
  images[f] = new Uint8Array(fs.readFileSync(path.join(DIR, "figures", f)));
}
const { markdownToHwpx } = await import("kordoc");
const hwpx = await markdownToHwpx(md, { gongmun: { preset: "report" }, images });
fs.mkdirSync(path.dirname(OUT), { recursive: true });
fs.writeFileSync(OUT, Buffer.from(hwpx));
console.log("→", OUT);
