# ROOT-013 감사 전달 안내

이 파일 하나에 정본 감사 프롬프트, 출력 스키마, 해당 사건의 블라인드 입력이 모두 포함되어 있습니다.
ChatGPT 이외의 모델을 사용하는 새 대화에서 이 파일 하나만 전달하세요. 해당 사건을 독립 분석했던 기존 대화는 사용하지 마세요.

결과는 아래 출력 스키마의 JSON 객체 하나로 작성하고 파일명을 **ROOT-013.s5b_audit.json**으로 저장해 주세요.
최상위 필드는 `auditor_mode`, `items` 두 개입니다. `case_id`, `model`, `s5a_deterministic` 또는 `s5b_blind_audit` 감싸기를 추가하지 않습니다.
파일명으로 사건을 식별합니다. `auditor_mode`에는 실제 감사 모델명과 독립 블라인드 감사임을 적습니다.
입력 속성 **40개**를 제공 순서대로 빠짐없이 반환하고 `original_decision`은 입력 `decision`을 그대로 복사합니다.
기존 판정의 유지 여부는 `suggested_decision`과 `route`에 기록하세요. 원저자의 사유는 제공되지 않으므로 그 의도를 추정해 사실처럼 쓰지 않습니다.
부분 응답이나 잘린 JSON을 완성 결과로 제출하지 마세요. 결과를 나눠 작성해야 했다면 같은 사건의 항목을 모두 모아 한 JSON으로 완성해 반환하세요.
감사 결과가 모두 pass여도 전문가 승인·배포 상태는 `approved=false`, `can_ship=false`로 유지됩니다. 이 두 상태는 관리 정보이며 반환 스키마 밖의 키로 추가하지 않습니다.

이후 내용은 기존 전달 파일에서 가져온 정본 지침·스키마·블라인드 입력입니다.

# ROOT-013 독립 블라인드 감사 요청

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
  "case_id": "ROOT-013",
  "model": "chatgpt",
  "blind_policy": "original reason and cause_ids intentionally stripped",
  "item_count": 40,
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-013-p010-02",
          "header": "[ROOT-013-p010-02] (PDF 10쪽 · 인쇄 9쪽 · §3.2.1.1)",
          "quote": "상황(밸브의 상태가 정상상태와 다름)에서 의문을 갖는 태도가 부족하였\n고, RO차장의 경우 해당 밸브상태가 정상상태(열림)와 불일치(닫혀있음)하\n다는 보고받았음에도 의문을 갖는 태도가 부족하였음.\n- (RO차장 및 현장운전원, 불확실시 중지 미흡) : 명패가 없는 밸브의 조작 시\n불확실성이 존재하나 작업을 중단하지 않았음.",
          "paragraph_text": "상황(밸브의 상태가 정상상태와 다름)에서 의문을 갖는 태도가 부족하였\n고, RO차장의 경우 해당 밸브상태가 정상상태(열림)와 불일치(닫혀있음)하\n다는 보고받았음에도 의문을 갖는 태도가 부족하였음.\n- (RO차장 및 현장운전원, 불확실시 중지 미흡) : 명패가 없는 밸브의 조작 시\n불확실성이 존재하나 작업을 중단하지 않았음."
        },
        {
          "para_id": "ROOT-013-p009-11",
          "header": "[ROOT-013-p009-11] (PDF 9쪽 · 인쇄 8쪽 · §3.2.1.1)",
          "quote": "번호가 확인되지 않았음에도 불구하고 해당밸브(V19) 여부 확인을 위한 배관\n- 8 -",
          "paragraph_text": "번호가 확인되지 않았음에도 불구하고 해당밸브(V19) 여부 확인을 위한 배관\n- 8 -"
        }
      ],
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
          "para_id": "ROOT-013-p010-01",
          "header": "[ROOT-013-p010-01] (PDF 10쪽 · 인쇄 9쪽 · §3.2.1.1)",
          "quote": "확인 등의 점검을 수행하지 않고 밸브의 번호 및 상태를 보고하였음.\n- (RO차장 및 현장운전원, 의문을 갖는 태도 미흡) : 현장운전원은 불일치한",
          "paragraph_text": "확인 등의 점검을 수행하지 않고 밸브의 번호 및 상태를 보고하였음.\n- (RO차장 및 현장운전원, 의문을 갖는 태도 미흡) : 현장운전원은 불일치한"
        },
        {
          "para_id": "ROOT-013-p010-02",
          "header": "[ROOT-013-p010-02] (PDF 10쪽 · 인쇄 9쪽 · §3.2.1.1)",
          "quote": "상황(밸브의 상태가 정상상태와 다름)에서 의문을 갖는 태도가 부족하였\n고, RO차장의 경우 해당 밸브상태가 정상상태(열림)와 불일치(닫혀있음)하\n다는 보고받았음에도 의문을 갖는 태도가 부족하였음.\n- (RO차장 및 현장운전원, 불확실시 중지 미흡) : 명패가 없는 밸브의 조작 시\n불확실성이 존재하나 작업을 중단하지 않았음.",
          "paragraph_text": "상황(밸브의 상태가 정상상태와 다름)에서 의문을 갖는 태도가 부족하였\n고, RO차장의 경우 해당 밸브상태가 정상상태(열림)와 불일치(닫혀있음)하\n다는 보고받았음에도 의문을 갖는 태도가 부족하였음.\n- (RO차장 및 현장운전원, 불확실시 중지 미흡) : 명패가 없는 밸브의 조작 시\n불확실성이 존재하나 작업을 중단하지 않았음."
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-013-p007-03",
          "header": "[ROOT-013-p007-03] (PDF 7쪽 · 인쇄 6쪽 · §사건요약)",
          "quote": "이후 RO차장\n요청에 따라 추가 투입된 현장운전원에게 밸브격리작업을 인계하고\n중수수집탱크 점검을 위해 지하층에 위치한 해당룸(R006)으로 이동\n- (18:53~19:06분경) 증기발생기 바닥지역(R-401, 18:53:03), 정지냉각펌프지역\n(R-305, 18:55:05; R-306, 18:56:03), Access area(R-301, 18:56:34), 증기\n발생기지역(R-501, 19:04:59)에 추가로 비틀경보가 발생함. 현장\n운전원이 중수수집탱크 룸에 도착하여 점검한 결과 수집계통으로\n누설수가 수집되고 있어 이를 RO차장에게 보고함. 보고 직후 현장\n운전원은 직전 개방한 밸브에 대해 다시 생각(모든 지시사항을 이행\n하였으나, V19 밸브와 V20 밸브를 개방하는 과정에 이상한 점이\n있었음)하게 되었음. 이에 따라 현장운전원은 RO차장에게 해당\n밸브를 닫을 것에 대해 문의하였고, RO차장은 닫아도 무방함을\n- 6 -",
          "paragraph_text": "이후 RO차장\n요청에 따라 추가 투입된 현장운전원에게 밸브격리작업을 인계하고\n중수수집탱크 점검을 위해 지하층에 위치한 해당룸(R006)으로 이동\n- (18:53~19:06분경) 증기발생기 바닥지역(R-401, 18:53:03), 정지냉각펌프지역\n(R-305, 18:55:05; R-306, 18:56:03), Access area(R-301, 18:56:34), 증기\n발생기지역(R-501, 19:04:59)에 추가로 비틀경보가 발생함. 현장\n운전원이 중수수집탱크 룸에 도착하여 점검한 결과 수집계통으로\n누설수가 수집되고 있어 이를 RO차장에게 보고함. 보고 직후 현장\n운전원은 직전 개방한 밸브에 대해 다시 생각(모든 지시사항을 이행\n하였으나, V19 밸브와 V20 밸브를 개방하는 과정에 이상한 점이\n있었음)하게 되었음. 이에 따라 현장운전원은 RO차장에게 해당\n밸브를 닫을 것에 대해 문의하였고, RO차장은 닫아도 무방함을\n- 6 -"
        },
        {
          "para_id": "ROOT-013-p008-01",
          "header": "[ROOT-013-p008-01] (PDF 8쪽 · 인쇄 7쪽 · §사건요약)",
          "quote": "지시, 현장운전원이 19:06분경 해당 밸브를 닫아 가압기 배수밸브를\n통한 누설은 차단되었음.\n[누설 중수 회수]",
          "paragraph_text": "지시, 현장운전원이 19:06분경 해당 밸브를 닫아 가압기 배수밸브를\n통한 누설은 차단되었음.\n[누설 중수 회수]"
        }
      ]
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
          "para_id": "ROOT-013-p011-11",
          "header": "[ROOT-013-p011-11] (PDF 11쪽 · 인쇄 10쪽 · §3.2.1.3)",
          "quote": "○ 면담을 통해 주제어실 발전팀장, RO차장과 현장운전원간 의사소통 내역을\n파악한 결과, 현장운전원은 RO차장에게 균압밸브(3332-V19, 실제 3332-V14)를\n개방하여도 되는지 문의하였고, RO차장이 개방할 것을 현장운전원에게 지시하\n- 10 -",
          "paragraph_text": "○ 면담을 통해 주제어실 발전팀장, RO차장과 현장운전원간 의사소통 내역을\n파악한 결과, 현장운전원은 RO차장에게 균압밸브(3332-V19, 실제 3332-V14)를\n개방하여도 되는지 문의하였고, RO차장이 개방할 것을 현장운전원에게 지시하\n- 10 -"
        },
        {
          "para_id": "ROOT-013-p012-01",
          "header": "[ROOT-013-p012-01] (PDF 12쪽 · 인쇄 11쪽 · §3.2.1.3)",
          "quote": "였으나 RO차장은 현장운전원의 밸브 상태 확인 및 개방 조작 결과를 발전팀장\n에게 보고하지 않은 것을 확인하였다.\n- 운전행위 표준지침(표준지침-3035-01)는 “절차서의 내용대로 절차를 수행할 수",
          "paragraph_text": "였으나 RO차장은 현장운전원의 밸브 상태 확인 및 개방 조작 결과를 발전팀장\n에게 보고하지 않은 것을 확인하였다.\n- 운전행위 표준지침(표준지침-3035-01)는 “절차서의 내용대로 절차를 수행할 수"
        },
        {
          "para_id": "ROOT-013-p012-02",
          "header": "[ROOT-013-p012-02] (PDF 12쪽 · 인쇄 11쪽 · §3.2.1.3)",
          "quote": "없는 경우 즉시 발전팀장에게 보고” 할 것을 명시하고 있으나, 사건 당시\n이 지침이 준수되지 않았음.",
          "paragraph_text": "없는 경우 즉시 발전팀장에게 보고” 할 것을 명시하고 있으나, 사건 당시\n이 지침이 준수되지 않았음."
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
      "basis": "n/a",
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
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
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
      "basis": "not_covered",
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-013-p011-01",
          "header": "[ROOT-013-p011-01] (PDF 11쪽 · 인쇄 10쪽 · §3.2.1.1)",
          "quote": "압력·수위 제어모드 전환 작업에 포함되는 세부 단계 작업이었음. 그러나 세부\n작업 단계에서는 수행 주체(수행자, 동시확인자)에 현장운전원이 포함되는지\n여부가\n불분명하게\n기술되어\n있으며, 또한\n절차서\n작성기준(표준행정",
          "paragraph_text": "압력·수위 제어모드 전환 작업에 포함되는 세부 단계 작업이었음. 그러나 세부\n작업 단계에서는 수행 주체(수행자, 동시확인자)에 현장운전원이 포함되는지\n여부가\n불분명하게\n기술되어\n있으며, 또한\n절차서\n작성기준(표준행정"
        },
        {
          "para_id": "ROOT-013-p011-02",
          "header": "[ROOT-013-p011-02] (PDF 11쪽 · 인쇄 10쪽 · §3.2.1.1)",
          "quote": "-9084A)에도 ‘동시확인’ 기법의 적용 단계가 세부 작업인지, 이를 포함하는",
          "paragraph_text": "-9084A)에도 ‘동시확인’ 기법의 적용 단계가 세부 작업인지, 이를 포함하는"
        },
        {
          "para_id": "ROOT-013-p011-03",
          "header": "[ROOT-013-p011-03] (PDF 11쪽 · 인쇄 10쪽 · §3.2.1.1)",
          "quote": "상위 작업인지 명확하게 규정되지 않았음.\n- 이번 사건 관련 단계의 구체적인 수행내용은 ‘가압기 격리밸브(3332-MV1/\nMV2)의 균압밸브(3332-V19/20)가 열려 있는지 확인한다’로, 밸브조작이 아닌",
          "paragraph_text": "상위 작업인지 명확하게 규정되지 않았음.\n- 이번 사건 관련 단계의 구체적인 수행내용은 ‘가압기 격리밸브(3332-MV1/\nMV2)의 균압밸브(3332-V19/20)가 열려 있는지 확인한다’로, 밸브조작이 아닌"
        }
      ],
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
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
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
          "para_id": "ROOT-013-p010-02",
          "header": "[ROOT-013-p010-02] (PDF 10쪽 · 인쇄 9쪽 · §3.2.1.1)",
          "quote": "상황(밸브의 상태가 정상상태와 다름)에서 의문을 갖는 태도가 부족하였\n고, RO차장의 경우 해당 밸브상태가 정상상태(열림)와 불일치(닫혀있음)하\n다는 보고받았음에도 의문을 갖는 태도가 부족하였음.\n- (RO차장 및 현장운전원, 불확실시 중지 미흡) : 명패가 없는 밸브의 조작 시\n불확실성이 존재하나 작업을 중단하지 않았음.",
          "paragraph_text": "상황(밸브의 상태가 정상상태와 다름)에서 의문을 갖는 태도가 부족하였\n고, RO차장의 경우 해당 밸브상태가 정상상태(열림)와 불일치(닫혀있음)하\n다는 보고받았음에도 의문을 갖는 태도가 부족하였음.\n- (RO차장 및 현장운전원, 불확실시 중지 미흡) : 명패가 없는 밸브의 조작 시\n불확실성이 존재하나 작업을 중단하지 않았음."
        },
        {
          "para_id": "ROOT-013-p006-07",
          "header": "[ROOT-013-p006-07] (PDF 6쪽 · 인쇄 5쪽 · §사건요약)",
          "quote": "통 감압 및 냉각을 수행 중이었다. 18:35분경 가압기 격리 운전절차 수행 단\n계에 진입하여, RO차장은 첫번째 조치로 현장운전원에게 가압기 격리밸브\n(3332-MV1, MV2)의 균압밸브(3332-V19, V20) 열림 상태 확인을 지시하였다.\n- 이에 따라, 현장운전원은 가압기 격리밸브 균압밸브가 위치한 원자로건물 5층\n해당 구역으로 이동하여 먼저 V20 밸브를 찾아 30% 정도만 개방된 것을 확인\n하였고, 이후 V19 밸브를 찾으려고 하여 물리적 형상이 유사한 밸브(실제\n3332-V14 밸브)를 발견하였으나 밸브 명패는 없음을 인지함.\n※ V19/20 밸브가 위치한 지역은 고방사선구역으로 출입구 시건 장치가 별도로 설치\n되어 있어, 정상운전 중 출입하지 않음. 현장운전원은 인지한 밸브가 V20 밸브와\n대칭위치에 있고, 형태가 유사하였으며, V14 밸브에 건설시 부착된 명패는 확인하지\n못한 것으로 진술함(사건발생 후 확인 결과 V14 밸브에는 건설 당시 명패가 붙어\n있었음을 확인함. 건설 명패는 명패에 표기된 밸브번호 식별이 용이하지 않으며,\n운영단계 명패와는 상이함)",
          "paragraph_text": "통 감압 및 냉각을 수행 중이었다. 18:35분경 가압기 격리 운전절차 수행 단\n계에 진입하여, RO차장은 첫번째 조치로 현장운전원에게 가압기 격리밸브\n(3332-MV1, MV2)의 균압밸브(3332-V19, V20) 열림 상태 확인을 지시하였다.\n- 이에 따라, 현장운전원은 가압기 격리밸브 균압밸브가 위치한 원자로건물 5층\n해당 구역으로 이동하여 먼저 V20 밸브를 찾아 30% 정도만 개방된 것을 확인\n하였고, 이후 V19 밸브를 찾으려고 하여 물리적 형상이 유사한 밸브(실제\n3332-V14 밸브)를 발견하였으나 밸브 명패는 없음을 인지함.\n※ V19/20 밸브가 위치한 지역은 고방사선구역으로 출입구 시건 장치가 별도로 설치\n되어 있어, 정상운전 중 출입하지 않음. 현장운전원은 인지한 밸브가 V20 밸브와\n대칭위치에 있고, 형태가 유사하였으며, V14 밸브에 건설시 부착된 명패는 확인하지\n못한 것으로 진술함(사건발생 후 확인 결과 V14 밸브에는 건설 당시 명패가 붙어\n있었음을 확인함. 건설 명패는 명패에 표기된 밸브번호 식별이 용이하지 않으며,\n운영단계 명패와는 상이함)"
        },
        {
          "para_id": "ROOT-013-p011-11",
          "header": "[ROOT-013-p011-11] (PDF 11쪽 · 인쇄 10쪽 · §3.2.1.3)",
          "quote": "○ 면담을 통해 주제어실 발전팀장, RO차장과 현장운전원간 의사소통 내역을\n파악한 결과, 현장운전원은 RO차장에게 균압밸브(3332-V19, 실제 3332-V14)를\n개방하여도 되는지 문의하였고, RO차장이 개방할 것을 현장운전원에게 지시하\n- 10 -",
          "paragraph_text": "○ 면담을 통해 주제어실 발전팀장, RO차장과 현장운전원간 의사소통 내역을\n파악한 결과, 현장운전원은 RO차장에게 균압밸브(3332-V19, 실제 3332-V14)를\n개방하여도 되는지 문의하였고, RO차장이 개방할 것을 현장운전원에게 지시하\n- 10 -"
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-013-p014-03",
          "header": "[ROOT-013-p014-03] (PDF 14쪽 · 인쇄 13쪽 · §3.2.1.5)",
          "quote": "(‘13.07.05.) 사건에서 도출된 운전원 교육강화 관련 후속조치를 이행함. 이\n행된 내용은 사건사례 전파교육, 인적오류예방기법 교육을 수행하였으나\n일방적인 이론 강의와 개인학습의 형태로 진행되었고 현장운전원을 대상으\n로 한 실습(예: 시뮬레이터 교육 또는 현장 도상훈련 등)이 포함되지 않아\n교육의 실효성 확보하기 어려웠던 것으로 평가됨.\n- (운전원 수칙 제정 및 시행) 한울5호기(‘13.07.05.) 사건 후속조치로 운전원",
          "paragraph_text": "(‘13.07.05.) 사건에서 도출된 운전원 교육강화 관련 후속조치를 이행함. 이\n행된 내용은 사건사례 전파교육, 인적오류예방기법 교육을 수행하였으나\n일방적인 이론 강의와 개인학습의 형태로 진행되었고 현장운전원을 대상으\n로 한 실습(예: 시뮬레이터 교육 또는 현장 도상훈련 등)이 포함되지 않아\n교육의 실효성 확보하기 어려웠던 것으로 평가됨.\n- (운전원 수칙 제정 및 시행) 한울5호기(‘13.07.05.) 사건 후속조치로 운전원"
        },
        {
          "para_id": "ROOT-013-p014-05",
          "header": "[ROOT-013-p014-05] (PDF 14쪽 · 인쇄 13쪽 · §3.2.1.5)",
          "quote": "(13.07.05.) 사건 후속조치로 복수기 진공파괴 유발기기에 대한 식별을 강화\n하고 잠금장치를 수행하는 개선조치가 전파되었음. 그러나 점검이 관련 기기\n로만 국한되어 중수누설 발생가능 밸브에 대한 잠금장치 등의 운영관리가\n미흡하였던 것으로 파악됨",
          "paragraph_text": "(13.07.05.) 사건 후속조치로 복수기 진공파괴 유발기기에 대한 식별을 강화\n하고 잠금장치를 수행하는 개선조치가 전파되었음. 그러나 점검이 관련 기기\n로만 국한되어 중수누설 발생가능 밸브에 대한 잠금장치 등의 운영관리가\n미흡하였던 것으로 파악됨"
        }
      ],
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-013-p010-03",
          "header": "[ROOT-013-p010-03] (PDF 10쪽 · 인쇄 9쪽 · §3.2.1.1)",
          "quote": "○ 상기와 같이 금번 사건에서 운전원들의 인적오류예방기법 적용이 미흡한 것으로\n확인됨에 따라, 발전팀 운전원들의 교육 프로그램에 대한 점검을 실시하였다.\n확인 결과, 다음과 같이 프로그램의 구성은 구비되어있으나, 현장운전원들의\n재교육과정 교육 내용에 발전소 현장을 대상으로 하는 실습이 미흡하였음을\n확인하였다.\n- 주제어실 운전원들의 재교육 프로그램에는 계통 이론 교육뿐만 아니라",
          "paragraph_text": "○ 상기와 같이 금번 사건에서 운전원들의 인적오류예방기법 적용이 미흡한 것으로\n확인됨에 따라, 발전팀 운전원들의 교육 프로그램에 대한 점검을 실시하였다.\n확인 결과, 다음과 같이 프로그램의 구성은 구비되어있으나, 현장운전원들의\n재교육과정 교육 내용에 발전소 현장을 대상으로 하는 실습이 미흡하였음을\n확인하였다.\n- 주제어실 운전원들의 재교육 프로그램에는 계통 이론 교육뿐만 아니라"
        },
        {
          "para_id": "ROOT-013-p010-06",
          "header": "[ROOT-013-p010-06] (PDF 10쪽 · 인쇄 9쪽 · §3.2.1.1)",
          "quote": "설치된 기기의 위치 또는 조작방식을 확인하는 등 실제 현장을 직접 또는\n간접적으로 경험할 수 있는 실습 과정이 부족하고, 또한 현장 운전원들의 교육\n이행 상황을 점검하는 관리자 관찰 프로그램 역시 포함되어 있지 않음. 또한\n비정상 및 비상사고에 대비한 도상 훈련을 실시하고 있으나, 금번 사건에서의\n발전소 정지 절차와 관련된 도상 훈련을 실시하지 않는 것으로 확인됨.",
          "paragraph_text": "설치된 기기의 위치 또는 조작방식을 확인하는 등 실제 현장을 직접 또는\n간접적으로 경험할 수 있는 실습 과정이 부족하고, 또한 현장 운전원들의 교육\n이행 상황을 점검하는 관리자 관찰 프로그램 역시 포함되어 있지 않음. 또한\n비정상 및 비상사고에 대비한 도상 훈련을 실시하고 있으나, 금번 사건에서의\n발전소 정지 절차와 관련된 도상 훈련을 실시하지 않는 것으로 확인됨."
        },
        {
          "para_id": "ROOT-013-p013-06",
          "header": "[ROOT-013-p013-06] (PDF 13쪽 · 인쇄 12쪽 · §3.2.1.5)",
          "quote": "절차서 검토 등 추가 원인 분석결과 교육시간, 과목 등 프로그램의 구성은\n구비되어 있으나,\n- 운전원 기본수칙의 체화를 위한 활동이 미흡하였고, 현장운전원들의 교육",
          "paragraph_text": "절차서 검토 등 추가 원인 분석결과 교육시간, 과목 등 프로그램의 구성은\n구비되어 있으나,\n- 운전원 기본수칙의 체화를 위한 활동이 미흡하였고, 현장운전원들의 교육"
        },
        {
          "para_id": "ROOT-013-p013-07",
          "header": "[ROOT-013-p013-07] (PDF 13쪽 · 인쇄 12쪽 · §3.2.1.5)",
          "quote": "내용에 발전소 현장을 대상으로 하는 실습 과정이 미흡하였으며,\n- 종합운전절차서에 관련 절차에 따른 사항이 아닌 밸브조작에 대해 2인 1조",
          "paragraph_text": "내용에 발전소 현장을 대상으로 하는 실습 과정이 미흡하였으며,\n- 종합운전절차서에 관련 절차에 따른 사항이 아닌 밸브조작에 대해 2인 1조"
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-013-p010-04",
          "header": "[ROOT-013-p010-04] (PDF 10쪽 · 인쇄 9쪽 · §3.2.1.1)",
          "quote": "주제어실과 동일한 환경에서 실습을 할 수 있는 시뮬레이터 실습 과정이 포함\n되어 있음. 또한 업무 수행자의 업무행위를 관찰하는 관리자 관찰(표준안전\n-1013) 절차에는 다양한 관찰 방법 중 시뮬레이터 실습시 점검이 포함되어",
          "paragraph_text": "주제어실과 동일한 환경에서 실습을 할 수 있는 시뮬레이터 실습 과정이 포함\n되어 있음. 또한 업무 수행자의 업무행위를 관찰하는 관리자 관찰(표준안전\n-1013) 절차에는 다양한 관찰 방법 중 시뮬레이터 실습시 점검이 포함되어"
        },
        {
          "para_id": "ROOT-013-p010-05",
          "header": "[ROOT-013-p010-05] (PDF 10쪽 · 인쇄 9쪽 · §3.2.1.1)",
          "quote": "있어, 주제어실 운전원들의 교육 이행 상황을 평가할 수 있으며, 이를 통해\n인적오류를 예방하고 불합리한 작업 관행을 개선할 수 있는 기회가 존재함.\n- 반면, 현장 운전원들의 재교육과정(반기별 1회) 교육 프로그램에는 현장에",
          "paragraph_text": "있어, 주제어실 운전원들의 교육 이행 상황을 평가할 수 있으며, 이를 통해\n인적오류를 예방하고 불합리한 작업 관행을 개선할 수 있는 기회가 존재함.\n- 반면, 현장 운전원들의 재교육과정(반기별 1회) 교육 프로그램에는 현장에"
        }
      ]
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
      "attribute": "PI2",
      "attribute_name": "문제 평가",
      "attribute_definition": "문제에 대한 원인분석 및 시정조치를 원자력안전의 중요도에 맞게 철저히 평가한다.",
      "principle": "PI",
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-013-p013-10",
          "header": "[ROOT-013-p013-10] (PDF 13쪽 · 인쇄 12쪽 · §3.2.1.5)",
          "quote": "○ 사건조사팀은 인적오류로 인한 사건이 발생함에 따라 원전운영자에게 과거\n발생한 인적사건에 대해 수행된 재발방지대책의 유효성을 검토하여 금번 사건의\n재발방지대책 마련에 반영하도록 요구하였다. 이에 따라 원전운영자는 최근 10\n년간 보고대상 사건 중 인적실수로 분류된 보고대상사건 총 22건 중 밸브,\n차단기 오조작에 의한 6건의 사건에서 도출된 세부 재발방지대책 28건에\n대한 유효성을 평가한 결과 다음 3가지 유형의 항목(운전원 교육강화, 운전원\n수칙 제정 및 시행, 오조작 과도상태 유발가능 밸브에 대한 운영관리 강화)\n에서 미흡한 점이 있었던 것으로 제시하였다.\n- 12 -",
          "paragraph_text": "○ 사건조사팀은 인적오류로 인한 사건이 발생함에 따라 원전운영자에게 과거\n발생한 인적사건에 대해 수행된 재발방지대책의 유효성을 검토하여 금번 사건의\n재발방지대책 마련에 반영하도록 요구하였다. 이에 따라 원전운영자는 최근 10\n년간 보고대상 사건 중 인적실수로 분류된 보고대상사건 총 22건 중 밸브,\n차단기 오조작에 의한 6건의 사건에서 도출된 세부 재발방지대책 28건에\n대한 유효성을 평가한 결과 다음 3가지 유형의 항목(운전원 교육강화, 운전원\n수칙 제정 및 시행, 오조작 과도상태 유발가능 밸브에 대한 운영관리 강화)\n에서 미흡한 점이 있었던 것으로 제시하였다.\n- 12 -"
        },
        {
          "para_id": "ROOT-013-p014-05",
          "header": "[ROOT-013-p014-05] (PDF 14쪽 · 인쇄 13쪽 · §3.2.1.5)",
          "quote": "(13.07.05.) 사건 후속조치로 복수기 진공파괴 유발기기에 대한 식별을 강화\n하고 잠금장치를 수행하는 개선조치가 전파되었음. 그러나 점검이 관련 기기\n로만 국한되어 중수누설 발생가능 밸브에 대한 잠금장치 등의 운영관리가\n미흡하였던 것으로 파악됨",
          "paragraph_text": "(13.07.05.) 사건 후속조치로 복수기 진공파괴 유발기기에 대한 식별을 강화\n하고 잠금장치를 수행하는 개선조치가 전파되었음. 그러나 점검이 관련 기기\n로만 국한되어 중수누설 발생가능 밸브에 대한 잠금장치 등의 운영관리가\n미흡하였던 것으로 파악됨"
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-013-p014-06",
          "header": "[ROOT-013-p014-06] (PDF 14쪽 · 인쇄 13쪽 · §3.2.1.5)",
          "quote": "☞ 사건조사팀은 상기 분석에서의 검토대상, 재발방지대책 분류 및 검토 등의 내용을\n확인하여 원전운영자의 유효성평가결과가 적절한 것으로 판단한다. 원전운영자는\n상기 파악된 미흡사항에 대하여 다음과 같이 개선방안을 제시하였다.\n- (교육방식 강화) 주제어실 운전원과 현장운전원 합동 시뮬레이터 실습시\n인적오류예방기법 및 운전원 기본수칙 코칭 강화, 현장운전원 직무교육시\n계통 교육 외에 기기위치, 기기조작시 유의사항 등에 대한 교육, 운전원 기본\n수칙(운전행위 표준지침) 교육강화(년 1회에서 3회) 등\n- (최초 수행업무 감시강화) 작업전회의 점검표에서 최초 운전직무 수행여부를\n확인하여 최초 운전직무 수행시 단독 수행금지\n- (과도상태 유발밸브 관리강화) 목록 재검토 및 현장 잠금장치 추가 설치\n3.2.3\n중수수집계통 스트레이너 이물질 영향 검토",
          "paragraph_text": "☞ 사건조사팀은 상기 분석에서의 검토대상, 재발방지대책 분류 및 검토 등의 내용을\n확인하여 원전운영자의 유효성평가결과가 적절한 것으로 판단한다. 원전운영자는\n상기 파악된 미흡사항에 대하여 다음과 같이 개선방안을 제시하였다.\n- (교육방식 강화) 주제어실 운전원과 현장운전원 합동 시뮬레이터 실습시\n인적오류예방기법 및 운전원 기본수칙 코칭 강화, 현장운전원 직무교육시\n계통 교육 외에 기기위치, 기기조작시 유의사항 등에 대한 교육, 운전원 기본\n수칙(운전행위 표준지침) 교육강화(년 1회에서 3회) 등\n- (최초 수행업무 감시강화) 작업전회의 점검표에서 최초 운전직무 수행여부를\n확인하여 최초 운전직무 수행시 단독 수행금지\n- (과도상태 유발밸브 관리강화) 목록 재검토 및 현장 잠금장치 추가 설치\n3.2.3\n중수수집계통 스트레이너 이물질 영향 검토"
        }
      ]
    },
    {
      "attribute": "PI3",
      "attribute_name": "문제 해결",
      "attribute_definition": "원자력안전에 대한 문제를 중요도에 따라 시의 적절하고 효과적으로 조치한다.",
      "principle": "PI",
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-013-p013-10",
          "header": "[ROOT-013-p013-10] (PDF 13쪽 · 인쇄 12쪽 · §3.2.1.5)",
          "quote": "○ 사건조사팀은 인적오류로 인한 사건이 발생함에 따라 원전운영자에게 과거\n발생한 인적사건에 대해 수행된 재발방지대책의 유효성을 검토하여 금번 사건의\n재발방지대책 마련에 반영하도록 요구하였다. 이에 따라 원전운영자는 최근 10\n년간 보고대상 사건 중 인적실수로 분류된 보고대상사건 총 22건 중 밸브,\n차단기 오조작에 의한 6건의 사건에서 도출된 세부 재발방지대책 28건에\n대한 유효성을 평가한 결과 다음 3가지 유형의 항목(운전원 교육강화, 운전원\n수칙 제정 및 시행, 오조작 과도상태 유발가능 밸브에 대한 운영관리 강화)\n에서 미흡한 점이 있었던 것으로 제시하였다.\n- 12 -",
          "paragraph_text": "○ 사건조사팀은 인적오류로 인한 사건이 발생함에 따라 원전운영자에게 과거\n발생한 인적사건에 대해 수행된 재발방지대책의 유효성을 검토하여 금번 사건의\n재발방지대책 마련에 반영하도록 요구하였다. 이에 따라 원전운영자는 최근 10\n년간 보고대상 사건 중 인적실수로 분류된 보고대상사건 총 22건 중 밸브,\n차단기 오조작에 의한 6건의 사건에서 도출된 세부 재발방지대책 28건에\n대한 유효성을 평가한 결과 다음 3가지 유형의 항목(운전원 교육강화, 운전원\n수칙 제정 및 시행, 오조작 과도상태 유발가능 밸브에 대한 운영관리 강화)\n에서 미흡한 점이 있었던 것으로 제시하였다.\n- 12 -"
        },
        {
          "para_id": "ROOT-013-p014-03",
          "header": "[ROOT-013-p014-03] (PDF 14쪽 · 인쇄 13쪽 · §3.2.1.5)",
          "quote": "(‘13.07.05.) 사건에서 도출된 운전원 교육강화 관련 후속조치를 이행함. 이\n행된 내용은 사건사례 전파교육, 인적오류예방기법 교육을 수행하였으나\n일방적인 이론 강의와 개인학습의 형태로 진행되었고 현장운전원을 대상으\n로 한 실습(예: 시뮬레이터 교육 또는 현장 도상훈련 등)이 포함되지 않아\n교육의 실효성 확보하기 어려웠던 것으로 평가됨.\n- (운전원 수칙 제정 및 시행) 한울5호기(‘13.07.05.) 사건 후속조치로 운전원",
          "paragraph_text": "(‘13.07.05.) 사건에서 도출된 운전원 교육강화 관련 후속조치를 이행함. 이\n행된 내용은 사건사례 전파교육, 인적오류예방기법 교육을 수행하였으나\n일방적인 이론 강의와 개인학습의 형태로 진행되었고 현장운전원을 대상으\n로 한 실습(예: 시뮬레이터 교육 또는 현장 도상훈련 등)이 포함되지 않아\n교육의 실효성 확보하기 어려웠던 것으로 평가됨.\n- (운전원 수칙 제정 및 시행) 한울5호기(‘13.07.05.) 사건 후속조치로 운전원"
        },
        {
          "para_id": "ROOT-013-p014-04",
          "header": "[ROOT-013-p014-04] (PDF 14쪽 · 인쇄 13쪽 · §3.2.1.5)",
          "quote": "기본수칙을 개발하여 전사에 배부하였고 월성 2발전소에서는 발전팀별로\n년간 2회(1회 1시간) 교육을 실시하였으나, 종사자별로 이를 이해하고 습득하는\n정도가 다를 수 있었던 것으로 평가됨\n-\n(\n오조작 과도상태\n유발가능 밸브에\n대한 운영관리\n강화) 한울5호기",
          "paragraph_text": "기본수칙을 개발하여 전사에 배부하였고 월성 2발전소에서는 발전팀별로\n년간 2회(1회 1시간) 교육을 실시하였으나, 종사자별로 이를 이해하고 습득하는\n정도가 다를 수 있었던 것으로 평가됨\n-\n(\n오조작 과도상태\n유발가능 밸브에\n대한 운영관리\n강화) 한울5호기"
        },
        {
          "para_id": "ROOT-013-p014-05",
          "header": "[ROOT-013-p014-05] (PDF 14쪽 · 인쇄 13쪽 · §3.2.1.5)",
          "quote": "(13.07.05.) 사건 후속조치로 복수기 진공파괴 유발기기에 대한 식별을 강화\n하고 잠금장치를 수행하는 개선조치가 전파되었음. 그러나 점검이 관련 기기\n로만 국한되어 중수누설 발생가능 밸브에 대한 잠금장치 등의 운영관리가\n미흡하였던 것으로 파악됨",
          "paragraph_text": "(13.07.05.) 사건 후속조치로 복수기 진공파괴 유발기기에 대한 식별을 강화\n하고 잠금장치를 수행하는 개선조치가 전파되었음. 그러나 점검이 관련 기기\n로만 국한되어 중수누설 발생가능 밸브에 대한 잠금장치 등의 운영관리가\n미흡하였던 것으로 파악됨"
        }
      ],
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
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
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
          "para_id": "ROOT-013-p011-08",
          "header": "[ROOT-013-p011-08] (PDF 11쪽 · 인쇄 10쪽 · §3.2.1.2)",
          "quote": "표시 관리지침)에 따라 관리되고 있으나 V14 밸브는 밸브 명패가 설치되지\n않았고, 해당 지침에 따라 관리(명패부착)되지 않았음을 확인함.\n- 월성 2발전소는 설비 담당부서별 책임구역 점검 시 명패를 점검하나 이는",
          "paragraph_text": "표시 관리지침)에 따라 관리되고 있으나 V14 밸브는 밸브 명패가 설치되지\n않았고, 해당 지침에 따라 관리(명패부착)되지 않았음을 확인함.\n- 월성 2발전소는 설비 담당부서별 책임구역 점검 시 명패를 점검하나 이는"
        },
        {
          "para_id": "ROOT-013-p011-09",
          "header": "[ROOT-013-p011-09] (PDF 11쪽 · 인쇄 10쪽 · §3.2.1.2)",
          "quote": "기기의 운전상태 또는 외관점검에 초점을 맞춘 방식이므로 명패 부재 여부\n까지 확인하지는 않았음. 실제 4주기 계획예방정비마다 V14 밸브의 동작 및\n육안 점검이 수행되었으나 명패 확인 여부에 대한 기록은 확인되지 않음.",
          "paragraph_text": "기기의 운전상태 또는 외관점검에 초점을 맞춘 방식이므로 명패 부재 여부\n까지 확인하지는 않았음. 실제 4주기 계획예방정비마다 V14 밸브의 동작 및\n육안 점검이 수행되었으나 명패 확인 여부에 대한 기록은 확인되지 않음."
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-013-p006-07",
          "header": "[ROOT-013-p006-07] (PDF 6쪽 · 인쇄 5쪽 · §사건요약)",
          "quote": "통 감압 및 냉각을 수행 중이었다. 18:35분경 가압기 격리 운전절차 수행 단\n계에 진입하여, RO차장은 첫번째 조치로 현장운전원에게 가압기 격리밸브\n(3332-MV1, MV2)의 균압밸브(3332-V19, V20) 열림 상태 확인을 지시하였다.\n- 이에 따라, 현장운전원은 가압기 격리밸브 균압밸브가 위치한 원자로건물 5층\n해당 구역으로 이동하여 먼저 V20 밸브를 찾아 30% 정도만 개방된 것을 확인\n하였고, 이후 V19 밸브를 찾으려고 하여 물리적 형상이 유사한 밸브(실제\n3332-V14 밸브)를 발견하였으나 밸브 명패는 없음을 인지함.\n※ V19/20 밸브가 위치한 지역은 고방사선구역으로 출입구 시건 장치가 별도로 설치\n되어 있어, 정상운전 중 출입하지 않음. 현장운전원은 인지한 밸브가 V20 밸브와\n대칭위치에 있고, 형태가 유사하였으며, V14 밸브에 건설시 부착된 명패는 확인하지\n못한 것으로 진술함(사건발생 후 확인 결과 V14 밸브에는 건설 당시 명패가 붙어\n있었음을 확인함. 건설 명패는 명패에 표기된 밸브번호 식별이 용이하지 않으며,\n운영단계 명패와는 상이함)",
          "paragraph_text": "통 감압 및 냉각을 수행 중이었다. 18:35분경 가압기 격리 운전절차 수행 단\n계에 진입하여, RO차장은 첫번째 조치로 현장운전원에게 가압기 격리밸브\n(3332-MV1, MV2)의 균압밸브(3332-V19, V20) 열림 상태 확인을 지시하였다.\n- 이에 따라, 현장운전원은 가압기 격리밸브 균압밸브가 위치한 원자로건물 5층\n해당 구역으로 이동하여 먼저 V20 밸브를 찾아 30% 정도만 개방된 것을 확인\n하였고, 이후 V19 밸브를 찾으려고 하여 물리적 형상이 유사한 밸브(실제\n3332-V14 밸브)를 발견하였으나 밸브 명패는 없음을 인지함.\n※ V19/20 밸브가 위치한 지역은 고방사선구역으로 출입구 시건 장치가 별도로 설치\n되어 있어, 정상운전 중 출입하지 않음. 현장운전원은 인지한 밸브가 V20 밸브와\n대칭위치에 있고, 형태가 유사하였으며, V14 밸브에 건설시 부착된 명패는 확인하지\n못한 것으로 진술함(사건발생 후 확인 결과 V14 밸브에는 건설 당시 명패가 붙어\n있었음을 확인함. 건설 명패는 명패에 표기된 밸브번호 식별이 용이하지 않으며,\n운영단계 명패와는 상이함)"
        }
      ]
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
          "para_id": "ROOT-013-p011-08",
          "header": "[ROOT-013-p011-08] (PDF 11쪽 · 인쇄 10쪽 · §3.2.1.2)",
          "quote": "표시 관리지침)에 따라 관리되고 있으나 V14 밸브는 밸브 명패가 설치되지\n않았고, 해당 지침에 따라 관리(명패부착)되지 않았음을 확인함.\n- 월성 2발전소는 설비 담당부서별 책임구역 점검 시 명패를 점검하나 이는",
          "paragraph_text": "표시 관리지침)에 따라 관리되고 있으나 V14 밸브는 밸브 명패가 설치되지\n않았고, 해당 지침에 따라 관리(명패부착)되지 않았음을 확인함.\n- 월성 2발전소는 설비 담당부서별 책임구역 점검 시 명패를 점검하나 이는"
        },
        {
          "para_id": "ROOT-013-p010-02",
          "header": "[ROOT-013-p010-02] (PDF 10쪽 · 인쇄 9쪽 · §3.2.1.1)",
          "quote": "상황(밸브의 상태가 정상상태와 다름)에서 의문을 갖는 태도가 부족하였\n고, RO차장의 경우 해당 밸브상태가 정상상태(열림)와 불일치(닫혀있음)하\n다는 보고받았음에도 의문을 갖는 태도가 부족하였음.\n- (RO차장 및 현장운전원, 불확실시 중지 미흡) : 명패가 없는 밸브의 조작 시\n불확실성이 존재하나 작업을 중단하지 않았음.",
          "paragraph_text": "상황(밸브의 상태가 정상상태와 다름)에서 의문을 갖는 태도가 부족하였\n고, RO차장의 경우 해당 밸브상태가 정상상태(열림)와 불일치(닫혀있음)하\n다는 보고받았음에도 의문을 갖는 태도가 부족하였음.\n- (RO차장 및 현장운전원, 불확실시 중지 미흡) : 명패가 없는 밸브의 조작 시\n불확실성이 존재하나 작업을 중단하지 않았음."
        },
        {
          "para_id": "ROOT-013-p012-02",
          "header": "[ROOT-013-p012-02] (PDF 12쪽 · 인쇄 11쪽 · §3.2.1.3)",
          "quote": "없는 경우 즉시 발전팀장에게 보고” 할 것을 명시하고 있으나, 사건 당시\n이 지침이 준수되지 않았음.",
          "paragraph_text": "없는 경우 즉시 발전팀장에게 보고” 할 것을 명시하고 있으나, 사건 당시\n이 지침이 준수되지 않았음."
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-013-p019-07",
          "header": "[ROOT-013-p019-07] (PDF 19쪽 · 인쇄 18쪽 · §1.37)",
          "quote": "☞ 사건조사팀은 누설된 원자로냉각재의 회수조치 과정에 대해 검토한 결과,\n사전 점검을 통해 작업조를 구성하고 회수도구와 방호 장비를 구비한 후\n방사선안전관리 작업허가서 (SRWP) 검토와 발급을 통해 방사선안전관리\n요원의 감독하에 회수작업이 수행되었음을 확인하여 필요한 일련의 조치를\n적절하게 수행한 것으로 판단한다.\n3.4\n․외 방사선 영향 및 환경영향 확인\n소내",
          "paragraph_text": "☞ 사건조사팀은 누설된 원자로냉각재의 회수조치 과정에 대해 검토한 결과,\n사전 점검을 통해 작업조를 구성하고 회수도구와 방호 장비를 구비한 후\n방사선안전관리 작업허가서 (SRWP) 검토와 발급을 통해 방사선안전관리\n요원의 감독하에 회수작업이 수행되었음을 확인하여 필요한 일련의 조치를\n적절하게 수행한 것으로 판단한다.\n3.4\n․외 방사선 영향 및 환경영향 확인\n소내"
        }
      ]
    }
  ]
}
```
