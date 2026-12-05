# ROOT-025 감사 전달 안내

이 파일 하나에 정본 감사 프롬프트, 출력 스키마, 해당 사건의 블라인드 입력이 모두 포함되어 있습니다.
ChatGPT 이외의 모델을 사용하는 새 대화에서 이 파일 하나만 전달하세요. 해당 사건을 독립 분석했던 기존 대화는 사용하지 마세요.

결과는 아래 출력 스키마의 JSON 객체 하나로 작성하고 파일명을 **ROOT-025.s5b_audit.json**으로 저장해 주세요.
최상위 필드는 `auditor_mode`, `items` 두 개입니다. `case_id`, `model`, `s5a_deterministic` 또는 `s5b_blind_audit` 감싸기를 추가하지 않습니다.
파일명으로 사건을 식별합니다. `auditor_mode`에는 실제 감사 모델명과 독립 블라인드 감사임을 적습니다.
입력 속성 **39개**를 제공 순서대로 빠짐없이 반환하고 `original_decision`은 입력 `decision`을 그대로 복사합니다.
기존 판정의 유지 여부는 `suggested_decision`과 `route`에 기록하세요. 원저자의 사유는 제공되지 않으므로 그 의도를 추정해 사실처럼 쓰지 않습니다.
부분 응답이나 잘린 JSON을 완성 결과로 제출하지 마세요. 결과를 나눠 작성해야 했다면 같은 사건의 항목을 모두 모아 한 JSON으로 완성해 반환하세요.
감사 결과가 모두 pass여도 전문가 승인·배포 상태는 `approved=false`, `can_ship=false`로 유지됩니다. 이 두 상태는 관리 정보이며 반환 스키마 밖의 키로 추가하지 않습니다.

이후 내용은 기존 전달 파일에서 가져온 정본 지침·스키마·블라인드 입력입니다.

# ROOT-025 독립 블라인드 감사 요청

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
  "case_id": "ROOT-025",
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-025-p007-02",
          "header": "[ROOT-025-p007-02] (PDF 7쪽 · 인쇄 5쪽 · §표지)",
          "quote": "해당 운전조 면담 결과, 주의 사항을 누락한 원인에 대해 선행 운전조에서 당연히 확인\n하였을 것이라고 생각하고 이를 재확인하지 않았으며 이는 Self-Checking이 미흡한 것\n으로 판단한다.\n⇒ 발전소 보호신호 중 S/G 저압력, 가압기 저압력 가변설정치는 운전모드 변경전에 반\n드시 확인해야 하는 중요한 단계임에도 불구하고 종합-3001 절차를 진행하는 운전조\n5, 4, 6팀은 해당 단계를 수행하는 운전조(3팀)에서 확인할 것이라고 생각하였고, 해\n당 단계를 수행하는 운전조에서는 선행 운전조(5팀)가 확인하였을 것이라고 생각하\n는 등 일련의 부주의가 반복된 것으로 판단한다.\n계통·기기 거동 및 운전조치 평가\n계통·기기 거동 평가\n○ 가압기 저압력 신호에 의해서 작동되어야 하는 공학적안전설비 작동신호는 안전주입\n작동신호(SIAS), 격납건물격리작동신호(CIAS) 및 제어실비상환기작동신호(CREVAS)로\n서 이들은 설계된 바대로 정상적으로 작동되었음을 사건순서기록(SOER)을 통해 확인\n하였다.\n- 비상디젤발전기(EDG)는 SIAS에 따라 자동기동하여 기준치(10초) 이내 도달하였고\n이후 무부하 운전상태로 유지하였음을 확인하였다.\n-\n3.2\n3.2.1\n- 5 -",
          "paragraph_text": "해당 운전조 면담 결과, 주의 사항을 누락한 원인에 대해 선행 운전조에서 당연히 확인\n하였을 것이라고 생각하고 이를 재확인하지 않았으며 이는 Self-Checking이 미흡한 것\n으로 판단한다.\n⇒ 발전소 보호신호 중 S/G 저압력, 가압기 저압력 가변설정치는 운전모드 변경전에 반\n드시 확인해야 하는 중요한 단계임에도 불구하고 종합-3001 절차를 진행하는 운전조\n5, 4, 6팀은 해당 단계를 수행하는 운전조(3팀)에서 확인할 것이라고 생각하였고, 해\n당 단계를 수행하는 운전조에서는 선행 운전조(5팀)가 확인하였을 것이라고 생각하\n는 등 일련의 부주의가 반복된 것으로 판단한다.\n계통·기기 거동 및 운전조치 평가\n계통·기기 거동 평가\n○ 가압기 저압력 신호에 의해서 작동되어야 하는 공학적안전설비 작동신호는 안전주입\n작동신호(SIAS), 격납건물격리작동신호(CIAS) 및 제어실비상환기작동신호(CREVAS)로\n서 이들은 설계된 바대로 정상적으로 작동되었음을 사건순서기록(SOER)을 통해 확인\n하였다.\n- 비상디젤발전기(EDG)는 SIAS에 따라 자동기동하여 기준치(10초) 이내 도달하였고\n이후 무부하 운전상태로 유지하였음을 확인하였다.\n-\n3.2\n3.2.1\n- 5 -"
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
          "para_id": "ROOT-025-p006-03",
          "header": "[ROOT-025-p006-03] (PDF 6쪽 · 인쇄 4쪽 · §표지)",
          "quote": "⇒ 위와 같이 1) 교정 절차서의 해당 복귀단계가 불완전하게 기술되어 있었으며, 2) 정\n비 대상 기기에 대한 이해 부족, 3) 다수 작업 동시 진행에 따른 집중력 저하, 4) 발\n전소 재기동 계획에 따른 시간 압박으로 야간 시간대(24일(토) 22:00~23:30) 작업 수\n행 등 여러 복합적인 상황에서 계통복귀를 누락한 것으로 판단한다.\n운전모드 변경 모드 → 절차 수행 중 발전소 초기조건 확인 미흡 및 가압기 저\n압력 설정치 확인 절차 누락\n○ 11월 25일 05:00분 운전조 5팀은 원자로 운전모드를 변경하기 위한 종합-3001(상온\n정지 상태로부터 고온대기 상태운전) 절차를 착수하였다. 종합-3001의 4.0(초기조건)\n단계 4.1.7 (RPS 및 ESFAS가 운전가능상태 확인)에서, 운전원은 RPS 및 ESFAS\nTrip/Pre-trip 우회지시 상태등과 ESFAS 신호 관련 경보창 점등 상태를 확인하였으\n나 해당 정비원으로부터 관련 정비현황을 보고받지 못하였고 이를 별도로 확인하는\n조치를 수행하지 않았다.\n- 따라서 가압기 저압력 설정치는 교정작업 후 잘못 설정된 상태(111㎏/㎠)로 사건\n발생 후 설정값을 초기화될 때 까지 지속되었다.\n○ 전일 운전조 5팀(Night 조) 이후 연속적으로 당일 운전조 4(Day 조), 6(After 조), 3\n팀(Night 조)도 종합-3001의 3.0(주의 및 제한사항) 단계 3.4.5(안전주입 설정치 확인)\n를 모두 확인하지 못하였다.",
          "paragraph_text": "⇒ 위와 같이 1) 교정 절차서의 해당 복귀단계가 불완전하게 기술되어 있었으며, 2) 정\n비 대상 기기에 대한 이해 부족, 3) 다수 작업 동시 진행에 따른 집중력 저하, 4) 발\n전소 재기동 계획에 따른 시간 압박으로 야간 시간대(24일(토) 22:00~23:30) 작업 수\n행 등 여러 복합적인 상황에서 계통복귀를 누락한 것으로 판단한다.\n운전모드 변경 모드 → 절차 수행 중 발전소 초기조건 확인 미흡 및 가압기 저\n압력 설정치 확인 절차 누락\n○ 11월 25일 05:00분 운전조 5팀은 원자로 운전모드를 변경하기 위한 종합-3001(상온\n정지 상태로부터 고온대기 상태운전) 절차를 착수하였다. 종합-3001의 4.0(초기조건)\n단계 4.1.7 (RPS 및 ESFAS가 운전가능상태 확인)에서, 운전원은 RPS 및 ESFAS\nTrip/Pre-trip 우회지시 상태등과 ESFAS 신호 관련 경보창 점등 상태를 확인하였으\n나 해당 정비원으로부터 관련 정비현황을 보고받지 못하였고 이를 별도로 확인하는\n조치를 수행하지 않았다.\n- 따라서 가압기 저압력 설정치는 교정작업 후 잘못 설정된 상태(111㎏/㎠)로 사건\n발생 후 설정값을 초기화될 때 까지 지속되었다.\n○ 전일 운전조 5팀(Night 조) 이후 연속적으로 당일 운전조 4(Day 조), 6(After 조), 3\n팀(Night 조)도 종합-3001의 3.0(주의 및 제한사항) 단계 3.4.5(안전주입 설정치 확인)\n를 모두 확인하지 못하였다."
        },
        {
          "para_id": "ROOT-025-p007-02",
          "header": "[ROOT-025-p007-02] (PDF 7쪽 · 인쇄 5쪽 · §표지)",
          "quote": "해당 운전조 면담 결과, 주의 사항을 누락한 원인에 대해 선행 운전조에서 당연히 확인\n하였을 것이라고 생각하고 이를 재확인하지 않았으며 이는 Self-Checking이 미흡한 것\n으로 판단한다.\n⇒ 발전소 보호신호 중 S/G 저압력, 가압기 저압력 가변설정치는 운전모드 변경전에 반\n드시 확인해야 하는 중요한 단계임에도 불구하고 종합-3001 절차를 진행하는 운전조\n5, 4, 6팀은 해당 단계를 수행하는 운전조(3팀)에서 확인할 것이라고 생각하였고, 해\n당 단계를 수행하는 운전조에서는 선행 운전조(5팀)가 확인하였을 것이라고 생각하\n는 등 일련의 부주의가 반복된 것으로 판단한다.\n계통·기기 거동 및 운전조치 평가\n계통·기기 거동 평가\n○ 가압기 저압력 신호에 의해서 작동되어야 하는 공학적안전설비 작동신호는 안전주입\n작동신호(SIAS), 격납건물격리작동신호(CIAS) 및 제어실비상환기작동신호(CREVAS)로\n서 이들은 설계된 바대로 정상적으로 작동되었음을 사건순서기록(SOER)을 통해 확인\n하였다.\n- 비상디젤발전기(EDG)는 SIAS에 따라 자동기동하여 기준치(10초) 이내 도달하였고\n이후 무부하 운전상태로 유지하였음을 확인하였다.\n-\n3.2\n3.2.1\n- 5 -",
          "paragraph_text": "해당 운전조 면담 결과, 주의 사항을 누락한 원인에 대해 선행 운전조에서 당연히 확인\n하였을 것이라고 생각하고 이를 재확인하지 않았으며 이는 Self-Checking이 미흡한 것\n으로 판단한다.\n⇒ 발전소 보호신호 중 S/G 저압력, 가압기 저압력 가변설정치는 운전모드 변경전에 반\n드시 확인해야 하는 중요한 단계임에도 불구하고 종합-3001 절차를 진행하는 운전조\n5, 4, 6팀은 해당 단계를 수행하는 운전조(3팀)에서 확인할 것이라고 생각하였고, 해\n당 단계를 수행하는 운전조에서는 선행 운전조(5팀)가 확인하였을 것이라고 생각하\n는 등 일련의 부주의가 반복된 것으로 판단한다.\n계통·기기 거동 및 운전조치 평가\n계통·기기 거동 평가\n○ 가압기 저압력 신호에 의해서 작동되어야 하는 공학적안전설비 작동신호는 안전주입\n작동신호(SIAS), 격납건물격리작동신호(CIAS) 및 제어실비상환기작동신호(CREVAS)로\n서 이들은 설계된 바대로 정상적으로 작동되었음을 사건순서기록(SOER)을 통해 확인\n하였다.\n- 비상디젤발전기(EDG)는 SIAS에 따라 자동기동하여 기준치(10초) 이내 도달하였고\n이후 무부하 운전상태로 유지하였음을 확인하였다.\n-\n3.2\n3.2.1\n- 5 -"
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
          "para_id": "ROOT-025-p005-01",
          "header": "[ROOT-025-p005-01] (PDF 5쪽 · 인쇄 3쪽 · §표지)",
          "quote": "발전소 보호계통 교정 작업 후 계통 복귀 누락\n사건 발생에 기여한 인적오류 발생 원인점검을 위하여 사건조사팀은 수회에 걸쳐 관계\n자를 면담하였으며, 면담 내용 및 관련 서류 등에 대한 검토결과는 다음과 같다.\n○ 정기시험을 수행한 계측제어팀 정비원은 지난 울진 5호기 계획예방정비 기간 중에\n“발전소 보호계통 교정” 작업에 참여하였으나 절차서 전체가 아닌 일부분만 수행한\n경험을 가지고 있으며, 금번 작업과 관련된 교육은 받지 않은 것으로 진술 하였다.\n3.1.1",
          "paragraph_text": "발전소 보호계통 교정 작업 후 계통 복귀 누락\n사건 발생에 기여한 인적오류 발생 원인점검을 위하여 사건조사팀은 수회에 걸쳐 관계\n자를 면담하였으며, 면담 내용 및 관련 서류 등에 대한 검토결과는 다음과 같다.\n○ 정기시험을 수행한 계측제어팀 정비원은 지난 울진 5호기 계획예방정비 기간 중에\n“발전소 보호계통 교정” 작업에 참여하였으나 절차서 전체가 아닌 일부분만 수행한\n경험을 가지고 있으며, 금번 작업과 관련된 교육은 받지 않은 것으로 진술 하였다.\n3.1.1"
        },
        {
          "para_id": "ROOT-025-p005-02",
          "header": "[ROOT-025-p005-02] (PDF 5쪽 · 인쇄 3쪽 · §표지)",
          "quote": "※ 울진 5호기 계획예방정비 시에는 계측제어팀의 다른 정비원이 수행한 시험에 교육 목적으\n로 참여하였으나 당시 “11.1 계통복귀” 수행 단계에는 참여하지 않음.",
          "paragraph_text": "※ 울진 5호기 계획예방정비 시에는 계측제어팀의 다른 정비원이 수행한 시험에 교육 목적으\n로 참여하였으나 당시 “11.1 계통복귀” 수행 단계에는 참여하지 않음."
        },
        {
          "para_id": "ROOT-025-p005-07",
          "header": "[ROOT-025-p005-07] (PDF 5쪽 · 인쇄 3쪽 · §표지)",
          "quote": "○ 정비원은 당시 정기시험 절차서(정기-6711C)의 “11.1 계통 복귀” 단계에 명시된 계\n통복귀 조치 의미를 채널(A,B,C,D)별 압력 지시값의 유효숫자를 일치시키는 것으로\n이해하고 있었으며 시험을 위해 설정된 111㎏/㎠ 설정값이 7㎏/㎠으로 초기화 된다\n는 계통 이해가 부족하여 계통 복귀를 생략해도 된다고 오판하였다.\n- “정기-6711C 단계 11.1 계통복귀”에는 PM 모듈 간 설정치 오류에 대한 설명만\n기술하였을 뿐, 시험을 위한 설정값을 초기화 하는 별도의 의미가 기술되어 있지\n1)\n- 3 -",
          "paragraph_text": "○ 정비원은 당시 정기시험 절차서(정기-6711C)의 “11.1 계통 복귀” 단계에 명시된 계\n통복귀 조치 의미를 채널(A,B,C,D)별 압력 지시값의 유효숫자를 일치시키는 것으로\n이해하고 있었으며 시험을 위해 설정된 111㎏/㎠ 설정값이 7㎏/㎠으로 초기화 된다\n는 계통 이해가 부족하여 계통 복귀를 생략해도 된다고 오판하였다.\n- “정기-6711C 단계 11.1 계통복귀”에는 PM 모듈 간 설정치 오류에 대한 설명만\n기술하였을 뿐, 시험을 위한 설정값을 초기화 하는 별도의 의미가 기술되어 있지\n1)\n- 3 -"
        },
        {
          "para_id": "ROOT-025-p006-01",
          "header": "[ROOT-025-p006-01] (PDF 6쪽 · 인쇄 4쪽 · §표지)",
          "quote": "않은 것은 절차서가 불완전하게 기술된 것이다.\n- 따라서, 해당 정비원의 경우 수행 작업에 대한 교육을 받지 못하였고 경험이 부\n족한 상태에서 아래에 기술된 내용만으로는 설정값 초기화의 의미를 이해하기 어\n려웠을 것으로 판단된다.",
          "paragraph_text": "않은 것은 절차서가 불완전하게 기술된 것이다.\n- 따라서, 해당 정비원의 경우 수행 작업에 대한 교육을 받지 못하였고 경험이 부\n족한 상태에서 아래에 기술된 내용만으로는 설정값 초기화의 의미를 이해하기 어\n려웠을 것으로 판단된다."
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
          "para_id": "ROOT-025-p005-03",
          "header": "[ROOT-025-p005-03] (PDF 5쪽 · 인쇄 3쪽 · §표지)",
          "quote": "○ 복귀절차를 누락한 정비원은 금번 계획예방정비 기간 중인 10월26일부터 11월 26일\n까지 이번에 문제가 된 “발전소 보호계통 교정” 작업을 포함하여 아래 표와 같이\n총 20개의 여러 작업을 짧은 시간 간격을 두고 진행하였음을 확인하였다.\n오더번호\n50599425\n50599426\n50599427\n30336693\n30336677\n50599419\n30336626\n30336627\n30336630\n30336629\n30336631\n30336628\n30336664\n30336681\n30336682\n30336536\n30336535\n30336537\n30336538\n30336632\n내역",
          "paragraph_text": "○ 복귀절차를 누락한 정비원은 금번 계획예방정비 기간 중인 10월26일부터 11월 26일\n까지 이번에 문제가 된 “발전소 보호계통 교정” 작업을 포함하여 아래 표와 같이\n총 20개의 여러 작업을 짧은 시간 간격을 두고 진행하였음을 확인하였다.\n오더번호\n50599425\n50599426\n50599427\n30336693\n30336677\n50599419\n30336626\n30336627\n30336630\n30336629\n30336631\n30336628\n30336664\n30336681\n30336682\n30336536\n30336535\n30336537\n30336538\n30336632\n내역"
        },
        {
          "para_id": "ROOT-025-p006-03",
          "header": "[ROOT-025-p006-03] (PDF 6쪽 · 인쇄 4쪽 · §표지)",
          "quote": "⇒ 위와 같이 1) 교정 절차서의 해당 복귀단계가 불완전하게 기술되어 있었으며, 2) 정\n비 대상 기기에 대한 이해 부족, 3) 다수 작업 동시 진행에 따른 집중력 저하, 4) 발\n전소 재기동 계획에 따른 시간 압박으로 야간 시간대(24일(토) 22:00~23:30) 작업 수\n행 등 여러 복합적인 상황에서 계통복귀를 누락한 것으로 판단한다.\n운전모드 변경 모드 → 절차 수행 중 발전소 초기조건 확인 미흡 및 가압기 저\n압력 설정치 확인 절차 누락\n○ 11월 25일 05:00분 운전조 5팀은 원자로 운전모드를 변경하기 위한 종합-3001(상온\n정지 상태로부터 고온대기 상태운전) 절차를 착수하였다. 종합-3001의 4.0(초기조건)\n단계 4.1.7 (RPS 및 ESFAS가 운전가능상태 확인)에서, 운전원은 RPS 및 ESFAS\nTrip/Pre-trip 우회지시 상태등과 ESFAS 신호 관련 경보창 점등 상태를 확인하였으\n나 해당 정비원으로부터 관련 정비현황을 보고받지 못하였고 이를 별도로 확인하는\n조치를 수행하지 않았다.\n- 따라서 가압기 저압력 설정치는 교정작업 후 잘못 설정된 상태(111㎏/㎠)로 사건\n발생 후 설정값을 초기화될 때 까지 지속되었다.\n○ 전일 운전조 5팀(Night 조) 이후 연속적으로 당일 운전조 4(Day 조), 6(After 조), 3\n팀(Night 조)도 종합-3001의 3.0(주의 및 제한사항) 단계 3.4.5(안전주입 설정치 확인)\n를 모두 확인하지 못하였다.",
          "paragraph_text": "⇒ 위와 같이 1) 교정 절차서의 해당 복귀단계가 불완전하게 기술되어 있었으며, 2) 정\n비 대상 기기에 대한 이해 부족, 3) 다수 작업 동시 진행에 따른 집중력 저하, 4) 발\n전소 재기동 계획에 따른 시간 압박으로 야간 시간대(24일(토) 22:00~23:30) 작업 수\n행 등 여러 복합적인 상황에서 계통복귀를 누락한 것으로 판단한다.\n운전모드 변경 모드 → 절차 수행 중 발전소 초기조건 확인 미흡 및 가압기 저\n압력 설정치 확인 절차 누락\n○ 11월 25일 05:00분 운전조 5팀은 원자로 운전모드를 변경하기 위한 종합-3001(상온\n정지 상태로부터 고온대기 상태운전) 절차를 착수하였다. 종합-3001의 4.0(초기조건)\n단계 4.1.7 (RPS 및 ESFAS가 운전가능상태 확인)에서, 운전원은 RPS 및 ESFAS\nTrip/Pre-trip 우회지시 상태등과 ESFAS 신호 관련 경보창 점등 상태를 확인하였으\n나 해당 정비원으로부터 관련 정비현황을 보고받지 못하였고 이를 별도로 확인하는\n조치를 수행하지 않았다.\n- 따라서 가압기 저압력 설정치는 교정작업 후 잘못 설정된 상태(111㎏/㎠)로 사건\n발생 후 설정값을 초기화될 때 까지 지속되었다.\n○ 전일 운전조 5팀(Night 조) 이후 연속적으로 당일 운전조 4(Day 조), 6(After 조), 3\n팀(Night 조)도 종합-3001의 3.0(주의 및 제한사항) 단계 3.4.5(안전주입 설정치 확인)\n를 모두 확인하지 못하였다."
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
          "para_id": "ROOT-025-p005-07",
          "header": "[ROOT-025-p005-07] (PDF 5쪽 · 인쇄 3쪽 · §표지)",
          "quote": "○ 정비원은 당시 정기시험 절차서(정기-6711C)의 “11.1 계통 복귀” 단계에 명시된 계\n통복귀 조치 의미를 채널(A,B,C,D)별 압력 지시값의 유효숫자를 일치시키는 것으로\n이해하고 있었으며 시험을 위해 설정된 111㎏/㎠ 설정값이 7㎏/㎠으로 초기화 된다\n는 계통 이해가 부족하여 계통 복귀를 생략해도 된다고 오판하였다.\n- “정기-6711C 단계 11.1 계통복귀”에는 PM 모듈 간 설정치 오류에 대한 설명만\n기술하였을 뿐, 시험을 위한 설정값을 초기화 하는 별도의 의미가 기술되어 있지\n1)\n- 3 -",
          "paragraph_text": "○ 정비원은 당시 정기시험 절차서(정기-6711C)의 “11.1 계통 복귀” 단계에 명시된 계\n통복귀 조치 의미를 채널(A,B,C,D)별 압력 지시값의 유효숫자를 일치시키는 것으로\n이해하고 있었으며 시험을 위해 설정된 111㎏/㎠ 설정값이 7㎏/㎠으로 초기화 된다\n는 계통 이해가 부족하여 계통 복귀를 생략해도 된다고 오판하였다.\n- “정기-6711C 단계 11.1 계통복귀”에는 PM 모듈 간 설정치 오류에 대한 설명만\n기술하였을 뿐, 시험을 위한 설정값을 초기화 하는 별도의 의미가 기술되어 있지\n1)\n- 3 -"
        },
        {
          "para_id": "ROOT-025-p006-01",
          "header": "[ROOT-025-p006-01] (PDF 6쪽 · 인쇄 4쪽 · §표지)",
          "quote": "않은 것은 절차서가 불완전하게 기술된 것이다.\n- 따라서, 해당 정비원의 경우 수행 작업에 대한 교육을 받지 못하였고 경험이 부\n족한 상태에서 아래에 기술된 내용만으로는 설정값 초기화의 의미를 이해하기 어\n려웠을 것으로 판단된다.",
          "paragraph_text": "않은 것은 절차서가 불완전하게 기술된 것이다.\n- 따라서, 해당 정비원의 경우 수행 작업에 대한 교육을 받지 못하였고 경험이 부\n족한 상태에서 아래에 기술된 내용만으로는 설정값 초기화의 의미를 이해하기 어\n려웠을 것으로 판단된다."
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
          "para_id": "ROOT-025-p004-02",
          "header": "[ROOT-025-p004-02] (PDF 4쪽 · 인쇄 2쪽 · §표지)",
          "quote": "○ KINS 사건조사팀은 원전 안전성 평가를 위해 1) 사건발생 원인평가, 2) 계통·기기\n거동 및 운전조치 평가, 3) 재발방지대책의 적절성을 검토하였다.\n사건발생 원인평가\n부적절한 안전주입 발생 개요\n○ 계측제어팀 정비원은 금번 제6차 계획예방정비기간인 2012년 10월 26일 부터 시작한\n정기시험(정기-6711C, 원자로보호계통 교정)의 모든 교정 및 기능 시험을 11월 24일 에\n완료하였으나, 해당 절차서에 명기된 계통 복귀 절차(111㎏/㎠ → 7㎏/㎠)를 누락하였\n으며, 이로 인해 울진 6호기는 가압기 압력이 안전주입 우회신호가 자동으로 해제되는\n압력(35㎏/㎠)에 도달할 경우 안전주입이 발생할 수 있는 조건이 되었다.\n○ 11월 26일 00:30분경부터 사건발생 직전까지 운전원은 해당 절차에 따라 원자로냉각\n재계통(Reactor Coolant System : RCS)을 승압하는 과정 중, RCS 저압력 설정치를\n재확인하도록 명시된 “주의 사항”을 간과함으로써 RCS 압력이 안전주입 우회신호\n자동해제 압력(35㎏/㎠)에 도달한 즉시 가압기 저압력 오신호에 의해 부적절한 안전\n주입이 발생 하였다. 아래 표와 그림은 MCR 운전조에 따른 절차 수행 미비점과 운\n전모드 변경 관련 시간대별 정비 및 운전활동 내용이다.\n3.1\n[\n]",
          "paragraph_text": "○ KINS 사건조사팀은 원전 안전성 평가를 위해 1) 사건발생 원인평가, 2) 계통·기기\n거동 및 운전조치 평가, 3) 재발방지대책의 적절성을 검토하였다.\n사건발생 원인평가\n부적절한 안전주입 발생 개요\n○ 계측제어팀 정비원은 금번 제6차 계획예방정비기간인 2012년 10월 26일 부터 시작한\n정기시험(정기-6711C, 원자로보호계통 교정)의 모든 교정 및 기능 시험을 11월 24일 에\n완료하였으나, 해당 절차서에 명기된 계통 복귀 절차(111㎏/㎠ → 7㎏/㎠)를 누락하였\n으며, 이로 인해 울진 6호기는 가압기 압력이 안전주입 우회신호가 자동으로 해제되는\n압력(35㎏/㎠)에 도달할 경우 안전주입이 발생할 수 있는 조건이 되었다.\n○ 11월 26일 00:30분경부터 사건발생 직전까지 운전원은 해당 절차에 따라 원자로냉각\n재계통(Reactor Coolant System : RCS)을 승압하는 과정 중, RCS 저압력 설정치를\n재확인하도록 명시된 “주의 사항”을 간과함으로써 RCS 압력이 안전주입 우회신호\n자동해제 압력(35㎏/㎠)에 도달한 즉시 가압기 저압력 오신호에 의해 부적절한 안전\n주입이 발생 하였다. 아래 표와 그림은 MCR 운전조에 따른 절차 수행 미비점과 운\n전모드 변경 관련 시간대별 정비 및 운전활동 내용이다.\n3.1\n[\n]"
        },
        {
          "para_id": "ROOT-025-p007-01",
          "header": "[ROOT-025-p007-01] (PDF 7쪽 · 인쇄 5쪽 · §표지)",
          "quote": "⇒ 운전원은 종합-3001의 초기조건 단계 4.1.7를 확인하기 위한 충분한 조치를 못하였고\n결과적으로 단계 4.1.7 확인이 미흡했던 것으로 판단한다.\n○ 11월 26일 Night 운전조(3팀)은 00:30부터 운전모드 변경을 위해 RCS 승압 및 승온\n을 진행하기 시작하였다. 종합-3001 절차서에는 단계 5.36 수행 전에 부적절한 SI 발\n생 방지를 위한 가압기 저압력 설정치 재확인 단계가 “주의사항”으로 명시되어 있\n으나 운전팀은 이에 대한 확인을 누락하고 RCS를 계속 승압하였으며, 이에 따라\nRCS 압력이 안전주입 신호 우회 해제 압력 35㎏/㎠에 도달한 순간 안전주입이 발\n생하였다.",
          "paragraph_text": "⇒ 운전원은 종합-3001의 초기조건 단계 4.1.7를 확인하기 위한 충분한 조치를 못하였고\n결과적으로 단계 4.1.7 확인이 미흡했던 것으로 판단한다.\n○ 11월 26일 Night 운전조(3팀)은 00:30부터 운전모드 변경을 위해 RCS 승압 및 승온\n을 진행하기 시작하였다. 종합-3001 절차서에는 단계 5.36 수행 전에 부적절한 SI 발\n생 방지를 위한 가압기 저압력 설정치 재확인 단계가 “주의사항”으로 명시되어 있\n으나 운전팀은 이에 대한 확인을 누락하고 RCS를 계속 승압하였으며, 이에 따라\nRCS 압력이 안전주입 신호 우회 해제 압력 35㎏/㎠에 도달한 순간 안전주입이 발\n생하였다."
        },
        {
          "para_id": "ROOT-025-p008-01",
          "header": "[ROOT-025-p008-01] (PDF 8쪽 · 인쇄 2쪽 · §표지)",
          "quote": "최종안전성분석보고서 표 7.3-15 및 7.3-16에 제시된 CIAS, SIAS, CREVAS 발생에\n따라 동작되어야 하는 모든 기기들은 설계된 바대로 동작하였음을 확인하였고, 표\n7.3-18에 제시된 공학적안전설비 응답시간 관점에서 EDG, HPSIP, LPSIP 등 동작\n기기의 지연시간을 검토한 결과 요구조건에 모두 만족함을 확인하였다. 사건 발생 후 운전조치 평가\n○ 운전원은 안전주입 발생 후 가압기 수위 및 압력, 격납건물 압력 및 방사능 경보 등을\n확인을 통해 SIAS 오동작으로 판단하여 “비정상-3712B (SIAS 오동작)”에 따라 발전소\n안정화 조치를 신속히 수행하였다. ○ 그러나, 운전원은 비정상-3712B를 수행하는 과정에서 다음과 같은 이유로 절차를\n순차적으로 수행하지 않았고 발전팀장의 판단으로 LCO 3.6.3.1을 적용하였다. - 비정상 절차서에 따르면 SI 오신호 재확인 후 HPSI A/B 펌프, LPSI A/B 펌프를\n순차적으로 정지 하여야 하나, 운전원은 LPSI A/B 펌프 정지 11분후 HPSI A/B\n펌프를 정지하였다. 해당 운전조 면담 결과, 유량형성이 되지 않은 LPSI 펌프를\n우선 정지, 발전소 상태 확인 후 HPSI 펌프를 정지 하였다고 진술하였다.",
          "paragraph_text": "최종안전성분석보고서 표 7.3-15 및 7.3-16에 제시된 CIAS, SIAS, CREVAS 발생에\n따라 동작되어야 하는 모든 기기들은 설계된 바대로 동작하였음을 확인하였고, 표\n7.3-18에 제시된 공학적안전설비 응답시간 관점에서 EDG, HPSIP, LPSIP 등 동작\n기기의 지연시간을 검토한 결과 요구조건에 모두 만족함을 확인하였다. 사건 발생 후 운전조치 평가\n○ 운전원은 안전주입 발생 후 가압기 수위 및 압력, 격납건물 압력 및 방사능 경보 등을\n확인을 통해 SIAS 오동작으로 판단하여 “비정상-3712B (SIAS 오동작)”에 따라 발전소\n안정화 조치를 신속히 수행하였다. ○ 그러나, 운전원은 비정상-3712B를 수행하는 과정에서 다음과 같은 이유로 절차를\n순차적으로 수행하지 않았고 발전팀장의 판단으로 LCO 3.6.3.1을 적용하였다. - 비정상 절차서에 따르면 SI 오신호 재확인 후 HPSI A/B 펌프, LPSI A/B 펌프를\n순차적으로 정지 하여야 하나, 운전원은 LPSI A/B 펌프 정지 11분후 HPSI A/B\n펌프를 정지하였다. 해당 운전조 면담 결과, 유량형성이 되지 않은 LPSI 펌프를\n우선 정지, 발전소 상태 확인 후 HPSI 펌프를 정지 하였다고 진술하였다."
        },
        {
          "para_id": "ROOT-025-p008-02",
          "header": "[ROOT-025-p008-02] (PDF 8쪽 · 인쇄 2쪽 · §표지)",
          "quote": "- 사건 발생 33분 후 발전팀장은 격납건물 격리밸브 차단상태에서 가압기 압력 및\n수위 제어를 적절하게 수행하기 위해, 유출유로 격리밸브를 수동으로 개방하였다. ⇒ 안전주입 후 운전원은 발전소 상태를 신속히 파악하여 복구 절차서인 비정상절차서\n를 적용하여 발전소를 안정화시켰다. 다만, 비정상절차 수행 중에 HPSI A/B 펌프\n수동 정지를 절차순서대로 수행하지 않았고, 이로 인해 가압기의 수위가 예상보다 많이 증가하자 이를 해소하기 위해 유출유로 격리밸브를 수동으로 개방한 것은 절\n차서를 미준수한 것이다. 안전성 평가\n안전주입에 따른 구조 건전성 평가\n사건조사팀은 안전주입과 관련하여 주요기기 구조 건전성 영향평가를 위해 압력-온도\n과도이력 검토와 안전주입노즐 및 원자로용기에 대한 피로 및 열응력 평가를 요구하\n였고, 원전운영자는 관련 자료를 제출하였으며 이에 대한 검토결과는 다음과 같다. ○ 원자로냉각재계통 압력-온도 과도 이력 평가 결과,\n- RWT 수위 변화(88.7→87.5%)를 근거로 안전주입은 약 30톤이 주입되었으며 과도\n상태에서 냉각재 평균온도 변화는 171℃ → 156.7℃(온도변화 약 14.3℃)이며, 냉각\n재 압력 변화는 34.7 kg/cm2 → 72.5 kg/cm (압력변화 약 37.8 kg/cm ) 였다. 이\n-\n3.2.2\n3.3",
          "paragraph_text": "- 사건 발생 33분 후 발전팀장은 격납건물 격리밸브 차단상태에서 가압기 압력 및\n수위 제어를 적절하게 수행하기 위해, 유출유로 격리밸브를 수동으로 개방하였다. ⇒ 안전주입 후 운전원은 발전소 상태를 신속히 파악하여 복구 절차서인 비정상절차서\n를 적용하여 발전소를 안정화시켰다. 다만, 비정상절차 수행 중에 HPSI A/B 펌프\n수동 정지를 절차순서대로 수행하지 않았고, 이로 인해 가압기의 수위가 예상보다 많이 증가하자 이를 해소하기 위해 유출유로 격리밸브를 수동으로 개방한 것은 절\n차서를 미준수한 것이다. 안전성 평가\n안전주입에 따른 구조 건전성 평가\n사건조사팀은 안전주입과 관련하여 주요기기 구조 건전성 영향평가를 위해 압력-온도\n과도이력 검토와 안전주입노즐 및 원자로용기에 대한 피로 및 열응력 평가를 요구하\n였고, 원전운영자는 관련 자료를 제출하였으며 이에 대한 검토결과는 다음과 같다. ○ 원자로냉각재계통 압력-온도 과도 이력 평가 결과,\n- RWT 수위 변화(88.7→87.5%)를 근거로 안전주입은 약 30톤이 주입되었으며 과도\n상태에서 냉각재 평균온도 변화는 171℃ → 156.7℃(온도변화 약 14.3℃)이며, 냉각\n재 압력 변화는 34.7 kg/cm2 → 72.5 kg/cm (압력변화 약 37.8 kg/cm ) 였다. 이\n-\n3.2.2\n3.3"
        }
      ],
      "counter_evidence": []
    }
  ]
}
```
