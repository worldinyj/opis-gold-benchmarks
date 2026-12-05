# ROOT-023 감사 전달 안내

이 파일 하나에 정본 감사 프롬프트, 출력 스키마, 해당 사건의 블라인드 입력이 모두 포함되어 있습니다.
ChatGPT 이외의 모델을 사용하는 새 대화에서 이 파일 하나만 전달하세요. 해당 사건을 독립 분석했던 기존 대화는 사용하지 마세요.

결과는 아래 출력 스키마의 JSON 객체 하나로 작성하고 파일명을 **ROOT-023.s5b_audit.json**으로 저장해 주세요.
최상위 필드는 `auditor_mode`, `items` 두 개입니다. `case_id`, `model`, `s5a_deterministic` 또는 `s5b_blind_audit` 감싸기를 추가하지 않습니다.
파일명으로 사건을 식별합니다. `auditor_mode`에는 실제 감사 모델명과 독립 블라인드 감사임을 적습니다.
입력 속성 **39개**를 제공 순서대로 빠짐없이 반환하고 `original_decision`은 입력 `decision`을 그대로 복사합니다.
기존 판정의 유지 여부는 `suggested_decision`과 `route`에 기록하세요. 원저자의 사유는 제공되지 않으므로 그 의도를 추정해 사실처럼 쓰지 않습니다.
부분 응답이나 잘린 JSON을 완성 결과로 제출하지 마세요. 결과를 나눠 작성해야 했다면 같은 사건의 항목을 모두 모아 한 JSON으로 완성해 반환하세요.
감사 결과가 모두 pass여도 전문가 승인·배포 상태는 `approved=false`, `can_ship=false`로 유지됩니다. 이 두 상태는 관리 정보이며 반환 스키마 밖의 키로 추가하지 않습니다.

이후 내용은 기존 전달 파일에서 가져온 정본 지침·스키마·블라인드 입력입니다.

# ROOT-023 독립 블라인드 감사 요청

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
  "case_id": "ROOT-023",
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
      "basis": "not_covered",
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
          "para_id": "ROOT-023-p007-03",
          "header": "[ROOT-023-p007-03] (PDF 7쪽 · 인쇄 6쪽 · §사건요약)",
          "quote": "○ 이와 함께 사건조사팀은 커패시터 설치 오류 이외의 다른 원인 가능성을 확\n인하기 위해 노외 핵계측계통의 검출기 및 신호전송 구간과 계측회로 제어\n함 캐비넷 등에 대한 점검을 요구하였으며, 점검 결과 출력 고증가율 신호를\n발생시킬 수 있는 직접적인 특이사항이 없었음을 확인하였다. ☞ 따라서, 합산카드 제작 과정 중 극성을 반대로 잘못 설치한 커패시터의 고장\n영향 때문에 출력영역 채널 3에서 출력 고증가율 신호가 발생된 것으로 분\n석한 원전운영자의 평가결과는 적절하다고 판단한다. 상 하부 출력 합산카드 제작 오류 원인\n○ TFS사가 제공한 상 하부 출력 합산카드의 제작 오류 원인에 대한 점검 결과,\nTFS사는 노외 핵계측계통의 검출기로부터 입력되는 불규칙한 스파이크 신호\n에 대한 필터기능을 추가하기 위해 상 하부 출력 합산카드에 탄탈 커패시터\n를 추가하는 것으로 설계를 변경하였다. 그러나 설계도면 수정 시 탄탈 커패\n시터의 극성을 반대로 표기하였으며 이러한 오기가 설계 확인 검토 과정에\n서 발견되지 않은 것으로 확인되었다. ○ 또한 TFS사는 잘못된 설계도면에 따라 제작된 합산카드에 대해 성능시험을\n수행하였다.",
          "paragraph_text": "○ 이와 함께 사건조사팀은 커패시터 설치 오류 이외의 다른 원인 가능성을 확\n인하기 위해 노외 핵계측계통의 검출기 및 신호전송 구간과 계측회로 제어\n함 캐비넷 등에 대한 점검을 요구하였으며, 점검 결과 출력 고증가율 신호를\n발생시킬 수 있는 직접적인 특이사항이 없었음을 확인하였다. ☞ 따라서, 합산카드 제작 과정 중 극성을 반대로 잘못 설치한 커패시터의 고장\n영향 때문에 출력영역 채널 3에서 출력 고증가율 신호가 발생된 것으로 분\n석한 원전운영자의 평가결과는 적절하다고 판단한다. 상 하부 출력 합산카드 제작 오류 원인\n○ TFS사가 제공한 상 하부 출력 합산카드의 제작 오류 원인에 대한 점검 결과,\nTFS사는 노외 핵계측계통의 검출기로부터 입력되는 불규칙한 스파이크 신호\n에 대한 필터기능을 추가하기 위해 상 하부 출력 합산카드에 탄탈 커패시터\n를 추가하는 것으로 설계를 변경하였다. 그러나 설계도면 수정 시 탄탈 커패\n시터의 극성을 반대로 표기하였으며 이러한 오기가 설계 확인 검토 과정에\n서 발견되지 않은 것으로 확인되었다. ○ 또한 TFS사는 잘못된 설계도면에 따라 제작된 합산카드에 대해 성능시험을\n수행하였다."
        },
        {
          "para_id": "ROOT-023-p007-04",
          "header": "[ROOT-023-p007-04] (PDF 7쪽 · 인쇄 6쪽 · §사건요약)",
          "quote": "그러나 이 성능시험에서는 기존의 합산카드에 대한 시험절차에\n따라 카드 자체의 건전성을 확인하기 위한 일반적인 부분별 입 출력 확인시\n험만 수행되었으며, 설계변경에 따라 새로 설치된 커패시터 성능을 확인하기\n위한 항목은 반영되지 않았기 때문에 최종 성능시험 과정에서 커패시터 설\n치 오류가 발견되지 않은 것으로 확인되었다. 3.1.3\n·\n·\n·\n·\n·\n- 6 -",
          "paragraph_text": "그러나 이 성능시험에서는 기존의 합산카드에 대한 시험절차에\n따라 카드 자체의 건전성을 확인하기 위한 일반적인 부분별 입 출력 확인시\n험만 수행되었으며, 설계변경에 따라 새로 설치된 커패시터 성능을 확인하기\n위한 항목은 반영되지 않았기 때문에 최종 성능시험 과정에서 커패시터 설\n치 오류가 발견되지 않은 것으로 확인되었다. 3.1.3\n·\n·\n·\n·\n·\n- 6 -"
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
          "para_id": "ROOT-023-p007-04",
          "header": "[ROOT-023-p007-04] (PDF 7쪽 · 인쇄 6쪽 · §사건요약)",
          "quote": "그러나 이 성능시험에서는 기존의 합산카드에 대한 시험절차에\n따라 카드 자체의 건전성을 확인하기 위한 일반적인 부분별 입 출력 확인시\n험만 수행되었으며, 설계변경에 따라 새로 설치된 커패시터 성능을 확인하기\n위한 항목은 반영되지 않았기 때문에 최종 성능시험 과정에서 커패시터 설\n치 오류가 발견되지 않은 것으로 확인되었다. 3.1.3\n·\n·\n·\n·\n·\n- 6 -",
          "paragraph_text": "그러나 이 성능시험에서는 기존의 합산카드에 대한 시험절차에\n따라 카드 자체의 건전성을 확인하기 위한 일반적인 부분별 입 출력 확인시\n험만 수행되었으며, 설계변경에 따라 새로 설치된 커패시터 성능을 확인하기\n위한 항목은 반영되지 않았기 때문에 최종 성능시험 과정에서 커패시터 설\n치 오류가 발견되지 않은 것으로 확인되었다. 3.1.3\n·\n·\n·\n·\n·\n- 6 -"
        },
        {
          "para_id": "ROOT-023-p008-01",
          "header": "[ROOT-023-p008-01] (PDF 8쪽 · 인쇄 7쪽 · §사건요약)",
          "quote": "원전운영자 합산카드 교체 작업 평가\n○ 원전운영자는 1월 16일에 교체한 합산카드의 커패시터가 극성이 역방향으로\n설치되었을 가능성을 확인한 후, 1월 17일에 TFS사의 수정 도면에 따라 기\n존에 사용했던 합산카드에 커패시터를 정방향 극성으로 수리 설치한 후 이\n카드를 채널 2에 설치되어 있는 합산카드와 교체하였다.\n- 상기 설치당시의 품질활동 적절성에 대해 검토한 결과, 품질보증계획서 제\n10.7항 및 제11.5항의 규정에 따라 정방향 극성으로 커패시터를 수리 설치한\n합산카드에 대해서는 원래 합산카드에 부가되었던 최초 검사요건, 시험요건\n과 설계요건 또는 승인된 대안에 따라 재검사 및 재시험을 실시한 후 채널\n2에 교체 설치하였어야 하나 원전운영자는 이를 누락하여 상기 품질보증계\n획서의 해당 규정을 만족하지 못한 것이 확인되었으며, 이에 대해 검사지적\n사항을 발급하였다.\n3.2",
          "paragraph_text": "원전운영자 합산카드 교체 작업 평가\n○ 원전운영자는 1월 16일에 교체한 합산카드의 커패시터가 극성이 역방향으로\n설치되었을 가능성을 확인한 후, 1월 17일에 TFS사의 수정 도면에 따라 기\n존에 사용했던 합산카드에 커패시터를 정방향 극성으로 수리 설치한 후 이\n카드를 채널 2에 설치되어 있는 합산카드와 교체하였다.\n- 상기 설치당시의 품질활동 적절성에 대해 검토한 결과, 품질보증계획서 제\n10.7항 및 제11.5항의 규정에 따라 정방향 극성으로 커패시터를 수리 설치한\n합산카드에 대해서는 원래 합산카드에 부가되었던 최초 검사요건, 시험요건\n과 설계요건 또는 승인된 대안에 따라 재검사 및 재시험을 실시한 후 채널\n2에 교체 설치하였어야 하나 원전운영자는 이를 누락하여 상기 품질보증계\n획서의 해당 규정을 만족하지 못한 것이 확인되었으며, 이에 대해 검사지적\n사항을 발급하였다.\n3.2"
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
          "para_id": "ROOT-023-p007-03",
          "header": "[ROOT-023-p007-03] (PDF 7쪽 · 인쇄 6쪽 · §사건요약)",
          "quote": "○ 이와 함께 사건조사팀은 커패시터 설치 오류 이외의 다른 원인 가능성을 확\n인하기 위해 노외 핵계측계통의 검출기 및 신호전송 구간과 계측회로 제어\n함 캐비넷 등에 대한 점검을 요구하였으며, 점검 결과 출력 고증가율 신호를\n발생시킬 수 있는 직접적인 특이사항이 없었음을 확인하였다. ☞ 따라서, 합산카드 제작 과정 중 극성을 반대로 잘못 설치한 커패시터의 고장\n영향 때문에 출력영역 채널 3에서 출력 고증가율 신호가 발생된 것으로 분\n석한 원전운영자의 평가결과는 적절하다고 판단한다. 상 하부 출력 합산카드 제작 오류 원인\n○ TFS사가 제공한 상 하부 출력 합산카드의 제작 오류 원인에 대한 점검 결과,\nTFS사는 노외 핵계측계통의 검출기로부터 입력되는 불규칙한 스파이크 신호\n에 대한 필터기능을 추가하기 위해 상 하부 출력 합산카드에 탄탈 커패시터\n를 추가하는 것으로 설계를 변경하였다. 그러나 설계도면 수정 시 탄탈 커패\n시터의 극성을 반대로 표기하였으며 이러한 오기가 설계 확인 검토 과정에\n서 발견되지 않은 것으로 확인되었다. ○ 또한 TFS사는 잘못된 설계도면에 따라 제작된 합산카드에 대해 성능시험을\n수행하였다.",
          "paragraph_text": "○ 이와 함께 사건조사팀은 커패시터 설치 오류 이외의 다른 원인 가능성을 확\n인하기 위해 노외 핵계측계통의 검출기 및 신호전송 구간과 계측회로 제어\n함 캐비넷 등에 대한 점검을 요구하였으며, 점검 결과 출력 고증가율 신호를\n발생시킬 수 있는 직접적인 특이사항이 없었음을 확인하였다. ☞ 따라서, 합산카드 제작 과정 중 극성을 반대로 잘못 설치한 커패시터의 고장\n영향 때문에 출력영역 채널 3에서 출력 고증가율 신호가 발생된 것으로 분\n석한 원전운영자의 평가결과는 적절하다고 판단한다. 상 하부 출력 합산카드 제작 오류 원인\n○ TFS사가 제공한 상 하부 출력 합산카드의 제작 오류 원인에 대한 점검 결과,\nTFS사는 노외 핵계측계통의 검출기로부터 입력되는 불규칙한 스파이크 신호\n에 대한 필터기능을 추가하기 위해 상 하부 출력 합산카드에 탄탈 커패시터\n를 추가하는 것으로 설계를 변경하였다. 그러나 설계도면 수정 시 탄탈 커패\n시터의 극성을 반대로 표기하였으며 이러한 오기가 설계 확인 검토 과정에\n서 발견되지 않은 것으로 확인되었다. ○ 또한 TFS사는 잘못된 설계도면에 따라 제작된 합산카드에 대해 성능시험을\n수행하였다."
        },
        {
          "para_id": "ROOT-023-p007-04",
          "header": "[ROOT-023-p007-04] (PDF 7쪽 · 인쇄 6쪽 · §사건요약)",
          "quote": "그러나 이 성능시험에서는 기존의 합산카드에 대한 시험절차에\n따라 카드 자체의 건전성을 확인하기 위한 일반적인 부분별 입 출력 확인시\n험만 수행되었으며, 설계변경에 따라 새로 설치된 커패시터 성능을 확인하기\n위한 항목은 반영되지 않았기 때문에 최종 성능시험 과정에서 커패시터 설\n치 오류가 발견되지 않은 것으로 확인되었다. 3.1.3\n·\n·\n·\n·\n·\n- 6 -",
          "paragraph_text": "그러나 이 성능시험에서는 기존의 합산카드에 대한 시험절차에\n따라 카드 자체의 건전성을 확인하기 위한 일반적인 부분별 입 출력 확인시\n험만 수행되었으며, 설계변경에 따라 새로 설치된 커패시터 성능을 확인하기\n위한 항목은 반영되지 않았기 때문에 최종 성능시험 과정에서 커패시터 설\n치 오류가 발견되지 않은 것으로 확인되었다. 3.1.3\n·\n·\n·\n·\n·\n- 6 -"
        },
        {
          "para_id": "ROOT-023-p011-02",
          "header": "[ROOT-023-p011-02] (PDF 11쪽 · 인쇄 10쪽 · §사건요약)",
          "quote": "○ 이번 사건은 설계 제작 결함에 의해 안전계통에 해당하는 노외 핵계측계통의\n주요부품인 합산카드 3개 및 동 합산카드가 설치된 3개 채널의 기능 저하가\n동시 발생하였으므로 공통원인고장(CCF : Common Cause Failure) 사건 범\n주에 해당한다.\n·",
          "paragraph_text": "○ 이번 사건은 설계 제작 결함에 의해 안전계통에 해당하는 노외 핵계측계통의\n주요부품인 합산카드 3개 및 동 합산카드가 설치된 3개 채널의 기능 저하가\n동시 발생하였으므로 공통원인고장(CCF : Common Cause Failure) 사건 범\n주에 해당한다.\n·"
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-023-p011-04",
          "header": "[ROOT-023-p011-04] (PDF 11쪽 · 인쇄 10쪽 · §사건요약)",
          "quote": "○ 원자로 정지에 따른 과도기간 중 계통, 기기는 설계된 바대로 작동하였고 필\n수안전기능은 유지되었으며 운전원의 대응조치도 적절하게 수행되어 원자로\n의 안전성은 유지되었다.\n5.\n보완요구사항\n○ 없음.\n6.",
          "paragraph_text": "○ 원자로 정지에 따른 과도기간 중 계통, 기기는 설계된 바대로 작동하였고 필\n수안전기능은 유지되었으며 운전원의 대응조치도 적절하게 수행되어 원자로\n의 안전성은 유지되었다.\n5.\n보완요구사항\n○ 없음.\n6."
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
          "para_id": "ROOT-023-p007-03",
          "header": "[ROOT-023-p007-03] (PDF 7쪽 · 인쇄 6쪽 · §사건요약)",
          "quote": "○ 이와 함께 사건조사팀은 커패시터 설치 오류 이외의 다른 원인 가능성을 확\n인하기 위해 노외 핵계측계통의 검출기 및 신호전송 구간과 계측회로 제어\n함 캐비넷 등에 대한 점검을 요구하였으며, 점검 결과 출력 고증가율 신호를\n발생시킬 수 있는 직접적인 특이사항이 없었음을 확인하였다. ☞ 따라서, 합산카드 제작 과정 중 극성을 반대로 잘못 설치한 커패시터의 고장\n영향 때문에 출력영역 채널 3에서 출력 고증가율 신호가 발생된 것으로 분\n석한 원전운영자의 평가결과는 적절하다고 판단한다. 상 하부 출력 합산카드 제작 오류 원인\n○ TFS사가 제공한 상 하부 출력 합산카드의 제작 오류 원인에 대한 점검 결과,\nTFS사는 노외 핵계측계통의 검출기로부터 입력되는 불규칙한 스파이크 신호\n에 대한 필터기능을 추가하기 위해 상 하부 출력 합산카드에 탄탈 커패시터\n를 추가하는 것으로 설계를 변경하였다. 그러나 설계도면 수정 시 탄탈 커패\n시터의 극성을 반대로 표기하였으며 이러한 오기가 설계 확인 검토 과정에\n서 발견되지 않은 것으로 확인되었다. ○ 또한 TFS사는 잘못된 설계도면에 따라 제작된 합산카드에 대해 성능시험을\n수행하였다.",
          "paragraph_text": "○ 이와 함께 사건조사팀은 커패시터 설치 오류 이외의 다른 원인 가능성을 확\n인하기 위해 노외 핵계측계통의 검출기 및 신호전송 구간과 계측회로 제어\n함 캐비넷 등에 대한 점검을 요구하였으며, 점검 결과 출력 고증가율 신호를\n발생시킬 수 있는 직접적인 특이사항이 없었음을 확인하였다. ☞ 따라서, 합산카드 제작 과정 중 극성을 반대로 잘못 설치한 커패시터의 고장\n영향 때문에 출력영역 채널 3에서 출력 고증가율 신호가 발생된 것으로 분\n석한 원전운영자의 평가결과는 적절하다고 판단한다. 상 하부 출력 합산카드 제작 오류 원인\n○ TFS사가 제공한 상 하부 출력 합산카드의 제작 오류 원인에 대한 점검 결과,\nTFS사는 노외 핵계측계통의 검출기로부터 입력되는 불규칙한 스파이크 신호\n에 대한 필터기능을 추가하기 위해 상 하부 출력 합산카드에 탄탈 커패시터\n를 추가하는 것으로 설계를 변경하였다. 그러나 설계도면 수정 시 탄탈 커패\n시터의 극성을 반대로 표기하였으며 이러한 오기가 설계 확인 검토 과정에\n서 발견되지 않은 것으로 확인되었다. ○ 또한 TFS사는 잘못된 설계도면에 따라 제작된 합산카드에 대해 성능시험을\n수행하였다."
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
          "para_id": "ROOT-023-p008-01",
          "header": "[ROOT-023-p008-01] (PDF 8쪽 · 인쇄 7쪽 · §사건요약)",
          "quote": "원전운영자 합산카드 교체 작업 평가\n○ 원전운영자는 1월 16일에 교체한 합산카드의 커패시터가 극성이 역방향으로\n설치되었을 가능성을 확인한 후, 1월 17일에 TFS사의 수정 도면에 따라 기\n존에 사용했던 합산카드에 커패시터를 정방향 극성으로 수리 설치한 후 이\n카드를 채널 2에 설치되어 있는 합산카드와 교체하였다.\n- 상기 설치당시의 품질활동 적절성에 대해 검토한 결과, 품질보증계획서 제\n10.7항 및 제11.5항의 규정에 따라 정방향 극성으로 커패시터를 수리 설치한\n합산카드에 대해서는 원래 합산카드에 부가되었던 최초 검사요건, 시험요건\n과 설계요건 또는 승인된 대안에 따라 재검사 및 재시험을 실시한 후 채널\n2에 교체 설치하였어야 하나 원전운영자는 이를 누락하여 상기 품질보증계\n획서의 해당 규정을 만족하지 못한 것이 확인되었으며, 이에 대해 검사지적\n사항을 발급하였다.\n3.2",
          "paragraph_text": "원전운영자 합산카드 교체 작업 평가\n○ 원전운영자는 1월 16일에 교체한 합산카드의 커패시터가 극성이 역방향으로\n설치되었을 가능성을 확인한 후, 1월 17일에 TFS사의 수정 도면에 따라 기\n존에 사용했던 합산카드에 커패시터를 정방향 극성으로 수리 설치한 후 이\n카드를 채널 2에 설치되어 있는 합산카드와 교체하였다.\n- 상기 설치당시의 품질활동 적절성에 대해 검토한 결과, 품질보증계획서 제\n10.7항 및 제11.5항의 규정에 따라 정방향 극성으로 커패시터를 수리 설치한\n합산카드에 대해서는 원래 합산카드에 부가되었던 최초 검사요건, 시험요건\n과 설계요건 또는 승인된 대안에 따라 재검사 및 재시험을 실시한 후 채널\n2에 교체 설치하였어야 하나 원전운영자는 이를 누락하여 상기 품질보증계\n획서의 해당 규정을 만족하지 못한 것이 확인되었으며, 이에 대해 검사지적\n사항을 발급하였다.\n3.2"
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-023-p009-01",
          "header": "[ROOT-023-p009-01] (PDF 9쪽 · 인쇄 8쪽 · §사건요약)",
          "quote": "원자로 자동정지 발생 후, 운전원은 DEC (진단 및 진입) 절차서 진단 결과\n에 따라 비상운전절차서 정지-01(원자로 비상정지)을 적용하여 노심냉각 능\n력 등의 안전기능과 발전소의 안전 상태 유지를 위한 필요조치를 적절하게\n수행하였음을 확인하였다. - 원자로 정지 이후 발전소 내 방사선 감시계통에서 비정상적인 방사선 증가\n및 경보 발생은 없었으며, 환경으로의 부적절한 방출도 없었음을 확인하였다. ☞ 따라서, 과도상태 중 운전원은 절차에 따라 적절히 대응활동을 수행하였으며,\n발전소 계통 기기도 설계된 바대로 작동되어 원자로 정지 및 정지상태 유지,\n원자로심 냉각 및 방사성물질 격리 등의 안전기능은 적절하게 유지된 것으로\n판단한다.",
          "paragraph_text": "원자로 자동정지 발생 후, 운전원은 DEC (진단 및 진입) 절차서 진단 결과\n에 따라 비상운전절차서 정지-01(원자로 비상정지)을 적용하여 노심냉각 능\n력 등의 안전기능과 발전소의 안전 상태 유지를 위한 필요조치를 적절하게\n수행하였음을 확인하였다. - 원자로 정지 이후 발전소 내 방사선 감시계통에서 비정상적인 방사선 증가\n및 경보 발생은 없었으며, 환경으로의 부적절한 방출도 없었음을 확인하였다. ☞ 따라서, 과도상태 중 운전원은 절차에 따라 적절히 대응활동을 수행하였으며,\n발전소 계통 기기도 설계된 바대로 작동되어 원자로 정지 및 정지상태 유지,\n원자로심 냉각 및 방사성물질 격리 등의 안전기능은 적절하게 유지된 것으로\n판단한다."
        }
      ]
    }
  ]
}
```
