# ROOT-026 감사 전달 안내

이 파일 하나에 정본 감사 프롬프트, 출력 스키마, 해당 사건의 블라인드 입력이 모두 포함되어 있습니다.
ChatGPT 이외의 모델을 사용하는 새 대화에서 이 파일 하나만 전달하세요. 해당 사건을 독립 분석했던 기존 대화는 사용하지 마세요.

결과는 아래 출력 스키마의 JSON 객체 하나로 작성하고 파일명을 **ROOT-026.s5b_audit.json**으로 저장해 주세요.
최상위 필드는 `auditor_mode`, `items` 두 개입니다. `case_id`, `model`, `s5a_deterministic` 또는 `s5b_blind_audit` 감싸기를 추가하지 않습니다.
파일명으로 사건을 식별합니다. `auditor_mode`에는 실제 감사 모델명과 독립 블라인드 감사임을 적습니다.
입력 속성 **38개**를 제공 순서대로 빠짐없이 반환하고 `original_decision`은 입력 `decision`을 그대로 복사합니다.
기존 판정의 유지 여부는 `suggested_decision`과 `route`에 기록하세요. 원저자의 사유는 제공되지 않으므로 그 의도를 추정해 사실처럼 쓰지 않습니다.
부분 응답이나 잘린 JSON을 완성 결과로 제출하지 마세요. 결과를 나눠 작성해야 했다면 같은 사건의 항목을 모두 모아 한 JSON으로 완성해 반환하세요.
감사 결과가 모두 pass여도 전문가 승인·배포 상태는 `approved=false`, `can_ship=false`로 유지됩니다. 이 두 상태는 관리 정보이며 반환 스키마 밖의 키로 추가하지 않습니다.

이후 내용은 기존 전달 파일에서 가져온 정본 지침·스키마·블라인드 입력입니다.

# ROOT-026 독립 블라인드 감사 요청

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
  "case_id": "ROOT-026",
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-026-p006-01",
          "header": "[ROOT-026-p006-01] (PDF 6쪽 · 인쇄 4쪽 · §사건요약)",
          "quote": "초 를 보호기능으로 설계하였다.\n- 이러한 설계변경 오류는 설계자(KEPCO E&C)의 3자 검토 미흡과 설계 및\n원전운영자의 운전경험반영 미흡으로 평가되었다.\n- 또한, 원전운영자의 설계변경서 검토능력 미흡, 프로세스 표준화 관리 및\n조직간 소통 미흡, 유사사례 재발방지를 위한 운전경험반영 미흡(2008년 8\n월 고리1호기 사건 교훈반영 미흡)에 의해 발생한 것으로 평가되었다.\n- 원전운영자는 기존 설계변경의 적절성 확인을 위해 최근 2주기 동안 설계\n변경된 항목(총 60건)에 대한 전수검사를 실시하였으며, 도면표기 오류와 관\n련된 설계변경사항 1건을 확인하였고, 이는 설계자와 원전운영자간 도면검\n토 미흡에 의해 발생한 것으로 평가되었다.\n◦ 현장조사 결과, 사건발생 원인은 설계변경관리 및 운전경험반영 미흡으로, 비\n안전관련기기라 하더라도 과도상태 유발 방지를 위해 발전정지 또는 원자로\n정지 유발 기기(SPV )는 원전운영자가 체계적으로 관리하여야 하나 설계변\n경, 정비품질확보, 원인분석, 운전경험반영 프로그램과 SPV 관리프로그램이\n연계되지 않고 일반 기기와 동일하게 관리되어 발생한 것으로 평가되었다.\n(20%, 0.01 )\n3)",
          "paragraph_text": "초 를 보호기능으로 설계하였다.\n- 이러한 설계변경 오류는 설계자(KEPCO E&C)의 3자 검토 미흡과 설계 및\n원전운영자의 운전경험반영 미흡으로 평가되었다.\n- 또한, 원전운영자의 설계변경서 검토능력 미흡, 프로세스 표준화 관리 및\n조직간 소통 미흡, 유사사례 재발방지를 위한 운전경험반영 미흡(2008년 8\n월 고리1호기 사건 교훈반영 미흡)에 의해 발생한 것으로 평가되었다.\n- 원전운영자는 기존 설계변경의 적절성 확인을 위해 최근 2주기 동안 설계\n변경된 항목(총 60건)에 대한 전수검사를 실시하였으며, 도면표기 오류와 관\n련된 설계변경사항 1건을 확인하였고, 이는 설계자와 원전운영자간 도면검\n토 미흡에 의해 발생한 것으로 평가되었다.\n◦ 현장조사 결과, 사건발생 원인은 설계변경관리 및 운전경험반영 미흡으로, 비\n안전관련기기라 하더라도 과도상태 유발 방지를 위해 발전정지 또는 원자로\n정지 유발 기기(SPV )는 원전운영자가 체계적으로 관리하여야 하나 설계변\n경, 정비품질확보, 원인분석, 운전경험반영 프로그램과 SPV 관리프로그램이\n연계되지 않고 일반 기기와 동일하게 관리되어 발생한 것으로 평가되었다.\n(20%, 0.01 )\n3)"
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-026-p005-02",
          "header": "[ROOT-026-p005-02] (PDF 5쪽 · 인쇄 3쪽 · §사건요약)",
          "quote": "나 사건 발생 원인 원인\n◦ 신울산↔고리N/P #2T/L 송전선로 A상의 순간지락은 비닐이 부착되어 발생\n하였고, 지락에 의한 소내전력계통 교란 발생 시 원자로냉각재펌프(RCP) 보\n호를 위한 상불평형보호계전기가 동작하였기 때문에 원자로가 정지되었다.\n- 송전선로 A상의 지락 발생원인은 한국전력공사(KEPCO) 홈페이지의 송변전\n설비 고장 안내를 확인한 결과, 송전선로 순간지락에 의한 고장이 기재되어\n있으므로 비닐 부착에 의한 것으로 평가된다.\n- 상불평형보호계전기는 순시요소에 의해 동작되었으며, 이는 2010년 10월 보\n호계전기 교체시 설정되었다.\n◦ 사건의 기여원인 및 근본원인은 다음과 같다.\n- RCP의 상불평형보호계전기 동작 관련하여, 산업계 요건(IEEE C37.96-2000)\n과 제작사(GE) 매뉴얼 권고사항에는 순시요소가 없으나, 설계사가 순시요소\n.",
          "paragraph_text": "나 사건 발생 원인 원인\n◦ 신울산↔고리N/P #2T/L 송전선로 A상의 순간지락은 비닐이 부착되어 발생\n하였고, 지락에 의한 소내전력계통 교란 발생 시 원자로냉각재펌프(RCP) 보\n호를 위한 상불평형보호계전기가 동작하였기 때문에 원자로가 정지되었다.\n- 송전선로 A상의 지락 발생원인은 한국전력공사(KEPCO) 홈페이지의 송변전\n설비 고장 안내를 확인한 결과, 송전선로 순간지락에 의한 고장이 기재되어\n있으므로 비닐 부착에 의한 것으로 평가된다.\n- 상불평형보호계전기는 순시요소에 의해 동작되었으며, 이는 2010년 10월 보\n호계전기 교체시 설정되었다.\n◦ 사건의 기여원인 및 근본원인은 다음과 같다.\n- RCP의 상불평형보호계전기 동작 관련하여, 산업계 요건(IEEE C37.96-2000)\n과 제작사(GE) 매뉴얼 권고사항에는 순시요소가 없으나, 설계사가 순시요소\n."
        },
        {
          "para_id": "ROOT-026-p006-01",
          "header": "[ROOT-026-p006-01] (PDF 6쪽 · 인쇄 4쪽 · §사건요약)",
          "quote": "초 를 보호기능으로 설계하였다.\n- 이러한 설계변경 오류는 설계자(KEPCO E&C)의 3자 검토 미흡과 설계 및\n원전운영자의 운전경험반영 미흡으로 평가되었다.\n- 또한, 원전운영자의 설계변경서 검토능력 미흡, 프로세스 표준화 관리 및\n조직간 소통 미흡, 유사사례 재발방지를 위한 운전경험반영 미흡(2008년 8\n월 고리1호기 사건 교훈반영 미흡)에 의해 발생한 것으로 평가되었다.\n- 원전운영자는 기존 설계변경의 적절성 확인을 위해 최근 2주기 동안 설계\n변경된 항목(총 60건)에 대한 전수검사를 실시하였으며, 도면표기 오류와 관\n련된 설계변경사항 1건을 확인하였고, 이는 설계자와 원전운영자간 도면검\n토 미흡에 의해 발생한 것으로 평가되었다.\n◦ 현장조사 결과, 사건발생 원인은 설계변경관리 및 운전경험반영 미흡으로, 비\n안전관련기기라 하더라도 과도상태 유발 방지를 위해 발전정지 또는 원자로\n정지 유발 기기(SPV )는 원전운영자가 체계적으로 관리하여야 하나 설계변\n경, 정비품질확보, 원인분석, 운전경험반영 프로그램과 SPV 관리프로그램이\n연계되지 않고 일반 기기와 동일하게 관리되어 발생한 것으로 평가되었다.\n(20%, 0.01 )\n3)",
          "paragraph_text": "초 를 보호기능으로 설계하였다.\n- 이러한 설계변경 오류는 설계자(KEPCO E&C)의 3자 검토 미흡과 설계 및\n원전운영자의 운전경험반영 미흡으로 평가되었다.\n- 또한, 원전운영자의 설계변경서 검토능력 미흡, 프로세스 표준화 관리 및\n조직간 소통 미흡, 유사사례 재발방지를 위한 운전경험반영 미흡(2008년 8\n월 고리1호기 사건 교훈반영 미흡)에 의해 발생한 것으로 평가되었다.\n- 원전운영자는 기존 설계변경의 적절성 확인을 위해 최근 2주기 동안 설계\n변경된 항목(총 60건)에 대한 전수검사를 실시하였으며, 도면표기 오류와 관\n련된 설계변경사항 1건을 확인하였고, 이는 설계자와 원전운영자간 도면검\n토 미흡에 의해 발생한 것으로 평가되었다.\n◦ 현장조사 결과, 사건발생 원인은 설계변경관리 및 운전경험반영 미흡으로, 비\n안전관련기기라 하더라도 과도상태 유발 방지를 위해 발전정지 또는 원자로\n정지 유발 기기(SPV )는 원전운영자가 체계적으로 관리하여야 하나 설계변\n경, 정비품질확보, 원인분석, 운전경험반영 프로그램과 SPV 관리프로그램이\n연계되지 않고 일반 기기와 동일하게 관리되어 발생한 것으로 평가되었다.\n(20%, 0.01 )\n3)"
        },
        {
          "para_id": "ROOT-026-p006-02",
          "header": "[ROOT-026-p006-02] (PDF 6쪽 · 인쇄 4쪽 · §사건요약)",
          "quote": "다 발전소 계통 과도 및 운전원 조치에 대한 적절성 검토\n◦ 사건전개과정 중 발전기차단기(GCB)가 자동개방되지 않은 것에 대해, 원전운\n영자는 GCB 개방을 위한 역전력계전기(32MB) 설계시 설계사(KEPCO E&C)의\n설정치 과다 설정으로 인해 발생한 것으로 평가하였다.\n- RCP 정지 등에 따른 원자로 정지 시 소내전력은 소외로부터 수전받을 수\n있도록 기존의 GLBS에서 GCB로 설계변경(2010년 10월)하였다. GCB는 소\n외전원 수전 시 발전기 보호를 위해 역전력계전기(32MB)가 개방되어야 하\n나 설계자 계산오류로 동작 설정치가 산업계 요건(IEEE C37.102, 1995년판)\n인 정격용량의 0.5~3% 보다 큰 7%로 설정되었다.\n- 설계변경한 역전력계전기의 실제 동작측정치(13.7MW)는 설계 설정치(80MW)\n의 16.5%로 크게 미치지 못하였다.\n.",
          "paragraph_text": "다 발전소 계통 과도 및 운전원 조치에 대한 적절성 검토\n◦ 사건전개과정 중 발전기차단기(GCB)가 자동개방되지 않은 것에 대해, 원전운\n영자는 GCB 개방을 위한 역전력계전기(32MB) 설계시 설계사(KEPCO E&C)의\n설정치 과다 설정으로 인해 발생한 것으로 평가하였다.\n- RCP 정지 등에 따른 원자로 정지 시 소내전력은 소외로부터 수전받을 수\n있도록 기존의 GLBS에서 GCB로 설계변경(2010년 10월)하였다. GCB는 소\n외전원 수전 시 발전기 보호를 위해 역전력계전기(32MB)가 개방되어야 하\n나 설계자 계산오류로 동작 설정치가 산업계 요건(IEEE C37.102, 1995년판)\n인 정격용량의 0.5~3% 보다 큰 7%로 설정되었다.\n- 설계변경한 역전력계전기의 실제 동작측정치(13.7MW)는 설계 설정치(80MW)\n의 16.5%로 크게 미치지 못하였다.\n."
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-026-p006-01",
          "header": "[ROOT-026-p006-01] (PDF 6쪽 · 인쇄 4쪽 · §사건요약)",
          "quote": "초 를 보호기능으로 설계하였다.\n- 이러한 설계변경 오류는 설계자(KEPCO E&C)의 3자 검토 미흡과 설계 및\n원전운영자의 운전경험반영 미흡으로 평가되었다.\n- 또한, 원전운영자의 설계변경서 검토능력 미흡, 프로세스 표준화 관리 및\n조직간 소통 미흡, 유사사례 재발방지를 위한 운전경험반영 미흡(2008년 8\n월 고리1호기 사건 교훈반영 미흡)에 의해 발생한 것으로 평가되었다.\n- 원전운영자는 기존 설계변경의 적절성 확인을 위해 최근 2주기 동안 설계\n변경된 항목(총 60건)에 대한 전수검사를 실시하였으며, 도면표기 오류와 관\n련된 설계변경사항 1건을 확인하였고, 이는 설계자와 원전운영자간 도면검\n토 미흡에 의해 발생한 것으로 평가되었다.\n◦ 현장조사 결과, 사건발생 원인은 설계변경관리 및 운전경험반영 미흡으로, 비\n안전관련기기라 하더라도 과도상태 유발 방지를 위해 발전정지 또는 원자로\n정지 유발 기기(SPV )는 원전운영자가 체계적으로 관리하여야 하나 설계변\n경, 정비품질확보, 원인분석, 운전경험반영 프로그램과 SPV 관리프로그램이\n연계되지 않고 일반 기기와 동일하게 관리되어 발생한 것으로 평가되었다.\n(20%, 0.01 )\n3)",
          "paragraph_text": "초 를 보호기능으로 설계하였다.\n- 이러한 설계변경 오류는 설계자(KEPCO E&C)의 3자 검토 미흡과 설계 및\n원전운영자의 운전경험반영 미흡으로 평가되었다.\n- 또한, 원전운영자의 설계변경서 검토능력 미흡, 프로세스 표준화 관리 및\n조직간 소통 미흡, 유사사례 재발방지를 위한 운전경험반영 미흡(2008년 8\n월 고리1호기 사건 교훈반영 미흡)에 의해 발생한 것으로 평가되었다.\n- 원전운영자는 기존 설계변경의 적절성 확인을 위해 최근 2주기 동안 설계\n변경된 항목(총 60건)에 대한 전수검사를 실시하였으며, 도면표기 오류와 관\n련된 설계변경사항 1건을 확인하였고, 이는 설계자와 원전운영자간 도면검\n토 미흡에 의해 발생한 것으로 평가되었다.\n◦ 현장조사 결과, 사건발생 원인은 설계변경관리 및 운전경험반영 미흡으로, 비\n안전관련기기라 하더라도 과도상태 유발 방지를 위해 발전정지 또는 원자로\n정지 유발 기기(SPV )는 원전운영자가 체계적으로 관리하여야 하나 설계변\n경, 정비품질확보, 원인분석, 운전경험반영 프로그램과 SPV 관리프로그램이\n연계되지 않고 일반 기기와 동일하게 관리되어 발생한 것으로 평가되었다.\n(20%, 0.01 )\n3)"
        },
        {
          "para_id": "ROOT-026-p009-01",
          "header": "[ROOT-026-p009-01] (PDF 9쪽 · 인쇄 7쪽 · §사건요약)",
          "quote": "는 문제가 없는 것으로 판단하였다.\n바 국내외 유사사례\n◦ 2008년 8월 8일 고리 1호기에서 “송전선로 낙뢰로 인한 소내전력계통 과도발\n상에 따른 원자로정지 및 안전주입 발생” 사건에 발생하였다.\n- 사건 진행 과정 중 원자로냉각재펌프 B의 상불평형보호계전기가 동작하여\n원자로정지가 발생하였으며,\n- 이는 상불평형보호계전기 설치 당시 시지연 시간을 원설계자(GE) 권고값보\n다 낮게 설정하여 발생한 것이다.\n⇒ 금번 사건은 위 사건과 유사한 원인(설계변경에 따른 설정치 문제)으로 발생\n한 사건으로써, 원전운영자의 운전경험반영체계 보완이 필요한 것으로 판단\n한다.\n.",
          "paragraph_text": "는 문제가 없는 것으로 판단하였다.\n바 국내외 유사사례\n◦ 2008년 8월 8일 고리 1호기에서 “송전선로 낙뢰로 인한 소내전력계통 과도발\n상에 따른 원자로정지 및 안전주입 발생” 사건에 발생하였다.\n- 사건 진행 과정 중 원자로냉각재펌프 B의 상불평형보호계전기가 동작하여\n원자로정지가 발생하였으며,\n- 이는 상불평형보호계전기 설치 당시 시지연 시간을 원설계자(GE) 권고값보\n다 낮게 설정하여 발생한 것이다.\n⇒ 금번 사건은 위 사건과 유사한 원인(설계변경에 따른 설정치 문제)으로 발생\n한 사건으로써, 원전운영자의 운전경험반영체계 보완이 필요한 것으로 판단\n한다.\n."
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
          "para_id": "ROOT-026-p006-01",
          "header": "[ROOT-026-p006-01] (PDF 6쪽 · 인쇄 4쪽 · §사건요약)",
          "quote": "초 를 보호기능으로 설계하였다.\n- 이러한 설계변경 오류는 설계자(KEPCO E&C)의 3자 검토 미흡과 설계 및\n원전운영자의 운전경험반영 미흡으로 평가되었다.\n- 또한, 원전운영자의 설계변경서 검토능력 미흡, 프로세스 표준화 관리 및\n조직간 소통 미흡, 유사사례 재발방지를 위한 운전경험반영 미흡(2008년 8\n월 고리1호기 사건 교훈반영 미흡)에 의해 발생한 것으로 평가되었다.\n- 원전운영자는 기존 설계변경의 적절성 확인을 위해 최근 2주기 동안 설계\n변경된 항목(총 60건)에 대한 전수검사를 실시하였으며, 도면표기 오류와 관\n련된 설계변경사항 1건을 확인하였고, 이는 설계자와 원전운영자간 도면검\n토 미흡에 의해 발생한 것으로 평가되었다.\n◦ 현장조사 결과, 사건발생 원인은 설계변경관리 및 운전경험반영 미흡으로, 비\n안전관련기기라 하더라도 과도상태 유발 방지를 위해 발전정지 또는 원자로\n정지 유발 기기(SPV )는 원전운영자가 체계적으로 관리하여야 하나 설계변\n경, 정비품질확보, 원인분석, 운전경험반영 프로그램과 SPV 관리프로그램이\n연계되지 않고 일반 기기와 동일하게 관리되어 발생한 것으로 평가되었다.\n(20%, 0.01 )\n3)",
          "paragraph_text": "초 를 보호기능으로 설계하였다.\n- 이러한 설계변경 오류는 설계자(KEPCO E&C)의 3자 검토 미흡과 설계 및\n원전운영자의 운전경험반영 미흡으로 평가되었다.\n- 또한, 원전운영자의 설계변경서 검토능력 미흡, 프로세스 표준화 관리 및\n조직간 소통 미흡, 유사사례 재발방지를 위한 운전경험반영 미흡(2008년 8\n월 고리1호기 사건 교훈반영 미흡)에 의해 발생한 것으로 평가되었다.\n- 원전운영자는 기존 설계변경의 적절성 확인을 위해 최근 2주기 동안 설계\n변경된 항목(총 60건)에 대한 전수검사를 실시하였으며, 도면표기 오류와 관\n련된 설계변경사항 1건을 확인하였고, 이는 설계자와 원전운영자간 도면검\n토 미흡에 의해 발생한 것으로 평가되었다.\n◦ 현장조사 결과, 사건발생 원인은 설계변경관리 및 운전경험반영 미흡으로, 비\n안전관련기기라 하더라도 과도상태 유발 방지를 위해 발전정지 또는 원자로\n정지 유발 기기(SPV )는 원전운영자가 체계적으로 관리하여야 하나 설계변\n경, 정비품질확보, 원인분석, 운전경험반영 프로그램과 SPV 관리프로그램이\n연계되지 않고 일반 기기와 동일하게 관리되어 발생한 것으로 평가되었다.\n(20%, 0.01 )\n3)"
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
          "para_id": "ROOT-026-p005-02",
          "header": "[ROOT-026-p005-02] (PDF 5쪽 · 인쇄 3쪽 · §사건요약)",
          "quote": "나 사건 발생 원인 원인\n◦ 신울산↔고리N/P #2T/L 송전선로 A상의 순간지락은 비닐이 부착되어 발생\n하였고, 지락에 의한 소내전력계통 교란 발생 시 원자로냉각재펌프(RCP) 보\n호를 위한 상불평형보호계전기가 동작하였기 때문에 원자로가 정지되었다.\n- 송전선로 A상의 지락 발생원인은 한국전력공사(KEPCO) 홈페이지의 송변전\n설비 고장 안내를 확인한 결과, 송전선로 순간지락에 의한 고장이 기재되어\n있으므로 비닐 부착에 의한 것으로 평가된다.\n- 상불평형보호계전기는 순시요소에 의해 동작되었으며, 이는 2010년 10월 보\n호계전기 교체시 설정되었다.\n◦ 사건의 기여원인 및 근본원인은 다음과 같다.\n- RCP의 상불평형보호계전기 동작 관련하여, 산업계 요건(IEEE C37.96-2000)\n과 제작사(GE) 매뉴얼 권고사항에는 순시요소가 없으나, 설계사가 순시요소\n.",
          "paragraph_text": "나 사건 발생 원인 원인\n◦ 신울산↔고리N/P #2T/L 송전선로 A상의 순간지락은 비닐이 부착되어 발생\n하였고, 지락에 의한 소내전력계통 교란 발생 시 원자로냉각재펌프(RCP) 보\n호를 위한 상불평형보호계전기가 동작하였기 때문에 원자로가 정지되었다.\n- 송전선로 A상의 지락 발생원인은 한국전력공사(KEPCO) 홈페이지의 송변전\n설비 고장 안내를 확인한 결과, 송전선로 순간지락에 의한 고장이 기재되어\n있으므로 비닐 부착에 의한 것으로 평가된다.\n- 상불평형보호계전기는 순시요소에 의해 동작되었으며, 이는 2010년 10월 보\n호계전기 교체시 설정되었다.\n◦ 사건의 기여원인 및 근본원인은 다음과 같다.\n- RCP의 상불평형보호계전기 동작 관련하여, 산업계 요건(IEEE C37.96-2000)\n과 제작사(GE) 매뉴얼 권고사항에는 순시요소가 없으나, 설계사가 순시요소\n."
        },
        {
          "para_id": "ROOT-026-p006-01",
          "header": "[ROOT-026-p006-01] (PDF 6쪽 · 인쇄 4쪽 · §사건요약)",
          "quote": "초 를 보호기능으로 설계하였다.\n- 이러한 설계변경 오류는 설계자(KEPCO E&C)의 3자 검토 미흡과 설계 및\n원전운영자의 운전경험반영 미흡으로 평가되었다.\n- 또한, 원전운영자의 설계변경서 검토능력 미흡, 프로세스 표준화 관리 및\n조직간 소통 미흡, 유사사례 재발방지를 위한 운전경험반영 미흡(2008년 8\n월 고리1호기 사건 교훈반영 미흡)에 의해 발생한 것으로 평가되었다.\n- 원전운영자는 기존 설계변경의 적절성 확인을 위해 최근 2주기 동안 설계\n변경된 항목(총 60건)에 대한 전수검사를 실시하였으며, 도면표기 오류와 관\n련된 설계변경사항 1건을 확인하였고, 이는 설계자와 원전운영자간 도면검\n토 미흡에 의해 발생한 것으로 평가되었다.\n◦ 현장조사 결과, 사건발생 원인은 설계변경관리 및 운전경험반영 미흡으로, 비\n안전관련기기라 하더라도 과도상태 유발 방지를 위해 발전정지 또는 원자로\n정지 유발 기기(SPV )는 원전운영자가 체계적으로 관리하여야 하나 설계변\n경, 정비품질확보, 원인분석, 운전경험반영 프로그램과 SPV 관리프로그램이\n연계되지 않고 일반 기기와 동일하게 관리되어 발생한 것으로 평가되었다.\n(20%, 0.01 )\n3)",
          "paragraph_text": "초 를 보호기능으로 설계하였다.\n- 이러한 설계변경 오류는 설계자(KEPCO E&C)의 3자 검토 미흡과 설계 및\n원전운영자의 운전경험반영 미흡으로 평가되었다.\n- 또한, 원전운영자의 설계변경서 검토능력 미흡, 프로세스 표준화 관리 및\n조직간 소통 미흡, 유사사례 재발방지를 위한 운전경험반영 미흡(2008년 8\n월 고리1호기 사건 교훈반영 미흡)에 의해 발생한 것으로 평가되었다.\n- 원전운영자는 기존 설계변경의 적절성 확인을 위해 최근 2주기 동안 설계\n변경된 항목(총 60건)에 대한 전수검사를 실시하였으며, 도면표기 오류와 관\n련된 설계변경사항 1건을 확인하였고, 이는 설계자와 원전운영자간 도면검\n토 미흡에 의해 발생한 것으로 평가되었다.\n◦ 현장조사 결과, 사건발생 원인은 설계변경관리 및 운전경험반영 미흡으로, 비\n안전관련기기라 하더라도 과도상태 유발 방지를 위해 발전정지 또는 원자로\n정지 유발 기기(SPV )는 원전운영자가 체계적으로 관리하여야 하나 설계변\n경, 정비품질확보, 원인분석, 운전경험반영 프로그램과 SPV 관리프로그램이\n연계되지 않고 일반 기기와 동일하게 관리되어 발생한 것으로 평가되었다.\n(20%, 0.01 )\n3)"
        },
        {
          "para_id": "ROOT-026-p006-02",
          "header": "[ROOT-026-p006-02] (PDF 6쪽 · 인쇄 4쪽 · §사건요약)",
          "quote": "다 발전소 계통 과도 및 운전원 조치에 대한 적절성 검토\n◦ 사건전개과정 중 발전기차단기(GCB)가 자동개방되지 않은 것에 대해, 원전운\n영자는 GCB 개방을 위한 역전력계전기(32MB) 설계시 설계사(KEPCO E&C)의\n설정치 과다 설정으로 인해 발생한 것으로 평가하였다.\n- RCP 정지 등에 따른 원자로 정지 시 소내전력은 소외로부터 수전받을 수\n있도록 기존의 GLBS에서 GCB로 설계변경(2010년 10월)하였다. GCB는 소\n외전원 수전 시 발전기 보호를 위해 역전력계전기(32MB)가 개방되어야 하\n나 설계자 계산오류로 동작 설정치가 산업계 요건(IEEE C37.102, 1995년판)\n인 정격용량의 0.5~3% 보다 큰 7%로 설정되었다.\n- 설계변경한 역전력계전기의 실제 동작측정치(13.7MW)는 설계 설정치(80MW)\n의 16.5%로 크게 미치지 못하였다.\n.",
          "paragraph_text": "다 발전소 계통 과도 및 운전원 조치에 대한 적절성 검토\n◦ 사건전개과정 중 발전기차단기(GCB)가 자동개방되지 않은 것에 대해, 원전운\n영자는 GCB 개방을 위한 역전력계전기(32MB) 설계시 설계사(KEPCO E&C)의\n설정치 과다 설정으로 인해 발생한 것으로 평가하였다.\n- RCP 정지 등에 따른 원자로 정지 시 소내전력은 소외로부터 수전받을 수\n있도록 기존의 GLBS에서 GCB로 설계변경(2010년 10월)하였다. GCB는 소\n외전원 수전 시 발전기 보호를 위해 역전력계전기(32MB)가 개방되어야 하\n나 설계자 계산오류로 동작 설정치가 산업계 요건(IEEE C37.102, 1995년판)\n인 정격용량의 0.5~3% 보다 큰 7%로 설정되었다.\n- 설계변경한 역전력계전기의 실제 동작측정치(13.7MW)는 설계 설정치(80MW)\n의 16.5%로 크게 미치지 못하였다.\n."
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-026-p009-02",
          "header": "[ROOT-026-p009-02] (PDF 9쪽 · 인쇄 7쪽 · §사건요약)",
          "quote": "안전성 평가\nSOE 및 경보리스트와 1/2차측 주요운전변수 등을 확인한 결과, 사건 발생 직\n후 발전소 필수 안전기능은 충분히 만족되었다고 판단한다.\n따라서, 금번 사건과 관련하여 발전소 안전기능은 적절하게 유지되었으며, 방\n사성물질의 누설 및 방출도 없었던 것으로 확인되었다. 즉, 사건전개 과도 기간\n동안 발전소는 안전한 상태로 유지되었음을 확인하였다.\n4.\n·",
          "paragraph_text": "안전성 평가\nSOE 및 경보리스트와 1/2차측 주요운전변수 등을 확인한 결과, 사건 발생 직\n후 발전소 필수 안전기능은 충분히 만족되었다고 판단한다.\n따라서, 금번 사건과 관련하여 발전소 안전기능은 적절하게 유지되었으며, 방\n사성물질의 누설 및 방출도 없었던 것으로 확인되었다. 즉, 사건전개 과도 기간\n동안 발전소는 안전한 상태로 유지되었음을 확인하였다.\n4.\n·"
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
