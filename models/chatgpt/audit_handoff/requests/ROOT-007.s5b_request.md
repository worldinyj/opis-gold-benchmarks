# ROOT-007 감사 전달 안내

이 파일 하나에 정본 감사 프롬프트, 출력 스키마, 해당 사건의 블라인드 입력이 모두 포함되어 있습니다.
ChatGPT 이외의 모델을 사용하는 새 대화에서 이 파일 하나만 전달하세요. 해당 사건을 독립 분석했던 기존 대화는 사용하지 마세요.

결과는 아래 출력 스키마의 JSON 객체 하나로 작성하고 파일명을 **ROOT-007.s5b_audit.json**으로 저장해 주세요.
최상위 필드는 `auditor_mode`, `items` 두 개입니다. `case_id`, `model`, `s5a_deterministic` 또는 `s5b_blind_audit` 감싸기를 추가하지 않습니다.
파일명으로 사건을 식별합니다. `auditor_mode`에는 실제 감사 모델명과 독립 블라인드 감사임을 적습니다.
입력 속성 **25개**를 제공 순서대로 빠짐없이 반환하고 `original_decision`은 입력 `decision`을 그대로 복사합니다.
기존 판정의 유지 여부는 `suggested_decision`과 `route`에 기록하세요. 원저자의 사유는 제공되지 않으므로 그 의도를 추정해 사실처럼 쓰지 않습니다.
부분 응답이나 잘린 JSON을 완성 결과로 제출하지 마세요. 결과를 나눠 작성해야 했다면 같은 사건의 항목을 모두 모아 한 JSON으로 완성해 반환하세요.
감사 결과가 모두 pass여도 전문가 승인·배포 상태는 `approved=false`, `can_ship=false`로 유지됩니다. 이 두 상태는 관리 정보이며 반환 스키마 밖의 키로 추가하지 않습니다.

이후 내용은 기존 전달 파일에서 가져온 정본 지침·스키마·블라인드 입력입니다.

# ROOT-007 독립 블라인드 감사 요청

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
  "case_id": "ROOT-007",
  "model": "chatgpt",
  "blind_policy": "original reason and cause_ids intentionally stripped",
  "item_count": 25,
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
          "para_id": "ROOT-007-p012-02",
          "header": "[ROOT-007-p012-02] (PDF 12쪽 · 인쇄 10쪽 · §2.2)",
          "quote": "○ (유사사건 재발방지대책 유효성 검토) 원전운영자는 2차례 사건에 대한 재발\n방지대책을 이행하였음에도 불구하고 동일한 사건사례가 발생함에 따라, 당\n시 수립한 재발방지대책의 유효성을 평가하였다.\n- (조립형 종단접속부 미적용) ‘11년 고리3호기 사건의 재발방지대책 수립\n시 조립형 종단접속부는 원전에서 사용한 경험이 없었기 때문에 신뢰성\n검증 미확보로 재발방지대책에 적용하지 못하였음. 당시 한국전력에서는\n열수축형에서 조립형 종단접속부로 전환하고 있었으나 원전운영자는 유사\n업계 전체를 검토하지 못하고 원전산업계만 검토를 수행하였음.\n: ‘13년 고리1호기 재발방지대책 중 ‘여자변압기 연결선로 접속부 개선’\n적용 시 케이블 성능점검 후 불만족시에만 교체하도록 대책이 수립됨에\n따라, 고리3호기는 케이블 성능점검이 만족되어 조립형 종단접속부로 개\n선하지 않고 기존 열수축형 종단접속부를 계속 사용하게 되었음.\n- (재발방지대책에 부분방전시험 누락) 부분방전시험의 주기적인 수행이 재\n발방지대책에 포함되었어야 하나, 고리3호기 및 고리1호기 사건 당시에는\n1회성 점검만 수행하고 완료하였음. 사건 당시 유전정접 시험으로 건전성\n확인이 충분히 가능할 것으로 판단하여 주기적인 부분방전시험이 재발방\n- 10 -",
          "paragraph_text": "○ (유사사건 재발방지대책 유효성 검토) 원전운영자는 2차례 사건에 대한 재발\n방지대책을 이행하였음에도 불구하고 동일한 사건사례가 발생함에 따라, 당\n시 수립한 재발방지대책의 유효성을 평가하였다.\n- (조립형 종단접속부 미적용) ‘11년 고리3호기 사건의 재발방지대책 수립\n시 조립형 종단접속부는 원전에서 사용한 경험이 없었기 때문에 신뢰성\n검증 미확보로 재발방지대책에 적용하지 못하였음. 당시 한국전력에서는\n열수축형에서 조립형 종단접속부로 전환하고 있었으나 원전운영자는 유사\n업계 전체를 검토하지 못하고 원전산업계만 검토를 수행하였음.\n: ‘13년 고리1호기 재발방지대책 중 ‘여자변압기 연결선로 접속부 개선’\n적용 시 케이블 성능점검 후 불만족시에만 교체하도록 대책이 수립됨에\n따라, 고리3호기는 케이블 성능점검이 만족되어 조립형 종단접속부로 개\n선하지 않고 기존 열수축형 종단접속부를 계속 사용하게 되었음.\n- (재발방지대책에 부분방전시험 누락) 부분방전시험의 주기적인 수행이 재\n발방지대책에 포함되었어야 하나, 고리3호기 및 고리1호기 사건 당시에는\n1회성 점검만 수행하고 완료하였음. 사건 당시 유전정접 시험으로 건전성\n확인이 충분히 가능할 것으로 판단하여 주기적인 부분방전시험이 재발방\n- 10 -"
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
          "para_id": "ROOT-007-p011-04",
          "header": "[ROOT-007-p011-04] (PDF 11쪽 · 인쇄 9쪽 · §2.2)",
          "quote": "○ 국내 원전 유사사건 경험사례 검토결과, 동일 호기인 고리3호기(2011년)와\n고리1호기(2013년)에 유사 고장사례가 발생하였음을 확인하였다. (붙임 6)\n- (고리3호기, ‘11.12.14) 고리3호기 전출력 정상운전 중, 여자변압기 C상 고\n압측 케이블 접속부에서 절연파괴가 발생하여, 원자로가 정지된 사건임.\n당시 고장원인은 ‘마스틱 테이프 미부착’ 및 ‘열수축튜브 가열 불량’인 것\n으로 파악되었음. 전력케이블 종단접속 시공 지침(‘12.1월)은 재가동 이후\n에 개발되었으므로 재가동 전에 수행한 손상 케이블 교체(‘11.12월) 시에는\n적용되지 않았음을 확인함.\n- (고리1호기, ‘13.11.28) 고리1호기 전출력 정상운전 중, 여자변압기 A상 고\n압측 케이블 접속부에서 절연파괴가 발생하여, 원자로가 정지된 사건임.\n당시 고장원인은 ‘절연체 표면 흠집’ 및 ‘열수축튜브 가열 불량’인 것으로\n파악되었음.\n- 과거 유사사건 경험사례 2건과 이번 고장사례 간의 구체적인 고장원인에\n서는 일부 차이가 있으나, 열수축튜브 종단접속부 시공 불량이라는 공통적\n인 고장원인이 존재함을 확인함.",
          "paragraph_text": "○ 국내 원전 유사사건 경험사례 검토결과, 동일 호기인 고리3호기(2011년)와\n고리1호기(2013년)에 유사 고장사례가 발생하였음을 확인하였다. (붙임 6)\n- (고리3호기, ‘11.12.14) 고리3호기 전출력 정상운전 중, 여자변압기 C상 고\n압측 케이블 접속부에서 절연파괴가 발생하여, 원자로가 정지된 사건임.\n당시 고장원인은 ‘마스틱 테이프 미부착’ 및 ‘열수축튜브 가열 불량’인 것\n으로 파악되었음. 전력케이블 종단접속 시공 지침(‘12.1월)은 재가동 이후\n에 개발되었으므로 재가동 전에 수행한 손상 케이블 교체(‘11.12월) 시에는\n적용되지 않았음을 확인함.\n- (고리1호기, ‘13.11.28) 고리1호기 전출력 정상운전 중, 여자변압기 A상 고\n압측 케이블 접속부에서 절연파괴가 발생하여, 원자로가 정지된 사건임.\n당시 고장원인은 ‘절연체 표면 흠집’ 및 ‘열수축튜브 가열 불량’인 것으로\n파악되었음.\n- 과거 유사사건 경험사례 2건과 이번 고장사례 간의 구체적인 고장원인에\n서는 일부 차이가 있으나, 열수축튜브 종단접속부 시공 불량이라는 공통적\n인 고장원인이 존재함을 확인함."
        },
        {
          "para_id": "ROOT-007-p012-02",
          "header": "[ROOT-007-p012-02] (PDF 12쪽 · 인쇄 10쪽 · §2.2)",
          "quote": "○ (유사사건 재발방지대책 유효성 검토) 원전운영자는 2차례 사건에 대한 재발\n방지대책을 이행하였음에도 불구하고 동일한 사건사례가 발생함에 따라, 당\n시 수립한 재발방지대책의 유효성을 평가하였다.\n- (조립형 종단접속부 미적용) ‘11년 고리3호기 사건의 재발방지대책 수립\n시 조립형 종단접속부는 원전에서 사용한 경험이 없었기 때문에 신뢰성\n검증 미확보로 재발방지대책에 적용하지 못하였음. 당시 한국전력에서는\n열수축형에서 조립형 종단접속부로 전환하고 있었으나 원전운영자는 유사\n업계 전체를 검토하지 못하고 원전산업계만 검토를 수행하였음.\n: ‘13년 고리1호기 재발방지대책 중 ‘여자변압기 연결선로 접속부 개선’\n적용 시 케이블 성능점검 후 불만족시에만 교체하도록 대책이 수립됨에\n따라, 고리3호기는 케이블 성능점검이 만족되어 조립형 종단접속부로 개\n선하지 않고 기존 열수축형 종단접속부를 계속 사용하게 되었음.\n- (재발방지대책에 부분방전시험 누락) 부분방전시험의 주기적인 수행이 재\n발방지대책에 포함되었어야 하나, 고리3호기 및 고리1호기 사건 당시에는\n1회성 점검만 수행하고 완료하였음. 사건 당시 유전정접 시험으로 건전성\n확인이 충분히 가능할 것으로 판단하여 주기적인 부분방전시험이 재발방\n- 10 -",
          "paragraph_text": "○ (유사사건 재발방지대책 유효성 검토) 원전운영자는 2차례 사건에 대한 재발\n방지대책을 이행하였음에도 불구하고 동일한 사건사례가 발생함에 따라, 당\n시 수립한 재발방지대책의 유효성을 평가하였다.\n- (조립형 종단접속부 미적용) ‘11년 고리3호기 사건의 재발방지대책 수립\n시 조립형 종단접속부는 원전에서 사용한 경험이 없었기 때문에 신뢰성\n검증 미확보로 재발방지대책에 적용하지 못하였음. 당시 한국전력에서는\n열수축형에서 조립형 종단접속부로 전환하고 있었으나 원전운영자는 유사\n업계 전체를 검토하지 못하고 원전산업계만 검토를 수행하였음.\n: ‘13년 고리1호기 재발방지대책 중 ‘여자변압기 연결선로 접속부 개선’\n적용 시 케이블 성능점검 후 불만족시에만 교체하도록 대책이 수립됨에\n따라, 고리3호기는 케이블 성능점검이 만족되어 조립형 종단접속부로 개\n선하지 않고 기존 열수축형 종단접속부를 계속 사용하게 되었음.\n- (재발방지대책에 부분방전시험 누락) 부분방전시험의 주기적인 수행이 재\n발방지대책에 포함되었어야 하나, 고리3호기 및 고리1호기 사건 당시에는\n1회성 점검만 수행하고 완료하였음. 사건 당시 유전정접 시험으로 건전성\n확인이 충분히 가능할 것으로 판단하여 주기적인 부분방전시험이 재발방\n- 10 -"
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
      "decision": "weak",
      "basis": "n/a",
      "evidence_level": "stated",
      "confidence": "medium",
      "evidence": [
        {
          "para_id": "ROOT-007-p012-02",
          "header": "[ROOT-007-p012-02] (PDF 12쪽 · 인쇄 10쪽 · §2.2)",
          "quote": "○ (유사사건 재발방지대책 유효성 검토) 원전운영자는 2차례 사건에 대한 재발\n방지대책을 이행하였음에도 불구하고 동일한 사건사례가 발생함에 따라, 당\n시 수립한 재발방지대책의 유효성을 평가하였다.\n- (조립형 종단접속부 미적용) ‘11년 고리3호기 사건의 재발방지대책 수립\n시 조립형 종단접속부는 원전에서 사용한 경험이 없었기 때문에 신뢰성\n검증 미확보로 재발방지대책에 적용하지 못하였음. 당시 한국전력에서는\n열수축형에서 조립형 종단접속부로 전환하고 있었으나 원전운영자는 유사\n업계 전체를 검토하지 못하고 원전산업계만 검토를 수행하였음.\n: ‘13년 고리1호기 재발방지대책 중 ‘여자변압기 연결선로 접속부 개선’\n적용 시 케이블 성능점검 후 불만족시에만 교체하도록 대책이 수립됨에\n따라, 고리3호기는 케이블 성능점검이 만족되어 조립형 종단접속부로 개\n선하지 않고 기존 열수축형 종단접속부를 계속 사용하게 되었음.\n- (재발방지대책에 부분방전시험 누락) 부분방전시험의 주기적인 수행이 재\n발방지대책에 포함되었어야 하나, 고리3호기 및 고리1호기 사건 당시에는\n1회성 점검만 수행하고 완료하였음. 사건 당시 유전정접 시험으로 건전성\n확인이 충분히 가능할 것으로 판단하여 주기적인 부분방전시험이 재발방\n- 10 -",
          "paragraph_text": "○ (유사사건 재발방지대책 유효성 검토) 원전운영자는 2차례 사건에 대한 재발\n방지대책을 이행하였음에도 불구하고 동일한 사건사례가 발생함에 따라, 당\n시 수립한 재발방지대책의 유효성을 평가하였다.\n- (조립형 종단접속부 미적용) ‘11년 고리3호기 사건의 재발방지대책 수립\n시 조립형 종단접속부는 원전에서 사용한 경험이 없었기 때문에 신뢰성\n검증 미확보로 재발방지대책에 적용하지 못하였음. 당시 한국전력에서는\n열수축형에서 조립형 종단접속부로 전환하고 있었으나 원전운영자는 유사\n업계 전체를 검토하지 못하고 원전산업계만 검토를 수행하였음.\n: ‘13년 고리1호기 재발방지대책 중 ‘여자변압기 연결선로 접속부 개선’\n적용 시 케이블 성능점검 후 불만족시에만 교체하도록 대책이 수립됨에\n따라, 고리3호기는 케이블 성능점검이 만족되어 조립형 종단접속부로 개\n선하지 않고 기존 열수축형 종단접속부를 계속 사용하게 되었음.\n- (재발방지대책에 부분방전시험 누락) 부분방전시험의 주기적인 수행이 재\n발방지대책에 포함되었어야 하나, 고리3호기 및 고리1호기 사건 당시에는\n1회성 점검만 수행하고 완료하였음. 사건 당시 유전정접 시험으로 건전성\n확인이 충분히 가능할 것으로 판단하여 주기적인 부분방전시험이 재발방\n- 10 -"
        }
      ],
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
          "para_id": "ROOT-007-p012-02",
          "header": "[ROOT-007-p012-02] (PDF 12쪽 · 인쇄 10쪽 · §2.2)",
          "quote": "○ (유사사건 재발방지대책 유효성 검토) 원전운영자는 2차례 사건에 대한 재발\n방지대책을 이행하였음에도 불구하고 동일한 사건사례가 발생함에 따라, 당\n시 수립한 재발방지대책의 유효성을 평가하였다.\n- (조립형 종단접속부 미적용) ‘11년 고리3호기 사건의 재발방지대책 수립\n시 조립형 종단접속부는 원전에서 사용한 경험이 없었기 때문에 신뢰성\n검증 미확보로 재발방지대책에 적용하지 못하였음. 당시 한국전력에서는\n열수축형에서 조립형 종단접속부로 전환하고 있었으나 원전운영자는 유사\n업계 전체를 검토하지 못하고 원전산업계만 검토를 수행하였음.\n: ‘13년 고리1호기 재발방지대책 중 ‘여자변압기 연결선로 접속부 개선’\n적용 시 케이블 성능점검 후 불만족시에만 교체하도록 대책이 수립됨에\n따라, 고리3호기는 케이블 성능점검이 만족되어 조립형 종단접속부로 개\n선하지 않고 기존 열수축형 종단접속부를 계속 사용하게 되었음.\n- (재발방지대책에 부분방전시험 누락) 부분방전시험의 주기적인 수행이 재\n발방지대책에 포함되었어야 하나, 고리3호기 및 고리1호기 사건 당시에는\n1회성 점검만 수행하고 완료하였음. 사건 당시 유전정접 시험으로 건전성\n확인이 충분히 가능할 것으로 판단하여 주기적인 부분방전시험이 재발방\n- 10 -",
          "paragraph_text": "○ (유사사건 재발방지대책 유효성 검토) 원전운영자는 2차례 사건에 대한 재발\n방지대책을 이행하였음에도 불구하고 동일한 사건사례가 발생함에 따라, 당\n시 수립한 재발방지대책의 유효성을 평가하였다.\n- (조립형 종단접속부 미적용) ‘11년 고리3호기 사건의 재발방지대책 수립\n시 조립형 종단접속부는 원전에서 사용한 경험이 없었기 때문에 신뢰성\n검증 미확보로 재발방지대책에 적용하지 못하였음. 당시 한국전력에서는\n열수축형에서 조립형 종단접속부로 전환하고 있었으나 원전운영자는 유사\n업계 전체를 검토하지 못하고 원전산업계만 검토를 수행하였음.\n: ‘13년 고리1호기 재발방지대책 중 ‘여자변압기 연결선로 접속부 개선’\n적용 시 케이블 성능점검 후 불만족시에만 교체하도록 대책이 수립됨에\n따라, 고리3호기는 케이블 성능점검이 만족되어 조립형 종단접속부로 개\n선하지 않고 기존 열수축형 종단접속부를 계속 사용하게 되었음.\n- (재발방지대책에 부분방전시험 누락) 부분방전시험의 주기적인 수행이 재\n발방지대책에 포함되었어야 하나, 고리3호기 및 고리1호기 사건 당시에는\n1회성 점검만 수행하고 완료하였음. 사건 당시 유전정접 시험으로 건전성\n확인이 충분히 가능할 것으로 판단하여 주기적인 부분방전시험이 재발방\n- 10 -"
        }
      ],
      "counter_evidence": [
        {
          "para_id": "ROOT-007-p014-02",
          "header": "[ROOT-007-p014-02] (PDF 14쪽 · 인쇄 12쪽 · §3.2)",
          "quote": "⇒ 사건조사팀은 원전운영자가 제시한 고압케이블 종단접속부 시공방식, 시공\n품질, 시공 후 건전성 시험결과 등을 검토한 결과, 이번 사건의 원인인 ‘열\n수축튜브 가열 불량’을 배제할 수 있는 조립형 종단접속부를 적용한 것은\n타당한 것으로 판단한다. 또한, 기존 운전경험이 반영된 시공절차를 사용하\n는 등 시공 품질을 확보하기 위한 조치를 실시하였고, 시공 후 건전성 시험\n결과가 판정기준을 만족하였으므로 이번 사건의 원인에 해당되는 고압케이\n블 종단접속부 교체 시공은 적절한 것으로 확인하였다.\n3.3",
          "paragraph_text": "⇒ 사건조사팀은 원전운영자가 제시한 고압케이블 종단접속부 시공방식, 시공\n품질, 시공 후 건전성 시험결과 등을 검토한 결과, 이번 사건의 원인인 ‘열\n수축튜브 가열 불량’을 배제할 수 있는 조립형 종단접속부를 적용한 것은\n타당한 것으로 판단한다. 또한, 기존 운전경험이 반영된 시공절차를 사용하\n는 등 시공 품질을 확보하기 위한 조치를 실시하였고, 시공 후 건전성 시험\n결과가 판정기준을 만족하였으므로 이번 사건의 원인에 해당되는 고압케이\n블 종단접속부 교체 시공은 적절한 것으로 확인하였다.\n3.3"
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
          "para_id": "ROOT-007-p010-03",
          "header": "[ROOT-007-p010-03] (PDF 10쪽 · 인쇄 8쪽 · §2.2)",
          "quote": "○ 종단접속부를 포함한 고압케이블에 대한 건전성을 점검하는 방법 중 부분방\n전시험이 케이블의 국부적인 손상을 찾아내는데 가장 유효한 방법으로써 고\n리3호기는 지속적으로 부분방전시험을 수행해 오고 있었으나, 사건 발생 직\n전 계획예방정비(‘21.07월) 기간에는 여자변압기 고압케이블에 대한 부분방전\n시험을 실시하지 않은 것으로 확인하였다.\n- 부분방전시험의 경우, 여자변압기 고압케이블 PMT에 근거하여 계획예방정\n비 기간 중 발전소가 상황에 따라 선택적으로 시험을 할 수 있도록 되어\n있음.\n: 고리3호기는 매주기 부분방전시험을 수행하였으나, 사건 발생 직전 계획\n예방정비 기간에 부분방전시험 수행의 전문인력 미확보 및 PMT 선택적\n적용에 따라 부분방전시험을 미수행 하였음.\n: ‘22.01월부터는 제도 개선(발전정지유발기기(SPV) 대상 PMT 필수적용\n기본계획 2단계 개정)을 통해 고압케이블에 대한 부분방전시험이 필수\n적으로 수행되도록 전파되어 다음 주기 계획예방정비 부터는 시험을 수\n- 8 -",
          "paragraph_text": "○ 종단접속부를 포함한 고압케이블에 대한 건전성을 점검하는 방법 중 부분방\n전시험이 케이블의 국부적인 손상을 찾아내는데 가장 유효한 방법으로써 고\n리3호기는 지속적으로 부분방전시험을 수행해 오고 있었으나, 사건 발생 직\n전 계획예방정비(‘21.07월) 기간에는 여자변압기 고압케이블에 대한 부분방전\n시험을 실시하지 않은 것으로 확인하였다.\n- 부분방전시험의 경우, 여자변압기 고압케이블 PMT에 근거하여 계획예방정\n비 기간 중 발전소가 상황에 따라 선택적으로 시험을 할 수 있도록 되어\n있음.\n: 고리3호기는 매주기 부분방전시험을 수행하였으나, 사건 발생 직전 계획\n예방정비 기간에 부분방전시험 수행의 전문인력 미확보 및 PMT 선택적\n적용에 따라 부분방전시험을 미수행 하였음.\n: ‘22.01월부터는 제도 개선(발전정지유발기기(SPV) 대상 PMT 필수적용\n기본계획 2단계 개정)을 통해 고압케이블에 대한 부분방전시험이 필수\n적으로 수행되도록 전파되어 다음 주기 계획예방정비 부터는 시험을 수\n- 8 -"
        },
        {
          "para_id": "ROOT-007-p011-02",
          "header": "[ROOT-007-p011-02] (PDF 11쪽 · 인쇄 9쪽 · §2.2)",
          "quote": "⇒ 사건조사팀은 원전운영자가 제시한 여자변압기 C상 케이블 점검이력에 대한\n적절성을 검토한 결과, 고리3호기는 매 계획예방정비 시 고압케이블 절연저\n항, 유전정접 측정을 수행하였고, 이번 사건 직전 계획예방정비 기간을 제외\n하고 부분방전시험을 수행하는 등 여자변압기 고압케이블 건전성 확인을 위\n한 점검을 지속적으로 수행한 것으로 판단한다. 다만, ‘22.01월 이전에 전사\n에 적용된 고압케이블의 PMT 선택적 적용 및 전문인력 미확보 등에 의해\n지난 계획예방정비 기간동안 부분방전시험이 수행되지 않은 점은 개선이 필\n요한 점으로 판단한다.\n3.1.5",
          "paragraph_text": "⇒ 사건조사팀은 원전운영자가 제시한 여자변압기 C상 케이블 점검이력에 대한\n적절성을 검토한 결과, 고리3호기는 매 계획예방정비 시 고압케이블 절연저\n항, 유전정접 측정을 수행하였고, 이번 사건 직전 계획예방정비 기간을 제외\n하고 부분방전시험을 수행하는 등 여자변압기 고압케이블 건전성 확인을 위\n한 점검을 지속적으로 수행한 것으로 판단한다. 다만, ‘22.01월 이전에 전사\n에 적용된 고압케이블의 PMT 선택적 적용 및 전문인력 미확보 등에 의해\n지난 계획예방정비 기간동안 부분방전시험이 수행되지 않은 점은 개선이 필\n요한 점으로 판단한다.\n3.1.5"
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
          "para_id": "ROOT-007-p013-01",
          "header": "[ROOT-007-p013-01] (PDF 13쪽 · 인쇄 11쪽 · §2.2)",
          "quote": "지대책에서 누락되었음.\n- (고압케이블 종단접속부 시공지침 부재) UGE 고리3호기 여자변압기 고\n압케이블 ct 열수축형 종단접속부 교체 시 시공지침이 작성(12.1.20.)되\n기 전에 케이블 종단접속부가 시공('11.12.14.)되어 명확한 절차 및 지침 없\n이 시공업체의 경험과 작업자의 숙련도에 의존하여 작업이 수행되었음. 이\n는 조속한 설비복구(11.12.15. 재가동 착수)에만 집중하여 시공품질 확보에\n대한 노력이 부족하였기 때문인 것으로 판단함.\n=> 사건조사팀은 원전운영자가 제시한 유사사건 재발방지대책 이행 및 유효성\n평가를 검토한 결과, 각 사건별 재발방지대책 이행 평가결과 및 조립형 종\n단접속부 미적용, 재발방지대책에 부분방전시험 누락, 고압케이블 종단접속\n부 시공지침 부재 등의 유효성 평가결과가 적절함을 확인하였다.",
          "paragraph_text": "지대책에서 누락되었음.\n- (고압케이블 종단접속부 시공지침 부재) UGE 고리3호기 여자변압기 고\n압케이블 ct 열수축형 종단접속부 교체 시 시공지침이 작성(12.1.20.)되\n기 전에 케이블 종단접속부가 시공('11.12.14.)되어 명확한 절차 및 지침 없\n이 시공업체의 경험과 작업자의 숙련도에 의존하여 작업이 수행되었음. 이\n는 조속한 설비복구(11.12.15. 재가동 착수)에만 집중하여 시공품질 확보에\n대한 노력이 부족하였기 때문인 것으로 판단함.\n=> 사건조사팀은 원전운영자가 제시한 유사사건 재발방지대책 이행 및 유효성\n평가를 검토한 결과, 각 사건별 재발방지대책 이행 평가결과 및 조립형 종\n단접속부 미적용, 재발방지대책에 부분방전시험 누락, 고압케이블 종단접속\n부 시공지침 부재 등의 유효성 평가결과가 적절함을 확인하였다."
        }
      ],
      "counter_evidence": []
    }
  ]
}
```
