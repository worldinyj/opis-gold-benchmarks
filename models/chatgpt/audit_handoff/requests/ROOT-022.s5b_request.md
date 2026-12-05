# ROOT-022 감사 전달 안내

이 파일 하나에 정본 감사 프롬프트, 출력 스키마, 해당 사건의 블라인드 입력이 모두 포함되어 있습니다.
ChatGPT 이외의 모델을 사용하는 새 대화에서 이 파일 하나만 전달하세요. 해당 사건을 독립 분석했던 기존 대화는 사용하지 마세요.

결과는 아래 출력 스키마의 JSON 객체 하나로 작성하고 파일명을 **ROOT-022.s5b_audit.json**으로 저장해 주세요.
최상위 필드는 `auditor_mode`, `items` 두 개입니다. `case_id`, `model`, `s5a_deterministic` 또는 `s5b_blind_audit` 감싸기를 추가하지 않습니다.
파일명으로 사건을 식별합니다. `auditor_mode`에는 실제 감사 모델명과 독립 블라인드 감사임을 적습니다.
입력 속성 **38개**를 제공 순서대로 빠짐없이 반환하고 `original_decision`은 입력 `decision`을 그대로 복사합니다.
기존 판정의 유지 여부는 `suggested_decision`과 `route`에 기록하세요. 원저자의 사유는 제공되지 않으므로 그 의도를 추정해 사실처럼 쓰지 않습니다.
부분 응답이나 잘린 JSON을 완성 결과로 제출하지 마세요. 결과를 나눠 작성해야 했다면 같은 사건의 항목을 모두 모아 한 JSON으로 완성해 반환하세요.
감사 결과가 모두 pass여도 전문가 승인·배포 상태는 `approved=false`, `can_ship=false`로 유지됩니다. 이 두 상태는 관리 정보이며 반환 스키마 밖의 키로 추가하지 않습니다.

이후 내용은 기존 전달 파일에서 가져온 정본 지침·스키마·블라인드 입력입니다.

# ROOT-022 독립 블라인드 감사 요청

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
  "case_id": "ROOT-022",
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
          "para_id": "ROOT-022-p009-02",
          "header": "[ROOT-022-p009-02] (PDF 9쪽 · 인쇄 8쪽 · §3.1)",
          "quote": "- 종합운전절차서-8에 따라 붕소주입 운전(절차서 6.6∼6.10 단계)을 완료한\n이후 복수기로의 증기 방출을 통한 RCS 냉각 운전(절차서 6.11.1 단계)을\n시작하여야 하나, 붕소주입이 완료되지 않은 11시 11분부터 냉각 운전을\n시작하였으며 붕소주입 운전은 11시 14분에 완료되었다. - 증기덤프밸브를 통한 냉각 운전이 시작되면 원자로운전원은 RCS의 냉각\n률을 계속적으로 확인하여 터빈운전원이 적절한 냉각률을 유지할 수 있도\n록 조정하여야 하나, 당시 원자로운전원은 1) 붕소주입 운전 때문에 RCS\n냉각률을 감시하지 못하였으며, 2) 붕소주입 운전 완료 이후에는 원자로냉\n각재의 과도한 냉각 때문에 발생한 체적제어탱크 수위 감소의 복구조치를\n연이어 수행하게 되어 터빈운전원과 적절한 냉각률 유지를 위한 조정을\n하지 못한 것으로 확인하였다. 또한 원자로운전원은 업무 중복 영향으로\n3) 가압기 냉각 및 감압 운전(절차서 6.11.3 단계)도 적절하게 수행하지 못\n해, 가압기 압력을 주증기관 저압력 안전주입 신호 차단 허용압력(137.9\n㎏/㎠)까지 감소시키지 못한 것을 확인하였다. - 발전팀장은 종합운전절차서-8의 각 단계 이행에 대한 지시와 함께 이행상\n태를 확인·감독해야 하나, 원자로운전원 및 터빈운전원 등에게 냉각 운전\n-\n- 8 -",
          "paragraph_text": "- 종합운전절차서-8에 따라 붕소주입 운전(절차서 6.6∼6.10 단계)을 완료한\n이후 복수기로의 증기 방출을 통한 RCS 냉각 운전(절차서 6.11.1 단계)을\n시작하여야 하나, 붕소주입이 완료되지 않은 11시 11분부터 냉각 운전을\n시작하였으며 붕소주입 운전은 11시 14분에 완료되었다. - 증기덤프밸브를 통한 냉각 운전이 시작되면 원자로운전원은 RCS의 냉각\n률을 계속적으로 확인하여 터빈운전원이 적절한 냉각률을 유지할 수 있도\n록 조정하여야 하나, 당시 원자로운전원은 1) 붕소주입 운전 때문에 RCS\n냉각률을 감시하지 못하였으며, 2) 붕소주입 운전 완료 이후에는 원자로냉\n각재의 과도한 냉각 때문에 발생한 체적제어탱크 수위 감소의 복구조치를\n연이어 수행하게 되어 터빈운전원과 적절한 냉각률 유지를 위한 조정을\n하지 못한 것으로 확인하였다. 또한 원자로운전원은 업무 중복 영향으로\n3) 가압기 냉각 및 감압 운전(절차서 6.11.3 단계)도 적절하게 수행하지 못\n해, 가압기 압력을 주증기관 저압력 안전주입 신호 차단 허용압력(137.9\n㎏/㎠)까지 감소시키지 못한 것을 확인하였다. - 발전팀장은 종합운전절차서-8의 각 단계 이행에 대한 지시와 함께 이행상\n태를 확인·감독해야 하나, 원자로운전원 및 터빈운전원 등에게 냉각 운전\n-\n- 8 -"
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-022-p009-02",
          "header": "[ROOT-022-p009-02] (PDF 9쪽 · 인쇄 8쪽 · §3.1)",
          "quote": "- 종합운전절차서-8에 따라 붕소주입 운전(절차서 6.6∼6.10 단계)을 완료한\n이후 복수기로의 증기 방출을 통한 RCS 냉각 운전(절차서 6.11.1 단계)을\n시작하여야 하나, 붕소주입이 완료되지 않은 11시 11분부터 냉각 운전을\n시작하였으며 붕소주입 운전은 11시 14분에 완료되었다. - 증기덤프밸브를 통한 냉각 운전이 시작되면 원자로운전원은 RCS의 냉각\n률을 계속적으로 확인하여 터빈운전원이 적절한 냉각률을 유지할 수 있도\n록 조정하여야 하나, 당시 원자로운전원은 1) 붕소주입 운전 때문에 RCS\n냉각률을 감시하지 못하였으며, 2) 붕소주입 운전 완료 이후에는 원자로냉\n각재의 과도한 냉각 때문에 발생한 체적제어탱크 수위 감소의 복구조치를\n연이어 수행하게 되어 터빈운전원과 적절한 냉각률 유지를 위한 조정을\n하지 못한 것으로 확인하였다. 또한 원자로운전원은 업무 중복 영향으로\n3) 가압기 냉각 및 감압 운전(절차서 6.11.3 단계)도 적절하게 수행하지 못\n해, 가압기 압력을 주증기관 저압력 안전주입 신호 차단 허용압력(137.9\n㎏/㎠)까지 감소시키지 못한 것을 확인하였다. - 발전팀장은 종합운전절차서-8의 각 단계 이행에 대한 지시와 함께 이행상\n태를 확인·감독해야 하나, 원자로운전원 및 터빈운전원 등에게 냉각 운전\n-\n- 8 -",
          "paragraph_text": "- 종합운전절차서-8에 따라 붕소주입 운전(절차서 6.6∼6.10 단계)을 완료한\n이후 복수기로의 증기 방출을 통한 RCS 냉각 운전(절차서 6.11.1 단계)을\n시작하여야 하나, 붕소주입이 완료되지 않은 11시 11분부터 냉각 운전을\n시작하였으며 붕소주입 운전은 11시 14분에 완료되었다. - 증기덤프밸브를 통한 냉각 운전이 시작되면 원자로운전원은 RCS의 냉각\n률을 계속적으로 확인하여 터빈운전원이 적절한 냉각률을 유지할 수 있도\n록 조정하여야 하나, 당시 원자로운전원은 1) 붕소주입 운전 때문에 RCS\n냉각률을 감시하지 못하였으며, 2) 붕소주입 운전 완료 이후에는 원자로냉\n각재의 과도한 냉각 때문에 발생한 체적제어탱크 수위 감소의 복구조치를\n연이어 수행하게 되어 터빈운전원과 적절한 냉각률 유지를 위한 조정을\n하지 못한 것으로 확인하였다. 또한 원자로운전원은 업무 중복 영향으로\n3) 가압기 냉각 및 감압 운전(절차서 6.11.3 단계)도 적절하게 수행하지 못\n해, 가압기 압력을 주증기관 저압력 안전주입 신호 차단 허용압력(137.9\n㎏/㎠)까지 감소시키지 못한 것을 확인하였다. - 발전팀장은 종합운전절차서-8의 각 단계 이행에 대한 지시와 함께 이행상\n태를 확인·감독해야 하나, 원자로운전원 및 터빈운전원 등에게 냉각 운전\n-\n- 8 -"
        },
        {
          "para_id": "ROOT-022-p010-01",
          "header": "[ROOT-022-p010-01] (PDF 10쪽 · 인쇄 9쪽 · §3.1)",
          "quote": "의 시작을 지시한 이후, 각종 작업 및 출입 승인 등의 행정업무를 우선적\n으로 수행하게 되어 주증기관 압력 등의 주요 운전변수 상태 및 절차서내\n각 단계의 이행상태에 대한 확인·감독이 미흡했던 것으로 확인하였다. ○ 상기와 같은 2차측 주증기관의 과도한 증기방출 및 RCS 압력의 비정상적\n유지로 SG 1차측과 2차측 간의 압력차(116.2㎏/㎠)는 종합운전절차서-8의\n주의사항 4.3.3 1) 제한치(112 ㎏/㎠ 이하)를 초과한 것을 확인하였다. - SG 1차-2차측 간의 압력차(157.3[RCS 압력] - 41.14[SG 압력] =116.2 ㎏/㎠\n☞ 이를 종합하면, RCS의 냉각 중 과도한 증기 방출 때문에 주증기관 저압력\n및 안전주입이 발생하였으며, 과도한 증기 방출 및 안전주입의 발생은 운전\n미숙과 함께 절차서의 단계 미준수 및 이행상태 확인 미흡 등의 인적오류\n영향 때문인 것으로 판단한다. 안전주입 발생 후 비상운전절차서 운전조치 적절성\n초기 대응 및 원자로 상황 진단 비상\n○ 사건전개기록지, 경보목록, 주요운전변수, 당시 운전조와의 면담을 바탕으로\n사건대응에 대해 검토하였다. ○ 해당 운전조는 SG 저압력 신호에 의한 안전주입 발생을 인지한 후 신속히\n비상운전절차를 착수하였다.",
          "paragraph_text": "의 시작을 지시한 이후, 각종 작업 및 출입 승인 등의 행정업무를 우선적\n으로 수행하게 되어 주증기관 압력 등의 주요 운전변수 상태 및 절차서내\n각 단계의 이행상태에 대한 확인·감독이 미흡했던 것으로 확인하였다. ○ 상기와 같은 2차측 주증기관의 과도한 증기방출 및 RCS 압력의 비정상적\n유지로 SG 1차측과 2차측 간의 압력차(116.2㎏/㎠)는 종합운전절차서-8의\n주의사항 4.3.3 1) 제한치(112 ㎏/㎠ 이하)를 초과한 것을 확인하였다. - SG 1차-2차측 간의 압력차(157.3[RCS 압력] - 41.14[SG 압력] =116.2 ㎏/㎠\n☞ 이를 종합하면, RCS의 냉각 중 과도한 증기 방출 때문에 주증기관 저압력\n및 안전주입이 발생하였으며, 과도한 증기 방출 및 안전주입의 발생은 운전\n미숙과 함께 절차서의 단계 미준수 및 이행상태 확인 미흡 등의 인적오류\n영향 때문인 것으로 판단한다. 안전주입 발생 후 비상운전절차서 운전조치 적절성\n초기 대응 및 원자로 상황 진단 비상\n○ 사건전개기록지, 경보목록, 주요운전변수, 당시 운전조와의 면담을 바탕으로\n사건대응에 대해 검토하였다. ○ 해당 운전조는 SG 저압력 신호에 의한 안전주입 발생을 인지한 후 신속히\n비상운전절차를 착수하였다."
        }
      ],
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-022-p010-02",
          "header": "[ROOT-022-p010-02] (PDF 10쪽 · 인쇄 9쪽 · §3.1)",
          "quote": "- 비상운전절차 착수 4분 후 운전조는 안전주입 신호에 따른 계통, 기기들의\n정상작동을 확인하고 발전소 상황을 진단하는 과정에서 가압기 만수위 도\n달을 우려하여 안전주입계통 B 계열의 신호를 Reset하고 고압안전주입펌프\nB를 정지하여 안전주입 유량을 감소(82㎥/hr → 63㎥/hr)시켰다. - 해당 운전조가 고압안전주입계통 B 계열 펌프 정지로 안전주입 유량을 감소\n시킨 것은, 당시 수행 중인 비상운전절차서 비상-0(원자로 정지 및 안전주\n입)에는 기술되어 있지 않은 조치로 운전조 판단에 의해 수행된 조치이다. ○ 이후 계속적인 초기 대응과 원자로 상황을 진단하여 부적절한 안전주입을\n종료하고자 해당 절차서(보조-1.1, 안전주입 종료)로 전환하였으나 절차서 전환\n시 반드시 확인해야 하는 필수안전기능 점검 절차를 수행하지 않은 것을 확\n인하였다.\n3.2.2\n[\n:\n-0]",
          "paragraph_text": "- 비상운전절차 착수 4분 후 운전조는 안전주입 신호에 따른 계통, 기기들의\n정상작동을 확인하고 발전소 상황을 진단하는 과정에서 가압기 만수위 도\n달을 우려하여 안전주입계통 B 계열의 신호를 Reset하고 고압안전주입펌프\nB를 정지하여 안전주입 유량을 감소(82㎥/hr → 63㎥/hr)시켰다. - 해당 운전조가 고압안전주입계통 B 계열 펌프 정지로 안전주입 유량을 감소\n시킨 것은, 당시 수행 중인 비상운전절차서 비상-0(원자로 정지 및 안전주\n입)에는 기술되어 있지 않은 조치로 운전조 판단에 의해 수행된 조치이다. ○ 이후 계속적인 초기 대응과 원자로 상황을 진단하여 부적절한 안전주입을\n종료하고자 해당 절차서(보조-1.1, 안전주입 종료)로 전환하였으나 절차서 전환\n시 반드시 확인해야 하는 필수안전기능 점검 절차를 수행하지 않은 것을 확\n인하였다.\n3.2.2\n[\n:\n-0]"
        },
        {
          "para_id": "ROOT-022-p011-04",
          "header": "[ROOT-022-p011-04] (PDF 11쪽 · 인쇄 10쪽 · §3.1)",
          "quote": "안전주입 종료 절차 전환 직후 PRT 파열판이 파열되어 원자로냉각재가 격\n납건물 내로 유출되었다.\n○ 운전조는 안전주입 종료 절차 진행 중 필수안전기능 확인에 따라 가압기 고\n수위 조치(회복-I.1)로 전환하여 조치한 후 안전주입 종료 절차에 따라 발전소\n안정화 작업을 수행하였다.\n☞ 운전조는 결과적으로 격납건물 내 원자로 냉각재 방출량 최소화 관점에서\n이상사태를 신속히 대처하였다. 그러나 안전주입 발생을 인지한 순간부터 부\n적절한 안전주입임을 직감하여 (1) 임의로 안전주입유량을 감소시키고, (2)\n필수안전기능 확인절차를 누락하고, (3) 정확한 사고 진단을 수행하지 않고\n임의로 운전조의 자의적 판단 하에 기기를 조작한 것은 비상운전절차서에\n반하는 부적절한 행위인 것으로 판단한다.\n-\n- 10 -",
          "paragraph_text": "안전주입 종료 절차 전환 직후 PRT 파열판이 파열되어 원자로냉각재가 격\n납건물 내로 유출되었다.\n○ 운전조는 안전주입 종료 절차 진행 중 필수안전기능 확인에 따라 가압기 고\n수위 조치(회복-I.1)로 전환하여 조치한 후 안전주입 종료 절차에 따라 발전소\n안정화 작업을 수행하였다.\n☞ 운전조는 결과적으로 격납건물 내 원자로 냉각재 방출량 최소화 관점에서\n이상사태를 신속히 대처하였다. 그러나 안전주입 발생을 인지한 순간부터 부\n적절한 안전주입임을 직감하여 (1) 임의로 안전주입유량을 감소시키고, (2)\n필수안전기능 확인절차를 누락하고, (3) 정확한 사고 진단을 수행하지 않고\n임의로 운전조의 자의적 판단 하에 기기를 조작한 것은 비상운전절차서에\n반하는 부적절한 행위인 것으로 판단한다.\n-\n- 10 -"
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
          "para_id": "ROOT-022-p007-01",
          "header": "[ROOT-022-p007-01] (PDF 7쪽 · 인쇄 6쪽 · §3.1)",
          "quote": "이어서 떨어진 후 급수유량에 의해 하향유로를 따라 낙하하여 SG 관판 상\n부에 유입된 것으로 평가하였다.\n○ 이와 같은 이물질 발생원 및 SG 판관 상부 유입경로에 대한 원전운영자의\n평가는 유로 흐름에 근거한 것으로 적절한 것으로 판단된다. 그러나 이러한\n평가를 통해 2011년도 교체 작업 시, SG 내부로 낙하할 가능성이 있는 공구\n에 대한 안전장치 미설치, 작업 후 이물질 잔류 여부 미확인 등 이물질 유입\n방지 절차서를 준수하지 않았던 것이 확인됨에 따라 검사지적사항을 발급하\n여 이물질 유입경로에 존재하는 부품에 대한 건전성 확인, SG ‘B’ 및 ‘C’에\n대한 동일 사례 발생 여부 점검 등을 수행하도록 조치하였다.\n3.2",
          "paragraph_text": "이어서 떨어진 후 급수유량에 의해 하향유로를 따라 낙하하여 SG 관판 상\n부에 유입된 것으로 평가하였다.\n○ 이와 같은 이물질 발생원 및 SG 판관 상부 유입경로에 대한 원전운영자의\n평가는 유로 흐름에 근거한 것으로 적절한 것으로 판단된다. 그러나 이러한\n평가를 통해 2011년도 교체 작업 시, SG 내부로 낙하할 가능성이 있는 공구\n에 대한 안전장치 미설치, 작업 후 이물질 잔류 여부 미확인 등 이물질 유입\n방지 절차서를 준수하지 않았던 것이 확인됨에 따라 검사지적사항을 발급하\n여 이물질 유입경로에 존재하는 부품에 대한 건전성 확인, SG ‘B’ 및 ‘C’에\n대한 동일 사례 발생 여부 점검 등을 수행하도록 조치하였다.\n3.2"
        },
        {
          "para_id": "ROOT-022-p009-02",
          "header": "[ROOT-022-p009-02] (PDF 9쪽 · 인쇄 8쪽 · §3.1)",
          "quote": "- 종합운전절차서-8에 따라 붕소주입 운전(절차서 6.6∼6.10 단계)을 완료한\n이후 복수기로의 증기 방출을 통한 RCS 냉각 운전(절차서 6.11.1 단계)을\n시작하여야 하나, 붕소주입이 완료되지 않은 11시 11분부터 냉각 운전을\n시작하였으며 붕소주입 운전은 11시 14분에 완료되었다. - 증기덤프밸브를 통한 냉각 운전이 시작되면 원자로운전원은 RCS의 냉각\n률을 계속적으로 확인하여 터빈운전원이 적절한 냉각률을 유지할 수 있도\n록 조정하여야 하나, 당시 원자로운전원은 1) 붕소주입 운전 때문에 RCS\n냉각률을 감시하지 못하였으며, 2) 붕소주입 운전 완료 이후에는 원자로냉\n각재의 과도한 냉각 때문에 발생한 체적제어탱크 수위 감소의 복구조치를\n연이어 수행하게 되어 터빈운전원과 적절한 냉각률 유지를 위한 조정을\n하지 못한 것으로 확인하였다. 또한 원자로운전원은 업무 중복 영향으로\n3) 가압기 냉각 및 감압 운전(절차서 6.11.3 단계)도 적절하게 수행하지 못\n해, 가압기 압력을 주증기관 저압력 안전주입 신호 차단 허용압력(137.9\n㎏/㎠)까지 감소시키지 못한 것을 확인하였다. - 발전팀장은 종합운전절차서-8의 각 단계 이행에 대한 지시와 함께 이행상\n태를 확인·감독해야 하나, 원자로운전원 및 터빈운전원 등에게 냉각 운전\n-\n- 8 -",
          "paragraph_text": "- 종합운전절차서-8에 따라 붕소주입 운전(절차서 6.6∼6.10 단계)을 완료한\n이후 복수기로의 증기 방출을 통한 RCS 냉각 운전(절차서 6.11.1 단계)을\n시작하여야 하나, 붕소주입이 완료되지 않은 11시 11분부터 냉각 운전을\n시작하였으며 붕소주입 운전은 11시 14분에 완료되었다. - 증기덤프밸브를 통한 냉각 운전이 시작되면 원자로운전원은 RCS의 냉각\n률을 계속적으로 확인하여 터빈운전원이 적절한 냉각률을 유지할 수 있도\n록 조정하여야 하나, 당시 원자로운전원은 1) 붕소주입 운전 때문에 RCS\n냉각률을 감시하지 못하였으며, 2) 붕소주입 운전 완료 이후에는 원자로냉\n각재의 과도한 냉각 때문에 발생한 체적제어탱크 수위 감소의 복구조치를\n연이어 수행하게 되어 터빈운전원과 적절한 냉각률 유지를 위한 조정을\n하지 못한 것으로 확인하였다. 또한 원자로운전원은 업무 중복 영향으로\n3) 가압기 냉각 및 감압 운전(절차서 6.11.3 단계)도 적절하게 수행하지 못\n해, 가압기 압력을 주증기관 저압력 안전주입 신호 차단 허용압력(137.9\n㎏/㎠)까지 감소시키지 못한 것을 확인하였다. - 발전팀장은 종합운전절차서-8의 각 단계 이행에 대한 지시와 함께 이행상\n태를 확인·감독해야 하나, 원자로운전원 및 터빈운전원 등에게 냉각 운전\n-\n- 8 -"
        },
        {
          "para_id": "ROOT-022-p010-01",
          "header": "[ROOT-022-p010-01] (PDF 10쪽 · 인쇄 9쪽 · §3.1)",
          "quote": "의 시작을 지시한 이후, 각종 작업 및 출입 승인 등의 행정업무를 우선적\n으로 수행하게 되어 주증기관 압력 등의 주요 운전변수 상태 및 절차서내\n각 단계의 이행상태에 대한 확인·감독이 미흡했던 것으로 확인하였다. ○ 상기와 같은 2차측 주증기관의 과도한 증기방출 및 RCS 압력의 비정상적\n유지로 SG 1차측과 2차측 간의 압력차(116.2㎏/㎠)는 종합운전절차서-8의\n주의사항 4.3.3 1) 제한치(112 ㎏/㎠ 이하)를 초과한 것을 확인하였다. - SG 1차-2차측 간의 압력차(157.3[RCS 압력] - 41.14[SG 압력] =116.2 ㎏/㎠\n☞ 이를 종합하면, RCS의 냉각 중 과도한 증기 방출 때문에 주증기관 저압력\n및 안전주입이 발생하였으며, 과도한 증기 방출 및 안전주입의 발생은 운전\n미숙과 함께 절차서의 단계 미준수 및 이행상태 확인 미흡 등의 인적오류\n영향 때문인 것으로 판단한다. 안전주입 발생 후 비상운전절차서 운전조치 적절성\n초기 대응 및 원자로 상황 진단 비상\n○ 사건전개기록지, 경보목록, 주요운전변수, 당시 운전조와의 면담을 바탕으로\n사건대응에 대해 검토하였다. ○ 해당 운전조는 SG 저압력 신호에 의한 안전주입 발생을 인지한 후 신속히\n비상운전절차를 착수하였다.",
          "paragraph_text": "의 시작을 지시한 이후, 각종 작업 및 출입 승인 등의 행정업무를 우선적\n으로 수행하게 되어 주증기관 압력 등의 주요 운전변수 상태 및 절차서내\n각 단계의 이행상태에 대한 확인·감독이 미흡했던 것으로 확인하였다. ○ 상기와 같은 2차측 주증기관의 과도한 증기방출 및 RCS 압력의 비정상적\n유지로 SG 1차측과 2차측 간의 압력차(116.2㎏/㎠)는 종합운전절차서-8의\n주의사항 4.3.3 1) 제한치(112 ㎏/㎠ 이하)를 초과한 것을 확인하였다. - SG 1차-2차측 간의 압력차(157.3[RCS 압력] - 41.14[SG 압력] =116.2 ㎏/㎠\n☞ 이를 종합하면, RCS의 냉각 중 과도한 증기 방출 때문에 주증기관 저압력\n및 안전주입이 발생하였으며, 과도한 증기 방출 및 안전주입의 발생은 운전\n미숙과 함께 절차서의 단계 미준수 및 이행상태 확인 미흡 등의 인적오류\n영향 때문인 것으로 판단한다. 안전주입 발생 후 비상운전절차서 운전조치 적절성\n초기 대응 및 원자로 상황 진단 비상\n○ 사건전개기록지, 경보목록, 주요운전변수, 당시 운전조와의 면담을 바탕으로\n사건대응에 대해 검토하였다. ○ 해당 운전조는 SG 저압력 신호에 의한 안전주입 발생을 인지한 후 신속히\n비상운전절차를 착수하였다."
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
          "para_id": "ROOT-022-p007-01",
          "header": "[ROOT-022-p007-01] (PDF 7쪽 · 인쇄 6쪽 · §3.1)",
          "quote": "이어서 떨어진 후 급수유량에 의해 하향유로를 따라 낙하하여 SG 관판 상\n부에 유입된 것으로 평가하였다.\n○ 이와 같은 이물질 발생원 및 SG 판관 상부 유입경로에 대한 원전운영자의\n평가는 유로 흐름에 근거한 것으로 적절한 것으로 판단된다. 그러나 이러한\n평가를 통해 2011년도 교체 작업 시, SG 내부로 낙하할 가능성이 있는 공구\n에 대한 안전장치 미설치, 작업 후 이물질 잔류 여부 미확인 등 이물질 유입\n방지 절차서를 준수하지 않았던 것이 확인됨에 따라 검사지적사항을 발급하\n여 이물질 유입경로에 존재하는 부품에 대한 건전성 확인, SG ‘B’ 및 ‘C’에\n대한 동일 사례 발생 여부 점검 등을 수행하도록 조치하였다.\n3.2",
          "paragraph_text": "이어서 떨어진 후 급수유량에 의해 하향유로를 따라 낙하하여 SG 관판 상\n부에 유입된 것으로 평가하였다.\n○ 이와 같은 이물질 발생원 및 SG 판관 상부 유입경로에 대한 원전운영자의\n평가는 유로 흐름에 근거한 것으로 적절한 것으로 판단된다. 그러나 이러한\n평가를 통해 2011년도 교체 작업 시, SG 내부로 낙하할 가능성이 있는 공구\n에 대한 안전장치 미설치, 작업 후 이물질 잔류 여부 미확인 등 이물질 유입\n방지 절차서를 준수하지 않았던 것이 확인됨에 따라 검사지적사항을 발급하\n여 이물질 유입경로에 존재하는 부품에 대한 건전성 확인, SG ‘B’ 및 ‘C’에\n대한 동일 사례 발생 여부 점검 등을 수행하도록 조치하였다.\n3.2"
        },
        {
          "para_id": "ROOT-022-p008-04",
          "header": "[ROOT-022-p008-04] (PDF 8쪽 · 인쇄 7쪽 · §3.1)",
          "quote": "냉각 중 점검절차(정기점검-발-1-2, 임계시 또는 가열, 냉각시 점검)에\n따라 측정, 평가된 RCS 냉각률은 약 46 ℃/hr 정도로, 운영기술지침서의\n냉각률 제한치(55.6 ℃/hr 이하)는 초과되지 않았으나, 종합운전절차서-08\n‘주의사항’ 4.3.2의 가) 제시된 냉각률 기준(27.8 ℃/hr 이하)은 초과된 것을\n확인하였다.\n- RCS\n- 7 -",
          "paragraph_text": "냉각 중 점검절차(정기점검-발-1-2, 임계시 또는 가열, 냉각시 점검)에\n따라 측정, 평가된 RCS 냉각률은 약 46 ℃/hr 정도로, 운영기술지침서의\n냉각률 제한치(55.6 ℃/hr 이하)는 초과되지 않았으나, 종합운전절차서-08\n‘주의사항’ 4.3.2의 가) 제시된 냉각률 기준(27.8 ℃/hr 이하)은 초과된 것을\n확인하였다.\n- RCS\n- 7 -"
        },
        {
          "para_id": "ROOT-022-p009-02",
          "header": "[ROOT-022-p009-02] (PDF 9쪽 · 인쇄 8쪽 · §3.1)",
          "quote": "- 종합운전절차서-8에 따라 붕소주입 운전(절차서 6.6∼6.10 단계)을 완료한\n이후 복수기로의 증기 방출을 통한 RCS 냉각 운전(절차서 6.11.1 단계)을\n시작하여야 하나, 붕소주입이 완료되지 않은 11시 11분부터 냉각 운전을\n시작하였으며 붕소주입 운전은 11시 14분에 완료되었다. - 증기덤프밸브를 통한 냉각 운전이 시작되면 원자로운전원은 RCS의 냉각\n률을 계속적으로 확인하여 터빈운전원이 적절한 냉각률을 유지할 수 있도\n록 조정하여야 하나, 당시 원자로운전원은 1) 붕소주입 운전 때문에 RCS\n냉각률을 감시하지 못하였으며, 2) 붕소주입 운전 완료 이후에는 원자로냉\n각재의 과도한 냉각 때문에 발생한 체적제어탱크 수위 감소의 복구조치를\n연이어 수행하게 되어 터빈운전원과 적절한 냉각률 유지를 위한 조정을\n하지 못한 것으로 확인하였다. 또한 원자로운전원은 업무 중복 영향으로\n3) 가압기 냉각 및 감압 운전(절차서 6.11.3 단계)도 적절하게 수행하지 못\n해, 가압기 압력을 주증기관 저압력 안전주입 신호 차단 허용압력(137.9\n㎏/㎠)까지 감소시키지 못한 것을 확인하였다. - 발전팀장은 종합운전절차서-8의 각 단계 이행에 대한 지시와 함께 이행상\n태를 확인·감독해야 하나, 원자로운전원 및 터빈운전원 등에게 냉각 운전\n-\n- 8 -",
          "paragraph_text": "- 종합운전절차서-8에 따라 붕소주입 운전(절차서 6.6∼6.10 단계)을 완료한\n이후 복수기로의 증기 방출을 통한 RCS 냉각 운전(절차서 6.11.1 단계)을\n시작하여야 하나, 붕소주입이 완료되지 않은 11시 11분부터 냉각 운전을\n시작하였으며 붕소주입 운전은 11시 14분에 완료되었다. - 증기덤프밸브를 통한 냉각 운전이 시작되면 원자로운전원은 RCS의 냉각\n률을 계속적으로 확인하여 터빈운전원이 적절한 냉각률을 유지할 수 있도\n록 조정하여야 하나, 당시 원자로운전원은 1) 붕소주입 운전 때문에 RCS\n냉각률을 감시하지 못하였으며, 2) 붕소주입 운전 완료 이후에는 원자로냉\n각재의 과도한 냉각 때문에 발생한 체적제어탱크 수위 감소의 복구조치를\n연이어 수행하게 되어 터빈운전원과 적절한 냉각률 유지를 위한 조정을\n하지 못한 것으로 확인하였다. 또한 원자로운전원은 업무 중복 영향으로\n3) 가압기 냉각 및 감압 운전(절차서 6.11.3 단계)도 적절하게 수행하지 못\n해, 가압기 압력을 주증기관 저압력 안전주입 신호 차단 허용압력(137.9\n㎏/㎠)까지 감소시키지 못한 것을 확인하였다. - 발전팀장은 종합운전절차서-8의 각 단계 이행에 대한 지시와 함께 이행상\n태를 확인·감독해야 하나, 원자로운전원 및 터빈운전원 등에게 냉각 운전\n-\n- 8 -"
        },
        {
          "para_id": "ROOT-022-p010-02",
          "header": "[ROOT-022-p010-02] (PDF 10쪽 · 인쇄 9쪽 · §3.1)",
          "quote": "- 비상운전절차 착수 4분 후 운전조는 안전주입 신호에 따른 계통, 기기들의\n정상작동을 확인하고 발전소 상황을 진단하는 과정에서 가압기 만수위 도\n달을 우려하여 안전주입계통 B 계열의 신호를 Reset하고 고압안전주입펌프\nB를 정지하여 안전주입 유량을 감소(82㎥/hr → 63㎥/hr)시켰다. - 해당 운전조가 고압안전주입계통 B 계열 펌프 정지로 안전주입 유량을 감소\n시킨 것은, 당시 수행 중인 비상운전절차서 비상-0(원자로 정지 및 안전주\n입)에는 기술되어 있지 않은 조치로 운전조 판단에 의해 수행된 조치이다. ○ 이후 계속적인 초기 대응과 원자로 상황을 진단하여 부적절한 안전주입을\n종료하고자 해당 절차서(보조-1.1, 안전주입 종료)로 전환하였으나 절차서 전환\n시 반드시 확인해야 하는 필수안전기능 점검 절차를 수행하지 않은 것을 확\n인하였다.\n3.2.2\n[\n:\n-0]",
          "paragraph_text": "- 비상운전절차 착수 4분 후 운전조는 안전주입 신호에 따른 계통, 기기들의\n정상작동을 확인하고 발전소 상황을 진단하는 과정에서 가압기 만수위 도\n달을 우려하여 안전주입계통 B 계열의 신호를 Reset하고 고압안전주입펌프\nB를 정지하여 안전주입 유량을 감소(82㎥/hr → 63㎥/hr)시켰다. - 해당 운전조가 고압안전주입계통 B 계열 펌프 정지로 안전주입 유량을 감소\n시킨 것은, 당시 수행 중인 비상운전절차서 비상-0(원자로 정지 및 안전주\n입)에는 기술되어 있지 않은 조치로 운전조 판단에 의해 수행된 조치이다. ○ 이후 계속적인 초기 대응과 원자로 상황을 진단하여 부적절한 안전주입을\n종료하고자 해당 절차서(보조-1.1, 안전주입 종료)로 전환하였으나 절차서 전환\n시 반드시 확인해야 하는 필수안전기능 점검 절차를 수행하지 않은 것을 확\n인하였다.\n3.2.2\n[\n:\n-0]"
        },
        {
          "para_id": "ROOT-022-p011-02",
          "header": "[ROOT-022-p011-02] (PDF 11쪽 · 인쇄 10쪽 · §3.1)",
          "quote": "안전주입 종료 및 가압기 고수위 제어 보조 회복\n○ 운전조는 안전주입 종료 절차로 전환한 후 절차에 따라 안전주입, 보조급수,\n격납건물격리 신호 A, B계열을 해제하는 과정에서 A계열 안전주입 및 보조\n급수 신호 해제(B계열 신호 해제는 선조치됨)를 누락하고 격납건물격리 신호\nA, B계열을 해제하였다.\n○ 이후 가압기 수위증가에 대해 안전주입 A 계열 밸브를 차단하는 과정에서\n입/출구 밸브(BH-HV022, BH-HV025)가 동작하지 않는 것을 확인하고 A계열\n안전주입 차단밸브 전단 밸브(BH-HV015)를 차단하면서 모든 안전주입이 종\n료되었다.\n○ 안전주입 종료 약 6분후 운전조는 A계열 안전주입 신호 해제가 완료되지 않\n은 것을 확인하고 신호 해제 후, 입/출구 차단밸브를 작동시켰다.\n[\n:\n-1.1,\n-I.1]",
          "paragraph_text": "안전주입 종료 및 가압기 고수위 제어 보조 회복\n○ 운전조는 안전주입 종료 절차로 전환한 후 절차에 따라 안전주입, 보조급수,\n격납건물격리 신호 A, B계열을 해제하는 과정에서 A계열 안전주입 및 보조\n급수 신호 해제(B계열 신호 해제는 선조치됨)를 누락하고 격납건물격리 신호\nA, B계열을 해제하였다.\n○ 이후 가압기 수위증가에 대해 안전주입 A 계열 밸브를 차단하는 과정에서\n입/출구 밸브(BH-HV022, BH-HV025)가 동작하지 않는 것을 확인하고 A계열\n안전주입 차단밸브 전단 밸브(BH-HV015)를 차단하면서 모든 안전주입이 종\n료되었다.\n○ 안전주입 종료 약 6분후 운전조는 A계열 안전주입 신호 해제가 완료되지 않\n은 것을 확인하고 신호 해제 후, 입/출구 차단밸브를 작동시켰다.\n[\n:\n-1.1,\n-I.1]"
        },
        {
          "para_id": "ROOT-022-p011-04",
          "header": "[ROOT-022-p011-04] (PDF 11쪽 · 인쇄 10쪽 · §3.1)",
          "quote": "안전주입 종료 절차 전환 직후 PRT 파열판이 파열되어 원자로냉각재가 격\n납건물 내로 유출되었다.\n○ 운전조는 안전주입 종료 절차 진행 중 필수안전기능 확인에 따라 가압기 고\n수위 조치(회복-I.1)로 전환하여 조치한 후 안전주입 종료 절차에 따라 발전소\n안정화 작업을 수행하였다.\n☞ 운전조는 결과적으로 격납건물 내 원자로 냉각재 방출량 최소화 관점에서\n이상사태를 신속히 대처하였다. 그러나 안전주입 발생을 인지한 순간부터 부\n적절한 안전주입임을 직감하여 (1) 임의로 안전주입유량을 감소시키고, (2)\n필수안전기능 확인절차를 누락하고, (3) 정확한 사고 진단을 수행하지 않고\n임의로 운전조의 자의적 판단 하에 기기를 조작한 것은 비상운전절차서에\n반하는 부적절한 행위인 것으로 판단한다.\n-\n- 10 -",
          "paragraph_text": "안전주입 종료 절차 전환 직후 PRT 파열판이 파열되어 원자로냉각재가 격\n납건물 내로 유출되었다.\n○ 운전조는 안전주입 종료 절차 진행 중 필수안전기능 확인에 따라 가압기 고\n수위 조치(회복-I.1)로 전환하여 조치한 후 안전주입 종료 절차에 따라 발전소\n안정화 작업을 수행하였다.\n☞ 운전조는 결과적으로 격납건물 내 원자로 냉각재 방출량 최소화 관점에서\n이상사태를 신속히 대처하였다. 그러나 안전주입 발생을 인지한 순간부터 부\n적절한 안전주입임을 직감하여 (1) 임의로 안전주입유량을 감소시키고, (2)\n필수안전기능 확인절차를 누락하고, (3) 정확한 사고 진단을 수행하지 않고\n임의로 운전조의 자의적 판단 하에 기기를 조작한 것은 비상운전절차서에\n반하는 부적절한 행위인 것으로 판단한다.\n-\n- 10 -"
        }
      ],
      "counter_evidence": []
    }
  ]
}
```
