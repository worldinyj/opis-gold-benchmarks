# 결과보고서 생성 도구

`결과보고서.md` 한 벌에서 Word(.docx)와 한글(.hwpx) 보고서를 함께 만든다. 보고서를 고칠 때는 이 Markdown만 고치고 다시 생성한다.

| 파일 | 역할 |
| --- | --- |
| 결과보고서.md | 보고서 본문 원본 (이 파일만 고치면 됨) |
| figures/*.png, *.svg | 그림 (make_figures.py가 결과 파일에서 생성) |
| make_figures.py | 그림 생성 (Python + matplotlib, 맑은 고딕 글꼴) |
| build_docx.js | Markdown → Word (npm 패키지 docx) |
| build_hwpx.mjs | Markdown → 한글 HWPX (npm 패키지 kordoc, 공문서 '보고서' 서식) |

## 생성 방법

```
npm install                 # docx, kordoc 설치 (Node.js 20 이상)
python make_figures.py      # 그림 다시 만들기 (results/ 결과 파일 필요, 그림만 고칠 때)
node build_docx.js 출력.docx
node build_hwpx.mjs 출력.hwpx
```

## Markdown 작성 규칙

- `# 제목` 1개(표지), 바로 아래 `> 한 문장 요약 …하고자 함.`(kordoc 보고서 서식의 요약 상자)
- `## N. 장 제목`, `### N.N 절 제목` — 한글 변환 때 번호는 떼고 Ⅰ·□ 기호를 kordoc이 붙인다.
- 그림: `![](figures/파일.png)` 다음 줄에 `**그림 N.** 캡션`, 그 다음 줄에 `> 그림 해석: …`
- 표는 GitHub 형식(`| a | b |`), 글머리는 `- `, 굵게는 `**…**`
- 갱신 시 맨 위 '문서 판'과 '개정 이력' 표에 한 줄 추가

## kordoc 사용 시 주의 (확인한 사항)

- CLI(`kordoc generate`)로 하위 폴더 그림을 쓰면 그림이 빠지거나 67바이트 자리표시자만 들어간다.
  → 라이브러리 `markdownToHwpx(md, { gongmun: { preset: "report" }, images: { "파일.png": Uint8Array } })`로
  그림 바이트를 직접 넘기고, Markdown의 그림 경로는 파일 이름만 쓴다(build_hwpx.mjs 참고).
- 한컴오피스 2022에서 열어 그림·표·장 번호가 정상 표시되는 것을 확인했다.
