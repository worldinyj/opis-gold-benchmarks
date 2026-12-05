# ROOT-008 감사 전달 안내

이 파일 하나에 정본 감사 프롬프트, 출력 스키마, 해당 사건의 블라인드 입력이 모두 포함되어 있습니다.
ChatGPT 이외의 모델을 사용하는 새 대화에서 이 파일 하나만 전달하세요. 해당 사건을 독립 분석했던 기존 대화는 사용하지 마세요.

결과는 아래 출력 스키마의 JSON 객체 하나로 작성하고 파일명을 **ROOT-008.s5b_audit.json**으로 저장해 주세요.
최상위 필드는 `auditor_mode`, `items` 두 개입니다. `case_id`, `model`, `s5a_deterministic` 또는 `s5b_blind_audit` 감싸기를 추가하지 않습니다.
파일명으로 사건을 식별합니다. `auditor_mode`에는 실제 감사 모델명과 독립 블라인드 감사임을 적습니다.
입력 속성 **29개**를 제공 순서대로 빠짐없이 반환하고 `original_decision`은 입력 `decision`을 그대로 복사합니다.
기존 판정의 유지 여부는 `suggested_decision`과 `route`에 기록하세요. 원저자의 사유는 제공되지 않으므로 그 의도를 추정해 사실처럼 쓰지 않습니다.
부분 응답이나 잘린 JSON을 완성 결과로 제출하지 마세요. 결과를 나눠 작성해야 했다면 같은 사건의 항목을 모두 모아 한 JSON으로 완성해 반환하세요.
감사 결과가 모두 pass여도 전문가 승인·배포 상태는 `approved=false`, `can_ship=false`로 유지됩니다. 이 두 상태는 관리 정보이며 반환 스키마 밖의 키로 추가하지 않습니다.

이후 내용은 기존 전달 파일에서 가져온 정본 지침·스키마·블라인드 입력입니다.

# ROOT-008 독립 블라인드 감사 요청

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
  "case_id": "ROOT-008",
  "model": "chatgpt",
  "blind_policy": "original reason and cause_ids intentionally stripped",
  "item_count": 29,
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-008-p012-01",
          "header": "[ROOT-008-p012-01] (PDF 12쪽 · 인쇄 10쪽 · §3.2.4)",
          "quote": "사건과 같이 정상운전 중 한 계열의 M-G Set 출력차단기가 개방된 상황에\n서 적용이 적절하지 않음.\n- (설비이해 부족) M-G Set 02N 차단기 개방이후 복구과정에서, 전기부와 발\n전부는 검토회의를 통해 관련 설비에 대한 설계자료를 검토하였으나, M-G\nSet 01N/02N의 비동기 상태를 적절히 인지하지 못함.\n: 계통절차서에 따라 발전기출력스위치 투입을 표시하는 “Generator ON”\nLamp의 점등을 동기가 만족된 상태로 이해함.(3.2.3절 그림 참조)\n- (작업관리 적용 미흡) M-G Set 02N에서 계자상실계전기 작동 후 해당경보\n가 모두 제거되고 무부하 운전상태에서 관련 운전변수가 정상범위로 유지\n되는 것을 근거로 일상적인 운전업무로 판단하여 정비작업 및 운영개선프\n로그램에 따른 조치를 적용하지 않았음.\n: 당시 고장전류 발생으로 출력차단기가 개방되는 비정상 상황이 발생하였\n으나 이의 원인 및 조치 적절성에 대한 상세 검토 없이 차단기 투입을\n결정함. 통지발생, 작업계획 수립, 작업계획 검토, 작업전 회의 등을 실시\n하였다면, 사건의 발생 예방에 기여할 수 있었을 것으로 판단됨.",
          "paragraph_text": "사건과 같이 정상운전 중 한 계열의 M-G Set 출력차단기가 개방된 상황에\n서 적용이 적절하지 않음.\n- (설비이해 부족) M-G Set 02N 차단기 개방이후 복구과정에서, 전기부와 발\n전부는 검토회의를 통해 관련 설비에 대한 설계자료를 검토하였으나, M-G\nSet 01N/02N의 비동기 상태를 적절히 인지하지 못함.\n: 계통절차서에 따라 발전기출력스위치 투입을 표시하는 “Generator ON”\nLamp의 점등을 동기가 만족된 상태로 이해함.(3.2.3절 그림 참조)\n- (작업관리 적용 미흡) M-G Set 02N에서 계자상실계전기 작동 후 해당경보\n가 모두 제거되고 무부하 운전상태에서 관련 운전변수가 정상범위로 유지\n되는 것을 근거로 일상적인 운전업무로 판단하여 정비작업 및 운영개선프\n로그램에 따른 조치를 적용하지 않았음.\n: 당시 고장전류 발생으로 출력차단기가 개방되는 비정상 상황이 발생하였\n으나 이의 원인 및 조치 적절성에 대한 상세 검토 없이 차단기 투입을\n결정함. 통지발생, 작업계획 수립, 작업계획 검토, 작업전 회의 등을 실시\n하였다면, 사건의 발생 예방에 기여할 수 있었을 것으로 판단됨."
        }
      ],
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
          "para_id": "ROOT-008-p027-04",
          "header": "[ROOT-008-p027-04] (PDF 27쪽 · 인쇄 25쪽 · §붙임 5)",
          "quote": "6.1.16항 전압조절 절차)에 따라 M-G Set 02N의 전압 조정스위치(3S)를 RAISE 조작을\n수행함.\n- M-G Set 02N 보호계전기 동작경보 리셋 : 발전부 전력설비운전원은 전기부직원, 안전\n차장과 함께 M-G Set 01N의 운전상태, M-G Set 02N 출력차단기 개방상태 재확인하\n고 보호계전기 동작 경보(LOE)를 ‘리셋’함.\n- 계통복구를 위한 작업전 사전검토 : M-G Set 01N/02N 현장제어반 경보는 모두 제거\n되고 관련 운전변수(전압, 전류 및 진동값 등)가 정상범위로 유지되었으므로, 원전운영\n자는 경보발생 및 출력차단기 개방은 순간적인 운전변수값 헌팅에 의해 발생한 것으\n로 검토함\n○ 상기 운전조치와 의사결정과정에서 파악된 문제점과 개선 필요사항은 다음과 같음\n- (비정상절차서 부재) 이번과 같이",
          "paragraph_text": "6.1.16항 전압조절 절차)에 따라 M-G Set 02N의 전압 조정스위치(3S)를 RAISE 조작을\n수행함.\n- M-G Set 02N 보호계전기 동작경보 리셋 : 발전부 전력설비운전원은 전기부직원, 안전\n차장과 함께 M-G Set 01N의 운전상태, M-G Set 02N 출력차단기 개방상태 재확인하\n고 보호계전기 동작 경보(LOE)를 ‘리셋’함.\n- 계통복구를 위한 작업전 사전검토 : M-G Set 01N/02N 현장제어반 경보는 모두 제거\n되고 관련 운전변수(전압, 전류 및 진동값 등)가 정상범위로 유지되었으므로, 원전운영\n자는 경보발생 및 출력차단기 개방은 순간적인 운전변수값 헌팅에 의해 발생한 것으\n로 검토함\n○ 상기 운전조치와 의사결정과정에서 파악된 문제점과 개선 필요사항은 다음과 같음\n- (비정상절차서 부재) 이번과 같이"
        }
      ],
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-008-p011-07",
          "header": "[ROOT-008-p011-07] (PDF 11쪽 · 인쇄 9쪽 · §3.2.4)",
          "quote": "○ 원전운영자는 M-G Set 02N 비정상조건에 적용할 수 있는 절차 부재, 설비특\n성에 대한 이해 부족, 작업관리 적용미흡으로 인하여 재투입 의사결정 과정\n이 적절하지 못한 것으로 평가하여 제시하였다. (붙임 5)\n- (비정상절차서 부재) M-G Set 02N 출력차단기 개방 비정상을 복구하기 위\n한 관련 절차가 마련되지 않아 계통절차서(\n, 제어봉구동전원계",
          "paragraph_text": "○ 원전운영자는 M-G Set 02N 비정상조건에 적용할 수 있는 절차 부재, 설비특\n성에 대한 이해 부족, 작업관리 적용미흡으로 인하여 재투입 의사결정 과정\n이 적절하지 못한 것으로 평가하여 제시하였다. (붙임 5)\n- (비정상절차서 부재) M-G Set 02N 출력차단기 개방 비정상을 복구하기 위\n한 관련 절차가 마련되지 않아 계통절차서(\n, 제어봉구동전원계"
        },
        {
          "para_id": "ROOT-008-p011-08",
          "header": "[ROOT-008-p011-08] (PDF 11쪽 · 인쇄 9쪽 · §3.2.4)",
          "quote": "통)의 M-G Set 02N 병렬운전 절차를 적용하였음. 병렬운전 절차는 M-G\nSet 초기 기동시, 2번째 M-G Set를 기동하는 경우 적용하는 절차로 이번\n- 9 -",
          "paragraph_text": "통)의 M-G Set 02N 병렬운전 절차를 적용하였음. 병렬운전 절차는 M-G\nSet 초기 기동시, 2번째 M-G Set를 기동하는 경우 적용하는 절차로 이번\n- 9 -"
        },
        {
          "para_id": "ROOT-008-p012-01",
          "header": "[ROOT-008-p012-01] (PDF 12쪽 · 인쇄 10쪽 · §3.2.4)",
          "quote": "사건과 같이 정상운전 중 한 계열의 M-G Set 출력차단기가 개방된 상황에\n서 적용이 적절하지 않음.\n- (설비이해 부족) M-G Set 02N 차단기 개방이후 복구과정에서, 전기부와 발\n전부는 검토회의를 통해 관련 설비에 대한 설계자료를 검토하였으나, M-G\nSet 01N/02N의 비동기 상태를 적절히 인지하지 못함.\n: 계통절차서에 따라 발전기출력스위치 투입을 표시하는 “Generator ON”\nLamp의 점등을 동기가 만족된 상태로 이해함.(3.2.3절 그림 참조)\n- (작업관리 적용 미흡) M-G Set 02N에서 계자상실계전기 작동 후 해당경보\n가 모두 제거되고 무부하 운전상태에서 관련 운전변수가 정상범위로 유지\n되는 것을 근거로 일상적인 운전업무로 판단하여 정비작업 및 운영개선프\n로그램에 따른 조치를 적용하지 않았음.\n: 당시 고장전류 발생으로 출력차단기가 개방되는 비정상 상황이 발생하였\n으나 이의 원인 및 조치 적절성에 대한 상세 검토 없이 차단기 투입을\n결정함. 통지발생, 작업계획 수립, 작업계획 검토, 작업전 회의 등을 실시\n하였다면, 사건의 발생 예방에 기여할 수 있었을 것으로 판단됨.",
          "paragraph_text": "사건과 같이 정상운전 중 한 계열의 M-G Set 출력차단기가 개방된 상황에\n서 적용이 적절하지 않음.\n- (설비이해 부족) M-G Set 02N 차단기 개방이후 복구과정에서, 전기부와 발\n전부는 검토회의를 통해 관련 설비에 대한 설계자료를 검토하였으나, M-G\nSet 01N/02N의 비동기 상태를 적절히 인지하지 못함.\n: 계통절차서에 따라 발전기출력스위치 투입을 표시하는 “Generator ON”\nLamp의 점등을 동기가 만족된 상태로 이해함.(3.2.3절 그림 참조)\n- (작업관리 적용 미흡) M-G Set 02N에서 계자상실계전기 작동 후 해당경보\n가 모두 제거되고 무부하 운전상태에서 관련 운전변수가 정상범위로 유지\n되는 것을 근거로 일상적인 운전업무로 판단하여 정비작업 및 운영개선프\n로그램에 따른 조치를 적용하지 않았음.\n: 당시 고장전류 발생으로 출력차단기가 개방되는 비정상 상황이 발생하였\n으나 이의 원인 및 조치 적절성에 대한 상세 검토 없이 차단기 투입을\n결정함. 통지발생, 작업계획 수립, 작업계획 검토, 작업전 회의 등을 실시\n하였다면, 사건의 발생 예방에 기여할 수 있었을 것으로 판단됨."
        }
      ],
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
          "para_id": "ROOT-008-p012-01",
          "header": "[ROOT-008-p012-01] (PDF 12쪽 · 인쇄 10쪽 · §3.2.4)",
          "quote": "사건과 같이 정상운전 중 한 계열의 M-G Set 출력차단기가 개방된 상황에\n서 적용이 적절하지 않음.\n- (설비이해 부족) M-G Set 02N 차단기 개방이후 복구과정에서, 전기부와 발\n전부는 검토회의를 통해 관련 설비에 대한 설계자료를 검토하였으나, M-G\nSet 01N/02N의 비동기 상태를 적절히 인지하지 못함.\n: 계통절차서에 따라 발전기출력스위치 투입을 표시하는 “Generator ON”\nLamp의 점등을 동기가 만족된 상태로 이해함.(3.2.3절 그림 참조)\n- (작업관리 적용 미흡) M-G Set 02N에서 계자상실계전기 작동 후 해당경보\n가 모두 제거되고 무부하 운전상태에서 관련 운전변수가 정상범위로 유지\n되는 것을 근거로 일상적인 운전업무로 판단하여 정비작업 및 운영개선프\n로그램에 따른 조치를 적용하지 않았음.\n: 당시 고장전류 발생으로 출력차단기가 개방되는 비정상 상황이 발생하였\n으나 이의 원인 및 조치 적절성에 대한 상세 검토 없이 차단기 투입을\n결정함. 통지발생, 작업계획 수립, 작업계획 검토, 작업전 회의 등을 실시\n하였다면, 사건의 발생 예방에 기여할 수 있었을 것으로 판단됨.",
          "paragraph_text": "사건과 같이 정상운전 중 한 계열의 M-G Set 출력차단기가 개방된 상황에\n서 적용이 적절하지 않음.\n- (설비이해 부족) M-G Set 02N 차단기 개방이후 복구과정에서, 전기부와 발\n전부는 검토회의를 통해 관련 설비에 대한 설계자료를 검토하였으나, M-G\nSet 01N/02N의 비동기 상태를 적절히 인지하지 못함.\n: 계통절차서에 따라 발전기출력스위치 투입을 표시하는 “Generator ON”\nLamp의 점등을 동기가 만족된 상태로 이해함.(3.2.3절 그림 참조)\n- (작업관리 적용 미흡) M-G Set 02N에서 계자상실계전기 작동 후 해당경보\n가 모두 제거되고 무부하 운전상태에서 관련 운전변수가 정상범위로 유지\n되는 것을 근거로 일상적인 운전업무로 판단하여 정비작업 및 운영개선프\n로그램에 따른 조치를 적용하지 않았음.\n: 당시 고장전류 발생으로 출력차단기가 개방되는 비정상 상황이 발생하였\n으나 이의 원인 및 조치 적절성에 대한 상세 검토 없이 차단기 투입을\n결정함. 통지발생, 작업계획 수립, 작업계획 검토, 작업전 회의 등을 실시\n하였다면, 사건의 발생 예방에 기여할 수 있었을 것으로 판단됨."
        },
        {
          "para_id": "ROOT-008-p028-01",
          "header": "[ROOT-008-p028-01] (PDF 28쪽 · 인쇄 26쪽 · §붙임 5)",
          "quote": "- (작업관리 미흡) : 현장판넬 경보가 모두 소거되었고 무부하 운전 상태에서 운전변수가\n모두 양호하여 출력차단기 투입은 절차서에 따라 수행하는 발전부 일상 운전업무로\n판단하였고, 운영실장 주관으로 작업전 사전검토를 수행하였으나 과도상태를 유발할\n수 있는 설비에 대하여 심도 있는 검토를 위한 작업관리 프로세스 활용이 필요한 것\n으로 분석함\n→ M-G Set 설비를 SPV로 선정하여, 해당기기 고장 시 중요작업전회의, 본사 및 CRI를\n통한 작업계획서 독립검토 등의 작업검토 강화\n- 26 -",
          "paragraph_text": "- (작업관리 미흡) : 현장판넬 경보가 모두 소거되었고 무부하 운전 상태에서 운전변수가\n모두 양호하여 출력차단기 투입은 절차서에 따라 수행하는 발전부 일상 운전업무로\n판단하였고, 운영실장 주관으로 작업전 사전검토를 수행하였으나 과도상태를 유발할\n수 있는 설비에 대하여 심도 있는 검토를 위한 작업관리 프로세스 활용이 필요한 것\n으로 분석함\n→ M-G Set 설비를 SPV로 선정하여, 해당기기 고장 시 중요작업전회의, 본사 및 CRI를\n통한 작업계획서 독립검토 등의 작업검토 강화\n- 26 -"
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-008-p012-01",
          "header": "[ROOT-008-p012-01] (PDF 12쪽 · 인쇄 10쪽 · §3.2.4)",
          "quote": "사건과 같이 정상운전 중 한 계열의 M-G Set 출력차단기가 개방된 상황에\n서 적용이 적절하지 않음.\n- (설비이해 부족) M-G Set 02N 차단기 개방이후 복구과정에서, 전기부와 발\n전부는 검토회의를 통해 관련 설비에 대한 설계자료를 검토하였으나, M-G\nSet 01N/02N의 비동기 상태를 적절히 인지하지 못함.\n: 계통절차서에 따라 발전기출력스위치 투입을 표시하는 “Generator ON”\nLamp의 점등을 동기가 만족된 상태로 이해함.(3.2.3절 그림 참조)\n- (작업관리 적용 미흡) M-G Set 02N에서 계자상실계전기 작동 후 해당경보\n가 모두 제거되고 무부하 운전상태에서 관련 운전변수가 정상범위로 유지\n되는 것을 근거로 일상적인 운전업무로 판단하여 정비작업 및 운영개선프\n로그램에 따른 조치를 적용하지 않았음.\n: 당시 고장전류 발생으로 출력차단기가 개방되는 비정상 상황이 발생하였\n으나 이의 원인 및 조치 적절성에 대한 상세 검토 없이 차단기 투입을\n결정함. 통지발생, 작업계획 수립, 작업계획 검토, 작업전 회의 등을 실시\n하였다면, 사건의 발생 예방에 기여할 수 있었을 것으로 판단됨.",
          "paragraph_text": "사건과 같이 정상운전 중 한 계열의 M-G Set 출력차단기가 개방된 상황에\n서 적용이 적절하지 않음.\n- (설비이해 부족) M-G Set 02N 차단기 개방이후 복구과정에서, 전기부와 발\n전부는 검토회의를 통해 관련 설비에 대한 설계자료를 검토하였으나, M-G\nSet 01N/02N의 비동기 상태를 적절히 인지하지 못함.\n: 계통절차서에 따라 발전기출력스위치 투입을 표시하는 “Generator ON”\nLamp의 점등을 동기가 만족된 상태로 이해함.(3.2.3절 그림 참조)\n- (작업관리 적용 미흡) M-G Set 02N에서 계자상실계전기 작동 후 해당경보\n가 모두 제거되고 무부하 운전상태에서 관련 운전변수가 정상범위로 유지\n되는 것을 근거로 일상적인 운전업무로 판단하여 정비작업 및 운영개선프\n로그램에 따른 조치를 적용하지 않았음.\n: 당시 고장전류 발생으로 출력차단기가 개방되는 비정상 상황이 발생하였\n으나 이의 원인 및 조치 적절성에 대한 상세 검토 없이 차단기 투입을\n결정함. 통지발생, 작업계획 수립, 작업계획 검토, 작업전 회의 등을 실시\n하였다면, 사건의 발생 예방에 기여할 수 있었을 것으로 판단됨."
        }
      ],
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
          "para_id": "ROOT-008-p012-01",
          "header": "[ROOT-008-p012-01] (PDF 12쪽 · 인쇄 10쪽 · §3.2.4)",
          "quote": "사건과 같이 정상운전 중 한 계열의 M-G Set 출력차단기가 개방된 상황에\n서 적용이 적절하지 않음.\n- (설비이해 부족) M-G Set 02N 차단기 개방이후 복구과정에서, 전기부와 발\n전부는 검토회의를 통해 관련 설비에 대한 설계자료를 검토하였으나, M-G\nSet 01N/02N의 비동기 상태를 적절히 인지하지 못함.\n: 계통절차서에 따라 발전기출력스위치 투입을 표시하는 “Generator ON”\nLamp의 점등을 동기가 만족된 상태로 이해함.(3.2.3절 그림 참조)\n- (작업관리 적용 미흡) M-G Set 02N에서 계자상실계전기 작동 후 해당경보\n가 모두 제거되고 무부하 운전상태에서 관련 운전변수가 정상범위로 유지\n되는 것을 근거로 일상적인 운전업무로 판단하여 정비작업 및 운영개선프\n로그램에 따른 조치를 적용하지 않았음.\n: 당시 고장전류 발생으로 출력차단기가 개방되는 비정상 상황이 발생하였\n으나 이의 원인 및 조치 적절성에 대한 상세 검토 없이 차단기 투입을\n결정함. 통지발생, 작업계획 수립, 작업계획 검토, 작업전 회의 등을 실시\n하였다면, 사건의 발생 예방에 기여할 수 있었을 것으로 판단됨.",
          "paragraph_text": "사건과 같이 정상운전 중 한 계열의 M-G Set 출력차단기가 개방된 상황에\n서 적용이 적절하지 않음.\n- (설비이해 부족) M-G Set 02N 차단기 개방이후 복구과정에서, 전기부와 발\n전부는 검토회의를 통해 관련 설비에 대한 설계자료를 검토하였으나, M-G\nSet 01N/02N의 비동기 상태를 적절히 인지하지 못함.\n: 계통절차서에 따라 발전기출력스위치 투입을 표시하는 “Generator ON”\nLamp의 점등을 동기가 만족된 상태로 이해함.(3.2.3절 그림 참조)\n- (작업관리 적용 미흡) M-G Set 02N에서 계자상실계전기 작동 후 해당경보\n가 모두 제거되고 무부하 운전상태에서 관련 운전변수가 정상범위로 유지\n되는 것을 근거로 일상적인 운전업무로 판단하여 정비작업 및 운영개선프\n로그램에 따른 조치를 적용하지 않았음.\n: 당시 고장전류 발생으로 출력차단기가 개방되는 비정상 상황이 발생하였\n으나 이의 원인 및 조치 적절성에 대한 상세 검토 없이 차단기 투입을\n결정함. 통지발생, 작업계획 수립, 작업계획 검토, 작업전 회의 등을 실시\n하였다면, 사건의 발생 예방에 기여할 수 있었을 것으로 판단됨."
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-008-p011-05",
          "header": "[ROOT-008-p011-05] (PDF 11쪽 · 인쇄 9쪽 · §3.2.3)",
          "quote": "⇒ 사건조사팀은 사건전개기록지 및 면담결과 검토를 통해 원전운영자가 비동기\n상태에서 M-G Set 02N 출력차단기를 투입한 것으로 확인하였다. 또한 M-G\nSet 02N 출력차단기 투입에 따른 M-G Set 01N/02N 출력차단기 동시개방 메\n커니즘이 M-G Set 01N/02N 비동기상태에서 발생할 수 있는 최대 전류값 계\n산 결과 및 모의해석 결과 등을 근거로 분석되었으므로 적절한 것으로 판단\n한다.",
          "paragraph_text": "⇒ 사건조사팀은 사건전개기록지 및 면담결과 검토를 통해 원전운영자가 비동기\n상태에서 M-G Set 02N 출력차단기를 투입한 것으로 확인하였다. 또한 M-G\nSet 02N 출력차단기 투입에 따른 M-G Set 01N/02N 출력차단기 동시개방 메\n커니즘이 M-G Set 01N/02N 비동기상태에서 발생할 수 있는 최대 전류값 계\n산 결과 및 모의해석 결과 등을 근거로 분석되었으므로 적절한 것으로 판단\n한다."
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-008-p028-01",
          "header": "[ROOT-008-p028-01] (PDF 28쪽 · 인쇄 26쪽 · §붙임 5)",
          "quote": "- (작업관리 미흡) : 현장판넬 경보가 모두 소거되었고 무부하 운전 상태에서 운전변수가\n모두 양호하여 출력차단기 투입은 절차서에 따라 수행하는 발전부 일상 운전업무로\n판단하였고, 운영실장 주관으로 작업전 사전검토를 수행하였으나 과도상태를 유발할\n수 있는 설비에 대하여 심도 있는 검토를 위한 작업관리 프로세스 활용이 필요한 것\n으로 분석함\n→ M-G Set 설비를 SPV로 선정하여, 해당기기 고장 시 중요작업전회의, 본사 및 CRI를\n통한 작업계획서 독립검토 등의 작업검토 강화\n- 26 -",
          "paragraph_text": "- (작업관리 미흡) : 현장판넬 경보가 모두 소거되었고 무부하 운전 상태에서 운전변수가\n모두 양호하여 출력차단기 투입은 절차서에 따라 수행하는 발전부 일상 운전업무로\n판단하였고, 운영실장 주관으로 작업전 사전검토를 수행하였으나 과도상태를 유발할\n수 있는 설비에 대하여 심도 있는 검토를 위한 작업관리 프로세스 활용이 필요한 것\n으로 분석함\n→ M-G Set 설비를 SPV로 선정하여, 해당기기 고장 시 중요작업전회의, 본사 및 CRI를\n통한 작업계획서 독립검토 등의 작업검토 강화\n- 26 -"
        },
        {
          "para_id": "ROOT-008-p012-02",
          "header": "[ROOT-008-p012-02] (PDF 12쪽 · 인쇄 10쪽 · §3.2.4)",
          "quote": "⇒ 사건조사팀은 이번 사건(M-G Set 02N는 정지되지 않고 출력차단기만 개방)\n이 적용할 수 있는 구체적인 절차서가 부재한 상태에서 M-G Set 설비에 대\n한 이해 및 검토 미흡으로 비동기상태에서 출력차단기를 조작하여 발생한\n것으로 판단한다. 다만, 이러한 예상치 못한 문제가 발생하는 경우에 대비하\n여, 계통복구 작업 이전에 관련 내용이 충분히 검토되어 반영될 수 있도록\n작업관리 측면에서의 개선이 필요한 것으로 판단한다.\n3.3",
          "paragraph_text": "⇒ 사건조사팀은 이번 사건(M-G Set 02N는 정지되지 않고 출력차단기만 개방)\n이 적용할 수 있는 구체적인 절차서가 부재한 상태에서 M-G Set 설비에 대\n한 이해 및 검토 미흡으로 비동기상태에서 출력차단기를 조작하여 발생한\n것으로 판단한다. 다만, 이러한 예상치 못한 문제가 발생하는 경우에 대비하\n여, 계통복구 작업 이전에 관련 내용이 충분히 검토되어 반영될 수 있도록\n작업관리 측면에서의 개선이 필요한 것으로 판단한다.\n3.3"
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
          "para_id": "ROOT-008-p011-07",
          "header": "[ROOT-008-p011-07] (PDF 11쪽 · 인쇄 9쪽 · §3.2.4)",
          "quote": "○ 원전운영자는 M-G Set 02N 비정상조건에 적용할 수 있는 절차 부재, 설비특\n성에 대한 이해 부족, 작업관리 적용미흡으로 인하여 재투입 의사결정 과정\n이 적절하지 못한 것으로 평가하여 제시하였다. (붙임 5)\n- (비정상절차서 부재) M-G Set 02N 출력차단기 개방 비정상을 복구하기 위\n한 관련 절차가 마련되지 않아 계통절차서(\n, 제어봉구동전원계",
          "paragraph_text": "○ 원전운영자는 M-G Set 02N 비정상조건에 적용할 수 있는 절차 부재, 설비특\n성에 대한 이해 부족, 작업관리 적용미흡으로 인하여 재투입 의사결정 과정\n이 적절하지 못한 것으로 평가하여 제시하였다. (붙임 5)\n- (비정상절차서 부재) M-G Set 02N 출력차단기 개방 비정상을 복구하기 위\n한 관련 절차가 마련되지 않아 계통절차서(\n, 제어봉구동전원계"
        },
        {
          "para_id": "ROOT-008-p027-06",
          "header": "[ROOT-008-p027-06] (PDF 27쪽 · 인쇄 25쪽 · §붙임 5)",
          "quote": "된 운전상태)되는 상황에 적용할 수 있는 절차서가 마련되지 않아, 계통절차서(정지상\n태에서 초기 기동 시 적용절차)에 따라 조치하였음. 따라서 동 비정상 상황에 적합한\n절차서 개발이 필요한 것으로 확인됨.\n→ M-G Set 비정상 시 적용할 수 있는 절차서 개발\n- (설비이해 부족) M-G Set 02N 출력차단기 재투입 의사결정을 위한 작업전 사전검토\n단계에서 GEN ON Lamp가 점등된 것을 두 발전기가 동기상태에 있는 것으로 판단함\n→ 설계 전문지식 향상(전동발전기 설비 특성, 설계배경 등)\n- 25 -",
          "paragraph_text": "된 운전상태)되는 상황에 적용할 수 있는 절차서가 마련되지 않아, 계통절차서(정지상\n태에서 초기 기동 시 적용절차)에 따라 조치하였음. 따라서 동 비정상 상황에 적합한\n절차서 개발이 필요한 것으로 확인됨.\n→ M-G Set 비정상 시 적용할 수 있는 절차서 개발\n- (설비이해 부족) M-G Set 02N 출력차단기 재투입 의사결정을 위한 작업전 사전검토\n단계에서 GEN ON Lamp가 점등된 것을 두 발전기가 동기상태에 있는 것으로 판단함\n→ 설계 전문지식 향상(전동발전기 설비 특성, 설계배경 등)\n- 25 -"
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
