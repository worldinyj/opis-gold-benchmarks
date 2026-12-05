# ROOT-019 감사 전달 안내

이 파일 하나에 정본 감사 프롬프트, 출력 스키마, 해당 사건의 블라인드 입력이 모두 포함되어 있습니다.
ChatGPT 이외의 모델을 사용하는 새 대화에서 이 파일 하나만 전달하세요. 해당 사건을 독립 분석했던 기존 대화는 사용하지 마세요.

결과는 아래 출력 스키마의 JSON 객체 하나로 작성하고 파일명을 **ROOT-019.s5b_audit.json**으로 저장해 주세요.
최상위 필드는 `auditor_mode`, `items` 두 개입니다. `case_id`, `model`, `s5a_deterministic` 또는 `s5b_blind_audit` 감싸기를 추가하지 않습니다.
파일명으로 사건을 식별합니다. `auditor_mode`에는 실제 감사 모델명과 독립 블라인드 감사임을 적습니다.
입력 속성 **38개**를 제공 순서대로 빠짐없이 반환하고 `original_decision`은 입력 `decision`을 그대로 복사합니다.
기존 판정의 유지 여부는 `suggested_decision`과 `route`에 기록하세요. 원저자의 사유는 제공되지 않으므로 그 의도를 추정해 사실처럼 쓰지 않습니다.
부분 응답이나 잘린 JSON을 완성 결과로 제출하지 마세요. 결과를 나눠 작성해야 했다면 같은 사건의 항목을 모두 모아 한 JSON으로 완성해 반환하세요.
감사 결과가 모두 pass여도 전문가 승인·배포 상태는 `approved=false`, `can_ship=false`로 유지됩니다. 이 두 상태는 관리 정보이며 반환 스키마 밖의 키로 추가하지 않습니다.

이후 내용은 기존 전달 파일에서 가져온 정본 지침·스키마·블라인드 입력입니다.

# ROOT-019 독립 블라인드 감사 요청

작성 트랙: chatgpt

# S5b 독립 LLM 블라인드 감사 프롬프트

## System
당신은 안전문화 판정을 감사하는 검토자입니다. 판정이 근거 인용문에 의해 뒷받침되는지만 평가합니다. 당신 자신의 의견으로 새 근거를 찾지 않습니다.

평가 기준
- supports: 인용문이 속성 정의와 반대되는 행동·조건을 직접 보여 준다.
- partial: 관련은 있으나 인용문만으로는 취약이라고 단정하기 어렵다.
- unsupported: 인용문이 속성과 무관하거나 일반적 서술이다.
- contradicted: 인용문이 오히려 속성이 지켜졌음을 보여 준다.
- overreach: 인용문이 말하는 범위를 넘어 판정이 더 넓게 주장하면 true.
- outcome_as_cause: 사건의 결과나 사후 조치 문장을 취약의 원인 근거로 삼았으면 true.
suggested_decision은 주어진 인용문만으로 내릴 수 있는 판정입니다.

## 독립 감사 전달 및 반환 규칙
작성 트랙과 다른 모델의 새 대화에서 수행합니다. 이 요청과 제공 인용 문단만 사용하고 기존 사건 판정·원래 사유는 참조하지 않습니다.
이 작업은 S5b 감사이며 S6 중재나 추가 독립 투표가 아닙니다. 전문가 승인 전 approved=false, can_ship=false 상태를 유지합니다.

첨부 출력 스키마에 맞는 JSON 객체 하나만 반환합니다. 이 스키마는 `schemas/s5_verify.schema.json`의 `s5b_blind_audit` 부분이며 S5a 코드 검증 결과를 새로 작성하지 않습니다.
`auditor_mode`에는 실제 감사 모델명과 독립 감사임을 기록합니다. 모든 입력 속성을 한 번씩 같은 순서로 포함하고 `original_decision`을 그대로 복사합니다.
반대 인용도 문단 전체 문맥에서 검토합니다. 인용이 비어 있으면 원문 전체를 확인한 것처럼 말하지 말고 감사 범위의 한계를 `audit_note`에 적습니다. `unsupported`는 근거 없는 weak와 자동으로 같은 뜻이 아니며, 기존 insufficient의 유지 여부를 별도로 판단합니다.

- `route=pass`: 입력 판정이 제공 근거 범위에서 유지됨.
- `route=retry_s3b`: 근거·판정 재작성 필요.
- `route=s6_queue`: 독립 감사만으로 해소하지 못한 이견.

## 출력 스키마 (정본 s5_verify.schema.json에서 생성)

```json
{
  "type": "object",
  "required": [
    "auditor_mode",
    "items"
  ],
  "additionalProperties": false,
  "properties": {
    "auditor_mode": {
      "type": "string"
    },
    "items": {
      "type": "array",
      "items": {
        "type": "object",
        "required": [
          "attribute",
          "original_decision",
          "support_level",
          "overreach",
          "outcome_as_cause",
          "suggested_decision",
          "route",
          "audit_note"
        ],
        "additionalProperties": false,
        "properties": {
          "attribute": {
            "type": "string"
          },
          "original_decision": {
            "type": "string",
            "enum": [
              "weak",
              "not_weak",
              "insufficient"
            ]
          },
          "support_level": {
            "type": "string",
            "enum": [
              "supports",
              "partial",
              "unsupported",
              "contradicted"
            ]
          },
          "overreach": {
            "type": "boolean"
          },
          "outcome_as_cause": {
            "type": "boolean"
          },
          "suggested_decision": {
            "type": "string",
            "enum": [
              "weak",
              "not_weak",
              "insufficient"
            ]
          },
          "route": {
            "type": "string",
            "enum": [
              "pass",
              "s6_queue",
              "retry_s3b"
            ]
          },
          "audit_note": {
            "type": "string",
            "minLength": 5
          }
        }
      }
    }
  }
}
```

## 블라인드 입력

```json
{
  "case_id": "ROOT-019",
  "model": "chatgpt",
  "blind_policy": "original reason and cause_ids intentionally stripped",
  "item_count": 38,
  "items": [
    {
      "attribute": "PA1",
      "attribute_name": "규정",
      "attribute_definition": "모든 종사자는 원자력안전 규정 및 절차의 중요성을 인식하고 준수한다.",
      "principle": "PA",
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "PA2",
      "attribute_name": "업무 책임의식",
      "attribute_definition": "모든 종사자는 원자력안전을 위한 본인의 업무에 대해 책임을 이해하고 실천한다.",
      "principle": "PA",
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "PA3",
      "attribute_name": "팀워크",
      "attribute_definition": "모든 종사자는 원자력안전이 유지될 수 있도록 본인의 업무에 대해 조직 안팎으로 소통하고 협력한다.",
      "principle": "PA",
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "QA1",
      "attribute_name": "원자력의 특수성",
      "attribute_definition": "모든 종사자는 복잡한 원자력기술이 예상치 못한 사건을 발생시킬 수 있음을 인식한다.",
      "principle": "QA",
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "QA2",
      "attribute_name": "불확실성 확인",
      "attribute_definition": "모든 종사자는 불확실할 경우 작업을 중단하고 작업 재개 전 리스크를 평가하고 관리한다.",
      "principle": "QA",
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "QA3",
      "attribute_name": "가정상황 확인",
      "attribute_definition": "모든 종사자는 어떤 사안이 정확하지 않다고 판단될 경우 의문을 제기하고 반대의견을 제시한다.",
      "principle": "QA",
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-019-p005-06",
          "header": "[ROOT-019-p005-06] (PDF 5쪽 · 인쇄 4쪽 · §사건요약)",
          "quote": "및 기기 개체시험) 작업 전 SUT #1과 고압차단기반 사이를 전기적으로 분리\n하였기 때문에 LOV 발생 가능성은 없다고 판단하여 1단계 작업을 LOV 유발\n방지를 위한 중점관리대상으로 분류하지 않았다.\n※ 1단계 개체시험은 차단기 설치 후 설치 적절성을 확인하는 회로시험 등으로 구성됨.\n나머지 2~4단계 시험은 각각 보호계전기 개체시험, 차단기반 준공시험, 종합 시운전\n시험으로, 이는 LOV 유발 작업으로 분류되어 있음\n- 개체시험 작업전회의(한수원 주관) 시 보호계전기 작동 가능성 및 LOV 유발 관련",
          "paragraph_text": "및 기기 개체시험) 작업 전 SUT #1과 고압차단기반 사이를 전기적으로 분리\n하였기 때문에 LOV 발생 가능성은 없다고 판단하여 1단계 작업을 LOV 유발\n방지를 위한 중점관리대상으로 분류하지 않았다.\n※ 1단계 개체시험은 차단기 설치 후 설치 적절성을 확인하는 회로시험 등으로 구성됨.\n나머지 2~4단계 시험은 각각 보호계전기 개체시험, 차단기반 준공시험, 종합 시운전\n시험으로, 이는 LOV 유발 작업으로 분류되어 있음\n- 개체시험 작업전회의(한수원 주관) 시 보호계전기 작동 가능성 및 LOV 유발 관련"
        },
        {
          "para_id": "ROOT-019-p005-08",
          "header": "[ROOT-019-p005-08] (PDF 5쪽 · 인쇄 4쪽 · §사건요약)",
          "quote": "※ SUT 인입차단기반에는 보호계전기가 있으므로 SUT와 인입차단기가 전기적으로 분리\n되었어도 SUT가 가압된 상태에서 보호용 변류기 단자대에 설정치 이상의 전류인가시\n스위치야드 차단기가 개방되는 것으로 확인되었음",
          "paragraph_text": "※ SUT 인입차단기반에는 보호계전기가 있으므로 SUT와 인입차단기가 전기적으로 분리\n되었어도 SUT가 가압된 상태에서 보호용 변류기 단자대에 설정치 이상의 전류인가시\n스위치야드 차단기가 개방되는 것으로 확인되었음"
        },
        {
          "para_id": "ROOT-019-p006-03",
          "header": "[ROOT-019-p006-03] (PDF 6쪽 · 인쇄 5쪽 · §사건요약)",
          "quote": "개체시험에 대한 선행호기와 한빛 2호기 간의 상이한 작업조건(고리 4호기는\nSUT #1 비가압 상태에서 해당 작업을 수행)이 SUT #1 보호계전기 작동에 미치는",
          "paragraph_text": "개체시험에 대한 선행호기와 한빛 2호기 간의 상이한 작업조건(고리 4호기는\nSUT #1 비가압 상태에서 해당 작업을 수행)이 SUT #1 보호계전기 작동에 미치는"
        },
        {
          "para_id": "ROOT-019-p006-04",
          "header": "[ROOT-019-p006-04] (PDF 6쪽 · 인쇄 5쪽 · §사건요약)",
          "quote": "영향에 대한 사전검토가 미흡했던 것으로 확인되었다.\n※ 선행호기 1단계 개체시험은 LOV 유발 작업으로 분류되어 SUT 비가압 상태에서 SUT\n보호계전기의 결선 변환(∆→Y) 작업이 함께 진행되어 계전기 작동 가능성은 없었으나,\n한빛 2호기는 SUT가 가압된 상태였으므로 보호용 변류기 단자대에 부적절한 전류\n인가시 보호계전기는 작동할 수 있는 상황이었음",
          "paragraph_text": "영향에 대한 사전검토가 미흡했던 것으로 확인되었다.\n※ 선행호기 1단계 개체시험은 LOV 유발 작업으로 분류되어 SUT 비가압 상태에서 SUT\n보호계전기의 결선 변환(∆→Y) 작업이 함께 진행되어 계전기 작동 가능성은 없었으나,\n한빛 2호기는 SUT가 가압된 상태였으므로 보호용 변류기 단자대에 부적절한 전류\n인가시 보호계전기는 작동할 수 있는 상황이었음"
        }
      ],
      "counter_evidence": []
    },
    {
      "attribute": "QA4",
      "attribute_name": "자만 방지",
      "attribute_definition": "모든 종사자는 발생 가능한 실수, 잠재적인 문제 및 리스크를 인지하고 대비한다.",
      "principle": "QA",
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "CO1",
      "attribute_name": "업무 소통",
      "attribute_definition": "모든 종사자는 모든 업무 활동에서 원자력안전을 염두에 두고 소통한다.",
      "principle": "CO",
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-019-p005-07",
          "header": "[ROOT-019-p005-07] (PDF 5쪽 · 인쇄 4쪽 · §사건요약)",
          "quote": "주의사항은 없었으며, 대형펌프 차단기반(NA-S02-7~4)부터 SUT/UAT 인입차단기반\n(NA-S02-3, 1) 순으로 개체시험이 진행되었다.",
          "paragraph_text": "주의사항은 없었으며, 대형펌프 차단기반(NA-S02-7~4)부터 SUT/UAT 인입차단기반\n(NA-S02-3, 1) 순으로 개체시험이 진행되었다."
        },
        {
          "para_id": "ROOT-019-p007-03",
          "header": "[ROOT-019-p007-03] (PDF 7쪽 · 인쇄 6쪽 · §사건요약)",
          "quote": "대한 원전운영자의 주의사항 전달없이 시험원은 대형펌프 고압차단기반과 SUT\n인입차단기반과의 단자대 차이점에 대해 적절한 주의를 기울이지 않았고, 시험\n감독자는 중복된 타 업무수행으로 감독업무를 할 수 없었던 데 있다.\n- 관리/조직 요인에 대한 기여 요소는 고압차단기반 개체시험시 작업환경이 보호",
          "paragraph_text": "대한 원전운영자의 주의사항 전달없이 시험원은 대형펌프 고압차단기반과 SUT\n인입차단기반과의 단자대 차이점에 대해 적절한 주의를 기울이지 않았고, 시험\n감독자는 중복된 타 업무수행으로 감독업무를 할 수 없었던 데 있다.\n- 관리/조직 요인에 대한 기여 요소는 고압차단기반 개체시험시 작업환경이 보호"
        }
      ],
      "counter_evidence": []
    },
    {
      "attribute": "CO2",
      "attribute_name": "의사결정 근거",
      "attribute_definition": "리더는 운영 및 조직의 의사결정 근거에 대해 시의 적절하게 소통한다.",
      "principle": "CO",
      "decision": "insufficient",
      "basis": "not_covered",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "CO3",
      "attribute_name": "투명한 정보 공유",
      "attribute_definition": "모든 종사자는 수직•수평 관계에 있는 직원 및 조직과 투명하고 솔직하게 정보를 공유하고 소통한다.",
      "principle": "CO",
      "decision": "insufficient",
      "basis": "not_covered",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "CO4",
      "attribute_name": "방침",
      "attribute_definition": "리더는 원자력안전 최우선 방침을 수시로 전파하고 강조한다.",
      "principle": "CO",
      "decision": "insufficient",
      "basis": "not_covered",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "LA1",
      "attribute_name": "자원",
      "attribute_definition": "리더는 인력, 설비 및 예산 등의 자원이 원자력안전을 위해 이용 가능하도록 지원한다.",
      "principle": "LA",
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-019-p007-03",
          "header": "[ROOT-019-p007-03] (PDF 7쪽 · 인쇄 6쪽 · §사건요약)",
          "quote": "대한 원전운영자의 주의사항 전달없이 시험원은 대형펌프 고압차단기반과 SUT\n인입차단기반과의 단자대 차이점에 대해 적절한 주의를 기울이지 않았고, 시험\n감독자는 중복된 타 업무수행으로 감독업무를 할 수 없었던 데 있다.\n- 관리/조직 요인에 대한 기여 요소는 고압차단기반 개체시험시 작업환경이 보호",
          "paragraph_text": "대한 원전운영자의 주의사항 전달없이 시험원은 대형펌프 고압차단기반과 SUT\n인입차단기반과의 단자대 차이점에 대해 적절한 주의를 기울이지 않았고, 시험\n감독자는 중복된 타 업무수행으로 감독업무를 할 수 없었던 데 있다.\n- 관리/조직 요인에 대한 기여 요소는 고압차단기반 개체시험시 작업환경이 보호"
        }
      ],
      "counter_evidence": []
    },
    {
      "attribute": "LA2",
      "attribute_name": "현장 순시",
      "attribute_definition": "리더는 자주 현장을 방문하여 관찰, 코칭하고 규정과 방침을 준수하도록 강조한다.",
      "principle": "LA",
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "LA3",
      "attribute_name": "인센티브, 보상 및 징벌",
      "attribute_definition": "리더는 보상과 징벌이 원자력안전 정책에 부합되도록 하며 원자력안전을 최우선시 하는 행위와 성과를 강조한다.",
      "principle": "LA",
      "decision": "insufficient",
      "basis": "not_covered",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "LA4",
      "attribute_name": "전략적 안전방침",
      "attribute_definition": "리더는 의사결정 시 원자력안전을 최우선으로 고려한다.",
      "principle": "LA",
      "decision": "insufficient",
      "basis": "not_covered",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "LA5",
      "attribute_name": "변화 관리",
      "attribute_definition": "리더는 원자력안전 최우선 방침이 유지되도록 변화를 체계적으로 평가하고 관리한다.",
      "principle": "LA",
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "LA6",
      "attribute_name": "역할, 책임 및 권한",
      "attribute_definition": "리더는 원자력안전을 보장하기 위하여 역할, 책임 및 권한을 명확히 규정한다.",
      "principle": "LA",
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "LA7",
      "attribute_name": "지속적 진단",
      "attribute_definition": "리더는 다양한 모니터링 기법을 활용하여 원자력 안전을 지속적으로 진단한다.",
      "principle": "LA",
      "decision": "insufficient",
      "basis": "not_covered",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "LA8",
      "attribute_name": "리더의 솔선수범",
      "attribute_definition": "리더는 원자력안전에 대한 본보기가 되도록 행동하고 실천한다.",
      "principle": "LA",
      "decision": "insufficient",
      "basis": "not_covered",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "DM1",
      "attribute_name": "일관적 프로세스",
      "attribute_definition": "모든 종사자는 의사결정 시 일관적이고 체계적인 방법을 사용한다.",
      "principle": "DM",
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-019-p006-03",
          "header": "[ROOT-019-p006-03] (PDF 6쪽 · 인쇄 5쪽 · §사건요약)",
          "quote": "개체시험에 대한 선행호기와 한빛 2호기 간의 상이한 작업조건(고리 4호기는\nSUT #1 비가압 상태에서 해당 작업을 수행)이 SUT #1 보호계전기 작동에 미치는",
          "paragraph_text": "개체시험에 대한 선행호기와 한빛 2호기 간의 상이한 작업조건(고리 4호기는\nSUT #1 비가압 상태에서 해당 작업을 수행)이 SUT #1 보호계전기 작동에 미치는"
        },
        {
          "para_id": "ROOT-019-p006-04",
          "header": "[ROOT-019-p006-04] (PDF 6쪽 · 인쇄 5쪽 · §사건요약)",
          "quote": "영향에 대한 사전검토가 미흡했던 것으로 확인되었다.\n※ 선행호기 1단계 개체시험은 LOV 유발 작업으로 분류되어 SUT 비가압 상태에서 SUT\n보호계전기의 결선 변환(∆→Y) 작업이 함께 진행되어 계전기 작동 가능성은 없었으나,\n한빛 2호기는 SUT가 가압된 상태였으므로 보호용 변류기 단자대에 부적절한 전류\n인가시 보호계전기는 작동할 수 있는 상황이었음",
          "paragraph_text": "영향에 대한 사전검토가 미흡했던 것으로 확인되었다.\n※ 선행호기 1단계 개체시험은 LOV 유발 작업으로 분류되어 SUT 비가압 상태에서 SUT\n보호계전기의 결선 변환(∆→Y) 작업이 함께 진행되어 계전기 작동 가능성은 없었으나,\n한빛 2호기는 SUT가 가압된 상태였으므로 보호용 변류기 단자대에 부적절한 전류\n인가시 보호계전기는 작동할 수 있는 상황이었음"
        },
        {
          "para_id": "ROOT-019-p006-05",
          "header": "[ROOT-019-p006-05] (PDF 6쪽 · 인쇄 5쪽 · §사건요약)",
          "quote": "⇒ 선행호기의 동일한 고압차단기반 개체시험 수행사례와 이번 사안을 비교할 때, 한빛\n2호기의 1단계 개체시험은 LOV 유발 작업으로 분류하여 시험을 수행해야 했음에도",
          "paragraph_text": "⇒ 선행호기의 동일한 고압차단기반 개체시험 수행사례와 이번 사안을 비교할 때, 한빛\n2호기의 1단계 개체시험은 LOV 유발 작업으로 분류하여 시험을 수행해야 했음에도"
        },
        {
          "para_id": "ROOT-019-p006-06",
          "header": "[ROOT-019-p006-06] (PDF 6쪽 · 인쇄 5쪽 · §사건요약)",
          "quote": "이를 일반 작업으로 분류, 수행한 것이 주요 원인으로 평가한다.\n3.1.3\n시험당시 오류 발생 원인",
          "paragraph_text": "이를 일반 작업으로 분류, 수행한 것이 주요 원인으로 평가한다.\n3.1.3\n시험당시 오류 발생 원인"
        }
      ],
      "counter_evidence": []
    },
    {
      "attribute": "DM2",
      "attribute_name": "보수적 성향",
      "attribute_definition": "모든 종사자는 의사결정 시 원자력안전을 고려하여 보수적이고 신중함을 견지한다.",
      "principle": "DM",
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "DM3",
      "attribute_name": "의사결정 책임",
      "attribute_definition": "원자력안전에 대한 의사결정 시 개개인의 책임을 명확히 한다.",
      "principle": "DM",
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "WE1",
      "attribute_name": "분명한 존중",
      "attribute_definition": "모든 종사자는 상호간 존엄과 존중으로 대한다.",
      "principle": "WE",
      "decision": "insufficient",
      "basis": "not_covered",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "WE2",
      "attribute_name": "의견 존중",
      "attribute_definition": "모든 종사자가 원자력안전에 대한 의문을 제기하고 다른 의견을 제안할 수 있도록 격려하고 존중한다.",
      "principle": "WE",
      "decision": "insufficient",
      "basis": "not_covered",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "WE3",
      "attribute_name": "높은 신뢰",
      "attribute_definition": "신뢰가 직원들 상호간 및 조직 전반에 형성되어 있다.",
      "principle": "WE",
      "decision": "insufficient",
      "basis": "not_covered",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "WE4",
      "attribute_name": "갈등 해소",
      "attribute_definition": "공정하고 객관적인 방법을 통해 갈등을 해결한다.",
      "principle": "WE",
      "decision": "insufficient",
      "basis": "not_covered",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "CL1",
      "attribute_name": "운전 경험",
      "attribute_definition": "운전경험은 체계적이고 효과적으로 수집하고 분석하며 그 결과는 시의 적절하게 조치한다.",
      "principle": "CL",
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "CL2",
      "attribute_name": "자체 진단",
      "attribute_definition": "프로그램, 관행 및 성과에 대해 비판적이고 객관적인 평가를 정기적으로 수행한다.",
      "principle": "CL",
      "decision": "insufficient",
      "basis": "not_covered",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "CL3",
      "attribute_name": "벤치마킹",
      "attribute_definition": "지식, 기술 및 안전성능을 지속적으로 향상시키기 위해 벤치마킹한다.",
      "principle": "CL",
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "CL4",
      "attribute_name": "교육 훈련",
      "attribute_definition": "높은 수준의 교육훈련을 통해 전문 인력을 양성하고 엄격한 원자력안전 기준을 강조한다.",
      "principle": "CL",
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "PI1",
      "attribute_name": "문제 파악",
      "attribute_definition": "원자력안전에 대한 문제점 도출이 용이하도록 운영개선프로그램(CAP)을 운영한다.",
      "principle": "PI",
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "PI3",
      "attribute_name": "문제 해결",
      "attribute_definition": "원자력안전에 대한 문제를 중요도에 따라 시의 적절하고 효과적으로 조치한다.",
      "principle": "PI",
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "PI4",
      "attribute_name": "경향 분석",
      "attribute_definition": "운영개선프로그램 등에서 수집한 정보를 종합하여 주기적으로 경향을 분석한다.",
      "principle": "PI",
      "decision": "insufficient",
      "basis": "not_covered",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "RC1",
      "attribute_name": "안전중시 업무환경 정책",
      "attribute_definition": "원자력안전에 관한 우려사항을 제기 할 수 있도록 개인의 권리와 의무를 보장하는 정책을 시행한다.",
      "principle": "RC",
      "decision": "insufficient",
      "basis": "not_covered",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "RC2",
      "attribute_name": "안전건의 프로세스",
      "attribute_definition": "원자력안전에 관한 우려사항을 자유롭게 제기하고 처리할 수 있는 독립적인 프로세스를 운영한다.",
      "principle": "RC",
      "decision": "insufficient",
      "basis": "not_covered",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "WP1",
      "attribute_name": "작업 관리",
      "attribute_definition": "원자력안전을 최우선적으로 고려하여 작업계획을 수립하고 시행하는 프로세스를 운영한다.",
      "principle": "WP",
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-019-p005-06",
          "header": "[ROOT-019-p005-06] (PDF 5쪽 · 인쇄 4쪽 · §사건요약)",
          "quote": "및 기기 개체시험) 작업 전 SUT #1과 고압차단기반 사이를 전기적으로 분리\n하였기 때문에 LOV 발생 가능성은 없다고 판단하여 1단계 작업을 LOV 유발\n방지를 위한 중점관리대상으로 분류하지 않았다.\n※ 1단계 개체시험은 차단기 설치 후 설치 적절성을 확인하는 회로시험 등으로 구성됨.\n나머지 2~4단계 시험은 각각 보호계전기 개체시험, 차단기반 준공시험, 종합 시운전\n시험으로, 이는 LOV 유발 작업으로 분류되어 있음\n- 개체시험 작업전회의(한수원 주관) 시 보호계전기 작동 가능성 및 LOV 유발 관련",
          "paragraph_text": "및 기기 개체시험) 작업 전 SUT #1과 고압차단기반 사이를 전기적으로 분리\n하였기 때문에 LOV 발생 가능성은 없다고 판단하여 1단계 작업을 LOV 유발\n방지를 위한 중점관리대상으로 분류하지 않았다.\n※ 1단계 개체시험은 차단기 설치 후 설치 적절성을 확인하는 회로시험 등으로 구성됨.\n나머지 2~4단계 시험은 각각 보호계전기 개체시험, 차단기반 준공시험, 종합 시운전\n시험으로, 이는 LOV 유발 작업으로 분류되어 있음\n- 개체시험 작업전회의(한수원 주관) 시 보호계전기 작동 가능성 및 LOV 유발 관련"
        },
        {
          "para_id": "ROOT-019-p006-09",
          "header": "[ROOT-019-p006-09] (PDF 6쪽 · 인쇄 5쪽 · §사건요약)",
          "quote": "변류기 단자대에 부적절한 전류인가시 계전기 작동 가능성에 대한 원전운영자의\n사전 작업검토가 미흡하였다. (3.1.2절 참고)\n- 고압차단기반 내부에는 보호용과 계기용 변류기 단자대가 단자대 번호 이외의",
          "paragraph_text": "변류기 단자대에 부적절한 전류인가시 계전기 작동 가능성에 대한 원전운영자의\n사전 작업검토가 미흡하였다. (3.1.2절 참고)\n- 고압차단기반 내부에는 보호용과 계기용 변류기 단자대가 단자대 번호 이외의"
        },
        {
          "para_id": "ROOT-019-p007-04",
          "header": "[ROOT-019-p007-04] (PDF 7쪽 · 인쇄 6쪽 · §사건요약)",
          "quote": "계전기 작동에 미치는 영향과 시험절차서의 시험대상에 대한 구체적 명시여부\n및 각 차단기함 특성을 반영한 시험방식에 대한 원전운영자의 사전 작업검토가\n미흡한 데 있다.\n3.2\n·",
          "paragraph_text": "계전기 작동에 미치는 영향과 시험절차서의 시험대상에 대한 구체적 명시여부\n및 각 차단기함 특성을 반영한 시험방식에 대한 원전운영자의 사전 작업검토가\n미흡한 데 있다.\n3.2\n·"
        }
      ],
      "counter_evidence": []
    },
    {
      "attribute": "WP2",
      "attribute_name": "설계 여유도",
      "attribute_definition": "설계 여유도 내에서 설비를 운영하고 변경 시에는 체계적이고 엄격한 프로세스를 적용한다. 특히, 핵분열물질 방어, 심층 방어 및 안전설비 유지 등에 주의를 기울인다.",
      "principle": "WP",
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "WP3",
      "attribute_name": "문서화",
      "attribute_definition": "문서 작성 및 관리는 완벽하고 정확하며 최신의 상태를 유지한다.",
      "principle": "WP",
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-019-p006-02",
          "header": "[ROOT-019-p006-02] (PDF 6쪽 · 인쇄 5쪽 · §사건요약)",
          "quote": "구분이 명시되지 않았음을 확인하였다.\n- 따라서 동일 절차서 및 동일 시험원이 시험을 수행했음에도 사건이 발생한 것은,",
          "paragraph_text": "구분이 명시되지 않았음을 확인하였다.\n- 따라서 동일 절차서 및 동일 시험원이 시험을 수행했음에도 사건이 발생한 것은,"
        },
        {
          "para_id": "ROOT-019-p006-08",
          "header": "[ROOT-019-p006-08] (PDF 6쪽 · 인쇄 5쪽 · §사건요약)",
          "quote": "없고 고압차단기반 간의 차이점을 반영하지 않고 있으나, 원전운영자는 이를 검토,\n승인하여 사용토록 하였다.\n- 개체시험시 선행호기와 상이한 작업조건의 영향과 SUT 가압 상태에서 보호용",
          "paragraph_text": "없고 고압차단기반 간의 차이점을 반영하지 않고 있으나, 원전운영자는 이를 검토,\n승인하여 사용토록 하였다.\n- 개체시험시 선행호기와 상이한 작업조건의 영향과 SUT 가압 상태에서 보호용"
        },
        {
          "para_id": "ROOT-019-p006-11",
          "header": "[ROOT-019-p006-11] (PDF 6쪽 · 인쇄 5쪽 · §사건요약)",
          "quote": "식으로 시험을 수행하였다.\n※ 당시 개체시험은 모든 단자대를 분리하고 그 중 시험대상인 계기용 변류기 단자대에\n시험전류를 인가하는 순으로 진행되었으며, 절차서에는 대형펌프 차단기반과 인입\n차단기반 구분없이 시험방식이 기술되어 있어 인입차단기반의 보호용 변류기 단자대에\n대한 별도의 주의사항은 없음",
          "paragraph_text": "식으로 시험을 수행하였다.\n※ 당시 개체시험은 모든 단자대를 분리하고 그 중 시험대상인 계기용 변류기 단자대에\n시험전류를 인가하는 순으로 진행되었으며, 절차서에는 대형펌프 차단기반과 인입\n차단기반 구분없이 시험방식이 기술되어 있어 인입차단기반의 보호용 변류기 단자대에\n대한 별도의 주의사항은 없음"
        },
        {
          "para_id": "ROOT-019-p007-02",
          "header": "[ROOT-019-p007-02] (PDF 7쪽 · 인쇄 6쪽 · §사건요약)",
          "quote": "설치되어 선택착오의 가능성이 존재하였으나, 별도의 LOV 식별표시 및 단자대\n인식표 부착 등의 물리적 방벽을 갖추지 못한 데 있다.\n- 작업자/시험감독자 요인에 대한 기여 요소는 보호계전기 작동가능성과 LOV에",
          "paragraph_text": "설치되어 선택착오의 가능성이 존재하였으나, 별도의 LOV 식별표시 및 단자대\n인식표 부착 등의 물리적 방벽을 갖추지 못한 데 있다.\n- 작업자/시험감독자 요인에 대한 기여 요소는 보호계전기 작동가능성과 LOV에"
        }
      ],
      "counter_evidence": []
    }
  ]
}
```
