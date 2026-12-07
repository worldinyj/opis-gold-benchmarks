# EXAONE-Deep-7.8B MLX 4-bit QLoRA 파인튜닝 계획서

- **작성일:** 2026-12-07 (v1.1 — 기술 검토 반영)
- **대상 베이스 모델:** `LGAI-EXAONE/EXAONE-Deep-7.8B` (HF 리비전 고정: `8a12067`, 로컬 4-bit MLX 양자화 변환)
- **대상 데이터셋:** [`worldinyj/opis-gold-benchmarks`](https://github.com/worldinyj/opis-gold-benchmarks) (`gold/qlora/` 및 검증된 S3b 산출물)
- **실행 환경:** Apple M4 / 통합 메모리 16GB / macOS (`uv` + Python 3.12 + `mlx-lm`)
- **거버넌스 상태:** 연구·벤치마크용 프로토타입 (`approved: false`, `can_ship: false`)

---

## 1. 프로젝트 목표 및 범위

공개 OPIS 원전 사건조사보고서 38건(`ROOT-001`~`ROOT-038`)에서 구축된 **KHNP 원자력안전문화 10원칙·40속성 골드 벤치마크 데이터**를 활용해, 로컬 Apple Silicon 환경에서 `EXAONE-Deep-7.8B`를 **4-bit QLoRA (`mlx-lm`)**로 파인튜닝합니다.

### 모델 선정 근거
EXAONE 후속 세대로 `EXAONE 4.0` (32B / 1.2B, 2025.07), `K-EXAONE` (대형 MoE, 2025.12~2026), `EXAONE 4.5` (33B VLM, 2026.04)가 공개되었으나, **10B 전후(7B~14B) 구간 신모델은 출시되지 않았고 32B급은 16GB 통합 메모리에서 QLoRA 학습이 불가**합니다. 따라서 로컬 16GB 환경에서 최대 성능을 노릴 수 있는 최신 10B급 오픈 웨이트 모델로 `EXAONE-Deep-7.8B`를 선정합니다. *(참고: 추론 모드 on/off가 가능하고 속도가 빠른 `LGAI-EXAONE/EXAONE-4.0-1.2B`는 필요 시 경량 비교군으로 활용할 수 있습니다.)*

### 핵심 목표
1. **주 태스크 (`T-A`, 속성 취약 판정):** 보고서 발췌와 단일 속성 정의가 주어졌을 때, 취약 여부(`vulnerable`), 사유(`rationale`), 원문 글자 그대로의 인용 근거(`evidence`: `span_id`, `quote`)를 지정된 JSON 스키마로 정확히 산출.
2. **근거 충실성 확보:** 원문에 없는 인용을 생성(Hallucination)하지 않고, `opis-gold-benchmarks`의 결정적 검증 기준(`verify_quotes.py` NFC/공백 정규화 부분 문자열 일치)을 높은 비율로 통과.
3. **로컬 16GB M4 재현성:** Apple M4 16GB 통합 메모리 한계 내에서 OOM 없이 안정적으로 학습·검증·평가 가능한 경량 파이프라인 구축.

### 범위 외 및 라이선스·승인 제약
- **학습 제외 항목:** 원 저장소 정책에 따라 교육용 토론 질문, 가상 시나리오, 실천과제(`S4b`)는 학습에서 제외합니다.
- **라이선스 (`EXAONE AI Model License 1.1-NC`):**
  - 연구 및 비상업적 목적에 한해 허용됩니다.
  - **명명 규칙:** 파생 모델 및 어댑터 이름은 반드시 **`EXAONE`으로 시작**해야 합니다(예: `EXAONE-Deep-7.8B-OPIS-QLoRA`).
  - **배포 및 출력물 권리:** LG AI Research의 사전 서면 동의 없이 외부 배포가 제한되며, 모델 출력물에 대한 권리 조항을 포함한 공식 `LICENSE` 원문을 준수합니다.
- **승인 게이트:** 현재 `opis-gold-benchmarks`의 `gold/qlora/` 데이터는 3-AI 합의 기준 **Grade B**(전문가 최종 승인 전, `approved: false`, `can_ship: false`) 상태이므로, 파인튜닝된 어댑터 또한 현장 적용·외부 배포가 아닌 내부 연구/성능 검증 용도로만 관리합니다.

---

## 2. 데이터셋 실측 분석 (`opis-gold-benchmarks`)

로컬 클론(`opis-gold-benchmarks/`)의 `index/splits.json`, `gold/qlora/*.jsonl`, `scripts/build_qlora_dataset.py`를 분석한 결과는 다음과 같습니다.

### 2.1 태스크별 데이터 현황 (`gold/qlora/`)

| 파일 | 태스크 | 전체 건수 | CV 풀 (`fold_0~3`) | Hold-out (`test`) | 등급 / `v1_eligible` | `token_estimate` (p50 / max) | 출력 길이 (p50 / max 자) | 학습 활용 계획 |
| :--- | :--- | ---: | ---: | ---: | :---: | :---: | :---: | :--- |
| `gemini_t_a.jsonl` | **T-A (속성 판정)** | **935** | **731** | **204** | B / `true` | 2,347 / 2,766 | 102 / 939 | **1차 주 학습 대상** |
| `gemini_t_c.jsonl` | **T-C (명시 원인)** | **36** | 28 | 8 | B / `true` | 2,589 / 3,060 | 1,529 / 2,739 | 2차 멀티태스크 보조 |
| `gemini_t_f.jsonl` | **T-F (사실 추출)** | **145** | 113 | 32 | B / `true` | 2,387 / 3,069 | 2,509 / 4,285 | 2차 멀티태스크 보조 |
| `gemini_t_p.jsonl` | **T-P (원칙 판정)** | 379 | 299 | 80 | C / `false` | 2,171 / 2,679 | 63 / 95 | **v1 학습 제외** |

> 참고: `estimate_tokens()`는 한글 1.5자/토큰으로 보수적으로 추정되어 있으나, 실제 학습 시에는 `prompt + generation_prompt + <thought> + JSON + [|endofturn|]` **전체 시퀀스 길이**를 EXAONE 실제 토크나이저로 실측하여 검증해야 합니다.

### 2.2 사건 단위 분할(`index/splits.json`) 및 `T-A` 클래스 분포

데이터 누수 방지를 위해 **사건(`case_id`) 단위 분할을 절대 유지**합니다. (`test` 8건은 최종 평가 전까지 학습·하이퍼파라미터 튜닝에 일절 노출하지 않습니다.)

| Split | 사건 수 | `T-A` 전체 | 양성 (`vulnerable=true`) | 음성 (`vulnerable=false`) | 양성 비율 | 역할 제안 (1차 단일 분할) |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| `fold_0` | 8 | 183 | 50 | 133 | 27.3% | **Train** |
| `fold_1` | 8 | 191 | 20 | 171 | 10.5% | **Train** |
| `fold_2` | 7 | 169 | 24 | 145 | 14.2% | **Valid** (CV 평균 14.8%에 가장 근접) |
| `fold_3` | 7 | 188 | 14 | 174 | 7.4% | **Train** |
| **CV 풀 합계** | **30** | **731** | **108** | **623** | **14.8%** | Train 562 (양성 84) / Valid 169 (양성 24) |
| `test` (고정) | 8 | 204 | 37 | 167 | 18.1% | **최종 Hold-out 1회 평가 전용** |

### 2.3 데이터셋의 핵심 엔지니어링 주의사항 및 대응

1. **클래스 불균형 (1 : 5.77) 및 `loss_weight` 처리**
   - `T-A` 데이터에는 양성 및 `reviewed_ok` 음성(`loss_weight=1.0`, 전체 233건)과 일반 음성(`loss_weight=0.5`, 전체 702건) 가중치가 부여되어 있습니다.
   - `mlx_lm.lora` 기본 트레이너는 샘플별 `loss_weight`를 네이티브 지원하지 않으므로, **학습셋(`train.jsonl`)에 한해 샘플링 비율로 이를 근사**합니다:
     - 양성(`vulnerable=true`) 샘플 2배 오버샘플링(562건 → **646건**, 양성 168 / 음성 478, 비율 약 **1 : 2.85**).
     - `is_hard_negative=true` 및 `loss_weight=1.0` 음성은 다운샘플링에서 제외해 정밀도(Precision) 유지.
     - **검증(`valid.jsonl`) 및 `test`는 원본 분포를 절대 변경하지 않습니다.**

2. **발췌 문단 위치 편향(Position Shortcut) 리스크**
   - `scripts/build_qlora_dataset.py`의 `select_excerpt_paragraphs()`는 양성 샘플에서 정답 근거 문단(`required_para_ids`)을 발췌 최상단(첫 600자 이내)에 먼저 배치한 뒤 BM25 문단을 붙입니다. 반면 음성은 순수 BM25 순위입니다.
   - **대응:**
     - (학습) Exp 3에서 양성 샘플의 발췌 문단 순서를 BM25 순위 또는 시드 고정 셔플로 재배치해 위치 편향 제거 효과를 검증합니다(단, `max_seq_length` 내 근거 문단 보존 유지).
     - (평가) 기존 `gemini_t_a.jsonl`의 `test` 평가(**Oracle-excerpt**)와 별도로, `data/preprocessed/*/paragraphs.jsonl`에서 정답 문단 힌트 없이 **순수 BM25 발췌로 구성한 `test_blind_bm25.jsonl` 평가**를 반드시 병행합니다.

3. **희귀 속성(`RARE_ATTRIBUTES`) 극심한 희소성**
   - 10개 희귀 속성(`QA1`, `CO2`, `CO4`, `LA8`, `WE1`, `WE3`, `WE4`, `PI4`, `RC1`, `RC2`) 중 양성 샘플은 전체 935건 중 **1건**뿐입니다(음성 176건).
   - 희귀 속성의 오탐률(FPR)을 별도 지표로 추적하되, 무리한 과적합을 유도하지 않습니다.

4. **3-AI 데이터 확장 여지 (Phase 4+ 옵션)**
   - 현재 `models/claude/cases/`와 `models/chatgpt/cases/` 역시 38건 모두 S5b 감사까지 완료되어 있습니다(`CONFIRMED_WEAK` 166건, `CONFIRMED_NOT_WEAK` 796건).
   - 1차 파인튜닝은 공식 `gold/qlora/`(Gemini 기반)로 재현성 기준선을 확립한 뒤, 성능 개선 단계에서 **3-AI 합의 일치 샘플에 한해 Claude/ChatGPT의 다양한 `reason`·`evidence` 표현을 추가 증강**하는 옵션을 검토합니다.

---

## 3. `EXAONE-Deep-7.8B` 특화 포맷 및 `chat_template` 수정 설계 (핵심)

`EXAONE-Deep-7.8B`의 공식 `tokenizer_config.json`을 그대로 두고 `mlx-lm` 학습을 돌리면 **심각한 학습 왜곡**이 발생합니다. 반드시 아래 수정 절차를 선행합니다.

### 3.1 공식 `chat_template`의 함정과 해결책

> [!CAUTION]
> **공식 `chat_template`은 모든 `assistant` 메시지에서 `</thought>` 앞부분을 잘라내도록 작성되어 있습니다** (멀티턴 추론 히스토리 절감 목적).
> 반면 `mlx_lm/tuner/datasets.py`의 `ChatDataset`(및 `CompletionsDataset`)은 `mask_prompt=True`일 때 다음과 같이 동작합니다:
> 1. `full_tokens = apply_chat_template(messages)` → 공식 템플릿이 `</thought>` 앞부분을 삭제하므로 **전략 A(CoT)와 전략 B(빈 thought) 모두 JSON만 남아 실험 조건이 동일해짐**.
> 2. `offset = len(apply_chat_template(messages[:-1], add_generation_prompt=True))` → `add_generation_prompt=True`는 끝에 `[|assistant|]<thought>\n`을 붙이므로 `offset`이 실제 `full_tokens`의 프롬프트 끝보다 **`<thought>\n` 토큰 수만큼 더 길어짐**.
> 3. 결과적으로 **`mask_prompt`가 정답 JSON의 앞부분 몇 토큰을 loss 계산에서 마스킹(제외)**해 학습이 깨집니다.

**해결책 (로컬 변환 모델의 `tokenizer_config.json` 패치):**
1. 4-bit 변환 완료 후 `models/EXAONE-Deep-7.8B-4bit/tokenizer_config.json`의 `chat_template`만 패치합니다(원본 HF 캐시는 건드리지 않음).
2. **패치 규칙:**
   - 이전 턴(`not loop.last`)의 `assistant` 메시지는 기존대로 `</thought>` 앞부분을 생략하되,
   - **마지막 `assistant` 메시지(`loop.last`)는 `</thought>` 앞부분을 절대 잘라내지 않고** `[|assistant|]<thought>\n{{ message['content'] }}[|endofturn|]` 형태로 렌더링되도록 수정합니다.
3. **정답(`assistant.content`) 작성 규칙 (`<thought>\n` 중복 방지):**
   - 수정된 템플릿이 `[|assistant|]<thought>\n`까지 프롬프트/헤더로 이미 출력하므로, 학습 데이터의 `assistant.content`에는 여는 `<thought>\n`을 중복 기입하지 않고 **그 직후 내용부터** 작성합니다.
4. **Phase 0 필수 무결성 검증 (Assert):**
   ```python
   prompt_tokens = tokenizer.apply_chat_template(messages[:-1], add_generation_prompt=True)
   full_tokens = tokenizer.apply_chat_template(messages, add_generation_prompt=False)
   assert full_tokens[:len(prompt_tokens)] == prompt_tokens, "mask_prompt prefix mismatch!"
   ```
   위 어설션 통과와 함께 `tokenizer.decode(full_tokens[len(prompt_tokens):])`가 정확히 `assistant.content + "[|endofturn|]"`인지 육안·코드로 검증합니다.

### 3.2 System Role 통합
- `EXAONE-Deep` 공식 가이드라인은 **`system` 프롬프트 사용을 지양하고 지시사항을 `user` 프롬프트에 통합**할 것을 권장합니다.
- `gold/qlora/*.jsonl`의 3-turn 구조(`[system, user, assistant]`)를 2-turn 구조(`[user, assistant]`)로 변환합니다:
  ```text
  [user]
  {기존 system 지시사항}

  {기존 user 내용 ([사건], [평가 속성], [보고서 발췌], [과제])}
  ```

### 3.3 `<thought>` 출력 전략 (A/B 비교 설계)

수정된 `chat_template`이 `[|assistant|]<thought>\n`을 자동 출력하는 전제 하에, `assistant.content`를 아래 두 전략으로 비교합니다.

| 구분 | `assistant.content` 형식 (템플릿이 `<thought>\n` 자동 부착) | 장점 | 단점 / 주의점 |
| :--- | :--- | :--- | :--- |
| **전략 B (1차 Baseline — 직출력형)** | `</thought>\n{"vulnerable": ...}` | 출력 토큰 증가 최소(메모리·속도 유리), JSON 스키마 안정성 높음 | EXAONE-Deep의 추론 강점을 억제함 |
| **전략 A (2차 핵심 — 근거 기반 CoT형)** | `1) 원문 근거 확인: ...\n2) 반증 확인: ...\n3) 판정 근거: ...\n</thought>\n{"vulnerable": ...}` | `EXAONE-Deep` 사전학습 분포와 정합, 추론 능력 활용, 설명 가능성 향상 | 출력 토큰 150~400 증가(학습/추론 시간·길이 증가) |

- **전략 A의 Grounded CoT 생성:** `models/gemini/cases/{case_id}/s3b_attributes.verified.json`의 검증된 `evidence`, `evidence_level`, `counter_evidence`, `basis`, `reason` 필드를 결정적 템플릿으로 조합해 할루시네이션 없는 CoT를 구성합니다.

---

## 4. Apple M4 16GB 환경 및 `mlx-lm` 아키텍처 설계

### 4.1 Python 환경 및 패키지 구성
`uv`를 사용해 독립 Python 3.12 가상환경을 구성합니다. `EXAONE-Deep-7.8B` 최신 HF 리비전(`8a12067`)이 `transformers` v5 대응 업데이트를 포함하고 있으므로 설치된 `transformers`·`mlx-lm` 버전 호환성을 Phase 0에서 함께 확인합니다.

```bash
cd exaone-qlora
uv venv --python 3.12 .venv
source .venv/bin/activate
uv pip install --upgrade mlx mlx-lm transformers huggingface-hub pyyaml scikit-learn tqdm
```

### 4.2 모델 4-bit MLX 로컬 변환 (리비전 고정)
재현성을 위해 HF 저장소 리비전(`8a12067`)을 명시해 다운로드·변환합니다. (원본 가중치 약 **15.6 GB** 다운로드 필요)

```bash
huggingface-cli download LGAI-EXAONE/EXAONE-Deep-7.8B \
  --revision 8a12067 \
  --local-dir models/EXAONE-Deep-7.8B-hf

mlx_lm.convert \
  --hf-path models/EXAONE-Deep-7.8B-hf \
  --mlx-path models/EXAONE-Deep-7.8B-4bit \
  -q --q-bits 4 --q-group-size 64
```
*(변환 및 검증 완료 후 디스크 공간 절약이 필요하면 `models/EXAONE-Deep-7.8B-hf`는 삭제 가능하며, 리비전 해시 `8a12067`은 실험 메타데이터에 영구 기록합니다.)*

### 4.3 `ExaoneForCausalLM` LoRA 타깃 레이어 사전 검증
- `mlx-lm`에서 `lora_parameters.keys`를 **생략하면 지정한 `num_layers` 내의 모든 Linear 레이어**에 LoRA가 부착됩니다.
- EXAONE 아키텍처의 내부 Linear 키 명칭은 Llama 계열과 다를 수 있습니다(예: `o_proj` 대신 `out_proj`, `mlp.c_fc_0` / `c_fc_1` / `c_proj` 등).
- 따라서 **Phase 0에서 `mlx_lm.load()`로 로드한 실제 모델의 모듈 키를 직접 출력·확인**한 뒤, Attention 전용 폴백이나 선택적 키 지정이 필요할 때 실측 키를 사용합니다.

### 4.4 16GB 통합 메모리 예산 및 `max_seq_length` 절단 주의

| 구성 요소 | 예상 메모리 점유 | 절감 대책 |
| :--- | :---: | :--- |
| 4-bit 7.8B 베이스 가중치 | ~4.6 GB | `q-bits=4`, `q-group-size=64` 고정 |
| LoRA 가중치 + AdamW 상태 | ~0.3 ~ 0.6 GB | `rank=8`, `num_layers=16` (상위 16층 우선) |
| 순전파/역전파 활성화 (seq ~2,560~3,072) | ~4.5 ~ 6.5 GB | **`batch_size=1`**, **`grad_checkpoint=true`** 필수 |
| macOS + 기타 오버헤드 | ~2.5 ~ 3.5 GB | 학습 중 브라우저·대형 앱 종료 |
| **예상 피크 메모리** | **~12 ~ 14.5 GB** | **안전 한계 14.5 GB 초과 시 아래 폴백 적용** |

- **`max_seq_length` 절단 방지 (중요):** `mlx-lm`은 `max_seq_length`를 초과하는 샘플의 **끝부분을 자르므로, 길이가 넘치면 정답 JSON이 잘려 학습이 손상**됩니다. 따라서 Phase 1 전처리에서 반드시 **`prompt + generation_prompt + thought + JSON + [|endofturn|]` 전체 토큰 길이 ≤ `max_seq_length`**를 검증하고, 초과 샘플은 정답이 아닌 **입력 발췌 하단 문단만 트리밍**합니다.
- **OOM 폴백 단계 (우선순위 순):**
  1. `max_seq_length`: `3072` → `2560` (데이터 전처리 발췌 예산도 함께 축소해 정답 절단 방지)
  2. `num_layers`: `16` → `12` → `8`
  3. `lora_parameters.keys`: 전체 Linear → Attention 전용(Phase 0 실측 키, 예: `q_proj`, `k_proj`, `v_proj`, `out_proj`)
  4. `rank`: `8` → `4`

---

## 5. 단계별 실행 로드맵

```mermaid
flowchart LR
    P0["Phase 0\n환경·4bit변환·템플릿패치\n토큰/키/Prefix 검증"] --> P1["Phase 1\nMLX 데이터셋 변환\n(누수차단·균형샘플링)"]
    P1 --> P2["Phase 2\n0-Shot 베이스라인\n(Valid fold_2, 4k~8k상한)"]
    P2 --> P3["Phase 3\n스모크테스트 & 1차 QLoRA\n(2,600 iters / 4 epochs)"]
    P3 --> P4["Phase 4\nAblation 개선\n(Grounded CoT / 셔플 / 멀티태스크)"]
    P4 --> P5["Phase 5\n최종 Hold-out Test\n1회 평가 & 패키징"]
```

### Phase 0: 환경 구축, 모델 변환, 템플릿 패치 및 사전 검증
*(소요 시간은 네트워크 속도에 따른 15.6 GB 모델 다운로드 및 4-bit 변환 시간에 좌우되며, 통상 30분~1시간 이상 소요 예상)*
- [ ] `.venv` 생성 및 `mlx-lm`·`transformers` 설치, Metal GPU 인식 확인.
- [ ] `LGAI-EXAONE/EXAONE-Deep-7.8B` (`revision=8a12067`) 다운로드 및 `models/EXAONE-Deep-7.8B-4bit` 변환.
- [ ] `models/EXAONE-Deep-7.8B-4bit/tokenizer_config.json`의 `chat_template` 패치 (마지막 `assistant` 턴 `</thought>` 절단 방지).
- [ ] `scripts/inspect_model_and_tokens.py` 실행:
  - **`mask_prompt` 정합성 어설션:** `full_tokens[:len(prompt_tokens)] == prompt_tokens` 및 정답 디코딩 일치 검증.
  - 실제 EXAONE 토크나이저 기준 전체 시퀀스(`prompt + generation_prompt + thought + JSON + [|endofturn|]`)의 `p50 / p95 / p99 / max` 측정 (`T-A` 전략 B / 전략 A, `T-C`, `T-F`).
  - `mlx_lm.load()` 모델의 전체 레이어 수 및 실제 Linear 키 이름(예: `out_proj` 등) 출력.

### Phase 1: MLX 학습 데이터 파이프라인 구축 (`scripts/prepare_mlx_data.py`)
- [ ] `opis-gold-benchmarks/gold/qlora/`와 `index/splits.json`을 읽어 MLX `messages` 포맷(`data/mlx/{exp_name}/{train,valid,test}.jsonl`) 생성 (`system`을 `user` 상단에 병합, `assistant.content`는 `<thought>\n` 없이 그 뒤 내용부터 시작).
- [ ] **엄격한 무결성 검증(Assert):**
  - `train`, `valid`, `test` 간 `case_id` 교집합이 공집합인지 확인.
  - `T-P`(`qlora_sft_v1_eligible=false`) 및 `grade="X"` 샘플 미포함 확인.
  - 모든 샘플의 **전체 토큰 길이 ≤ `max_seq_length`** 검증(초과 시 입력 발췌 하단만 트리밍, 근거 문단 및 정답 JSON 보존).
  - 모든 샘플에 대해 `full_tokens[:len(prompt_tokens)] == prompt_tokens` 확인.
- [ ] 출력 데이터셋 3종 생성:
  - `data/mlx/ta_baseline/`: `T-A` 단독, `assistant.content = "</thought>\n{JSON}"`, Train 양성 2배 오버샘플링(646건).
  - `data/mlx/ta_cot/`: `T-A` 단독, `s3b_attributes.verified.json` 기반 Grounded CoT + `</thought>\n{JSON}`, Train 양성 2배 오버샘플링(646건).
  - `data/mlx/eval_blind_bm25/`: `valid` 및 `test`용 순수 BM25 발췌(정답 문단 상단 고정 해제) 평가셋.

### Phase 2: 0-Shot 베이스라인 측정 (추론 디코딩 규칙 포함)
- [ ] 파인튜닝 전 `models/EXAONE-Deep-7.8B-4bit`으로 `valid` (`fold_2`, 169건) 추론 실행.
- [ ] **0-Shot 토큰 상한 주의:** 원본 `EXAONE-Deep-7.8B`는 `<thought>`를 길게 생성하므로 `max_tokens=1024`로 제한하면 대부분 JSON에 도달하지 못해 베이스라인이 과소평가됩니다.
  - **표준 0-Shot 조건:** `max_tokens: 4096` (필요 시 미완료 비율 확인 후 `8192` 확장), 공식 권장 디코딩 **`temperature: 0.6`, `top_p: 0.95`, `seed: 42`** 적용.
  - **보조 기록:** JSON 도달 전 절단율(`truncated_before_json_rate`)과 평균 생성 토큰 수를 함께 기록.
- [ ] `scripts/evaluate_ta.py`로 6대 지표 기준선 기록.

### Phase 3: 스모크 테스트 및 1차 QLoRA 학습 (`T-A` Baseline)

#### `mlx-lm` 스텝·스케줄·LoRA Scale 계산 근거 (중요)
1. **`iters` vs `grad_accumulation_steps` (`mlx_lm/tuner/trainer.py` 기준):**
   - `mlx-lm`의 `iters`는 **마이크로 배치(`batch_size`) 1회 실행 단위**로 셉니다(`do_update = (it % grad_accumulation_steps == 0)`).
   - `train` 646건, `batch_size: 1`, `grad_accumulation_steps: 8`일 때:
     - **1 epoch = 646 iters (≈ 80.75회 가중치 업데이트)**
     - **4.0 epochs 목표 → `iters: 2600` (총 325회 가중치 업데이트)** *(4.5 epochs 필요 시 `iters: 2900`, 362회 업데이트)*
2. **`lr_schedule` (가중치 업데이트 횟수 기준):**
   - `optimizer.update()`가 호출되는 횟수(325회) 기준으로 스케줄이 진행됩니다.
   - `warmup: 30` (약 9.2%, 240 iters) 적용 시 cosine decay 구간은 **`325 - 30 = 295` 업데이트**로 맞춥니다.
3. **`lora_parameters.scale` (`mlx_lm/tuner/lora.py` 기준):**
   - `mlx-lm`의 `scale`은 `rank`로 나누지 않고 **직접 곱하는 배율(`scale * B @ A`)**입니다.
   - `rank: 8`에서 PEFT 표준 `alpha=16` (`alpha/r = 2.0`)에 맞추려면 **`scale: 2.0`**이 기준입니다. (`scale: 16.0`은 PEFT `alpha=128`에 해당해 `lr: 1e-4`와 조합 시 과도할 수 있음.)
   - 따라서 1차 기본값은 **`rank: 8`, `scale: 2.0`, `lr: 1.0e-4`**로 설정하고, 스모크 테스트에서 loss 수렴 및 진동 여부를 확인합니다.

#### 실행 절차
- [ ] **스모크 테스트 (`iters: 80`, 즉 10회 가중치 업데이트):**
  - 피크 메모리(`mx.get_peak_memory()`), `sec/iter` 및 `tokens/sec` 실측 → 본 학습 2,600 iters 총 예상 소요 시간 산출(수 시간 이상 소요 예상, 실측 기반으로 스케줄 확정).
  - 초기 loss 감소 추세 및 스파이크 여부 확인(`scale`/`lr` 미세 조정).
- [ ] **1차 본 학습 설정 (`configs/ta_baseline.yaml`):**
  ```yaml
  model: "models/EXAONE-Deep-7.8B-4bit"
  train: true
  fine_tune_type: "lora"
  data: "data/mlx/ta_baseline"
  adapter_path: "adapters/EXAONE-Deep-7.8B-ta-baseline"
  seed: 42

  # 메모리·안정성 최적화 (Apple M4 16GB)
  batch_size: 1
  grad_accumulation_steps: 8      # 유효 배치 = 8 (1 epoch = 646 iters = ~81 updates)
  grad_checkpoint: true
  mask_prompt: true
  max_seq_length: 3072            # Phase 0 전체 시퀀스 실측 후 확정

  # 학습 스케줄 (4.0 epochs = 2,600 iters = 325 updates)
  iters: 2600
  learning_rate: 1.0e-4
  lr_schedule:
    name: cosine_decay
    warmup: 30                    # 30 updates (= 240 iters)
    warmup_init: 1.0e-6
    arguments: [1.0e-4, 295, 1.0e-6]  # 325 - 30 = 295 updates
  optimizer: "adamw"
  optimizer_config:
    adamw:
      weight_decay: 0.01

  # 평가 및 체크포인트 (약 0.5 epoch = 320 iters = 40 updates 간격, 총 8회)
  steps_per_report: 40
  steps_per_eval: 320
  val_batches: -1                 # valid 전체(169건) 평가
  save_every: 320

  # LoRA 파라미터 (keys 생략 시 지정 층의 모든 Linear에 적용)
  num_layers: 16
  lora_parameters:
    rank: 8
    scale: 2.0                    # PEFT alpha=16 (r=8) 등가; 스모크 테스트로 검증
    dropout: 0.05
    # keys: OOM 폴백 시 Phase 0 실측 Attention 키(q_proj, k_proj, v_proj, out_proj 등) 명시
  ```
- [ ] `val_loss` 추이와 함께 저장된 체크포인트 중 상위 2~3개에 대해 **`scripts/evaluate_ta.py`의 생성 기반 F1과 인용 일치율**을 직접 평가해 최적 체크포인트 선정.

### Phase 4: 반복 개선 및 Ablation 실험
1차 기준선(`ta_baseline`)과 동일한 `valid` (`fold_2`)에서 아래 변수를 하나씩 비교합니다.

| 실험 ID | 변경 요소 | 검증 가설 |
| :--- | :--- | :--- |
| **Exp 0** | 0-Shot (`EXAONE-Deep-7.8B-4bit`, `max_tokens=4096`) | 베이스라인 성능 측정 |
| **Exp 1** | `T-A` + 전략 B (`</thought>\n{JSON}`) + `rank=8, scale=2.0` | QLoRA 도메인 적응 기본 효과 확인 |
| **Exp 2** | `T-A` + **전략 A (Grounded CoT + `</thought>\n{JSON}`)** | `EXAONE-Deep` 추론 템플릿 정렬 시 F1·인용 정확도 상승 여부 |
| **Exp 3** | Exp 1/2 승자 + **발췌 문단 순서 셔플** | Blind BM25 평가에서의 일반화(위치 편향 제거) 개선 여부 |
| **Exp 4** | Exp 3 + **멀티태스크 (`T-A` + `T-C` + `T-F`)** | 사실/원인 추출 보조 태스크가 인용 정밀도·추론력을 높이는지 확인 |
| **Exp 5 (선택)** | **4-Fold 교차 검증** (`fold_0~3`) | 데이터 규모(30사건) 한계로 인한 분할 분산 검증 및 신뢰구간 산출 |

### Phase 5: 최종 Hold-out `test` 평가 및 산출물 패키징
- [ ] Phase 4에서 확정된 단일 최적 설정·체크포인트로 **`test` (8개 사건, 204건)**를 **단 1회** 평가(Oracle-excerpt + Blind BM25 둘 다 기록).
- [ ] 오류 분석 리포트 작성: False Positive(과잉선정) 및 False Negative(취약 누락) 대표 사례 분류.
- [ ] 어댑터 패키징 (라이선스 명명 규칙 준수):
  - 경량 어댑터 저장 경로: `adapters/EXAONE-Deep-7.8B-OPIS-QLoRA/`
  - 필요 시 병합 명령(참고: 외부 배포 금지, 내부 테스트 전용):
    ```bash
    mlx_lm.fuse \
      --model models/EXAONE-Deep-7.8B-4bit \
      --adapter-path adapters/EXAONE-Deep-7.8B-OPIS-QLoRA \
      --save-path models/EXAONE-Deep-7.8B-OPIS-fused \
      --dequantize
    ```
  - 실험 메타데이터(`results/final_report.md`): 베이스 모델 리비전(`8a12067`), `opis-gold-benchmarks` 커밋 해시, 패치된 `chat_template` diff, `approved: false`, `can_ship: false` 기록.

---

## 6. 평가 프로토콜 및 성공 기준

### 6.1 추론·평가 디코딩 설정 (`scripts/evaluate_ta.py`)
- **0-Shot (Phase 2) 및 전략 A (Grounded CoT):** `EXAONE-Deep-7.8B` 공식 권장값인 **`temperature: 0.6`, `top_p: 0.95`, `seed: 42`** 사용(추론 모델의 그리디 디코딩 시 반복 루프 방지).
  - `max_tokens`: 0-Shot은 **4,096**(필요 시 8,192), 파인튜닝 전략 A는 **1,536** (절단율 모니터링 후 조정).
- **전략 B (직출력 JSON):** **`temperature: 0.0` (그리디, 결정적 재현성)**을 기본으로 하고, 공식 권장 샘플링(`temperature: 0.6, top_p: 0.95, seed: 42`)과 성능 차이를 교차 점검.
  - `max_tokens`: **768** (T-A 최대 출력 939자 여유 반영).

### 6.2 정량 평가 지표 (6대 지표)

| 지표 | 산출 방식 | 목표 방향 / 체크포인트 |
| :--- | :--- | :--- |
| **JSON 유효성 / 스키마 준수율** | `</thought>` 이후 JSON 파싱 및 `vulnerable`, `rationale`, `evidence` 타입 검증 | **≥ 98%** (실패·절단 사례 별도 집계) |
| **Positive F1 (`vulnerable=true`)** | 취약 속성 탐지 정밀도(Precision)와 재현율(Recall)의 조화평균 | 0-shot 대비 대폭 개선 (주 최적화 지표) |
| **Macro-F1** | 양성/음성 클래스 균형 F1 | 클래스 불균형 왜곡 방지 |
| **인용 원문 일치율 (Quote Fidelity)** | `opis-gold-benchmarks/scripts/common.py`의 `normalize_for_match` 기준, 출력된 `quote`가 해당 `span_id` 원문 문단에 실제 부분 문자열로 존재하는 비율 | **≥ 90%** (할루시네이션 핵심 방어 지표) |
| **Hard Negative 오탐률 (FPR)** | `is_hard_negative=true` 음성 샘플 중 `vulnerable=true`로 오판한 비율 | 과잉선정 억제 정도 측정 |
| **Blind BM25 F1 격차** | `F1(Oracle-excerpt) - F1(Blind-BM25)` | 격차가 작을수록 위치 단축키 없이 실질 판정 수행 |

---

## 7. 프로젝트 디렉터리 구조 (권장)

```text
exaone-qlora/
├── opis-gold-benchmarks/              # 클론된 골드 벤치마크 저장소 (읽기 전용 참조)
├── docs/
│   └── exaone_deep_7.8b_mlx_qlora_plan.md   # 본 계획서 (v1.1)
├── configs/
│   ├── ta_baseline.yaml               # Exp 1 설정
│   ├── ta_cot.yaml                    # Exp 2 설정
│   └── multitask.yaml                 # Exp 4 설정
├── scripts/
│   ├── inspect_model_and_tokens.py    # Phase 0: 템플릿 패치·prefix 검증·토큰/레이어 키 실측
│   ├── prepare_mlx_data.py            # Phase 1: MLX JSONL 변환 + 누수/길이 검증 + Blind BM25 생성
│   └── evaluate_ta.py                 # Phase 2~5: 생성 추론 및 6대 지표 자동 채점
├── data/
│   └── mlx/                           # 변환된 train/valid/test JSONL (gitignore 권장)
├── models/
│   └── EXAONE-Deep-7.8B-4bit/         # 로컬 4-bit 변환 모델 + 패치된 tokenizer_config.json (gitignore)
├── adapters/
│   ├── EXAONE-Deep-7.8B-ta-baseline/  # Exp 1 어댑터 (라이선스 명명 규칙 준수)
│   ├── EXAONE-Deep-7.8B-ta-cot/       # Exp 2 어댑터
│   └── EXAONE-Deep-7.8B-OPIS-QLoRA/   # 최종 선정 어댑터
└── results/                           # 실험별 예측 JSONL 및 평가 요약 리포트
```

---

## 8. 리스크 및 완화 방안

| 리스크 | 발생 가능성 | 완화 방안 |
| :--- | :---: | :--- |
| 공식 `chat_template`의 `</thought>` 절단 및 `mask_prompt` 오프셋 불일치 | **매우 높음 (패치 미적용 시 확정)** | 로컬 변환 모델 `tokenizer_config.json` 패치 + Phase 0/1에서 `full_tokens[:len(prompt_tokens)] == prompt_tokens` 강제 어설션 |
| `max_seq_length` 초과로 인한 정답 JSON 끝부분 절단 | 중 | Phase 1에서 전체 시퀀스(프롬프트+생성프롬프트+thought+JSON+EOS) 길이 검사 후 초과 시 입력 발췌 하단만 트리밍 |
| 16GB 통합 메모리 OOM 또는 긴 학습 시간 | 중~높음 | `batch_size=1`, `grad_checkpoint=true`, `num_layers=16` 적용; 80-iter 스모크 테스트에서 피크 메모리·속도 실측 후 본 학습 확정 |
| `LoRA scale` + `lr` 과대 조합으로 인한 Loss 발산 | 중 | `scale: 2.0` (PEFT `alpha=16`, `r=8` 등가) 기본 적용 및 스모크 테스트 모니터링 |
| 0-Shot 추론 중 `<thought>` 과다 생성으로 JSON 미도달 | 높음 | 0-Shot `max_tokens=4096`(필요 시 8192) 적용, 공식 권장 `temp=0.6, top_p=0.95` 사용 및 절단율 별도 기록 |
| 소규모 사건 수(30개 CV) 과적합 및 발췌 위치 편향 | 높음 | `rank=8`, `dropout=0.05`, `weight_decay=0.01`, 0.5 epoch 간격 평가/체크포인트 선정, Exp 3 문단 셔플 및 Blind BM25 평가 병행 |
