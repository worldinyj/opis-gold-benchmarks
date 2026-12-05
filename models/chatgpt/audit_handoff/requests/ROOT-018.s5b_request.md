# ROOT-018 감사 전달 안내

이 파일 하나에 정본 감사 프롬프트, 출력 스키마, 해당 사건의 블라인드 입력이 모두 포함되어 있습니다.
ChatGPT 이외의 모델을 사용하는 새 대화에서 이 파일 하나만 전달하세요. 해당 사건을 독립 분석했던 기존 대화는 사용하지 마세요.

결과는 아래 출력 스키마의 JSON 객체 하나로 작성하고 파일명을 **ROOT-018.s5b_audit.json**으로 저장해 주세요.
최상위 필드는 `auditor_mode`, `items` 두 개입니다. `case_id`, `model`, `s5a_deterministic` 또는 `s5b_blind_audit` 감싸기를 추가하지 않습니다.
파일명으로 사건을 식별합니다. `auditor_mode`에는 실제 감사 모델명과 독립 블라인드 감사임을 적습니다.
입력 속성 **40개**를 제공 순서대로 빠짐없이 반환하고 `original_decision`은 입력 `decision`을 그대로 복사합니다.
기존 판정의 유지 여부는 `suggested_decision`과 `route`에 기록하세요. 원저자의 사유는 제공되지 않으므로 그 의도를 추정해 사실처럼 쓰지 않습니다.
부분 응답이나 잘린 JSON을 완성 결과로 제출하지 마세요. 결과를 나눠 작성해야 했다면 같은 사건의 항목을 모두 모아 한 JSON으로 완성해 반환하세요.
감사 결과가 모두 pass여도 전문가 승인·배포 상태는 `approved=false`, `can_ship=false`로 유지됩니다. 이 두 상태는 관리 정보이며 반환 스키마 밖의 키로 추가하지 않습니다.

이후 내용은 기존 전달 파일에서 가져온 정본 지침·스키마·블라인드 입력입니다.

# ROOT-018 독립 블라인드 감사 요청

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
  "case_id": "ROOT-018",
  "model": "chatgpt",
  "blind_policy": "original reason and cause_ids intentionally stripped",
  "item_count": 40,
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-018-p009-05",
          "header": "[ROOT-018-p009-05] (PDF 9쪽 · 인쇄 없음 · §표지)",
          "quote": "세관누설이 있음을 확인하였음에도 시료 분석결과에 따른\n누설률 계산이 수행되지 않았다\n- 방사선\n소내방사선감시계통 비정상시 조치\n절차서에 따라\n경고 또",
          "paragraph_text": "세관누설이 있음을 확인하였음에도 시료 분석결과에 따른\n누설률 계산이 수행되지 않았다\n- 방사선\n소내방사선감시계통 비정상시 조치\n절차서에 따라\n경고 또"
        },
        {
          "para_id": "ROOT-018-p009-06",
          "header": "[ROOT-018-p009-06] (PDF 9쪽 · 인쇄 없음 · §표지)",
          "quote": "는 경보 발생시 방사선안전팀은 발전팀에게 이를 통보하고 발전팀은 비정상절차\n서(비정상-3431C/D)에 따라 누설률 계산을 수행토록 되어 있으나 금번 사건에서\n는 경보가 발생되지 않아 이를 수행하지 않았다\n또한 원전운영자는 복수기 공기추출계통\n이외에\n누설 감지 관련\n와\n취출수 계통\n지시치에 변화가 없음에 따라 이미 확인된",
          "paragraph_text": "는 경보 발생시 방사선안전팀은 발전팀에게 이를 통보하고 발전팀은 비정상절차\n서(비정상-3431C/D)에 따라 누설률 계산을 수행토록 되어 있으나 금번 사건에서\n는 경보가 발생되지 않아 이를 수행하지 않았다\n또한 원전운영자는 복수기 공기추출계통\n이외에\n누설 감지 관련\n와\n취출수 계통\n지시치에 변화가 없음에 따라 이미 확인된"
        },
        {
          "para_id": "ROOT-018-p009-07",
          "header": "[ROOT-018-p009-07] (PDF 9쪽 · 인쇄 없음 · §표지)",
          "quote": "누설징후를 재차 확인하고자 시료채집 분석을 추가로 실시하였는데 이로 인해 비\n정상절차서 비정상\n*\n진입에 약\n시간 가량이 소요되었다",
          "paragraph_text": "누설징후를 재차 확인하고자 시료채집 분석을 추가로 실시하였는데 이로 인해 비\n정상절차서 비정상\n*\n진입에 약\n시간 가량이 소요되었다"
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-018-p009-14",
          "header": "[ROOT-018-p009-14] (PDF 9쪽 · 인쇄 없음 · §표지)",
          "quote": "복수기 공기추출계통의 시료채취 분석결과에 근거한 평가방법을 적용하였다\n* 절차서 상 누설률 확인방법은 상기 방법 이외에 (1) SG 누설감시기(N16) 지시치 이용,\n(2) 정기-3431B(원자로냉각재 누설점검) 절차에 따른 누설률 계산 등이 있으나 당시 이\n들 방법은 정상운전 상태에서 변화가 없어 이용 불가능하였음.",
          "paragraph_text": "복수기 공기추출계통의 시료채취 분석결과에 근거한 평가방법을 적용하였다\n* 절차서 상 누설률 확인방법은 상기 방법 이외에 (1) SG 누설감시기(N16) 지시치 이용,\n(2) 정기-3431B(원자로냉각재 누설점검) 절차에 따른 누설률 계산 등이 있으나 당시 이\n들 방법은 정상운전 상태에서 변화가 없어 이용 불가능하였음."
        }
      ]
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
          "para_id": "ROOT-018-p009-03",
          "header": "[ROOT-018-p009-03] (PDF 9쪽 · 인쇄 없음 · §표지)",
          "quote": "정상절차서 진입조건 에 해당하는 사항이었다\n비정상\n단계",
          "paragraph_text": "정상절차서 진입조건 에 해당하는 사항이었다\n비정상\n단계"
        },
        {
          "para_id": "ROOT-018-p009-05",
          "header": "[ROOT-018-p009-05] (PDF 9쪽 · 인쇄 없음 · §표지)",
          "quote": "세관누설이 있음을 확인하였음에도 시료 분석결과에 따른\n누설률 계산이 수행되지 않았다\n- 방사선\n소내방사선감시계통 비정상시 조치\n절차서에 따라\n경고 또",
          "paragraph_text": "세관누설이 있음을 확인하였음에도 시료 분석결과에 따른\n누설률 계산이 수행되지 않았다\n- 방사선\n소내방사선감시계통 비정상시 조치\n절차서에 따라\n경고 또"
        },
        {
          "para_id": "ROOT-018-p009-06",
          "header": "[ROOT-018-p009-06] (PDF 9쪽 · 인쇄 없음 · §표지)",
          "quote": "는 경보 발생시 방사선안전팀은 발전팀에게 이를 통보하고 발전팀은 비정상절차\n서(비정상-3431C/D)에 따라 누설률 계산을 수행토록 되어 있으나 금번 사건에서\n는 경보가 발생되지 않아 이를 수행하지 않았다\n또한 원전운영자는 복수기 공기추출계통\n이외에\n누설 감지 관련\n와\n취출수 계통\n지시치에 변화가 없음에 따라 이미 확인된",
          "paragraph_text": "는 경보 발생시 방사선안전팀은 발전팀에게 이를 통보하고 발전팀은 비정상절차\n서(비정상-3431C/D)에 따라 누설률 계산을 수행토록 되어 있으나 금번 사건에서\n는 경보가 발생되지 않아 이를 수행하지 않았다\n또한 원전운영자는 복수기 공기추출계통\n이외에\n누설 감지 관련\n와\n취출수 계통\n지시치에 변화가 없음에 따라 이미 확인된"
        },
        {
          "para_id": "ROOT-018-p009-09",
          "header": "[ROOT-018-p009-09] (PDF 9쪽 · 인쇄 없음 · §표지)",
          "quote": "** 누설 징후 최초 확인(방사선안전팀, 14:19분) ~ 발전팀에 누설징후 통보(17:20분)",
          "paragraph_text": "** 누설 징후 최초 확인(방사선안전팀, 14:19분) ~ 발전팀에 누설징후 통보(17:20분)"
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
          "para_id": "ROOT-018-p013-03",
          "header": "[ROOT-018-p013-03] (PDF 13쪽 · 인쇄 없음 · §표지)",
          "quote": "채널의 계수율이 초기계수율을 붕괴보정하여 계산한\n기준계수율보다 낮아지게 됨에 따라\n채널의 오차판정기준\n월 함에 의해\n을 맞추도\n조정절차를 추가하여 교정절차서\n록 임의로 광전자증배관 인가전압\n를 개정\n해 오던 중\n감시기의 미감지가 발생한 것을 확인하였다",
          "paragraph_text": "채널의 계수율이 초기계수율을 붕괴보정하여 계산한\n기준계수율보다 낮아지게 됨에 따라\n채널의 오차판정기준\n월 함에 의해\n을 맞추도\n조정절차를 추가하여 교정절차서\n록 임의로 광전자증배관 인가전압\n를 개정\n해 오던 중\n감시기의 미감지가 발생한 것을 확인하였다"
        },
        {
          "para_id": "ROOT-018-p013-05",
          "header": "[ROOT-018-p013-05] (PDF 13쪽 · 인쇄 없음 · §표지)",
          "quote": "한빛2발 교정절차\nCo-60 중준위 선원으로 기준값 대비 오차\n±15% 확인\nCo-60 저·중·고 선원을 이용하여 평균값 대비\n±20% 만족 시 MSL Channel 교정 종료\n오차 판정기준(±20%) 불만족 시 H.V 조정\n(Co-60 Photo Peak 0.42 MeV 위치) 후 1번\n절차 재수행\n초기교정계수율로 기준계수율 산출\nCm-244/C-13 오차 판정기준(±20%) 만족 시\nN-16 Channel 교정 종료\n오차 판정기준(±20%) 불만족 시 광전자증배\n관 H.V 조정 후 4-1 절차 재수행",
          "paragraph_text": "한빛2발 교정절차\nCo-60 중준위 선원으로 기준값 대비 오차\n±15% 확인\nCo-60 저·중·고 선원을 이용하여 평균값 대비\n±20% 만족 시 MSL Channel 교정 종료\n오차 판정기준(±20%) 불만족 시 H.V 조정\n(Co-60 Photo Peak 0.42 MeV 위치) 후 1번\n절차 재수행\n초기교정계수율로 기준계수율 산출\nCm-244/C-13 오차 판정기준(±20%) 만족 시\nN-16 Channel 교정 종료\n오차 판정기준(±20%) 불만족 시 광전자증배\n관 H.V 조정 후 4-1 절차 재수행"
        },
        {
          "para_id": "ROOT-018-p013-07",
          "header": "[ROOT-018-p013-07] (PDF 13쪽 · 인쇄 없음 · §표지)",
          "quote": "좌동\n전주기 교정계수율\n로 기준계수율 산출\n좌동\nN-16\n채널\n없음\n발이 보유한\n선원 공급사",
          "paragraph_text": "좌동\n전주기 교정계수율\n로 기준계수율 산출\n좌동\nN-16\n채널\n없음\n발이 보유한\n선원 공급사"
        },
        {
          "para_id": "ROOT-018-p014-01",
          "header": "[ROOT-018-p014-01] (PDF 14쪽 · 인쇄 없음 · §표지)",
          "quote": "감시기의 감시영역이 당초 측정하고자 하는 영역\n에서 크게 벗",
          "paragraph_text": "감시기의 감시영역이 당초 측정하고자 하는 영역\n에서 크게 벗"
        },
        {
          "para_id": "ROOT-018-p014-02",
          "header": "[ROOT-018-p014-02] (PDF 14쪽 · 인쇄 없음 · §표지)",
          "quote": "어나 있어 금번 미감지의 원인이 되었음을 확인하였다\nSG\nN-16\n누설감시기",
          "paragraph_text": "어나 있어 금번 미감지의 원인이 되었음을 확인하였다\nSG\nN-16\n누설감시기"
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-018-p018-02",
          "header": "[ROOT-018-p018-02] (PDF 18쪽 · 인쇄 없음 · §표지)",
          "quote": "시점까지 각 시간 간격에서 측정된 누설률의 평균치를 사용하는 방법으로 원자\n로냉각재 누설량을 평가하였다\n사건조사팀은 이러한 계산방법이 과도상태 하에서 비보수적이므로 주어진 시간\n간격에서의 최대 누설률을 적용하는 보수적인 재평가를 요구하였고 이에 따른\n방법으로 소외배출 정지시점과 누설률 최종평가시점까지의 누설량을 계산한 결\n과는 다음과 같다\n소외배출 정지시점\n금\n까지\n누설량\n193.2 L\n누설률 최종 평가시점\n금\n까지\n누설량\n201.8 L",
          "paragraph_text": "시점까지 각 시간 간격에서 측정된 누설률의 평균치를 사용하는 방법으로 원자\n로냉각재 누설량을 평가하였다\n사건조사팀은 이러한 계산방법이 과도상태 하에서 비보수적이므로 주어진 시간\n간격에서의 최대 누설률을 적용하는 보수적인 재평가를 요구하였고 이에 따른\n방법으로 소외배출 정지시점과 누설률 최종평가시점까지의 누설량을 계산한 결\n과는 다음과 같다\n소외배출 정지시점\n금\n까지\n누설량\n193.2 L\n누설률 최종 평가시점\n금\n까지\n누설량\n201.8 L"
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
          "para_id": "ROOT-018-p018-03",
          "header": "[ROOT-018-p018-03] (PDF 18쪽 · 인쇄 없음 · §표지)",
          "quote": "누설로 인한 소외 방사선 영향 평가\n원전운영자는 이번 사건에서 기체방사성물질이 소외로 배출된 경로를 복수기 공\n기추출기 배기구로 판단하고 해당 배기구에 대해서만 배출량평가를 수행하였다\n그러나 현장조사팀 확인 결과 복수기 공기추출기 배기구 외에 터빈 증기밀봉계\n통 배기구도 기체방사성물질의 소외 배출 경로임을 확인하였다\n또한 복수기 공기추출기 배기구로의 배출량 평가에서 입자 방사성옥소는 운영절\n차서 주기",
          "paragraph_text": "누설로 인한 소외 방사선 영향 평가\n원전운영자는 이번 사건에서 기체방사성물질이 소외로 배출된 경로를 복수기 공\n기추출기 배기구로 판단하고 해당 배기구에 대해서만 배출량평가를 수행하였다\n그러나 현장조사팀 확인 결과 복수기 공기추출기 배기구 외에 터빈 증기밀봉계\n통 배기구도 기체방사성물질의 소외 배출 경로임을 확인하였다\n또한 복수기 공기추출기 배기구로의 배출량 평가에서 입자 방사성옥소는 운영절\n차서 주기"
        },
        {
          "para_id": "ROOT-018-p018-05",
          "header": "[ROOT-018-p018-05] (PDF 18쪽 · 인쇄 없음 · §표지)",
          "quote": "던 입자필터와 방사성옥소필터를 채취하여 분석하여 평가하였고 불활성기체에\n대해서도 별도의 시료를 채취 분석하여 평가하였으나 삼중수소는 시료채취 분석\n을 수행하지 않아 해당 결과가 배출량에 평가에 반영되지 않았음을 확인하였다\n터빈 증기밀봉 배기구로의 배출량과 관련하여 입자 방사성옥소에 대해서는 상기\n절차서에 따라 일상 감시하고 있던 입자필터와 방사성옥소필터를 채취하여 분석\n하였으나 불활성기체와 삼중수소에 대해서는 해당 배기구 감시기\n의 지시",
          "paragraph_text": "던 입자필터와 방사성옥소필터를 채취하여 분석하여 평가하였고 불활성기체에\n대해서도 별도의 시료를 채취 분석하여 평가하였으나 삼중수소는 시료채취 분석\n을 수행하지 않아 해당 결과가 배출량에 평가에 반영되지 않았음을 확인하였다\n터빈 증기밀봉 배기구로의 배출량과 관련하여 입자 방사성옥소에 대해서는 상기\n절차서에 따라 일상 감시하고 있던 입자필터와 방사성옥소필터를 채취하여 분석\n하였으나 불활성기체와 삼중수소에 대해서는 해당 배기구 감시기\n의 지시"
        },
        {
          "para_id": "ROOT-018-p018-06",
          "header": "[ROOT-018-p018-06] (PDF 18쪽 · 인쇄 없음 · §표지)",
          "quote": "값이 큰 변화없이 일상적인 범위 내에 있으므로 별도의 시료채취와 분석을 수행\n하지 않았다\n따라서 원전운영자는",
          "paragraph_text": "값이 큰 변화없이 일상적인 범위 내에 있으므로 별도의 시료채취와 분석을 수행\n하지 않았다\n따라서 원전운영자는"
        },
        {
          "para_id": "ROOT-018-p019-06",
          "header": "[ROOT-018-p019-06] (PDF 19쪽 · 인쇄 없음 · §표지)",
          "quote": "결과는 누락되었던 터빈 증기밀봉계통 배기구에 대한 불활성기체의 배출량을 보\n수적으로 고려하여 평가에 반영하고 삼중수소와 방사성탄소의 배출량에 대해서도\n이론적으로 계산하여 추가하였기 때문이다\n이번 사건으로 배출된 기체방사성물질을 원자력안전법 관계규정 고시 제\n호 방사선 방호등의 기준 고시 의 배출관리기준과 비교한 결과 배출된 전체 핵\n종의 제한구역경계에서의 농도는 배출관리기준의 약\n로 확인되었다",
          "paragraph_text": "결과는 누락되었던 터빈 증기밀봉계통 배기구에 대한 불활성기체의 배출량을 보\n수적으로 고려하여 평가에 반영하고 삼중수소와 방사성탄소의 배출량에 대해서도\n이론적으로 계산하여 추가하였기 때문이다\n이번 사건으로 배출된 기체방사성물질을 원자력안전법 관계규정 고시 제\n호 방사선 방호등의 기준 고시 의 배출관리기준과 비교한 결과 배출된 전체 핵\n종의 제한구역경계에서의 농도는 배출관리기준의 약\n로 확인되었다"
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-018-p019-09",
          "header": "[ROOT-018-p019-09] (PDF 19쪽 · 인쇄 없음 · §표지)",
          "quote": "방사성배출물 관리 계획서 절차서의 삼중수소 배출량을\n등가방사능이 평상값의\n배 이상이고 불활성기체 배",
          "paragraph_text": "방사성배출물 관리 계획서 절차서의 삼중수소 배출량을\n등가방사능이 평상값의\n배 이상이고 불활성기체 배"
        },
        {
          "para_id": "ROOT-018-p019-10",
          "header": "[ROOT-018-p019-10] (PDF 19쪽 · 인쇄 없음 · §표지)",
          "quote": "배이상 에 해당되지 않았다 이에 따라 원전운영자는 증기",
          "paragraph_text": "배이상 에 해당되지 않았다 이에 따라 원전운영자는 증기"
        },
        {
          "para_id": "ROOT-018-p020-03",
          "header": "[ROOT-018-p020-03] (PDF 20쪽 · 인쇄 없음 · §표지)",
          "quote": "증가하였다 그러나 재평가 결과도 원자력안전법 시행령의 일반인 연간 선량한도\n의 약\n만분의\n로써 그 영향은 미미할 것으로 판단된다",
          "paragraph_text": "증가하였다 그러나 재평가 결과도 원자력안전법 시행령의 일반인 연간 선량한도\n의 약\n만분의\n로써 그 영향은 미미할 것으로 판단된다"
        }
      ]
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
          "para_id": "ROOT-018-p013-03",
          "header": "[ROOT-018-p013-03] (PDF 13쪽 · 인쇄 없음 · §표지)",
          "quote": "채널의 계수율이 초기계수율을 붕괴보정하여 계산한\n기준계수율보다 낮아지게 됨에 따라\n채널의 오차판정기준\n월 함에 의해\n을 맞추도\n조정절차를 추가하여 교정절차서\n록 임의로 광전자증배관 인가전압\n를 개정\n해 오던 중\n감시기의 미감지가 발생한 것을 확인하였다",
          "paragraph_text": "채널의 계수율이 초기계수율을 붕괴보정하여 계산한\n기준계수율보다 낮아지게 됨에 따라\n채널의 오차판정기준\n월 함에 의해\n을 맞추도\n조정절차를 추가하여 교정절차서\n록 임의로 광전자증배관 인가전압\n를 개정\n해 오던 중\n감시기의 미감지가 발생한 것을 확인하였다"
        },
        {
          "para_id": "ROOT-018-p010-01",
          "header": "[ROOT-018-p010-01] (PDF 10쪽 · 인쇄 없음 · §표지)",
          "quote": "방사선감시기가 아닌 수동 시료채취 분석에 의한 누설률 평가가 수행되었음에도\n불구하고 발전팀은 해당 절차서 단계\n항\n누설량 연속감시상태 여부 판단 시",
          "paragraph_text": "방사선감시기가 아닌 수동 시료채취 분석에 의한 누설률 평가가 수행되었음에도\n불구하고 발전팀은 해당 절차서 단계\n항\n누설량 연속감시상태 여부 판단 시"
        },
        {
          "para_id": "ROOT-018-p010-02",
          "header": "[ROOT-018-p010-02] (PDF 10쪽 · 인쇄 없음 · §표지)",
          "quote": "연속감시가 가능한 경우에 해당하는 조치 단계 로 진입하였다\n이는 절차서 단계",
          "paragraph_text": "연속감시가 가능한 경우에 해당하는 조치 단계 로 진입하였다\n이는 절차서 단계"
        },
        {
          "para_id": "ROOT-018-p010-03",
          "header": "[ROOT-018-p010-03] (PDF 10쪽 · 인쇄 없음 · §표지)",
          "quote": "의 연속감시 불능 에 대한 정의 불명확에 기인한 것이다",
          "paragraph_text": "의 연속감시 불능 에 대한 정의 불명확에 기인한 것이다"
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
