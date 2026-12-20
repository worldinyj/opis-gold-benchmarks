# 취약속성 도출 웹 시스템 (v2)

사건조사보고서 PDF를 올리면 모델이 안전문화 40속성의 취약 여부를 판정하고, 사람이 검토해 확정한 결과를 목록과 엑셀로 관리한다. 모델의 판정은 검토용 후보이며, 검토하지 않은 결과는 최종 목록에 들어가지 않는다.

| 문서 | 내용 |
|---|---|
| [docs/운영_안내서.md](docs/운영_안내서.md) | 설치, 실행, 설정, 백업, 장애 대응 |
| [docs/상용화_계획서.md](docs/상용화_계획서.md) | v1 문제점, 개선 항목, 통과 기준 |
| [docs/진행현황_및_결과기록.md](docs/진행현황_및_결과기록.md) | 계획 대비 결과 |

```
opis_web/       앱(gate 관문, app API, jobs 분석 작업, pipeline PDF·근거 검증, prompting 발췌, backends 모델 연결, excel, cli 운영 명령)
static/         화면
profiles/       모델 설정 파일. 모델을 바꾸려면 파일을 추가하고 OPIS_MODELS 에 적는다
model_servers/  Gemma(MLX) 모델 서버와 점수 재현 검사
tests/          자동 검사:  pip install -r requirements-dev.txt && python -m pytest
```

v1은 `../qwen3-8b/colab_t4/webapp`에 그대로 있다.
