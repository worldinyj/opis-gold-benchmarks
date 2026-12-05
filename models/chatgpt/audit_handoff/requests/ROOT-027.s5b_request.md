# ROOT-027 감사 전달 안내

이 파일 하나에 정본 감사 프롬프트, 출력 스키마, 해당 사건의 블라인드 입력이 모두 포함되어 있습니다.
ChatGPT 이외의 모델을 사용하는 새 대화에서 이 파일 하나만 전달하세요. 해당 사건을 독립 분석했던 기존 대화는 사용하지 마세요.

결과는 아래 출력 스키마의 JSON 객체 하나로 작성하고 파일명을 **ROOT-027.s5b_audit.json**으로 저장해 주세요.
최상위 필드는 `auditor_mode`, `items` 두 개입니다. `case_id`, `model`, `s5a_deterministic` 또는 `s5b_blind_audit` 감싸기를 추가하지 않습니다.
파일명으로 사건을 식별합니다. `auditor_mode`에는 실제 감사 모델명과 독립 블라인드 감사임을 적습니다.
입력 속성 **39개**를 제공 순서대로 빠짐없이 반환하고 `original_decision`은 입력 `decision`을 그대로 복사합니다.
기존 판정의 유지 여부는 `suggested_decision`과 `route`에 기록하세요. 원저자의 사유는 제공되지 않으므로 그 의도를 추정해 사실처럼 쓰지 않습니다.
부분 응답이나 잘린 JSON을 완성 결과로 제출하지 마세요. 결과를 나눠 작성해야 했다면 같은 사건의 항목을 모두 모아 한 JSON으로 완성해 반환하세요.
감사 결과가 모두 pass여도 전문가 승인·배포 상태는 `approved=false`, `can_ship=false`로 유지됩니다. 이 두 상태는 관리 정보이며 반환 스키마 밖의 키로 추가하지 않습니다.

이후 내용은 기존 전달 파일에서 가져온 정본 지침·스키마·블라인드 입력입니다.

# ROOT-027 독립 블라인드 감사 요청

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
  "case_id": "ROOT-027",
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-027-p006-03",
          "header": "[ROOT-027-p006-03] (PDF 6쪽 · 인쇄 4쪽 · §사건요약)",
          "quote": "한수원 감독자는 사건당일 3호기 13.8 kV 비안전모선 NSPB B 계열 점검을 협력업\n체(KPS) 작업조장과 협의하였고, KPS 작업조장은 KPS 분임조장에게 작업을 일임하였다.\n이때, KPS 분임조장이 작업위치 판단시 작업조원 3인에게 휴전중인 B계열이 아닌 가압\n중인 13.8kV A계열 모선의 히터 및 내부점검 하도록 잘못 지시하였다. 이와 관련하여\n한수원 감독자는 이러한 작업수행 내용을 보고받지 못하였고, 작업수행 당시 한수원 감\n독자 및 작업조장이 없는 상황에서 작업자 3명만이 참여하였다. 작업조원 3인이 점검구\n개방 후, 검전을 시행하지 않은 채 1인의 작업자가 NSPB 내부 모선/지지애자 육안점검\n및 청소 과정에서 3상 도선간 지락 발생하였다.\n※ 지락 발생시 전력계통 4호기 소내부하용 고장기록계(Fault Recorder)에는 경미한\n지락 신호(90A 수준, 모선정격전류 3000A)가 기록되었으며, 출력운전 중이던 고리\n- 4 -",
          "paragraph_text": "한수원 감독자는 사건당일 3호기 13.8 kV 비안전모선 NSPB B 계열 점검을 협력업\n체(KPS) 작업조장과 협의하였고, KPS 작업조장은 KPS 분임조장에게 작업을 일임하였다.\n이때, KPS 분임조장이 작업위치 판단시 작업조원 3인에게 휴전중인 B계열이 아닌 가압\n중인 13.8kV A계열 모선의 히터 및 내부점검 하도록 잘못 지시하였다. 이와 관련하여\n한수원 감독자는 이러한 작업수행 내용을 보고받지 못하였고, 작업수행 당시 한수원 감\n독자 및 작업조장이 없는 상황에서 작업자 3명만이 참여하였다. 작업조원 3인이 점검구\n개방 후, 검전을 시행하지 않은 채 1인의 작업자가 NSPB 내부 모선/지지애자 육안점검\n및 청소 과정에서 3상 도선간 지락 발생하였다.\n※ 지락 발생시 전력계통 4호기 소내부하용 고장기록계(Fault Recorder)에는 경미한\n지락 신호(90A 수준, 모선정격전류 3000A)가 기록되었으며, 출력운전 중이던 고리\n- 4 -"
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-027-p007-02",
          "header": "[ROOT-027-p007-02] (PDF 7쪽 · 인쇄 5쪽 · §사건요약)",
          "quote": "⇒ 이 사건은 3호기 비안전모선 13.8kV NSPB를 점검하는 과정에서 분임조장의 작업지\n시 오류(작업대상 판단착오)에 의한 것으로, 작업관리·감독 미흡 및 KPS 정비절차서\n준수 미흡에 기인하여 발생하였다.\n- 작업관리․감독 미흡에 대한 기여 요소는 1) 당일 18시까지 B계열 휴전 작업 완료해야\n됨에 따른 심리적 압박, 2) A계열 작업시 임시 설치되었던 가설물(비계, Scaffold)의 미\n제거, 3) 작업대상 선택단계에서 분임조장의 단독판단 및 작업시 한수원/KPS의 감독\n미흡, 4) 작업자 기기 친숙화 미흡(3인 중 2인이 울진/영광에서 파견되었고, 1인은 경력\n4개월인 인턴사원)으로 판단한다.\n- 절차서 미준수에 대한 상세 기여 요소로는 1) 해당 정비절차서의 가설물 설치 절차 미\n준수(설치/철거 승인), 2) 해당 절차서에 가설물 설치/철거 관련 내용 오류, 3) 정비절\n차서의 초기조건에 계통격리 사전확인 항목 미수행, 4) 이외 정비절차서의 점검 대상\n목록 표에 따른 점검을 수행하지 않고 임의로 작업수행(절차서 미준수/계획 변경 미반\n영)이 있다.\n나 호기\n.\n4\nED G -A\n차단기 투입 지연 원인",
          "paragraph_text": "⇒ 이 사건은 3호기 비안전모선 13.8kV NSPB를 점검하는 과정에서 분임조장의 작업지\n시 오류(작업대상 판단착오)에 의한 것으로, 작업관리·감독 미흡 및 KPS 정비절차서\n준수 미흡에 기인하여 발생하였다.\n- 작업관리․감독 미흡에 대한 기여 요소는 1) 당일 18시까지 B계열 휴전 작업 완료해야\n됨에 따른 심리적 압박, 2) A계열 작업시 임시 설치되었던 가설물(비계, Scaffold)의 미\n제거, 3) 작업대상 선택단계에서 분임조장의 단독판단 및 작업시 한수원/KPS의 감독\n미흡, 4) 작업자 기기 친숙화 미흡(3인 중 2인이 울진/영광에서 파견되었고, 1인은 경력\n4개월인 인턴사원)으로 판단한다.\n- 절차서 미준수에 대한 상세 기여 요소로는 1) 해당 정비절차서의 가설물 설치 절차 미\n준수(설치/철거 승인), 2) 해당 절차서에 가설물 설치/철거 관련 내용 오류, 3) 정비절\n차서의 초기조건에 계통격리 사전확인 항목 미수행, 4) 이외 정비절차서의 점검 대상\n목록 표에 따른 점검을 수행하지 않고 임의로 작업수행(절차서 미준수/계획 변경 미반\n영)이 있다.\n나 호기\n.\n4\nED G -A\n차단기 투입 지연 원인"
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
          "para_id": "ROOT-027-p006-03",
          "header": "[ROOT-027-p006-03] (PDF 6쪽 · 인쇄 4쪽 · §사건요약)",
          "quote": "한수원 감독자는 사건당일 3호기 13.8 kV 비안전모선 NSPB B 계열 점검을 협력업\n체(KPS) 작업조장과 협의하였고, KPS 작업조장은 KPS 분임조장에게 작업을 일임하였다.\n이때, KPS 분임조장이 작업위치 판단시 작업조원 3인에게 휴전중인 B계열이 아닌 가압\n중인 13.8kV A계열 모선의 히터 및 내부점검 하도록 잘못 지시하였다. 이와 관련하여\n한수원 감독자는 이러한 작업수행 내용을 보고받지 못하였고, 작업수행 당시 한수원 감\n독자 및 작업조장이 없는 상황에서 작업자 3명만이 참여하였다. 작업조원 3인이 점검구\n개방 후, 검전을 시행하지 않은 채 1인의 작업자가 NSPB 내부 모선/지지애자 육안점검\n및 청소 과정에서 3상 도선간 지락 발생하였다.\n※ 지락 발생시 전력계통 4호기 소내부하용 고장기록계(Fault Recorder)에는 경미한\n지락 신호(90A 수준, 모선정격전류 3000A)가 기록되었으며, 출력운전 중이던 고리\n- 4 -",
          "paragraph_text": "한수원 감독자는 사건당일 3호기 13.8 kV 비안전모선 NSPB B 계열 점검을 협력업\n체(KPS) 작업조장과 협의하였고, KPS 작업조장은 KPS 분임조장에게 작업을 일임하였다.\n이때, KPS 분임조장이 작업위치 판단시 작업조원 3인에게 휴전중인 B계열이 아닌 가압\n중인 13.8kV A계열 모선의 히터 및 내부점검 하도록 잘못 지시하였다. 이와 관련하여\n한수원 감독자는 이러한 작업수행 내용을 보고받지 못하였고, 작업수행 당시 한수원 감\n독자 및 작업조장이 없는 상황에서 작업자 3명만이 참여하였다. 작업조원 3인이 점검구\n개방 후, 검전을 시행하지 않은 채 1인의 작업자가 NSPB 내부 모선/지지애자 육안점검\n및 청소 과정에서 3상 도선간 지락 발생하였다.\n※ 지락 발생시 전력계통 4호기 소내부하용 고장기록계(Fault Recorder)에는 경미한\n지락 신호(90A 수준, 모선정격전류 3000A)가 기록되었으며, 출력운전 중이던 고리\n- 4 -"
        },
        {
          "para_id": "ROOT-027-p007-02",
          "header": "[ROOT-027-p007-02] (PDF 7쪽 · 인쇄 5쪽 · §사건요약)",
          "quote": "⇒ 이 사건은 3호기 비안전모선 13.8kV NSPB를 점검하는 과정에서 분임조장의 작업지\n시 오류(작업대상 판단착오)에 의한 것으로, 작업관리·감독 미흡 및 KPS 정비절차서\n준수 미흡에 기인하여 발생하였다.\n- 작업관리․감독 미흡에 대한 기여 요소는 1) 당일 18시까지 B계열 휴전 작업 완료해야\n됨에 따른 심리적 압박, 2) A계열 작업시 임시 설치되었던 가설물(비계, Scaffold)의 미\n제거, 3) 작업대상 선택단계에서 분임조장의 단독판단 및 작업시 한수원/KPS의 감독\n미흡, 4) 작업자 기기 친숙화 미흡(3인 중 2인이 울진/영광에서 파견되었고, 1인은 경력\n4개월인 인턴사원)으로 판단한다.\n- 절차서 미준수에 대한 상세 기여 요소로는 1) 해당 정비절차서의 가설물 설치 절차 미\n준수(설치/철거 승인), 2) 해당 절차서에 가설물 설치/철거 관련 내용 오류, 3) 정비절\n차서의 초기조건에 계통격리 사전확인 항목 미수행, 4) 이외 정비절차서의 점검 대상\n목록 표에 따른 점검을 수행하지 않고 임의로 작업수행(절차서 미준수/계획 변경 미반\n영)이 있다.\n나 호기\n.\n4\nED G -A\n차단기 투입 지연 원인",
          "paragraph_text": "⇒ 이 사건은 3호기 비안전모선 13.8kV NSPB를 점검하는 과정에서 분임조장의 작업지\n시 오류(작업대상 판단착오)에 의한 것으로, 작업관리·감독 미흡 및 KPS 정비절차서\n준수 미흡에 기인하여 발생하였다.\n- 작업관리․감독 미흡에 대한 기여 요소는 1) 당일 18시까지 B계열 휴전 작업 완료해야\n됨에 따른 심리적 압박, 2) A계열 작업시 임시 설치되었던 가설물(비계, Scaffold)의 미\n제거, 3) 작업대상 선택단계에서 분임조장의 단독판단 및 작업시 한수원/KPS의 감독\n미흡, 4) 작업자 기기 친숙화 미흡(3인 중 2인이 울진/영광에서 파견되었고, 1인은 경력\n4개월인 인턴사원)으로 판단한다.\n- 절차서 미준수에 대한 상세 기여 요소로는 1) 해당 정비절차서의 가설물 설치 절차 미\n준수(설치/철거 승인), 2) 해당 절차서에 가설물 설치/철거 관련 내용 오류, 3) 정비절\n차서의 초기조건에 계통격리 사전확인 항목 미수행, 4) 이외 정비절차서의 점검 대상\n목록 표에 따른 점검을 수행하지 않고 임의로 작업수행(절차서 미준수/계획 변경 미반\n영)이 있다.\n나 호기\n.\n4\nED G -A\n차단기 투입 지연 원인"
        },
        {
          "para_id": "ROOT-027-p008-02",
          "header": "[ROOT-027-p008-02] (PDF 8쪽 · 인쇄 6쪽 · §사건요약)",
          "quote": "에서 b접점 차단기 상태 신호 를 AAC DG Tie 차단기 개방논리로 제\n공함에 따라 차단기 인출 상태에서는 접점이 물리적으로 상실된 상태이므로 개방(Open)\n신호에 대한 접점신호 제공이 불가하다. 따라서, 안전모선 저전압 신호에 의해 정상전원\n차단기는 정상 개방 신호가 형성되었으나, 대체전원 공급차단기(인출된 상태)는 개방신\n호가 발생되지 않아, AAC DG Tie 차단기가 개방되지 않았으며, 운전원이 수동으로 Tie\n차단기를 개방 조치하였다. SWYD 변전설비 정비작업으로 인하여 4호기는 3호기와 같은 1개의 소외전력망으로\n부터 전원을 공급받고 있었으며, 또한 작업자 보호를 위해 인출한 차단기(A-PB-S01-15)\n로 인해 안전모선 저전압 발생시 EDG-A에 의한 전원공급이 불가능한 상태가 유지되었\n다. 이는 운영기술지침서 3.8.1(교류전원-운전중) 불만족시 조치 중 4. “1개의 소외전원\n회로가 운전불가능할 때” 그리고 “1대의 디젤발전기가 운전불가능할 때”에 해당되지만,\n원전운영자는 전력계통 정렬시 이를 사전에 인지하지 못한 것으로 판단된다. 하지만 운\n영기술지침서에서 제시한 제한시간(12시간) 이상동안 EDG-A에 인한 전원공급은 불가능\n한 상태로 유지되어 잠재적인 리스크가 존재하였던 것으로 판단된다.",
          "paragraph_text": "에서 b접점 차단기 상태 신호 를 AAC DG Tie 차단기 개방논리로 제\n공함에 따라 차단기 인출 상태에서는 접점이 물리적으로 상실된 상태이므로 개방(Open)\n신호에 대한 접점신호 제공이 불가하다. 따라서, 안전모선 저전압 신호에 의해 정상전원\n차단기는 정상 개방 신호가 형성되었으나, 대체전원 공급차단기(인출된 상태)는 개방신\n호가 발생되지 않아, AAC DG Tie 차단기가 개방되지 않았으며, 운전원이 수동으로 Tie\n차단기를 개방 조치하였다. SWYD 변전설비 정비작업으로 인하여 4호기는 3호기와 같은 1개의 소외전력망으로\n부터 전원을 공급받고 있었으며, 또한 작업자 보호를 위해 인출한 차단기(A-PB-S01-15)\n로 인해 안전모선 저전압 발생시 EDG-A에 의한 전원공급이 불가능한 상태가 유지되었\n다. 이는 운영기술지침서 3.8.1(교류전원-운전중) 불만족시 조치 중 4. “1개의 소외전원\n회로가 운전불가능할 때” 그리고 “1대의 디젤발전기가 운전불가능할 때”에 해당되지만,\n원전운영자는 전력계통 정렬시 이를 사전에 인지하지 못한 것으로 판단된다. 하지만 운\n영기술지침서에서 제시한 제한시간(12시간) 이상동안 EDG-A에 인한 전원공급은 불가능\n한 상태로 유지되어 잠재적인 리스크가 존재하였던 것으로 판단된다."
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
          "para_id": "ROOT-027-p007-04",
          "header": "[ROOT-027-p007-04] (PDF 7쪽 · 인쇄 5쪽 · §사건요약)",
          "quote": "차단기가 자동개방되지 않은 것은, 4호기 안전모선 A계열에서 SWYD\n차단기로 연결되는 차단기(A-PB-S01-15)가 인출(Rack-out)된 상태로 유지되어 있어, 해당\n차단기의 개방신호가 발생하지 않아 AAC DG Tie 차단기 개방논리가 형성되지 않은 것\n이다.\nAAC DG Tie",
          "paragraph_text": "차단기가 자동개방되지 않은 것은, 4호기 안전모선 A계열에서 SWYD\n차단기로 연결되는 차단기(A-PB-S01-15)가 인출(Rack-out)된 상태로 유지되어 있어, 해당\n차단기의 개방신호가 발생하지 않아 AAC DG Tie 차단기 개방논리가 형성되지 않은 것\n이다.\nAAC DG Tie"
        },
        {
          "para_id": "ROOT-027-p008-02",
          "header": "[ROOT-027-p008-02] (PDF 8쪽 · 인쇄 6쪽 · §사건요약)",
          "quote": "에서 b접점 차단기 상태 신호 를 AAC DG Tie 차단기 개방논리로 제\n공함에 따라 차단기 인출 상태에서는 접점이 물리적으로 상실된 상태이므로 개방(Open)\n신호에 대한 접점신호 제공이 불가하다. 따라서, 안전모선 저전압 신호에 의해 정상전원\n차단기는 정상 개방 신호가 형성되었으나, 대체전원 공급차단기(인출된 상태)는 개방신\n호가 발생되지 않아, AAC DG Tie 차단기가 개방되지 않았으며, 운전원이 수동으로 Tie\n차단기를 개방 조치하였다. SWYD 변전설비 정비작업으로 인하여 4호기는 3호기와 같은 1개의 소외전력망으로\n부터 전원을 공급받고 있었으며, 또한 작업자 보호를 위해 인출한 차단기(A-PB-S01-15)\n로 인해 안전모선 저전압 발생시 EDG-A에 의한 전원공급이 불가능한 상태가 유지되었\n다. 이는 운영기술지침서 3.8.1(교류전원-운전중) 불만족시 조치 중 4. “1개의 소외전원\n회로가 운전불가능할 때” 그리고 “1대의 디젤발전기가 운전불가능할 때”에 해당되지만,\n원전운영자는 전력계통 정렬시 이를 사전에 인지하지 못한 것으로 판단된다. 하지만 운\n영기술지침서에서 제시한 제한시간(12시간) 이상동안 EDG-A에 인한 전원공급은 불가능\n한 상태로 유지되어 잠재적인 리스크가 존재하였던 것으로 판단된다.",
          "paragraph_text": "에서 b접점 차단기 상태 신호 를 AAC DG Tie 차단기 개방논리로 제\n공함에 따라 차단기 인출 상태에서는 접점이 물리적으로 상실된 상태이므로 개방(Open)\n신호에 대한 접점신호 제공이 불가하다. 따라서, 안전모선 저전압 신호에 의해 정상전원\n차단기는 정상 개방 신호가 형성되었으나, 대체전원 공급차단기(인출된 상태)는 개방신\n호가 발생되지 않아, AAC DG Tie 차단기가 개방되지 않았으며, 운전원이 수동으로 Tie\n차단기를 개방 조치하였다. SWYD 변전설비 정비작업으로 인하여 4호기는 3호기와 같은 1개의 소외전력망으로\n부터 전원을 공급받고 있었으며, 또한 작업자 보호를 위해 인출한 차단기(A-PB-S01-15)\n로 인해 안전모선 저전압 발생시 EDG-A에 의한 전원공급이 불가능한 상태가 유지되었\n다. 이는 운영기술지침서 3.8.1(교류전원-운전중) 불만족시 조치 중 4. “1개의 소외전원\n회로가 운전불가능할 때” 그리고 “1대의 디젤발전기가 운전불가능할 때”에 해당되지만,\n원전운영자는 전력계통 정렬시 이를 사전에 인지하지 못한 것으로 판단된다. 하지만 운\n영기술지침서에서 제시한 제한시간(12시간) 이상동안 EDG-A에 인한 전원공급은 불가능\n한 상태로 유지되어 잠재적인 리스크가 존재하였던 것으로 판단된다."
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-027-p011-01",
          "header": "[ROOT-027-p011-01] (PDF 11쪽 · 인쇄 9쪽 · §결론)",
          "quote": "선에 전원을 공급한 것이다.\n사건 진행과정에서, 4호기 EDG-A는 자동기동 후, 전원공급기능 이상으로 약 7분후 운\n전원의 수동조치로 안전모선 A계열로 전원을 공급하였고 나머지 EDG는 설계된 바대로 자\n동기동 후 안전모선에 전원공급 하였으며, 발전소 계통 및 기기의 작동은 전반적으로 적\n절하였다.\n원전운영자는 이 사건이 발생한 고리 3/4호기에 대해서, 1) 인적오류 발생, 2) 4호기\nEDG-A 지연 투입 원인분석을 통하여 재발방지대책을 수립하고, 실증시험을 통하여 타당\n성을 입증하는 등의 조치를 적절하게 이행하였다. 사건 전/후 소내·외로의 방사성 물질의\n누출은 없는 등 방사선 환경영향은 없는 것으로 확인되었다.\n- 9 -",
          "paragraph_text": "선에 전원을 공급한 것이다.\n사건 진행과정에서, 4호기 EDG-A는 자동기동 후, 전원공급기능 이상으로 약 7분후 운\n전원의 수동조치로 안전모선 A계열로 전원을 공급하였고 나머지 EDG는 설계된 바대로 자\n동기동 후 안전모선에 전원공급 하였으며, 발전소 계통 및 기기의 작동은 전반적으로 적\n절하였다.\n원전운영자는 이 사건이 발생한 고리 3/4호기에 대해서, 1) 인적오류 발생, 2) 4호기\nEDG-A 지연 투입 원인분석을 통하여 재발방지대책을 수립하고, 실증시험을 통하여 타당\n성을 입증하는 등의 조치를 적절하게 이행하였다. 사건 전/후 소내·외로의 방사성 물질의\n누출은 없는 등 방사선 환경영향은 없는 것으로 확인되었다.\n- 9 -"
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
          "para_id": "ROOT-027-p007-02",
          "header": "[ROOT-027-p007-02] (PDF 7쪽 · 인쇄 5쪽 · §사건요약)",
          "quote": "⇒ 이 사건은 3호기 비안전모선 13.8kV NSPB를 점검하는 과정에서 분임조장의 작업지\n시 오류(작업대상 판단착오)에 의한 것으로, 작업관리·감독 미흡 및 KPS 정비절차서\n준수 미흡에 기인하여 발생하였다.\n- 작업관리․감독 미흡에 대한 기여 요소는 1) 당일 18시까지 B계열 휴전 작업 완료해야\n됨에 따른 심리적 압박, 2) A계열 작업시 임시 설치되었던 가설물(비계, Scaffold)의 미\n제거, 3) 작업대상 선택단계에서 분임조장의 단독판단 및 작업시 한수원/KPS의 감독\n미흡, 4) 작업자 기기 친숙화 미흡(3인 중 2인이 울진/영광에서 파견되었고, 1인은 경력\n4개월인 인턴사원)으로 판단한다.\n- 절차서 미준수에 대한 상세 기여 요소로는 1) 해당 정비절차서의 가설물 설치 절차 미\n준수(설치/철거 승인), 2) 해당 절차서에 가설물 설치/철거 관련 내용 오류, 3) 정비절\n차서의 초기조건에 계통격리 사전확인 항목 미수행, 4) 이외 정비절차서의 점검 대상\n목록 표에 따른 점검을 수행하지 않고 임의로 작업수행(절차서 미준수/계획 변경 미반\n영)이 있다.\n나 호기\n.\n4\nED G -A\n차단기 투입 지연 원인",
          "paragraph_text": "⇒ 이 사건은 3호기 비안전모선 13.8kV NSPB를 점검하는 과정에서 분임조장의 작업지\n시 오류(작업대상 판단착오)에 의한 것으로, 작업관리·감독 미흡 및 KPS 정비절차서\n준수 미흡에 기인하여 발생하였다.\n- 작업관리․감독 미흡에 대한 기여 요소는 1) 당일 18시까지 B계열 휴전 작업 완료해야\n됨에 따른 심리적 압박, 2) A계열 작업시 임시 설치되었던 가설물(비계, Scaffold)의 미\n제거, 3) 작업대상 선택단계에서 분임조장의 단독판단 및 작업시 한수원/KPS의 감독\n미흡, 4) 작업자 기기 친숙화 미흡(3인 중 2인이 울진/영광에서 파견되었고, 1인은 경력\n4개월인 인턴사원)으로 판단한다.\n- 절차서 미준수에 대한 상세 기여 요소로는 1) 해당 정비절차서의 가설물 설치 절차 미\n준수(설치/철거 승인), 2) 해당 절차서에 가설물 설치/철거 관련 내용 오류, 3) 정비절\n차서의 초기조건에 계통격리 사전확인 항목 미수행, 4) 이외 정비절차서의 점검 대상\n목록 표에 따른 점검을 수행하지 않고 임의로 작업수행(절차서 미준수/계획 변경 미반\n영)이 있다.\n나 호기\n.\n4\nED G -A\n차단기 투입 지연 원인"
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
          "para_id": "ROOT-027-p006-03",
          "header": "[ROOT-027-p006-03] (PDF 6쪽 · 인쇄 4쪽 · §사건요약)",
          "quote": "한수원 감독자는 사건당일 3호기 13.8 kV 비안전모선 NSPB B 계열 점검을 협력업\n체(KPS) 작업조장과 협의하였고, KPS 작업조장은 KPS 분임조장에게 작업을 일임하였다.\n이때, KPS 분임조장이 작업위치 판단시 작업조원 3인에게 휴전중인 B계열이 아닌 가압\n중인 13.8kV A계열 모선의 히터 및 내부점검 하도록 잘못 지시하였다. 이와 관련하여\n한수원 감독자는 이러한 작업수행 내용을 보고받지 못하였고, 작업수행 당시 한수원 감\n독자 및 작업조장이 없는 상황에서 작업자 3명만이 참여하였다. 작업조원 3인이 점검구\n개방 후, 검전을 시행하지 않은 채 1인의 작업자가 NSPB 내부 모선/지지애자 육안점검\n및 청소 과정에서 3상 도선간 지락 발생하였다.\n※ 지락 발생시 전력계통 4호기 소내부하용 고장기록계(Fault Recorder)에는 경미한\n지락 신호(90A 수준, 모선정격전류 3000A)가 기록되었으며, 출력운전 중이던 고리\n- 4 -",
          "paragraph_text": "한수원 감독자는 사건당일 3호기 13.8 kV 비안전모선 NSPB B 계열 점검을 협력업\n체(KPS) 작업조장과 협의하였고, KPS 작업조장은 KPS 분임조장에게 작업을 일임하였다.\n이때, KPS 분임조장이 작업위치 판단시 작업조원 3인에게 휴전중인 B계열이 아닌 가압\n중인 13.8kV A계열 모선의 히터 및 내부점검 하도록 잘못 지시하였다. 이와 관련하여\n한수원 감독자는 이러한 작업수행 내용을 보고받지 못하였고, 작업수행 당시 한수원 감\n독자 및 작업조장이 없는 상황에서 작업자 3명만이 참여하였다. 작업조원 3인이 점검구\n개방 후, 검전을 시행하지 않은 채 1인의 작업자가 NSPB 내부 모선/지지애자 육안점검\n및 청소 과정에서 3상 도선간 지락 발생하였다.\n※ 지락 발생시 전력계통 4호기 소내부하용 고장기록계(Fault Recorder)에는 경미한\n지락 신호(90A 수준, 모선정격전류 3000A)가 기록되었으며, 출력운전 중이던 고리\n- 4 -"
        },
        {
          "para_id": "ROOT-027-p007-02",
          "header": "[ROOT-027-p007-02] (PDF 7쪽 · 인쇄 5쪽 · §사건요약)",
          "quote": "⇒ 이 사건은 3호기 비안전모선 13.8kV NSPB를 점검하는 과정에서 분임조장의 작업지\n시 오류(작업대상 판단착오)에 의한 것으로, 작업관리·감독 미흡 및 KPS 정비절차서\n준수 미흡에 기인하여 발생하였다.\n- 작업관리․감독 미흡에 대한 기여 요소는 1) 당일 18시까지 B계열 휴전 작업 완료해야\n됨에 따른 심리적 압박, 2) A계열 작업시 임시 설치되었던 가설물(비계, Scaffold)의 미\n제거, 3) 작업대상 선택단계에서 분임조장의 단독판단 및 작업시 한수원/KPS의 감독\n미흡, 4) 작업자 기기 친숙화 미흡(3인 중 2인이 울진/영광에서 파견되었고, 1인은 경력\n4개월인 인턴사원)으로 판단한다.\n- 절차서 미준수에 대한 상세 기여 요소로는 1) 해당 정비절차서의 가설물 설치 절차 미\n준수(설치/철거 승인), 2) 해당 절차서에 가설물 설치/철거 관련 내용 오류, 3) 정비절\n차서의 초기조건에 계통격리 사전확인 항목 미수행, 4) 이외 정비절차서의 점검 대상\n목록 표에 따른 점검을 수행하지 않고 임의로 작업수행(절차서 미준수/계획 변경 미반\n영)이 있다.\n나 호기\n.\n4\nED G -A\n차단기 투입 지연 원인",
          "paragraph_text": "⇒ 이 사건은 3호기 비안전모선 13.8kV NSPB를 점검하는 과정에서 분임조장의 작업지\n시 오류(작업대상 판단착오)에 의한 것으로, 작업관리·감독 미흡 및 KPS 정비절차서\n준수 미흡에 기인하여 발생하였다.\n- 작업관리․감독 미흡에 대한 기여 요소는 1) 당일 18시까지 B계열 휴전 작업 완료해야\n됨에 따른 심리적 압박, 2) A계열 작업시 임시 설치되었던 가설물(비계, Scaffold)의 미\n제거, 3) 작업대상 선택단계에서 분임조장의 단독판단 및 작업시 한수원/KPS의 감독\n미흡, 4) 작업자 기기 친숙화 미흡(3인 중 2인이 울진/영광에서 파견되었고, 1인은 경력\n4개월인 인턴사원)으로 판단한다.\n- 절차서 미준수에 대한 상세 기여 요소로는 1) 해당 정비절차서의 가설물 설치 절차 미\n준수(설치/철거 승인), 2) 해당 절차서에 가설물 설치/철거 관련 내용 오류, 3) 정비절\n차서의 초기조건에 계통격리 사전확인 항목 미수행, 4) 이외 정비절차서의 점검 대상\n목록 표에 따른 점검을 수행하지 않고 임의로 작업수행(절차서 미준수/계획 변경 미반\n영)이 있다.\n나 호기\n.\n4\nED G -A\n차단기 투입 지연 원인"
        }
      ],
      "counter_evidence": []
    }
  ]
}
```
