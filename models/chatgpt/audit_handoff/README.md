# ChatGPT 38건 S5b 감사 전달 및 반환 안내

**독립 감사 대기 · approved=false · can_ship=false**

이 폴더는 ROOT-001~ROOT-038의 ChatGPT 분석을 다른 모델이 블라인드 감사하도록 만든 전달용 스냅샷이다. 38건, 총 1,374개 속성을 포함한다. 정본은 프로젝트의 `prompts/S5b_audit.md`, `schemas/s5_verify.schema.json`과 사건별 `s5b_blind_input.json`이며, 이 패키지의 요청·스키마는 그 정본에서 가져왔다.

## 1. 전달 방법

1. 감사 모델로 Claude 또는 Gemini 중 하나를 선택한다. 같은 사건을 두 모델 모두에게 감사받을 필요는 없다.
2. **해당 사건의 기존 독립 분석 대화와 분리된 새 대화**를 연다. 사건마다 새 대화를 사용하는 방식을 권장한다.
3. [공통 요청문](REQUEST.md)을 붙여 넣고, 아래 목록에서 사건별 `requests/ROOT-XXX.s5b_request.md` **한 파일**을 첨부한다. 이 파일에는 지침·스키마·입력이 모두 있다. 같은 사건의 입력 JSON을 중복 첨부할 필요는 없다.
4. ROOT-001부터 순서대로 진행한다. 38건을 한 응답에 합치지 않고 **사건별 결과 JSON 한 파일**씩 받는다. 요청 파일이 길면 다른 사건과 합치지 않는다. 응답이 중단되었다면 나머지 항목을 받은 뒤 한 사건의 유효한 JSON으로 완성한다.
5. 이 폴더 전체 또는 ZIP은 파일 전달에 사용할 수 있지만, 감사 모델에는 공통 안내와 선택한 사건 요청 파일만 읽도록 한다. 운영상 검증용 manifest와 반환 결과 등은 감사 근거가 아니다.

**블라인드 범위:** 속성 정의, 원래 판정, 인용·반대 인용 및 해당 S0 문단 문맥은 제공한다. 저자의 `reason`, `cause_ids`, S1/S2 분석, S3a 해설, 1~6절 보고서·추적 보고서, 다른 모델의 판정은 전달하지 않는다. 이 자료들을 별도로 추가하면 블라인드 조건이 달라진다.

**감사 범위:** 기존 S5b 선택 규칙에 따라 `weak`, `insufficient`, 신뢰도 `low`인 `not_weak`가 대상이다. 38건 모두를 다루지만 사건마다 40속성 전체를 감사하는 것은 아니다. 대상에서 빠진 속성을 감사 완료로 해석하지 않는다. 전체 1,520개 판정 중 1,374개가 이 패키지의 감사 대상이다.

## 2. 결과 파일 형식

- 사건별 파일명: `ROOT-001.s5b_audit.json`부터 `ROOT-038.s5b_audit.json`까지.
- 파일 내용: [반환 스키마](output_schema.json)에 맞는 JSON 객체 하나. 최상위에는 `auditor_mode`, `items`만 둔다. 스키마는 정본의 `s5b_blind_audit` 부분을 추출한 것이다.
- 사건은 **파일명**으로 식별한다. JSON에 `case_id`, `approved`, `can_ship` 등을 임의로 추가하지 않는다.
- `items`는 해당 입력의 속성 코드와 순서가 같아야 하며 누락·중복이 없어야 한다. `original_decision`은 입력 `decision`과 같아야 한다.
- `auditor_mode`에는 실제 모델명과 독립 블라인드 감사임을 기록한다. 같은 모델의 기존 사건 분석 결과를 이어 쓰지 않는다.
- `route=pass`: 제공 근거 범위에서 판정을 유지. `retry_s3b`: 근거·판정 재작성 필요. `s6_queue`: 별도 검토가 필요한 이견.
- 입력의 원래 판정 자체를 바꿔 적지 않는다. 변경 의견은 `suggested_decision`에 쓴다. 사유 없는 감사 결과나 잘린 JSON은 제출하지 않는다.

## 3. 결과를 돌려주는 방법

1. 받은 결과를 이 폴더의 `results/`에 위 파일명으로 넣는다. 요청문이나 입력 파일 위에 저장하지 않는다.
2. **일부 사건만 먼저 반환해도 된다.** 결과 파일들을 이 대화에 첨부하거나 결과가 저장된 폴더 경로를 알려준다. 여러 건이면 결과 JSON만 모은 ZIP을 첨부해도 된다.
3. 전달 메시지는 다음처럼 적는다: “ChatGPT S5b 감사 결과 ROOT-001~ROOT-005를 반환합니다. 누락·형식·입력 일치를 검증하고 재판정이 필요한 항목을 정리해주세요. 승인 상태는 false로 유지해주세요.” 실제 반환 범위에 맞춰 사건 번호를 바꾼다.
4. Claude와 Gemini 양쪽 결과를 같은 사건에 받았다면 **덮어쓰지 말고** `results/claude/`, `results/gemini/`처럼 나누어 보내고 구분을 알린다.
5. 반환 후에는 파일 형식, 속성 수·순서·중복, 원래 판정 일치, 감사 모델 기록, 입력 스냅샷 일치를 확인한 뒤 정본 사건 폴더의 `s5b_audit.json`에 반영한다. 원저자의 재판정과 감사 결과를 구분해 기록하며 이견을 자동으로 합의 처리하지 않는다. 이 패키지를 만든 것만으로 감사 완료 처리는 하지 않는다.

## 4. 선택 사항: 반환 파일을 미리 확인하기

결과를 보내기 전에 아래 명령으로 확인할 수 있다. Python 3 표준 기능만 사용한다. 이 도구는 읽기 전용이며 결과를 정본에 반영하거나 판정·승인 상태를 바꾸지 않는다.

```sh
python3 validate_returns.py
```

일부만 반환하면 받은 파일의 오류와 아직 없는 사건을 구분해 표시한다. 38건 모두가 필요한 경우:

```sh
python3 validate_returns.py --require-all
```

서로 다른 감사 모델의 결과를 나누어 받았을 때는 폴더를 따로 지정한다:

```sh
python3 validate_returns.py --results-dir results/claude
```

이 검사는 구조·입력 일치만 확인한다. 감사 모델이 실제로 독립 대화에서 작업했는지와 감사 판단의 타당성은 자동으로 보증하지 않는다. 결과가 전부 `pass`여도 **전문가 승인·배포 상태는 false**로 유지한다.

## 5. 사건별 요청 파일과 반환 파일

| 사건 | 감사 속성 수 | 전달할 요청 파일 | 반환 파일명 |
|---|---:|---|---|
| ROOT-001 | 29 | [요청 파일](requests/ROOT-001.s5b_request.md) | `ROOT-001.s5b_audit.json` |
| ROOT-002 | 27 | [요청 파일](requests/ROOT-002.s5b_request.md) | `ROOT-002.s5b_audit.json` |
| ROOT-003 | 31 | [요청 파일](requests/ROOT-003.s5b_request.md) | `ROOT-003.s5b_audit.json` |
| ROOT-004 | 33 | [요청 파일](requests/ROOT-004.s5b_request.md) | `ROOT-004.s5b_audit.json` |
| ROOT-005 | 26 | [요청 파일](requests/ROOT-005.s5b_request.md) | `ROOT-005.s5b_audit.json` |
| ROOT-006 | 30 | [요청 파일](requests/ROOT-006.s5b_request.md) | `ROOT-006.s5b_audit.json` |
| ROOT-007 | 25 | [요청 파일](requests/ROOT-007.s5b_request.md) | `ROOT-007.s5b_audit.json` |
| ROOT-008 | 29 | [요청 파일](requests/ROOT-008.s5b_request.md) | `ROOT-008.s5b_audit.json` |
| ROOT-009 | 27 | [요청 파일](requests/ROOT-009.s5b_request.md) | `ROOT-009.s5b_audit.json` |
| ROOT-010 | 38 | [요청 파일](requests/ROOT-010.s5b_request.md) | `ROOT-010.s5b_audit.json` |
| ROOT-011 | 37 | [요청 파일](requests/ROOT-011.s5b_request.md) | `ROOT-011.s5b_audit.json` |
| ROOT-012 | 36 | [요청 파일](requests/ROOT-012.s5b_request.md) | `ROOT-012.s5b_audit.json` |
| ROOT-013 | 40 | [요청 파일](requests/ROOT-013.s5b_request.md) | `ROOT-013.s5b_audit.json` |
| ROOT-014 | 37 | [요청 파일](requests/ROOT-014.s5b_request.md) | `ROOT-014.s5b_audit.json` |
| ROOT-015 | 36 | [요청 파일](requests/ROOT-015.s5b_request.md) | `ROOT-015.s5b_audit.json` |
| ROOT-016 | 39 | [요청 파일](requests/ROOT-016.s5b_request.md) | `ROOT-016.s5b_audit.json` |
| ROOT-017 | 39 | [요청 파일](requests/ROOT-017.s5b_request.md) | `ROOT-017.s5b_audit.json` |
| ROOT-018 | 40 | [요청 파일](requests/ROOT-018.s5b_request.md) | `ROOT-018.s5b_audit.json` |
| ROOT-019 | 38 | [요청 파일](requests/ROOT-019.s5b_request.md) | `ROOT-019.s5b_audit.json` |
| ROOT-020 | 38 | [요청 파일](requests/ROOT-020.s5b_request.md) | `ROOT-020.s5b_audit.json` |
| ROOT-021 | 38 | [요청 파일](requests/ROOT-021.s5b_request.md) | `ROOT-021.s5b_audit.json` |
| ROOT-022 | 38 | [요청 파일](requests/ROOT-022.s5b_request.md) | `ROOT-022.s5b_audit.json` |
| ROOT-023 | 39 | [요청 파일](requests/ROOT-023.s5b_request.md) | `ROOT-023.s5b_audit.json` |
| ROOT-024 | 39 | [요청 파일](requests/ROOT-024.s5b_request.md) | `ROOT-024.s5b_audit.json` |
| ROOT-025 | 39 | [요청 파일](requests/ROOT-025.s5b_request.md) | `ROOT-025.s5b_audit.json` |
| ROOT-026 | 38 | [요청 파일](requests/ROOT-026.s5b_request.md) | `ROOT-026.s5b_audit.json` |
| ROOT-027 | 39 | [요청 파일](requests/ROOT-027.s5b_request.md) | `ROOT-027.s5b_audit.json` |
| ROOT-028 | 39 | [요청 파일](requests/ROOT-028.s5b_request.md) | `ROOT-028.s5b_audit.json` |
| ROOT-029 | 40 | [요청 파일](requests/ROOT-029.s5b_request.md) | `ROOT-029.s5b_audit.json` |
| ROOT-030 | 39 | [요청 파일](requests/ROOT-030.s5b_request.md) | `ROOT-030.s5b_audit.json` |
| ROOT-031 | 37 | [요청 파일](requests/ROOT-031.s5b_request.md) | `ROOT-031.s5b_audit.json` |
| ROOT-032 | 37 | [요청 파일](requests/ROOT-032.s5b_request.md) | `ROOT-032.s5b_audit.json` |
| ROOT-033 | 38 | [요청 파일](requests/ROOT-033.s5b_request.md) | `ROOT-033.s5b_audit.json` |
| ROOT-034 | 39 | [요청 파일](requests/ROOT-034.s5b_request.md) | `ROOT-034.s5b_audit.json` |
| ROOT-035 | 40 | [요청 파일](requests/ROOT-035.s5b_request.md) | `ROOT-035.s5b_audit.json` |
| ROOT-036 | 40 | [요청 파일](requests/ROOT-036.s5b_request.md) | `ROOT-036.s5b_audit.json` |
| ROOT-037 | 40 | [요청 파일](requests/ROOT-037.s5b_request.md) | `ROOT-037.s5b_audit.json` |
| ROOT-038 | 40 | [요청 파일](requests/ROOT-038.s5b_request.md) | `ROOT-038.s5b_audit.json` |

`inputs/`는 같은 내용의 블라인드 입력 JSON만 필요한 도구 실행용이다. `manifest.json`에는 사건별 파일 연결과 SHA-256을 기록했다. 원본 PDF와 다른 모델의 결과는 이 패키지에 포함하지 않았다.
