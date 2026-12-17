# Qwen3-8B QLoRA 파인튜닝 작업계획서 (Windows 네이티브 / 최종본)

| 항목 | 내용 |
|---|---|
| 문서 버전 | **v3.0** |
| 작성일 | 2026-12-07 |
| 대상 장비 | HP OMEN 16-c0xxx (Ryzen 7 5800H / 16GB RAM / Radeon RX 6600M 8GB / SSD 477GB) |
| 대상 작업 | Qwen3-8B 4-bit QLoRA로 **KHNP 안전문화 40속성 취약 판정(T-A)** 학습 — `opis-gold-benchmarks` 정답셋 사용 |
| 확정된 결정 | ① 베이스: 4-bit 사전 양자화 Qwen3-8B ② 플랫폼: **Windows 11 네이티브** ③ 디스크: 현재 여유 37GB + 정리 20GB = **약 57GB 확보** ④ 데이터: **`opis-gold-benchmarks` T-A 정답셋**(3-AI 합의 확정 라벨, 전문가 확정 라벨은 추후 반영) |
| 실행 코드 | 이 저장소의 `scripts/` (§7 각 Phase에서 참조), 사용법은 `README.md` |
| 문서 성격 | 실행 가능한 전문가 작업계획서 (Go/No-Go 게이트·폴백 포함) |

> **표기 규칙**: `[확인됨]` = 공식 문서·저장소·검색으로 확인한 사실, `[추정]` = 계산 기반 추정치(Phase 2에서 실측), `[가정]` = 사용자 확인이 필요한 전제, `[미검증]` = 이 장비(RX 6600M)에서 직접 검증된 근거를 찾지 못한 항목.

---

## 1. 요약 (Executive Summary)

### 1.1 한 줄 결론
**Windows 네이티브로 진행하는 것은 가능하지만 "실험적 경로"입니다.** 성패는 모델 크기보다 *① ROCm nightly PyTorch가 RX 6600M을 인식하는지, ② bitsandbytes 4-bit가 이 GPU(gfx1032)에서 동작하는지*에 달려 있고, 두 항목 모두 이 장비에서의 직접 검증 사례를 찾지 못했습니다. 따라서 본 계획은 **환경 검증(G1a/G1b) → 단계별 벤치마크(G2) → 본 학습** 순서로, 각 게이트에서 실패 시 폴백이 있도록 설계했습니다.

**v3.0 핵심 변경**: 학습 데이터가 `opis-gold-benchmarks` T-A 정답셋으로 정해지면서 *① 시퀀스가 약 3,000토큰(Qwen 토크나이저 실측 중앙값 3,198, 3,072로 맞춤)*, *② 일반 SFT는 판정을 망가뜨린다는 선행 실험 결과(Gemma 4: 검증 손실은 내려갔지만 F1 0.000)*가 설계 조건이 되었습니다. 그래서 **completion 위치만 로짓 계산 + 판정 토큰 가중 손실 + p_weak AUC/F1로 체크포인트 선택**을 기본으로 하고, 8B가 8GB에 들어가지 않으면 **Qwen3-4B-Instruct-2507**을 주 후보로 둡니다(§3.4, §6.1).

### 1.2 핵심 사실 7가지

1. **GPU는 AMD RDNA2(gfx1032)입니다.** CUDA용 튜토리얼은 그대로 쓸 수 없고 ROCm 경로가 필요합니다.
2. **공식 Windows PyTorch(ROCm)는 RX 6000을 지원하지 않습니다.** `[확인됨]` AMD 공식 Windows PyTorch 지원은 RX 9000/7900 등 RDNA3·4 위주입니다. 커뮤니티 프로젝트(RCOm)가 AMD의 **nightly gfx103X 빌드**(ROCm 7.12, PyTorch 2.10.0)로 동작시켰고, 지원 표에 RX 6600M이 포함되어 있습니다. 다만 *실제 테스트 완료는 RX 6800* 이고 RX 6600 계열은 "should work" 수준입니다 `[미검증]`.
3. **공식 휠 + `HSA_OVERRIDE_GFX_VERSION` 우회는 Windows에서 실패 사례가 있습니다.** `[확인됨]` RCOm 문서에 RX 6800에서 GPU가 인식되지 않았다고 명시되어 있으므로 본 계획은 이 방식을 쓰지 않습니다.
4. **bitsandbytes는 Windows+ROCm 휠이 나왔지만 gfx103x는 검증 목록 밖입니다.** `[확인됨]` bitsandbytes 0.50.0 릴리스 노트에 Windows ROCm 휠(ROCm 7.2/7.14용)과 gfx1100·gfx1201·gfx1151 검증이 적혀 있고, ROCm 지원이 "preview에서 stable로" 격상되었다고 합니다. 그러나 gfx1032(RDNA2)는 확인하지 못했습니다 `[미검증]`. 소스 빌드 경로(`BNB_ROCM_ARCH=gfx1032`)를 대비책으로 둡니다.
5. **VRAM 8GB에서 8B × seq 3,072는 경계선입니다.** T-A 샘플은 Qwen 토큰 기준 약 3,000토큰입니다. completion 위치만 로짓을 계산하고(`logits_to_keep`) 입력 임베딩을 CPU로 옮겨도 8B는 약 7.1~8.2GB이고, 어텐션이 math 커널로 폴백하면 더 늘어납니다. 4B는 약 4.8~5.6GB로 여유가 있습니다(§6.1, G2에서 실측).
6. **디스크 57GB 확보 목표는 "빠듯하지만 가능"합니다.** 사전 양자화본으로 모델 쪽 부담은 작지만, 파이썬/ROCm 환경이 12~18GB를 차지합니다(§6.2).
7. **"검증 손실 하락 = 성공"이 아닙니다.** `[확인됨: 정답셋 저장소 실험 로그]` Gemma 4 E4B v1(일반 SFT)은 검증 손실이 1.135→0.505로 내려갔지만 취약 예측 0건, F1 0.000이었습니다. 판정 토큰이 정답 손실의 약 1%에 불과했고, 기본 모델 제로샷(F1 0.569)보다 나빠졌습니다. 그래서 이 계획은 판정 토큰 가중·짧은 정답·양성 과표본을 쓰고, 체크포인트를 p_weak AUC/F1로 고릅니다(§7 Phase 4~5).

### 1.3 의사결정 구조 (폴백 트리)

```
[G1a] PyTorch ROCm이 RX 6600M 인식?
   ├─ 예 → [G1b] bitsandbytes 4-bit 동작?
   │         ├─ 예 → [G2] seq 3,072 벤치마크
   │         │         ├─ 8B(임베딩 CPU) 안정 → 8B 학습 (주 경로)
   │         │         ├─ 8B 불가, 4B 안정   → Qwen3-4B-Instruct-2507 학습
   │         │         └─ 둘 다 3,072 불가    → MAX_LEN 2,560으로 재구축(발췌 추가 절단) 후 재측정
   │         └─ 아니오 → 소스 빌드(gfx1032) 시도 (최대 1일)
   │                      └─ 실패 → 폴백 선택 ↓
   └─ 아니오 → 다른 nightly 날짜/드라이버 변경 시도 (최대 1일)
                └─ 실패 → 폴백 선택 ↓

폴백 선택
  (i)  클라우드 GPU에서 8B QLoRA 수행 (트랙 C) ← 가장 빠른 확실한 경로
  (ii) 외장 SSD + Ubuntu 네이티브 (트랙 A, HSA override) ← 비용·시간 필요
  (iii) bitsandbytes 불필요한 소형 모델(Qwen3-1.7B, fp16 LoRA)을 로컬에서 병행 학습
```

---

## 2. 하드웨어 진단

### 2.1 사양 (첨부 스크린샷 기준)

| 구성요소 | 사양 | 평가 |
|---|---|---|
| CPU | AMD Ryzen 7 5800H (8C/16T, 3.2GHz) | 데이터 전처리·토큰화에 충분 |
| RAM | 16.0GB (사용 가능 15.3GB), DDR4-3200 | 학습은 가능, 병합·대형 데이터 처리엔 부족 |
| dGPU | AMD Radeon RX 6600M, **VRAM 8GB** | **핵심 병목**, RDNA2(gfx1032) |
| iGPU | AMD Radeon Graphics (Vega, 공유 496MB) | 디스플레이 전담 → dGPU VRAM 확보에 유리 |
| 저장소 | 477GB 중 440GB 사용(여유 약 37GB) → **정리 후 약 57GB 목표** | 가장 빠듯한 자원 |
| OS | Windows 11 (64-bit) | 본 계획의 실행 환경 |

### 2.2 GPU 특성에 따른 함의
- **행렬 전용 연산 유닛 없음**(RDNA2): NVIDIA 대비 학습 처리량이 낮음 → 시간 계획은 보수적으로.
- **bf16 비네이티브**: fp16 연산 기본, 수치 불안정 시 bf16 폴백(느림).
- **노트북 열/전력 한계**: 장시간 풀로드 시 스로틀링 가능 → 체크포인트 재개 필수.
- **Windows 특유 사항**: GPU 장시간 연산 시 Windows의 TDR(응답 없음 감지·드라이버 리셋)이 개입할 수 있음(§7 Phase 1-7), WDDM이 일부 VRAM을 점유.

---

## 3. 전제·가정

### 3.1 확정된 사항 (2026-12-07 사용자 결정)

| # | 결정 | 반영 위치 |
|---|---|---|
| 1 | 베이스 모델은 **Qwen3-8B의 4-bit 사전 양자화본** | §6.0, Phase 4 |
| 2 | **Windows 네이티브**로 진행 | §5, Phase 1 |
| 3 | 디스크 **20GB 추가 정리**(→ 여유 약 57GB) | §6.2, Phase 0 |
| 4 | 학습 데이터는 **`opis-gold-benchmarks` 정답셋**, 전문가 확정 취약 속성은 추후 반영 | §3.4, Phase 3 |
| 5 | **클라우드 반출 허용**(폴백 트랙 C 사용 가능) | §1.3, §3.3 |
| 6 | 모델은 **Qwen3**. EXAONE-Deep-7.8B는 별도 작업 라인 | §3.2 |

### 3.2 모델 정의 `[가정]`
"Qwen 7.8B"라는 공식 모델명은 없어 **Qwen3-8B**(약 8.2B, 비임베딩 6.95B, Apache-2.0)로 가정했습니다. `[확인됨]` Qwen3 밀집 모델은 0.6B/1.7B/4B/8B/14B/32B로 공개되었습니다. 다른 모델을 의도하셨다면 알려주세요(§6 수치 재산정).
> 참고: 정답셋 저장소의 **EXAONE-Deep-7.8B** MLX 실험은 **별도 작업 라인**입니다(2026-12-07 사용자 확인). 본 계획은 Qwen3 트랙이며, 두 트랙은 같은 정답셋·사건 단위 분할·지표를 공유하므로 결과를 나란히 비교할 수 있습니다(단, 검증 fold가 다름: Qwen `fold_0` / EXAONE `fold_2`).

### 3.3 미확정 항목 (v3.0 갱신)

| # | 항목 | 현재 값 | 상태 |
|---|---|---|---|
| 1 | 파인튜닝 목적 | **T-A: 사건조사보고서 발췌 → 40속성 취약 여부 JSON 판정** | 확정(§3.4) |
| 2 | 데이터 규모 | T-A 935건(학습 361 / 검증 183 / 시험 204, 기본 분할 기준) | 확정(정답셋 커밋에 따라 변동) |
| 3 | thinking(추론) 모드 | 비활성(`enable_thinking=False`, 빈 `<think>` 블록) | 확정 |
| 4 | 배포 형태 | 로컬 llama.cpp (GGUF + LoRA 어댑터) | 기본값 |
| 5 | 데이터 민감도 | 원문은 공개 OPIS 보고서. 라벨은 미승인(`approved:false`) 산출물 | **클라우드 반출 허용(2026-12-07 사용자 결정)** → 클라우드 학습을 정식 폴백으로 사용 |
| 6 | 검증 fold | `fold_0`(Gemma 4 실험과 같음). EXAONE 실험은 `fold_2` 사용 | 기본값 |

### 3.4 학습 데이터: `opis-gold-benchmarks` 정답셋

| 항목 | 내용 |
|---|---|
| 출처 | https://github.com/worldinyj/opis-gold-benchmarks — 공개 OPIS 사건조사보고서 38건(1994~2025)의 KHNP 10원칙·40속성 원인분석 |
| 기준 커밋 | `1921921a3e3401b43cd290db08dff348c8ae975a`(2026-12-07). 빌드 시 커밋·입력 해시를 `data/build_report.json`에 기록 |
| 사용 과제 | **T-A**(`gold/qlora/gemini_t_a.jsonl`, 935건, 취약 145 / 비취약 790). T-P는 등급 C라 제외, T-C(36건)·T-F(145건)는 2차 과제 후보 |
| 라벨 규칙 | 3-AI(Gemini·Claude·ChatGPT) 합의 `three_ai_matrix.json`에서 **CONFIRMED_WEAK / CONFIRMED_NOT_WEAK이고 등급 A/B**인 행만. 정답 JSON의 사유·근거는 Gemini가 쓴 것이며 합의와 반대인 행은 정답셋에서 이미 제외됨 |
| 전문가 라벨 | 현재 EXPERT_REVIEW 96행·MASKED 462행은 학습 제외. **전문가가 확정한 취약 속성은 정답셋에 등급 A로 반영된 뒤** 정답셋을 갱신하고 `build_dataset.py`를 다시 실행해 편입(커밋 고정으로 버전 구분) |
| 분할 | 사건 단위 고정: **test 8건**(ROOT-004·005·007·013·014·020·025·037, 최종 1회만 채점) + 30건 4-fold. 검증 fold 1개, 나머지 3 fold로 학습 |
| 길이 | Qwen 토크나이저 실측 `[확인됨: 2026-12-07 측정]`: 자르기 전 중앙값 3,198 / p90 3,472 / 최대 3,835토큰. 3,072 초과 644건(69%), 2,048 초과 885건(95%) |
| 길이 맞춤 | 근거 문단(정답 `span_id`)은 유지하고 **나머지 발췌 문단을 뒤에서부터 제거**해 3,072 이하로(학습셋 기준 0~6문단, 대부분 1~3문단) |
| 정답 형식 | 기본 `short`: 판정 + 한 문장 사유 + 근거 ≤2, 비취약은 빈 사유·근거(취약 중앙값 467자 / 비취약 54자) |
| 학습 분포 | 취약 ×2 반복, 비취약 50% 유지 → 학습 361건 중 취약 116건(약 32%). 검증·시험은 원분포 |

> **비교 가능성 주의**: 이 검증셋(fold_0 183행, 취약 50)은 Gemini 사유가 있는 행만 담고 있어, Gemma 실험의 채점셋(확정 196행, 취약 62)과 같지 않습니다. 따라서 **기준선은 반드시 같은 검증셋에서 잰 Qwen 기본 모델 제로샷**으로 잡습니다(Phase 5). 빠진 13행은 Gemini가 다수결과 다르게 판정한 행이라 더 어려운 표본일 수 있습니다.

---

## 4. 모델·기법 선정

### 4.1 QLoRA인 이유
- 전체 파인튜닝은 메모리상 불가, bf16 LoRA도 가중치만 약 16GB라 불가.
- 4-bit 양자화 + LoRA가 8GB에서 8B에 접근할 수 있는 사실상 유일한 방법입니다.

### 4.2 모델 크기 다운시프트 사다리
```
Qwen3-8B (QLoRA) ──OOM/불안정──▶ Qwen3-4B-Instruct-2507 (QLoRA) ──▶ Qwen3-1.7B (fp16 LoRA, bnb 불필요) ──▶ 클라우드 8B
```
> 정제된 데이터 + 4B가 부실한 데이터 + 8B보다 나은 경우가 많습니다. 4B는 "최후의 대안"이 아니라 정식 비교 후보입니다.
> **Qwen3-4B-Instruct-2507**(2025-07 갱신, thinking 없는 전용 모델)을 4B 후보로 씁니다. 토크나이저는 8B와 같아(판정 토큰 id 동일, 길이 분포 동일 `[확인됨]`) 같은 `data/`를 그대로 쓸 수 있습니다. 4-bit 사전 양자화본 ID(예: `unsloth/Qwen3-4B-Instruct-2507-unsloth-bnb-4bit`)는 다운로드 전에 Hugging Face에서 확인하세요 `[미검증]`.
> `bitsandbytes`가 끝내 동작하지 않으면 로컬에서는 fp16 가중치가 8GB 안에 들어오는 **Qwen3-1.7B(약 3.4GB)까지만** 현실적입니다. 4B(fp16 약 8GB)는 로컬 불가.

---

## 5. 플랫폼 전략: Windows 네이티브

### 5.1 소프트웨어 스택

| 구성요소 | 선택 | 근거/상태 |
|---|---|---|
| OS / GPU 드라이버 | Windows 11 + AMD Adrenalin **26.1.1 이상** | `[확인됨]` RCOm 최소 요구. OMEN 노트북은 HP 배포 드라이버가 더 낮은 버전일 수 있음 → §8 R13 |
| 파이썬 | 3.12 (`uv`가 자동 설치) | nightly 휠이 cp312 기준 |
| PyTorch + ROCm | **TheRock/AMD nightly `gfx103X-dgpu` 빌드** (ROCm 7.12, PyTorch 2.10.0 — RCOm 기준) | `[확인됨]` RX 6600M이 지원 표에 있음 / 실측 대상은 RX 6800 `[미검증]` |
| bitsandbytes | ① 0.50.0 이상 Windows ROCm 휠 시도 → ② 실패 시 소스 빌드(`gfx1032`) | `[확인됨]` Windows ROCm 휠 존재 / gfx1032 `[미검증]` |
| 학습 라이브러리 | transformers, peft, accelerate, datasets (TRL 미사용, `scripts/train_qlora.py`의 자체 Trainer) | 버전 고정 |
| 어텐션 | PyTorch SDPA (`attn_implementation="sdpa"`) | flash-attn 불필요 |
| 가속 라이브러리 | Unsloth **사용 안 함** | `[확인됨]` Unsloth의 RX 6000 지원은 gfx1030·Linux 한정 |
| 추론/배포 | llama.cpp **Vulkan** 빌드(1순위) 또는 `lemonade-sdk/llamacpp-rocm`의 gfx103X Windows 빌드 | `[확인됨]` gfx103X Windows 빌드 제공 표기 |

### 5.2 하지 말아야 할 것
- ❌ 공식 ROCm 휠 + `HSA_OVERRIDE_GFX_VERSION` 조합 (RX 6800에서 미인식 사례 `[확인됨]`)
- ❌ WSL2 경로 (RDNA2는 공식 지원 밖 + 가상 디스크로 디스크 압박)
- ❌ Unsloth (RDNA2 Windows 미지원)

### 5.3 Windows 환경 변수 (PowerShell 기준)
```powershell
$env:PYTHONUTF8 = "1"                         # 한글 경로/로그 인코딩 문제 방지
$env:HF_HOME = "C:\ft\hf_cache"               # 캐시 위치를 한곳으로 고정(정리 용이)
$env:TOKENIZERS_PARALLELISM = "false"
$env:PYTORCH_HIP_ALLOC_CONF = "garbage_collection_threshold:0.8,max_split_size_mb:128"
# iGPU가 장치 목록에 함께 보이면 dGPU만 사용하도록 제한:
# $env:HIP_VISIBLE_DEVICES = "0"
```
> nightly `gfx103X` 빌드는 gfx103x를 직접 타깃으로 빌드되었으므로 **`HSA_OVERRIDE_GFX_VERSION`은 설정하지 않습니다.**

---

## 6. 자원 예산 (Budget)

### 6.0 베이스 모델: 4-bit 사전 양자화본

- **기본 후보**: `unsloth/Qwen3-8B-unsloth-bnb-4bit` `[확인됨]` (Hugging Face에 존재, 다수 LoRA 프로젝트가 베이스로 사용). 동적(Dynamic) 양자화로 일부 민감 레이어를 더 높은 정밀도로 유지합니다.
- **변형 주의**: 이름에 `Base`가 붙은 모델(`Qwen3-8B-Base-bnb-4bit`)은 사전학습 전용 베이스입니다. 대화/지시응답 SFT에는 `Base`가 없는 post-trained `Qwen3-8B` 계열이 일반적입니다.

| 항목 | 효과 |
|---|---|
| 디스크 | 모델 다운로드 약 16.4GB → 약 5.5~6.5GB `[추정]` |
| RAM | 16GB급 가중치를 읽지 않아 로딩 피크 감소 |
| **VRAM** | **거의 변화 없음**(임베딩·lm_head는 fp16 유지, 동적 양자화는 소폭 증가 가능 `[추정]`) |
| bitsandbytes 의존 | **그대로**(R1 리스크 미해소) |
| 병합 | 4-bit 위에 병합하면 정밀도 손실 → **어댑터 GGUF 런타임 적용**이 기본 |

### 6.1 VRAM 예산 `[추정]` — seq 3,072, batch 1, completion 위치만 로짓 계산

T-A는 프롬프트 약 2,800~2,900토큰 + 정답 약 30~250토큰입니다. 손실이 정답에만 걸리므로 `logits_to_keep=정답길이+1`로 **로짓을 정답 위치만** 만듭니다(`scripts/common.py: completion_loss`). 전체 로짓(3,072 × 151,936 × fp32 ≈ 1.9GB + 손실 계산 복사본)이 약 0.1~0.2GB로 줄어 seq 3,072가 비로소 검토 대상이 됩니다.

| 항목 | Qwen3-8B | Qwen3-4B(-Instruct-2507) | 비고 |
|---|---|---|---|
| 비임베딩 가중치(NF4) | 약 3.6~4.0GB | 약 1.9~2.1GB | 동적 양자화본은 일부 층이 16-bit라 소폭 증가 |
| 입력 임베딩(fp16) | 1.24GB → **CPU 이동 시 0** | 0.78GB(lm_head와 공유) | 8B는 임베딩·lm_head 분리 → `EMBED_ON_CPU=1`로 임베딩만 CPU |
| lm_head(fp16) | 1.24GB | (공유) | GPU 유지 |
| LoRA(r=16, 7개 projection, fp32) + 그래디언트 + 8-bit 옵티마이저 | 약 0.45GB(43.6M) | 약 0.33GB(33M) | |
| 체크포인트 활성값(층 입력 36개) | 약 0.9GB | 약 0.57GB | 36 × 3,072 × hidden × 2B |
| 층 재계산·역전파 피크 | 약 0.4~0.6GB | 약 0.3~0.4GB | MLP 중간값 위주 |
| **어텐션(SDPA)** | 0 ~ 1.8GB | 0 ~ 1.8GB | 효율 커널이면 ≈0, **math 폴백이면 32헤드 × 3,072² 행렬(fp16 0.6GB) + softmax 복사본** — RDNA2/Windows에서 어떤 커널이 쓰일지 `[미검증]` |
| 로짓/손실(정답 위치만) | 약 0.1~0.2GB | 약 0.1~0.2GB | |
| 런타임/단편화/WDDM | 약 0.4~0.8GB | 약 0.4~0.8GB | |
| **합계(효율 어텐션)** | **약 7.1~8.2GB (임베딩 CPU)** / 8.3~9.4GB (GPU) | **약 4.8~5.6GB** | |
| **합계(math 어텐션)** | 약 7.7~10GB | 약 5.4~7.4GB | |

**판정**: 4B × 3,072는 가능성이 높음 / **8B × 3,072는 임베딩 CPU 이동 + 효율 어텐션일 때만 가능** / 8B가 안 되면 4B 또는 MAX_LEN 2,560(발췌 추가 절단)로 → Phase 2 실측으로 확정.

**메모리 절감 레버 (적용 순서)**
1. 배치 1 + 그래디언트 누적, 그래디언트 체크포인팅 on, **completion 위치만 로짓 계산**(기본 적용)
2. 8-bit 옵티마이저(`adamw_bnb_8bit`) — paged 변형은 Windows에서 불안정할 수 있어 비권장(Phase 4 참고)
3. **8B: 입력 임베딩 CPU 이동**(`EMBED_ON_CPU=1`, 약 1.24GB 절감, 실험적)
4. 다른 GPU 사용 프로그램 종료(브라우저 하드웨어 가속, 게임/오버레이 등)
5. LoRA r 16 → 8, 대상 모듈을 어텐션 중심으로 축소
6. 모델 다운시프트(4B-Instruct-2507)
7. MAX_LEN 3,072 → 2,560(`build_dataset.py --max-len 2560`). 근거 문단은 유지되지만 문맥이 줄어 판정 품질 저하 가능 → 최후 수단

### 6.2 디스크 예산 (목표 여유 약 57GB) `[추정]`

| 항목 | 용량 | 필수 여부 |
|---|---|---|
| 파이썬 venv (PyTorch ROCm nightly + ROCm 패키지 + HF 라이브러리) | 12~18GB | 필수 |
| AMD HIP SDK (RCOm 문서가 전제로 표기) | 3~6GB | 필수로 간주, 필요 없음이 확인되면 제외 |
| 4-bit 사전 양자화 베이스 모델 | 5.5~6.5GB | 필수 |
| 데이터셋/전처리 산출물 | 1~5GB | 필수 |
| 체크포인트(어댑터+옵티마이저, 최근 3개 보관) | 2~3GB | 필수 |
| 서빙용 베이스 GGUF Q4_K_M | 약 5GB | 배포 시 |
| llama.cpp 바이너리 | 0.5~1GB | 배포 시 |
| Visual Studio Build Tools (bitsandbytes 소스 빌드 시에만) | 6~8GB | 조건부(빌드 후 제거 가능) |
| **합계** | **약 30~44GB (빌드 도구 포함 시 36~52GB)** | |

- 57GB 목표 대비 여유는 **약 5~27GB**로, 최악의 경우(빌드 도구 포함, 상한값) 여유가 5GB 안팎이 됩니다.
- **운영 수칙**: ① 학습 중 항상 **8GB 이상 여유 유지** ② 소스 빌드 완료 후 Build Tools·빌드 캐시 삭제 ③ `uv cache clean`·`pip cache purge` 정기 실행 ④ 체크포인트는 최근 3개만 보관 ⑤ 학습·평가 완료 전에는 베이스 GGUF 변환을 미루기.
- fp16 병합 모델(약 16GB)과 Q8 GGUF(약 8.7GB)는 **로컬 계획에서 제외**(필요 시 클라우드에서 수행).

**20GB를 추가로 마련하는 방법(우선순위 순)**
1. `설정 → 시스템 → 저장소 → 임시 파일`(Windows Update 정리, 다운로드 폴더, 휴지통)
2. 큰 파일 탐색(`WinDirStat`/`TreeSize`) 후 게임·미디어를 외장 저장장치로 이동
3. 사용하지 않는 앱 제거, `Windows.old`가 있으면 정리
4. 최대 절전 모드 파일 제거: 관리자 PowerShell에서 `powercfg /hibernate off` (보통 수 GB~10GB↑ 확보, 빠른 시작 기능 비활성화됨)
5. OneDrive 등 클라우드 파일을 "온라인 전용"으로 전환

### 6.3 RAM 예산
- 사전 양자화본(약 6GB)은 샤드 단위로 GPU에 올라가 RAM 피크가 낮아 학습 자체는 16GB로 여유 있게 가능.
- **데이터로더 워커는 0~2개**(Windows는 프로세스 생성 방식 때문에 워커가 많으면 RAM·시작 시간 증가).
- 병합(merge)은 로컬에서 하지 않음 → 어댑터 GGUF 방식(Phase 6).

### 6.4 시간 예산 `[추정]`

처리량은 실측 전까지 불확실하므로 3개 시나리오로 제시(Phase 2에서 확정).

**처리량 근거**: 8B QLoRA는 그래디언트 체크포인팅 포함 토큰당 약 6~8×N FLOPs(≈5~6×10¹⁰)입니다. RX 6600M fp16 이론치 약 17.6 TFLOPS에 실효 활용률 5~20%(행렬 전용 유닛 없음, bnb 역양자화 부담)를 적용하면 **약 20~70 tok/s**입니다. 4B는 약 1.7~1.8배 빠르다고 가정합니다.

| 작업 (토큰량) | 8B 20 tok/s | 8B 40 tok/s (기준) | 8B 70 tok/s | 4B 기준(≈70 tok/s) |
|---|---|---|---|---|
| 학습 1에폭 (361건 × 약 2,900 ≈ 1.05M) | 약 14.6시간 | **약 7.3시간** | 약 4.2시간 | 약 4.2시간 |
| p_weak 채점 1회 (검증 183건 × 약 2,950 ≈ 0.54M, forward만 ≈ 학습 속도의 4배) | 약 1.9시간 | **약 56분** | 약 32분 | 약 32분 |

- 학습 1에폭 + 채점(기본 모델 1회 + 체크포인트 3~5개)으로 **8B 기준 약 11~13시간, 4B 약 6~7시간**입니다.
- 채점은 체크포인트 수에 비례하므로 **기본 모델 1회 + 마지막 3개 체크포인트**부터 재고, 필요할 때 나머지를 잽니다.
- 8~15시간급 학습은 **체크포인트 재개·열 관리·Windows 자동 재시작 방지**가 성공 조건입니다.
- 참고 실측(다른 장비) `[확인됨: 정답셋 저장소 로그]`: Gemma 4 E4B, M2 24GB, seq 2048에서 학습 약 5.1시간 + 검증 손실 계산 3.2시간. 검증 손실 계산은 판정 품질 신호가 아니므로 이 계획에서는 뺐습니다.

---

## 7. 단계별 작업계획

### 개요

| Phase | 내용 | 예상 소요 | 게이트 |
|---|---|---|---|
| 0 | 사전 점검·디스크 확보·드라이버 | 0.5일 | G0 |
| 1 | Windows 환경 구축 | 1~2일 | **G1a(PyTorch GPU 인식) / G1b(bnb 4-bit)** |
| 2 | 스모크 테스트·벤치마크 | 0.5~1일 | **G2 (Go/No-Go)** |
| 3 | 정답셋 빌드(GPU 불필요) | 0.5일(병행 가능) | G3 |
| 4 | 학습 실행 | 0.5~1일 | G4 |
| 5 | p_weak 평가·체크포인트 선택·반복 | 1~2일 | G5 |
| 6 | 변환·배포 | 0.5일 | G6 |
| 7 | 문서화·재현성 | 0.5일 | 종료 |
| | **합계** | **약 5~10일** | |

> Phase 3(정답셋 빌드)은 GPU가 필요 없어 Phase 1~2와 **병행**할 수 있습니다. 토큰 길이 실측이 G2의 seq 목표(3,072)를 정합니다.

---

### Phase 0. 사전 점검 및 준비 (G0)

- [ ] **시스템 복원 지점 생성** (드라이버·레지스트리 변경 대비)
- [ ] 중요 데이터 백업
- [ ] **디스크 20GB 추가 확보 → 여유 ≥57GB** (§6.2의 방법 참고)
- [ ] 현재 AMD 그래픽 드라이버 버전 확인(`설정 → 시스템 → 디스플레이 → 고급 → 어댑터 속성` 또는 Adrenalin 소프트웨어). **26.1.1 미만이면 업데이트 필요**(R13 참고)
- [ ] 전원 설정: 어댑터 상시 연결, `powercfg /change standby-timeout-ac 0`, `powercfg /change monitor-timeout-ac 0`(필요 시), 학습 기간 중 **Windows Update 일시 중지**·활성 시간 설정
- [ ] OMEN 성능 모드(OMEN Gaming Hub 또는 HP 전원 설정), 흡기구 청소/쿨링패드, 평평한 단단한 표면 사용
- [ ] Hugging Face 계정/토큰 준비(필요 시)
- [ ] §3.3 미확정 항목 확정
- [ ] 정답셋 저장소 clone 및 기준 커밋 확인(Phase 3-1)
- [ ] 클라우드 폴백 계정 사전 준비(반출 허용됨)

**완료기준(G0)**: 디스크 여유 ≥57GB, 복원 지점 생성, 드라이버 버전 확인/갱신, 요구사항 확정, 정답셋 준비.

**Phase 0 실측 기록 (2026-12-07)** `[확인됨]`

| 항목 | 결과 | 상태 |
|---|---|---|
| 디스크 여유 | C: 58.3GB(목표 ≥57GB) | ✅ 충족 |
| 시스템 복원 지점 | #327 "qwen-qlora Phase0 (before driver/TDR changes)" 생성 | ✅ |
| AC 절전 | 대기 2시간 → 안 함(`powercfg /change standby-timeout-ac 0`) | ✅ (되돌리기: `powercfg /change standby-timeout-ac 120`) |
| GPU 드라이버 | **31.0.12002.11001 (2023-05-30)** — 요구 Adrenalin 26.1.1보다 한참 낮음 | ❌ **업데이트 필요(R13)** |
| 재부팅 대기 | Windows Update 재부팅 필요 상태 | ⚠️ 학습 전에 재부팅 |
| 긴 경로 지원 | 이미 활성(`LongPathsEnabled=1`) | ✅ |
| TdrDelay | 미설정 (G2에서 리셋이 관찰되면 적용) | — |
| 참고 | 페이지파일 31.8GB, 최대 절전 파일 6.1GB(디스크가 부족해지면 회수 가능), `uv` 미설치, `C:t` 없음 | — |
| 미실시 | 드라이버 설치, Windows Update 일시 중지, Defender 제외(`C:t`), HF 토큰, 클라우드 계정, 쿨링 점검 | 사용자 작업/승인 필요 |


---

### Phase 1. Windows 환경 구축 (G1a / G1b)

**1-1. 작업 폴더·도구**
```powershell
# 영문·짧은 경로 사용 (경로 길이/인코딩 문제 예방)
mkdir C:\ft; cd C:\ft
pip install uv
# (선택) 긴 경로 지원 활성화: 그룹 정책 또는 레지스트리 LongPathsEnabled=1
```
- Git for Windows 설치. (bitsandbytes 소스 빌드가 필요할 때만 Visual Studio Build Tools 설치)

**1-2. PyTorch ROCm nightly (gfx103X) 설치 — G1a**

권장 방법: **RCOm 저장소의 `setup-nightly.bat`/`envs/nightly/requirements.txt`를 재사용**하되, **실행 전에 스크립트 내용을 직접 읽고** 필요한 부분만 사용하세요(외부 스크립트를 무검토 실행하지 않기).
```powershell
git clone https://github.com/ssubedir/RCOm-windows-gfx1030
# envs\nightly\requirements.txt 의 휠 URL/버전을 확인한 뒤:
uv venv --python 3.12 C:\ft\.venv
C:\ft\.venv\Scripts\Activate.ps1
uv pip install -r RCOm-windows-gfx1030\envs\nightly\requirements.txt
```
대안(직접 설치): AMD nightly 인덱스(`https://rocm.nightlies.amd.com/v2-staging/gfx103X-dgpu/`)에서 `torch torchvision torchaudio`를 `--pre`로 설치. 인덱스 경로·버전은 변동되므로 **TheRock 저장소의 `RELEASES.md`에서 최신 경로를 확인**하세요 `[확인됨: RCOm이 위 인덱스를 사용]`.

**1-3. GPU 검증 — G1a/G1b**: [`scripts/verify_env.py`](../scripts/verify_env.py)
```powershell
python scripts/verify_env.py      # 종료 코드 0 = G1a·G1b 통과
```
- G1a: 장치·arch·VRAM 출력, fp16 행렬곱(TFLOPS)과 NaN, **bf16 대비 속도**(compute dtype 판단 근거), SDPA.
- G1b: bnb `Linear4bit` forward **+ backward**(QLoRA는 4-bit 층을 통과하는 입력 그래디언트가 필요), `AdamW8bit` 1스텝.
- **G1a 통과 기준**: `cuda_available=True`, 장치명이 RX 6600M, arch가 gfx1032 계열, 행렬곱·SDPA 정상.
- iGPU가 목록에 함께 나오면 `HIP_VISIBLE_DEVICES`로 dGPU만 사용.

**1-4. bitsandbytes 설치 — G1b**

시도 순서:
1. `uv pip install bitsandbytes` 후 `python -m bitsandbytes`로 진단. (0.50.0 이상에 Windows ROCm 휠이 있음 `[확인됨]`. 휠이 ROCm 7.2/7.14 기준이라 nightly(7.12)와 버전이 다르면 라이브러리 탐색이 실패할 수 있음 → 환경변수 `BNB_ROCM_VERSION` 지정 시도)
2. 실패 시 **소스 빌드**(참고 절차 `[미검증]`, gfx1032 대상):
```powershell
# 전제: VS Build Tools(C++), Ninja, CMake, 파이썬 venv의 rocm[devel] 패키지(ROCm SDK 헤더/컴파일러)
git clone https://github.com/bitsandbytes-foundation/bitsandbytes.git; cd bitsandbytes
pip install ninja cmake
cmake -G Ninja -DCOMPUTE_BACKEND=hip -S . -B build -DCMAKE_BUILD_TYPE=Release `
  -DBNB_ROCM_ARCH="gfx1032" -DHIP_PLATFORM=amd `
  -DCMAKE_CXX_COMPILER="$env:ROCM_PATH/lib/llvm/bin/clang++.exe" `
  -DCMAKE_HIP_COMPILER="$env:ROCM_PATH/lib/llvm/bin/clang++.exe" `
  -DCMAKE_PREFIX_PATH="$env:ROCM_PATH"
cmake --build build -j
pip install -e .
```
   > 위 옵션은 gfx110x용 커뮤니티 빌드 가이드와 bitsandbytes ROCm Windows 빌드 PR을 참고해 구성한 것으로, **RX 6600M에서의 성공은 확인되지 않았습니다.** 빌드 상세는 저장소 문서의 최신 지침을 우선하세요.
3. 둘 다 실패 → §1.3 폴백 트리로 이동(시간 상한 1일).

- **G1b 통과 기준**: `verify_env.py`의 G1b PASS + `bench_qlora.py` 2-1 단계에서 4-bit 모델 로드·forward 성공(NaN 없음).

**1-5. 학습 라이브러리 (버전 고정)**
```powershell
uv pip install transformers peft accelerate datasets tensorboard
uv pip freeze > C:\ft\requirements.lock     # 실제 동작하는 조합을 고정·기록
```
- `torch`/`rocm` 휠은 nightly라 **삭제될 수 있습니다.** 동작 확인 후 `requirements.lock`에 정확한 버전을 기록하고, 디스크 여유가 충분하면 `pip download`로 핵심 휠을 보관하세요.

**1-6. 베이스 모델 사전 다운로드**
```powershell
uv pip install huggingface_hub
huggingface-cli download unsloth/Qwen3-8B-unsloth-bnb-4bit   # HF_HOME 경로에 저장 (최신 버전은 `hf download`)
# 4B 후보도 미리 받아 두면 G2에서 바로 비교 가능(약 2.5~3.5GB)
```

**1-7. Windows 안정화 설정**
- **TDR 완화**(장시간 GPU 연산 중 드라이버 리셋 방지): 관리자 권한으로 `HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers`에 DWORD `TdrDelay`=`60`(초) 추가 후 재부팅. *복원 지점 생성 후 적용하며, 값을 되돌리려면 항목 삭제.* 효과는 드라이버·상황에 따라 다르므로 학습 중 GPU 리셋이 관찰될 때 적용해도 됩니다.
- 백신 실시간 검사에서 `C:\ft` 폴더 제외(대용량 파일 I/O 지연 방지)
- 모니터링 도구 설치: **HWiNFO64** 또는 GPU-Z(온도·클럭·전력·VRAM). Windows에는 `rocm-smi`가 없으므로 작업 관리자 → 성능 → GPU(전용 GPU 메모리)와 병행.

**완료기준(G1)**: G1a·G1b 통과 + `requirements.lock` 기록. 실패 시 §1.3 폴백.

---

### Phase 2. 스모크 테스트 & 벤치마크 — Go/No-Go (G2)

**벤치마크 스크립트**: [`scripts/bench_qlora.py`](../scripts/bench_qlora.py) — 실제 학습과 같은 경로(fp16 compute 강제, fp16 AMP + GradScaler, completion 위치만 로짓, 판정 토큰 가중, 8-bit 옵티마이저)로 seq별 피크 VRAM·tok/s·예제당 초를 잽니다. `SOAK_MINUTES`를 주면 연속 안정성 테스트를 합니다.

> ⚠️ **compute dtype 함정**: 사전 양자화 모델에 `BitsAndBytesConfig`를 넘기면 transformers는 이를 병합하지 않고 **모델에 저장된 설정**(unsloth 4-bit본은 보통 `bnb_4bit_compute_dtype=bfloat16`)을 씁니다. RDNA2는 bf16이 비네이티브라 느려지고, 벤치마크도 bf16 속도를 재게 됩니다. `common.load_4bit_model()`은 로드 후 모든 `Linear4bit`의 `compute_dtype`을 fp16으로 강제하고 저장값을 출력합니다.

| 단계 | 모델 | 명령(PowerShell) | 확인 항목 |
|---|---|---|---|
| 2-1 | Qwen3-0.6B(4-bit) | `$env:BASE_MODEL="unsloth/Qwen3-0.6B-unsloth-bnb-4bit"; $env:SEQS="3072"; python scripts/bench_qlora.py` | 파이프라인 end-to-end, NaN 여부, `[compute_dtype]` 로그 |
| 2-2 | **Qwen3-4B-Instruct-2507**(4-bit) | `$env:BASE_MODEL="<4B 4-bit ID>"; python scripts/bench_qlora.py` | seq 2048/2560/3072 피크 VRAM, tok/s |
| 2-3 | **Qwen3-8B**(4-bit) | `python scripts/bench_qlora.py` → OOM이면 `$env:EMBED_ON_CPU="1"`로 재시도 | 같은 항목 + 임베딩 CPU 이동 효과 |
| 2-4 | 2-2/2-3 중 채택 후보 | `$env:SEQS="3072"; $env:SOAK_MINUTES="30"` | 온도·스로틀링(1분 단위 tok/s), 메모리 누수(alloc 증가), TDR |

**측정 항목**: allocated/reserved 피크, tok/s, 예제당 초, **작업 관리자의 "공유 GPU 메모리" 증가 여부**(Windows는 VRAM이 부족할 때 OOM 대신 시스템 메모리로 넘쳐 매우 느려질 수 있음 `[미검증: HIP에서의 동작]`), HWiNFO의 GPU 온도/전력/클럭.

**G2 판정 기준**

| 결과 | 결정 |
|---|---|
| 8B가 seq 3,072에서 30분 안정, 공유 메모리 넘침 없음, tok/s ≥ 30 | **8B로 학습**(필요 시 `EMBED_ON_CPU=1`) |
| 8B 불가/불안정 또는 tok/s < 30, 4B는 3,072에서 안정 | **4B-Instruct-2507로 학습**. 8B는 클라우드에서 선택 수행 |
| 둘 다 3,072 불가, 4B가 2,560에서 안정 | `build_dataset.py --max-len 2560`으로 재구축 후 4B 학습 |
| fp16 loss NaN/Inf | lr 하향·그래드 클립 강화 → 그래도 지속 시 bf16 폴백(느림) |
| 30분 내 드라이버 리셋/블루스크린 | TDR 설정·전력 제한 적용, 재현되면 클라우드 폴백 |

**완료기준(G2)**: 모델 크기·MAX_LEN·임베딩 위치·옵티마이저를 **측정값과 함께 확정**.

---

### Phase 3. 데이터 준비 (G3) — 정답셋 빌드

데이터는 `opis-gold-benchmarks`가 이미 수집·검증·분할했습니다(§3.4). 이 Phase는 **Qwen 학습 형식으로 결정적으로 변환**하는 일만 합니다. Phase 1~2와 병행할 수 있고 GPU가 필요 없습니다.

**3-1. 정답셋 받기·고정**
```powershell
git clone https://github.com/worldinyj/opis-gold-benchmarks C:\ft\opis-gold-benchmarks
git -C C:\ft\opis-gold-benchmarks checkout 1921921a3e3401b43cd290db08dff348c8ae975a   # 기준 커밋(갱신 시 변경)
```

**3-2. 빌드** — [`scripts/build_dataset.py`](../scripts/build_dataset.py)
```powershell
python scripts/build_dataset.py --gold-dir C:\ft\opis-gold-benchmarks `
  --base-model unsloth/Qwen3-8B-unsloth-bnb-4bit --max-len 3072 --val-fold fold_0
```
| 처리 | 내용 |
|---|---|
| 라벨 필터 | 합의 등급 A/B + 확정 상태 + 정답 JSON과 일치(`--grades A,B`) |
| 정답 형식 | `--target short`(기본): 판정 + 한 문장 사유 + 근거 ≤2, 비취약은 빈 사유·근거. 키 순서 `vulnerable` 먼저 고정(판정 토큰 위치 보장) |
| 렌더링 | Qwen3 채팅 템플릿, `enable_thinking=False`. prompt와 completion을 따로 토큰화(추론 시 프롬프트 토큰화와 일치). 템플릿 전체 렌더링과 바이트 단위 일치 `[확인됨]` |
| 길이 | 실제 토큰 수 기준 `--max-len` 초과 시 근거가 아닌 발췌 문단을 뒤에서부터 제거 |
| 분할 | 사건 단위 고정, `--val-fold` 검증 / 나머지 fold 학습 / test 별도. 분할 간 사건 중복 검사(assert) |
| 학습 분포 | `--pos-repeat 2 --neg-keep 0.5`(시드 고정) |
| 기록 | `data/build_report.json`: 정답셋 커밋·dirty 여부, 입력·출력 SHA-256, 제외 사유별 건수, 절단 건수, 분할별 토큰 통계 |

**3-3. 실측 결과(기준 커밋, Qwen3-8B 토크나이저)** `[확인됨: 2026-12-07]`

| 분할 | 건수 | 사건 | 취약 | 토큰 중앙값 / 최대 |
|---|---|---|---|---|
| train(균형화 후) | 361 | 22 | 116 | 2,939 / 3,072 |
| valid(fold_0) | 183 | 8 | 50 | 2,963 / 3,072 |
| test | 204 | 8 | 37 | 2,919 / 3,072 |

제외 0건. 문단 절단은 fold_0 156 / fold_1 179 / fold_2 52 / fold_3 101 / test 156건.

**3-4. 전문가 확정 라벨 반영 절차(추후)**
1. 전문가 판정이 정답셋(`three_ai_matrix.json`의 등급 A, `gemini_t_a.jsonl`)에 반영된 커밋을 받는다.
2. 새 커밋으로 `checkout` → `build_dataset.py` 재실행 → `build_report.json`의 커밋·건수 변화를 확인한다.
3. **분할은 사건 단위로 고정**되어 있으므로 test 사건이 학습에 섞이지 않는다. 라벨이 바뀐 행은 `OUT_DIR`을 새로 만들어 다시 학습한다(같은 디렉터리 재개는 `train_qlora.py`가 설정·데이터 해시 불일치로 막음).
4. 주의: 정답 JSON의 사유·근거는 Gemini 출력이라, **전문가 판정이 Gemini와 반대인 행은 정답셋 쪽에서 사유·근거를 새로 마련해야** 학습에 쓸 수 있다(정답셋 저장소의 과제).

**완료기준(G3)**: `data/{train,valid,test}.jsonl` + `build_report.json`, 제외·절단 사유 검토, test 미열람.

---

### Phase 4. 학습 실행 (G4)

**4-1. 기본 하이퍼파라미터** (정답셋 저장소 Gemma 4 실험 R7(v2) 설정을 출발점으로)

| 항목 | 값 (환경 변수) | 근거 |
|---|---|---|
| 양자화 | NF4 사전 양자화본, compute dtype **fp16 강제** | RDNA2 bf16 비네이티브, §Phase 2 함정 |
| LoRA r / alpha / dropout | 16 / 32 / 0.05 (`LORA_R`) | |
| target_modules | q,k,v,o,gate,up,down (`TARGET_MODULES`) | VRAM 부족 시 어텐션 4개로 축소 |
| **손실** | **정답(completion) 위치만, 판정 토큰 가중 16** (`DECISION_WEIGHT`) | v1에서 판정 토큰이 손실의 약 1% → 판정 붕괴 |
| 샘플 가중 | 정답셋 `loss_weight`(비취약 미검토 0.5) 적용 (`USE_SAMPLE_WEIGHT=1`) | |
| 학습률 | **5e-5** (`LR`) | v1(2e-4)에서 기본 모델의 판정 신호가 지워짐 |
| 스케줄러/워밍업 | cosine / 5% | |
| 배치 | 1 × 누적 8 = 유효 8 (`GRAD_ACCUM`) | 에폭당 약 46스텝 |
| 에폭 | 1 (`EPOCHS`) | 데이터 361건, 과적합·판정 붕괴 위험 |
| 옵티마이저 | `adamw_bnb_8bit` → 실패 시 `adamw_torch` (`OPTIM`) | paged 옵티마이저는 Windows ROCm에서 불확실 `[미검증]`, 사용 안 함 |
| max_grad_norm | 0.3 | fp16 안정성 |
| 정밀도 | fp16 AMP(+GradScaler), LoRA 파라미터 fp32 확인 | |
| max seq | 3,072 (`MAX_LEN`, G2 결과로 조정) | |
| **학습 중 검증** | **없음** | 검증 손실은 판정 품질 신호가 아님(§1.2-7). 시간도 절약 |
| 체크포인트 | **10스텝(약 80예제, 8B 기준 약 1.5시간)마다**, 전부 보관 (`SAVE_STEPS`) | 리셋 대비 + 사후 p_weak 선택. 개당 약 0.3GB |

**4-2. 학습 스크립트**: [`scripts/train_qlora.py`](../scripts/train_qlora.py)
```powershell
$env:OUT_DIR = "C:\ft\runs\qwen3-8b-ta-v1"      # 실행마다 새 디렉터리
# $env:EMBED_ON_CPU = "1"                        # G2에서 필요했다면
python scripts/train_qlora.py *>&1 | Tee-Object -FilePath train.log
```
- TRL `SFTTrainer` 대신 **Trainer를 상속한 가중 손실 트레이너**를 씁니다. 판정 토큰 가중과 completion 위치만 로짓 계산이 필요하고, TRL의 버전별 인자 변화(`max_length`↔`max_seq_length` 등)를 피하기 위해서입니다.
- Trainer가 손실을 항상 누적 스텝 수로 나누도록 고정했습니다(transformers 버전에 따라 이 동작이 달라 손실이 누적 배수만큼 커질 수 있음).
- `OUT_DIR/run_config.json`에 설정과 `train.jsonl` 해시를 기록합니다. 같은 디렉터리에서 설정이 다르면 재개를 거부합니다.

**4-3. 운영 수칙 (Windows)**
- 창을 닫거나 로그오프하면 중단되므로 **세션 유지**(원격 접속 시 연결 끊김 주의).
- 학습 중 **노트북 덮개 닫기·절전 금지**, 어댑터 연결, Windows Update 재시작 방지(활성 시간/일시 중지).
- 모니터링: `tensorboard --logdir C:\ft\runs`(가중 손실이므로 추세만 참고), HWiNFO(GPU 온도). GPU 온도가 계속 **>85℃**면 쿨링 보강 또는 전력 제한.
- 이상 징후: loss NaN → 중단 후 마지막 체크포인트 + 학습률 하향. 드라이버 리셋 → TDR 설정(Phase 1-7) 후 같은 명령으로 재개.

**완료기준(G4)**: 학습 완료, 체크포인트·`final_adapter` 저장, `train.log` 보관.

---

### Phase 5. 평가 및 반복 (G5)

**5-1. 채점 스크립트**: [`scripts/eval_pweak.py`](../scripts/eval_pweak.py) — 생성 없이 `{"vulnerable":` 다음 토큰의 확률로 **p_weak = p(true) / (p(true)+p(false))**를 구합니다. 예제당 forward 1회라 빠릅니다.
```powershell
python scripts/eval_pweak.py --base-only                                         # ① 기준선: 기본 모델 제로샷(검증 fold)
python scripts/eval_pweak.py --checkpoints-dir C:\ft\runs\qwen3-8b-ta-v1        # ② 체크포인트별
python scripts/eval_pweak.py --adapter C:\ft\runs\qwen3-8b-ta-v1\checkpoint-40 `
  --data data/test.jsonl --final --threshold 0.5                                 # ④ 최종 1회
```

**5-2. 지표** (정답셋 저장소 규칙과 같게)

| 지표 | 정의 |
|---|---|
| 속성 micro F1 @임계값 | 주 지표. 취약=양성, 기본 임계값 0.5 |
| p_weak AUC | 임계값과 무관한 판정 신호 강도 |
| 스윕 최적 F1 / 임계값 | 같은 분할에서 고른 값이라 **낙관적**. 다른 분할에는 고정 적용 |
| micro F1 95% CI | 사건 단위 bootstrap |
| decision_mass | true/false 두 토큰의 확률 합. 낮으면 형식을 따르지 않는다는 뜻 |

**5-3. 절차와 성공 기준**
1. **기준선**: 같은 검증셋에서 Qwen 기본 모델 제로샷의 AUC·F1@0.5를 잰다(Gemma 기준선 0.569는 채점셋이 달라 직접 비교 불가, §3.4).
2. **체크포인트 선택**: 검증 손실이 아니라 **AUC와 F1@0.5**로 고른다. 기준: **AUC ≥ 기본 모델 AUC 그리고 F1@0.5 > 기본 모델 F1@0.5**.
3. **통과하면 test 1회**: 선택한 체크포인트와 임계값(검증에서 고정)으로 채점. 비교 기준은 기본 모델 test 점수와 정답셋 로그의 빈도사전 기준선(test 0.492 / 임계 조정 0.563, 채점 행 구성이 약간 다름).
4. **미통과 시 폴백**(정답셋 로그의 결론과 같음): **하이브리드** — 판정은 기본 모델 p_weak(임계값 약 0.5), 사유·근거는 어댑터로 생성.
5. **추가 예정(미구현)**: 생성 채점(JSON 유효율, 인용 일치율, 근거 문단 적중). 정답셋 저장소의 `verify_quotes.py` 규칙을 재사용할 수 있다.

**5-4. 반복 규칙**
- 개선 순서: **데이터(라벨 확충·전문가 라벨) → 손실 설계(DECISION_WEIGHT, 형식) → 하이퍼파라미터 → 모델 크기**. 한 번에 한 변수만 변경.
- 4-fold 교차검증은 fold당 학습 1회 + 채점이 들어 8B 기준 fold당 약 12시간입니다. 최종 설정이 정해진 뒤에만 수행.

**완료기준(G5)**: 검증 fold에서 기준선 대비 결과표(AUC·F1·CI), 선택 근거, test 1회 결과 또는 하이브리드 결정 기록.

---

### Phase 6. 변환·배포 (G6)

**기본 경로: LoRA 어댑터를 GGUF로 변환해 런타임 적용** (병합 불필요, 16GB 원본 불필요)

```powershell
# llama.cpp 준비 (택1)
#  (a) Vulkan 빌드: git clone https://github.com/ggml-org/llama.cpp; cmake -B build -DGGML_VULKAN=ON; cmake --build build -j
#  (b) 릴리스 바이너리 사용 (Vulkan 또는 lemonade-sdk/llamacpp-rocm 의 gfx103X Windows 빌드)

# 1) 베이스 GGUF(Q4_K_M) 준비: 공개 변환본 사용 또는 직접 변환·양자화 (디스크 약 5GB)
# 2) LoRA 어댑터 -> GGUF  (--base-model-id: 원본 모델의 config만 받아 사용, 가중치 불필요)
python convert_lora_to_gguf.py --base-model-id Qwen/Qwen3-8B C:\ft\runs\...\final_adapter --outfile adapter.gguf
# 3) 서빙
.\llama-server.exe -m Qwen3-8B-Q4_K_M.gguf --lora adapter.gguf -ngl 99 -c 4096
```
- `[확인됨]` `convert_lora_to_gguf.py`는 베이스 모델의 config만 필요하고 가중치는 필요 없습니다.
- 인자명/스크립트명은 llama.cpp 버전에 따라 달라질 수 있으니 저장소 최신 문서를 확인하세요.
- **검증**: 동일 프롬프트 20개로 *PEFT(Python) 출력 vs GGUF+LoRA 출력*을 비교(템플릿 일치 확인).
- **thinking 일치**: 학습 프롬프트는 `enable_thinking=False`로 렌더링되어 끝에 빈 `<think>

</think>

` 블록이 붙습니다. 서빙에서도 같은 프롬프트가 되도록 `llama-server --jinja` + 요청의 `chat_template_kwargs: {"enable_thinking": false}`를 쓰거나, `/completion` 엔드포인트에 `render_prompt()`로 만든 문자열을 그대로 보냅니다. 4B-Instruct-2507은 thinking이 없어 이 문제가 없습니다.
- **양자화 차이**: 어댑터는 NF4 가중치 위에서 학습되었고 서빙 베이스는 Q4_K_M입니다. 오차가 생길 수 있으므로 GGUF 쪽에서도 검증 fold의 판정 일치율을 확인합니다(R20).
- 로컬 병합 단일 GGUF는 fp16 원본(약 16GB)과 RAM이 필요해 **로컬 비권장**(필요 시 클라우드에서 수행, 4-bit 위 병합은 정밀도 손실).

**배포 선택지**: llama.cpp(Vulkan/ROCm), Ollama(Modelfile), LM Studio. Windows에서는 Vulkan 백엔드가 호환성이 좋은 편입니다.

**완료기준(G6)**: 로컬 서빙·응답 확인, 변환 전후 품질 비교 통과, tok/s 기록.

---

### Phase 7. 문서화·재현성·유지보수

- [ ] `README`: 환경(OS/드라이버/ROCm nightly 버전/torch/라이브러리), 실행 명령, 환경변수
- [ ] `requirements.lock`, 학습 설정, 데이터 해시, seed
- [ ] 모델 카드: 베이스 모델·라이선스(Apache-2.0 준수 표기), 데이터 개요, 평가 결과, 한계·위험
- [ ] 재학습 절차 및 버전 규칙(`v1.0`, `v1.1`)
- [ ] 최종 어댑터·평가 리포트를 외부 저장소/클라우드에 이중 보관(Windows 디스크 여유가 작으므로 정리 대상에서 제외)

---

## 8. 리스크 레지스터

| ID | 리스크 | 확률 | 영향 | 대응 |
|---|---|---|---|---|
| **R1** | **bitsandbytes 4-bit가 gfx1032(Windows ROCm)에서 동작 실패** | **중~상** | **상** | G1b에서 조기 검증 → 휠/소스 빌드 → 폴백 트리(클라우드/Ubuntu/소형 fp16) |
| **R2** | **nightly gfx103X PyTorch가 RX 6600M을 인식 못하거나 커널이 불안정** (실측 사례는 RX 6800) | 중 | 상 | G1a 검증, nightly 날짜 변경, 드라이버 조정 → 폴백 트리 |
| R3 | 8B × seq 3,072에서 VRAM OOM | **상** | 중 | completion 위치만 로짓(기본), 임베딩 CPU 이동, 4B-Instruct-2507, MAX_LEN 2,560 |
| R4 | fp16 수치 불안정(NaN/Inf) | 중 | 중 | lr↓, 그래드 클립, bf16 폴백 |
| **R5** | **디스크 부족**(57GB 목표, 최악 시 여유 5GB대) | 중 | 상 | 운영 수칙(§6.2), 빌드 도구 삭제, 캐시 정리, 8GB 여유 유지 |
| R6 | RAM 부족 | 하 | 중 | 워커 0, 병합 로컬 제외 |
| R7 | 노트북 열 스로틀링/장시간 가동 장애 | 중 | 중 | 쿨링 보강, 전력 제한, 분할 학습 |
| R8 | 데이터 품질/누수로 평가 왜곡 | 중 | 상 | Test 격리, 누수 점검, 블라인드 평가 |
| R9 | 파인튜닝 후 일반 능력 저하 | 중 | 중 | 회귀 벤치, r↓, 일반 대화 데이터 혼합 |
| R10 | 라이브러리 버전 변경으로 재현 실패 | 중 | 중 | `requirements.lock` 고정 |
| R11 | **Windows 드라이버 리셋(TDR)/블루스크린** | 중 | 중 | TdrDelay 설정, 체크포인트 100 step, 전력 제한 |
| R12 | 클라우드 폴백 시 민감 데이터 노출 | 하 | 상 | 데이터 분류, 비식별화, 민감 데이터는 로컬만 |
| **R13** | **HP OMEN의 GPU 드라이버가 26.1.1 미만이고 AMD 일반 드라이버 설치가 제한될 수 있음** | 중 | 중 | 복원 지점 후 AMD 최신 드라이버 설치 시도, 불가 시 HP 최신 드라이버 확인 → 안 되면 폴백 |
| **R14** | **nightly 휠이 삭제/변경되어 재설치 불가** | 중 | 중 | 동작 확인 직후 버전 기록, 가능하면 핵심 휠 보관 |
| R15 | 소스 빌드 도구(VS Build Tools)로 디스크 압박 | 중 | 중 | 빌드 후 즉시 제거 |
| R16 | Windows 자동 업데이트/재시작으로 학습 중단 | 중 | 중 | 업데이트 일시 중지, 체크포인트 재개 |
| **R17** | **파인튜닝이 기본 모델의 판정 신호를 지움**(Gemma v1: F1 0.000) | **중~상** | **상** | 판정 토큰 가중·짧은 정답·양성 과표본·낮은 lr, p_weak로 체크포인트 선택, 미달 시 하이브리드 |
| R18 | 사전 양자화본의 bf16 compute dtype이 그대로 쓰여 느려짐 | 상(미조치 시) | 중 | `force_compute_dtype()`로 fp16 강제, 로그로 확인 |
| R19 | VRAM 부족 시 OOM 대신 공유 GPU 메모리로 넘쳐 극단적으로 느려짐 | 중 | 중 | G2에서 작업 관리자 공유 메모리 확인, tok/s 이상치 점검 |
| R20 | NF4에서 학습한 어댑터를 Q4_K_M 베이스에 적용할 때 품질 차이 | 중 | 중 | GGUF 쪽에서도 검증 fold 판정 일치율 확인 |
| R21 | 정답셋 갱신(전문가 라벨)으로 라벨·건수가 바뀌어 결과 비교 불가 | 중 | 중 | 커밋 고정, `build_report.json`, 실행별 `run_config.json`(데이터 해시) |
| R22 | 발췌 문단 절단(69%)으로 판정 문맥 손실, 검증셋이 Gemini 일치 행만 포함해 낙관 편향 | 중 | 중 | 근거 문단은 유지, 같은 검증셋에서 기본 모델 기준선, MAX_LEN 축소는 최후 수단 |

---

## 9. 트러블슈팅 매트릭스

| 증상 | 가능 원인 | 조치 |
|---|---|---|
| `torch.cuda.is_available()==False` | 드라이버 버전/인덱스 불일치/휠이 gfx103X용 아님 | 드라이버 ≥26.1.1 확인, `gfx103X-dgpu` 인덱스 확인, 새 venv에서 재설치 |
| 장치 목록에 iGPU도 표시 | 다중 GPU | `HIP_VISIBLE_DEVICES=0` |
| 임포트/실행 즉시 크래시 | ROCm 런타임 DLL 누락/버전 충돌 | venv 재생성, HIP SDK 설치 여부 확인, VC++ 재배포 패키지 설치 |
| bitsandbytes 임포트/커널 오류 | ROCm 버전 불일치(휠 7.2/7.14 vs nightly 7.12), gfx1032 미포함 | `BNB_ROCM_VERSION` 지정, 소스 빌드(`gfx1032`), 불가 시 폴백 |
| OOM (모델 로드 중) | 임베딩 fp16 + 단편화, 다른 프로세스의 VRAM 사용 | 브라우저 하드웨어 가속 끄기, `PYTORCH_HIP_ALLOC_CONF` 조정 |
| OOM (학습 중) | seq 과다, 로짓 메모리 | seq↓, r↓, 배치 1 확인 |
| paged 옵티마이저 오류/멈춤 | 통합 메모리 미지원 | `OPTIM=adamw_bnb_8bit` → `adamw_torch` |
| loss=NaN | fp16 오버플로, lr 과다 | lr 1e-4, `max_grad_norm` ≤0.3, bf16 폴백 |
| 학습 중 화면 깜빡임/앱 종료 후 GPU 미인식 | TDR 드라이버 리셋 | TdrDelay 설정, 전력 제한, 재부팅 후 체크포인트 재개 |
| 학습이 극단적으로 느림 | 스로틀링, 전원 모드 | HWiNFO로 클럭·온도 확인, 성능 모드·쿨링 개선 |
| 한글 경로/로그에서 인코딩 오류 | Windows 기본 코드페이지 | `PYTHONUTF8=1`, 영문 경로 사용 |
| 학습 후 답변 반복/이상 | 템플릿·EOS·thinking 불일치 | 템플릿 일치, EOS 학습 포함 확인 |
| GGUF 출력이 PEFT와 다름 | 템플릿/양자화 손실/변환 버전 | 동일 템플릿, Q8로 비교, 변환 스크립트 최신화 |

---

## 10. 의사결정 기록 (Decision Log)

| # | 결정 | 근거 | 재검토 조건 |
|---|---|---|---|
| D1 | QLoRA(NF4) 채택 | 8GB로 가능한 유일한 8B 경로 | G2에서 불안정 |
| D2 | 기본 모델 Qwen3-8B | 순수 트랜스포머·Apache-2.0·호환성 | 사용자 지정 모델 확인 시 |
| D3 | **Windows 네이티브 채택 (사용자 결정, v2.0)** | 외장 SSD 없이 진행 가능, 사용자 선호 | G1a/G1b 실패 시 Ubuntu 외장 SSD 또는 클라우드 |
| D4 | nightly gfx103X 빌드 사용, `HSA_OVERRIDE` 미사용 | 공식 휠+override는 RX 6800에서 미인식 `[확인됨]` | 공식 RDNA2 Windows 지원 추가 시 |
| D5 | 어댑터 GGUF 런타임 적용 | 16GB RAM, 병합 불필요 | 단일 병합 모델이 꼭 필요해질 때(클라우드) |
| D6 | 4B를 정식 비교 후보로 포함 | 8GB 현실성 | 8B가 G2 통과 + 품질 격차 입증 |
| D7 | 클라우드는 보험 트랙 | 단일 장애점 제거 | 데이터 반출 불가 시 제한 |
| D8 | 4-bit 사전 양자화 베이스 사용 | 디스크·RAM·로딩 시간 절감 | 품질 저하 확인 또는 fp16 병합 필요 시 |
| D9 | 디스크 57GB 확보 목표 (사용자 결정) | §6.2 예산 상 최소 충족 | 소스 빌드 등으로 여유 <8GB 시 추가 정리 |
| D10 | paged 옵티마이저 대신 `adamw_bnb_8bit` | Windows ROCm 통합 메모리 불확실 | Phase 2에서 paged 동작 확인 시 |
| D11 | **학습 데이터: `opis-gold-benchmarks` T-A** (사용자 결정, v3.0) | 검증된 인용·사건 단위 분할·3-AI 합의 라벨 | 전문가 확정 라벨 반영 시 재빌드 |
| D12 | MAX_LEN 3,072 + completion 위치만 로짓 계산 | Qwen 토큰 중앙값 3,198, 2,048이면 95%가 절단 | G2에서 3,072 불가 시 2,560 |
| D13 | 판정 토큰 가중(16)·짧은 정답·양성 ×2·lr 5e-5·1에폭 | Gemma v1 판정 붕괴, R7(v2) 설정 | 정답셋 저장소 R7 결과 확인 후 조정 |
| D14 | 학습 중 검증 손실 없음, p_weak AUC/F1로 선택 | 검증 손실은 판정 품질 신호가 아님(R3) | 생성 채점 구현 후 병행 |
| D15 | 4B 후보는 Qwen3-4B-Instruct-2507 | thinking 없는 전용 모델, 토크나이저 동일 | G2·G5 비교 결과 |
| D16 | TRL 대신 Trainer 상속 자체 트레이너 | 가중 손실·로짓 절약 필요, TRL 인자 버전 변동 회피 | — |

---

## 11. 최종 체크리스트

**착수 전 (Phase 0)**
- [ ] 복원 지점·백업 완료
- [ ] 디스크 여유 ≥57GB 확보
- [ ] AMD 드라이버 ≥26.1.1
- [ ] 전원·업데이트·쿨링 설정
- [ ] 배포 방식 확정(§3.3)
- [ ] 정답셋 clone·기준 커밋 확인
- [ ] 클라우드 폴백 준비

**환경·검증 (Phase 1~2)**
- [ ] G1a: GPU 인식, 행렬곱·SDPA 정상
- [ ] G1b: bitsandbytes 4-bit 동작
- [ ] `requirements.lock` 기록
- [ ] 0.6B → 4B → 8B 벤치마크 수치 기록(seq 2048/2560/3072, 임베딩 CPU 여부)
- [ ] `[compute_dtype]` 로그에서 fp16 강제 확인
- [ ] G2 Go/No-Go 결정과 근거 문서화

**학습·평가 (Phase 3~5)**
- [ ] `build_report.json` 검토(제외·절단 사유, 커밋), test 미열람
- [ ] 학습 중 디스크 여유 ≥8GB 유지
- [ ] 기본 모델 제로샷 p_weak 기준선(검증 fold)
- [ ] 체크포인트 p_weak AUC/F1 비교 → 선택(또는 하이브리드 결정)
- [ ] test 1회 채점

**배포·마무리 (Phase 6~7)**
- [ ] 어댑터 GGUF 변환·서빙 확인(PEFT 대비 출력 일치)
- [ ] 재현 패키지(락 파일·설정·README·모델 카드) 완비
- [ ] 최종 산출물 외부 보관

---

## 12. 참고 자료 (검색으로 확인한 출처)

- RCOm — ROCm PyTorch on Windows for gfx103x (nightly 환경, RX 6600M 포함 표기, 드라이버 26.1.1, 휠 인덱스): https://github.com/ssubedir/RCOm-windows-gfx1030
- AMD ROCm, Windows PyTorch 지원 매트릭스(6.4.4): https://rocm.docs.amd.com/projects/radeon-ryzen/en/docs-6.4.4/docs/compatibility/compatibilityrad/windows/windows_compatibility.html
- AMD × Unsloth, *Train & run models on AMD GPUs with Unsloth*(RDNA2는 gfx1030·Linux 한정): https://www.amd.com/en/developer/resources/technical-articles/2026/train-and-run-models-on-amd-gpus-with-unsloth.html
- bitsandbytes 0.50.0 릴리스 노트(ROCm stable, Windows ROCm 휠 7.2/7.14): https://github.com/TimDettmers/bitsandbytes/releases/tag/0.50.0
- bitsandbytes PR #1846 / #1915 (Windows ROCm 빌드·휠 워크플로): https://github.com/bitsandbytes-foundation/bitsandbytes/pull/1846 , https://github.com/bitsandbytes-foundation/bitsandbytes/pull/1915/files
- ROCm 7 on Windows: Triton/FlashAttention/bitsandbytes 가이드(gfx110x 대상, 소스 빌드 옵션 참고): https://github.com/guinmoon/rocm7-triton-flash-attention-sage-attention-bnb
- TheRock (nightly ROCm/PyTorch 빌드 플랫폼): https://github.com/ROCm/TheRock
- lemonade-sdk/llamacpp-rocm (gfx103X Windows 빌드 제공): https://github.com/lemonade-sdk/llamacpp-rocm
- Hugging Face `unsloth/Qwen3-8B-Base-bnb-4bit`, `unsloth/Qwen3-8B-unsloth-bnb-4bit`(모델 트리/사용 사례): https://huggingface.co/unsloth/Qwen3-8B-Base-bnb-4bit
- llama.cpp `convert_lora_to_gguf.py` (config만 필요, `--base-model-id`): https://sources.debian.org/data/main/l/llama.cpp/5882%2Bdfsg-4/convert_lora_to_gguf.py
- Qwen3 블로그(0.6B~32B 밀집 모델, Apache 2.0): https://qwenlm.github.io/blog/qwen3/
- **opis-gold-benchmarks**(학습 정답셋, 분할·합의 규칙, Gemma 4/EXAONE 실험 로그): https://github.com/worldinyj/opis-gold-benchmarks — `gold/qlora/results_gemma4-e4b-it-qat4bit_mlx_m2-24gb.md`, `docs/experiment_log.md`

---

## 부록 A. 불확실성 및 한계 고지

1. **이 장비(RX 6600M, gfx1032)에서 Windows ROCm nightly PyTorch와 bitsandbytes 4-bit가 동작한다는 직접 근거는 찾지 못했습니다.** RCOm은 RX 6600M을 지원 목록에 두지만 테스트 완료 기기는 RX 6800이며, bitsandbytes의 검증 목록에는 gfx103x가 없습니다. 본 계획은 이 불확실성을 G1a/G1b 게이트와 폴백 트리로 관리합니다.
2. VRAM·처리량·디스크 수치는 **계산 기반 추정치**이며 Phase 2·실제 설치 후 측정값이 우선합니다.
3. nightly 인덱스 경로·버전·명령어는 자주 바뀝니다. 실행 시점의 공식 문서(TheRock `RELEASES.md`, bitsandbytes 문서, llama.cpp README)로 교차 확인하세요.
4. 소스 빌드 명령(§Phase 1-4)은 인접 아키텍처(gfx110x) 가이드를 바탕으로 한 **참고 절차**이며 검증되지 않았습니다.
5. TDR 레지스트리 변경은 시스템 설정 변경이므로 복원 지점 생성 후 적용하세요.
6. "Qwen 7.8B"는 공식 명칭이 불명확하여 Qwen3-8B로 가정했습니다. EXAONE-Deep-7.8B는 별도 작업 라인으로 확인되었습니다(§3.2).
7. `scripts/`의 학습·벤치·채점 코드는 이 장비에 torch가 없는 상태에서 작성되어 **GPU 실행으로 검증되지 않았습니다.** 토크나이저·렌더링·데이터 빌드·지표 계산은 실제 정답셋으로 검증했습니다(Phase 3-3, `tests/`).
8. 정답셋 라벨은 전문가 승인 전(`approved:false`)이며, KINS 공식 조사결과나 한수원 공식 평가가 아닙니다.

## 부록 B. 변경 이력

| 버전 | 변경 내용 |
|---|---|
| v1.0 | 최초 작성(트랙 A Ubuntu 외장 SSD를 1순위로 설계) |
| v1.1 | 4-bit 사전 양자화 베이스 반영(디스크·RAM 예산, 어댑터 GGUF 변환 경로) |
| v2.0 | **Windows 네이티브를 주 경로로 전면 개편**: 소프트웨어 스택(nightly gfx103X, bitsandbytes 휠/소스 빌드), 폴백 트리, 디스크 57GB 기준 재산정 및 확보 방법, Windows 안정화(TDR·전원·업데이트), paged 옵티마이저 제외, 벤치마크 스크립트 추가, 리스크 R13~R16 추가 |
| v2.1 | 검토 반영: 사전 양자화본 compute dtype 함정, 처리량 재산정, 체크포인트 간격, 손실 마스킹, 스크립트를 `scripts/`로 분리 |
| **v3.0** | **`opis-gold-benchmarks` T-A 정답셋 반영**: 과제·데이터·분할 확정(§3.4), seq 3,072 + completion 위치만 로짓, 8B 임베딩 CPU 이동, 4B-Instruct-2507 후보, 판정 토큰 가중 학습·p_weak 평가(Phase 2~5 재작성), 전문가 라벨 반영 절차, 리스크 R17~R22, 결정 D11~D16 |
