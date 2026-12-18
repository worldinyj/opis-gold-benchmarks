# 보고서 업데이트 가이드 (R28 이후)

이 폴더는 실험이 진행될 때마다 같은 틀로 다시 만드는 누적형 보고서입니다.
수치는 모두 `data/report_data.json` 한 곳에서 읽고, 그림은 실제 점수 파일(jsonl)로 다시 그립니다.

## 폴더 구성
| 경로 | 역할 |
|---|---|
| `data/report_data.json` | 단일 원천(Single Source of Truth): 실행별 지표, fold 정보, 기준선, Colab 이슈, 업데이트 이력/슬롯, R1~R27 색인 원문 |
| `build_charts.py` | 그림 1~6 생성 → `assets/*.svg`(벡터, 글꼴 path 내장) + `assets/*.png`(300 DPI) |
| `build_report.py` | Word 보고서 생성. 표는 JSON에서 자동, 서술 문장은 각 장 함수(ch1~ch7)에 있음 |
| `assets/` | 그림 원본(SVG)과 Word 삽입본(PNG) |
| `*_v1_20261217.docx` | 최종 보고서 / 같은 이름 `.pdf`는 LibreOffice QA 렌더본 |

## 새 실행(R28 등)을 넣는 순서
1. **로그 확인**: Mac 로그(`results_gemma4-e4b-it-qat4bit_mlx_m2-24gb.md`)나 Colab 기록에서 확정된 수치만 씁니다. 추정치는 넣지 않습니다.
2. **JSON 수정** (`data/report_data.json`)
   - `runs_current`의 `R28` 항목에 `auc, f1_05, precision, recall, tp, fp, fn, pred_weak, best_f1, best_thr, sd_logit_p, p_range, macro_f1, rollup_f1, date_kst, duration, val_loss{iters, values}`를 채우고 `status`를 `"완료"`로 바꿉니다.
   - 점수 파일을 `/workspace/cv_scores/fp32/`에 두고 `score_file` 경로가 맞는지 확인합니다.
   - 새 Colab 실행은 `runs_current`에 새 항목을 추가합니다(예: `"id": "C-QAT-s0f0", "platform": "Colab", "seed": 0, "fold": "fold_0"`). 성적표는 platform/seed/fold로 자동으로 찾습니다. 구 베이스 항목(`C-S7`)은 비교 기록으로 남기되, 새 항목을 표에 쓰려면 `run_for()`가 먼저 찾도록 구 항목의 `platform`을 `"Colab-old"`로 바꿉니다.
   - 합산 분석을 했다면 `pooled_s0` / `pooled_both`를 `pooled_s1`과 같은 형식으로 추가합니다.
   - `meta.version`(예: `v1.1`), `meta.base_date`, `meta.scope`, `meta.output_docx`(예: `Gemma4_E4B_QLoRA_학습결과보고서_v1.1_20261220.docx`)를 바꿉니다.
   - `update_history`에 한 줄 추가, `planned_updates`의 상태를 갱신합니다.
3. **표준편차 규약**: sd(logit p)는 로그와 같게 **모집단 표준편차(ddof=0)** 입니다. 표본 sd(n−1)를 받았으면 점수 파일에서 다시 계산합니다.
   ```python
   import json, numpy as np
   d=[a["logp_true"]-a["logp_false"] for l in open(path) for a in json.loads(l)["attributes"]]  # 골드 라벨 행만 쓰려면 build_charts.load_rows 사용
   print(np.std(d))   # ddof=0
   ```
4. **서술 고치기** (`build_report.py`): 1장 핵심 결론, 4장(새 fold 해석), 6장 성과/과제 표, 해당 그림의 [그림 해석] 문장을 새 결과에 맞게 고칩니다. 그림 해석 안의 숫자도 확인합니다(일부는 JSON에서 자동, 일부는 문장에 직접 적혀 있음).
5. **필요 시 그림 대상 추가** (`build_charts.py`): 분포(fig4)·산점도(fig5)는 실행 ID 목록(`ids`, `pairs`)을 바꿔 R28을 넣을 수 있습니다. 그림 2·3은 JSON에서 자동으로 R28을 그립니다(R28 val_loss를 그림 3에 굵게 넣으려면 `style`에 추가).
6. **재생성**
   ```bash
   cd /workspace/reports/qlora_report
   /workspace/.venv-report/bin/python build_charts.py
   /workspace/.venv-report/bin/python build_report.py
   ```
   (가상환경이 없으면: `python3 -m venv /workspace/.venv-report && /workspace/.venv-report/bin/pip install matplotlib python-docx numpy scipy`)
7. **시각 QA (필수)**
   ```bash
   soffice --headless --convert-to pdf --outdir /tmp/qa *.docx
   pdftoppm -png -r 150 /tmp/qa/*.pdf /tmp/qa/pg
   ```
   표지·성적표·모든 그림 페이지·용어 풀이 페이지를 열어 글꼴 깨짐, 라벨 겹침, 잘린 그림, 빈 페이지가 없는지 확인합니다.

## 참고
- 한글 글꼴: 그림은 `Noto Sans CJK KR`(박스 설치), SVG는 글자를 path로 내장해 어느 뷰어에서도 같게 보입니다. Word 본문 글꼴은 `맑은 고딕`이며, 박스 QA에서는 `~/.config/fontconfig/fonts.conf` 별칭으로 Noto Sans CJK KR을 씁니다. Mac Pages처럼 맑은 고딕이 없는 환경에서는 대체 글꼴로 보여 쪽 나눔이 조금 달라질 수 있습니다.
- 장 제목은 `page_break_before` 속성으로 새 쪽에서 시작합니다(빈 쪽 방지). 쪽 나눔 문단을 따로 넣지 마세요.
- 시각은 모두 KST(UTC+9). UTC로 찍힌 Colab 로그는 +9시간 해서 적습니다.

## 저장소 사본 안내 (2026-12-17 추가)

이 폴더는 GitHub `worldinyj/opis-gold-benchmarks` 의 `gold/qlora/gemma4-e4b/reports/v1_20261217/` 에도 보관합니다.

| 경로 | 역할 |
|---|---|
| `Gemma4_E4B_QLoRA_학습결과보고서_v1_20261217.md` | Word 보고서와 내용이 같은 마크다운 동반본. 그림은 `assets/*.svg`를 상대 경로로 넣었습니다 |
| `docx_to_md.py` | `.docx` → `.md` 변환기. `python docx_to_md.py <보고서.docx> <출력.md>` |
| `data/scores/` | 그림 4·5를 그리는 데 쓴 fp32 점수 파일 사본 (Mac s0·s1 × fold_0~2, Colab 구 베이스 s0 fold_0) |
| `data/meta_valid/` | 골드 라벨 `meta_valid.jsonl` 사본 (fold_0~2) |

- **그림 파일**: 저장소에는 가벼운 벡터 원본 `assets/*.svg`만 둡니다. SVG는 GitHub에서 그대로 보이고, Word에 넣는 300 DPI `assets/*.png`는 `build_charts.py`를 실행하면 다시 만들어집니다. QA용 PDF는 저장소에 올리지 않습니다.
- **경로 자동 대체**: `build_charts.py`는 `report_data.json`에 적힌 원래 경로(작업 컴퓨터의 절대 경로)에 파일이 없으면 `data/scores/`, `data/meta_valid/<fold>/` 사본을 대신 읽습니다.
- **업데이트 때**: `.docx`를 새로 만든 뒤 `docx_to_md.py`로 같은 이름의 `.md`도 함께 만들고, 두 파일을 같이 올립니다.
  ```bash
  python build_charts.py
  python build_report.py
  python docx_to_md.py Gemma4_E4B_QLoRA_학습결과보고서_v1.1_<날짜>.docx Gemma4_E4B_QLoRA_학습결과보고서_v1.1_<날짜>.md
  ```
