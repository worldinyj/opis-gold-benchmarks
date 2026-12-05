# ROOT-024 감사 전달 안내

이 파일 하나에 정본 감사 프롬프트, 출력 스키마, 해당 사건의 블라인드 입력이 모두 포함되어 있습니다.
ChatGPT 이외의 모델을 사용하는 새 대화에서 이 파일 하나만 전달하세요. 해당 사건을 독립 분석했던 기존 대화는 사용하지 마세요.

결과는 아래 출력 스키마의 JSON 객체 하나로 작성하고 파일명을 **ROOT-024.s5b_audit.json**으로 저장해 주세요.
최상위 필드는 `auditor_mode`, `items` 두 개입니다. `case_id`, `model`, `s5a_deterministic` 또는 `s5b_blind_audit` 감싸기를 추가하지 않습니다.
파일명으로 사건을 식별합니다. `auditor_mode`에는 실제 감사 모델명과 독립 블라인드 감사임을 적습니다.
입력 속성 **39개**를 제공 순서대로 빠짐없이 반환하고 `original_decision`은 입력 `decision`을 그대로 복사합니다.
기존 판정의 유지 여부는 `suggested_decision`과 `route`에 기록하세요. 원저자의 사유는 제공되지 않으므로 그 의도를 추정해 사실처럼 쓰지 않습니다.
부분 응답이나 잘린 JSON을 완성 결과로 제출하지 마세요. 결과를 나눠 작성해야 했다면 같은 사건의 항목을 모두 모아 한 JSON으로 완성해 반환하세요.
감사 결과가 모두 pass여도 전문가 승인·배포 상태는 `approved=false`, `can_ship=false`로 유지됩니다. 이 두 상태는 관리 정보이며 반환 스키마 밖의 키로 추가하지 않습니다.

이후 내용은 기존 전달 파일에서 가져온 정본 지침·스키마·블라인드 입력입니다.

# ROOT-024 독립 블라인드 감사 요청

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
  "case_id": "ROOT-024",
  "model": "chatgpt",
  "blind_policy": "original reason and cause_ids intentionally stripped",
  "item_count": 39,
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
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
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
      "decision": "insufficient",
      "basis": "not_covered",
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
      "basis": "not_covered",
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
      "basis": "not_covered",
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
          "para_id": "ROOT-024-p009-02",
          "header": "[ROOT-024-p009-02] (PDF 9쪽 · 인쇄 7쪽 · §사건요약)",
          "quote": "1) RCS 압력감소시 초기대응 미흡\n○ 운전원의 주요조치 : RCS 압력감소시 평소의 계통지식에 의한 조치 수행\n- RCS 압력 감소(155→153.3 bar) 인지 후, 주제어실 경보창 및 위치지시\n기를 통해 가압기 살수밸브(RCP-001VP)가 비정상적으로 완전 개방되었\n음을 확인(15시 37분)\n- 운전원은 비정상적인 압력 감소를 차단하기 위하여 개방 고착된 살수\n밸브와 연결된 원자로냉각재펌프(RCP-003PO)를 정지(15시 40분)\n○ 문제점\n- RCS 압력 비정상 감소를 대비한 비정상절차서가 없어, 운전원의 초기대응\n이 적절하지 못하였고, 유사 과도현상 발생에 대비한 교육훈련이 적절치 못\n하여 운전원은 RCP-003PO 정지로 압력과도현상이 종료될 것이라 판단하였음. - 이는 비정상상황(RCS 압력감소) 대처를 위한 비정상운전절차서 미수립\n및 관련 교육훈련 부적절로 인해 발생한 것으로 판단함. 참고 2 : 울진 1,2호기 비상운전절차서 기술배경서(부적절한 안전주입) 중 관련 내용",
          "paragraph_text": "1) RCS 압력감소시 초기대응 미흡\n○ 운전원의 주요조치 : RCS 압력감소시 평소의 계통지식에 의한 조치 수행\n- RCS 압력 감소(155→153.3 bar) 인지 후, 주제어실 경보창 및 위치지시\n기를 통해 가압기 살수밸브(RCP-001VP)가 비정상적으로 완전 개방되었\n음을 확인(15시 37분)\n- 운전원은 비정상적인 압력 감소를 차단하기 위하여 개방 고착된 살수\n밸브와 연결된 원자로냉각재펌프(RCP-003PO)를 정지(15시 40분)\n○ 문제점\n- RCS 압력 비정상 감소를 대비한 비정상절차서가 없어, 운전원의 초기대응\n이 적절하지 못하였고, 유사 과도현상 발생에 대비한 교육훈련이 적절치 못\n하여 운전원은 RCP-003PO 정지로 압력과도현상이 종료될 것이라 판단하였음. - 이는 비정상상황(RCS 압력감소) 대처를 위한 비정상운전절차서 미수립\n및 관련 교육훈련 부적절로 인해 발생한 것으로 판단함. 참고 2 : 울진 1,2호기 비상운전절차서 기술배경서(부적절한 안전주입) 중 관련 내용"
        },
        {
          "para_id": "ROOT-024-p010-04",
          "header": "[ROOT-024-p010-04] (PDF 10쪽 · 인쇄 8쪽 · §사건요약)",
          "quote": "- 이는 보수적인 운전과 관련하여 안전문화 결여 등의 원인에 의해 발생\n한 것으로 판단함.\n3) 안전주입 수동차단\n○ 운전원의 주요조치 : 안전주입 발생시의 부수적 문제(가압기 만수위 등)를\n고려, 안전주입신호를 임의로 차단\n- RCS 압력이 감소하는 과정에서 운전원은 고장 개방된 살수밸브와 연결\n된 배관측 RCP(RCP-003PO) 1대만 정지하면 압력감소를 종료시킬 수\n있을 것이라 판단하여, 혹시 발생할 수 있는 안전주입을 차단하기 위해\n안전주입신호를 임의로 차단함(15시 41분)\n○ 문제점\n- 안전주입 등 공학적안전설비의 작동 차단은 절차서(비상운전절차서)에\n따라 수행되어야 하는 조치임에도 불구하고, 운전원의 임의적인 판단에\n따라 안전주입신호를 차단함. 공학적안전설비의 인위적인 차단은 발전\n소 설계 및 운전단계에서의 해석범위를 초과하는 것임.\n- 이는 안전문화 결여, 관련 비정상 대응절차 미수립, 과도상태에 대한\n적절한 교육 미실시, 훈련용 모의제어반 오류의 원인에 의해 발생한 것\n으로 판단하며, 운영기술지침서 16.3(보호설정치), 16.3.1(보호동작설정\n치)를 위반한 사항임.\n- 8 -",
          "paragraph_text": "- 이는 보수적인 운전과 관련하여 안전문화 결여 등의 원인에 의해 발생\n한 것으로 판단함.\n3) 안전주입 수동차단\n○ 운전원의 주요조치 : 안전주입 발생시의 부수적 문제(가압기 만수위 등)를\n고려, 안전주입신호를 임의로 차단\n- RCS 압력이 감소하는 과정에서 운전원은 고장 개방된 살수밸브와 연결\n된 배관측 RCP(RCP-003PO) 1대만 정지하면 압력감소를 종료시킬 수\n있을 것이라 판단하여, 혹시 발생할 수 있는 안전주입을 차단하기 위해\n안전주입신호를 임의로 차단함(15시 41분)\n○ 문제점\n- 안전주입 등 공학적안전설비의 작동 차단은 절차서(비상운전절차서)에\n따라 수행되어야 하는 조치임에도 불구하고, 운전원의 임의적인 판단에\n따라 안전주입신호를 차단함. 공학적안전설비의 인위적인 차단은 발전\n소 설계 및 운전단계에서의 해석범위를 초과하는 것임.\n- 이는 안전문화 결여, 관련 비정상 대응절차 미수립, 과도상태에 대한\n적절한 교육 미실시, 훈련용 모의제어반 오류의 원인에 의해 발생한 것\n으로 판단하며, 운영기술지침서 16.3(보호설정치), 16.3.1(보호동작설정\n치)를 위반한 사항임.\n- 8 -"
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
          "para_id": "ROOT-024-p010-01",
          "header": "[ROOT-024-p010-01] (PDF 10쪽 · 인쇄 8쪽 · §사건요약)",
          "quote": "2) 원자로보호계통을 통한 원자로정지 미실시\n○ 운전원의 주요조치 : RCS 압력의 비정상 감소상태에서 일부 제어봉을 통한\n미임계 진입 조치 수행(15시 40분)\n○ 문제점\n- 운전원은 RCS 압력의 비정상 감소상태에서 우선적으로 노심보호를 위\n해 원자로보호계통을 수동으로 즉각 동작시켜 모든 제어봉을 노심내로\n삽입해야 함에도 불구하고, 제어봉 수동 삽입을 통한 제어정지를 실시\n함으로써 정지가 지연됨",
          "paragraph_text": "2) 원자로보호계통을 통한 원자로정지 미실시\n○ 운전원의 주요조치 : RCS 압력의 비정상 감소상태에서 일부 제어봉을 통한\n미임계 진입 조치 수행(15시 40분)\n○ 문제점\n- 운전원은 RCS 압력의 비정상 감소상태에서 우선적으로 노심보호를 위\n해 원자로보호계통을 수동으로 즉각 동작시켜 모든 제어봉을 노심내로\n삽입해야 함에도 불구하고, 제어봉 수동 삽입을 통한 제어정지를 실시\n함으로써 정지가 지연됨"
        },
        {
          "para_id": "ROOT-024-p010-04",
          "header": "[ROOT-024-p010-04] (PDF 10쪽 · 인쇄 8쪽 · §사건요약)",
          "quote": "- 이는 보수적인 운전과 관련하여 안전문화 결여 등의 원인에 의해 발생\n한 것으로 판단함.\n3) 안전주입 수동차단\n○ 운전원의 주요조치 : 안전주입 발생시의 부수적 문제(가압기 만수위 등)를\n고려, 안전주입신호를 임의로 차단\n- RCS 압력이 감소하는 과정에서 운전원은 고장 개방된 살수밸브와 연결\n된 배관측 RCP(RCP-003PO) 1대만 정지하면 압력감소를 종료시킬 수\n있을 것이라 판단하여, 혹시 발생할 수 있는 안전주입을 차단하기 위해\n안전주입신호를 임의로 차단함(15시 41분)\n○ 문제점\n- 안전주입 등 공학적안전설비의 작동 차단은 절차서(비상운전절차서)에\n따라 수행되어야 하는 조치임에도 불구하고, 운전원의 임의적인 판단에\n따라 안전주입신호를 차단함. 공학적안전설비의 인위적인 차단은 발전\n소 설계 및 운전단계에서의 해석범위를 초과하는 것임.\n- 이는 안전문화 결여, 관련 비정상 대응절차 미수립, 과도상태에 대한\n적절한 교육 미실시, 훈련용 모의제어반 오류의 원인에 의해 발생한 것\n으로 판단하며, 운영기술지침서 16.3(보호설정치), 16.3.1(보호동작설정\n치)를 위반한 사항임.\n- 8 -",
          "paragraph_text": "- 이는 보수적인 운전과 관련하여 안전문화 결여 등의 원인에 의해 발생\n한 것으로 판단함.\n3) 안전주입 수동차단\n○ 운전원의 주요조치 : 안전주입 발생시의 부수적 문제(가압기 만수위 등)를\n고려, 안전주입신호를 임의로 차단\n- RCS 압력이 감소하는 과정에서 운전원은 고장 개방된 살수밸브와 연결\n된 배관측 RCP(RCP-003PO) 1대만 정지하면 압력감소를 종료시킬 수\n있을 것이라 판단하여, 혹시 발생할 수 있는 안전주입을 차단하기 위해\n안전주입신호를 임의로 차단함(15시 41분)\n○ 문제점\n- 안전주입 등 공학적안전설비의 작동 차단은 절차서(비상운전절차서)에\n따라 수행되어야 하는 조치임에도 불구하고, 운전원의 임의적인 판단에\n따라 안전주입신호를 차단함. 공학적안전설비의 인위적인 차단은 발전\n소 설계 및 운전단계에서의 해석범위를 초과하는 것임.\n- 이는 안전문화 결여, 관련 비정상 대응절차 미수립, 과도상태에 대한\n적절한 교육 미실시, 훈련용 모의제어반 오류의 원인에 의해 발생한 것\n으로 판단하며, 운영기술지침서 16.3(보호설정치), 16.3.1(보호동작설정\n치)를 위반한 사항임.\n- 8 -"
        },
        {
          "para_id": "ROOT-024-p011-01",
          "header": "[ROOT-024-p011-01] (PDF 11쪽 · 인쇄 9쪽 · §사건요약)",
          "quote": "4) 수동 안전주입 미실시\n○ 운전원의 주요조치 : 가압기 저-저 압력에 의한 안전주입 작동설정치 도\n달시 수동 작동조치 미수행\n- RCS 압력이 계속 감소하여 가압기 저-저 압력에 의한 안전주입 작동\n설정치(118.7 bar)에 도달하였으나, 운전원은 수동 안전주입 작동을 수행\n하지 않았음(15시 47분)\n○ 문제점\n- 운전원의 조치에도 불구하고 RCS 압력이 계속 감소하여, 결국 안전주입\n작동 설정치 이하까지 감소하였으나 수동 안전주입을 실시하지 않았음.\n- 이는 안전문화 결여, 계통 및 과도현상 이해 부족 등의 원인에 의해 발생한\n것으로 판단하며, 운영기술지침서의 제36조(수동 안전주입)를 위반한 사항임.\n5) RCP 정지/기동 오류\n○ 운전원의 주요조치 : 비정상 살수유량 증가를 종료시키기 위한 RCP 정지\n/기동 조치 수행\n- 최초 RCP-003PO를 정지(15시 40분)하고, 약 9분 후 살수유량 차단과\n관련이 없는 RCP-002PO를 정지(15시49분)함.\n- 이후 약 5분이 경과한 후에 RCP-002PO를 기동하고, RCP-001PO를 정\n지(15시 54분) 함.\n○ 문제점\n- <그림 3>과 같이 울진 1,2호기 간의 설계차이가 있음에도 불구하고 이를\n명확히 구분하는 절차, 훈련 등이 실시되지 않았으며,",
          "paragraph_text": "4) 수동 안전주입 미실시\n○ 운전원의 주요조치 : 가압기 저-저 압력에 의한 안전주입 작동설정치 도\n달시 수동 작동조치 미수행\n- RCS 압력이 계속 감소하여 가압기 저-저 압력에 의한 안전주입 작동\n설정치(118.7 bar)에 도달하였으나, 운전원은 수동 안전주입 작동을 수행\n하지 않았음(15시 47분)\n○ 문제점\n- 운전원의 조치에도 불구하고 RCS 압력이 계속 감소하여, 결국 안전주입\n작동 설정치 이하까지 감소하였으나 수동 안전주입을 실시하지 않았음.\n- 이는 안전문화 결여, 계통 및 과도현상 이해 부족 등의 원인에 의해 발생한\n것으로 판단하며, 운영기술지침서의 제36조(수동 안전주입)를 위반한 사항임.\n5) RCP 정지/기동 오류\n○ 운전원의 주요조치 : 비정상 살수유량 증가를 종료시키기 위한 RCP 정지\n/기동 조치 수행\n- 최초 RCP-003PO를 정지(15시 40분)하고, 약 9분 후 살수유량 차단과\n관련이 없는 RCP-002PO를 정지(15시49분)함.\n- 이후 약 5분이 경과한 후에 RCP-002PO를 기동하고, RCP-001PO를 정\n지(15시 54분) 함.\n○ 문제점\n- <그림 3>과 같이 울진 1,2호기 간의 설계차이가 있음에도 불구하고 이를\n명확히 구분하는 절차, 훈련 등이 실시되지 않았으며,"
        },
        {
          "para_id": "ROOT-024-p013-02",
          "header": "[ROOT-024-p013-02] (PDF 13쪽 · 인쇄 11쪽 · §사건요약)",
          "quote": "4. 안전성 평가\n가압기 살수밸브 정비 후 내부 부품의 불충분한 체결로 인해 원자로 출력\n상승 중 동 밸브의 고장개방이 발생하였으며, 이로 인해 RCS 압력 감소 과도\n현상이 발생한 사건이다. 또한, 과도현상 중 가압기 저-저 압력에 의한 안전주\n입신호를 인위적으로 차단하는 상황이 발생한 사건이다. 사건 대응과정에서 운전원 조치 오류 및 판단 오류로 인하여 과도현상 대응\n시간이 지연되었고, 원자로 수동정지 미실시 및 임의적인 안전주입 차단 등의\n문제점이 도출되었다. 원자로냉각재펌프 정지/기동 오류로 인해 원자로 압력\n과도현상을 완화하여 원자로를 안전한 상태로 유지하는 시간이 지연되었을 뿐\n만 아니라, 원자로 정지 미실시, 안전주입 임의 차단 및 설정치 이하에서 안전\n주입 미실시 등과 관련한 운전원의 임의적이고 의도적인 대응조치는 발전소의\n안전성 유지를 위한 안전원칙에 위배되어 운영기술지침서를 위반한 사항으로\n발전소 안전성에 잠재적인 영향이 있는 것으로 판단한다. 그러나 금번 사건으로 인해종사자 방사선 피폭이나 방사성 물질의 누출을\n없었다. 참고로, 국내의 경우 고리 2호기(1995년), 고리 4호기(1991년)에서 유사한 사건\n이 발생한 사례가 있었으며, 미국의 경우 Crystal River 3호기(1991. 12.",
          "paragraph_text": "4. 안전성 평가\n가압기 살수밸브 정비 후 내부 부품의 불충분한 체결로 인해 원자로 출력\n상승 중 동 밸브의 고장개방이 발생하였으며, 이로 인해 RCS 압력 감소 과도\n현상이 발생한 사건이다. 또한, 과도현상 중 가압기 저-저 압력에 의한 안전주\n입신호를 인위적으로 차단하는 상황이 발생한 사건이다. 사건 대응과정에서 운전원 조치 오류 및 판단 오류로 인하여 과도현상 대응\n시간이 지연되었고, 원자로 수동정지 미실시 및 임의적인 안전주입 차단 등의\n문제점이 도출되었다. 원자로냉각재펌프 정지/기동 오류로 인해 원자로 압력\n과도현상을 완화하여 원자로를 안전한 상태로 유지하는 시간이 지연되었을 뿐\n만 아니라, 원자로 정지 미실시, 안전주입 임의 차단 및 설정치 이하에서 안전\n주입 미실시 등과 관련한 운전원의 임의적이고 의도적인 대응조치는 발전소의\n안전성 유지를 위한 안전원칙에 위배되어 운영기술지침서를 위반한 사항으로\n발전소 안전성에 잠재적인 영향이 있는 것으로 판단한다. 그러나 금번 사건으로 인해종사자 방사선 피폭이나 방사성 물질의 누출을\n없었다. 참고로, 국내의 경우 고리 2호기(1995년), 고리 4호기(1991년)에서 유사한 사건\n이 발생한 사례가 있었으며, 미국의 경우 Crystal River 3호기(1991. 12."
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-024-p011-01",
          "header": "[ROOT-024-p011-01] (PDF 11쪽 · 인쇄 9쪽 · §사건요약)",
          "quote": "4) 수동 안전주입 미실시\n○ 운전원의 주요조치 : 가압기 저-저 압력에 의한 안전주입 작동설정치 도\n달시 수동 작동조치 미수행\n- RCS 압력이 계속 감소하여 가압기 저-저 압력에 의한 안전주입 작동\n설정치(118.7 bar)에 도달하였으나, 운전원은 수동 안전주입 작동을 수행\n하지 않았음(15시 47분)\n○ 문제점\n- 운전원의 조치에도 불구하고 RCS 압력이 계속 감소하여, 결국 안전주입\n작동 설정치 이하까지 감소하였으나 수동 안전주입을 실시하지 않았음.\n- 이는 안전문화 결여, 계통 및 과도현상 이해 부족 등의 원인에 의해 발생한\n것으로 판단하며, 운영기술지침서의 제36조(수동 안전주입)를 위반한 사항임.\n5) RCP 정지/기동 오류\n○ 운전원의 주요조치 : 비정상 살수유량 증가를 종료시키기 위한 RCP 정지\n/기동 조치 수행\n- 최초 RCP-003PO를 정지(15시 40분)하고, 약 9분 후 살수유량 차단과\n관련이 없는 RCP-002PO를 정지(15시49분)함.\n- 이후 약 5분이 경과한 후에 RCP-002PO를 기동하고, RCP-001PO를 정\n지(15시 54분) 함.\n○ 문제점\n- <그림 3>과 같이 울진 1,2호기 간의 설계차이가 있음에도 불구하고 이를\n명확히 구분하는 절차, 훈련 등이 실시되지 않았으며,",
          "paragraph_text": "4) 수동 안전주입 미실시\n○ 운전원의 주요조치 : 가압기 저-저 압력에 의한 안전주입 작동설정치 도\n달시 수동 작동조치 미수행\n- RCS 압력이 계속 감소하여 가압기 저-저 압력에 의한 안전주입 작동\n설정치(118.7 bar)에 도달하였으나, 운전원은 수동 안전주입 작동을 수행\n하지 않았음(15시 47분)\n○ 문제점\n- 운전원의 조치에도 불구하고 RCS 압력이 계속 감소하여, 결국 안전주입\n작동 설정치 이하까지 감소하였으나 수동 안전주입을 실시하지 않았음.\n- 이는 안전문화 결여, 계통 및 과도현상 이해 부족 등의 원인에 의해 발생한\n것으로 판단하며, 운영기술지침서의 제36조(수동 안전주입)를 위반한 사항임.\n5) RCP 정지/기동 오류\n○ 운전원의 주요조치 : 비정상 살수유량 증가를 종료시키기 위한 RCP 정지\n/기동 조치 수행\n- 최초 RCP-003PO를 정지(15시 40분)하고, 약 9분 후 살수유량 차단과\n관련이 없는 RCP-002PO를 정지(15시49분)함.\n- 이후 약 5분이 경과한 후에 RCP-002PO를 기동하고, RCP-001PO를 정\n지(15시 54분) 함.\n○ 문제점\n- <그림 3>과 같이 울진 1,2호기 간의 설계차이가 있음에도 불구하고 이를\n명확히 구분하는 절차, 훈련 등이 실시되지 않았으며,"
        },
        {
          "para_id": "ROOT-024-p011-03",
          "header": "[ROOT-024-p011-03] (PDF 11쪽 · 인쇄 9쪽 · §사건요약)",
          "quote": "냉각재펌프 RCP003PO과 RCP001PO에 각각 연결되어 있고, 울진 1호기 및 모의제어\n반(시뮬레이터)에는 같은 형태의 밸브가 RCP002PO 및 RCP001PO에 연결되어 있음",
          "paragraph_text": "냉각재펌프 RCP003PO과 RCP001PO에 각각 연결되어 있고, 울진 1호기 및 모의제어\n반(시뮬레이터)에는 같은 형태의 밸브가 RCP002PO 및 RCP001PO에 연결되어 있음"
        },
        {
          "para_id": "ROOT-024-p011-04",
          "header": "[ROOT-024-p011-04] (PDF 11쪽 · 인쇄 9쪽 · §사건요약)",
          "quote": "- 훈련에 사용되는 시뮬레이터는 울진 1호기 기반하에 제작되어 있고\nRCP 1대만 정지하여도 살수유량이 차단되도록 설계되어 있었음.",
          "paragraph_text": "- 훈련에 사용되는 시뮬레이터는 울진 1호기 기반하에 제작되어 있고\nRCP 1대만 정지하여도 살수유량이 차단되도록 설계되어 있었음."
        },
        {
          "para_id": "ROOT-024-p011-05",
          "header": "[ROOT-024-p011-05] (PDF 11쪽 · 인쇄 9쪽 · §사건요약)",
          "quote": "운전원 훈련용 모의제어반)을 통해 사건 발생당시 발전소 거동을 시현한 결과, RCP\n정지-살수능력-RCS 압력감소 거동에서 실제 발전소 거동과 많은 차이를 보이고\n있으며, 이러한 차이는 운전원에게 잘못된 운전정보를 제공할 수 있다고 판단함",
          "paragraph_text": "운전원 훈련용 모의제어반)을 통해 사건 발생당시 발전소 거동을 시현한 결과, RCP\n정지-살수능력-RCS 압력감소 거동에서 실제 발전소 거동과 많은 차이를 보이고\n있으며, 이러한 차이는 운전원에게 잘못된 운전정보를 제공할 수 있다고 판단함"
        },
        {
          "para_id": "ROOT-024-p020-03",
          "header": "[ROOT-024-p020-03] (PDF 20쪽 · 인쇄 18쪽 · §붙임 2. 운전원 조치에 대한 인간공학적 검)",
          "quote": "고장에 따른 가압기 살수밸브 개방고착 시, 연결된 원자로냉각재펌프 한대\n만 정지하더라도 가압기 압력이 회복되었으나, 금번 사건에서는 이와 달리\n원자로냉각재 펌프 1대 정지 후에도 가압기 압력이 계속 감소하였으며, 최\n종적으로 2대의 원자로냉각재 펌프를 정지 후 압력이 회복되었음.\n◦ 따라서, 운전원은 시뮬레이터에서의 훈련경험을 반영하여 감소되는 압력을\n회복시키기 위해 원자로냉각재 펌프 한대만을 정지시켰고, 즉각적인 압력회\n복을 예상하여 부적절한 안전주입 발생을 우려하여 안전주입 신호를 인위\n적으로 차단시켰음.",
          "paragraph_text": "고장에 따른 가압기 살수밸브 개방고착 시, 연결된 원자로냉각재펌프 한대\n만 정지하더라도 가압기 압력이 회복되었으나, 금번 사건에서는 이와 달리\n원자로냉각재 펌프 1대 정지 후에도 가압기 압력이 계속 감소하였으며, 최\n종적으로 2대의 원자로냉각재 펌프를 정지 후 압력이 회복되었음.\n◦ 따라서, 운전원은 시뮬레이터에서의 훈련경험을 반영하여 감소되는 압력을\n회복시키기 위해 원자로냉각재 펌프 한대만을 정지시켰고, 즉각적인 압력회\n복을 예상하여 부적절한 안전주입 발생을 우려하여 안전주입 신호를 인위\n적으로 차단시켰음."
        }
      ],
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
          "para_id": "ROOT-024-p008-01",
          "header": "[ROOT-024-p008-01] (PDF 8쪽 · 인쇄 6쪽 · §사건요약)",
          "quote": "다. 가압기 살수밸브 고장 개방 원인 조사결과\n○ 가압기 살수밸브는 <그림 2>와 같이 크게 밸브 몸체(Body: SS84), 구동부\n(Actuator: SS132) 및 계측부품(Positioner: Fisher 3582G) 등으로 구성되어\n있으며, 금번 고장 개방된 밸브(RCP-001VP)의 몸체 및 구동부에는 결함\n이나 특이사항이 없었다.\n○ 그러나 가압기살수밸브의 계측부품중 하나인 Pneumatic positioner의 고\n정핀(Travel Pin) 너트가 풀리면서 고정핀이 이탈되어 있음을 확인하였다.\n- 이에 따라 로타리 샤프암(Rotary Shaft Arm)과 캠(Cam)이 동작하여 밸\n브 구동용 공기가 계속 공급되어 해당 밸브의 고장 개방이 발생하였다.\n○ 정비이력을 확인한 결과, 지난 13차 계획예방정비시(2005년 11월 24일)\n동 밸브의 포지셔너(Positioner)를 신품으로 교체하였으며, 당시 고정핀과\n너트를 재 체결한 바 있다.\n- 따라서 해당 살수밸브 포지셔너 고정핀 설치과정에서 고정너트 조임력이\n충분하지 않아 이탈된 것으로 판단한다.",
          "paragraph_text": "다. 가압기 살수밸브 고장 개방 원인 조사결과\n○ 가압기 살수밸브는 <그림 2>와 같이 크게 밸브 몸체(Body: SS84), 구동부\n(Actuator: SS132) 및 계측부품(Positioner: Fisher 3582G) 등으로 구성되어\n있으며, 금번 고장 개방된 밸브(RCP-001VP)의 몸체 및 구동부에는 결함\n이나 특이사항이 없었다.\n○ 그러나 가압기살수밸브의 계측부품중 하나인 Pneumatic positioner의 고\n정핀(Travel Pin) 너트가 풀리면서 고정핀이 이탈되어 있음을 확인하였다.\n- 이에 따라 로타리 샤프암(Rotary Shaft Arm)과 캠(Cam)이 동작하여 밸\n브 구동용 공기가 계속 공급되어 해당 밸브의 고장 개방이 발생하였다.\n○ 정비이력을 확인한 결과, 지난 13차 계획예방정비시(2005년 11월 24일)\n동 밸브의 포지셔너(Positioner)를 신품으로 교체하였으며, 당시 고정핀과\n너트를 재 체결한 바 있다.\n- 따라서 해당 살수밸브 포지셔너 고정핀 설치과정에서 고정너트 조임력이\n충분하지 않아 이탈된 것으로 판단한다."
        },
        {
          "para_id": "ROOT-024-p008-02",
          "header": "[ROOT-024-p008-02] (PDF 8쪽 · 인쇄 6쪽 · §사건요약)",
          "quote": "<그림 2> 가압기 살수밸브 포지셔너 구조\n○ 문제점 : 동 밸브는 1989년 상업운전 이후 분해 교체가 없었고 2005년\n최초로 일부 부품을 교체 설치하였으며 동 정비과정에서의 문제(사건\n발생 후 확인함)로 금번사건이 야기된 것임. 따라서 유사사건의 재발을\n방지하기 위하여 주요 부품 기기의 정비품질을 향상시킬 필요가 있다.\n- 6 -",
          "paragraph_text": "<그림 2> 가압기 살수밸브 포지셔너 구조\n○ 문제점 : 동 밸브는 1989년 상업운전 이후 분해 교체가 없었고 2005년\n최초로 일부 부품을 교체 설치하였으며 동 정비과정에서의 문제(사건\n발생 후 확인함)로 금번사건이 야기된 것임. 따라서 유사사건의 재발을\n방지하기 위하여 주요 부품 기기의 정비품질을 향상시킬 필요가 있다.\n- 6 -"
        }
      ],
      "counter_evidence": []
    },
    {
      "attribute": "WP2",
      "attribute_name": "설계 여유도",
      "attribute_definition": "설계 여유도 내에서 설비를 운영하고 변경 시에는 체계적이고 엄격한 프로세스를 적용한다. 특히, 핵분열물질 방어, 심층 방어 및 안전설비 유지 등에 주의를 기울인다.",
      "principle": "WP",
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-024-p010-04",
          "header": "[ROOT-024-p010-04] (PDF 10쪽 · 인쇄 8쪽 · §사건요약)",
          "quote": "- 이는 보수적인 운전과 관련하여 안전문화 결여 등의 원인에 의해 발생\n한 것으로 판단함.\n3) 안전주입 수동차단\n○ 운전원의 주요조치 : 안전주입 발생시의 부수적 문제(가압기 만수위 등)를\n고려, 안전주입신호를 임의로 차단\n- RCS 압력이 감소하는 과정에서 운전원은 고장 개방된 살수밸브와 연결\n된 배관측 RCP(RCP-003PO) 1대만 정지하면 압력감소를 종료시킬 수\n있을 것이라 판단하여, 혹시 발생할 수 있는 안전주입을 차단하기 위해\n안전주입신호를 임의로 차단함(15시 41분)\n○ 문제점\n- 안전주입 등 공학적안전설비의 작동 차단은 절차서(비상운전절차서)에\n따라 수행되어야 하는 조치임에도 불구하고, 운전원의 임의적인 판단에\n따라 안전주입신호를 차단함. 공학적안전설비의 인위적인 차단은 발전\n소 설계 및 운전단계에서의 해석범위를 초과하는 것임.\n- 이는 안전문화 결여, 관련 비정상 대응절차 미수립, 과도상태에 대한\n적절한 교육 미실시, 훈련용 모의제어반 오류의 원인에 의해 발생한 것\n으로 판단하며, 운영기술지침서 16.3(보호설정치), 16.3.1(보호동작설정\n치)를 위반한 사항임.\n- 8 -",
          "paragraph_text": "- 이는 보수적인 운전과 관련하여 안전문화 결여 등의 원인에 의해 발생\n한 것으로 판단함.\n3) 안전주입 수동차단\n○ 운전원의 주요조치 : 안전주입 발생시의 부수적 문제(가압기 만수위 등)를\n고려, 안전주입신호를 임의로 차단\n- RCS 압력이 감소하는 과정에서 운전원은 고장 개방된 살수밸브와 연결\n된 배관측 RCP(RCP-003PO) 1대만 정지하면 압력감소를 종료시킬 수\n있을 것이라 판단하여, 혹시 발생할 수 있는 안전주입을 차단하기 위해\n안전주입신호를 임의로 차단함(15시 41분)\n○ 문제점\n- 안전주입 등 공학적안전설비의 작동 차단은 절차서(비상운전절차서)에\n따라 수행되어야 하는 조치임에도 불구하고, 운전원의 임의적인 판단에\n따라 안전주입신호를 차단함. 공학적안전설비의 인위적인 차단은 발전\n소 설계 및 운전단계에서의 해석범위를 초과하는 것임.\n- 이는 안전문화 결여, 관련 비정상 대응절차 미수립, 과도상태에 대한\n적절한 교육 미실시, 훈련용 모의제어반 오류의 원인에 의해 발생한 것\n으로 판단하며, 운영기술지침서 16.3(보호설정치), 16.3.1(보호동작설정\n치)를 위반한 사항임.\n- 8 -"
        },
        {
          "para_id": "ROOT-024-p023-01",
          "header": "[ROOT-024-p023-01] (PDF 23쪽 · 인쇄 21쪽 · §붙임 3. 운영기술지침서 위반사항 검토결과)",
          "quote": "2. 문제점 및 운영기술지침서 위반사항 검토 결과\n[문제점 1] - 안전주입 수동차단에 따른 고압 및 저압안전주입 계통 이용불가\n능 발생\n○ 상황\nRCS 압력이 계속 감소하는 상태에서 운전원은\n수위를 우려하여 절차에 의하지 않은 임의\nECCS 동작시 가압기 만\n수동으로 ‘가압기 저압력 안",
          "paragraph_text": "2. 문제점 및 운영기술지침서 위반사항 검토 결과\n[문제점 1] - 안전주입 수동차단에 따른 고압 및 저압안전주입 계통 이용불가\n능 발생\n○ 상황\nRCS 압력이 계속 감소하는 상태에서 운전원은\n수위를 우려하여 절차에 의하지 않은 임의\nECCS 동작시 가압기 만\n수동으로 ‘가압기 저압력 안"
        },
        {
          "para_id": "ROOT-024-p023-02",
          "header": "[ROOT-024-p023-02] (PDF 23쪽 · 인쇄 21쪽 · §붙임 3. 운영기술지침서 위반사항 검토결과)",
          "quote": "전주입’ A&B 계열을 모두 차단하여 해당 기능을 무력화시킴.\n※ 안전주입계통 펌프 운전 가능성(표준운전형태) : Mode 4(잔열제거계통\n연결 단상중간정지)에서 Mode 9(출력운전) 까지 전 계통이 운전가능해\n야 함\n○ 운영기술지침서 관련 사항\n>",
          "paragraph_text": "전주입’ A&B 계열을 모두 차단하여 해당 기능을 무력화시킴.\n※ 안전주입계통 펌프 운전 가능성(표준운전형태) : Mode 4(잔열제거계통\n연결 단상중간정지)에서 Mode 9(출력운전) 까지 전 계통이 운전가능해\n야 함\n○ 운영기술지침서 관련 사항\n>"
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-024-p004-02",
          "header": "[ROOT-024-p004-02] (PDF 4쪽 · 인쇄 2쪽 · §사건요약)",
          "quote": "가압기 저-압력 안전주입 수동 신호차단과 2) RCS 저 압력시 안전주입 미작동\n사항은 운영기술지침서를 위반한 사항이다.\n원자로 미임계 전환 후, 원자로는 고온대기 상태를 유지하였고, 소내 외로의 방\n사성물질 방출이 없었음을 확인하였다.\n- 2 -",
          "paragraph_text": "가압기 저-압력 안전주입 수동 신호차단과 2) RCS 저 압력시 안전주입 미작동\n사항은 운영기술지침서를 위반한 사항이다.\n원자로 미임계 전환 후, 원자로는 고온대기 상태를 유지하였고, 소내 외로의 방\n사성물질 방출이 없었음을 확인하였다.\n- 2 -"
        }
      ]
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
          "para_id": "ROOT-024-p009-02",
          "header": "[ROOT-024-p009-02] (PDF 9쪽 · 인쇄 7쪽 · §사건요약)",
          "quote": "1) RCS 압력감소시 초기대응 미흡\n○ 운전원의 주요조치 : RCS 압력감소시 평소의 계통지식에 의한 조치 수행\n- RCS 압력 감소(155→153.3 bar) 인지 후, 주제어실 경보창 및 위치지시\n기를 통해 가압기 살수밸브(RCP-001VP)가 비정상적으로 완전 개방되었\n음을 확인(15시 37분)\n- 운전원은 비정상적인 압력 감소를 차단하기 위하여 개방 고착된 살수\n밸브와 연결된 원자로냉각재펌프(RCP-003PO)를 정지(15시 40분)\n○ 문제점\n- RCS 압력 비정상 감소를 대비한 비정상절차서가 없어, 운전원의 초기대응\n이 적절하지 못하였고, 유사 과도현상 발생에 대비한 교육훈련이 적절치 못\n하여 운전원은 RCP-003PO 정지로 압력과도현상이 종료될 것이라 판단하였음. - 이는 비정상상황(RCS 압력감소) 대처를 위한 비정상운전절차서 미수립\n및 관련 교육훈련 부적절로 인해 발생한 것으로 판단함. 참고 2 : 울진 1,2호기 비상운전절차서 기술배경서(부적절한 안전주입) 중 관련 내용",
          "paragraph_text": "1) RCS 압력감소시 초기대응 미흡\n○ 운전원의 주요조치 : RCS 압력감소시 평소의 계통지식에 의한 조치 수행\n- RCS 압력 감소(155→153.3 bar) 인지 후, 주제어실 경보창 및 위치지시\n기를 통해 가압기 살수밸브(RCP-001VP)가 비정상적으로 완전 개방되었\n음을 확인(15시 37분)\n- 운전원은 비정상적인 압력 감소를 차단하기 위하여 개방 고착된 살수\n밸브와 연결된 원자로냉각재펌프(RCP-003PO)를 정지(15시 40분)\n○ 문제점\n- RCS 압력 비정상 감소를 대비한 비정상절차서가 없어, 운전원의 초기대응\n이 적절하지 못하였고, 유사 과도현상 발생에 대비한 교육훈련이 적절치 못\n하여 운전원은 RCP-003PO 정지로 압력과도현상이 종료될 것이라 판단하였음. - 이는 비정상상황(RCS 압력감소) 대처를 위한 비정상운전절차서 미수립\n및 관련 교육훈련 부적절로 인해 발생한 것으로 판단함. 참고 2 : 울진 1,2호기 비상운전절차서 기술배경서(부적절한 안전주입) 중 관련 내용"
        },
        {
          "para_id": "ROOT-024-p011-01",
          "header": "[ROOT-024-p011-01] (PDF 11쪽 · 인쇄 9쪽 · §사건요약)",
          "quote": "4) 수동 안전주입 미실시\n○ 운전원의 주요조치 : 가압기 저-저 압력에 의한 안전주입 작동설정치 도\n달시 수동 작동조치 미수행\n- RCS 압력이 계속 감소하여 가압기 저-저 압력에 의한 안전주입 작동\n설정치(118.7 bar)에 도달하였으나, 운전원은 수동 안전주입 작동을 수행\n하지 않았음(15시 47분)\n○ 문제점\n- 운전원의 조치에도 불구하고 RCS 압력이 계속 감소하여, 결국 안전주입\n작동 설정치 이하까지 감소하였으나 수동 안전주입을 실시하지 않았음.\n- 이는 안전문화 결여, 계통 및 과도현상 이해 부족 등의 원인에 의해 발생한\n것으로 판단하며, 운영기술지침서의 제36조(수동 안전주입)를 위반한 사항임.\n5) RCP 정지/기동 오류\n○ 운전원의 주요조치 : 비정상 살수유량 증가를 종료시키기 위한 RCP 정지\n/기동 조치 수행\n- 최초 RCP-003PO를 정지(15시 40분)하고, 약 9분 후 살수유량 차단과\n관련이 없는 RCP-002PO를 정지(15시49분)함.\n- 이후 약 5분이 경과한 후에 RCP-002PO를 기동하고, RCP-001PO를 정\n지(15시 54분) 함.\n○ 문제점\n- <그림 3>과 같이 울진 1,2호기 간의 설계차이가 있음에도 불구하고 이를\n명확히 구분하는 절차, 훈련 등이 실시되지 않았으며,",
          "paragraph_text": "4) 수동 안전주입 미실시\n○ 운전원의 주요조치 : 가압기 저-저 압력에 의한 안전주입 작동설정치 도\n달시 수동 작동조치 미수행\n- RCS 압력이 계속 감소하여 가압기 저-저 압력에 의한 안전주입 작동\n설정치(118.7 bar)에 도달하였으나, 운전원은 수동 안전주입 작동을 수행\n하지 않았음(15시 47분)\n○ 문제점\n- 운전원의 조치에도 불구하고 RCS 압력이 계속 감소하여, 결국 안전주입\n작동 설정치 이하까지 감소하였으나 수동 안전주입을 실시하지 않았음.\n- 이는 안전문화 결여, 계통 및 과도현상 이해 부족 등의 원인에 의해 발생한\n것으로 판단하며, 운영기술지침서의 제36조(수동 안전주입)를 위반한 사항임.\n5) RCP 정지/기동 오류\n○ 운전원의 주요조치 : 비정상 살수유량 증가를 종료시키기 위한 RCP 정지\n/기동 조치 수행\n- 최초 RCP-003PO를 정지(15시 40분)하고, 약 9분 후 살수유량 차단과\n관련이 없는 RCP-002PO를 정지(15시49분)함.\n- 이후 약 5분이 경과한 후에 RCP-002PO를 기동하고, RCP-001PO를 정\n지(15시 54분) 함.\n○ 문제점\n- <그림 3>과 같이 울진 1,2호기 간의 설계차이가 있음에도 불구하고 이를\n명확히 구분하는 절차, 훈련 등이 실시되지 않았으며,"
        },
        {
          "para_id": "ROOT-024-p012-02",
          "header": "[ROOT-024-p012-02] (PDF 12쪽 · 인쇄 10쪽 · §사건요약)",
          "quote": "- 이는 관련 비정상 대응절차 미수립, 교육훈련 미흡, 훈련용 시뮬레이터\n오류, 계통이해 부족의 원인에 의해 발생한 것으로 판단함.\n(a) 울진 1호기 (모의제어반도 동일)\n(b) 울진 2호기",
          "paragraph_text": "- 이는 관련 비정상 대응절차 미수립, 교육훈련 미흡, 훈련용 시뮬레이터\n오류, 계통이해 부족의 원인에 의해 발생한 것으로 판단함.\n(a) 울진 1호기 (모의제어반도 동일)\n(b) 울진 2호기"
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
          "para_id": "ROOT-024-p023-02",
          "header": "[ROOT-024-p023-02] (PDF 23쪽 · 인쇄 21쪽 · §붙임 3. 운영기술지침서 위반사항 검토결과)",
          "quote": "전주입’ A&B 계열을 모두 차단하여 해당 기능을 무력화시킴.\n※ 안전주입계통 펌프 운전 가능성(표준운전형태) : Mode 4(잔열제거계통\n연결 단상중간정지)에서 Mode 9(출력운전) 까지 전 계통이 운전가능해\n야 함\n○ 운영기술지침서 관련 사항\n>",
          "paragraph_text": "전주입’ A&B 계열을 모두 차단하여 해당 기능을 무력화시킴.\n※ 안전주입계통 펌프 운전 가능성(표준운전형태) : Mode 4(잔열제거계통\n연결 단상중간정지)에서 Mode 9(출력운전) 까지 전 계통이 운전가능해\n야 함\n○ 운영기술지침서 관련 사항\n>"
        },
        {
          "para_id": "ROOT-024-p023-03",
          "header": "[ROOT-024-p023-03] (PDF 23쪽 · 인쇄 21쪽 · §붙임 3. 운영기술지침서 위반사항 검토결과)",
          "quote": "16.3(보호설정치)/16.3.1(보호동작설정치)\n- 공학적안전계통의 운전을 위해 자동 보호계통이 동작되도록 되어 있\n으며, 이들을 제한하기 위한 절차(지침)는 표 T-16.4에 명시됨.\nT-16.4의 제한절차&설정치에 ECCS의 수동차단이 명시되어 있으나",
          "paragraph_text": "16.3(보호설정치)/16.3.1(보호동작설정치)\n- 공학적안전계통의 운전을 위해 자동 보호계통이 동작되도록 되어 있\n으며, 이들을 제한하기 위한 절차(지침)는 표 T-16.4에 명시됨.\nT-16.4의 제한절차&설정치에 ECCS의 수동차단이 명시되어 있으나"
        },
        {
          "para_id": "ROOT-024-p023-04",
          "header": "[ROOT-024-p023-04] (PDF 23쪽 · 인쇄 21쪽 · §16.3.1.3.4)",
          "quote": "16.3.1.3.4 a)에 ECCS 제한기능인 허용신호(P-11)는 정상 정지 시에\n만 사용하도록 되어 있음.\n정상정지 시가 아니었으므로 기술지침서 16.3 위반",
          "paragraph_text": "16.3.1.3.4 a)에 ECCS 제한기능인 허용신호(P-11)는 정상 정지 시에\n만 사용하도록 되어 있음.\n정상정지 시가 아니었으므로 기술지침서 16.3 위반"
        },
        {
          "para_id": "ROOT-024-p023-05",
          "header": "[ROOT-024-p023-05] (PDF 23쪽 · 인쇄 21쪽 · §16.3.1.3.4)",
          "quote": "[문제점 2] - 가압기 저-저 압력(118.7bar) 발생시 안전주입 미작동\n○ 상황\nRCS 압력이 가압기 저-저 압력에 의한 안전주입 동작 설정치 이하로 감소되\n었음에도 수동동작을 시키지 않았음.\n○ 운영기술지침서 관련사항\n1) 운영기술지침서 제6절 “비상시 운전원조치사항” 제36조(수동비상노심냉\n각계통 기동), “비상노심냉각계통 자동기동 조건이 되어도 자동기동되\n지 않는 경우에는 즉시 수동으로 해당기기를 기동시킨다.”\n- 21 -",
          "paragraph_text": "[문제점 2] - 가압기 저-저 압력(118.7bar) 발생시 안전주입 미작동\n○ 상황\nRCS 압력이 가압기 저-저 압력에 의한 안전주입 동작 설정치 이하로 감소되\n었음에도 수동동작을 시키지 않았음.\n○ 운영기술지침서 관련사항\n1) 운영기술지침서 제6절 “비상시 운전원조치사항” 제36조(수동비상노심냉\n각계통 기동), “비상노심냉각계통 자동기동 조건이 되어도 자동기동되\n지 않는 경우에는 즉시 수동으로 해당기기를 기동시킨다.”\n- 21 -"
        },
        {
          "para_id": "ROOT-024-p024-01",
          "header": "[ROOT-024-p024-01] (PDF 24쪽 · 인쇄 22쪽 · §16.3.1.3.4)",
          "quote": "저압력 설정치 이하에서 ECCS를 기동하지 않았으므로 울진 1,2호기\n운영기술지침서 제36조 위반\n2) 16.3(보호설정치) 중 16.3.1.2(지침)에 따라 공학적안전계통 작동 관련 설\n정치는 표 T-16.4에 명시되어 있으며, 가압기 저-저 압력(118.7bar)시 안\n전주입이 발생하도록 요구하고 있음.\n보호설정치 이하에서도 ECCS를 동작시키지 않았으므로 16.3 위반\n- 22 -",
          "paragraph_text": "저압력 설정치 이하에서 ECCS를 기동하지 않았으므로 울진 1,2호기\n운영기술지침서 제36조 위반\n2) 16.3(보호설정치) 중 16.3.1.2(지침)에 따라 공학적안전계통 작동 관련 설\n정치는 표 T-16.4에 명시되어 있으며, 가압기 저-저 압력(118.7bar)시 안\n전주입이 발생하도록 요구하고 있음.\n보호설정치 이하에서도 ECCS를 동작시키지 않았으므로 16.3 위반\n- 22 -"
        }
      ],
      "counter_evidence": []
    }
  ]
}
```
