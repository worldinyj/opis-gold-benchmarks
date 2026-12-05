# ROOT-016 감사 전달 안내

이 파일 하나에 정본 감사 프롬프트, 출력 스키마, 해당 사건의 블라인드 입력이 모두 포함되어 있습니다.
ChatGPT 이외의 모델을 사용하는 새 대화에서 이 파일 하나만 전달하세요. 해당 사건을 독립 분석했던 기존 대화는 사용하지 마세요.

결과는 아래 출력 스키마의 JSON 객체 하나로 작성하고 파일명을 **ROOT-016.s5b_audit.json**으로 저장해 주세요.
최상위 필드는 `auditor_mode`, `items` 두 개입니다. `case_id`, `model`, `s5a_deterministic` 또는 `s5b_blind_audit` 감싸기를 추가하지 않습니다.
파일명으로 사건을 식별합니다. `auditor_mode`에는 실제 감사 모델명과 독립 블라인드 감사임을 적습니다.
입력 속성 **39개**를 제공 순서대로 빠짐없이 반환하고 `original_decision`은 입력 `decision`을 그대로 복사합니다.
기존 판정의 유지 여부는 `suggested_decision`과 `route`에 기록하세요. 원저자의 사유는 제공되지 않으므로 그 의도를 추정해 사실처럼 쓰지 않습니다.
부분 응답이나 잘린 JSON을 완성 결과로 제출하지 마세요. 결과를 나눠 작성해야 했다면 같은 사건의 항목을 모두 모아 한 JSON으로 완성해 반환하세요.
감사 결과가 모두 pass여도 전문가 승인·배포 상태는 `approved=false`, `can_ship=false`로 유지됩니다. 이 두 상태는 관리 정보이며 반환 스키마 밖의 키로 추가하지 않습니다.

이후 내용은 기존 전달 파일에서 가져온 정본 지침·스키마·블라인드 입력입니다.

# ROOT-016 독립 블라인드 감사 요청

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
  "case_id": "ROOT-016",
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
          "para_id": "ROOT-016-p010-05",
          "header": "[ROOT-016-p010-05] (PDF 10쪽 · 인쇄 9쪽 · §사건요약)",
          "quote": "○ 발전소가 안정상태로 유지되고 비상운전절차를 종료한 이후, 운전조 이외에\n지원조가 현장 및 주제어실에 투입되어 주요계통의 상태를 확인하는 과정에\n서 터빈구동 보조급수펌프 정지 상태를 인지하였다(이는 적절한 대응으로 판\n단함). 다만, 비정상 상태에서의 계통정상화와 관련한 조치에 대한 개념(경보\n를 리셋하고 리셋 후 특이사항이 확인되지 않으면 정상상태로 복귀한 것으\n로 인지), 지원조에 대한 전반적인 지원방법(지원조의 역할, 책임 및 권한, 보\n고체계, 의사소통 방법, 운전조와 지원조의 구분방법 등)이 명확하게 수립되\n지 않아 터빈구동 보조급수펌프 과속도 정지에 따른 별도 확인조치가 수행\n되지 않았음을 확인하였다.\n3.4\n재발방지 조치 적절성",
          "paragraph_text": "○ 발전소가 안정상태로 유지되고 비상운전절차를 종료한 이후, 운전조 이외에\n지원조가 현장 및 주제어실에 투입되어 주요계통의 상태를 확인하는 과정에\n서 터빈구동 보조급수펌프 정지 상태를 인지하였다(이는 적절한 대응으로 판\n단함). 다만, 비정상 상태에서의 계통정상화와 관련한 조치에 대한 개념(경보\n를 리셋하고 리셋 후 특이사항이 확인되지 않으면 정상상태로 복귀한 것으\n로 인지), 지원조에 대한 전반적인 지원방법(지원조의 역할, 책임 및 권한, 보\n고체계, 의사소통 방법, 운전조와 지원조의 구분방법 등)이 명확하게 수립되\n지 않아 터빈구동 보조급수펌프 과속도 정지에 따른 별도 확인조치가 수행\n되지 않았음을 확인하였다.\n3.4\n재발방지 조치 적절성"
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
          "para_id": "ROOT-016-p010-05",
          "header": "[ROOT-016-p010-05] (PDF 10쪽 · 인쇄 9쪽 · §사건요약)",
          "quote": "○ 발전소가 안정상태로 유지되고 비상운전절차를 종료한 이후, 운전조 이외에\n지원조가 현장 및 주제어실에 투입되어 주요계통의 상태를 확인하는 과정에\n서 터빈구동 보조급수펌프 정지 상태를 인지하였다(이는 적절한 대응으로 판\n단함). 다만, 비정상 상태에서의 계통정상화와 관련한 조치에 대한 개념(경보\n를 리셋하고 리셋 후 특이사항이 확인되지 않으면 정상상태로 복귀한 것으\n로 인지), 지원조에 대한 전반적인 지원방법(지원조의 역할, 책임 및 권한, 보\n고체계, 의사소통 방법, 운전조와 지원조의 구분방법 등)이 명확하게 수립되\n지 않아 터빈구동 보조급수펌프 과속도 정지에 따른 별도 확인조치가 수행\n되지 않았음을 확인하였다.\n3.4\n재발방지 조치 적절성",
          "paragraph_text": "○ 발전소가 안정상태로 유지되고 비상운전절차를 종료한 이후, 운전조 이외에\n지원조가 현장 및 주제어실에 투입되어 주요계통의 상태를 확인하는 과정에\n서 터빈구동 보조급수펌프 정지 상태를 인지하였다(이는 적절한 대응으로 판\n단함). 다만, 비정상 상태에서의 계통정상화와 관련한 조치에 대한 개념(경보\n를 리셋하고 리셋 후 특이사항이 확인되지 않으면 정상상태로 복귀한 것으\n로 인지), 지원조에 대한 전반적인 지원방법(지원조의 역할, 책임 및 권한, 보\n고체계, 의사소통 방법, 운전조와 지원조의 구분방법 등)이 명확하게 수립되\n지 않아 터빈구동 보조급수펌프 과속도 정지에 따른 별도 확인조치가 수행\n되지 않았음을 확인하였다.\n3.4\n재발방지 조치 적절성"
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-016-p010-05",
          "header": "[ROOT-016-p010-05] (PDF 10쪽 · 인쇄 9쪽 · §사건요약)",
          "quote": "○ 발전소가 안정상태로 유지되고 비상운전절차를 종료한 이후, 운전조 이외에\n지원조가 현장 및 주제어실에 투입되어 주요계통의 상태를 확인하는 과정에\n서 터빈구동 보조급수펌프 정지 상태를 인지하였다(이는 적절한 대응으로 판\n단함). 다만, 비정상 상태에서의 계통정상화와 관련한 조치에 대한 개념(경보\n를 리셋하고 리셋 후 특이사항이 확인되지 않으면 정상상태로 복귀한 것으\n로 인지), 지원조에 대한 전반적인 지원방법(지원조의 역할, 책임 및 권한, 보\n고체계, 의사소통 방법, 운전조와 지원조의 구분방법 등)이 명확하게 수립되\n지 않아 터빈구동 보조급수펌프 과속도 정지에 따른 별도 확인조치가 수행\n되지 않았음을 확인하였다.\n3.4\n재발방지 조치 적절성",
          "paragraph_text": "○ 발전소가 안정상태로 유지되고 비상운전절차를 종료한 이후, 운전조 이외에\n지원조가 현장 및 주제어실에 투입되어 주요계통의 상태를 확인하는 과정에\n서 터빈구동 보조급수펌프 정지 상태를 인지하였다(이는 적절한 대응으로 판\n단함). 다만, 비정상 상태에서의 계통정상화와 관련한 조치에 대한 개념(경보\n를 리셋하고 리셋 후 특이사항이 확인되지 않으면 정상상태로 복귀한 것으\n로 인지), 지원조에 대한 전반적인 지원방법(지원조의 역할, 책임 및 권한, 보\n고체계, 의사소통 방법, 운전조와 지원조의 구분방법 등)이 명확하게 수립되\n지 않아 터빈구동 보조급수펌프 과속도 정지에 따른 별도 확인조치가 수행\n되지 않았음을 확인하였다.\n3.4\n재발방지 조치 적절성"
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
          "para_id": "ROOT-016-p007-03",
          "header": "[ROOT-016-p007-03] (PDF 7쪽 · 인쇄 6쪽 · §사건요약)",
          "quote": "• 복수기 신축이음매 밀봉수 수위감소 감시 수단 부재\n• 점검주기 및 교체주기 미설정 자재 사용\n• 점검방법(계획예방정비 시 단순 육안점검) 유효성 검토 미흡\n• 운전경험(한빛 3호기 누설 및 정비경험) 활용검토 미흡",
          "paragraph_text": "• 복수기 신축이음매 밀봉수 수위감소 감시 수단 부재\n• 점검주기 및 교체주기 미설정 자재 사용\n• 점검방법(계획예방정비 시 단순 육안점검) 유효성 검토 미흡\n• 운전경험(한빛 3호기 누설 및 정비경험) 활용검토 미흡"
        },
        {
          "para_id": "ROOT-016-p007-06",
          "header": "[ROOT-016-p007-06] (PDF 7쪽 · 인쇄 6쪽 · §사건요약)",
          "quote": "상업운전(‘85년) 이후 신축이음매가 교체되지 않았고(제작사 매뉴얼에도 사\n용수명이 명시되지 않음), 금번 사건후 확인된 파손 매커니즘을 확인할 수\n있는 적절한 점검이 시행되지 않았으며, 한빛 3호기의 운전경험에 대해 별\n도의 시정조치계획을 수립하지 않고 종결하였음을 확인하였다(한빛 1호기\n에서는 운전경험반영 프로세스가 아닌 별도의 자체계획으로 교체계획을 수\n립하였음). 또한, 한빛 1호기는 한빛 3호기와 달리 운전 중 신축이음매 밀\n- 6 -",
          "paragraph_text": "상업운전(‘85년) 이후 신축이음매가 교체되지 않았고(제작사 매뉴얼에도 사\n용수명이 명시되지 않음), 금번 사건후 확인된 파손 매커니즘을 확인할 수\n있는 적절한 점검이 시행되지 않았으며, 한빛 3호기의 운전경험에 대해 별\n도의 시정조치계획을 수립하지 않고 종결하였음을 확인하였다(한빛 1호기\n에서는 운전경험반영 프로세스가 아닌 별도의 자체계획으로 교체계획을 수\n립하였음). 또한, 한빛 1호기는 한빛 3호기와 달리 운전 중 신축이음매 밀\n- 6 -"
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
          "para_id": "ROOT-016-p008-01",
          "header": "[ROOT-016-p008-01] (PDF 8쪽 · 인쇄 7쪽 · §사건요약)",
          "quote": "봉수 이상상황을 사전에 감시할 수 있는 설비가 설치되지 않았다는 것을\n확인하였다(한빛 3호기는 밀봉수 보충횟수를 감시하는 설비가 설치되어 있\n음). 상기와 같이 사건조사팀에서 별도 확인한 원인분석 결과를 근거로, 원\n전운영자가 평가한 원인(원전운영자는 기여원인으로 분류)은 타당한 것으\n로 판단한다.\n- 다만, 원전운영자는 손상 메커니즘만 원인으로 분류하였으나, 원전운영자가",
          "paragraph_text": "봉수 이상상황을 사전에 감시할 수 있는 설비가 설치되지 않았다는 것을\n확인하였다(한빛 3호기는 밀봉수 보충횟수를 감시하는 설비가 설치되어 있\n음). 상기와 같이 사건조사팀에서 별도 확인한 원인분석 결과를 근거로, 원\n전운영자가 평가한 원인(원전운영자는 기여원인으로 분류)은 타당한 것으\n로 판단한다.\n- 다만, 원전운영자는 손상 메커니즘만 원인으로 분류하였으나, 원전운영자가"
        },
        {
          "para_id": "ROOT-016-p008-02",
          "header": "[ROOT-016-p008-02] (PDF 8쪽 · 인쇄 7쪽 · §사건요약)",
          "quote": "기여원인으로 분류한 사항을 (근본)원인으로 평가하는 것이 타당한 것으로\n판단한다.\n- 또한, 향후 원전운영자가 근본원인을 분석할 때(운영개선프로그램에 따른",
          "paragraph_text": "기여원인으로 분류한 사항을 (근본)원인으로 평가하는 것이 타당한 것으로\n판단한다.\n- 또한, 향후 원전운영자가 근본원인을 분석할 때(운영개선프로그램에 따른"
        },
        {
          "para_id": "ROOT-016-p008-03",
          "header": "[ROOT-016-p008-03] (PDF 8쪽 · 인쇄 7쪽 · §사건요약)",
          "quote": "원인분석), 타 원전 운전경험 반영과 관련한 설비개선 전까지(교체계획 수\n립시), 운전 중 문제가 발생할 경우의 감시 및 대응수단에 대한 계획 수립\n등을 포함하여 보다 체계적으로 분석할 필요가 있다.\n3.2.2\n터빈구동 보조급수펌프 과속도정지 원인",
          "paragraph_text": "원인분석), 타 원전 운전경험 반영과 관련한 설비개선 전까지(교체계획 수\n립시), 운전 중 문제가 발생할 경우의 감시 및 대응수단에 대한 계획 수립\n등을 포함하여 보다 체계적으로 분석할 필요가 있다.\n3.2.2\n터빈구동 보조급수펌프 과속도정지 원인"
        }
      ],
      "counter_evidence": []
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
          "para_id": "ROOT-016-p007-06",
          "header": "[ROOT-016-p007-06] (PDF 7쪽 · 인쇄 6쪽 · §사건요약)",
          "quote": "상업운전(‘85년) 이후 신축이음매가 교체되지 않았고(제작사 매뉴얼에도 사\n용수명이 명시되지 않음), 금번 사건후 확인된 파손 매커니즘을 확인할 수\n있는 적절한 점검이 시행되지 않았으며, 한빛 3호기의 운전경험에 대해 별\n도의 시정조치계획을 수립하지 않고 종결하였음을 확인하였다(한빛 1호기\n에서는 운전경험반영 프로세스가 아닌 별도의 자체계획으로 교체계획을 수\n립하였음). 또한, 한빛 1호기는 한빛 3호기와 달리 운전 중 신축이음매 밀\n- 6 -",
          "paragraph_text": "상업운전(‘85년) 이후 신축이음매가 교체되지 않았고(제작사 매뉴얼에도 사\n용수명이 명시되지 않음), 금번 사건후 확인된 파손 매커니즘을 확인할 수\n있는 적절한 점검이 시행되지 않았으며, 한빛 3호기의 운전경험에 대해 별\n도의 시정조치계획을 수립하지 않고 종결하였음을 확인하였다(한빛 1호기\n에서는 운전경험반영 프로세스가 아닌 별도의 자체계획으로 교체계획을 수\n립하였음). 또한, 한빛 1호기는 한빛 3호기와 달리 운전 중 신축이음매 밀\n- 6 -"
        },
        {
          "para_id": "ROOT-016-p008-03",
          "header": "[ROOT-016-p008-03] (PDF 8쪽 · 인쇄 7쪽 · §사건요약)",
          "quote": "원인분석), 타 원전 운전경험 반영과 관련한 설비개선 전까지(교체계획 수\n립시), 운전 중 문제가 발생할 경우의 감시 및 대응수단에 대한 계획 수립\n등을 포함하여 보다 체계적으로 분석할 필요가 있다.\n3.2.2\n터빈구동 보조급수펌프 과속도정지 원인",
          "paragraph_text": "원인분석), 타 원전 운전경험 반영과 관련한 설비개선 전까지(교체계획 수\n립시), 운전 중 문제가 발생할 경우의 감시 및 대응수단에 대한 계획 수립\n등을 포함하여 보다 체계적으로 분석할 필요가 있다.\n3.2.2\n터빈구동 보조급수펌프 과속도정지 원인"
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-016-p007-03",
          "header": "[ROOT-016-p007-03] (PDF 7쪽 · 인쇄 6쪽 · §사건요약)",
          "quote": "• 복수기 신축이음매 밀봉수 수위감소 감시 수단 부재\n• 점검주기 및 교체주기 미설정 자재 사용\n• 점검방법(계획예방정비 시 단순 육안점검) 유효성 검토 미흡\n• 운전경험(한빛 3호기 누설 및 정비경험) 활용검토 미흡",
          "paragraph_text": "• 복수기 신축이음매 밀봉수 수위감소 감시 수단 부재\n• 점검주기 및 교체주기 미설정 자재 사용\n• 점검방법(계획예방정비 시 단순 육안점검) 유효성 검토 미흡\n• 운전경험(한빛 3호기 누설 및 정비경험) 활용검토 미흡"
        },
        {
          "para_id": "ROOT-016-p007-06",
          "header": "[ROOT-016-p007-06] (PDF 7쪽 · 인쇄 6쪽 · §사건요약)",
          "quote": "상업운전(‘85년) 이후 신축이음매가 교체되지 않았고(제작사 매뉴얼에도 사\n용수명이 명시되지 않음), 금번 사건후 확인된 파손 매커니즘을 확인할 수\n있는 적절한 점검이 시행되지 않았으며, 한빛 3호기의 운전경험에 대해 별\n도의 시정조치계획을 수립하지 않고 종결하였음을 확인하였다(한빛 1호기\n에서는 운전경험반영 프로세스가 아닌 별도의 자체계획으로 교체계획을 수\n립하였음). 또한, 한빛 1호기는 한빛 3호기와 달리 운전 중 신축이음매 밀\n- 6 -",
          "paragraph_text": "상업운전(‘85년) 이후 신축이음매가 교체되지 않았고(제작사 매뉴얼에도 사\n용수명이 명시되지 않음), 금번 사건후 확인된 파손 매커니즘을 확인할 수\n있는 적절한 점검이 시행되지 않았으며, 한빛 3호기의 운전경험에 대해 별\n도의 시정조치계획을 수립하지 않고 종결하였음을 확인하였다(한빛 1호기\n에서는 운전경험반영 프로세스가 아닌 별도의 자체계획으로 교체계획을 수\n립하였음). 또한, 한빛 1호기는 한빛 3호기와 달리 운전 중 신축이음매 밀\n- 6 -"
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
      "decision": "insufficient",
      "basis": "n/a",
      "evidence_level": "none",
      "confidence": "medium",
      "evidence": [],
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
          "para_id": "ROOT-016-p010-03",
          "header": "[ROOT-016-p010-03] (PDF 10쪽 · 인쇄 9쪽 · §사건요약)",
          "quote": "적절하게 수행하였음을 확인하였다. 다만, 터빈구동 보조급수펌프 정지상태\n를 인지하지 못하였고, 비상운전절차서 필수안전기능 상태추적점검(진단-0,\n‘필수안전기능 상태 추적도’)을 수행하지 않았음을 확인하였다. 당시 운전원",
          "paragraph_text": "적절하게 수행하였음을 확인하였다. 다만, 터빈구동 보조급수펌프 정지상태\n를 인지하지 못하였고, 비상운전절차서 필수안전기능 상태추적점검(진단-0,\n‘필수안전기능 상태 추적도’)을 수행하지 않았음을 확인하였다. 당시 운전원"
        },
        {
          "para_id": "ROOT-016-p010-04",
          "header": "[ROOT-016-p010-04] (PDF 10쪽 · 인쇄 9쪽 · §사건요약)",
          "quote": "은, 절차를 수행하지는 않았지만 필수안전기능이 유지되고 있었다는 것을 확\n인은 하였다(근거: 면담결과(안전변수지시계통을 통해 필수안전기능 건전성\n점검 가능함)를 현장확인을 통해 검증).\n※ 당시 운전원이 진단-0 절차에 따라 독립적으로 필수안전기능을 확인하였다면, 터\n빈구동 보조급수펌프 정지 상태를 인지하였을 가능성이 있다고 판단함",
          "paragraph_text": "은, 절차를 수행하지는 않았지만 필수안전기능이 유지되고 있었다는 것을 확\n인은 하였다(근거: 면담결과(안전변수지시계통을 통해 필수안전기능 건전성\n점검 가능함)를 현장확인을 통해 검증).\n※ 당시 운전원이 진단-0 절차에 따라 독립적으로 필수안전기능을 확인하였다면, 터\n빈구동 보조급수펌프 정지 상태를 인지하였을 가능성이 있다고 판단함"
        }
      ],
      "counter_evidence": []
    }
  ]
}
```
