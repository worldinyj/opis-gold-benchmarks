# ROOT-006 감사 전달 안내

이 파일 하나에 정본 감사 프롬프트, 출력 스키마, 해당 사건의 블라인드 입력이 모두 포함되어 있습니다.
ChatGPT 이외의 모델을 사용하는 새 대화에서 이 파일 하나만 전달하세요. 해당 사건을 독립 분석했던 기존 대화는 사용하지 마세요.

결과는 아래 출력 스키마의 JSON 객체 하나로 작성하고 파일명을 **ROOT-006.s5b_audit.json**으로 저장해 주세요.
최상위 필드는 `auditor_mode`, `items` 두 개입니다. `case_id`, `model`, `s5a_deterministic` 또는 `s5b_blind_audit` 감싸기를 추가하지 않습니다.
파일명으로 사건을 식별합니다. `auditor_mode`에는 실제 감사 모델명과 독립 블라인드 감사임을 적습니다.
입력 속성 **30개**를 제공 순서대로 빠짐없이 반환하고 `original_decision`은 입력 `decision`을 그대로 복사합니다.
기존 판정의 유지 여부는 `suggested_decision`과 `route`에 기록하세요. 원저자의 사유는 제공되지 않으므로 그 의도를 추정해 사실처럼 쓰지 않습니다.
부분 응답이나 잘린 JSON을 완성 결과로 제출하지 마세요. 결과를 나눠 작성해야 했다면 같은 사건의 항목을 모두 모아 한 JSON으로 완성해 반환하세요.
감사 결과가 모두 pass여도 전문가 승인·배포 상태는 `approved=false`, `can_ship=false`로 유지됩니다. 이 두 상태는 관리 정보이며 반환 스키마 밖의 키로 추가하지 않습니다.

이후 내용은 기존 전달 파일에서 가져온 정본 지침·스키마·블라인드 입력입니다.

# ROOT-006 독립 블라인드 감사 요청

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
  "case_id": "ROOT-006",
  "model": "chatgpt",
  "blind_policy": "original reason and cause_ids intentionally stripped",
  "item_count": 30,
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
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": []
    },
    {
      "attribute": "QA4",
      "attribute_name": "자만 방지",
      "attribute_definition": "모든 종사자는 발생 가능한 실수, 잠재적인 문제 및 리스크를 인지하고 대비한다.",
      "principle": "QA",
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-006-p018-08",
          "header": "[ROOT-006-p018-08] (PDF 18쪽 · 인쇄 16쪽 · §붙임 2)",
          "quote": "(협력사 작업자)\n1) 10.12항(과전류계전기 시험) 절차의 주의사항 관련 사항 : 문구를 모두 읽\n었으나, 이전 자신이 수행한 전동기 등 시험 시 개별 부하차단기만\nRack-Out 하면 되었기에 작업오더에 명시된 BUB/11 차단기만 Rack-out\n상태를 확인함",
          "paragraph_text": "(협력사 작업자)\n1) 10.12항(과전류계전기 시험) 절차의 주의사항 관련 사항 : 문구를 모두 읽\n었으나, 이전 자신이 수행한 전동기 등 시험 시 개별 부하차단기만\nRack-Out 하면 되었기에 작업오더에 명시된 BUB/11 차단기만 Rack-out\n상태를 확인함"
        },
        {
          "para_id": "ROOT-006-p019-01",
          "header": "[ROOT-006-p019-01] (PDF 19쪽 · 인쇄 17쪽 · §붙임 2)",
          "quote": "2) 시험 전 작업조건 확인 절차(10.1) 미수행 사유 : OH 수행 3주 동안\n을종보호계전기(고압배전반)’ 절차서를 사용하여 반복적으로 시\n험을 시행하여,",
          "paragraph_text": "2) 시험 전 작업조건 확인 절차(10.1) 미수행 사유 : OH 수행 3주 동안\n을종보호계전기(고압배전반)’ 절차서를 사용하여 반복적으로 시\n험을 시행하여,"
        },
        {
          "para_id": "ROOT-006-p019-03",
          "header": "[ROOT-006-p019-03] (PDF 19쪽 · 인쇄 17쪽 · §붙임 2)",
          "quote": "사/반복되는 시험으로 인지하고, 해당 보호계전기 시험수행 항목을 진행함\n- 10:15~10:34 시험장비 연결 및 시험 진행(협력사 작업자)\n• 10:25 보호계전기 과전류(51)보호요소 최소동작시험(Pickup)을 진행\n- 10:34",
          "paragraph_text": "사/반복되는 시험으로 인지하고, 해당 보호계전기 시험수행 항목을 진행함\n- 10:15~10:34 시험장비 연결 및 시험 진행(협력사 작업자)\n• 10:25 보호계전기 과전류(51)보호요소 최소동작시험(Pickup)을 진행\n- 10:34"
        }
      ],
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
          "para_id": "ROOT-006-p010-09",
          "header": "[ROOT-006-p010-09] (PDF 10쪽 · 인쇄 8쪽 · §3.2.3)",
          "quote": "- 4월3일에 예정된 작업이 4월5일로 연기되었으나 작업착수 전일에 일일\n작업계획이 미등록되었고, 이 경우 리스크 검토서가 작성되어야 함에도\n이를 누락함. 또한, 작업착수 전 작업자가 발전부에 작업착수를 통보하지\n- 8 -",
          "paragraph_text": "- 4월3일에 예정된 작업이 4월5일로 연기되었으나 작업착수 전일에 일일\n작업계획이 미등록되었고, 이 경우 리스크 검토서가 작성되어야 함에도\n이를 누락함. 또한, 작업착수 전 작업자가 발전부에 작업착수를 통보하지\n- 8 -"
        },
        {
          "para_id": "ROOT-006-p011-01",
          "header": "[ROOT-006-p011-01] (PDF 11쪽 · 인쇄 9쪽 · §3.2.3)",
          "quote": "않아 발전부는 작업 당일 작업현황 파악이 불가하였음.\n- 일반작업전회의 수행시 계통영향, LOV 유발가능성 등이 제대로 검토되지\n못함.\n- 시험절차서(",
          "paragraph_text": "않아 발전부는 작업 당일 작업현황 파악이 불가하였음.\n- 일반작업전회의 수행시 계통영향, LOV 유발가능성 등이 제대로 검토되지\n못함.\n- 시험절차서("
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-006-p018-04",
          "header": "[ROOT-006-p018-04] (PDF 18쪽 · 인쇄 16쪽 · §붙임 2)",
          "quote": "(현장대리인)(=협력사 작업조장) 현장 도착 후 감독자(한수원 전기부)에게 작\n업준비 유선 보고\n- 09:10",
          "paragraph_text": "(현장대리인)(=협력사 작업조장) 현장 도착 후 감독자(한수원 전기부)에게 작\n업준비 유선 보고\n- 09:10"
        }
      ]
    },
    {
      "attribute": "CO3",
      "attribute_name": "투명한 정보 공유",
      "attribute_definition": "모든 종사자는 수직•수평 관계에 있는 직원 및 조직과 투명하고 솔직하게 정보를 공유하고 소통한다.",
      "principle": "CO",
      "decision": "insufficient",
      "basis": "n/a",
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
      "basis": "n/a",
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-006-p008-06",
          "header": "[ROOT-006-p008-06] (PDF 8쪽 · 인쇄 6쪽 · §3.2.3)",
          "quote": "○ 원전운영자는 상기 표준지침에 따른 금번 사건의 LOV 유발기기 작업관리\n절차 이행 적절성 평가하였고, 그 결과 확인된 문제점은 다음과 같다.\n- 월성1발전소는 LOV 작업오더를 ‘중점’ 및 ‘별도(하부)’관리로 차등 구분하\n여 표준지침과 다르게 운영하였음. 금번 사건과 관련된 작업오더는 ‘별도\n(하부)’관리로 지정되어 LOV 발생 방지를 위한 절차(예: LOV 스탬프 발행\n등)가 적용되지 못하였음. (붙임 4)\n※ 원전운영자는 전력계통 휴전 상태에서 작업 수행 시 LOV가 발생하지 않을 것으로 예상\n되는 작업오더에 대해 ‘별도(하부)’ 관리로 지정한 것으로 제시함.",
          "paragraph_text": "○ 원전운영자는 상기 표준지침에 따른 금번 사건의 LOV 유발기기 작업관리\n절차 이행 적절성 평가하였고, 그 결과 확인된 문제점은 다음과 같다.\n- 월성1발전소는 LOV 작업오더를 ‘중점’ 및 ‘별도(하부)’관리로 차등 구분하\n여 표준지침과 다르게 운영하였음. 금번 사건과 관련된 작업오더는 ‘별도\n(하부)’관리로 지정되어 LOV 발생 방지를 위한 절차(예: LOV 스탬프 발행\n등)가 적용되지 못하였음. (붙임 4)\n※ 원전운영자는 전력계통 휴전 상태에서 작업 수행 시 LOV가 발생하지 않을 것으로 예상\n되는 작업오더에 대해 ‘별도(하부)’ 관리로 지정한 것으로 제시함."
        },
        {
          "para_id": "ROOT-006-p008-07",
          "header": "[ROOT-006-p008-07] (PDF 8쪽 · 인쇄 6쪽 · §3.2.3)",
          "quote": ": ‘11년 절차서 최초 작성 시에는 LOV 작업항목을 차등 없이 관리하였으\n나, 제13차 계획예방정비(‘13년)시에는 중점 및 별도관리로 작업항목을\n구분하고, ‘중점’관리 항목에 대해서만 LOV 관리 절차를 적용하였음.\n또한, 제13차 계획예방정비에는 ‘중점’관리 항목 비율이 전체 LOV 작\n업오더의 45%였으나, 매 계획예방정비마다 줄어들어 금번 계획예방정\n비에서는 4.3%까지 감소되었음.\n: 등급4전원 모선 보호계전기 시험은 ‘15년도 15차 계획예방정비까지는\n‘중점’으로 관리되었고, ‘16년도 16차 계획예방정비부터는 ‘별도(하부)’\n관리 대상으로 분류되었음. 또한, ‘18년도 17차 계획예방정비부터는 ‘별\n- 6 -",
          "paragraph_text": ": ‘11년 절차서 최초 작성 시에는 LOV 작업항목을 차등 없이 관리하였으\n나, 제13차 계획예방정비(‘13년)시에는 중점 및 별도관리로 작업항목을\n구분하고, ‘중점’관리 항목에 대해서만 LOV 관리 절차를 적용하였음.\n또한, 제13차 계획예방정비에는 ‘중점’관리 항목 비율이 전체 LOV 작\n업오더의 45%였으나, 매 계획예방정비마다 줄어들어 금번 계획예방정\n비에서는 4.3%까지 감소되었음.\n: 등급4전원 모선 보호계전기 시험은 ‘15년도 15차 계획예방정비까지는\n‘중점’으로 관리되었고, ‘16년도 16차 계획예방정비부터는 ‘별도(하부)’\n관리 대상으로 분류되었음. 또한, ‘18년도 17차 계획예방정비부터는 ‘별\n- 6 -"
        },
        {
          "para_id": "ROOT-006-p009-03",
          "header": "[ROOT-006-p009-03] (PDF 9쪽 · 인쇄 7쪽 · §3.2.3)",
          "quote": "⇒ 사건조사팀은 금번 사건과 관련하여, 표준지침과 다르게 LOV 유발 작업오\n더를 자체적으로 차등 적용하였고, 대부분의 작업오더가 ‘별도(하부)’관리\n대상으로 지정되어 LOV 발생 방지를 위한 절차가 대부분 이행되지 않는 등\nLOV 유발기기 작업관리가 전반적으로 미흡하였음을 확인하였다.\n3.2.4\n정비작업 관리절차 적용 및 수행 적절성 검토",
          "paragraph_text": "⇒ 사건조사팀은 금번 사건과 관련하여, 표준지침과 다르게 LOV 유발 작업오\n더를 자체적으로 차등 적용하였고, 대부분의 작업오더가 ‘별도(하부)’관리\n대상으로 지정되어 LOV 발생 방지를 위한 절차가 대부분 이행되지 않는 등\nLOV 유발기기 작업관리가 전반적으로 미흡하였음을 확인하였다.\n3.2.4\n정비작업 관리절차 적용 및 수행 적절성 검토"
        }
      ],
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
      "basis": "n/a",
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
      "basis": "n/a",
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
          "para_id": "ROOT-006-p010-03",
          "header": "[ROOT-006-p010-03] (PDF 10쪽 · 인쇄 8쪽 · §3.2.3)",
          "quote": "ⓛ 작업오더 설계 단계\n- 정비작업 처리관리 시스템에 정보 입력 시, 1) LOV 유발기기 미지정, 2)\n작업일정을 BUB 모선 휴전기간으로 설정하지 않고, SST 휴전기간으로\n잘못 설정, 3) 중요작업전회의(HPJB)로 하지 않고 일반작업전회의(GPJB)\n로 설정하였음.\n② 작업오더 발행 단계",
          "paragraph_text": "ⓛ 작업오더 설계 단계\n- 정비작업 처리관리 시스템에 정보 입력 시, 1) LOV 유발기기 미지정, 2)\n작업일정을 BUB 모선 휴전기간으로 설정하지 않고, SST 휴전기간으로\n잘못 설정, 3) 중요작업전회의(HPJB)로 하지 않고 일반작업전회의(GPJB)\n로 설정하였음.\n② 작업오더 발행 단계"
        },
        {
          "para_id": "ROOT-006-p010-06",
          "header": "[ROOT-006-p010-06] (PDF 10쪽 · 인쇄 8쪽 · §3.2.3)",
          "quote": "- 일일작업계획(4월3일 작업예정) 입력 시 전기부는 작업리스크 정보로 계통\n영향을 충분히 검토했어야 하나, 가장 낮은 등급(D)으로 평가하였음. 이후\n발전운영부에서는 일일작업계획에 입력된 계통영향 평가결과에 대한 검토\n가 미흡하였고, 기술실장 주관 리스크 검토회의(4월1일)에서도 검토가 미\n흡하였음.\n⑦ 작업 허가 단계",
          "paragraph_text": "- 일일작업계획(4월3일 작업예정) 입력 시 전기부는 작업리스크 정보로 계통\n영향을 충분히 검토했어야 하나, 가장 낮은 등급(D)으로 평가하였음. 이후\n발전운영부에서는 일일작업계획에 입력된 계통영향 평가결과에 대한 검토\n가 미흡하였고, 기술실장 주관 리스크 검토회의(4월1일)에서도 검토가 미\n흡하였음.\n⑦ 작업 허가 단계"
        },
        {
          "para_id": "ROOT-006-p011-04",
          "header": "[ROOT-006-p011-04] (PDF 11쪽 · 인쇄 9쪽 · §3.2.3)",
          "quote": "⇒ 사건조사팀은 금번 사건과 관련하여, 작업관리 절차서의 요건과 사건 당시\n원전운영자가 수행한 내용을 비교 및 검토하였고, 이를 통해 작업오더 설계,\n작업오더 및 계통영향 검토, 작업수행 등 이행과정에서 전반적으로 미흡한\n사항이 있음을 확인하였다. 이와 관련한 사항으로, 3.2.3절에서 제기된 것과\n같이 LOV 유발가능 작업이 차등 구분 없이 강화된 관리체계에 따라 수행되\n었다면, 작업오더 설계 및 발행, 작업준비, 작업허가 등의 주요 단계에서도\nLOV 발생을 예방할 조치들이 적절히 수행되어 제기된 다수의 문제점들이\n방지되었을 것으로 판단한다.\n3.3",
          "paragraph_text": "⇒ 사건조사팀은 금번 사건과 관련하여, 작업관리 절차서의 요건과 사건 당시\n원전운영자가 수행한 내용을 비교 및 검토하였고, 이를 통해 작업오더 설계,\n작업오더 및 계통영향 검토, 작업수행 등 이행과정에서 전반적으로 미흡한\n사항이 있음을 확인하였다. 이와 관련한 사항으로, 3.2.3절에서 제기된 것과\n같이 LOV 유발가능 작업이 차등 구분 없이 강화된 관리체계에 따라 수행되\n었다면, 작업오더 설계 및 발행, 작업준비, 작업허가 등의 주요 단계에서도\nLOV 발생을 예방할 조치들이 적절히 수행되어 제기된 다수의 문제점들이\n방지되었을 것으로 판단한다.\n3.3"
        }
      ],
      "counter_evidence": []
    },
    {
      "attribute": "DM2",
      "attribute_name": "보수적 성향",
      "attribute_definition": "모든 종사자는 의사결정 시 원자력안전을 고려하여 보수적이고 신중함을 견지한다.",
      "principle": "DM",
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-006-p010-07",
          "header": "[ROOT-006-p010-07] (PDF 10쪽 · 인쇄 8쪽 · §3.2.3)",
          "quote": "- 작업허가 시 발전부는 작업조건에 대한 기술검토 없이 감독자의 요청에 따\n→",
          "paragraph_text": "- 작업허가 시 발전부는 작업조건에 대한 기술검토 없이 감독자의 요청에 따\n→"
        },
        {
          "para_id": "ROOT-006-p010-08",
          "header": "[ROOT-006-p010-08] (PDF 10쪽 · 인쇄 8쪽 · §3.2.3)",
          "quote": "라 작업조건(BUB 모선 휴전 SST 휴전)을 변경하여 작업을 허가함.\n※ BUA 보호계전기 시험(20차 계획예방정비 시)은 BUA 모선 휴전 작업기간에 수행하였\n으며, 휴전 작업계획서 절차에 따라 BUA 모선의 인입차단기를 모두 인출하였으므로\n시험 초기조건을 만족하였음.\n⑧ 작업 수행",
          "paragraph_text": "라 작업조건(BUB 모선 휴전 SST 휴전)을 변경하여 작업을 허가함.\n※ BUA 보호계전기 시험(20차 계획예방정비 시)은 BUA 모선 휴전 작업기간에 수행하였\n으며, 휴전 작업계획서 절차에 따라 BUA 모선의 인입차단기를 모두 인출하였으므로\n시험 초기조건을 만족하였음.\n⑧ 작업 수행"
        }
      ],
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
      "attribute": "PI3",
      "attribute_name": "문제 해결",
      "attribute_definition": "원자력안전에 대한 문제를 중요도에 따라 시의 적절하고 효과적으로 조치한다.",
      "principle": "PI",
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
      "counter_evidence": [
        {
          "para_id": "ROOT-006-p013-06",
          "header": "[ROOT-006-p013-06] (PDF 13쪽 · 인쇄 11쪽 · §3.2.3)",
          "quote": "1) LOV 유발기기 작업관리 표준지침 준수\n- 기존 LOV 관리오더를 차등 관리하는 내부 방침을 폐지하고, 모든 LOV",
          "paragraph_text": "1) LOV 유발기기 작업관리 표준지침 준수\n- 기존 LOV 관리오더를 차등 관리하는 내부 방침을 폐지하고, 모든 LOV"
        },
        {
          "para_id": "ROOT-006-p013-07",
          "header": "[ROOT-006-p013-07] (PDF 13쪽 · 인쇄 11쪽 · §3.2.3)",
          "quote": "오더는 해당 표준지침에 따라 수행하는 내부결재로 처리\n2) 리스크검토 프로세스의 활용도 제고 및 절차준수 교육 시행\n- LOV 관리 작업오더는 작업계획 등재 시 계통영향 평가 항목에 ’LOV’로\n표기하고 리스크 검토회의 시 중점검토 시행\n- 11 -",
          "paragraph_text": "오더는 해당 표준지침에 따라 수행하는 내부결재로 처리\n2) 리스크검토 프로세스의 활용도 제고 및 절차준수 교육 시행\n- LOV 관리 작업오더는 작업계획 등재 시 계통영향 평가 항목에 ’LOV’로\n표기하고 리스크 검토회의 시 중점검토 시행\n- 11 -"
        }
      ]
    },
    {
      "attribute": "PI4",
      "attribute_name": "경향 분석",
      "attribute_definition": "운영개선프로그램 등에서 수집한 정보를 종합하여 주기적으로 경향을 분석한다.",
      "principle": "PI",
      "decision": "insufficient",
      "basis": "n/a",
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
          "para_id": "ROOT-006-p010-03",
          "header": "[ROOT-006-p010-03] (PDF 10쪽 · 인쇄 8쪽 · §3.2.3)",
          "quote": "ⓛ 작업오더 설계 단계\n- 정비작업 처리관리 시스템에 정보 입력 시, 1) LOV 유발기기 미지정, 2)\n작업일정을 BUB 모선 휴전기간으로 설정하지 않고, SST 휴전기간으로\n잘못 설정, 3) 중요작업전회의(HPJB)로 하지 않고 일반작업전회의(GPJB)\n로 설정하였음.\n② 작업오더 발행 단계",
          "paragraph_text": "ⓛ 작업오더 설계 단계\n- 정비작업 처리관리 시스템에 정보 입력 시, 1) LOV 유발기기 미지정, 2)\n작업일정을 BUB 모선 휴전기간으로 설정하지 않고, SST 휴전기간으로\n잘못 설정, 3) 중요작업전회의(HPJB)로 하지 않고 일반작업전회의(GPJB)\n로 설정하였음.\n② 작업오더 발행 단계"
        },
        {
          "para_id": "ROOT-006-p010-09",
          "header": "[ROOT-006-p010-09] (PDF 10쪽 · 인쇄 8쪽 · §3.2.3)",
          "quote": "- 4월3일에 예정된 작업이 4월5일로 연기되었으나 작업착수 전일에 일일\n작업계획이 미등록되었고, 이 경우 리스크 검토서가 작성되어야 함에도\n이를 누락함. 또한, 작업착수 전 작업자가 발전부에 작업착수를 통보하지\n- 8 -",
          "paragraph_text": "- 4월3일에 예정된 작업이 4월5일로 연기되었으나 작업착수 전일에 일일\n작업계획이 미등록되었고, 이 경우 리스크 검토서가 작성되어야 함에도\n이를 누락함. 또한, 작업착수 전 작업자가 발전부에 작업착수를 통보하지\n- 8 -"
        },
        {
          "para_id": "ROOT-006-p011-04",
          "header": "[ROOT-006-p011-04] (PDF 11쪽 · 인쇄 9쪽 · §3.2.3)",
          "quote": "⇒ 사건조사팀은 금번 사건과 관련하여, 작업관리 절차서의 요건과 사건 당시\n원전운영자가 수행한 내용을 비교 및 검토하였고, 이를 통해 작업오더 설계,\n작업오더 및 계통영향 검토, 작업수행 등 이행과정에서 전반적으로 미흡한\n사항이 있음을 확인하였다. 이와 관련한 사항으로, 3.2.3절에서 제기된 것과\n같이 LOV 유발가능 작업이 차등 구분 없이 강화된 관리체계에 따라 수행되\n었다면, 작업오더 설계 및 발행, 작업준비, 작업허가 등의 주요 단계에서도\nLOV 발생을 예방할 조치들이 적절히 수행되어 제기된 다수의 문제점들이\n방지되었을 것으로 판단한다.\n3.3",
          "paragraph_text": "⇒ 사건조사팀은 금번 사건과 관련하여, 작업관리 절차서의 요건과 사건 당시\n원전운영자가 수행한 내용을 비교 및 검토하였고, 이를 통해 작업오더 설계,\n작업오더 및 계통영향 검토, 작업수행 등 이행과정에서 전반적으로 미흡한\n사항이 있음을 확인하였다. 이와 관련한 사항으로, 3.2.3절에서 제기된 것과\n같이 LOV 유발가능 작업이 차등 구분 없이 강화된 관리체계에 따라 수행되\n었다면, 작업오더 설계 및 발행, 작업준비, 작업허가 등의 주요 단계에서도\nLOV 발생을 예방할 조치들이 적절히 수행되어 제기된 다수의 문제점들이\n방지되었을 것으로 판단한다.\n3.3"
        }
      ],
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
          "para_id": "ROOT-006-p008-07",
          "header": "[ROOT-006-p008-07] (PDF 8쪽 · 인쇄 6쪽 · §3.2.3)",
          "quote": ": ‘11년 절차서 최초 작성 시에는 LOV 작업항목을 차등 없이 관리하였으\n나, 제13차 계획예방정비(‘13년)시에는 중점 및 별도관리로 작업항목을\n구분하고, ‘중점’관리 항목에 대해서만 LOV 관리 절차를 적용하였음.\n또한, 제13차 계획예방정비에는 ‘중점’관리 항목 비율이 전체 LOV 작\n업오더의 45%였으나, 매 계획예방정비마다 줄어들어 금번 계획예방정\n비에서는 4.3%까지 감소되었음.\n: 등급4전원 모선 보호계전기 시험은 ‘15년도 15차 계획예방정비까지는\n‘중점’으로 관리되었고, ‘16년도 16차 계획예방정비부터는 ‘별도(하부)’\n관리 대상으로 분류되었음. 또한, ‘18년도 17차 계획예방정비부터는 ‘별\n- 6 -",
          "paragraph_text": ": ‘11년 절차서 최초 작성 시에는 LOV 작업항목을 차등 없이 관리하였으\n나, 제13차 계획예방정비(‘13년)시에는 중점 및 별도관리로 작업항목을\n구분하고, ‘중점’관리 항목에 대해서만 LOV 관리 절차를 적용하였음.\n또한, 제13차 계획예방정비에는 ‘중점’관리 항목 비율이 전체 LOV 작\n업오더의 45%였으나, 매 계획예방정비마다 줄어들어 금번 계획예방정\n비에서는 4.3%까지 감소되었음.\n: 등급4전원 모선 보호계전기 시험은 ‘15년도 15차 계획예방정비까지는\n‘중점’으로 관리되었고, ‘16년도 16차 계획예방정비부터는 ‘별도(하부)’\n관리 대상으로 분류되었음. 또한, ‘18년도 17차 계획예방정비부터는 ‘별\n- 6 -"
        },
        {
          "para_id": "ROOT-006-p009-01",
          "header": "[ROOT-006-p009-01] (PDF 9쪽 · 인쇄 7쪽 · §3.2.3)",
          "quote": "도(하부)’ 관리대상의 경우 이전과 다르게 시험조건에 대한 정보(예,\nBUB 모선 휴전작업 시)가 명시되지 않았음.\n, 7.1.1항에서는 작업오더 목록 분류 시 전기부가 작성한\n-",
          "paragraph_text": "도(하부)’ 관리대상의 경우 이전과 다르게 시험조건에 대한 정보(예,\nBUB 모선 휴전작업 시)가 명시되지 않았음.\n, 7.1.1항에서는 작업오더 목록 분류 시 전기부가 작성한\n-"
        },
        {
          "para_id": "ROOT-006-p010-03",
          "header": "[ROOT-006-p010-03] (PDF 10쪽 · 인쇄 8쪽 · §3.2.3)",
          "quote": "ⓛ 작업오더 설계 단계\n- 정비작업 처리관리 시스템에 정보 입력 시, 1) LOV 유발기기 미지정, 2)\n작업일정을 BUB 모선 휴전기간으로 설정하지 않고, SST 휴전기간으로\n잘못 설정, 3) 중요작업전회의(HPJB)로 하지 않고 일반작업전회의(GPJB)\n로 설정하였음.\n② 작업오더 발행 단계",
          "paragraph_text": "ⓛ 작업오더 설계 단계\n- 정비작업 처리관리 시스템에 정보 입력 시, 1) LOV 유발기기 미지정, 2)\n작업일정을 BUB 모선 휴전기간으로 설정하지 않고, SST 휴전기간으로\n잘못 설정, 3) 중요작업전회의(HPJB)로 하지 않고 일반작업전회의(GPJB)\n로 설정하였음.\n② 작업오더 발행 단계"
        }
      ],
      "counter_evidence": []
    },
    {
      "attribute": "WP4",
      "attribute_name": "절차 준수",
      "attribute_definition": "모든 종사자는 프로세스, 절차 및 작업 지침을 준수한다.",
      "principle": "WP",
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-006-p011-03",
          "header": "[ROOT-006-p011-03] (PDF 11쪽 · 인쇄 9쪽 · §3.2.3)",
          "quote": "단계에서 BUB 모선 무가압상태를 확인하는 절차가 있었으나, 이에 대한\n확인이 미흡하였음. (붙임 2)",
          "paragraph_text": "단계에서 BUB 모선 무가압상태를 확인하는 절차가 있었으나, 이에 대한\n확인이 미흡하였음. (붙임 2)"
        },
        {
          "para_id": "ROOT-006-p009-02",
          "header": "[ROOT-006-p009-02] (PDF 9쪽 · 인쇄 7쪽 · §3.2.3)",
          "quote": "작업오더에 대해 부서 내 3자 검토 및 엔지니어링부 검토가 요구되나 금번\n계획예방정비시에는 3자 검토 및 엔지니어링부 검토가 누락되었음.\n- 소그룹 회의에서는 LOV 작업오더 목록을 최종적으로 확정하여야 하나, 전기\n부에서 작성 및 검토한 작업오더가 소그룹 회의에서도 전기부의 최초 의견만\n반영되어 LOV 작업오더 목록이 제대로 검토되지 않음.",
          "paragraph_text": "작업오더에 대해 부서 내 3자 검토 및 엔지니어링부 검토가 요구되나 금번\n계획예방정비시에는 3자 검토 및 엔지니어링부 검토가 누락되었음.\n- 소그룹 회의에서는 LOV 작업오더 목록을 최종적으로 확정하여야 하나, 전기\n부에서 작성 및 검토한 작업오더가 소그룹 회의에서도 전기부의 최초 의견만\n반영되어 LOV 작업오더 목록이 제대로 검토되지 않음."
        },
        {
          "para_id": "ROOT-006-p010-09",
          "header": "[ROOT-006-p010-09] (PDF 10쪽 · 인쇄 8쪽 · §3.2.3)",
          "quote": "- 4월3일에 예정된 작업이 4월5일로 연기되었으나 작업착수 전일에 일일\n작업계획이 미등록되었고, 이 경우 리스크 검토서가 작성되어야 함에도\n이를 누락함. 또한, 작업착수 전 작업자가 발전부에 작업착수를 통보하지\n- 8 -",
          "paragraph_text": "- 4월3일에 예정된 작업이 4월5일로 연기되었으나 작업착수 전일에 일일\n작업계획이 미등록되었고, 이 경우 리스크 검토서가 작성되어야 함에도\n이를 누락함. 또한, 작업착수 전 작업자가 발전부에 작업착수를 통보하지\n- 8 -"
        }
      ],
      "counter_evidence": []
    }
  ]
}
```
