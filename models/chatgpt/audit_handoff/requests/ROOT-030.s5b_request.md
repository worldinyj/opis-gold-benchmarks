# ROOT-030 감사 전달 안내

이 파일 하나에 정본 감사 프롬프트, 출력 스키마, 해당 사건의 블라인드 입력이 모두 포함되어 있습니다.
ChatGPT 이외의 모델을 사용하는 새 대화에서 이 파일 하나만 전달하세요. 해당 사건을 독립 분석했던 기존 대화는 사용하지 마세요.

결과는 아래 출력 스키마의 JSON 객체 하나로 작성하고 파일명을 **ROOT-030.s5b_audit.json**으로 저장해 주세요.
최상위 필드는 `auditor_mode`, `items` 두 개입니다. `case_id`, `model`, `s5a_deterministic` 또는 `s5b_blind_audit` 감싸기를 추가하지 않습니다.
파일명으로 사건을 식별합니다. `auditor_mode`에는 실제 감사 모델명과 독립 블라인드 감사임을 적습니다.
입력 속성 **39개**를 제공 순서대로 빠짐없이 반환하고 `original_decision`은 입력 `decision`을 그대로 복사합니다.
기존 판정의 유지 여부는 `suggested_decision`과 `route`에 기록하세요. 원저자의 사유는 제공되지 않으므로 그 의도를 추정해 사실처럼 쓰지 않습니다.
부분 응답이나 잘린 JSON을 완성 결과로 제출하지 마세요. 결과를 나눠 작성해야 했다면 같은 사건의 항목을 모두 모아 한 JSON으로 완성해 반환하세요.
감사 결과가 모두 pass여도 전문가 승인·배포 상태는 `approved=false`, `can_ship=false`로 유지됩니다. 이 두 상태는 관리 정보이며 반환 스키마 밖의 키로 추가하지 않습니다.

이후 내용은 기존 전달 파일에서 가져온 정본 지침·스키마·블라인드 입력입니다.

# ROOT-030 독립 블라인드 감사 요청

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
  "case_id": "ROOT-030",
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-030-p005-04",
          "header": "[ROOT-030-p005-04] (PDF 5쪽 · 인쇄 3쪽 · §6.5)",
          "quote": "조치를 취하지 않은 이유는 당시 발전소에 아무런 이상 징후가 발생하지 않\n았고, 운전모드 4에서는 안전주입 신호가 차단되어 있어 증기발생기 B 압력\n계측기 문제만 해결하면 될 것으로 판단하였다.\n4) 안전주입 신호 발생 및 대응\n- 3 -",
          "paragraph_text": "조치를 취하지 않은 이유는 당시 발전소에 아무런 이상 징후가 발생하지 않\n았고, 운전모드 4에서는 안전주입 신호가 차단되어 있어 증기발생기 B 압력\n계측기 문제만 해결하면 될 것으로 판단하였다.\n4) 안전주입 신호 발생 및 대응\n- 3 -"
        },
        {
          "para_id": "ROOT-030-p007-01",
          "header": "[ROOT-030-p007-01] (PDF 7쪽 · 인쇄 5쪽 · §6.5)",
          "quote": "이에 따라 현장 작업자가 증기발생기 B의 압력계기를 확인하는 동안 증기발\n생기의 압력은 계속 증가하여 증기발생기 A, C와 B의 압력차가 7 bar가 되면\n서 주증기관 고차압 안전주입 신호가 발생하였다. 증기발생기 B 압력지시 불량을 발견했을 당시 운전원은 운전모드 4(잔열제\n거계통 연결 단상중간정지)에서는 안전주입 신호가 차단(Block)되어 있기 때문\n에 안전주입 신호가 발생하지 않는 것으로 잘못 인식하여 특별한 운전 조치\n없이 해당 계측기기의 보완만으로 주증기관 차압 문제를 해결할 수 있을 것\n으로 판단하였다. 그러나, 운전모드 4에서는 5개의 안전주입 신호 중 3개만\n차단되고(붙임 5 참조) 격납건물 고압력 신호 및 주증기관 고차압 신호는 여\n전히 차단되지 않기 때문에 이번 경우에 안전주입 신호가 발생한 것이다. 즉, 운전원이 운전모드별 안전주입 신호 차단에 대하여 정확히 인지하고 있\n었다면 부적절한 안전주입 신호 발생을 방지할 수도 있었을 것으로 판단한다. 다. 안전주입 신호 발생 후 발전소 거동 평가\n안전주입 신호 발생 후 안전주입계통 등 주요 안전계통의 동작상태를 점검하\n였다. 안전주입 신호에 따라 동작하여야 하는 안전관련 기기로는 안전주입계\n통의 고압/저압 안전주입펌프, 저압안전주입 유로의 밸브, 격납용기 격리1단\n계, 비상디젤발전기 등이 동작하여야 한다(붙임 4, 5, 6 참조).",
          "paragraph_text": "이에 따라 현장 작업자가 증기발생기 B의 압력계기를 확인하는 동안 증기발\n생기의 압력은 계속 증가하여 증기발생기 A, C와 B의 압력차가 7 bar가 되면\n서 주증기관 고차압 안전주입 신호가 발생하였다. 증기발생기 B 압력지시 불량을 발견했을 당시 운전원은 운전모드 4(잔열제\n거계통 연결 단상중간정지)에서는 안전주입 신호가 차단(Block)되어 있기 때문\n에 안전주입 신호가 발생하지 않는 것으로 잘못 인식하여 특별한 운전 조치\n없이 해당 계측기기의 보완만으로 주증기관 차압 문제를 해결할 수 있을 것\n으로 판단하였다. 그러나, 운전모드 4에서는 5개의 안전주입 신호 중 3개만\n차단되고(붙임 5 참조) 격납건물 고압력 신호 및 주증기관 고차압 신호는 여\n전히 차단되지 않기 때문에 이번 경우에 안전주입 신호가 발생한 것이다. 즉, 운전원이 운전모드별 안전주입 신호 차단에 대하여 정확히 인지하고 있\n었다면 부적절한 안전주입 신호 발생을 방지할 수도 있었을 것으로 판단한다. 다. 안전주입 신호 발생 후 발전소 거동 평가\n안전주입 신호 발생 후 안전주입계통 등 주요 안전계통의 동작상태를 점검하\n였다. 안전주입 신호에 따라 동작하여야 하는 안전관련 기기로는 안전주입계\n통의 고압/저압 안전주입펌프, 저압안전주입 유로의 밸브, 격납용기 격리1단\n계, 비상디젤발전기 등이 동작하여야 한다(붙임 4, 5, 6 참조)."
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
      "basis": "not_covered",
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
      "basis": "not_covered",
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
          "para_id": "ROOT-030-p005-01",
          "header": "[ROOT-030-p005-01] (PDF 5쪽 · 인쇄 3쪽 · §사건요약)",
          "quote": "다. 사건 전개 경위\n1) 증기발생기 B 압력전송기 관련 작업 수행\n제14차 계획예방정비 기간중인 2006년 4월 18일 협력업체(삼창) 작업자는 주\n증기계통 압력계기 계열교정(정기-034), 계기교정(교정-01)에 따라 교정작업을\n수행하여 완료하였다. 이 과정에서 관련 작업 감독부서장(계측제어부장)이\n격리밸브 고정 보강 작업을 현장 교정 작업자에게 구두 지시하였다.\n그러나 4월 18일 당시 작업장 내에 격리밸브 고정 보강 작업을 위한 작업도\n구가 비치되어 있지 않아 익일 4월 19일 구두 지시사항을 수행하였다. 이 작\n업을 수행하기 위해 정상적으로 열림 상태에 있는 격리밸브를 닫았으나, 작\n업 완료 후 격리밸브를 재개방하지 않아 해당 밸브는 계속 닫힘 상태로 있\n었다.\n2) 발전소 재기동을 위한 원자로냉각재 가열 과정에서 증기발생기 B 압력 계\n측 이상 발견\n2006년 5월 7일 09:30분부터 원자로 운전원은 원자로냉각재 가열운전을 시작\n하였고, 증기발생기 압력은 18:45경부터 증가하기 시작하였다. 21:30분경 운\n전원이 증기발생기 압력 변화를 확인하는 과정에서 증기발생기 A, C는 약",
          "paragraph_text": "다. 사건 전개 경위\n1) 증기발생기 B 압력전송기 관련 작업 수행\n제14차 계획예방정비 기간중인 2006년 4월 18일 협력업체(삼창) 작업자는 주\n증기계통 압력계기 계열교정(정기-034), 계기교정(교정-01)에 따라 교정작업을\n수행하여 완료하였다. 이 과정에서 관련 작업 감독부서장(계측제어부장)이\n격리밸브 고정 보강 작업을 현장 교정 작업자에게 구두 지시하였다.\n그러나 4월 18일 당시 작업장 내에 격리밸브 고정 보강 작업을 위한 작업도\n구가 비치되어 있지 않아 익일 4월 19일 구두 지시사항을 수행하였다. 이 작\n업을 수행하기 위해 정상적으로 열림 상태에 있는 격리밸브를 닫았으나, 작\n업 완료 후 격리밸브를 재개방하지 않아 해당 밸브는 계속 닫힘 상태로 있\n었다.\n2) 발전소 재기동을 위한 원자로냉각재 가열 과정에서 증기발생기 B 압력 계\n측 이상 발견\n2006년 5월 7일 09:30분부터 원자로 운전원은 원자로냉각재 가열운전을 시작\n하였고, 증기발생기 압력은 18:45경부터 증가하기 시작하였다. 21:30분경 운\n전원이 증기발생기 압력 변화를 확인하는 과정에서 증기발생기 A, C는 약"
        },
        {
          "para_id": "ROOT-030-p006-02",
          "header": "[ROOT-030-p006-02] (PDF 6쪽 · 인쇄 4쪽 · §6.5)",
          "quote": "3. 조사 및 확인 사항\n가. 증기발생기 B 주증기관 압력계측용 격리밸브 비정상 개방 원인\n2006년 4월 18일 수행된 주증기계통 압력계기 계열교정 및 계기교정 작업은\n협력업체인 삼창(주)에서 수행하였으며, 작업지시서 및 교정결과보고서에 따\n르면 당시 작업은 교정작업자에 의해 절차에 따라 격리밸브를 열림 상태로\n재배치하여 절차에 따라 적절히 수행된 것으로 확인되었다. 그러나 교정작업 완료 후 감독부서장(계측제어부장)이 교정작업자에게 격리밸\n브 고정 보강 작업을 구두로 지시하였는데, 당시 이 작업을 수행하기 위한 도\n구가 현장에 준비되어 있지 않아서, 익일인 4월 19일에 구두 지시사항을 수행\n하였다. 격리밸브 고정 작업을 위해서는 해당 격리밸브를 닫아야하기 때문에\n개방된 격리밸브를 다시 닫았으며, 작업 완료 후 격리밸브를 재개방하여야 함\n에도 이를 수행하지 않았다. 이는 격리밸브 고정 작업 당시 공식적인 작업지시서가 아닌 작업감독자에 의\n해 구두로 지시된 사항으로 작업자가 작업 완료 후 관련 계통의 정상화를 위\n한 절차에 주의를 기울이지 못한 것으로 판단한다. 나. 주증기관 압력 비정상 지시 인지 후 미조치 이유\n2006년 5월 7일 9:30 경 운전원은 원자로기동을 위하여 원자로냉각재계통 가\n열운전을 시작하였고, 18:45경부터 증기발생기의 압력이 증가하기 시작하였다. 이 후 운전원은 주제어실내 계기판을 통해 주요",
          "paragraph_text": "3. 조사 및 확인 사항\n가. 증기발생기 B 주증기관 압력계측용 격리밸브 비정상 개방 원인\n2006년 4월 18일 수행된 주증기계통 압력계기 계열교정 및 계기교정 작업은\n협력업체인 삼창(주)에서 수행하였으며, 작업지시서 및 교정결과보고서에 따\n르면 당시 작업은 교정작업자에 의해 절차에 따라 격리밸브를 열림 상태로\n재배치하여 절차에 따라 적절히 수행된 것으로 확인되었다. 그러나 교정작업 완료 후 감독부서장(계측제어부장)이 교정작업자에게 격리밸\n브 고정 보강 작업을 구두로 지시하였는데, 당시 이 작업을 수행하기 위한 도\n구가 현장에 준비되어 있지 않아서, 익일인 4월 19일에 구두 지시사항을 수행\n하였다. 격리밸브 고정 작업을 위해서는 해당 격리밸브를 닫아야하기 때문에\n개방된 격리밸브를 다시 닫았으며, 작업 완료 후 격리밸브를 재개방하여야 함\n에도 이를 수행하지 않았다. 이는 격리밸브 고정 작업 당시 공식적인 작업지시서가 아닌 작업감독자에 의\n해 구두로 지시된 사항으로 작업자가 작업 완료 후 관련 계통의 정상화를 위\n한 절차에 주의를 기울이지 못한 것으로 판단한다. 나. 주증기관 압력 비정상 지시 인지 후 미조치 이유\n2006년 5월 7일 9:30 경 운전원은 원자로기동을 위하여 원자로냉각재계통 가\n열운전을 시작하였고, 18:45경부터 증기발생기의 압력이 증가하기 시작하였다. 이 후 운전원은 주제어실내 계기판을 통해 주요"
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
          "para_id": "ROOT-030-p008-02",
          "header": "[ROOT-030-p008-02] (PDF 8쪽 · 인쇄 6쪽 · §6.5)",
          "quote": "라. 안전주입 신호 발생시 운영기술지침서(T/S) 및 비상운전절차서(EOP) 적용의\n적합성\n부적절한 안전주입 신호가 발생한 후, 운전원은 EOP 비상-1(안전주입에 따른\n확인 및 원인분석)에 진입하였고, 절차에 따라 부적절한 안전주입을 확인하고\nEOP 정지3-2(부적절한 안전주입(1차측압력<P11))를 적용하여 안전주입을 종\n료하였다. 이번 부적절한 안전주입 신호 발생 후 적절한 운전조치를 취하여\n발전소는 안정상태를 유지한 것으로 판단된다.\n안전주입 신호 발생과 관련하여, 운영기술지침서에서는 운전모드 4 이상(운전\n모드 4 ~ 9)에서 안전주입 신호 발생이 가능하도록 명시되어 있다(붙임 5 및",
          "paragraph_text": "라. 안전주입 신호 발생시 운영기술지침서(T/S) 및 비상운전절차서(EOP) 적용의\n적합성\n부적절한 안전주입 신호가 발생한 후, 운전원은 EOP 비상-1(안전주입에 따른\n확인 및 원인분석)에 진입하였고, 절차에 따라 부적절한 안전주입을 확인하고\nEOP 정지3-2(부적절한 안전주입(1차측압력<P11))를 적용하여 안전주입을 종\n료하였다. 이번 부적절한 안전주입 신호 발생 후 적절한 운전조치를 취하여\n발전소는 안정상태를 유지한 것으로 판단된다.\n안전주입 신호 발생과 관련하여, 운영기술지침서에서는 운전모드 4 이상(운전\n모드 4 ~ 9)에서 안전주입 신호 발생이 가능하도록 명시되어 있다(붙임 5 및"
        },
        {
          "para_id": "ROOT-030-p008-03",
          "header": "[ROOT-030-p008-03] (PDF 8쪽 · 인쇄 6쪽 · §6)",
          "quote": "6 참조). 그러나 현행 EOP에서는 안전주입 신호 발생시 진입하는 비상-1 절\n차서의 적용 운전 범위가 출력운전(운전모드 9)에서 RRA격리 정상중간정지\n(운전모드 6)까지이기 때문에, 이번과 같이 운전모드 4, 5에서 안전주입신호가\n발생할 경우, 비상-1로 진입하지 못할 가능성이 있다(붙임 7 참조). 이는 운전\n- 6 -",
          "paragraph_text": "6 참조). 그러나 현행 EOP에서는 안전주입 신호 발생시 진입하는 비상-1 절\n차서의 적용 운전 범위가 출력운전(운전모드 9)에서 RRA격리 정상중간정지\n(운전모드 6)까지이기 때문에, 이번과 같이 운전모드 4, 5에서 안전주입신호가\n발생할 경우, 비상-1로 진입하지 못할 가능성이 있다(붙임 7 참조). 이는 운전\n- 6 -"
        },
        {
          "para_id": "ROOT-030-p009-01",
          "header": "[ROOT-030-p009-01] (PDF 9쪽 · 인쇄 7쪽 · §6)",
          "quote": "모드에 따른 안전주입 신호 발생과 관련하여 운영기술지침서와 비상운전절차\n서 간에 불일치 사항이 존재하기 때문인 것으로 판단한다. 따라서 안전주입\n신호에 대하여 운영기술지침서와 비상운전절차서에 대한 충분한 검토와 검토\n결과에 따른 조치가 필요하다.",
          "paragraph_text": "모드에 따른 안전주입 신호 발생과 관련하여 운영기술지침서와 비상운전절차\n서 간에 불일치 사항이 존재하기 때문인 것으로 판단한다. 따라서 안전주입\n신호에 대하여 운영기술지침서와 비상운전절차서에 대한 충분한 검토와 검토\n결과에 따른 조치가 필요하다."
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-030-p006-01",
          "header": "[ROOT-030-p006-01] (PDF 6쪽 · 인쇄 4쪽 · §6.5)",
          "quote": "안전주입 신호에 따라 저압안전주입펌프 및 고압안전주입펌프(충전펌프) 기\n동, 격납용기 격리1단계, 비상디젤발전기 기동 및 안전관련 송풍기 작동 등\n안전주입신호 발생 후 동작되어야 할 기기는 정상적으로 동작되었다. 운전원\n은 비상운전절차서(비상-1)로 진입하여, 부적절한 안전주입을 확인하고 정지\n3-2(부적절한 안전주입(1차측압력<P11))에 따라 안전주입 종료 후 비상-1 절\n차를 완료하였다.",
          "paragraph_text": "안전주입 신호에 따라 저압안전주입펌프 및 고압안전주입펌프(충전펌프) 기\n동, 격납용기 격리1단계, 비상디젤발전기 기동 및 안전관련 송풍기 작동 등\n안전주입신호 발생 후 동작되어야 할 기기는 정상적으로 동작되었다. 운전원\n은 비상운전절차서(비상-1)로 진입하여, 부적절한 안전주입을 확인하고 정지\n3-2(부적절한 안전주입(1차측압력<P11))에 따라 안전주입 종료 후 비상-1 절\n차를 완료하였다."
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
          "para_id": "ROOT-030-p006-02",
          "header": "[ROOT-030-p006-02] (PDF 6쪽 · 인쇄 4쪽 · §6.5)",
          "quote": "3. 조사 및 확인 사항\n가. 증기발생기 B 주증기관 압력계측용 격리밸브 비정상 개방 원인\n2006년 4월 18일 수행된 주증기계통 압력계기 계열교정 및 계기교정 작업은\n협력업체인 삼창(주)에서 수행하였으며, 작업지시서 및 교정결과보고서에 따\n르면 당시 작업은 교정작업자에 의해 절차에 따라 격리밸브를 열림 상태로\n재배치하여 절차에 따라 적절히 수행된 것으로 확인되었다. 그러나 교정작업 완료 후 감독부서장(계측제어부장)이 교정작업자에게 격리밸\n브 고정 보강 작업을 구두로 지시하였는데, 당시 이 작업을 수행하기 위한 도\n구가 현장에 준비되어 있지 않아서, 익일인 4월 19일에 구두 지시사항을 수행\n하였다. 격리밸브 고정 작업을 위해서는 해당 격리밸브를 닫아야하기 때문에\n개방된 격리밸브를 다시 닫았으며, 작업 완료 후 격리밸브를 재개방하여야 함\n에도 이를 수행하지 않았다. 이는 격리밸브 고정 작업 당시 공식적인 작업지시서가 아닌 작업감독자에 의\n해 구두로 지시된 사항으로 작업자가 작업 완료 후 관련 계통의 정상화를 위\n한 절차에 주의를 기울이지 못한 것으로 판단한다. 나. 주증기관 압력 비정상 지시 인지 후 미조치 이유\n2006년 5월 7일 9:30 경 운전원은 원자로기동을 위하여 원자로냉각재계통 가\n열운전을 시작하였고, 18:45경부터 증기발생기의 압력이 증가하기 시작하였다. 이 후 운전원은 주제어실내 계기판을 통해 주요",
          "paragraph_text": "3. 조사 및 확인 사항\n가. 증기발생기 B 주증기관 압력계측용 격리밸브 비정상 개방 원인\n2006년 4월 18일 수행된 주증기계통 압력계기 계열교정 및 계기교정 작업은\n협력업체인 삼창(주)에서 수행하였으며, 작업지시서 및 교정결과보고서에 따\n르면 당시 작업은 교정작업자에 의해 절차에 따라 격리밸브를 열림 상태로\n재배치하여 절차에 따라 적절히 수행된 것으로 확인되었다. 그러나 교정작업 완료 후 감독부서장(계측제어부장)이 교정작업자에게 격리밸\n브 고정 보강 작업을 구두로 지시하였는데, 당시 이 작업을 수행하기 위한 도\n구가 현장에 준비되어 있지 않아서, 익일인 4월 19일에 구두 지시사항을 수행\n하였다. 격리밸브 고정 작업을 위해서는 해당 격리밸브를 닫아야하기 때문에\n개방된 격리밸브를 다시 닫았으며, 작업 완료 후 격리밸브를 재개방하여야 함\n에도 이를 수행하지 않았다. 이는 격리밸브 고정 작업 당시 공식적인 작업지시서가 아닌 작업감독자에 의\n해 구두로 지시된 사항으로 작업자가 작업 완료 후 관련 계통의 정상화를 위\n한 절차에 주의를 기울이지 못한 것으로 판단한다. 나. 주증기관 압력 비정상 지시 인지 후 미조치 이유\n2006년 5월 7일 9:30 경 운전원은 원자로기동을 위하여 원자로냉각재계통 가\n열운전을 시작하였고, 18:45경부터 증기발생기의 압력이 증가하기 시작하였다. 이 후 운전원은 주제어실내 계기판을 통해 주요"
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-030-p008-02",
          "header": "[ROOT-030-p008-02] (PDF 8쪽 · 인쇄 6쪽 · §6.5)",
          "quote": "라. 안전주입 신호 발생시 운영기술지침서(T/S) 및 비상운전절차서(EOP) 적용의\n적합성\n부적절한 안전주입 신호가 발생한 후, 운전원은 EOP 비상-1(안전주입에 따른\n확인 및 원인분석)에 진입하였고, 절차에 따라 부적절한 안전주입을 확인하고\nEOP 정지3-2(부적절한 안전주입(1차측압력<P11))를 적용하여 안전주입을 종\n료하였다. 이번 부적절한 안전주입 신호 발생 후 적절한 운전조치를 취하여\n발전소는 안정상태를 유지한 것으로 판단된다.\n안전주입 신호 발생과 관련하여, 운영기술지침서에서는 운전모드 4 이상(운전\n모드 4 ~ 9)에서 안전주입 신호 발생이 가능하도록 명시되어 있다(붙임 5 및",
          "paragraph_text": "라. 안전주입 신호 발생시 운영기술지침서(T/S) 및 비상운전절차서(EOP) 적용의\n적합성\n부적절한 안전주입 신호가 발생한 후, 운전원은 EOP 비상-1(안전주입에 따른\n확인 및 원인분석)에 진입하였고, 절차에 따라 부적절한 안전주입을 확인하고\nEOP 정지3-2(부적절한 안전주입(1차측압력<P11))를 적용하여 안전주입을 종\n료하였다. 이번 부적절한 안전주입 신호 발생 후 적절한 운전조치를 취하여\n발전소는 안정상태를 유지한 것으로 판단된다.\n안전주입 신호 발생과 관련하여, 운영기술지침서에서는 운전모드 4 이상(운전\n모드 4 ~ 9)에서 안전주입 신호 발생이 가능하도록 명시되어 있다(붙임 5 및"
        }
      ]
    }
  ]
}
```
