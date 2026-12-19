# analysis_lofo — 3 fold OOF 엄격 LOFO 임계 전이 · 확률 보정 · 빈도사전 결합 (R29, 2026-12-19)

- `run_lofo_calibration.py`: 분석 스크립트(모델 실행 없음, numpy·scipy). 박스 기본 경로 사용. 다른 위치에서는 `REPO=<저장소 루트> SCORES=<fp32 점수 폴더> OUT=<출력 폴더>` 로 지정.
- `lofo_calibration_results.json`: 전체 수치(기준선, LOFO 임계, 보정, 결합 C=0.1/1/10, 부트스트랩 CI, 3 fold 전체 적합 파라미터).
- `lofo_calibration_summary.md`: 한국어 요약(`make_summary.py` 로 JSON 에서 생성).
- `lofo_decisions.npz`: 후보별 LOFO 판정 배열(부트스트랩 재현용).

결과 기록: `gold/qlora/results_gemma4-e4b-it-qat4bit_mlx_m2-24gb.md` 의 R29.
