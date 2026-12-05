# ROOT-012 감사 전달 안내

이 파일 하나에 정본 감사 프롬프트, 출력 스키마, 해당 사건의 블라인드 입력이 모두 포함되어 있습니다.
ChatGPT 이외의 모델을 사용하는 새 대화에서 이 파일 하나만 전달하세요. 해당 사건을 독립 분석했던 기존 대화는 사용하지 마세요.

결과는 아래 출력 스키마의 JSON 객체 하나로 작성하고 파일명을 **ROOT-012.s5b_audit.json**으로 저장해 주세요.
최상위 필드는 `auditor_mode`, `items` 두 개입니다. `case_id`, `model`, `s5a_deterministic` 또는 `s5b_blind_audit` 감싸기를 추가하지 않습니다.
파일명으로 사건을 식별합니다. `auditor_mode`에는 실제 감사 모델명과 독립 블라인드 감사임을 적습니다.
입력 속성 **36개**를 제공 순서대로 빠짐없이 반환하고 `original_decision`은 입력 `decision`을 그대로 복사합니다.
기존 판정의 유지 여부는 `suggested_decision`과 `route`에 기록하세요. 원저자의 사유는 제공되지 않으므로 그 의도를 추정해 사실처럼 쓰지 않습니다.
부분 응답이나 잘린 JSON을 완성 결과로 제출하지 마세요. 결과를 나눠 작성해야 했다면 같은 사건의 항목을 모두 모아 한 JSON으로 완성해 반환하세요.
감사 결과가 모두 pass여도 전문가 승인·배포 상태는 `approved=false`, `can_ship=false`로 유지됩니다. 이 두 상태는 관리 정보이며 반환 스키마 밖의 키로 추가하지 않습니다.

이후 내용은 기존 전달 파일에서 가져온 정본 지침·스키마·블라인드 입력입니다.

# ROOT-012 독립 블라인드 감사 요청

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
  "case_id": "ROOT-012",
  "model": "chatgpt",
  "blind_policy": "original reason and cause_ids intentionally stripped",
  "item_count": 36,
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
          "para_id": "ROOT-012-p033-02",
          "header": "[ROOT-012-p033-02] (PDF 33쪽 · 인쇄 30쪽 · §3)",
          "quote": "디 PHT 펌프 전동기측 써지보호기 제거조치 이행현황\nO 제거 주진 이력\n- '15.09월 PHT 펌프 전동기 턴 절연내력 자료 요정(전동기 제작사 68)\n- '15.12월 3호기 15차 O/H 중 PHT Pump 전동기 써지보호기 일부 교\nKil (#1,3,4)\n- 16.022 제작사로부터 전동기 턴 SAWS 자료 접수\n중앙연구원(681) 기술검토 요청\n- '16.05월 가동원전 고압전동기 내써지 절연설계 검토결과 접수(1)\n월성 3,4호기 PHT Pump 전동기측 써지보호기 제거 타당함\n- '16.10월 써지보호기 제거를 위한 설계변경제안서 작성\n- '17.03월 설계변경제안서 승인\n- '18.10월 설계변경서 작성\n- '19.01월 설계변경서 승인\n7} + 설계변경제안서 작성 및 등록 - 설계변경심의회 심의 - 설계변경서 작성 -설계변\n경서 검토(필요시 설계기술검증위 심의) — PNSC 심의 — 설계변경 시행\n= 써지보호기 제거를 위해 제작사의 전동기 절연정보를 취득하였으며, 이후\nCRI 검토를 통해 설계변경을 추진 중에 있었던 것으로 파악됨. 다만, 설계\n변경제안서 등록 후 설계변경제안심의위원회 상정대기(16.12.29) 되어 '17\n년도 1분기 설계변경제안심의위원회에 상정되어 승인(17. 3.16) 되었으나\n설계변경 용역 발주가 지연된 것으로 파악됨.",
          "paragraph_text": "디 PHT 펌프 전동기측 써지보호기 제거조치 이행현황\nO 제거 주진 이력\n- '15.09월 PHT 펌프 전동기 턴 절연내력 자료 요정(전동기 제작사 68)\n- '15.12월 3호기 15차 O/H 중 PHT Pump 전동기 써지보호기 일부 교\nKil (#1,3,4)\n- 16.022 제작사로부터 전동기 턴 SAWS 자료 접수\n중앙연구원(681) 기술검토 요청\n- '16.05월 가동원전 고압전동기 내써지 절연설계 검토결과 접수(1)\n월성 3,4호기 PHT Pump 전동기측 써지보호기 제거 타당함\n- '16.10월 써지보호기 제거를 위한 설계변경제안서 작성\n- '17.03월 설계변경제안서 승인\n- '18.10월 설계변경서 작성\n- '19.01월 설계변경서 승인\n7} + 설계변경제안서 작성 및 등록 - 설계변경심의회 심의 - 설계변경서 작성 -설계변\n경서 검토(필요시 설계기술검증위 심의) — PNSC 심의 — 설계변경 시행\n= 써지보호기 제거를 위해 제작사의 전동기 절연정보를 취득하였으며, 이후\nCRI 검토를 통해 설계변경을 추진 중에 있었던 것으로 파악됨. 다만, 설계\n변경제안서 등록 후 설계변경제안심의위원회 상정대기(16.12.29) 되어 '17\n년도 1분기 설계변경제안심의위원회에 상정되어 승인(17. 3.16) 되었으나\n설계변경 용역 발주가 지연된 것으로 파악됨."
        },
        {
          "para_id": "ROOT-012-p034-01",
          "header": "[ROOT-012-p034-01] (PDF 34쪽 · 인쇄 31쪽 · §3)",
          "quote": "약이 체결되나. 2017년 3월에 동 건의 설계변경제안서는 승인되었으나,\n2017년 설계용역 역무에 포함되지 못하여, 다음 년도인 2018년 설계용역\nASO] 포함되어 약 12개월간 업무추진이 지연되면서 계약은'\"18.2.14) 이\n루어짐. KEPCO 6&<에서 설계변경서 및 검토(4개월) 후 발전소 0ㅁ15<에서\n승인되었음(\"19.1.23).",
          "paragraph_text": "약이 체결되나. 2017년 3월에 동 건의 설계변경제안서는 승인되었으나,\n2017년 설계용역 역무에 포함되지 못하여, 다음 년도인 2018년 설계용역\nASO] 포함되어 약 12개월간 업무추진이 지연되면서 계약은'\"18.2.14) 이\n루어짐. KEPCO 6&<에서 설계변경서 및 검토(4개월) 후 발전소 0ㅁ15<에서\n승인되었음(\"19.1.23)."
        },
        {
          "para_id": "ROOT-012-p034-03",
          "header": "[ROOT-012-p034-03] (PDF 34쪽 · 인쇄 31쪽 · §3)",
          "quote": "하여 전년도 8월말까지 본사에 제줄함.\n디 결론\nOC 원전운영자는 당시 긴급역무제도는 운영 중이었으나, 전동기 써지보호기를\n신품으로 일부 교체하여 긴급도가 떨어지는 것으로 판단하여 전동기 써지\n보호기 제거는 긴급역무에서 제외시킴에 따라 해당 설계변경이 지연된 것\n으로 4492.\n= @ 발전정지 및 출력감발과 관련되는 설계변경사항은 긴급역무로 추진할\n수 있도록 긴급역무 추진 타당성에 대한 검토 필요\n@ 보고대상 사건 재발방지대책 적기 이행 강화 필요",
          "paragraph_text": "하여 전년도 8월말까지 본사에 제줄함.\n디 결론\nOC 원전운영자는 당시 긴급역무제도는 운영 중이었으나, 전동기 써지보호기를\n신품으로 일부 교체하여 긴급도가 떨어지는 것으로 판단하여 전동기 써지\n보호기 제거는 긴급역무에서 제외시킴에 따라 해당 설계변경이 지연된 것\n으로 4492.\n= @ 발전정지 및 출력감발과 관련되는 설계변경사항은 긴급역무로 추진할\n수 있도록 긴급역무 추진 타당성에 대한 검토 필요\n@ 보고대상 사건 재발방지대책 적기 이행 강화 필요"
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-012-p017-04",
          "header": "[ROOT-012-p017-04] (PDF 17쪽 · 인쇄 14쪽 · §3.3.4)",
          "quote": "- 원전운영자는 상기 설계 및 운전지침서를 기반으로 관련 비정상운전절차를\n신규로 작성(「13.05.19일)하였고, 이 과정에서 동일루프의 정지된 펌프 자유\n회전 허용운전에 대한 이해부족과 설계 및 운전지침서 등에 대한 기술근거\n파악이 미흡한 상태로 해당 절차서가 작성된 것으로 평가함.",
          "paragraph_text": "- 원전운영자는 상기 설계 및 운전지침서를 기반으로 관련 비정상운전절차를\n신규로 작성(「13.05.19일)하였고, 이 과정에서 동일루프의 정지된 펌프 자유\n회전 허용운전에 대한 이해부족과 설계 및 운전지침서 등에 대한 기술근거\n파악이 미흡한 상태로 해당 절차서가 작성된 것으로 평가함."
        },
        {
          "para_id": "ROOT-012-p017-05",
          "header": "[ROOT-012-p017-05] (PDF 17쪽 · 인쇄 14쪽 · §3.3.4)",
          "quote": "※ 12018 월성 1호기 PHT 펌프 1대 정지 SAS 통해, 1대 정지 시 과도상태에 효과\n적으로 대처할 수 있는 절차를 마련하고자 비정상운전절차서를 신규로 작성함.",
          "paragraph_text": "※ 12018 월성 1호기 PHT 펌프 1대 정지 SAS 통해, 1대 정지 시 과도상태에 효과\n적으로 대처할 수 있는 절차를 마련하고자 비정상운전절차서를 신규로 작성함."
        },
        {
          "para_id": "ROOT-012-p018-01",
          "header": "[ROOT-012-p018-01] (PDF 18쪽 · 인쇄 15쪽 · §3.3.4)",
          "quote": "또한 제동장치 작동이 요구되는 조건을 다음과 같이 제시하였음.\n[참고] PHT 제동장치 목적(설계사 SAAD, '19.1.25)\nㆍ 재킹오일펌프가 운전되지 않은 상태에서 저속으로 PHT 펌프가 운전될 경우, 잠\n재적인 펌프 베어링 손상을 방지하기 위해 제동장치 작동\nㆍ 정지냉각펌프가 운전 중일 경우, PHT 펌프의 역회전 방지를 위해 제동장치 작동\nㆍ 정비 시 펌프 회전죽을 고정하기 위해 제동장치 작동\nㅇ 이에 따라 원전운영자는 특정 운전조건 하에서 정지한 PHT 펌프의 ASA\nAS 작동시키지 않고 자유회전을 유지하며, 모든 펌프가 정지되었을 경우\n200 rpm 이하에서 해당 제동장치를 작동시키고 10초 이내에 \"0\" ㅠ퍼으로\n감소하지 않으면 즉시 제동장치를 해제하는 절차를 운전지침서 내용과 일치\n하도록 비정상운전절차서(비정상-233128, 냉각재펌프 1대 정지)와 관련 절차\n서 등에 반영하였다.\n= KINS 사건조사팀은 설계문서, 현행 운전절차, 사건발생 후 설계사 SAAD, 해\n| 중수로 운전사례 등을 통해, 원전운영자가 PHT B= 설계 및 운전관련 기\n술정보를 적절히 파악하지 못한 상태에서 비정상운전절차가 미흡하게 작성하였\n으며 이번 사건 중 제동장치를 제때 해제하지 못하여 패드와 드럼 마찰열에 의\n해 화재가 발생한 것으로 평가한 것은 적절한 것으로 판단한다.",
          "paragraph_text": "또한 제동장치 작동이 요구되는 조건을 다음과 같이 제시하였음.\n[참고] PHT 제동장치 목적(설계사 SAAD, '19.1.25)\nㆍ 재킹오일펌프가 운전되지 않은 상태에서 저속으로 PHT 펌프가 운전될 경우, 잠\n재적인 펌프 베어링 손상을 방지하기 위해 제동장치 작동\nㆍ 정지냉각펌프가 운전 중일 경우, PHT 펌프의 역회전 방지를 위해 제동장치 작동\nㆍ 정비 시 펌프 회전죽을 고정하기 위해 제동장치 작동\nㅇ 이에 따라 원전운영자는 특정 운전조건 하에서 정지한 PHT 펌프의 ASA\nAS 작동시키지 않고 자유회전을 유지하며, 모든 펌프가 정지되었을 경우\n200 rpm 이하에서 해당 제동장치를 작동시키고 10초 이내에 \"0\" ㅠ퍼으로\n감소하지 않으면 즉시 제동장치를 해제하는 절차를 운전지침서 내용과 일치\n하도록 비정상운전절차서(비정상-233128, 냉각재펌프 1대 정지)와 관련 절차\n서 등에 반영하였다.\n= KINS 사건조사팀은 설계문서, 현행 운전절차, 사건발생 후 설계사 SAAD, 해\n| 중수로 운전사례 등을 통해, 원전운영자가 PHT B= 설계 및 운전관련 기\n술정보를 적절히 파악하지 못한 상태에서 비정상운전절차가 미흡하게 작성하였\n으며 이번 사건 중 제동장치를 제때 해제하지 못하여 패드와 드럼 마찰열에 의\n해 화재가 발생한 것으로 평가한 것은 적절한 것으로 판단한다."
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-012-p009-02",
          "header": "[ROOT-012-p009-02] (PDF 9쪽 · 인쇄 6쪽 · §3.2.4)",
          "quote": "ㅇ 원전운영자는 동일제작사의 써지보호기가 PHT BZA) yy 사용하는 것으\n로 제시하였으며, 써지보호기에서 BIA 지락이 이번 원자로정지의 원인으\n로 확인됨에 따라, 고리 4호기 사건 후속조치 중 월성 2발전소에서 이행예정\n이었던 PHT 펌프 전동기측 써지보호기 제거조치를 즉시 이행하기로 하였다.\n- 고리4호기 사건사례(15.9.3, 써지보호기 EA] 따른 원자로냉각재펌프 '8'\n정지로 인한 원자로 자동정지) 후속조치 검토결과에 따라 월성 3호기는 차\n기 계획예방정비(19.09월) 시 이번 고장이 발생된 PHT B= 전동기측 써지\n보호기를 제거할 계획이었던 것으로 확인됨. (붙임 6)",
          "paragraph_text": "ㅇ 원전운영자는 동일제작사의 써지보호기가 PHT BZA) yy 사용하는 것으\n로 제시하였으며, 써지보호기에서 BIA 지락이 이번 원자로정지의 원인으\n로 확인됨에 따라, 고리 4호기 사건 후속조치 중 월성 2발전소에서 이행예정\n이었던 PHT 펌프 전동기측 써지보호기 제거조치를 즉시 이행하기로 하였다.\n- 고리4호기 사건사례(15.9.3, 써지보호기 EA] 따른 원자로냉각재펌프 '8'\n정지로 인한 원자로 자동정지) 후속조치 검토결과에 따라 월성 3호기는 차\n기 계획예방정비(19.09월) 시 이번 고장이 발생된 PHT B= 전동기측 써지\n보호기를 제거할 계획이었던 것으로 확인됨. (붙임 6)"
        },
        {
          "para_id": "ROOT-012-p034-01",
          "header": "[ROOT-012-p034-01] (PDF 34쪽 · 인쇄 31쪽 · §3)",
          "quote": "약이 체결되나. 2017년 3월에 동 건의 설계변경제안서는 승인되었으나,\n2017년 설계용역 역무에 포함되지 못하여, 다음 년도인 2018년 설계용역\nASO] 포함되어 약 12개월간 업무추진이 지연되면서 계약은'\"18.2.14) 이\n루어짐. KEPCO 6&<에서 설계변경서 및 검토(4개월) 후 발전소 0ㅁ15<에서\n승인되었음(\"19.1.23).",
          "paragraph_text": "약이 체결되나. 2017년 3월에 동 건의 설계변경제안서는 승인되었으나,\n2017년 설계용역 역무에 포함되지 못하여, 다음 년도인 2018년 설계용역\nASO] 포함되어 약 12개월간 업무추진이 지연되면서 계약은'\"18.2.14) 이\n루어짐. KEPCO 6&<에서 설계변경서 및 검토(4개월) 후 발전소 0ㅁ15<에서\n승인되었음(\"19.1.23)."
        },
        {
          "para_id": "ROOT-012-p034-03",
          "header": "[ROOT-012-p034-03] (PDF 34쪽 · 인쇄 31쪽 · §3)",
          "quote": "하여 전년도 8월말까지 본사에 제줄함.\n디 결론\nOC 원전운영자는 당시 긴급역무제도는 운영 중이었으나, 전동기 써지보호기를\n신품으로 일부 교체하여 긴급도가 떨어지는 것으로 판단하여 전동기 써지\n보호기 제거는 긴급역무에서 제외시킴에 따라 해당 설계변경이 지연된 것\n으로 4492.\n= @ 발전정지 및 출력감발과 관련되는 설계변경사항은 긴급역무로 추진할\n수 있도록 긴급역무 추진 타당성에 대한 검토 필요\n@ 보고대상 사건 재발방지대책 적기 이행 강화 필요",
          "paragraph_text": "하여 전년도 8월말까지 본사에 제줄함.\n디 결론\nOC 원전운영자는 당시 긴급역무제도는 운영 중이었으나, 전동기 써지보호기를\n신품으로 일부 교체하여 긴급도가 떨어지는 것으로 판단하여 전동기 써지\n보호기 제거는 긴급역무에서 제외시킴에 따라 해당 설계변경이 지연된 것\n으로 4492.\n= @ 발전정지 및 출력감발과 관련되는 설계변경사항은 긴급역무로 추진할\n수 있도록 긴급역무 추진 타당성에 대한 검토 필요\n@ 보고대상 사건 재발방지대책 적기 이행 강화 필요"
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-012-p009-04",
          "header": "[ROOT-012-p009-04] (PDF 9쪽 · 인쇄 6쪽 · §3.2.4)",
          "quote": "- 월성 3호기의 경우 전동기 제작사(38)가 고리 4호기(웨스팅하우스)와 상이\n하여 제작사 기술정보 취득, 중앙연구원 기술검토 및 설계변경절차를 수행\n중에 있었던 것으로 확인됨.",
          "paragraph_text": "- 월성 3호기의 경우 전동기 제작사(38)가 고리 4호기(웨스팅하우스)와 상이\n하여 제작사 기술정보 취득, 중앙연구원 기술검토 및 설계변경절차를 수행\n중에 있었던 것으로 확인됨."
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
          "para_id": "ROOT-012-p017-03",
          "header": "[ROOT-012-p017-03] (PDF 17쪽 · 인쇄 14쪽 · §3.3.4)",
          "quote": "- 또한, 운전지침서(86-33000-014-001)에 따르면, PHT 펌프 680 rpm 이하에서\n제동장치를 작동시켜야 하며, 10초 이내에 회전속도가 0 00ㅁ으로 감속되지\n않으면 작동시킨 제동장치를 해제하도록 기술되어 있으나, 현행 비정상운전\n절차서에는 고장 등으로 인하여 감속되지 않으면 제동장치를 해제하도록\n주의사항에 기술되어 있음.",
          "paragraph_text": "- 또한, 운전지침서(86-33000-014-001)에 따르면, PHT 펌프 680 rpm 이하에서\n제동장치를 작동시켜야 하며, 10초 이내에 회전속도가 0 00ㅁ으로 감속되지\n않으면 작동시킨 제동장치를 해제하도록 기술되어 있으나, 현행 비정상운전\n절차서에는 고장 등으로 인하여 감속되지 않으면 제동장치를 해제하도록\n주의사항에 기술되어 있음."
        },
        {
          "para_id": "ROOT-012-p017-04",
          "header": "[ROOT-012-p017-04] (PDF 17쪽 · 인쇄 14쪽 · §3.3.4)",
          "quote": "- 원전운영자는 상기 설계 및 운전지침서를 기반으로 관련 비정상운전절차를\n신규로 작성(「13.05.19일)하였고, 이 과정에서 동일루프의 정지된 펌프 자유\n회전 허용운전에 대한 이해부족과 설계 및 운전지침서 등에 대한 기술근거\n파악이 미흡한 상태로 해당 절차서가 작성된 것으로 평가함.",
          "paragraph_text": "- 원전운영자는 상기 설계 및 운전지침서를 기반으로 관련 비정상운전절차를\n신규로 작성(「13.05.19일)하였고, 이 과정에서 동일루프의 정지된 펌프 자유\n회전 허용운전에 대한 이해부족과 설계 및 운전지침서 등에 대한 기술근거\n파악이 미흡한 상태로 해당 절차서가 작성된 것으로 평가함."
        },
        {
          "para_id": "ROOT-012-p018-01",
          "header": "[ROOT-012-p018-01] (PDF 18쪽 · 인쇄 15쪽 · §3.3.4)",
          "quote": "또한 제동장치 작동이 요구되는 조건을 다음과 같이 제시하였음.\n[참고] PHT 제동장치 목적(설계사 SAAD, '19.1.25)\nㆍ 재킹오일펌프가 운전되지 않은 상태에서 저속으로 PHT 펌프가 운전될 경우, 잠\n재적인 펌프 베어링 손상을 방지하기 위해 제동장치 작동\nㆍ 정지냉각펌프가 운전 중일 경우, PHT 펌프의 역회전 방지를 위해 제동장치 작동\nㆍ 정비 시 펌프 회전죽을 고정하기 위해 제동장치 작동\nㅇ 이에 따라 원전운영자는 특정 운전조건 하에서 정지한 PHT 펌프의 ASA\nAS 작동시키지 않고 자유회전을 유지하며, 모든 펌프가 정지되었을 경우\n200 rpm 이하에서 해당 제동장치를 작동시키고 10초 이내에 \"0\" ㅠ퍼으로\n감소하지 않으면 즉시 제동장치를 해제하는 절차를 운전지침서 내용과 일치\n하도록 비정상운전절차서(비정상-233128, 냉각재펌프 1대 정지)와 관련 절차\n서 등에 반영하였다.\n= KINS 사건조사팀은 설계문서, 현행 운전절차, 사건발생 후 설계사 SAAD, 해\n| 중수로 운전사례 등을 통해, 원전운영자가 PHT B= 설계 및 운전관련 기\n술정보를 적절히 파악하지 못한 상태에서 비정상운전절차가 미흡하게 작성하였\n으며 이번 사건 중 제동장치를 제때 해제하지 못하여 패드와 드럼 마찰열에 의\n해 화재가 발생한 것으로 평가한 것은 적절한 것으로 판단한다.",
          "paragraph_text": "또한 제동장치 작동이 요구되는 조건을 다음과 같이 제시하였음.\n[참고] PHT 제동장치 목적(설계사 SAAD, '19.1.25)\nㆍ 재킹오일펌프가 운전되지 않은 상태에서 저속으로 PHT 펌프가 운전될 경우, 잠\n재적인 펌프 베어링 손상을 방지하기 위해 제동장치 작동\nㆍ 정지냉각펌프가 운전 중일 경우, PHT 펌프의 역회전 방지를 위해 제동장치 작동\nㆍ 정비 시 펌프 회전죽을 고정하기 위해 제동장치 작동\nㅇ 이에 따라 원전운영자는 특정 운전조건 하에서 정지한 PHT 펌프의 ASA\nAS 작동시키지 않고 자유회전을 유지하며, 모든 펌프가 정지되었을 경우\n200 rpm 이하에서 해당 제동장치를 작동시키고 10초 이내에 \"0\" ㅠ퍼으로\n감소하지 않으면 즉시 제동장치를 해제하는 절차를 운전지침서 내용과 일치\n하도록 비정상운전절차서(비정상-233128, 냉각재펌프 1대 정지)와 관련 절차\n서 등에 반영하였다.\n= KINS 사건조사팀은 설계문서, 현행 운전절차, 사건발생 후 설계사 SAAD, 해\n| 중수로 운전사례 등을 통해, 원전운영자가 PHT B= 설계 및 운전관련 기\n술정보를 적절히 파악하지 못한 상태에서 비정상운전절차가 미흡하게 작성하였\n으며 이번 사건 중 제동장치를 제때 해제하지 못하여 패드와 드럼 마찰열에 의\n해 화재가 발생한 것으로 평가한 것은 적절한 것으로 판단한다."
        }
      ],
      "counter_evidence": []
    }
  ]
}
```
