# ROOT-031 감사 전달 안내

이 파일 하나에 정본 감사 프롬프트, 출력 스키마, 해당 사건의 블라인드 입력이 모두 포함되어 있습니다.
ChatGPT 이외의 모델을 사용하는 새 대화에서 이 파일 하나만 전달하세요. 해당 사건을 독립 분석했던 기존 대화는 사용하지 마세요.

결과는 아래 출력 스키마의 JSON 객체 하나로 작성하고 파일명을 **ROOT-031.s5b_audit.json**으로 저장해 주세요.
최상위 필드는 `auditor_mode`, `items` 두 개입니다. `case_id`, `model`, `s5a_deterministic` 또는 `s5b_blind_audit` 감싸기를 추가하지 않습니다.
파일명으로 사건을 식별합니다. `auditor_mode`에는 실제 감사 모델명과 독립 블라인드 감사임을 적습니다.
입력 속성 **37개**를 제공 순서대로 빠짐없이 반환하고 `original_decision`은 입력 `decision`을 그대로 복사합니다.
기존 판정의 유지 여부는 `suggested_decision`과 `route`에 기록하세요. 원저자의 사유는 제공되지 않으므로 그 의도를 추정해 사실처럼 쓰지 않습니다.
부분 응답이나 잘린 JSON을 완성 결과로 제출하지 마세요. 결과를 나눠 작성해야 했다면 같은 사건의 항목을 모두 모아 한 JSON으로 완성해 반환하세요.
감사 결과가 모두 pass여도 전문가 승인·배포 상태는 `approved=false`, `can_ship=false`로 유지됩니다. 이 두 상태는 관리 정보이며 반환 스키마 밖의 키로 추가하지 않습니다.

이후 내용은 기존 전달 파일에서 가져온 정본 지침·스키마·블라인드 입력입니다.

# ROOT-031 독립 블라인드 감사 요청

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
  "case_id": "ROOT-031",
  "model": "chatgpt",
  "blind_policy": "original reason and cause_ids intentionally stripped",
  "item_count": 37,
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
      "attribute": "PI2",
      "attribute_name": "문제 평가",
      "attribute_definition": "문제에 대한 원인분석 및 시정조치를 원자력안전의 중요도에 맞게 철저히 평가한다.",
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
      "attribute": "WP2",
      "attribute_name": "설계 여유도",
      "attribute_definition": "설계 여유도 내에서 설비를 운영하고 변경 시에는 체계적이고 엄격한 프로세스를 적용한다. 특히, 핵분열물질 방어, 심층 방어 및 안전설비 유지 등에 주의를 기울인다.",
      "principle": "WP",
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "inferred",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-031-p006-01",
          "header": "[ROOT-031-p006-01] (PDF 6쪽 · 인쇄 6쪽 · §사건요약)",
          "quote": "- 비상발전기(#2)실에서 방출된 소화수는 비상발전기(#1)실을 거쳐 제2제어\n실로 유입되었으며, 각 실 사이에는 방화벽 및 방화문이 설치되어 있으나\n아래쪽의 틈새로 소화수가 침투하였음. 또한, 제2제어실 1층 바닥에서 지\n하층으로 연결되는 신호선을 통하여 소화수가 제2제어실 지하층 천정으로\n침투하였고, 이어 방사선감시패널 상부로 침투하여 패널 내부 기기 오작\n동의 원인이 됨.",
          "paragraph_text": "- 비상발전기(#2)실에서 방출된 소화수는 비상발전기(#1)실을 거쳐 제2제어\n실로 유입되었으며, 각 실 사이에는 방화벽 및 방화문이 설치되어 있으나\n아래쪽의 틈새로 소화수가 침투하였음. 또한, 제2제어실 1층 바닥에서 지\n하층으로 연결되는 신호선을 통하여 소화수가 제2제어실 지하층 천정으로\n침투하였고, 이어 방사선감시패널 상부로 침투하여 패널 내부 기기 오작\n동의 원인이 됨."
        },
        {
          "para_id": "ROOT-031-p014-02",
          "header": "[ROOT-031-p014-02] (PDF 14쪽 · 인쇄 14쪽 · §붙임 2. 제2제어실의 기능)",
          "quote": "제2제어실은 주제어실의 사용불능시 안전에 필요한 제어 및 감시 기능 수행을\n위한 내진 검증된 구조물이다. 제2제어실은 특별안전계통 중 그룹 2 설비인 제\n2정지계통 계측제어 캐비넷 (G, H, J 채널)과 원자로건물 격리 및 살수와 관련\n된 원자로건물 계통 계측제어 캐비넷 (N, P, Q 채널), EWS(Emergency Water\nSupply System) 계측제어 설비 그리고 SCA 패널(지시계 및 수동 스위치)로\n구성되어 있다. 제2정지계통 및 원자로건물 계통의 계측제어 설비는 각각 3개\n채널로 구성되어 있으며, 3채널 중 2개 채널에서 트립 설정치를 초과할 경우,\n제2정지계통 또는 원자로건물 계통(원자로건물 격리, 살수계통)이 작동하게 된\n다. 금번 SCA에 침투한 부분은 SCA 지하 1층(EL 95.43m)에 위치한 원자로건\n물 P, Q 채널이 영향을 받았으며, 이들 채널중 가장 물에 취약한 방사선 감시\n기(제조업체 : Victoren사, 모델명 Universial Digital Ratemeter 942A-200-m35)\n내부 퓨즈가 소손되고, 관련 원자로건물격리계통의 작동신호가 발생되었다.\n- 14 -",
          "paragraph_text": "제2제어실은 주제어실의 사용불능시 안전에 필요한 제어 및 감시 기능 수행을\n위한 내진 검증된 구조물이다. 제2제어실은 특별안전계통 중 그룹 2 설비인 제\n2정지계통 계측제어 캐비넷 (G, H, J 채널)과 원자로건물 격리 및 살수와 관련\n된 원자로건물 계통 계측제어 캐비넷 (N, P, Q 채널), EWS(Emergency Water\nSupply System) 계측제어 설비 그리고 SCA 패널(지시계 및 수동 스위치)로\n구성되어 있다. 제2정지계통 및 원자로건물 계통의 계측제어 설비는 각각 3개\n채널로 구성되어 있으며, 3채널 중 2개 채널에서 트립 설정치를 초과할 경우,\n제2정지계통 또는 원자로건물 계통(원자로건물 격리, 살수계통)이 작동하게 된\n다. 금번 SCA에 침투한 부분은 SCA 지하 1층(EL 95.43m)에 위치한 원자로건\n물 P, Q 채널이 영향을 받았으며, 이들 채널중 가장 물에 취약한 방사선 감시\n기(제조업체 : Victoren사, 모델명 Universial Digital Ratemeter 942A-200-m35)\n내부 퓨즈가 소손되고, 관련 원자로건물격리계통의 작동신호가 발생되었다.\n- 14 -"
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-031-p008-01",
          "header": "[ROOT-031-p008-01] (PDF 8쪽 · 인쇄 8쪽 · §사건요약)",
          "quote": "◦ 소화용수가 침투한 방사선 감시기 패널(중수회수계통, 환기계통)의 P, Q채\n널은 예비품으로 교체하고 교정시험/기능시험을 실시하여 정상적으로 작\n동됨을 확인함.\n◦ P, Q 채널에 포함된 원자로건물 격리계통, 살수계통, EWS (Emergency\nWater Supply System) 관련 계전기 모듈에 대해 절연저항을 측정한 결과,\n1.38kΩ 이상으로 점검기준(수십Ω 이상)을 만족하였고, 계전기 모듈에 가해\n진 전압은 정상전압범위(50±2Vdc) 이내임이 확인되었음. 또한, 신호변환\n(전류→전압) 회로에는 물이 침투되지 않았으며, 정상 작동중임을 확인함.\n2) 제2정지계통 패널 건전성 점검\n◦ 소화용수가 침투된 제2제어실의 1층에는 제2정지계통 패널 3개가 위치하고\n있으며, 사건 발생 당시 제2정지계통 패널 3개 채널(G, H, J)은 영향을 받\n지 않고 정상 기능을 유지하였음.\n◦ 또한, 제2정지계통 패널 중 바닥면과 케이블이 부분 침수되었으나, 점검결\n과 제2정지계통의 모든 기능이 정상적으로 유지되고 있음을 확인함.",
          "paragraph_text": "◦ 소화용수가 침투한 방사선 감시기 패널(중수회수계통, 환기계통)의 P, Q채\n널은 예비품으로 교체하고 교정시험/기능시험을 실시하여 정상적으로 작\n동됨을 확인함.\n◦ P, Q 채널에 포함된 원자로건물 격리계통, 살수계통, EWS (Emergency\nWater Supply System) 관련 계전기 모듈에 대해 절연저항을 측정한 결과,\n1.38kΩ 이상으로 점검기준(수십Ω 이상)을 만족하였고, 계전기 모듈에 가해\n진 전압은 정상전압범위(50±2Vdc) 이내임이 확인되었음. 또한, 신호변환\n(전류→전압) 회로에는 물이 침투되지 않았으며, 정상 작동중임을 확인함.\n2) 제2정지계통 패널 건전성 점검\n◦ 소화용수가 침투된 제2제어실의 1층에는 제2정지계통 패널 3개가 위치하고\n있으며, 사건 발생 당시 제2정지계통 패널 3개 채널(G, H, J)은 영향을 받\n지 않고 정상 기능을 유지하였음.\n◦ 또한, 제2정지계통 패널 중 바닥면과 케이블이 부분 침수되었으나, 점검결\n과 제2정지계통의 모든 기능이 정상적으로 유지되고 있음을 확인함."
        },
        {
          "para_id": "ROOT-031-p010-01",
          "header": "[ROOT-031-p010-01] (PDF 10쪽 · 인쇄 10쪽 · §사건요약)",
          "quote": "원자로건물 격리 신호 발생에 따라 원자로건물의 격리밸브는 모두 정상적으로\n작동하였으며, 원자로건물 격리 신호 발생 패널의 오작동 상태 확인 및 복구에\n따라 원자로격리 밸브에 대한 차단 신호 해제를 통하여 정상 운전상태로 복구\n되었음. 또한, 스프링클러 오작동으로 인하여 영향을 받은 비상발전기#2의 기\n능복구 시까지 운영기술지침서 운전제한사항에 따라 비상발전기#1의 성능이\n건전함을 확인하는 절차를 적절하게 수행하였음.\n또한, 금번 사건으로 소내 외로의 방사능 유출과 방사선피폭이 발생하지 않았\n음을 확인하였음.",
          "paragraph_text": "원자로건물 격리 신호 발생에 따라 원자로건물의 격리밸브는 모두 정상적으로\n작동하였으며, 원자로건물 격리 신호 발생 패널의 오작동 상태 확인 및 복구에\n따라 원자로격리 밸브에 대한 차단 신호 해제를 통하여 정상 운전상태로 복구\n되었음. 또한, 스프링클러 오작동으로 인하여 영향을 받은 비상발전기#2의 기\n능복구 시까지 운영기술지침서 운전제한사항에 따라 비상발전기#1의 성능이\n건전함을 확인하는 절차를 적절하게 수행하였음.\n또한, 금번 사건으로 소내 외로의 방사능 유출과 방사선피폭이 발생하지 않았\n음을 확인하였음."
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
          "para_id": "ROOT-031-p009-01",
          "header": "[ROOT-031-p009-01] (PDF 9쪽 · 인쇄 9쪽 · §사건요약)",
          "quote": "자로건물 격리 신호가 발생하였음.\n◦ 월성 1호기의 원자로건물 격리에 따른 조치사항은 원자로건물 격리시 비정\n상 운전절차(발1-5-301 AOP 68400)를 따르도록 되어 있으나, 금번 사건의\n경우 방사선감시회로의 오작동에 의한 원자로건물 격리가 발생한 것으로\n운전원은 운전절차서(발1-5-083)의 “5.4.2.2 뜻하지 않게 잘못 운전된 경우\n의 복구”에 따라 원자로건물 격리 후 복구 절차를 수행하였음.\n◦ 이러한 운전대응조치의 적절성에 대해 검토한 결과, (1) 원자로건물 격리\n후 복구 절차가 상기 두 절차서 모두에 중복 기술되어 있어 운전원으로 하\n여금 혼동을 야기할 가능성이 있으며, (2) 두 절차서 모두 고-압력 및 고방사능 이외의 고장에 의해 원자로건물 격리가 발생하는 경우에 대해 적용\n하는 경우가 불분명하게 기술되어 있으므로, 이를 명확히 관련 절차서에\n명기하도록 하는 개선이 필요한 것으로 판단함.\n◦ 월성1호기 운영기술지침(3.3.2.6, 비상전원공급계통)에 따르면 한 대의 비상\n발전기가 작동이 안 되는 경우, 이 발전기가 정상상태로 될 때까지 나머지\n한 대의 시험주기를 1/2로 단축시키도록 규정되어 있음.\n금번 사건의 경우에는 비상발전기 #2 및 제어패널의 침수 확인 후, 관련규\n정에 따라 04:52에 비상발전기 #1에 대하여 부하시험을 수행하여 정상상태\n를 확인하였으므로 적절함.",
          "paragraph_text": "자로건물 격리 신호가 발생하였음.\n◦ 월성 1호기의 원자로건물 격리에 따른 조치사항은 원자로건물 격리시 비정\n상 운전절차(발1-5-301 AOP 68400)를 따르도록 되어 있으나, 금번 사건의\n경우 방사선감시회로의 오작동에 의한 원자로건물 격리가 발생한 것으로\n운전원은 운전절차서(발1-5-083)의 “5.4.2.2 뜻하지 않게 잘못 운전된 경우\n의 복구”에 따라 원자로건물 격리 후 복구 절차를 수행하였음.\n◦ 이러한 운전대응조치의 적절성에 대해 검토한 결과, (1) 원자로건물 격리\n후 복구 절차가 상기 두 절차서 모두에 중복 기술되어 있어 운전원으로 하\n여금 혼동을 야기할 가능성이 있으며, (2) 두 절차서 모두 고-압력 및 고방사능 이외의 고장에 의해 원자로건물 격리가 발생하는 경우에 대해 적용\n하는 경우가 불분명하게 기술되어 있으므로, 이를 명확히 관련 절차서에\n명기하도록 하는 개선이 필요한 것으로 판단함.\n◦ 월성1호기 운영기술지침(3.3.2.6, 비상전원공급계통)에 따르면 한 대의 비상\n발전기가 작동이 안 되는 경우, 이 발전기가 정상상태로 될 때까지 나머지\n한 대의 시험주기를 1/2로 단축시키도록 규정되어 있음.\n금번 사건의 경우에는 비상발전기 #2 및 제어패널의 침수 확인 후, 관련규\n정에 따라 04:52에 비상발전기 #1에 대하여 부하시험을 수행하여 정상상태\n를 확인하였으므로 적절함."
        }
      ],
      "counter_evidence": []
    }
  ]
}
```
