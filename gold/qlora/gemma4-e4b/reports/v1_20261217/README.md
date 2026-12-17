# 중간 결과보고서 v1.0 (2026-12-17 KST)

KHNP 안전문화 평가용 sLLM(Gemma 4 E4B) QLoRA 파인튜닝 중간 결과보고서입니다. 반영 범위: Mac R1~R27, Colab fold_0 1차 실험(구 베이스 NF4).

| 파일 | 설명 |
|---|---|
| [`Gemma4_E4B_QLoRA_학습결과보고서_v1_20261217.docx`](Gemma4_E4B_QLoRA_학습결과보고서_v1_20261217.docx) | Word 원본 (A4 28쪽) |
| [`Gemma4_E4B_QLoRA_학습결과보고서_v1_20261217.md`](Gemma4_E4B_QLoRA_학습결과보고서_v1_20261217.md) | 같은 내용의 마크다운 동반본 (GitHub에서 바로 읽기, 그림 7개 + 그림별 [그림 해석], 7장 기술용어 풀이) |
| [`assets/`](assets/) | 그림 원본 SVG 7개 |
| [`UPDATE_GUIDE.md`](UPDATE_GUIDE.md) | 새 결과를 넣어 다음 버전을 만드는 방법 |
| `build_charts.py`, `build_report.py`, `docx_to_md.py` | 그림 · Word · 마크다운 생성 스크립트 |
| [`data/`](data/) | `report_data.json`(수치 단일 원천), `scores/`(fp32 점수 파일), `meta_valid/`(골드 라벨) |

> v1.0 이후 완료된 Mac R28(s0 fold_2)과 3-fold OOF 요약은 [Mac 실험 기록](../../../results_gemma4-e4b-it-qat4bit_mlx_m2-24gb.md)에 먼저 반영되어 있고, 보고서 v1.1에서 반영할 예정입니다.
