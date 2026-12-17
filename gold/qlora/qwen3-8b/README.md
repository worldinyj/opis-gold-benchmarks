# Qwen3-8B QLoRA 실험

원전 사건보고서 발췌를 읽고 KHNP 안전문화 **40개 속성**의 취약 여부(T-A)를 판정하도록 **Qwen3-8B**(4bit, `unsloth/Qwen3-8B-unsloth-bnb-4bit`)를 QLoRA로 학습시킨 실험입니다.
학습은 **Google Colab 무료 T4 16GB**, 데이터 구축·채점 집계·웹 앱은 **Windows 로컬**에서 했습니다. 같은 저장소의 Gemma 4 E4B 실험([`../gemma4-e4b/`](../gemma4-e4b/README.md))과는 별개 계열입니다.

| 폴더 | 내용 |
|---|---|
| [`colab_t4/`](colab_t4/) | 작업 저장소 전체 사본(코드·Colab 노트북 생성기·결과 요약 JSON·문서·웹 앱). 학습 데이터·어댑터·로그 제외 |
| [`reports/v1_20261217/`](reports/v1_20261217/) | 결과보고서 v1.0 (Word + 한글 HWPX + 마크다운 원본 + 그림 SVG/PNG) |

## 실험 기록 (계속 갱신)
- [진행현황 및 결과기록](colab_t4/docs/진행현황_및_결과기록.md) — 계획 대비 실행결과 표(§5), 변경 이력(§6), 단계별 누적 기록(§7)
- [작업계획서](colab_t4/docs/Qwen_QLoRA_파인튜닝_작업계획서.md) · [모델카드](colab_t4/docs/모델카드.md) · [다음 개선 계획](colab_t4/docs/다음_개선_계획.md)

## 핵심 결과 (v1.0 기준, 2026-12-17)
| 구분 | 데이터 | AUC | F1 | 정밀도 | 재현율 |
|---|---|---|---|---|---|
| 기본 모델(학습 전) | test 204 | 0.872 | 0.427 | 0.28 | 0.95 |
| **QLoRA v2 ckpt-92** | test 204 (1회 채점) | **0.973** | **0.816** (95% CI 0.64–0.91) | 0.79 | 0.84 |
| v2, 근거 문단 없이 BM25 발췌만 (실사용 조건) | valid 183 | 0.841 | 0.651 | — | 0.56 |
| 방안 A: 슬라이딩 창 + 최댓값 | valid 183 | 0.898 | 0.657 | 0.53 | 0.86 |
| 방안 B: 창 형식 재학습 | valid 183 | 학습 중 | | | |

- 판정 방식: `{"vulnerable":` 다음 토큰의 P(true)/(P(true)+P(false)) = p_weak, 문턱값 0.5.
- 발견: 정답셋 입력은 근거 문단이 앞에 오는데 실사용(BM25 발췌)은 그렇지 않아 성능이 떨어짐(학습·실사용 불일치). 방안 A(창 나눠 읽기)로 재현율은 회복, 오탐이 늘어 방안 B(창 형식으로 재학습) 진행 중.

## 재현 메모
- 정답셋 고정 커밋: **`1921921a`** (이 저장소). Gemma 실험의 `619ed32ee7`과 다르니 수치 비교 시 주의.
- 데이터: `colab_t4/scripts/build_dataset.py --gold-dir <이 저장소 clone>` → `data/`(올리지 않음). 창 형식은 `build_windows.py`, `build_windows_train.py`.
- 학습: `colab_t4/scripts/train_qlora.py` (LR 5e-5, LoRA r16, MAX_LEN 4096, grad_accum 8, decision 가중치 16). Colab 노트북은 `colab_t4/colab/make_*_notebook.py`로 생성.
- 채점: `eval_pweak.py`(예제 단위), `eval_windows.py`(창 단위, 중단 후 재개 가능). 결과 요약은 `colab_t4/results/colab/`(점수만, 원문 없음).
- 패키지 버전: `colab_t4/requirements.lock`(Windows), `colab_t4/results/colab/qwen3-8b-ta-4096/requirements-colab.lock`(Colab).
- 올리지 않은 것: 어댑터 가중치, 학습 데이터 사본(`data/`), 실행 폴더(`runs/`), 로그.
