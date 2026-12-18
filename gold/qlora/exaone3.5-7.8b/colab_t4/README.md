# exaone-qlora (Colab T4)

EXAONE-3.5-7.8B-Instruct 4-bit QLoRA로 **KHNP 원자력안전문화 40속성 취약 판정(T-A)** 을 학습합니다.
코드는 Qwen3-8B 실험([`../../qwen3-8b/colab_t4/`](../../qwen3-8b/colab_t4/))의 스크립트를 EXAONE에 맞게 고친 것이고, 정답셋 커밋·분할·레시피·채점이 같아 수치를 나란히 비교할 수 있습니다.

- 계획: [docs/EXAONE_QLoRA_작업계획서.md](docs/EXAONE_QLoRA_작업계획서.md)
- 진행 기록: [docs/진행현황_및_결과기록.md](docs/진행현황_및_결과기록.md)
- Word판: 두 문서 모두 같은 이름의 `.docx`가 있습니다. md가 원본이며 고친 뒤 `cd docs && npm install && node build_docx.js`로 다시 만듭니다(docx는 손으로 고치지 않음).

## Qwen판에서 바꾼 것

| 항목 | 내용 |
|---|---|
| `scripts/common.py` | 종료 토큰 `[|endofturn|]`, `trust_remote_code` + 리비전 고정(553ea250), `patch_exaone_classes()`(임베딩 `wte` 보정), LoRA 대상 `DEFAULT_TARGETS`(EXAONE 이름), ROCm 우회 제거 |
| `scripts/prequantize.py` (신규) | 허브 fp32 원본(31GB) → NF4 사본을 Drive에 1회 저장 |
| `scripts/build_bm25only.py` (신규) | 운영 조건(BM25만 발췌) valid 생성. Qwen에서는 저장소에 없던 단계 |
| `colab/make_notebook.py` | Drive `02_Dev/sLLM/exaone-qlora`, transformers 5.1.0, 운영 조건 채점 포함, test는 CHOSEN 지정 시에만 |
| `colab/exaone_qlora_colab.ipynb` | 위 생성기로 만든 노트북 v2(첫 완주 뒤 개정). Drive의 노트북과 같은 파일 |
| `colab/make_bundle.py` (신규) | Drive 업로드 폴더 + 해시 목록 생성 |
| `tests/tiny_model_check.py` (신규) | 소형 무작위 EXAONE으로 학습·채점 경로 CPU 검사 |
| 삭제 | `predict.py`, 로컬 큐·웹 앱 서버(이 실험 범위 밖). `webapp/pipeline.py`·`taxonomy.json`은 BM25·조각 빌드에만 사용 |

## 실행 순서

```bash
cd gold/qlora/exaone3.5-7.8b/colab_t4
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python transformers==5.1.0 peft==0.22.0 accelerate==1.16.0 torch jinja2
uv pip uninstall --python .venv/bin/python kernels   # 설치돼 있으면

# 0) 정답셋 고정 커밋 (저장소 루트의 형제 폴더)
git -C ../../../.. worktree add --detach ../opis-gold-1921921a 1921921a
G=../../../../../opis-gold-1921921a

# 1) 데이터 (GPU 불필요)
.venv/bin/python scripts/build_dataset.py --gold-dir $G --max-len 4096 --expected-commit 1921921a3e3401b43cd290db08dff348c8ae975a
.venv/bin/python scripts/build_bm25only.py --input data/valid.jsonl --preprocessed $G/data/preprocessed --out data_bm25/valid_bm25only.jsonl
.venv/bin/python scripts/build_windows.py --input data/valid.jsonl --preprocessed $G/data/preprocessed \
    --out data_windows/valid_windows.jsonl --budget 3000 --tokenizer LGAI-EXAONE/EXAONE-3.5-7.8B-Instruct

# 2) 검사
.venv/bin/python -m unittest discover -s tests
.venv/bin/python tests/tiny_model_check.py "$PWD/scripts"      # TINY CHECK OK

# 3) Drive 번들 → 내 드라이브/02_Dev/sLLM/ 에 exaone-qlora 폴더째 업로드
.venv/bin/python colab/make_bundle.py ../../../../../colab_bundle
```

그다음 Drive에서 `exaone-qlora/exaone_qlora_colab.ipynb`를 Colab으로 열어 T4 GPU로 위에서부터 실행합니다.

### 노트북 v2 (2026-12-18, 첫 완주 뒤 개정)
첫 완주(test AUC 0.976·F1 0.838)에서 겪은 문제를 반영했습니다. 스크립트·데이터는 바뀌지 않았으므로(해시 동일) **Drive에서는 노트북 파일만 바꾸면 됩니다.**
- 공유받은 계정의 바로가기 위치(`내 드라이브/exaone-qlora`)를 자동으로 찾음
- GPU 미연결이면 런타임 유형 변경 안내
- 상태 확인 셀(완료 단계·체크포인트·멈춘 스텝), 처음부터 다시 학습할 때 기존 실행을 이름 바꿔 보관하는 셀(기본 꺼짐)
- 체크포인트 확정 셀을 따로 두어 `CHOSEN`을 한 번만 적음, test 안전장치 문구 정리
- 결과 회수 zip 셀, 실측 시간표, 재현 확인용 참고값, 운영 수칙(원래 셀 덮어쓰지 않기, 계정 전환 절차, 무해한 경고)

## 올리지 않는 것
`data*/`, `runs/`, `.venv/`, 어댑터·4bit 사본(`*.safetensors`). EXAONE 라이선스(1.1-NC)상 가중치·어댑터는 외부 배포 금지입니다.
