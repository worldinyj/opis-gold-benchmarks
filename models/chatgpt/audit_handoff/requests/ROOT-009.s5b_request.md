# ROOT-009 감사 전달 안내

이 파일 하나에 정본 감사 프롬프트, 출력 스키마, 해당 사건의 블라인드 입력이 모두 포함되어 있습니다.
ChatGPT 이외의 모델을 사용하는 새 대화에서 이 파일 하나만 전달하세요. 해당 사건을 독립 분석했던 기존 대화는 사용하지 마세요.

결과는 아래 출력 스키마의 JSON 객체 하나로 작성하고 파일명을 **ROOT-009.s5b_audit.json**으로 저장해 주세요.
최상위 필드는 `auditor_mode`, `items` 두 개입니다. `case_id`, `model`, `s5a_deterministic` 또는 `s5b_blind_audit` 감싸기를 추가하지 않습니다.
파일명으로 사건을 식별합니다. `auditor_mode`에는 실제 감사 모델명과 독립 블라인드 감사임을 적습니다.
입력 속성 **27개**를 제공 순서대로 빠짐없이 반환하고 `original_decision`은 입력 `decision`을 그대로 복사합니다.
기존 판정의 유지 여부는 `suggested_decision`과 `route`에 기록하세요. 원저자의 사유는 제공되지 않으므로 그 의도를 추정해 사실처럼 쓰지 않습니다.
부분 응답이나 잘린 JSON을 완성 결과로 제출하지 마세요. 결과를 나눠 작성해야 했다면 같은 사건의 항목을 모두 모아 한 JSON으로 완성해 반환하세요.
감사 결과가 모두 pass여도 전문가 승인·배포 상태는 `approved=false`, `can_ship=false`로 유지됩니다. 이 두 상태는 관리 정보이며 반환 스키마 밖의 키로 추가하지 않습니다.

이후 내용은 기존 전달 파일에서 가져온 정본 지침·스키마·블라인드 입력입니다.

# ROOT-009 독립 블라인드 감사 요청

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
  "case_id": "ROOT-009",
  "model": "chatgpt",
  "blind_policy": "original reason and cause_ids intentionally stripped",
  "item_count": 27,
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "inferred",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-009-p018-09",
          "header": "[ROOT-009-p018-09] (PDF 18쪽 · 인쇄 16쪽 · §3.2.3.2)",
          "quote": "○ (‘93.4.22., 고리 4호기 사례)\n- 원전운영자는 ‘93년 11월 종합대책회의 결과 등을 근거로, ‘94년 5월 발전\n소 자체의 차단밸브 개선안을 도출하였으며, 이의 이행과 관련하여 미흡\n하였던 사항은 다음과 같이 파악됨.\n1) 특정 출력범위(70 ~ 90%)에서 운전시간 최소화 : 원자로출력 약 70 ~\n90% 범위에서 유발된 진동에 의해 사건이 발생된 것으로 분석되어 동\n재발방지대책이 도출되었고, 이후 상세분석 결과 원자로출력 80 ~ 85%\n에서 고진동이 유발되는 것으로 파악되었음. 고리3,4호기는 시운전부터\n해당 사건(‘93.4.22.) 이후에도 고진동 출력구간이 아닌 원자로출력\n75%에서 일관되게 원자로특성시험을 수행하였음. 그러나, 이후 본사\n발행공문(WH형 원전 원자로특성시험 출력분포 측정준위 변경적용,\n- 16 -",
          "paragraph_text": "○ (‘93.4.22., 고리 4호기 사례)\n- 원전운영자는 ‘93년 11월 종합대책회의 결과 등을 근거로, ‘94년 5월 발전\n소 자체의 차단밸브 개선안을 도출하였으며, 이의 이행과 관련하여 미흡\n하였던 사항은 다음과 같이 파악됨.\n1) 특정 출력범위(70 ~ 90%)에서 운전시간 최소화 : 원자로출력 약 70 ~\n90% 범위에서 유발된 진동에 의해 사건이 발생된 것으로 분석되어 동\n재발방지대책이 도출되었고, 이후 상세분석 결과 원자로출력 80 ~ 85%\n에서 고진동이 유발되는 것으로 파악되었음. 고리3,4호기는 시운전부터\n해당 사건(‘93.4.22.) 이후에도 고진동 출력구간이 아닌 원자로출력\n75%에서 일관되게 원자로특성시험을 수행하였음. 그러나, 이후 본사\n발행공문(WH형 원전 원자로특성시험 출력분포 측정준위 변경적용,\n- 16 -"
        },
        {
          "para_id": "ROOT-009-p019-01",
          "header": "[ROOT-009-p019-01] (PDF 19쪽 · 인쇄 17쪽 · §3.2.3.2)",
          "quote": "74307-05100515-15, ‘08.1.4.)에 따라 원자로특성시험을 원자로출력 80%\n에서 수행하는 것으로 변경하여 본 사건 전까지 수행하였음.\n2) 지속적인 진동 측정 관리 : ‘09년 ~ ‘12년에 주증기차단밸브 진동을 측\n정한 기록을 제외하고, ‘93년 사건 이후 주증기차단밸브의 주기적인 진\n동측정기록은 확인되지 않음.",
          "paragraph_text": "74307-05100515-15, ‘08.1.4.)에 따라 원자로특성시험을 원자로출력 80%\n에서 수행하는 것으로 변경하여 본 사건 전까지 수행하였음.\n2) 지속적인 진동 측정 관리 : ‘09년 ~ ‘12년에 주증기차단밸브 진동을 측\n정한 기록을 제외하고, ‘93년 사건 이후 주증기차단밸브의 주기적인 진\n동측정기록은 확인되지 않음."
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
          "para_id": "ROOT-009-p019-04",
          "header": "[ROOT-009-p019-04] (PDF 19쪽 · 인쇄 17쪽 · §3.2.3.2)",
          "quote": "☞ KINS 사건조사팀은 원전운영자가 제시한 스템 교체/점검/시험이력에 대한 분석\n과 과거 유사사례에서 도출된 대책의 이행내역을 검토한 결과, 주증기차단밸브\n의 교체/점검/시험과 관련하여, 유사사건에서 도출된 사항을 체계적으로 검토하\n여 절차에 반영하고 조치 이행 및 이의 결과를 다시 운영에 반영하는 활동이\n미흡하였음을 확인하였다. 특히 스템의 교체주기를 3주기로 정하였으나, 지속적\n- 17 -",
          "paragraph_text": "☞ KINS 사건조사팀은 원전운영자가 제시한 스템 교체/점검/시험이력에 대한 분석\n과 과거 유사사례에서 도출된 대책의 이행내역을 검토한 결과, 주증기차단밸브\n의 교체/점검/시험과 관련하여, 유사사건에서 도출된 사항을 체계적으로 검토하\n여 절차에 반영하고 조치 이행 및 이의 결과를 다시 운영에 반영하는 활동이\n미흡하였음을 확인하였다. 특히 스템의 교체주기를 3주기로 정하였으나, 지속적\n- 17 -"
        },
        {
          "para_id": "ROOT-009-p020-01",
          "header": "[ROOT-009-p020-01] (PDF 20쪽 · 인쇄 18쪽 · §3.2.3.2)",
          "quote": "으로 이를 수행 및 관리하지 못한 부분은 본 사건의 발생에 가장 실질적으로\n기여한 원인요소로 판단한다.\n※ 유사사건에 대한 조사 이력 확인 결과, 1994년 고리 4호기 사건의 경우 현재와\n같은 KINS 사건조사가 수행되기 이전으로 조사기록이 없고, 2009년 사건의 경우\nKINS 사건조사는 수행되었으나, 추후 원전운영자가 근본원인분석을 수행한 후 구\n체적인 대책을 마련하는 것으로만 기록되어 있음.\n※ 2010년 이후 발생된 보고대상사건의 경우, 원전운영자는 적용 필요성 검토를 통\n해 발전소별로 이행할 재발방지대책을 선정하고, 선정된 재발방지대책의 이행 실\n적을 체계적으로 전산 관리하고 있음. KINS는 2013년부터 정기검사 과정에서 보\n고대상사건에 대한 원전운영자의 재발방지대책 이행현황을 점검하고 있음.",
          "paragraph_text": "으로 이를 수행 및 관리하지 못한 부분은 본 사건의 발생에 가장 실질적으로\n기여한 원인요소로 판단한다.\n※ 유사사건에 대한 조사 이력 확인 결과, 1994년 고리 4호기 사건의 경우 현재와\n같은 KINS 사건조사가 수행되기 이전으로 조사기록이 없고, 2009년 사건의 경우\nKINS 사건조사는 수행되었으나, 추후 원전운영자가 근본원인분석을 수행한 후 구\n체적인 대책을 마련하는 것으로만 기록되어 있음.\n※ 2010년 이후 발생된 보고대상사건의 경우, 원전운영자는 적용 필요성 검토를 통\n해 발전소별로 이행할 재발방지대책을 선정하고, 선정된 재발방지대책의 이행 실\n적을 체계적으로 전산 관리하고 있음. KINS는 2013년부터 정기검사 과정에서 보\n고대상사건에 대한 원전운영자의 재발방지대책 이행현황을 점검하고 있음."
        },
        {
          "para_id": "ROOT-009-p025-02",
          "header": "[ROOT-009-p025-02] (PDF 25쪽 · 인쇄 23쪽 · §3.4)",
          "quote": "○ 주증기차단밸브 ‘C’ 스템의 손상 원인은 과거 유사사건에서 재발방지를 위해\n도출된 ‘스템의 주기적 교체’ 및 ‘진동유발 출력구간에서 운전 최소화’ 등이\n적절히 이행되지 않았음에 따라, 피로파괴를 유발할 수 있는 원자로출력 구간\n에서 스템이 장기간 사용되어 발생된 것으로 파악되었다.",
          "paragraph_text": "○ 주증기차단밸브 ‘C’ 스템의 손상 원인은 과거 유사사건에서 재발방지를 위해\n도출된 ‘스템의 주기적 교체’ 및 ‘진동유발 출력구간에서 운전 최소화’ 등이\n적절히 이행되지 않았음에 따라, 피로파괴를 유발할 수 있는 원자로출력 구간\n에서 스템이 장기간 사용되어 발생된 것으로 파악되었다."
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
          "para_id": "ROOT-009-p019-04",
          "header": "[ROOT-009-p019-04] (PDF 19쪽 · 인쇄 17쪽 · §3.2.3.2)",
          "quote": "☞ KINS 사건조사팀은 원전운영자가 제시한 스템 교체/점검/시험이력에 대한 분석\n과 과거 유사사례에서 도출된 대책의 이행내역을 검토한 결과, 주증기차단밸브\n의 교체/점검/시험과 관련하여, 유사사건에서 도출된 사항을 체계적으로 검토하\n여 절차에 반영하고 조치 이행 및 이의 결과를 다시 운영에 반영하는 활동이\n미흡하였음을 확인하였다. 특히 스템의 교체주기를 3주기로 정하였으나, 지속적\n- 17 -",
          "paragraph_text": "☞ KINS 사건조사팀은 원전운영자가 제시한 스템 교체/점검/시험이력에 대한 분석\n과 과거 유사사례에서 도출된 대책의 이행내역을 검토한 결과, 주증기차단밸브\n의 교체/점검/시험과 관련하여, 유사사건에서 도출된 사항을 체계적으로 검토하\n여 절차에 반영하고 조치 이행 및 이의 결과를 다시 운영에 반영하는 활동이\n미흡하였음을 확인하였다. 특히 스템의 교체주기를 3주기로 정하였으나, 지속적\n- 17 -"
        },
        {
          "para_id": "ROOT-009-p020-01",
          "header": "[ROOT-009-p020-01] (PDF 20쪽 · 인쇄 18쪽 · §3.2.3.2)",
          "quote": "으로 이를 수행 및 관리하지 못한 부분은 본 사건의 발생에 가장 실질적으로\n기여한 원인요소로 판단한다.\n※ 유사사건에 대한 조사 이력 확인 결과, 1994년 고리 4호기 사건의 경우 현재와\n같은 KINS 사건조사가 수행되기 이전으로 조사기록이 없고, 2009년 사건의 경우\nKINS 사건조사는 수행되었으나, 추후 원전운영자가 근본원인분석을 수행한 후 구\n체적인 대책을 마련하는 것으로만 기록되어 있음.\n※ 2010년 이후 발생된 보고대상사건의 경우, 원전운영자는 적용 필요성 검토를 통\n해 발전소별로 이행할 재발방지대책을 선정하고, 선정된 재발방지대책의 이행 실\n적을 체계적으로 전산 관리하고 있음. KINS는 2013년부터 정기검사 과정에서 보\n고대상사건에 대한 원전운영자의 재발방지대책 이행현황을 점검하고 있음.",
          "paragraph_text": "으로 이를 수행 및 관리하지 못한 부분은 본 사건의 발생에 가장 실질적으로\n기여한 원인요소로 판단한다.\n※ 유사사건에 대한 조사 이력 확인 결과, 1994년 고리 4호기 사건의 경우 현재와\n같은 KINS 사건조사가 수행되기 이전으로 조사기록이 없고, 2009년 사건의 경우\nKINS 사건조사는 수행되었으나, 추후 원전운영자가 근본원인분석을 수행한 후 구\n체적인 대책을 마련하는 것으로만 기록되어 있음.\n※ 2010년 이후 발생된 보고대상사건의 경우, 원전운영자는 적용 필요성 검토를 통\n해 발전소별로 이행할 재발방지대책을 선정하고, 선정된 재발방지대책의 이행 실\n적을 체계적으로 전산 관리하고 있음. KINS는 2013년부터 정기검사 과정에서 보\n고대상사건에 대한 원전운영자의 재발방지대책 이행현황을 점검하고 있음."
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
          "para_id": "ROOT-009-p017-03",
          "header": "[ROOT-009-p017-03] (PDF 17쪽 · 인쇄 15쪽 · §3.2.3.2)",
          "quote": "○ (교체 이력) 주증기차단밸브 ‘C’의 분해점검 및 스템 등 구성품의 교체이력\n확인 결과, 비파괴검사(‘09.11.09.)에서 디스크의 결함이 확인되어 디스크와\n스템이 신품으로 교체되었고, 이 후 추가 교체이력은 없는 것으로 확인됨.\n- 고리 4호기 스템 손상사건(‘93.4.22.) 이후, 설계 변경된 모델로 3차례(‘94년\n4월, ‘04년 2월, ‘09년 11월) 스템을 교체하였고, 최종 교체(‘09.11.)된 스템\n은 본 사건 전까지 약 12년간 계속 사용되었음.",
          "paragraph_text": "○ (교체 이력) 주증기차단밸브 ‘C’의 분해점검 및 스템 등 구성품의 교체이력\n확인 결과, 비파괴검사(‘09.11.09.)에서 디스크의 결함이 확인되어 디스크와\n스템이 신품으로 교체되었고, 이 후 추가 교체이력은 없는 것으로 확인됨.\n- 고리 4호기 스템 손상사건(‘93.4.22.) 이후, 설계 변경된 모델로 3차례(‘94년\n4월, ‘04년 2월, ‘09년 11월) 스템을 교체하였고, 최종 교체(‘09.11.)된 스템\n은 본 사건 전까지 약 12년간 계속 사용되었음."
        },
        {
          "para_id": "ROOT-009-p019-02",
          "header": "[ROOT-009-p019-02] (PDF 19쪽 · 인쇄 17쪽 · §3.2.3.2)",
          "quote": "○ (‘09.1.24., 고리 2호기 사례)\n- 원전운영자는 자체 상세 원인분석을 통해 손상원인분석 최종보고서 등을\n발간(‘09년 8월)한 후, 본사 공문을 통해 피로파괴 방지를 위한 스템 적정\n교체주기 선정 등의 재발방지대책 이행을 요청하였음. 이의 이행 내용을\n검토한 결과, 미흡 또는 추가 개선필요사항이 다음과 같이 확인됨. 1) 피로파괴 방지를 위한 스템의 적정 교체주기 선정 : 주증기차단밸브의\n적정 교체주기를 3주기로 정하여 이를 매 3주기 분해점검 중 수행하는\n것으로 본사 공문에 답신하고, 이후 ‘13년까지는 3주기가 도래한 스템이\n교체되었으나 ‘14년부터는 스템 교체 이력이 없음. 이는 주증기차단밸브\n정비에 사용하는 정비절차서, 유지보수품목 및 직무리스트 등에 스템의\n주기적 교체에 대한 내용이 반영되지 않아 발생된 것으로 파악되었음. 2) 스템 모서리 부위의 내부곡률이 미고려된 취약부위 파악 : ‘93년 4월 발\n생된 고리 4호기 보고대상사건의 재발방지대책 중 하나인 ‘밸브 스템과\n백시트링을 일체형으로 개조설치’의 이행과정에서, 백시트링 하부의 노치\n(모서리 부위)에만 내부곡률이 반영되었음. 이는 당시 일체형으로 변경된\n백시트링의 상부에는 테이퍼링이 적용되었으므로, 고리 2호기 사례의 후\n속조치 검토과정에서도 해당 부위의 내부곡률 반영은 불필요한 것으로\n판단하였음.",
          "paragraph_text": "○ (‘09.1.24., 고리 2호기 사례)\n- 원전운영자는 자체 상세 원인분석을 통해 손상원인분석 최종보고서 등을\n발간(‘09년 8월)한 후, 본사 공문을 통해 피로파괴 방지를 위한 스템 적정\n교체주기 선정 등의 재발방지대책 이행을 요청하였음. 이의 이행 내용을\n검토한 결과, 미흡 또는 추가 개선필요사항이 다음과 같이 확인됨. 1) 피로파괴 방지를 위한 스템의 적정 교체주기 선정 : 주증기차단밸브의\n적정 교체주기를 3주기로 정하여 이를 매 3주기 분해점검 중 수행하는\n것으로 본사 공문에 답신하고, 이후 ‘13년까지는 3주기가 도래한 스템이\n교체되었으나 ‘14년부터는 스템 교체 이력이 없음. 이는 주증기차단밸브\n정비에 사용하는 정비절차서, 유지보수품목 및 직무리스트 등에 스템의\n주기적 교체에 대한 내용이 반영되지 않아 발생된 것으로 파악되었음. 2) 스템 모서리 부위의 내부곡률이 미고려된 취약부위 파악 : ‘93년 4월 발\n생된 고리 4호기 보고대상사건의 재발방지대책 중 하나인 ‘밸브 스템과\n백시트링을 일체형으로 개조설치’의 이행과정에서, 백시트링 하부의 노치\n(모서리 부위)에만 내부곡률이 반영되었음. 이는 당시 일체형으로 변경된\n백시트링의 상부에는 테이퍼링이 적용되었으므로, 고리 2호기 사례의 후\n속조치 검토과정에서도 해당 부위의 내부곡률 반영은 불필요한 것으로\n판단하였음."
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-009-p024-04",
          "header": "[ROOT-009-p024-04] (PDF 24쪽 · 인쇄 22쪽 · §3.4)",
          "quote": "☞ 원전운영자는 금번 사건에 대한 단기조치로 1) 고리3,4호기 주증기차단밸브\n스템 취약부에 대한 설계개선, 2) 스템 제작검사 강화, 3) 고리3,4호기 주증\n기차단밸브 확대점검, 4) 고진동 출력구간 운전 최소화 조치, 5) 주증기차단\n밸브 교체 정비 개선을 완료하였고, 중장기조치로 1) 고리3,4호기 주증기차\n단밸브에 대한 진동자료 확보 및 활용, 2) 과거 재발방지대책(‘00 ~ ‘09년)\n이행현황 점검 및 3) 노형별 주증기차단밸브 진동 측정 계획을 제시하였다.\n이러한 조치는 파악된 원인분석 결과에 근거하여 적절한 것으로 판단한다.\n4. 결론",
          "paragraph_text": "☞ 원전운영자는 금번 사건에 대한 단기조치로 1) 고리3,4호기 주증기차단밸브\n스템 취약부에 대한 설계개선, 2) 스템 제작검사 강화, 3) 고리3,4호기 주증\n기차단밸브 확대점검, 4) 고진동 출력구간 운전 최소화 조치, 5) 주증기차단\n밸브 교체 정비 개선을 완료하였고, 중장기조치로 1) 고리3,4호기 주증기차\n단밸브에 대한 진동자료 확보 및 활용, 2) 과거 재발방지대책(‘00 ~ ‘09년)\n이행현황 점검 및 3) 노형별 주증기차단밸브 진동 측정 계획을 제시하였다.\n이러한 조치는 파악된 원인분석 결과에 근거하여 적절한 것으로 판단한다.\n4. 결론"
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
          "para_id": "ROOT-009-p019-02",
          "header": "[ROOT-009-p019-02] (PDF 19쪽 · 인쇄 17쪽 · §3.2.3.2)",
          "quote": "○ (‘09.1.24., 고리 2호기 사례)\n- 원전운영자는 자체 상세 원인분석을 통해 손상원인분석 최종보고서 등을\n발간(‘09년 8월)한 후, 본사 공문을 통해 피로파괴 방지를 위한 스템 적정\n교체주기 선정 등의 재발방지대책 이행을 요청하였음. 이의 이행 내용을\n검토한 결과, 미흡 또는 추가 개선필요사항이 다음과 같이 확인됨. 1) 피로파괴 방지를 위한 스템의 적정 교체주기 선정 : 주증기차단밸브의\n적정 교체주기를 3주기로 정하여 이를 매 3주기 분해점검 중 수행하는\n것으로 본사 공문에 답신하고, 이후 ‘13년까지는 3주기가 도래한 스템이\n교체되었으나 ‘14년부터는 스템 교체 이력이 없음. 이는 주증기차단밸브\n정비에 사용하는 정비절차서, 유지보수품목 및 직무리스트 등에 스템의\n주기적 교체에 대한 내용이 반영되지 않아 발생된 것으로 파악되었음. 2) 스템 모서리 부위의 내부곡률이 미고려된 취약부위 파악 : ‘93년 4월 발\n생된 고리 4호기 보고대상사건의 재발방지대책 중 하나인 ‘밸브 스템과\n백시트링을 일체형으로 개조설치’의 이행과정에서, 백시트링 하부의 노치\n(모서리 부위)에만 내부곡률이 반영되었음. 이는 당시 일체형으로 변경된\n백시트링의 상부에는 테이퍼링이 적용되었으므로, 고리 2호기 사례의 후\n속조치 검토과정에서도 해당 부위의 내부곡률 반영은 불필요한 것으로\n판단하였음.",
          "paragraph_text": "○ (‘09.1.24., 고리 2호기 사례)\n- 원전운영자는 자체 상세 원인분석을 통해 손상원인분석 최종보고서 등을\n발간(‘09년 8월)한 후, 본사 공문을 통해 피로파괴 방지를 위한 스템 적정\n교체주기 선정 등의 재발방지대책 이행을 요청하였음. 이의 이행 내용을\n검토한 결과, 미흡 또는 추가 개선필요사항이 다음과 같이 확인됨. 1) 피로파괴 방지를 위한 스템의 적정 교체주기 선정 : 주증기차단밸브의\n적정 교체주기를 3주기로 정하여 이를 매 3주기 분해점검 중 수행하는\n것으로 본사 공문에 답신하고, 이후 ‘13년까지는 3주기가 도래한 스템이\n교체되었으나 ‘14년부터는 스템 교체 이력이 없음. 이는 주증기차단밸브\n정비에 사용하는 정비절차서, 유지보수품목 및 직무리스트 등에 스템의\n주기적 교체에 대한 내용이 반영되지 않아 발생된 것으로 파악되었음. 2) 스템 모서리 부위의 내부곡률이 미고려된 취약부위 파악 : ‘93년 4월 발\n생된 고리 4호기 보고대상사건의 재발방지대책 중 하나인 ‘밸브 스템과\n백시트링을 일체형으로 개조설치’의 이행과정에서, 백시트링 하부의 노치\n(모서리 부위)에만 내부곡률이 반영되었음. 이는 당시 일체형으로 변경된\n백시트링의 상부에는 테이퍼링이 적용되었으므로, 고리 2호기 사례의 후\n속조치 검토과정에서도 해당 부위의 내부곡률 반영은 불필요한 것으로\n판단하였음."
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
          "para_id": "ROOT-009-p019-02",
          "header": "[ROOT-009-p019-02] (PDF 19쪽 · 인쇄 17쪽 · §3.2.3.2)",
          "quote": "○ (‘09.1.24., 고리 2호기 사례)\n- 원전운영자는 자체 상세 원인분석을 통해 손상원인분석 최종보고서 등을\n발간(‘09년 8월)한 후, 본사 공문을 통해 피로파괴 방지를 위한 스템 적정\n교체주기 선정 등의 재발방지대책 이행을 요청하였음. 이의 이행 내용을\n검토한 결과, 미흡 또는 추가 개선필요사항이 다음과 같이 확인됨. 1) 피로파괴 방지를 위한 스템의 적정 교체주기 선정 : 주증기차단밸브의\n적정 교체주기를 3주기로 정하여 이를 매 3주기 분해점검 중 수행하는\n것으로 본사 공문에 답신하고, 이후 ‘13년까지는 3주기가 도래한 스템이\n교체되었으나 ‘14년부터는 스템 교체 이력이 없음. 이는 주증기차단밸브\n정비에 사용하는 정비절차서, 유지보수품목 및 직무리스트 등에 스템의\n주기적 교체에 대한 내용이 반영되지 않아 발생된 것으로 파악되었음. 2) 스템 모서리 부위의 내부곡률이 미고려된 취약부위 파악 : ‘93년 4월 발\n생된 고리 4호기 보고대상사건의 재발방지대책 중 하나인 ‘밸브 스템과\n백시트링을 일체형으로 개조설치’의 이행과정에서, 백시트링 하부의 노치\n(모서리 부위)에만 내부곡률이 반영되었음. 이는 당시 일체형으로 변경된\n백시트링의 상부에는 테이퍼링이 적용되었으므로, 고리 2호기 사례의 후\n속조치 검토과정에서도 해당 부위의 내부곡률 반영은 불필요한 것으로\n판단하였음.",
          "paragraph_text": "○ (‘09.1.24., 고리 2호기 사례)\n- 원전운영자는 자체 상세 원인분석을 통해 손상원인분석 최종보고서 등을\n발간(‘09년 8월)한 후, 본사 공문을 통해 피로파괴 방지를 위한 스템 적정\n교체주기 선정 등의 재발방지대책 이행을 요청하였음. 이의 이행 내용을\n검토한 결과, 미흡 또는 추가 개선필요사항이 다음과 같이 확인됨. 1) 피로파괴 방지를 위한 스템의 적정 교체주기 선정 : 주증기차단밸브의\n적정 교체주기를 3주기로 정하여 이를 매 3주기 분해점검 중 수행하는\n것으로 본사 공문에 답신하고, 이후 ‘13년까지는 3주기가 도래한 스템이\n교체되었으나 ‘14년부터는 스템 교체 이력이 없음. 이는 주증기차단밸브\n정비에 사용하는 정비절차서, 유지보수품목 및 직무리스트 등에 스템의\n주기적 교체에 대한 내용이 반영되지 않아 발생된 것으로 파악되었음. 2) 스템 모서리 부위의 내부곡률이 미고려된 취약부위 파악 : ‘93년 4월 발\n생된 고리 4호기 보고대상사건의 재발방지대책 중 하나인 ‘밸브 스템과\n백시트링을 일체형으로 개조설치’의 이행과정에서, 백시트링 하부의 노치\n(모서리 부위)에만 내부곡률이 반영되었음. 이는 당시 일체형으로 변경된\n백시트링의 상부에는 테이퍼링이 적용되었으므로, 고리 2호기 사례의 후\n속조치 검토과정에서도 해당 부위의 내부곡률 반영은 불필요한 것으로\n판단하였음."
        }
      ],
      "counter_evidence": []
    },
    {
      "attribute": "WP4",
      "attribute_name": "절차 준수",
      "attribute_definition": "모든 종사자는 프로세스, 절차 및 작업 지침을 준수한다.",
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
