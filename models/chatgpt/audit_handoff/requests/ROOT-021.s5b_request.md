# ROOT-021 감사 전달 안내

이 파일 하나에 정본 감사 프롬프트, 출력 스키마, 해당 사건의 블라인드 입력이 모두 포함되어 있습니다.
ChatGPT 이외의 모델을 사용하는 새 대화에서 이 파일 하나만 전달하세요. 해당 사건을 독립 분석했던 기존 대화는 사용하지 마세요.

결과는 아래 출력 스키마의 JSON 객체 하나로 작성하고 파일명을 **ROOT-021.s5b_audit.json**으로 저장해 주세요.
최상위 필드는 `auditor_mode`, `items` 두 개입니다. `case_id`, `model`, `s5a_deterministic` 또는 `s5b_blind_audit` 감싸기를 추가하지 않습니다.
파일명으로 사건을 식별합니다. `auditor_mode`에는 실제 감사 모델명과 독립 블라인드 감사임을 적습니다.
입력 속성 **38개**를 제공 순서대로 빠짐없이 반환하고 `original_decision`은 입력 `decision`을 그대로 복사합니다.
기존 판정의 유지 여부는 `suggested_decision`과 `route`에 기록하세요. 원저자의 사유는 제공되지 않으므로 그 의도를 추정해 사실처럼 쓰지 않습니다.
부분 응답이나 잘린 JSON을 완성 결과로 제출하지 마세요. 결과를 나눠 작성해야 했다면 같은 사건의 항목을 모두 모아 한 JSON으로 완성해 반환하세요.
감사 결과가 모두 pass여도 전문가 승인·배포 상태는 `approved=false`, `can_ship=false`로 유지됩니다. 이 두 상태는 관리 정보이며 반환 스키마 밖의 키로 추가하지 않습니다.

이후 내용은 기존 전달 파일에서 가져온 정본 지침·스키마·블라인드 입력입니다.

# ROOT-021 독립 블라인드 감사 요청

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
  "case_id": "ROOT-021",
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-021-p006-05",
          "header": "[ROOT-021-p006-05] (PDF 6쪽 · 인쇄 4쪽 · §3.1.3)",
          "quote": "형 원전은 (-) 전원이 공통연결, 프라마톰 및 캔두형 원전은 분리연결로 설계되\n었다.\n- 이번에 문제가 된 (-) 전원 공통연결에 대해, 시공중 한빛 원전 2호기 최초설치\n(‘11.9.30) 후 고리 4호기에서 설치중 문제점이 발견되어 현장수정(‘11.10월) 및",
          "paragraph_text": "형 원전은 (-) 전원이 공통연결, 프라마톰 및 캔두형 원전은 분리연결로 설계되\n었다.\n- 이번에 문제가 된 (-) 전원 공통연결에 대해, 시공중 한빛 원전 2호기 최초설치\n(‘11.9.30) 후 고리 4호기에서 설치중 문제점이 발견되어 현장수정(‘11.10월) 및"
        },
        {
          "para_id": "ROOT-021-p006-06",
          "header": "[ROOT-021-p006-06] (PDF 6쪽 · 인쇄 4쪽 · §3.1.3)",
          "quote": "시공이 이루어졌고 이후 고리 1,2호기에 대해 동일 작업팀에 의해 수정내용이\n반영되어 시공되었다. 그러나 이미 시공이 완료된 한빛 1발전소에 대해서는 공\n급사의 수정내용 미통보로 인해 이러한 수정 내용이 반영되지 않았다.\n※ 표준형 원전의 경우 시공중 동 사항이 확인되어 도면 수정을 통해 문제점이 확인되었음.\n- 4 -",
          "paragraph_text": "시공이 이루어졌고 이후 고리 1,2호기에 대해 동일 작업팀에 의해 수정내용이\n반영되어 시공되었다. 그러나 이미 시공이 완료된 한빛 1발전소에 대해서는 공\n급사의 수정내용 미통보로 인해 이러한 수정 내용이 반영되지 않았다.\n※ 표준형 원전의 경우 시공중 동 사항이 확인되어 도면 수정을 통해 문제점이 확인되었음.\n- 4 -"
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-021-p005-06",
          "header": "[ROOT-021-p005-06] (PDF 5쪽 · 인쇄 3쪽 · §3.1.3)",
          "quote": "금번의 시험회로 오류는 당초의 설계오류와 시공중 타 발전소(고리 2발전소)에서의\n오류 개선을 위한 설계변경사항이 한빛 1발전소에 반영되지 않아 발생하였고, 이는\n타 원전 동일 설비에 대한 공급사와 한수원의 설계확인 및 관리가 미흡하였기 때문\n에 발생한 것으로 확인되었으며, 세부 점검사항은 다음과 같다.\n[회로 설치]",
          "paragraph_text": "금번의 시험회로 오류는 당초의 설계오류와 시공중 타 발전소(고리 2발전소)에서의\n오류 개선을 위한 설계변경사항이 한빛 1발전소에 반영되지 않아 발생하였고, 이는\n타 원전 동일 설비에 대한 공급사와 한수원의 설계확인 및 관리가 미흡하였기 때문\n에 발생한 것으로 확인되었으며, 세부 점검사항은 다음과 같다.\n[회로 설치]"
        },
        {
          "para_id": "ROOT-021-p007-01",
          "header": "[ROOT-021-p007-01] (PDF 7쪽 · 인쇄 5쪽 · §3.1.3)",
          "quote": "○ 또한 한수원의 설계변경 관리체계에 대해 검토한 결과, 설계변경관리절차서(표준\n정비-9044A, rev.1)에 ASTS 초기 설치를 위한 설계변경서 승인(rev. 0, ‘11.8.1) 후\n추가 개정내용에 대한 타 원전 전파 절차 미비로 상기의 설계변경 사항이 한빛 1\n발전소에 적절히 반영되지 못한 것이 확인되었다.\n[시험관리 및 절차]",
          "paragraph_text": "○ 또한 한수원의 설계변경 관리체계에 대해 검토한 결과, 설계변경관리절차서(표준\n정비-9044A, rev.1)에 ASTS 초기 설치를 위한 설계변경서 승인(rev. 0, ‘11.8.1) 후\n추가 개정내용에 대한 타 원전 전파 절차 미비로 상기의 설계변경 사항이 한빛 1\n발전소에 적절히 반영되지 못한 것이 확인되었다.\n[시험관리 및 절차]"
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
          "para_id": "ROOT-021-p007-03",
          "header": "[ROOT-021-p007-03] (PDF 7쪽 · 인쇄 5쪽 · §3.1.3)",
          "quote": "요시험으로 분류되지 않았고 작업전회의에서 ‘시험 중 원자로정지 유발 가능성’\n등 중요 사항이 사전에 검토되지 않았다.\n- ASTS 채널별 기능시험을 진행하는 과정에서 M-G set 출력차단기 개방여부를",
          "paragraph_text": "요시험으로 분류되지 않았고 작업전회의에서 ‘시험 중 원자로정지 유발 가능성’\n등 중요 사항이 사전에 검토되지 않았다.\n- ASTS 채널별 기능시험을 진행하는 과정에서 M-G set 출력차단기 개방여부를"
        },
        {
          "para_id": "ROOT-021-p005-11",
          "header": "[ROOT-021-p005-11] (PDF 5쪽 · 인쇄 3쪽 · §3.1.3)",
          "quote": "우회/차단 스위치를 Close한 상태에서 채널트립 신호 인가시 M-G set 출력차단\n기 개방여부를 확인하는 것이었으므로 오류사항을 확인할 수 없었다.\n- 3 -",
          "paragraph_text": "우회/차단 스위치를 Close한 상태에서 채널트립 신호 인가시 M-G set 출력차단\n기 개방여부를 확인하는 것이었으므로 오류사항을 확인할 수 없었다.\n- 3 -"
        },
        {
          "para_id": "ROOT-021-p006-03",
          "header": "[ROOT-021-p006-03] (PDF 6쪽 · 인쇄 4쪽 · §3.1.3)",
          "quote": "회/차단 스위치를 Close한 상태에서 M-G set 출력차단기가 개방됨을 확인하는\n시험(교정절차서, 주기-6762D, 매 OH기간)만 수행된 것으로 확인되었다.\n※ ASTS 기능시험은 기능시험절차서(주기-6762E, 6개월 주기)에 따라 각 구성논리가 적\n합하게 작동함을 확인하기 위한 시험으로써, 가압된 M-G set가 연결된 상태에서 한\n채널씩 우회/차단 스위치를 Open하고, 지진모의신호를 주입하여 ASTS 채널트립 신호\n발생여부를 확인하는 시험은 이번이 처음이었음\n<참고: 한빛 2호기 설비 시험 수행 현황>\n시험\n시험일\n현장인수\n시험내용\nM-G set\n우회/차단 스위치\n설치시\n(‘11.9월)\n미연결\nOpen\n연결\n매 주기 수행\n기능시험\n시험절차서\n오류 확인\n가능여부\n확인안됨\nClose\n인수시험\n절차서\n미연결\nOpen\n주기-6762E\n확인안됨\n‘13.11월\n연결\nClose\n주기-6762D\n확인안됨\n‘14.2월\n연결\nOpen\n주기-6762E\n확인가능\n확인안됨\n[설계변경 관리]",
          "paragraph_text": "회/차단 스위치를 Close한 상태에서 M-G set 출력차단기가 개방됨을 확인하는\n시험(교정절차서, 주기-6762D, 매 OH기간)만 수행된 것으로 확인되었다.\n※ ASTS 기능시험은 기능시험절차서(주기-6762E, 6개월 주기)에 따라 각 구성논리가 적\n합하게 작동함을 확인하기 위한 시험으로써, 가압된 M-G set가 연결된 상태에서 한\n채널씩 우회/차단 스위치를 Open하고, 지진모의신호를 주입하여 ASTS 채널트립 신호\n발생여부를 확인하는 시험은 이번이 처음이었음\n<참고: 한빛 2호기 설비 시험 수행 현황>\n시험\n시험일\n현장인수\n시험내용\nM-G set\n우회/차단 스위치\n설치시\n(‘11.9월)\n미연결\nOpen\n연결\n매 주기 수행\n기능시험\n시험절차서\n오류 확인\n가능여부\n확인안됨\nClose\n인수시험\n절차서\n미연결\nOpen\n주기-6762E\n확인안됨\n‘13.11월\n연결\nClose\n주기-6762D\n확인안됨\n‘14.2월\n연결\nOpen\n주기-6762E\n확인가능\n확인안됨\n[설계변경 관리]"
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
          "para_id": "ROOT-021-p005-06",
          "header": "[ROOT-021-p005-06] (PDF 5쪽 · 인쇄 3쪽 · §3.1.3)",
          "quote": "금번의 시험회로 오류는 당초의 설계오류와 시공중 타 발전소(고리 2발전소)에서의\n오류 개선을 위한 설계변경사항이 한빛 1발전소에 반영되지 않아 발생하였고, 이는\n타 원전 동일 설비에 대한 공급사와 한수원의 설계확인 및 관리가 미흡하였기 때문\n에 발생한 것으로 확인되었으며, 세부 점검사항은 다음과 같다.\n[회로 설치]",
          "paragraph_text": "금번의 시험회로 오류는 당초의 설계오류와 시공중 타 발전소(고리 2발전소)에서의\n오류 개선을 위한 설계변경사항이 한빛 1발전소에 반영되지 않아 발생하였고, 이는\n타 원전 동일 설비에 대한 공급사와 한수원의 설계확인 및 관리가 미흡하였기 때문\n에 발생한 것으로 확인되었으며, 세부 점검사항은 다음과 같다.\n[회로 설치]"
        },
        {
          "para_id": "ROOT-021-p005-08",
          "header": "[ROOT-021-p005-08] (PDF 5쪽 · 인쇄 3쪽 · §3.1.3)",
          "quote": "로 연결되었기 때문에 시험, 점검 등을 위해 우회(Bypass)/차단(Defeat) 스위치\n를 개방(Open) 하더라도 시험 절차에 따라 가상의 지진신호를 인가하면 M-G\nset의 Shunt Trip Relay가 작동하여 M-G set 출력차단기가 개방되도록 회로가",
          "paragraph_text": "로 연결되었기 때문에 시험, 점검 등을 위해 우회(Bypass)/차단(Defeat) 스위치\n를 개방(Open) 하더라도 시험 절차에 따라 가상의 지진신호를 인가하면 M-G\nset의 Shunt Trip Relay가 작동하여 M-G set 출력차단기가 개방되도록 회로가"
        },
        {
          "para_id": "ROOT-021-p005-09",
          "header": "[ROOT-021-p005-09] (PDF 5쪽 · 인쇄 3쪽 · §3.1.3)",
          "quote": "잘못 설치되어 있었음을 확인하였다.\n※ 정상운전 중 우회/차단 스위치는 Close 되어있어 실제 기준값(중력가속도 0.19g) 이상\n의 지진이 발생하면 원자로가 자동정지 되도록 설계되어 있으며, 한빛 1,2호기를 제외\n한 국내 전 원전은 (-) 전원 공통선이 정상적으로 분리되어 있음",
          "paragraph_text": "잘못 설치되어 있었음을 확인하였다.\n※ 정상운전 중 우회/차단 스위치는 Close 되어있어 실제 기준값(중력가속도 0.19g) 이상\n의 지진이 발생하면 원자로가 자동정지 되도록 설계되어 있으며, 한빛 1,2호기를 제외\n한 국내 전 원전은 (-) 전원 공통선이 정상적으로 분리되어 있음"
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-021-p004-07",
          "header": "[ROOT-021-p004-07] (PDF 4쪽 · 인쇄 2쪽 · §표지)",
          "quote": "⇒ 주증기관 저-압력 신호는 감소하는 주증기 압력값을 기초로 보상함수를 활용한 주\n증기 압력 계산에 의해 발생한 것으로 그 타당성이 확인되었으므로 안전주입 및\n원자로 자동정지 원인 평가는 타당하다. 다만, 사건조사팀은 현재의 설계개념, 즉\nASTS 작동에 의한 M-G set 출력차단기 개방 시 발생할 수 있는 안전주입 발생",
          "paragraph_text": "⇒ 주증기관 저-압력 신호는 감소하는 주증기 압력값을 기초로 보상함수를 활용한 주\n증기 압력 계산에 의해 발생한 것으로 그 타당성이 확인되었으므로 안전주입 및\n원자로 자동정지 원인 평가는 타당하다. 다만, 사건조사팀은 현재의 설계개념, 즉\nASTS 작동에 의한 M-G set 출력차단기 개방 시 발생할 수 있는 안전주입 발생"
        },
        {
          "para_id": "ROOT-021-p008-04",
          "header": "[ROOT-021-p008-04] (PDF 8쪽 · 인쇄 6쪽 · §3.1.3)",
          "quote": "및 주증기계통의 압력은 각각 163.4㎏/㎠ 및 79.2㎏/㎠까지 상승하였으나, 이는\n설계압력 이하(약 174.7/83.3㎏/㎠)로 충분한 여유도가 있음을 확인하였다.",
          "paragraph_text": "및 주증기계통의 압력은 각각 163.4㎏/㎠ 및 79.2㎏/㎠까지 상승하였으나, 이는\n설계압력 이하(약 174.7/83.3㎏/㎠)로 충분한 여유도가 있음을 확인하였다."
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
          "para_id": "ROOT-021-p007-04",
          "header": "[ROOT-021-p007-04] (PDF 7쪽 · 인쇄 5쪽 · §3.1.3)",
          "quote": "확인하는 단계가 절차에 반영되어 있지 않았다.",
          "paragraph_text": "확인하는 단계가 절차에 반영되어 있지 않았다."
        },
        {
          "para_id": "ROOT-021-p007-07",
          "header": "[ROOT-021-p007-07] (PDF 7쪽 · 인쇄 5쪽 · §3.1.3)",
          "quote": "운전원의 경보 확인(Acknowledge) 및 Reset 과정에서 M-G set 출력차단기가\n개방상태임에도 불구하고 경보가 소멸되어 시스템이 정상인 것으로 인식하였다.\n- M-G set 출력차단기 개방 시 경보 발생 여부에 대하여 경보절차서(주제어실에\n“Rod Drive M-G set Trouble” 경보 발생) 및 경보논리도(해당 경보 미발생)에",
          "paragraph_text": "운전원의 경보 확인(Acknowledge) 및 Reset 과정에서 M-G set 출력차단기가\n개방상태임에도 불구하고 경보가 소멸되어 시스템이 정상인 것으로 인식하였다.\n- M-G set 출력차단기 개방 시 경보 발생 여부에 대하여 경보절차서(주제어실에\n“Rod Drive M-G set Trouble” 경보 발생) 및 경보논리도(해당 경보 미발생)에"
        },
        {
          "para_id": "ROOT-021-p007-08",
          "header": "[ROOT-021-p007-08] (PDF 7쪽 · 인쇄 5쪽 · §3.1.3)",
          "quote": "기술된 내용 간의 차이점이 확인되었다.\n※ 면담결과, 주제어실 운전원은 경보절차서와 같이 상기 경보발생을 예상하고 있었으나,\n해당 경보가 발생하지 않아 출력차단기가 개방되었음을 인지하기 어려웠다고 하였음\n3.2\n발전소 계통\n․기기 거동 및 운전조치 평가",
          "paragraph_text": "기술된 내용 간의 차이점이 확인되었다.\n※ 면담결과, 주제어실 운전원은 경보절차서와 같이 상기 경보발생을 예상하고 있었으나,\n해당 경보가 발생하지 않아 출력차단기가 개방되었음을 인지하기 어려웠다고 하였음\n3.2\n발전소 계통\n․기기 거동 및 운전조치 평가"
        }
      ],
      "counter_evidence": []
    }
  ]
}
```
