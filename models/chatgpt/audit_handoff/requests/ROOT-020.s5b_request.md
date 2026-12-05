# ROOT-020 감사 전달 안내

이 파일 하나에 정본 감사 프롬프트, 출력 스키마, 해당 사건의 블라인드 입력이 모두 포함되어 있습니다.
ChatGPT 이외의 모델을 사용하는 새 대화에서 이 파일 하나만 전달하세요. 해당 사건을 독립 분석했던 기존 대화는 사용하지 마세요.

결과는 아래 출력 스키마의 JSON 객체 하나로 작성하고 파일명을 **ROOT-020.s5b_audit.json**으로 저장해 주세요.
최상위 필드는 `auditor_mode`, `items` 두 개입니다. `case_id`, `model`, `s5a_deterministic` 또는 `s5b_blind_audit` 감싸기를 추가하지 않습니다.
파일명으로 사건을 식별합니다. `auditor_mode`에는 실제 감사 모델명과 독립 블라인드 감사임을 적습니다.
입력 속성 **38개**를 제공 순서대로 빠짐없이 반환하고 `original_decision`은 입력 `decision`을 그대로 복사합니다.
기존 판정의 유지 여부는 `suggested_decision`과 `route`에 기록하세요. 원저자의 사유는 제공되지 않으므로 그 의도를 추정해 사실처럼 쓰지 않습니다.
부분 응답이나 잘린 JSON을 완성 결과로 제출하지 마세요. 결과를 나눠 작성해야 했다면 같은 사건의 항목을 모두 모아 한 JSON으로 완성해 반환하세요.
감사 결과가 모두 pass여도 전문가 승인·배포 상태는 `approved=false`, `can_ship=false`로 유지됩니다. 이 두 상태는 관리 정보이며 반환 스키마 밖의 키로 추가하지 않습니다.

이후 내용은 기존 전달 파일에서 가져온 정본 지침·스키마·블라인드 입력입니다.

# ROOT-020 독립 블라인드 감사 요청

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
  "case_id": "ROOT-020",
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
      "basis": "not_covered",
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
      "basis": "not_covered",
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
      "decision": "insufficient",
      "basis": "not_covered",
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
          "para_id": "ROOT-020-p009-04",
          "header": "[ROOT-020-p009-04] (PDF 9쪽 · 인쇄 8쪽 · §표지)",
          "quote": "○ 원전운영자는 사건의 재발원인으로 최초 결함 발생시(‘11.12.15) 원인분석이 미흡하\n였던 점과 해당 보수용접부위에 대한 비파괴검사 주기가 부적절하였던 것을 원인으\n로 평가하였다.\n- ‘11.12.15일 최초 결함/누설 발생 당시 원인분석결과는 용접결함이 원인인 것으로",
          "paragraph_text": "○ 원전운영자는 사건의 재발원인으로 최초 결함 발생시(‘11.12.15) 원인분석이 미흡하\n였던 점과 해당 보수용접부위에 대한 비파괴검사 주기가 부적절하였던 것을 원인으\n로 평가하였다.\n- ‘11.12.15일 최초 결함/누설 발생 당시 원인분석결과는 용접결함이 원인인 것으로"
        },
        {
          "para_id": "ROOT-020-p009-05",
          "header": "[ROOT-020-p009-05] (PDF 9쪽 · 인쇄 8쪽 · §표지)",
          "quote": "평가하여 결함부위 보수용접을 실시하고 보수용접부위를 포함한 유사부위에 대한\n확대검사를 실시하였음.\n- 결함발생부위는 2인치 소구경배관의 용접부로 장기 가동중검사 계획서상의 비파",
          "paragraph_text": "평가하여 결함부위 보수용접을 실시하고 보수용접부위를 포함한 유사부위에 대한\n확대검사를 실시하였음.\n- 결함발생부위는 2인치 소구경배관의 용접부로 장기 가동중검사 계획서상의 비파"
        },
        {
          "para_id": "ROOT-020-p009-07",
          "header": "[ROOT-020-p009-07] (PDF 9쪽 · 인쇄 8쪽 · §표지)",
          "quote": "⇒ 검토결과 최초 사건발생시(‘11.12) 원인분석과정에서 설계적합성, 시공적합성, 현장\n검증 등 종합검토가 미흡하였던 점과, 해당 보수용접부위 비파괴검사 주기가 사건\n의 재발을 방지할 수 있도록 적절히 설정되지 못한 점을 재발원인으로 평가한 결\n과는 타당함.\n3.2\n보수 정비 적절성 평가",
          "paragraph_text": "⇒ 검토결과 최초 사건발생시(‘11.12) 원인분석과정에서 설계적합성, 시공적합성, 현장\n검증 등 종합검토가 미흡하였던 점과, 해당 보수용접부위 비파괴검사 주기가 사건\n의 재발을 방지할 수 있도록 적절히 설정되지 못한 점을 재발원인으로 평가한 결\n과는 타당함.\n3.2\n보수 정비 적절성 평가"
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-020-p008-02",
          "header": "[ROOT-020-p008-02] (PDF 8쪽 · 인쇄 7쪽 · §표지)",
          "quote": "건, 재료물성, 경계조건등이 적절히 고려된 것으로 판단됨. 사업자가 수행한 피로누\n적계수평가는 용접잔류응력, 탄소성 보정계수 등의 영향을 보수적으로 고려하여 적\n절히 수행된 것으로 판단됨. 균열성장평가에 대해 검토한 결과, ASME Sec.XI\nAppendix A12)에 따라 수행되었으며, 해석조건도 타당함을 확인하였음\n- (평가 결과의 타당성) 사업자평가결과 검토결과, PH-29 지지대의 고착에 의해\nPCV5 밸브 전단과 2‘’ 배관 연결부에 설계 시 고려하지 않은 추가응력이 발생하여",
          "paragraph_text": "건, 재료물성, 경계조건등이 적절히 고려된 것으로 판단됨. 사업자가 수행한 피로누\n적계수평가는 용접잔류응력, 탄소성 보정계수 등의 영향을 보수적으로 고려하여 적\n절히 수행된 것으로 판단됨. 균열성장평가에 대해 검토한 결과, ASME Sec.XI\nAppendix A12)에 따라 수행되었으며, 해석조건도 타당함을 확인하였음\n- (평가 결과의 타당성) 사업자평가결과 검토결과, PH-29 지지대의 고착에 의해\nPCV5 밸브 전단과 2‘’ 배관 연결부에 설계 시 고려하지 않은 추가응력이 발생하여"
        },
        {
          "para_id": "ROOT-020-p008-03",
          "header": "[ROOT-020-p008-03] (PDF 8쪽 · 인쇄 7쪽 · §표지)",
          "quote": "설계시 고려된 열천이하중(12,700회) 이하인 2주기 운전횟수(582회)에서 결함이 성\n장한 것으로 판단한 것은 적절함.\n- 따라서, 응력해석, 피로누적계수평가 및 균열성장평가 결과를 검토한 결과, 사건유\n발 원인 분석 결과가 타당한 것으로 판단됨\n3.1.4\n가압기 증기배출밸브 운전으로 인한 영향",
          "paragraph_text": "설계시 고려된 열천이하중(12,700회) 이하인 2주기 운전횟수(582회)에서 결함이 성\n장한 것으로 판단한 것은 적절함.\n- 따라서, 응력해석, 피로누적계수평가 및 균열성장평가 결과를 검토한 결과, 사건유\n발 원인 분석 결과가 타당한 것으로 판단됨\n3.1.4\n가압기 증기배출밸브 운전으로 인한 영향"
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
          "para_id": "ROOT-020-p004-06",
          "header": "[ROOT-020-p004-06] (PDF 4쪽 · 인쇄 3쪽 · §표지)",
          "quote": "○ 이 사건은 2011.12.15일 월성4호기(동일호기)에서 발생한 사건과 결함 및 누설 발생\n위치가 동일하며, 월성3호기에서도 2012.3.25일 동일부위에 결함이 확인되어 보수용\n접이 수행된 바 있다.",
          "paragraph_text": "○ 이 사건은 2011.12.15일 월성4호기(동일호기)에서 발생한 사건과 결함 및 누설 발생\n위치가 동일하며, 월성3호기에서도 2012.3.25일 동일부위에 결함이 확인되어 보수용\n접이 수행된 바 있다."
        },
        {
          "para_id": "ROOT-020-p009-05",
          "header": "[ROOT-020-p009-05] (PDF 9쪽 · 인쇄 8쪽 · §표지)",
          "quote": "평가하여 결함부위 보수용접을 실시하고 보수용접부위를 포함한 유사부위에 대한\n확대검사를 실시하였음.\n- 결함발생부위는 2인치 소구경배관의 용접부로 장기 가동중검사 계획서상의 비파",
          "paragraph_text": "평가하여 결함부위 보수용접을 실시하고 보수용접부위를 포함한 유사부위에 대한\n확대검사를 실시하였음.\n- 결함발생부위는 2인치 소구경배관의 용접부로 장기 가동중검사 계획서상의 비파"
        },
        {
          "para_id": "ROOT-020-p009-07",
          "header": "[ROOT-020-p009-07] (PDF 9쪽 · 인쇄 8쪽 · §표지)",
          "quote": "⇒ 검토결과 최초 사건발생시(‘11.12) 원인분석과정에서 설계적합성, 시공적합성, 현장\n검증 등 종합검토가 미흡하였던 점과, 해당 보수용접부위 비파괴검사 주기가 사건\n의 재발을 방지할 수 있도록 적절히 설정되지 못한 점을 재발원인으로 평가한 결\n과는 타당함.\n3.2\n보수 정비 적절성 평가",
          "paragraph_text": "⇒ 검토결과 최초 사건발생시(‘11.12) 원인분석과정에서 설계적합성, 시공적합성, 현장\n검증 등 종합검토가 미흡하였던 점과, 해당 보수용접부위 비파괴검사 주기가 사건\n의 재발을 방지할 수 있도록 적절히 설정되지 못한 점을 재발원인으로 평가한 결\n과는 타당함.\n3.2\n보수 정비 적절성 평가"
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-020-p010-02",
          "header": "[ROOT-020-p010-02] (PDF 10쪽 · 인쇄 9쪽 · §표지)",
          "quote": "○ 현장조사팀은 2011년 수행한 용접부의 건전성을 서류검토, 면담 및 입회를 통하여\n용접절차시방서 및 용접절차인정기록서의 용접변수가 코드요건에 따라 다음과 같이\n적합하게 선정되었음을 확인하였다.\n항목\n적용 방법\n코드 요건\n적합성 여부\n결함제거작업\n그라인더 제거\nMIA 4150\n적합\n용접방법\nGTAW\nMQW 2810-5\n적합\n재료확인\n배관 SA106\n밸브 SA351\nMDF A106\nMDF A351\n적합\n적합\n용접재료 확인\n용접봉 ER309L\nMDW 5.9\n적합\n층간온도\n260℃ (P1)\n170℃ (P8)\nMQW 2825\n적합\n적합\n전류범위\n70~160A\nMQW 2828\n적합\n전압범위\n10~20V\nMQW 2828\n적합\n용접사자격\nGTAW로 인증\nMQW 3000\n적합",
          "paragraph_text": "○ 현장조사팀은 2011년 수행한 용접부의 건전성을 서류검토, 면담 및 입회를 통하여\n용접절차시방서 및 용접절차인정기록서의 용접변수가 코드요건에 따라 다음과 같이\n적합하게 선정되었음을 확인하였다.\n항목\n적용 방법\n코드 요건\n적합성 여부\n결함제거작업\n그라인더 제거\nMIA 4150\n적합\n용접방법\nGTAW\nMQW 2810-5\n적합\n재료확인\n배관 SA106\n밸브 SA351\nMDF A106\nMDF A351\n적합\n적합\n용접재료 확인\n용접봉 ER309L\nMDW 5.9\n적합\n층간온도\n260℃ (P1)\n170℃ (P8)\nMQW 2825\n적합\n적합\n전류범위\n70~160A\nMQW 2828\n적합\n전압범위\n10~20V\nMQW 2828\n적합\n용접사자격\nGTAW로 인증\nMQW 3000\n적합"
        }
      ]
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
          "para_id": "ROOT-020-p009-06",
          "header": "[ROOT-020-p009-06] (PDF 9쪽 · 인쇄 8쪽 · §표지)",
          "quote": "괴검사 대상이 아니며, ‘11년 최초 사건 발생후 3주기 2차(’18.2월 예정) 및 4차\n(‘21.11월 예정) 계획에 반영되어 금번 계획예방정비 기간 중 비파괴검사가 수행되\n지 못함.",
          "paragraph_text": "괴검사 대상이 아니며, ‘11년 최초 사건 발생후 3주기 2차(’18.2월 예정) 및 4차\n(‘21.11월 예정) 계획에 반영되어 금번 계획예방정비 기간 중 비파괴검사가 수행되\n지 못함."
        },
        {
          "para_id": "ROOT-020-p009-07",
          "header": "[ROOT-020-p009-07] (PDF 9쪽 · 인쇄 8쪽 · §표지)",
          "quote": "⇒ 검토결과 최초 사건발생시(‘11.12) 원인분석과정에서 설계적합성, 시공적합성, 현장\n검증 등 종합검토가 미흡하였던 점과, 해당 보수용접부위 비파괴검사 주기가 사건\n의 재발을 방지할 수 있도록 적절히 설정되지 못한 점을 재발원인으로 평가한 결\n과는 타당함.\n3.2\n보수 정비 적절성 평가",
          "paragraph_text": "⇒ 검토결과 최초 사건발생시(‘11.12) 원인분석과정에서 설계적합성, 시공적합성, 현장\n검증 등 종합검토가 미흡하였던 점과, 해당 보수용접부위 비파괴검사 주기가 사건\n의 재발을 방지할 수 있도록 적절히 설정되지 못한 점을 재발원인으로 평가한 결\n과는 타당함.\n3.2\n보수 정비 적절성 평가"
        },
        {
          "para_id": "ROOT-020-p007-12",
          "header": "[ROOT-020-p007-12] (PDF 7쪽 · 인쇄 6쪽 · §표지)",
          "quote": "평가를 수행한 결과, 11‘.12월 보수이후 PCV 5 밸브 운전횟수인 582회 도달시간인\n2014.6월 이내에서 관통결함으로 충분히 성장할 수 있음을 확인함.",
          "paragraph_text": "평가를 수행한 결과, 11‘.12월 보수이후 PCV 5 밸브 운전횟수인 582회 도달시간인\n2014.6월 이내에서 관통결함으로 충분히 성장할 수 있음을 확인함."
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
          "para_id": "ROOT-020-p007-06",
          "header": "[ROOT-020-p007-06] (PDF 7쪽 · 인쇄 6쪽 · §표지)",
          "quote": "영향을 미칠 수 있는 조사대상 방진기 및 지지대가 적절히 선정되었음을 확인하\n였다. 또한 현장입회(‘14.6.25)를 통해, PH-29의 설치 상태가 허용기준(1/16’‘)을 불\n만족하는 접촉상태(고착)임을 확인하였다. 또한 설계대로 설치된 경우에는 축방향\n구속이 없어 접촉되지 않을 것으로 예상되므로 원전사업자가 추정한 시공불량이\n원인인 것으로 판단한다.\n3.1.3",
          "paragraph_text": "영향을 미칠 수 있는 조사대상 방진기 및 지지대가 적절히 선정되었음을 확인하\n였다. 또한 현장입회(‘14.6.25)를 통해, PH-29의 설치 상태가 허용기준(1/16’‘)을 불\n만족하는 접촉상태(고착)임을 확인하였다. 또한 설계대로 설치된 경우에는 축방향\n구속이 없어 접촉되지 않을 것으로 예상되므로 원전사업자가 추정한 시공불량이\n원인인 것으로 판단한다.\n3.1.3"
        },
        {
          "para_id": "ROOT-020-p007-09",
          "header": "[ROOT-020-p007-09] (PDF 7쪽 · 인쇄 6쪽 · §표지)",
          "quote": "부에 설계시 고려하지 않은 추가응력이 발생하며, 해석 상 최대 응력 발생위치가\n실제 결함이 발생한 위치와 동일위치임을 확인함.\n- 초기 결함발생 가능성 판단을 위해 누적피로계수11)를 평가한 결과, 설계기준치\n≤",
          "paragraph_text": "부에 설계시 고려하지 않은 추가응력이 발생하며, 해석 상 최대 응력 발생위치가\n실제 결함이 발생한 위치와 동일위치임을 확인함.\n- 초기 결함발생 가능성 판단을 위해 누적피로계수11)를 평가한 결과, 설계기준치\n≤"
        },
        {
          "para_id": "ROOT-020-p007-10",
          "header": "[ROOT-020-p007-10] (PDF 7쪽 · 인쇄 6쪽 · §표지)",
          "quote": "(CUF 1)를 초과하는 최소 1.463으로 계산되었으며, 이 경우 피로균열이 발생하는",
          "paragraph_text": "(CUF 1)를 초과하는 최소 1.463으로 계산되었으며, 이 경우 피로균열이 발생하는"
        },
        {
          "para_id": "ROOT-020-p007-11",
          "header": "[ROOT-020-p007-11] (PDF 7쪽 · 인쇄 6쪽 · §표지)",
          "quote": "것으로 평가되었음. 추가적으로 용접잔류응력, 환경피로, 탄소성보정계수 영향 등\n을 고려하여 평가한 경우, CUF값이 1.463 이상으로 피로균열발생 가능성이 더욱\n높아짐을 확인함.\n- 초기결함으로부터 관통결함으로 성장되기까지의 소요시간 계산을 위해 결함성장",
          "paragraph_text": "것으로 평가되었음. 추가적으로 용접잔류응력, 환경피로, 탄소성보정계수 영향 등\n을 고려하여 평가한 경우, CUF값이 1.463 이상으로 피로균열발생 가능성이 더욱\n높아짐을 확인함.\n- 초기결함으로부터 관통결함으로 성장되기까지의 소요시간 계산을 위해 결함성장"
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-020-p006-09",
          "header": "[ROOT-020-p006-09] (PDF 6쪽 · 인쇄 5쪽 · §표지)",
          "quote": "를 검토한 결과, 증기배출계통 배관설계는 ASME Sec.III NB-36009) 및 CSA\nCAN3-N289.2.-M8110)에 따라 적합하게 수행되었음을 확인함. 또한 응력해석보고",
          "paragraph_text": "를 검토한 결과, 증기배출계통 배관설계는 ASME Sec.III NB-36009) 및 CSA\nCAN3-N289.2.-M8110)에 따라 적합하게 수행되었음을 확인함. 또한 응력해석보고"
        },
        {
          "para_id": "ROOT-020-p006-10",
          "header": "[ROOT-020-p006-10] (PDF 6쪽 · 인쇄 5쪽 · §표지)",
          "quote": "서(86-33300-SR-001 Rev.1) 검토를 통해, 증기배출밸브(63332-PCV5)와 연결된 파손\n된 2’‘ 배관의 누적피로계수가 0.879로 설계허용기준은(1이하) 만족하나 취약부위\n로써 지속적인 감시가 필요한 부위임을 확인함.\n3.1.2.2",
          "paragraph_text": "서(86-33300-SR-001 Rev.1) 검토를 통해, 증기배출밸브(63332-PCV5)와 연결된 파손\n된 2’‘ 배관의 누적피로계수가 0.879로 설계허용기준은(1이하) 만족하나 취약부위\n로써 지속적인 감시가 필요한 부위임을 확인함.\n3.1.2.2"
        }
      ]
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
    }
  ]
}
```
