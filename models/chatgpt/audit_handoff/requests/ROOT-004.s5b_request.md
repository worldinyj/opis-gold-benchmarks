# ROOT-004 감사 전달 안내

이 파일 하나에 정본 감사 프롬프트, 출력 스키마, 해당 사건의 블라인드 입력이 모두 포함되어 있습니다.
ChatGPT 이외의 모델을 사용하는 새 대화에서 이 파일 하나만 전달하세요. 해당 사건을 독립 분석했던 기존 대화는 사용하지 마세요.

결과는 아래 출력 스키마의 JSON 객체 하나로 작성하고 파일명을 **ROOT-004.s5b_audit.json**으로 저장해 주세요.
최상위 필드는 `auditor_mode`, `items` 두 개입니다. `case_id`, `model`, `s5a_deterministic` 또는 `s5b_blind_audit` 감싸기를 추가하지 않습니다.
파일명으로 사건을 식별합니다. `auditor_mode`에는 실제 감사 모델명과 독립 블라인드 감사임을 적습니다.
입력 속성 **33개**를 제공 순서대로 빠짐없이 반환하고 `original_decision`은 입력 `decision`을 그대로 복사합니다.
기존 판정의 유지 여부는 `suggested_decision`과 `route`에 기록하세요. 원저자의 사유는 제공되지 않으므로 그 의도를 추정해 사실처럼 쓰지 않습니다.
부분 응답이나 잘린 JSON을 완성 결과로 제출하지 마세요. 결과를 나눠 작성해야 했다면 같은 사건의 항목을 모두 모아 한 JSON으로 완성해 반환하세요.
감사 결과가 모두 pass여도 전문가 승인·배포 상태는 `approved=false`, `can_ship=false`로 유지됩니다. 이 두 상태는 관리 정보이며 반환 스키마 밖의 키로 추가하지 않습니다.

이후 내용은 기존 전달 파일에서 가져온 정본 지침·스키마·블라인드 입력입니다.

# ROOT-004 독립 블라인드 감사 요청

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
  "case_id": "ROOT-004",
  "model": "chatgpt",
  "blind_policy": "original reason and cause_ids intentionally stripped",
  "item_count": 33,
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
          "para_id": "ROOT-004-p032-01",
          "header": "[ROOT-004-p032-01] (PDF 32쪽 · 인쇄 28쪽 · §3.3.1)",
          "quote": "[화재 확인·보고]\n- 터빈건물 3층 스위치기어룸의 연기감지기로부터 수신된 화재경보가 주제어실\n경보창에 발생(12:10:50)하였으나, 당시 원자로 정지로 비상운전절차서를 수행\n중이던 주제어실 운전원은 해당 경보를 인지하지 못하였고, 경보와 함께 작\n동해야 할 주제어실 주경종도 작동되지 않았음. · (주제어실 화재경보 미인지) 원자로정지 및 전원상실과 관련하여 다수의 주\n제어실 경보가 발생됨에 따라, 운전원은 주제어실 경보창에 발생된 화재경\n보를 인지하지 하지 못하였음. - 당시 주제어실 외부 작업통제실에 있던 현장운전원이 주제어실 경보 다수 발\n생 등을 확인하였고, 정기시험 중이던 SDG #2와 관련하여 BUF 모선 차단기\n상태를 확인하기 위해 터빈건물 3층으로 이동 후, 스위치기어룸의 출입문을\n열어 화재 징후(연기 다량 발생)를 확인(12:12경) 하였음. - 이후 해당 현장운전원은 즉시 스위치기어룸을 벗어나 터빈건물 4층의 페이지\n폰으로 주제어실에 연락하였으나, 비상운전절차서를 수행하던 주제어실 운전\n원은 이에 응답하지 않았고, 현장운전원은 주제어실로 이동하여 스위치기어\n룸의 화재 징후를 발전부장에게 보고(12:17경)하였음.",
          "paragraph_text": "[화재 확인·보고]\n- 터빈건물 3층 스위치기어룸의 연기감지기로부터 수신된 화재경보가 주제어실\n경보창에 발생(12:10:50)하였으나, 당시 원자로 정지로 비상운전절차서를 수행\n중이던 주제어실 운전원은 해당 경보를 인지하지 못하였고, 경보와 함께 작\n동해야 할 주제어실 주경종도 작동되지 않았음. · (주제어실 화재경보 미인지) 원자로정지 및 전원상실과 관련하여 다수의 주\n제어실 경보가 발생됨에 따라, 운전원은 주제어실 경보창에 발생된 화재경\n보를 인지하지 하지 못하였음. - 당시 주제어실 외부 작업통제실에 있던 현장운전원이 주제어실 경보 다수 발\n생 등을 확인하였고, 정기시험 중이던 SDG #2와 관련하여 BUF 모선 차단기\n상태를 확인하기 위해 터빈건물 3층으로 이동 후, 스위치기어룸의 출입문을\n열어 화재 징후(연기 다량 발생)를 확인(12:12경) 하였음. - 이후 해당 현장운전원은 즉시 스위치기어룸을 벗어나 터빈건물 4층의 페이지\n폰으로 주제어실에 연락하였으나, 비상운전절차서를 수행하던 주제어실 운전\n원은 이에 응답하지 않았고, 현장운전원은 주제어실로 이동하여 스위치기어\n룸의 화재 징후를 발전부장에게 보고(12:17경)하였음."
        },
        {
          "para_id": "ROOT-004-p032-02",
          "header": "[ROOT-004-p032-02] (PDF 32쪽 · 인쇄 28쪽 · §3.3.1)",
          "quote": "· (주제어실 운전원 화재 인지 지연) 최초 화재를 발견한 현장운전원이 페이\n지폰으로 주제어실에 화재상황 보고를 시도하였으나 비상운전절차서를 수\n행 중이던 주제어실 운전원이 이에 응답하지 않았고 주제어실 운전원의 화\n재 인지가 지연되었음. [초동/자체 소방대 현장출동 및 진화 시도]\n- 스위치기어룸 화재를 인지한 주제어실 발전부장은\n(발전소 화",
          "paragraph_text": "· (주제어실 운전원 화재 인지 지연) 최초 화재를 발견한 현장운전원이 페이\n지폰으로 주제어실에 화재상황 보고를 시도하였으나 비상운전절차서를 수\n행 중이던 주제어실 운전원이 이에 응답하지 않았고 주제어실 운전원의 화\n재 인지가 지연되었음. [초동/자체 소방대 현장출동 및 진화 시도]\n- 스위치기어룸 화재를 인지한 주제어실 발전부장은\n(발전소 화"
        }
      ],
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
          "para_id": "ROOT-004-p035-04",
          "header": "[ROOT-004-p035-04] (PDF 35쪽 · 인쇄 31쪽 · §3.3.2)",
          "quote": "림’ 및 ‘결선 등 설비의 회로배선 정상여부’를 확인하는 절차가 포함되지\n않은 것으로 확인됨.\n· 또한, 후속조치 보완작업 중 주경종 결선을 해제한 점은 경보 기능을 일시\n적으로 정지시키는 것이므로,\n(임시변경 관리) 및",
          "paragraph_text": "림’ 및 ‘결선 등 설비의 회로배선 정상여부’를 확인하는 절차가 포함되지\n않은 것으로 확인됨.\n· 또한, 후속조치 보완작업 중 주경종 결선을 해제한 점은 경보 기능을 일시\n적으로 정지시키는 것이므로,\n(임시변경 관리) 및"
        },
        {
          "para_id": "ROOT-004-p035-05",
          "header": "[ROOT-004-p035-05] (PDF 35쪽 · 인쇄 31쪽 · §3.3.2)",
          "quote": "(작업계획서 작성) 절차에 따라 작업계획서 작성 후 이에 따라 주경종\n결선 해제 및 복구를 수행하도록 관리되어야 하나 해당 조치가 이행되지\n않았음.\n※ 23년 11월 이후, 원전운영자는 화재감지기 오동작으로 인한 경보 다수 발생, 배연\n설비통합시험(",
          "paragraph_text": "(작업계획서 작성) 절차에 따라 작업계획서 작성 후 이에 따라 주경종\n결선 해제 및 복구를 수행하도록 관리되어야 하나 해당 조치가 이행되지\n않았음.\n※ 23년 11월 이후, 원전운영자는 화재감지기 오동작으로 인한 경보 다수 발생, 배연\n설비통합시험("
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
          "para_id": "ROOT-004-p035-08",
          "header": "[ROOT-004-p035-08] (PDF 35쪽 · 인쇄 31쪽 · §3.3.2)",
          "quote": "2) (자체소방대 화재경보 미작동) 금번 월성3호기 화재경보 발생시 월성본부 자\n체소방대 화재수신반에도 화재경보와 경광등이 발생되어야 하나, 사건 발생\n전 화재수신반 모니터(’23.12월)와 경광등(‘24.2~3월경)이 고장나, 자체소방대\n가 발전소 화재경보를 확인할 수 없었음.\n· 자체소방대는 화재수신반 고장정비를 월성본부 시설부에 구두 요청하였으\n나 사건 당시까지 자체소방대 화재수신반은 정비되지 않았으며, 이는 자체\n- 31 -",
          "paragraph_text": "2) (자체소방대 화재경보 미작동) 금번 월성3호기 화재경보 발생시 월성본부 자\n체소방대 화재수신반에도 화재경보와 경광등이 발생되어야 하나, 사건 발생\n전 화재수신반 모니터(’23.12월)와 경광등(‘24.2~3월경)이 고장나, 자체소방대\n가 발전소 화재경보를 확인할 수 없었음.\n· 자체소방대는 화재수신반 고장정비를 월성본부 시설부에 구두 요청하였으\n나 사건 당시까지 자체소방대 화재수신반은 정비되지 않았으며, 이는 자체\n- 31 -"
        },
        {
          "para_id": "ROOT-004-p036-01",
          "header": "[ROOT-004-p036-01] (PDF 36쪽 · 인쇄 32쪽 · §3.3.2)",
          "quote": "소방대 화재수신반 관리에 대한 업무분장 및 업무프로세스가 부재하였기\n때문인 것으로 확인되었음.\n- 화재사건 당시 스위치기어룸의 모든 화재감지기 및 주제어실 주수신반이 작\n동하여, 터빈건물 지구경종의 경보음이 발생되었고 공기조화설비 공급송풍기\n2대는 정상적으로 정지되었던 것으로 확인되었음.\n· 화재발생 당시 스위치기어룸 방화댐퍼(fusible link, 11개)가 작동되지 않은 것\n으로 확인되어, 관련 점검을 통해 정상적으로 작동가능한 상태였음을 확인함.\n※ 스위치기어룸에 설치된 방화댐퍼 11개는 평상시 개방되어 있으나 통과유체의 온도\n가",
          "paragraph_text": "소방대 화재수신반 관리에 대한 업무분장 및 업무프로세스가 부재하였기\n때문인 것으로 확인되었음.\n- 화재사건 당시 스위치기어룸의 모든 화재감지기 및 주제어실 주수신반이 작\n동하여, 터빈건물 지구경종의 경보음이 발생되었고 공기조화설비 공급송풍기\n2대는 정상적으로 정지되었던 것으로 확인되었음.\n· 화재발생 당시 스위치기어룸 방화댐퍼(fusible link, 11개)가 작동되지 않은 것\n으로 확인되어, 관련 점검을 통해 정상적으로 작동가능한 상태였음을 확인함.\n※ 스위치기어룸에 설치된 방화댐퍼 11개는 평상시 개방되어 있으나 통과유체의 온도\n가"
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
          "para_id": "ROOT-004-p033-04",
          "header": "[ROOT-004-p033-04] (PDF 33쪽 · 인쇄 29쪽 · §3.3.1)",
          "quote": "BUB-05 차단기 상부케이블에 분사한 후 불꽃은 없어지고 연기만 발생됨을\n확인(12:34경)하였음.\n- 초동소방대는 공기실린더 교체를 위해 주제어실로 수차례 복귀하는 과정에서\n화재의 규모가 BUB 차단기반에 국한되었고 소화기 분사로 화재가 진화되고\n있음을 주제어실에 보고(12:36경)하였음. 이에 따라 발전부장은 스위치기어룸\n화재 진압을 위해 등급3전원 상실을 유발할 수 있는 물분무소화설비의 수동\n작동은 필요하지 않은 것으로 판단하였음.\n· (물분무소화설비 사용기준 불명확) 물분무소화설비의 수동작동 기준이 ‘대\n형화재등 필요시’로 모호하게 제시(\n(화재방호계통)의 6.3항 특별",
          "paragraph_text": "BUB-05 차단기 상부케이블에 분사한 후 불꽃은 없어지고 연기만 발생됨을\n확인(12:34경)하였음.\n- 초동소방대는 공기실린더 교체를 위해 주제어실로 수차례 복귀하는 과정에서\n화재의 규모가 BUB 차단기반에 국한되었고 소화기 분사로 화재가 진화되고\n있음을 주제어실에 보고(12:36경)하였음. 이에 따라 발전부장은 스위치기어룸\n화재 진압을 위해 등급3전원 상실을 유발할 수 있는 물분무소화설비의 수동\n작동은 필요하지 않은 것으로 판단하였음.\n· (물분무소화설비 사용기준 불명확) 물분무소화설비의 수동작동 기준이 ‘대\n형화재등 필요시’로 모호하게 제시(\n(화재방호계통)의 6.3항 특별"
        },
        {
          "para_id": "ROOT-004-p033-05",
          "header": "[ROOT-004-p033-05] (PDF 33쪽 · 인쇄 29쪽 · §3.3.1)",
          "quote": "운전)되어, 명확한 사용기준이 필요함.\n※ 당시 연기감지기에 의해 작동하는 스위치기어룸 물분무소화설비 소화수는 분사되지\n않았음. 스위치기어룸 물분무소화설비는 오작동에 의한 소화수분무를 방지하기 위\n해",
          "paragraph_text": "운전)되어, 명확한 사용기준이 필요함.\n※ 당시 연기감지기에 의해 작동하는 스위치기어룸 물분무소화설비 소화수는 분사되지\n않았음. 스위치기어룸 물분무소화설비는 오작동에 의한 소화수분무를 방지하기 위\n해"
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-004-p036-04",
          "header": "[ROOT-004-p036-04] (PDF 36쪽 · 인쇄 32쪽 · §3.3.2)",
          "quote": "· 물분무소화설비는 오작동으로 인한 발전소 전원상실 방지를 위해 자동작동\n되지 않도록 관련 격리밸브를 닫힘상태로 유지하였던 것으로 확인되었음.",
          "paragraph_text": "· 물분무소화설비는 오작동으로 인한 발전소 전원상실 방지를 위해 자동작동\n되지 않도록 관련 격리밸브를 닫힘상태로 유지하였던 것으로 확인되었음."
        },
        {
          "para_id": "ROOT-004-p069-09",
          "header": "[ROOT-004-p069-09] (PDF 69쪽 · 인쇄 65쪽 · §붙임 7)",
          "quote": "※ 소화기 분사 전\n- 차단기#3 내부 : 불꽃 없었음\n- 차단기#5 캐비넷 상부 케이블 : 불꽃 높이 추정 (30cm)\n※ 소화기 분사 후 불꽃은 사라지고 연기만 발생\n※ 소화전을 즉시 사용하지 않은 이유 : (자체소방대장) 연기가 다량 발생하\n였지만 당시 스위치기어룸 내부 조명과 차단기반의 램프가 점등되어 전\n원가압상태인 것으로 파악하고, 소화전을 사용할 경우 인명피해 발생가능\n성을 고려하여 화재의 위치와 크기를 확인한 상태에서 휴대한 소화기를\n우선 사용하여 진압하는 것이 적절한 것으로 판단함. 그 당시 소화전을\n사용해야 했다면 주제어실과 협의했을 것임.\n※ 화재확산 등을 대비하여 대원들에게 소방호스 전개 지시, 준비 완료\n- 65 -",
          "paragraph_text": "※ 소화기 분사 전\n- 차단기#3 내부 : 불꽃 없었음\n- 차단기#5 캐비넷 상부 케이블 : 불꽃 높이 추정 (30cm)\n※ 소화기 분사 후 불꽃은 사라지고 연기만 발생\n※ 소화전을 즉시 사용하지 않은 이유 : (자체소방대장) 연기가 다량 발생하\n였지만 당시 스위치기어룸 내부 조명과 차단기반의 램프가 점등되어 전\n원가압상태인 것으로 파악하고, 소화전을 사용할 경우 인명피해 발생가능\n성을 고려하여 화재의 위치와 크기를 확인한 상태에서 휴대한 소화기를\n우선 사용하여 진압하는 것이 적절한 것으로 판단함. 그 당시 소화전을\n사용해야 했다면 주제어실과 협의했을 것임.\n※ 화재확산 등을 대비하여 대원들에게 소방호스 전개 지시, 준비 완료\n- 65 -"
        }
      ]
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
          "para_id": "ROOT-004-p033-09",
          "header": "[ROOT-004-p033-09] (PDF 33쪽 · 인쇄 29쪽 · §3.3.1)",
          "quote": "규모가 커서 초동 조치가 어려운 경우는 망설이지 말고 신속하게 외부소방\n대에 화재출동을 요청하도록 기술되어 있으나, 스위치기어룸 내부에 다량의\n연기 발생으로 화점 식별 등 초동조치가 어려운 상황임에도 외부소방대 출\n- 29 -",
          "paragraph_text": "규모가 커서 초동 조치가 어려운 경우는 망설이지 말고 신속하게 외부소방\n대에 화재출동을 요청하도록 기술되어 있으나, 스위치기어룸 내부에 다량의\n연기 발생으로 화점 식별 등 초동조치가 어려운 상황임에도 외부소방대 출\n- 29 -"
        },
        {
          "para_id": "ROOT-004-p034-01",
          "header": "[ROOT-004-p034-01] (PDF 34쪽 · 인쇄 30쪽 · §3.3.1)",
          "quote": "동요청이 즉시 수행되지 않았음. 발전부장은 초동/자체 소방대 출동요청\n(12:18)에 의한 화점식별 및 소화기 분사 후 화재 진화 과정을 확인한 후\n외부소방대에 출동을 요청(12:37)하였음.\n- 12:52경부터 외부소방대는 스위치기어룸 입구에서 BUB 모선차단기반 측으로\n유도선을 설치하던 중 스위치기어룸에서 소음이 발생되고 내부 조명이 상실\n되었음을 확인함.\n※ 유도선 설치 중 확인된 스위치기어룸의 소음 발생 및 내부조명 상실은 BUB-11 차\n단기 3상단락 및 13.8kV 등급4전원 BUA 모선전원 상실에 의한 것으로 추정되었음.",
          "paragraph_text": "동요청이 즉시 수행되지 않았음. 발전부장은 초동/자체 소방대 출동요청\n(12:18)에 의한 화점식별 및 소화기 분사 후 화재 진화 과정을 확인한 후\n외부소방대에 출동을 요청(12:37)하였음.\n- 12:52경부터 외부소방대는 스위치기어룸 입구에서 BUB 모선차단기반 측으로\n유도선을 설치하던 중 스위치기어룸에서 소음이 발생되고 내부 조명이 상실\n되었음을 확인함.\n※ 유도선 설치 중 확인된 스위치기어룸의 소음 발생 및 내부조명 상실은 BUB-11 차\n단기 3상단락 및 13.8kV 등급4전원 BUA 모선전원 상실에 의한 것으로 추정되었음."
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-004-p028-05",
          "header": "[ROOT-004-p028-05] (PDF 28쪽 · 인쇄 24쪽 · §3.2.3.2)",
          "quote": "권고되었으나, 3가지 모두 이행되지 않았음.\n※ ②번 대책(Male 접촉부 윤활제 오염 확인 시 제거 및 청소)의 경우 당시에는\n이행되지 않았고, ‘16년 11월 운전경험의 대책으로 이행되었음.",
          "paragraph_text": "권고되었으나, 3가지 모두 이행되지 않았음.\n※ ②번 대책(Male 접촉부 윤활제 오염 확인 시 제거 및 청소)의 경우 당시에는\n이행되지 않았고, ‘16년 11월 운전경험의 대책으로 이행되었음."
        },
        {
          "para_id": "ROOT-004-p029-02",
          "header": "[ROOT-004-p029-02] (PDF 29쪽 · 인쇄 25쪽 · §3.2.3.2)",
          "quote": "도록 재발방지대책이 제시되었으나, 해당 대책이 적절히 검토 및 이행되지 않았음.",
          "paragraph_text": "도록 재발방지대책이 제시되었으나, 해당 대책이 적절히 검토 및 이행되지 않았음."
        },
        {
          "para_id": "ROOT-004-p026-05",
          "header": "[ROOT-004-p026-05] (PDF 26쪽 · 인쇄 22쪽 · §3.2.3.1)",
          "quote": "⑧ 13.8kV 인입차단기 운영관리\n· (차단기 접속부 열화상측정 : 미흡) ‘12년 8월부터 인입차단기 접속부에 대\n한 열화상측정 위치가 잘못 선정되어 측정이 수행되었음. 또한, 고리2호기\n사건(‘22.6.3.) 이후 한수원 내부 자체검토 결과에 따라 열화상측정 지점(차\n단기 Male 접촉부와 Bus 연결부)과 열화상측정 주기(1개월)가 권고되었으나,\n이를 열화상측정 관련 절차에 반영하지 않았음.\n- 22 -",
          "paragraph_text": "⑧ 13.8kV 인입차단기 운영관리\n· (차단기 접속부 열화상측정 : 미흡) ‘12년 8월부터 인입차단기 접속부에 대\n한 열화상측정 위치가 잘못 선정되어 측정이 수행되었음. 또한, 고리2호기\n사건(‘22.6.3.) 이후 한수원 내부 자체검토 결과에 따라 열화상측정 지점(차\n단기 Male 접촉부와 Bus 연결부)과 열화상측정 주기(1개월)가 권고되었으나,\n이를 열화상측정 관련 절차에 반영하지 않았음.\n- 22 -"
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
          "para_id": "ROOT-004-p030-01",
          "header": "[ROOT-004-p030-01] (PDF 30쪽 · 인쇄 26쪽 · §3.2.3.2)",
          "quote": "- (운영개선프로그램 이행 : 미흡) 월성2발 BUA/BUB 인입차단기 접속부 과열\n증상은 인입차단기 분해점검 중(계획예방정비 기간) 확인되었음. 이러한 경\n우, 계획예방정비와 관계없이 운영개선프로그램이 이행되도록 설비고장 통지\n를 발행하였어야 하나, 월성2발 차단기 접속부 과열사례에 대해 통지가 발행\n되지 않고 과열 관련 조치가 계획예방정비 작업오더를 통해서만 처리되었음.\n· 차단기 제작사(",
          "paragraph_text": "- (운영개선프로그램 이행 : 미흡) 월성2발 BUA/BUB 인입차단기 접속부 과열\n증상은 인입차단기 분해점검 중(계획예방정비 기간) 확인되었음. 이러한 경\n우, 계획예방정비와 관계없이 운영개선프로그램이 이행되도록 설비고장 통지\n를 발행하였어야 하나, 월성2발 차단기 접속부 과열사례에 대해 통지가 발행\n되지 않고 과열 관련 조치가 계획예방정비 작업오더를 통해서만 처리되었음.\n· 차단기 제작사("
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
          "para_id": "ROOT-004-p030-03",
          "header": "[ROOT-004-p030-03] (PDF 30쪽 · 인쇄 26쪽 · §3.2.3.2)",
          "quote": "원인분석을 통해 시정조치 및 개선대책을 수립하였고 월성2발은 이중 일부\n조치와 대책을 이행하였으나, 운영개선프로그램이 이행되지 않음에 따라\n조치결과에 대한 유효성평가가 수행되지 않았고, 이로 인해 시정조치 등의\n적절성에 대한 평가가 수행되지 못하였음.\n※ 운영절차서(",
          "paragraph_text": "원인분석을 통해 시정조치 및 개선대책을 수립하였고 월성2발은 이중 일부\n조치와 대책을 이행하였으나, 운영개선프로그램이 이행되지 않음에 따라\n조치결과에 대한 유효성평가가 수행되지 않았고, 이로 인해 시정조치 등의\n적절성에 대한 평가가 수행되지 못하였음.\n※ 운영절차서("
        },
        {
          "para_id": "ROOT-004-p030-05",
          "header": "[ROOT-004-p030-05] (PDF 30쪽 · 인쇄 26쪽 · §3.2.3.2)",
          "quote": "를 발행하고 중요도를 평가하여 1등급으로 결정되는 경우, 근본원인을 분석하\n고 시정조치를 수행한 후, 시정조치 결과에 대한 유효성 평가가 실시됨.",
          "paragraph_text": "를 발행하고 중요도를 평가하여 1등급으로 결정되는 경우, 근본원인을 분석하\n고 시정조치를 수행한 후, 시정조치 결과에 대한 유효성 평가가 실시됨."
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
          "para_id": "ROOT-004-p028-05",
          "header": "[ROOT-004-p028-05] (PDF 28쪽 · 인쇄 24쪽 · §3.2.3.2)",
          "quote": "권고되었으나, 3가지 모두 이행되지 않았음.\n※ ②번 대책(Male 접촉부 윤활제 오염 확인 시 제거 및 청소)의 경우 당시에는\n이행되지 않았고, ‘16년 11월 운전경험의 대책으로 이행되었음.",
          "paragraph_text": "권고되었으나, 3가지 모두 이행되지 않았음.\n※ ②번 대책(Male 접촉부 윤활제 오염 확인 시 제거 및 청소)의 경우 당시에는\n이행되지 않았고, ‘16년 11월 운전경험의 대책으로 이행되었음."
        },
        {
          "para_id": "ROOT-004-p035-08",
          "header": "[ROOT-004-p035-08] (PDF 35쪽 · 인쇄 31쪽 · §3.3.2)",
          "quote": "2) (자체소방대 화재경보 미작동) 금번 월성3호기 화재경보 발생시 월성본부 자\n체소방대 화재수신반에도 화재경보와 경광등이 발생되어야 하나, 사건 발생\n전 화재수신반 모니터(’23.12월)와 경광등(‘24.2~3월경)이 고장나, 자체소방대\n가 발전소 화재경보를 확인할 수 없었음.\n· 자체소방대는 화재수신반 고장정비를 월성본부 시설부에 구두 요청하였으\n나 사건 당시까지 자체소방대 화재수신반은 정비되지 않았으며, 이는 자체\n- 31 -",
          "paragraph_text": "2) (자체소방대 화재경보 미작동) 금번 월성3호기 화재경보 발생시 월성본부 자\n체소방대 화재수신반에도 화재경보와 경광등이 발생되어야 하나, 사건 발생\n전 화재수신반 모니터(’23.12월)와 경광등(‘24.2~3월경)이 고장나, 자체소방대\n가 발전소 화재경보를 확인할 수 없었음.\n· 자체소방대는 화재수신반 고장정비를 월성본부 시설부에 구두 요청하였으\n나 사건 당시까지 자체소방대 화재수신반은 정비되지 않았으며, 이는 자체\n- 31 -"
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-004-p043-04",
          "header": "[ROOT-004-p043-04] (PDF 43쪽 · 인쇄 39쪽 · §3.5.2)",
          "quote": "⇒ KINS 사건조사팀은 현장입회 및 정비/시험 수행기록 검토를 통해, 화재에 직\n접 영향을 받은 BUB 모선 차단기반, BUB 모선 상부 케이블, 관련 케이블트\n레이 등에 대한 교체정비 및 성능 점검이 수행되어 화재로 인한 관련설비 복\n구조치가 완료되었음을 확인하였다.\n- 39 -",
          "paragraph_text": "⇒ KINS 사건조사팀은 현장입회 및 정비/시험 수행기록 검토를 통해, 화재에 직\n접 영향을 받은 BUB 모선 차단기반, BUB 모선 상부 케이블, 관련 케이블트\n레이 등에 대한 교체정비 및 성능 점검이 수행되어 화재로 인한 관련설비 복\n구조치가 완료되었음을 확인하였다.\n- 39 -"
        }
      ]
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
          "para_id": "ROOT-004-p022-01",
          "header": "[ROOT-004-p022-01] (PDF 22쪽 · 인쇄 18쪽 · §3.2.3.1)",
          "quote": "· 월성4호기 BUA-05, BUB-05와 동일하게 상업운전(‘98년 07월, ‘99년 10월)\n이후 월성3호기 BUB-05의 차단기반 Male은 금번 사건 발생 전까지 육안점\n검 및 주기교체 등 Male 접촉부에 대한 건전성 점검이 수행되지 않고 사용\n되어 접속부 과열 발생에 기여하였던 것으로 평가되었음.\n※ 월성3호기 BUA-05 차단기의 경우, Male 접촉부가 ‘12년 4월(과열 증상)과 ‘17년\n4월(안전사고)에 2회 교체되었고 타 인입차단기에 비해 접속부 정렬상태도 양호\n하게 유지되었음. 현장점검 결과 BUA-05 차단기의 튤립과 Male의 표면상태는 상\n대적으로 양호하고 Male 체결부의 체결토크도 기준치(\n)를 초과한 것으로\n확인되었음.",
          "paragraph_text": "· 월성4호기 BUA-05, BUB-05와 동일하게 상업운전(‘98년 07월, ‘99년 10월)\n이후 월성3호기 BUB-05의 차단기반 Male은 금번 사건 발생 전까지 육안점\n검 및 주기교체 등 Male 접촉부에 대한 건전성 점검이 수행되지 않고 사용\n되어 접속부 과열 발생에 기여하였던 것으로 평가되었음.\n※ 월성3호기 BUA-05 차단기의 경우, Male 접촉부가 ‘12년 4월(과열 증상)과 ‘17년\n4월(안전사고)에 2회 교체되었고 타 인입차단기에 비해 접속부 정렬상태도 양호\n하게 유지되었음. 현장점검 결과 BUA-05 차단기의 튤립과 Male의 표면상태는 상\n대적으로 양호하고 Male 체결부의 체결토크도 기준치(\n)를 초과한 것으로\n확인되었음."
        },
        {
          "para_id": "ROOT-004-p031-03",
          "header": "[ROOT-004-p031-03] (PDF 31쪽 · 인쇄 27쪽 · §3.2.3.3)",
          "quote": "⇒ KINS 사건조사팀 검토 결과, 원전운영자가 월성3호기 BUB-05 차단기와 유사\n조건에서 운전되는 월성2,3,4호기의 BUA/BUB 모선 인입차단기의 정렬상태,\n접속부 표면상태, 정비이력, 및 과거 차단기 과열 운전경험 조치적절성에 대해\n평가한 결과 등에 근거하여, 다양한 원인 요소 중 월성3호기 BUB-05 차단기\n가 정렬상태가 불량한 상태로 장기간 운전됨에 따라 발생된 과열증상으로 차\n단기 접속부의 표면상태가 열화되었으나, 과거 차단기 과열 사례의 개선조치\n로 제안된 육안점검 등 Male 접촉부 표면상태 관리가 적절히 이행되지 않았\n고 수행한 조치의 적절성이 평가되지 않았던 부분이 본 사건의 발생에 가장\n크게 기여한 것으로 판단한다. 이에 따라 원전운영자에게 분석을 통해 도출된\n원인요소에 대한 재발방지대책을 수립하도록 요구하였다.",
          "paragraph_text": "⇒ KINS 사건조사팀 검토 결과, 원전운영자가 월성3호기 BUB-05 차단기와 유사\n조건에서 운전되는 월성2,3,4호기의 BUA/BUB 모선 인입차단기의 정렬상태,\n접속부 표면상태, 정비이력, 및 과거 차단기 과열 운전경험 조치적절성에 대해\n평가한 결과 등에 근거하여, 다양한 원인 요소 중 월성3호기 BUB-05 차단기\n가 정렬상태가 불량한 상태로 장기간 운전됨에 따라 발생된 과열증상으로 차\n단기 접속부의 표면상태가 열화되었으나, 과거 차단기 과열 사례의 개선조치\n로 제안된 육안점검 등 Male 접촉부 표면상태 관리가 적절히 이행되지 않았\n고 수행한 조치의 적절성이 평가되지 않았던 부분이 본 사건의 발생에 가장\n크게 기여한 것으로 판단한다. 이에 따라 원전운영자에게 분석을 통해 도출된\n원인요소에 대한 재발방지대책을 수립하도록 요구하였다."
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
          "para_id": "ROOT-004-p019-03",
          "header": "[ROOT-004-p019-03] (PDF 19쪽 · 인쇄 15쪽 · §3.2.3.1)",
          "quote": "편차를 기준치 이내로 조절하였음. 하지만, 좌우방향의 정렬편차에 대해서는\n초과가 확인되더라도 해당 편차가 해소되지 않았음.\n· 사건 직전 수행된 차단기 정렬상태 점검결과 확인 결과, 좌우방향 정렬편차\n는 최대 4.3mm로 기준치를 초과함. 추가로 과거 월성3호기 13.8kV BUB 모\n선 인입차단기 정렬상태 측정기록을 검토한 결과, 6개 접속부의 상하방향\n정렬상태는 모두\n이내이나, 좌우방향 정렬편차 중 상당수는\n를",
          "paragraph_text": "편차를 기준치 이내로 조절하였음. 하지만, 좌우방향의 정렬편차에 대해서는\n초과가 확인되더라도 해당 편차가 해소되지 않았음.\n· 사건 직전 수행된 차단기 정렬상태 점검결과 확인 결과, 좌우방향 정렬편차\n는 최대 4.3mm로 기준치를 초과함. 추가로 과거 월성3호기 13.8kV BUB 모\n선 인입차단기 정렬상태 측정기록을 검토한 결과, 6개 접속부의 상하방향\n정렬상태는 모두\n이내이나, 좌우방향 정렬편차 중 상당수는\n를"
        },
        {
          "para_id": "ROOT-004-p020-01",
          "header": "[ROOT-004-p020-01] (PDF 20쪽 · 인쇄 16쪽 · §3.2.3.1)",
          "quote": "· 원전운영자는 상하방향 편차의 경우 월성2발 현장에서 직접 조정이 가능하여\n이를 해소하였으나, 제작사(\n)를 통해서만 조정이 가능한 좌우방",
          "paragraph_text": "· 원전운영자는 상하방향 편차의 경우 월성2발 현장에서 직접 조정이 가능하여\n이를 해소하였으나, 제작사(\n)를 통해서만 조정이 가능한 좌우방"
        },
        {
          "para_id": "ROOT-004-p020-02",
          "header": "[ROOT-004-p020-02] (PDF 20쪽 · 인쇄 16쪽 · §3.2.3.1)",
          "quote": "향 편차는 기준치를 초과하더라도 해소하지 않고 인입차단기를 사용하였음.\n※ 정비절차서(13.8 kV 인입차단기 배전반 접속부 점검,\n)",
          "paragraph_text": "향 편차는 기준치를 초과하더라도 해소하지 않고 인입차단기를 사용하였음.\n※ 정비절차서(13.8 kV 인입차단기 배전반 접속부 점검,\n)"
        }
      ],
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
          "para_id": "ROOT-004-p026-01",
          "header": "[ROOT-004-p026-01] (PDF 26쪽 · 인쇄 22쪽 · §3.2.3.1)",
          "quote": "원인분석 결과에 따른 개선안으로 ’접속부 온도 감소를 위한 차단기 부품 개선‘, ’\n차단기 접속부 정렬상태 확인‘, ’접속부 그리스정비 주기 변경‘, ’Male 접촉부 표\n면청소‘가 제시되었음.\n※ 원전운영자는 운전 중인 차단기에 고장 등이 발생하면 이를 순환품으로 교체하여\n운전하고 있음. 하지만, 순환품을 포함한 차단기 사용에 대한 이력이 미흡하게 관\n리됨에 따라, 현재 사용되는 차단기의 과거 운전 및 정비 등 관리이력을 파악하\n기 어려워 이에 대한 개선이 필요함.\n차단기\n날짜\n’12.04.08.\n3\nBUA-05\n호\n기\nBUB-05\nBUA-05\n4\n호\n기\nBUB-05\n정비사유\nMale 탄화\n정비내용\n· Male 접촉부 6개 교체\n튤립 변색(검정)\n· 차단기 교체\n’17.04.25.\n’19.09.06.\n튤립접속부 변색\n개선 차단기 투입",
          "paragraph_text": "원인분석 결과에 따른 개선안으로 ’접속부 온도 감소를 위한 차단기 부품 개선‘, ’\n차단기 접속부 정렬상태 확인‘, ’접속부 그리스정비 주기 변경‘, ’Male 접촉부 표\n면청소‘가 제시되었음.\n※ 원전운영자는 운전 중인 차단기에 고장 등이 발생하면 이를 순환품으로 교체하여\n운전하고 있음. 하지만, 순환품을 포함한 차단기 사용에 대한 이력이 미흡하게 관\n리됨에 따라, 현재 사용되는 차단기의 과거 운전 및 정비 등 관리이력을 파악하\n기 어려워 이에 대한 개선이 필요함.\n차단기\n날짜\n’12.04.08.\n3\nBUA-05\n호\n기\nBUB-05\nBUA-05\n4\n호\n기\nBUB-05\n정비사유\nMale 탄화\n정비내용\n· Male 접촉부 6개 교체\n튤립 변색(검정)\n· 차단기 교체\n’17.04.25.\n’19.09.06.\n튤립접속부 변색\n개선 차단기 투입"
        },
        {
          "para_id": "ROOT-004-p029-04",
          "header": "[ROOT-004-p029-04] (PDF 29쪽 · 인쇄 25쪽 · §3.2.3.2)",
          "quote": "로 개선하도록 권고되었음. 하지만, 관련 정비절차서(13.8kV/4.16kV 차단기\n점검(VCB),\n))에 해당 내용이 반영되지 않았음.\n℃~",
          "paragraph_text": "로 개선하도록 권고되었음. 하지만, 관련 정비절차서(13.8kV/4.16kV 차단기\n점검(VCB),\n))에 해당 내용이 반영되지 않았음.\n℃~"
        },
        {
          "para_id": "ROOT-004-p026-05",
          "header": "[ROOT-004-p026-05] (PDF 26쪽 · 인쇄 22쪽 · §3.2.3.1)",
          "quote": "⑧ 13.8kV 인입차단기 운영관리\n· (차단기 접속부 열화상측정 : 미흡) ‘12년 8월부터 인입차단기 접속부에 대\n한 열화상측정 위치가 잘못 선정되어 측정이 수행되었음. 또한, 고리2호기\n사건(‘22.6.3.) 이후 한수원 내부 자체검토 결과에 따라 열화상측정 지점(차\n단기 Male 접촉부와 Bus 연결부)과 열화상측정 주기(1개월)가 권고되었으나,\n이를 열화상측정 관련 절차에 반영하지 않았음.\n- 22 -",
          "paragraph_text": "⑧ 13.8kV 인입차단기 운영관리\n· (차단기 접속부 열화상측정 : 미흡) ‘12년 8월부터 인입차단기 접속부에 대\n한 열화상측정 위치가 잘못 선정되어 측정이 수행되었음. 또한, 고리2호기\n사건(‘22.6.3.) 이후 한수원 내부 자체검토 결과에 따라 열화상측정 지점(차\n단기 Male 접촉부와 Bus 연결부)과 열화상측정 주기(1개월)가 권고되었으나,\n이를 열화상측정 관련 절차에 반영하지 않았음.\n- 22 -"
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
          "para_id": "ROOT-004-p035-05",
          "header": "[ROOT-004-p035-05] (PDF 35쪽 · 인쇄 31쪽 · §3.3.2)",
          "quote": "(작업계획서 작성) 절차에 따라 작업계획서 작성 후 이에 따라 주경종\n결선 해제 및 복구를 수행하도록 관리되어야 하나 해당 조치가 이행되지\n않았음.\n※ 23년 11월 이후, 원전운영자는 화재감지기 오동작으로 인한 경보 다수 발생, 배연\n설비통합시험(",
          "paragraph_text": "(작업계획서 작성) 절차에 따라 작업계획서 작성 후 이에 따라 주경종\n결선 해제 및 복구를 수행하도록 관리되어야 하나 해당 조치가 이행되지\n않았음.\n※ 23년 11월 이후, 원전운영자는 화재감지기 오동작으로 인한 경보 다수 발생, 배연\n설비통합시험("
        },
        {
          "para_id": "ROOT-004-p030-01",
          "header": "[ROOT-004-p030-01] (PDF 30쪽 · 인쇄 26쪽 · §3.2.3.2)",
          "quote": "- (운영개선프로그램 이행 : 미흡) 월성2발 BUA/BUB 인입차단기 접속부 과열\n증상은 인입차단기 분해점검 중(계획예방정비 기간) 확인되었음. 이러한 경\n우, 계획예방정비와 관계없이 운영개선프로그램이 이행되도록 설비고장 통지\n를 발행하였어야 하나, 월성2발 차단기 접속부 과열사례에 대해 통지가 발행\n되지 않고 과열 관련 조치가 계획예방정비 작업오더를 통해서만 처리되었음.\n· 차단기 제작사(",
          "paragraph_text": "- (운영개선프로그램 이행 : 미흡) 월성2발 BUA/BUB 인입차단기 접속부 과열\n증상은 인입차단기 분해점검 중(계획예방정비 기간) 확인되었음. 이러한 경\n우, 계획예방정비와 관계없이 운영개선프로그램이 이행되도록 설비고장 통지\n를 발행하였어야 하나, 월성2발 차단기 접속부 과열사례에 대해 통지가 발행\n되지 않고 과열 관련 조치가 계획예방정비 작업오더를 통해서만 처리되었음.\n· 차단기 제작사("
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-004-p036-04",
          "header": "[ROOT-004-p036-04] (PDF 36쪽 · 인쇄 32쪽 · §3.3.2)",
          "quote": "· 물분무소화설비는 오작동으로 인한 발전소 전원상실 방지를 위해 자동작동\n되지 않도록 관련 격리밸브를 닫힘상태로 유지하였던 것으로 확인되었음.",
          "paragraph_text": "· 물분무소화설비는 오작동으로 인한 발전소 전원상실 방지를 위해 자동작동\n되지 않도록 관련 격리밸브를 닫힘상태로 유지하였던 것으로 확인되었음."
        }
      ]
    }
  ]
}
```
