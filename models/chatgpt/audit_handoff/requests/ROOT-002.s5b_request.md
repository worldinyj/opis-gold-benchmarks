# ROOT-002 감사 전달 안내

이 파일 하나에 정본 감사 프롬프트, 출력 스키마, 해당 사건의 블라인드 입력이 모두 포함되어 있습니다.
ChatGPT 이외의 모델을 사용하는 새 대화에서 이 파일 하나만 전달하세요. 해당 사건을 독립 분석했던 기존 대화는 사용하지 마세요.

결과는 아래 출력 스키마의 JSON 객체 하나로 작성하고 파일명을 **ROOT-002.s5b_audit.json**으로 저장해 주세요.
최상위 필드는 `auditor_mode`, `items` 두 개입니다. `case_id`, `model`, `s5a_deterministic` 또는 `s5b_blind_audit` 감싸기를 추가하지 않습니다.
파일명으로 사건을 식별합니다. `auditor_mode`에는 실제 감사 모델명과 독립 블라인드 감사임을 적습니다.
입력 속성 **27개**를 제공 순서대로 빠짐없이 반환하고 `original_decision`은 입력 `decision`을 그대로 복사합니다.
기존 판정의 유지 여부는 `suggested_decision`과 `route`에 기록하세요. 원저자의 사유는 제공되지 않으므로 그 의도를 추정해 사실처럼 쓰지 않습니다.
부분 응답이나 잘린 JSON을 완성 결과로 제출하지 마세요. 결과를 나눠 작성해야 했다면 같은 사건의 항목을 모두 모아 한 JSON으로 완성해 반환하세요.
감사 결과가 모두 pass여도 전문가 승인·배포 상태는 `approved=false`, `can_ship=false`로 유지됩니다. 이 두 상태는 관리 정보이며 반환 스키마 밖의 키로 추가하지 않습니다.

이후 내용은 기존 전달 파일에서 가져온 정본 지침·스키마·블라인드 입력입니다.

# ROOT-002 독립 블라인드 감사 요청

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
  "case_id": "ROOT-002",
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
          "para_id": "ROOT-002-p013-01",
          "header": "[ROOT-002-p013-01] (PDF 13쪽 · 인쇄 11쪽 · §2)",
          "quote": "- (배출운전을 위한 RE-037 기동) 8회 배출운전 시 RE-037 오결선으로 인해\n입구밸브(V21)가 차단되고 우회밸브(V20)는 개방되었음에도 RE-037 샘플\n펌프 기동 시 우회유로로 유량이 형성되어 샘플펌프 입구측 유량계가 정\n상적으로 지시하였음. 샘플펌프가 기동되고, 입구측 유량계가 정상적으로\n지시됨에 따라 원전운영자는 RE-037가 정상적으로 작동하는 것으로 판단\n함. 또한, 배출운전 시 입구밸브(V21) 및 우회밸브(V20) 상태를 확인하는\n절차가 없어 밸브 개방여부를 인지하지 못함.\n※ 격납건물 기체방사성물질 배출운전 시, 30분 간격으로 RE-039/040값과 RE-037\n값을 기록하는 절차는 있으나, 기록값의 변화량을 근거로 정상동작여부를 검토\n하는 절차는 없음",
          "paragraph_text": "- (배출운전을 위한 RE-037 기동) 8회 배출운전 시 RE-037 오결선으로 인해\n입구밸브(V21)가 차단되고 우회밸브(V20)는 개방되었음에도 RE-037 샘플\n펌프 기동 시 우회유로로 유량이 형성되어 샘플펌프 입구측 유량계가 정\n상적으로 지시하였음. 샘플펌프가 기동되고, 입구측 유량계가 정상적으로\n지시됨에 따라 원전운영자는 RE-037가 정상적으로 작동하는 것으로 판단\n함. 또한, 배출운전 시 입구밸브(V21) 및 우회밸브(V20) 상태를 확인하는\n절차가 없어 밸브 개방여부를 인지하지 못함.\n※ 격납건물 기체방사성물질 배출운전 시, 30분 간격으로 RE-039/040값과 RE-037\n값을 기록하는 절차는 있으나, 기록값의 변화량을 근거로 정상동작여부를 검토\n하는 절차는 없음"
        }
      ],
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
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-002-p010-05",
          "header": "[ROOT-002-p010-05] (PDF 10쪽 · 인쇄 8쪽 · §3.2.2)",
          "quote": "○ 원전운영자는 설계변경작업 주요단계별 적용 절차 및 수행 내역을 검토하\n여, 1) 기술규격서 작성 미흡으로 공급사 도면 미제출, 2) 현장시공 미흡, 3)\n종합성능시험 미수행 등의 미흡사항을 확인하여 제시하였다. (붙임 5)\n- 8 -",
          "paragraph_text": "○ 원전운영자는 설계변경작업 주요단계별 적용 절차 및 수행 내역을 검토하\n여, 1) 기술규격서 작성 미흡으로 공급사 도면 미제출, 2) 현장시공 미흡, 3)\n종합성능시험 미수행 등의 미흡사항을 확인하여 제시하였다. (붙임 5)\n- 8 -"
        },
        {
          "para_id": "ROOT-002-p016-03",
          "header": "[ROOT-002-p016-03] (PDF 16쪽 · 인쇄 14쪽 · §2)",
          "quote": "○ (설계변경 종합성능시험 결과 확인) 설계변경과정에서 RE-037/037A의 부품\n변경사항에 대한 검토미흡으로 종합성능시험이 실시되지 않아, 사건 발생\n전에 밸브 오결선을 파악할 수 없었던 것으로 확인되었다. 이에 따라 원전\n운영자는 RE-037/037A 오결선에 대한 조치사항 및 공급사 도면 확대점검 결\n과에 대한 조치사항 수행 후, 종합성능시험을 수행하여 해당 설비의 건전성\n을 점검하였다. 시험결과, 시정조치 이후 RE-037/037A 설비 내의 개별 기기\n(샘플펌프, 밸브 등)는 종합성능시험 절차서의 판정기준에 따라 적절하게 동\n작하였음을 확인하여 제시하였다.",
          "paragraph_text": "○ (설계변경 종합성능시험 결과 확인) 설계변경과정에서 RE-037/037A의 부품\n변경사항에 대한 검토미흡으로 종합성능시험이 실시되지 않아, 사건 발생\n전에 밸브 오결선을 파악할 수 없었던 것으로 확인되었다. 이에 따라 원전\n운영자는 RE-037/037A 오결선에 대한 조치사항 및 공급사 도면 확대점검 결\n과에 대한 조치사항 수행 후, 종합성능시험을 수행하여 해당 설비의 건전성\n을 점검하였다. 시험결과, 시정조치 이후 RE-037/037A 설비 내의 개별 기기\n(샘플펌프, 밸브 등)는 종합성능시험 절차서의 판정기준에 따라 적절하게 동\n작하였음을 확인하여 제시하였다."
        }
      ],
      "counter_evidence": []
    },
    {
      "attribute": "LA6",
      "attribute_name": "역할, 책임 및 권한",
      "attribute_definition": "리더는 원자력안전을 보장하기 위하여 역할, 책임 및 권한을 명확히 규정한다.",
      "principle": "LA",
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-002-p033-02",
          "header": "[ROOT-002-p033-02] (PDF 33쪽 · 인쇄 31쪽 · §붙임 4)",
          "quote": "| ㆍ최종 시공 후 변경된 기기에 대한 성능상태(개폐상태, 압력시험, 결선점검 SS 종합성능시험 전 수행하여 시공 건전성을 확인하는 aici\n절차가 없음 00000 ㄱ\"-2\n미흡사항 『 설계변경 종합성능시험 수행여부에 대한 판단기준 불분명 드가 때\n@ | ㆍ 점차서에는 MAA SANA SOARS 수행하라고 기술되어 있어 설계변경 종합성능시험 수행여부 판단에 다한 명확한 기준이 제 0\n(0 bo meee\n« 설계변경종합시험 수행주체 불분명\n미흡사항 002 een 시험 주관부서가 MS 되어 있으나, '본문(7.3.6)'에는 HHS 기술되어 있어 시험에 대한 명확한\nTet Broa\n© |. 또한 성능시험 수행 전 시험 viol, 대상, 방법 등 명확한 시험 수행기준 절차가 제공되지 or 설계변경 성능시혐을 기존 정기시험으\n로 혼동할 수 있음",
          "paragraph_text": "| ㆍ최종 시공 후 변경된 기기에 대한 성능상태(개폐상태, 압력시험, 결선점검 SS 종합성능시험 전 수행하여 시공 건전성을 확인하는 aici\n절차가 없음 00000 ㄱ\"-2\n미흡사항 『 설계변경 종합성능시험 수행여부에 대한 판단기준 불분명 드가 때\n@ | ㆍ 점차서에는 MAA SANA SOARS 수행하라고 기술되어 있어 설계변경 종합성능시험 수행여부 판단에 다한 명확한 기준이 제 0\n(0 bo meee\n« 설계변경종합시험 수행주체 불분명\n미흡사항 002 een 시험 주관부서가 MS 되어 있으나, '본문(7.3.6)'에는 HHS 기술되어 있어 시험에 대한 명확한\nTet Broa\n© |. 또한 성능시험 수행 전 시험 viol, 대상, 방법 등 명확한 시험 수행기준 절차가 제공되지 or 설계변경 성능시혐을 기존 정기시험으\n로 혼동할 수 있음"
        }
      ],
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-002-p011-03",
          "header": "[ROOT-002-p011-03] (PDF 11쪽 · 인쇄 9쪽 · §3.2.2)",
          "quote": "변경종합시험 절차서를 작성하고 이에 따른 성능시험이 수행되어야 함.\n원전운영자는 설계변경종합시험 여부를 결정하는 과정에서 설계변경 내용\n이 방사선감시기 Skid 위치 이설(PAB\n) 및 배관 규격 변경(밸브",
          "paragraph_text": "변경종합시험 절차서를 작성하고 이에 따른 성능시험이 수행되어야 함.\n원전운영자는 설계변경종합시험 여부를 결정하는 과정에서 설계변경 내용\n이 방사선감시기 Skid 위치 이설(PAB\n) 및 배관 규격 변경(밸브"
        },
        {
          "para_id": "ROOT-002-p011-04",
          "header": "[ROOT-002-p011-04] (PDF 11쪽 · 인쇄 9쪽 · §3.2.2)",
          "quote": "교체 포함) 등 물리적인 형상의 변경만 있는 것으로 판단하여 별도의 설\n계변경종합시험을 수행하지 않고 주기적으로 수행해온 정주기시험(\n)으로 성능시험을 대체하였음.\n※",
          "paragraph_text": "교체 포함) 등 물리적인 형상의 변경만 있는 것으로 판단하여 별도의 설\n계변경종합시험을 수행하지 않고 주기적으로 수행해온 정주기시험(\n)으로 성능시험을 대체하였음.\n※"
        },
        {
          "para_id": "ROOT-002-p011-05",
          "header": "[ROOT-002-p011-05] (PDF 11쪽 · 인쇄 9쪽 · §3.2.2)",
          "quote": "(소내방사선감시계통 기능시험)에는 RE-037 Skid 설비(펌프, 밸브\n등)의 동작사항에 대한 시험사항은 기술되어 있지 않음.",
          "paragraph_text": "(소내방사선감시계통 기능시험)에는 RE-037 Skid 설비(펌프, 밸브\n등)의 동작사항에 대한 시험사항은 기술되어 있지 않음."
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
          "para_id": "ROOT-002-p011-04",
          "header": "[ROOT-002-p011-04] (PDF 11쪽 · 인쇄 9쪽 · §3.2.2)",
          "quote": "교체 포함) 등 물리적인 형상의 변경만 있는 것으로 판단하여 별도의 설\n계변경종합시험을 수행하지 않고 주기적으로 수행해온 정주기시험(\n)으로 성능시험을 대체하였음.\n※",
          "paragraph_text": "교체 포함) 등 물리적인 형상의 변경만 있는 것으로 판단하여 별도의 설\n계변경종합시험을 수행하지 않고 주기적으로 수행해온 정주기시험(\n)으로 성능시험을 대체하였음.\n※"
        },
        {
          "para_id": "ROOT-002-p011-05",
          "header": "[ROOT-002-p011-05] (PDF 11쪽 · 인쇄 9쪽 · §3.2.2)",
          "quote": "(소내방사선감시계통 기능시험)에는 RE-037 Skid 설비(펌프, 밸브\n등)의 동작사항에 대한 시험사항은 기술되어 있지 않음.",
          "paragraph_text": "(소내방사선감시계통 기능시험)에는 RE-037 Skid 설비(펌프, 밸브\n등)의 동작사항에 대한 시험사항은 기술되어 있지 않음."
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-002-p011-06",
          "header": "[ROOT-002-p011-06] (PDF 11쪽 · 인쇄 9쪽 · §3.2.2)",
          "quote": "※ 배관 규격 변경에 따른 용접부 비파괴 검사(육안점검) 및 누설시험 등은 수행함.\n[RMS 운영적절성 검토]",
          "paragraph_text": "※ 배관 규격 변경에 따른 용접부 비파괴 검사(육안점검) 및 누설시험 등은 수행함.\n[RMS 운영적절성 검토]"
        }
      ]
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
          "para_id": "ROOT-002-p014-01",
          "header": "[ROOT-002-p014-01] (PDF 14쪽 · 인쇄 12쪽 · §2)",
          "quote": "밸브로 교체됨에 따라, 원전운영자는 RE-037A의 도면과 매뉴얼을 추가로\n검토함. 검토결과, 1) RE-037A 공급사 도면에는 밸브 구동전원의 연결단\n자가 5개(OPEN, CLOSE, AC COM, GND, INTERLOCK)로 구성되어 있으\n나, 신규밸브 매뉴얼에는 4개(OPEN, CLOSE, AC COM, GND)만 표기되어\n있었고, 2) 설계도면상의 밸브 구동전원 단자의 연결 번호가 신규밸브의\n연결 번호(OPEN, CLOSE, AC COM, GND)와 불일치한 것으로 확인됨. 이\n로 인해, 사건당시 RE-037A 입구밸브(V24, V25)는 차단된 상태로 유지되\n었음. (붙임 4, 붙임 7)\n<RE-037A 도면 오류 내용>",
          "paragraph_text": "밸브로 교체됨에 따라, 원전운영자는 RE-037A의 도면과 매뉴얼을 추가로\n검토함. 검토결과, 1) RE-037A 공급사 도면에는 밸브 구동전원의 연결단\n자가 5개(OPEN, CLOSE, AC COM, GND, INTERLOCK)로 구성되어 있으\n나, 신규밸브 매뉴얼에는 4개(OPEN, CLOSE, AC COM, GND)만 표기되어\n있었고, 2) 설계도면상의 밸브 구동전원 단자의 연결 번호가 신규밸브의\n연결 번호(OPEN, CLOSE, AC COM, GND)와 불일치한 것으로 확인됨. 이\n로 인해, 사건당시 RE-037A 입구밸브(V24, V25)는 차단된 상태로 유지되\n었음. (붙임 4, 붙임 7)\n<RE-037A 도면 오류 내용>"
        },
        {
          "para_id": "ROOT-002-p030-02",
          "header": "[ROOT-002-p030-02] (PDF 30쪽 · 인쇄 28쪽 · §붙임 4)",
          "quote": "○ 개요\n- 원전운영자는 격납건물 배기감시기(RE-037) 입구밸브 오결선을 확인한 후 관련 점\n검 및 도면 검토를 통해 결선을 정상화한 것으로 제시함에 따라 해당 조치사항에\n대한 적절성을 검토함\n○ 격납건물 배기감시기(RE-037) 입구밸브 결선상태 점검\n- 격납건물 배기감시기(RE-037) 공급사 도면(케이블 결선도면)과 교체된 밸브 도면의\n단자 간 신호가 상이하나, 기존의 케이블 결선도면대로 시공함에 따라 Normal 모\n드에서 Close 신호가 발생됨\n- 단자대에서 밸브 작동신호와 접지간 전압을 측정한 결과, 케이블 결선도면과 실제\n밸브 작동신호가 상이함을 확인\n단자번호\n기능\n예상(정상)전압\n측정 전압\nTB54-2\nOpen\n120Vac\n0Vac\nTB54-1\nClose\n0Vac\n120Vac\n- 오결선 상태 및 재결선 조치\n- 28 -",
          "paragraph_text": "○ 개요\n- 원전운영자는 격납건물 배기감시기(RE-037) 입구밸브 오결선을 확인한 후 관련 점\n검 및 도면 검토를 통해 결선을 정상화한 것으로 제시함에 따라 해당 조치사항에\n대한 적절성을 검토함\n○ 격납건물 배기감시기(RE-037) 입구밸브 결선상태 점검\n- 격납건물 배기감시기(RE-037) 공급사 도면(케이블 결선도면)과 교체된 밸브 도면의\n단자 간 신호가 상이하나, 기존의 케이블 결선도면대로 시공함에 따라 Normal 모\n드에서 Close 신호가 발생됨\n- 단자대에서 밸브 작동신호와 접지간 전압을 측정한 결과, 케이블 결선도면과 실제\n밸브 작동신호가 상이함을 확인\n단자번호\n기능\n예상(정상)전압\n측정 전압\nTB54-2\nOpen\n120Vac\n0Vac\nTB54-1\nClose\n0Vac\n120Vac\n- 오결선 상태 및 재결선 조치\n- 28 -"
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-002-p020-06",
          "header": "[ROOT-002-p020-06] (PDF 20쪽 · 인쇄 18쪽 · §1)",
          "quote": "운전이 시행되었고, 사건조사 결과 배출운전 동안 격납건물 퍼지계통 배\n기감시기(RE-037)로의 입구밸브가 차단되어, 해당 유로에서 배기중인 방사\n성 물질을 감시하지 못함. 다만, 8회 배출운전동안 원전운영자는 운전가능\n한 격납건물 방사선감시기(RE-039/040) 및 1차보조건물 배기유로 방사선감\n시기(RE-017)를 이용하여 격납건물과 1차보조건물 방사성물질 농도를 감시\n하였고, 해당 운전기간 동안 방사선감시기 지시값에 특이사항이 없었음을\n확인함.\n3.5.2\n보고대상사건 발생에 따른 보고경위 확인",
          "paragraph_text": "운전이 시행되었고, 사건조사 결과 배출운전 동안 격납건물 퍼지계통 배\n기감시기(RE-037)로의 입구밸브가 차단되어, 해당 유로에서 배기중인 방사\n성 물질을 감시하지 못함. 다만, 8회 배출운전동안 원전운영자는 운전가능\n한 격납건물 방사선감시기(RE-039/040) 및 1차보조건물 배기유로 방사선감\n시기(RE-017)를 이용하여 격납건물과 1차보조건물 방사성물질 농도를 감시\n하였고, 해당 운전기간 동안 방사선감시기 지시값에 특이사항이 없었음을\n확인함.\n3.5.2\n보고대상사건 발생에 따른 보고경위 확인"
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
          "para_id": "ROOT-002-p011-01",
          "header": "[ROOT-002-p011-01] (PDF 11쪽 · 인쇄 9쪽 · §3.2.2)",
          "quote": "<설계변경 업무 흐름도>\n- (기술규격서 작성 미흡) 설계변경서 검토 및 승인 단계에서 관련 절차에\n따라 기술규격서를 작성함. 설계변경 수행절차 검토결과, 금번 사건의 원\n인으로 확인된 신규 밸브 구매 시 작성된 기술규격서에 공급사의 변경문\n서(케이블 결선 및 연계도면 등) 제출요건이 없어, 공급사에서 관련 도면\n을 제출하지 않은 것으로 분석됨.\n※ 기술규격서 : 구매 대상 기자재에 대한 적용 기술 규제요건, 기술기준 및 표준,\n품질보증 요건, 시험 및 검사요건, 도면 및 서류 제출요건 등 기술적 요건에 관한\n상세 내용을 수록한 문서로 관련 구매 절차(\n)에 따라 작성됨.",
          "paragraph_text": "<설계변경 업무 흐름도>\n- (기술규격서 작성 미흡) 설계변경서 검토 및 승인 단계에서 관련 절차에\n따라 기술규격서를 작성함. 설계변경 수행절차 검토결과, 금번 사건의 원\n인으로 확인된 신규 밸브 구매 시 작성된 기술규격서에 공급사의 변경문\n서(케이블 결선 및 연계도면 등) 제출요건이 없어, 공급사에서 관련 도면\n을 제출하지 않은 것으로 분석됨.\n※ 기술규격서 : 구매 대상 기자재에 대한 적용 기술 규제요건, 기술기준 및 표준,\n품질보증 요건, 시험 및 검사요건, 도면 및 서류 제출요건 등 기술적 요건에 관한\n상세 내용을 수록한 문서로 관련 구매 절차(\n)에 따라 작성됨."
        },
        {
          "para_id": "ROOT-002-p008-06",
          "header": "[ROOT-002-p008-06] (PDF 8쪽 · 인쇄 6쪽 · §3.2.2)",
          "quote": "○ 원전운영자는 현장점검, 설계자료(도면 및 RE-037 매뉴얼), 작업계획서 수행\n기록, RE-037 입구밸브(V21) 동작시험 결과에 근거하여, 해당 설비 최초공급\n시 공급사로부터 제출된 도면에 오류가 있었고, 설계변경과정에서 신규로\n도입되는 입구밸브(V21)의 전원케이블 연결단자번호가 공급사 도면에 반영\n되지 않은 상태로 시공되어 오결선이 발생한 것으로 제시하였다. (붙임 4)\n- (현장확인 및 재결선) `24.12.26. 16:00경 입구밸브(V21) 점검과정에서 공급\n사가 제공한 도면대로 결선이 체결되어 있음에도 입구밸브(V21)가 차단되\n어 있는 것을 확인하였고, 해당 설비 Electrical Box 단자대에서 밸브 작동\n신호(OPEN, CLOSE)에 따른 전압 실측값을 근거로 오결선 상태임을 인지\n하였음. 이후 밸브가 정상적으로 동작되도록 재결선을 수행하였고, 기능시\n험을 통하여 경보 발생 건전성, 연동되어 있는 기기들의 동작 상태를 확인\n하여 RE-037의 운전가능성을 확인하였음.\n- (신규 밸브의 연결단자번호 도면 미반영) 격납건물 배기감시기(RE-037) 시\n료채취시스템을 개선하는 설계변경 작업내역에 RE-037 입구밸브(V21) 교\n체가 포함되었음. 설계변경과정에서 신규로 설치된 밸브(\n원케이블 연결단자번호가 반영된 공급사(\n社)의 전",
          "paragraph_text": "○ 원전운영자는 현장점검, 설계자료(도면 및 RE-037 매뉴얼), 작업계획서 수행\n기록, RE-037 입구밸브(V21) 동작시험 결과에 근거하여, 해당 설비 최초공급\n시 공급사로부터 제출된 도면에 오류가 있었고, 설계변경과정에서 신규로\n도입되는 입구밸브(V21)의 전원케이블 연결단자번호가 공급사 도면에 반영\n되지 않은 상태로 시공되어 오결선이 발생한 것으로 제시하였다. (붙임 4)\n- (현장확인 및 재결선) `24.12.26. 16:00경 입구밸브(V21) 점검과정에서 공급\n사가 제공한 도면대로 결선이 체결되어 있음에도 입구밸브(V21)가 차단되\n어 있는 것을 확인하였고, 해당 설비 Electrical Box 단자대에서 밸브 작동\n신호(OPEN, CLOSE)에 따른 전압 실측값을 근거로 오결선 상태임을 인지\n하였음. 이후 밸브가 정상적으로 동작되도록 재결선을 수행하였고, 기능시\n험을 통하여 경보 발생 건전성, 연동되어 있는 기기들의 동작 상태를 확인\n하여 RE-037의 운전가능성을 확인하였음.\n- (신규 밸브의 연결단자번호 도면 미반영) 격납건물 배기감시기(RE-037) 시\n료채취시스템을 개선하는 설계변경 작업내역에 RE-037 입구밸브(V21) 교\n체가 포함되었음. 설계변경과정에서 신규로 설치된 밸브(\n원케이블 연결단자번호가 반영된 공급사(\n社)의 전"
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
          "para_id": "ROOT-002-p011-02",
          "header": "[ROOT-002-p011-02] (PDF 11쪽 · 인쇄 9쪽 · §3.2.2)",
          "quote": "- (설계변경 종합성능시험 미수행) 설계변경 프로세스에 따라 설계변경작업\n완료 후에는\n(설계변경 시공 및 준공관리)에 의해 설계",
          "paragraph_text": "- (설계변경 종합성능시험 미수행) 설계변경 프로세스에 따라 설계변경작업\n완료 후에는\n(설계변경 시공 및 준공관리)에 의해 설계"
        },
        {
          "para_id": "ROOT-002-p011-03",
          "header": "[ROOT-002-p011-03] (PDF 11쪽 · 인쇄 9쪽 · §3.2.2)",
          "quote": "변경종합시험 절차서를 작성하고 이에 따른 성능시험이 수행되어야 함.\n원전운영자는 설계변경종합시험 여부를 결정하는 과정에서 설계변경 내용\n이 방사선감시기 Skid 위치 이설(PAB\n) 및 배관 규격 변경(밸브",
          "paragraph_text": "변경종합시험 절차서를 작성하고 이에 따른 성능시험이 수행되어야 함.\n원전운영자는 설계변경종합시험 여부를 결정하는 과정에서 설계변경 내용\n이 방사선감시기 Skid 위치 이설(PAB\n) 및 배관 규격 변경(밸브"
        },
        {
          "para_id": "ROOT-002-p011-04",
          "header": "[ROOT-002-p011-04] (PDF 11쪽 · 인쇄 9쪽 · §3.2.2)",
          "quote": "교체 포함) 등 물리적인 형상의 변경만 있는 것으로 판단하여 별도의 설\n계변경종합시험을 수행하지 않고 주기적으로 수행해온 정주기시험(\n)으로 성능시험을 대체하였음.\n※",
          "paragraph_text": "교체 포함) 등 물리적인 형상의 변경만 있는 것으로 판단하여 별도의 설\n계변경종합시험을 수행하지 않고 주기적으로 수행해온 정주기시험(\n)으로 성능시험을 대체하였음.\n※"
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-002-p011-06",
          "header": "[ROOT-002-p011-06] (PDF 11쪽 · 인쇄 9쪽 · §3.2.2)",
          "quote": "※ 배관 규격 변경에 따른 용접부 비파괴 검사(육안점검) 및 누설시험 등은 수행함.\n[RMS 운영적절성 검토]",
          "paragraph_text": "※ 배관 규격 변경에 따른 용접부 비파괴 검사(육안점검) 및 누설시험 등은 수행함.\n[RMS 운영적절성 검토]"
        }
      ]
    }
  ]
}
```
