#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""lofo_calibration_results.json → 한국어 요약(lofo_calibration_summary.md)과 GitHub 기록용 절(github_section.md)."""
import json
from pathlib import Path
OUT = Path(__file__).resolve().parent
R = json.load(open(OUT / "lofo_calibration_results.json"))
f = lambda x: f"{x:.4f}"
f3 = lambda x: f"{x:.3f}"
B = R["baseline"]; T = R["threshold_transfer"]; C = R["calibration"]; K = R["combine"]; BS = R["bootstrap"]
NAME = {"prior": "빈도사전", "s0": "s0", "s1": "s1", "ens_mean_p": "s0+s1 앙상블(평균 p)", "ens_mean_logit": "s0+s1 앙상블(평균 logit)"}

def dci(key):
    v = BS["delta_vs_ens_mean_p_fixed"][key]
    return f"{v['delta']:+.4f} [{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}]"

def row_dec(label, q, extra=""):
    return (f"| {label} |{extra} {f(q['f1'])} | {f3(q['precision'])} | {f3(q['recall'])} | {f(q['macro_f1'])} | "
            f"{q['tp']}/{q['fp']}/{q['fn']} | " + " / ".join(f(x['f1']) for x in q['per_fold']) + " |")

L = []
A = L.append
A("# Mac MLX Gemma 4 E4B QLoRA — 3-fold OOF 엄격 LOFO 임계 전이 · 확률 보정 · 빈도사전 결합 분석")
A("")
A(f"- 생성: {R['generated_at']} · 스크립트 `run_lofo_calibration.py` · 전체 수치 `lofo_calibration_results.json` · 판정 배열 `lofo_decisions.npz`")
A(f"- 데이터: lr2e5e2 s0·s1 × fold_0/1/2 fp32 점수 6개, 골드 `meta_valid`(eval_gold.Gold 라벨과 전부 일치). n={R['n']}속성, 취약 {R['weak']}, 사건 {R['n_cases']}건 "
  f"(fold_0 {R['fold_sizes']['fold_0']['n']}/{R['fold_sizes']['fold_0']['weak']}, fold_1 {R['fold_sizes']['fold_1']['n']}/{R['fold_sizes']['fold_1']['weak']}, fold_2 {R['fold_sizes']['fold_2']['n']}/{R['fold_sizes']['fold_2']['weak']}).")
A("- 추가 학습 없음(박스 CPU 분석만). 봉인 test 8건은 사용하지 않았습니다.")
A("")
A("## 0. 방법과 정의")
A("")
A("- **엄격 LOFO:** 보류 fold k를 평가할 때 임계값, 온도 T, Platt (a, b), 결합 로지스틱 계수를 모두 j≠k 두 fold의 OOF 점수·라벨로만 적합하고 fold k에 적용했습니다. 보류 fold 3개의 판정을 이어 붙여 합산 OOF 지표를 계산했습니다.")
A("- **logit p** = `logp_true − logp_false`(fp32). 앙상블(평균 p) = (p_s0 + p_s1)/2, 앙상블(평균 logit) = sigmoid((d_s0 + d_s1)/2).")
A("- **빈도사전** = 기존 `combine_gold.py`/`eval_gold.py` 정의 그대로, fold_k 어댑터의 학습 사건(cv_pool − fold_k, fold_3 7건 포함)에서의 속성별 취약 비율. 평가 fold k의 라벨은 들어가지 않습니다.")
A("- **사전 누수 점검:** 다만 LOFO 결합기를 fold j≠k에서 적합할 때, fold j의 기존 사전은 fold j 어댑터 학습 사건(= fold k 포함)으로 계산되어 **보류 fold k의 라벨이 적합용 특징에 간접적으로 들어갑니다**. 그래서 적합 fold의 사전을 ‘fold j 학습 사건 − 보류 fold k 사건’으로 다시 계산한 **엄격판(`_strict`)**을 함께 돌렸습니다. 보류 fold 자체의 사전은 두 방식 모두 fold k 라벨을 쓰지 않습니다.")
A("- **AUC** 동점 평균순위, **micro F1** 속성 행 합산, 판정 = score ≥ t, **macro F1** = 골드 양성이 있는 속성별 F1 평균(22개 속성), **sd(logit p)** 모집단 표준편차(ddof=0).")
A("- **임계 선택:** 적합 fold에서 micro F1 최대 임계(동점이면 `combine_gold.py`처럼 구간 가운데). 고재현율 운영점은 (a) 적합 fold 재현율 ≥ 0.75 조건에서 F1 최대, (b) F2 최대.")
A("- **보정:** 온도 스케일링 sigmoid(z/T)는 적합 fold NLL 최소 T. Platt sigmoid(a·z + b)는 NLL + 약한 L2(a²의 1e-3/2).")
A("- **결합:** 표준화 로지스틱 회귀, 목적 = 평균 NLL + ‖w‖²/(2·C·n), 절편 무규제. C ∈ {0.1, 1, 10}. 사전 logit은 0.03으로 자름(`combine_gold.py`와 동일).")
A("- **신뢰구간:** 사건 단위 부트스트랩 2,000회(23건), 기준 = s0+s1 앙상블(평균 p) 고정 0.5.")
A("")
A("## 1. 기준선 재현 (기존 3-fold OOF 값과 일치 확인)")
A("")
A("| 방법 | 합산 AUC | fold AUC (0/1/2) | fold 평균 AUC | F1@0.5 | P / R | TP/FP/FN | macro F1 | 합산 최적 F1 @임계(낙관적) | Brier | NLL | ECE(10) | sd(logit p) |")
A("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for n in ("prior", "s0", "s1", "ens_mean_p", "ens_mean_logit"):
    m = B[n]; q = m["f1_at_0.5"]
    A(f"| {NAME[n]} | {f(m['pooled_auc'])} | " + " / ".join(f(x) for x in m["fold_auc"]) + f" | {f(m['mean_fold_auc'])} | {f(q['f1'])} | {f3(q['precision'])} / {f3(q['recall'])} | {q['tp']}/{q['fp']}/{q['fn']} | {f(q['macro_f1'])} | {f(m['oracle_best_f1'])} @ {m['oracle_thr_range'][0]:.4f} | {f(m['brier'])} | {f(m['nll'])} | {f(m['ece10'])} | {f(m['sd_logit'])} |")
A("")
A("기록 문서(`results_gemma4-e4b-it-qat4bit_mlx_m2-24gb.md` R28 3 fold OOF 요약)의 합산 AUC 0.8532 / 0.8574 / 0.8747 / 0.8883 / 0.8812, F1@0.5 0.5635 / 0.6415 / 0.6400 / 0.6641 / 0.6641, 앙상블(평균 logit) fold 평균 AUC 0.9250과 모두 일치합니다(fold 평균 빈도사전 0.9053은 기록의 0.9054와 반올림 차이).")
A("")
A("## 2. LOFO 임계 전이 (고정 0.5 vs LOFO 최적 임계)")
A("")
A("| 방법 · 임계 | F1 | P | R | macro F1 | TP/FP/FN | fold별 F1 (0/1/2) |")
A("|---|---|---|---|---|---|---|")
for n in ("s0", "s1", "ens_mean_p", "ens_mean_logit", "prior"):
    t = T[n]
    A(row_dec(f"{NAME[n]} · 고정 0.5", t["fixed_0.5"]))
    A(row_dec(f"{NAME[n]} · LOFO F1 최적 (" + ", ".join(f"{x:.3f}" for x in t["lofo_f1"]["thresholds"]) + ")", t["lofo_f1"]))
    A(row_dec(f"{NAME[n]} · LOFO F1, 재현율≥0.75 (" + ", ".join(f"{x:.3f}" for x in t["lofo_f1_recall75"]["thresholds"]) + ")", t["lofo_f1_recall75"]))
    A(row_dec(f"{NAME[n]} · LOFO F2 (" + ", ".join(f"{x:.3f}" for x in t["lofo_f2"]["thresholds"]) + ")", t["lofo_f2"]))
A("")
A("괄호 안 임계는 보류 fold_0, fold_1, fold_2 순서로, 각각 나머지 두 fold에서 고른 값입니다.")
A("")
A("| 방법 | 고정 0.5 F1 | LOFO F1 최적 F1 | 차이 | 합산 표본 내 최적 F1(oracle) | oracle − LOFO(낙관 편향) | fold 내 최적 임계 (0/1/2) |")
A("|---|---|---|---|---|---|---|")
for n in ("s0", "s1", "ens_mean_p", "ens_mean_logit", "prior"):
    t = T[n]
    A(f"| {NAME[n]} | {f(t['fixed_0.5']['f1'])} | {f(t['lofo_f1']['f1'])} | {t['delta_lofo_minus_fixed']:+.4f} | {f(t['oracle_best_f1'])} | {t['optimism_gap_oracle_minus_lofo']:+.4f} | " + " / ".join(f"{x:.3f}" for x in t["in_fold_opt_thresholds"]) + " |")
A("")
A("**해석**")
A("")
A("- LOFO 최적 임계는 네 모델 모두 고정 0.5보다 **나빴습니다**. 가장 큰 원인은 fold_0입니다. fold_1·fold_2에서는 점수가 0.99 이상까지 올라가 표본 내 최적 임계가 높게 잡히는 반면, fold_0에서는 s1 점수의 최댓값이 0.663, 앙상블(평균 p)의 최댓값이 0.831에 그칩니다. 그래서 fold_0을 보류하면 나머지 두 fold에서 고른 임계(0.988 / 0.990)를 넘는 fold_0 점수가 하나도 없어 fold_0 F1이 0.000이 됩니다. s0과 앙상블(평균 logit)은 fold_0이 무너지지는 않지만(0.593 / 0.425) 고정 0.5보다 낮습니다.")
A("- fold_0은 취약 비율이 0.316으로 높고(fold_1 0.118, fold_2 0.151) 점수 분포도 달라서, 다른 fold에서 고른 ‘F1 최적’ 임계가 옮겨지지 않습니다. 이는 R21에서 확인한 fold별 취약 비율 차이 문제와 같습니다.")
A("- 합산 표본 내 최적 F1(oracle, 약 0.67)과 LOFO F1의 차이(낙관 편향)는 s0 0.08, 앙상블(평균 logit) 0.14, s1·앙상블(평균 p) 0.23–0.26입니다. 보고서의 ‘합산 최적 F1’은 실제 운영에서 기대할 수 없는 값입니다.")
A("- 고재현율 운영점(재현율≥0.75, F2)도 고정 0.5를 넘지 못했습니다. 고정 0.5 자체가 이미 재현율 0.77–0.79의 고재현율 지점입니다.")
A("")
A("## 3. LOFO 확률 보정")
A("")
A("| 모델 · 보정 | 합산 AUC | fold 평균 AUC | Brier | NLL | ECE(10) | sd(logit) | 파라미터(보류 0/1/2) | F1@0.5 | LOFO 임계 F1 (P/R) | LOFO 임계 (0/1/2) | 재현율≥0.75 LOFO F1 (P/R) |")
A("|---|---|---|---|---|---|---|---|---|---|---|---|")
for n in ("s0", "s1", "ens_mean_logit", "ens_mean_p"):
    for meth in ("raw", "temperature", "platt"):
        m = C[n][meth]
        pr = m.get("params_by_heldout_fold")
        ps = "—" if not pr else "; ".join((f"T={p['T']:.2f}" if "T" in p else f"a={p['a']:.2f}, b={p['b']:.2f}") for p in pr)
        lab = {"raw": "원점수", "temperature": "온도", "platt": "Platt"}[meth]
        l = m["lofo_f1_threshold"]; h = m["lofo_f1_recall75"]
        A(f"| {NAME[n]} · {lab} | {f(m['pooled_auc'])} | {f(m['mean_fold_auc'])} | {f(m['brier'])} | {f(m['nll'])} | {f(m['ece10'])} | {f(m['sd_logit'])} | {ps} | {f(m['f1_at_0.5']['f1'])} | {f(l['f1'])} ({f3(l['precision'])}/{f3(l['recall'])}) | " + ", ".join(f"{x:.3f}" for x in l["thresholds"]) + f" | {f(h['f1'])} ({f3(h['precision'])}/{f3(h['recall'])}) |")
A("")
A("**해석**")
A("")
A("- 온도 스케일링은 fold 안에서는 단조 변환이라 fold별 AUC를 바꾸지 않지만, 보류 fold마다 T가 달라 합산 AUC는 조금 달라집니다. Platt는 절편 b가 보류 fold마다 크게 달라(예: s0 −2.10 / −0.60 / −0.90) 합산 AUC가 떨어집니다.")
A(f"- **s0 + 온도 스케일링 + LOFO 임계**가 보정 계열에서 가장 좋았습니다: F1 {f(C['s0']['temperature']['lofo_f1_threshold']['f1'])}, 임계 0.73/0.61/0.73으로 원점수 LOFO 임계(0.98/0.73/0.82)보다 안정적입니다. 그래도 앙상블 고정 0.5({f(T['ens_mean_p']['fixed_0.5']['f1'])})보다 낮습니다.")
A("- 앙상블(평균 logit)은 온도 스케일링으로 Brier 0.1275 → 0.1164, NLL 0.5234 → 0.3893으로 확률 품질은 좋아지지만, F1@0.5는 그대로이고 LOFO 임계 F1은 오히려 조금 내려갑니다.")
A("- Platt는 절편이 fold별 기저율에 맞춰 움직여, 기저율이 다른 fold_0에서 0.5 판정이 무너집니다(fold_0 F1 0에 가까움). 채택하지 않습니다.")
A("")
A("## 4. LOFO 결합 (모델 + 빈도사전 로지스틱 회귀)")
A("")
A("| 결합 · C | 합산 AUC | fold 평균 AUC | fold AUC (0/1/2) | Brier | NLL | ECE(10) | F1@0.5 (P/R) | macro F1@0.5 | LOFO 임계 F1 (P/R) | 계수 [보류 fold별] |")
A("|---|---|---|---|---|---|---|---|---|---|---|")
for key, m in K.items():
    cname, c = key.split("|")
    a = m["f1_at_0.5"]; l = m["lofo_f1_threshold"]
    w = "; ".join("[" + ", ".join(f"{x:.2f}" for x in ww["coef"]) + f" | {ww['intercept']:+.2f}]" for ww in m["weights_by_heldout_fold"])
    A(f"| {cname} · {c.split('=')[1]} | {f(m['pooled_auc'])} | {f(m['mean_fold_auc'])} | " + " / ".join(f(x) for x in m["fold_auc"]) + f" | {f(m['brier'])} | {f(m['nll'])} | {f(m['ece10'])} | {f(a['f1'])} ({f3(a['precision'])}/{f3(a['recall'])}) | {f(a['macro_f1'])} | {f(l['f1'])} ({f3(l['precision'])}/{f3(l['recall'])}) | {w} |")
A("")
A("**해석**")
A("")
A("- 결합은 **fold 안 순위**를 분명히 개선합니다. 빈도사전을 넣은 결합의 fold 평균 AUC는 0.933–0.941로 앙상블(평균 logit) 0.9250, 빈도사전 0.9053보다 높습니다. fold별 계수에서도 사전 계수가 모델 계수보다 큽니다.")
A("- 그러나 **fold 사이 절편**이 맞지 않습니다. fold_0을 보류하면 절편이 약 −1.0 ~ −2.0으로 내려가(적합 fold의 취약 비율이 낮아서) 결합 확률이 0.5 아래로 몰리고, fold_0 판정이 무너집니다. 그래서 합산 AUC(0.77–0.83)와 F1@0.5(≤ 0.607)가 앙상블 고정 0.5보다 낮습니다.")
A("- 학습된 가중 앙상블(logit s0 + logit s1, 사전 없음)은 단순 평균보다 낫지 않았습니다(fold 평균 AUC 약 0.923–0.924 vs 평균 logit 0.9250).")
A("- C=0.1/1/10에 따른 차이는 작아 결론이 바뀌지 않습니다. 엄격판 사전도 경향이 같습니다.")
A("")
A("## 5. 종합 비교 (핵심 후보)")
A("")
A("| 후보 | 합산 AUC | fold 평균 AUC | Brier | F1 | P | R | macro F1 | TP/FP/FN | ΔF1 vs 앙상블(평균 p)@0.5 [95% CI] |")
A("|---|---|---|---|---|---|---|---|---|---|")
def crow(label, auc_, mauc, br, q, key):
    A(f"| {label} | {f(auc_)} | {f(mauc)} | {f(br)} | {f(q['f1'])} | {f3(q['precision'])} | {f3(q['recall'])} | {f(q['macro_f1'])} | {q['tp']}/{q['fp']}/{q['fn']} | {dci(key)} |")
b = B
crow("빈도사전 @0.5", b["prior"]["pooled_auc"], b["prior"]["mean_fold_auc"], b["prior"]["brier"], T["prior"]["fixed_0.5"], "prior|fixed")
crow("s0 @0.5", b["s0"]["pooled_auc"], b["s0"]["mean_fold_auc"], b["s0"]["brier"], T["s0"]["fixed_0.5"], "s0|fixed")
crow("s1 @0.5", b["s1"]["pooled_auc"], b["s1"]["mean_fold_auc"], b["s1"]["brier"], T["s1"]["fixed_0.5"], "s1|fixed")
crow("**s0+s1 앙상블(평균 p) @0.5**", b["ens_mean_p"]["pooled_auc"], b["ens_mean_p"]["mean_fold_auc"], b["ens_mean_p"]["brier"], T["ens_mean_p"]["fixed_0.5"], "ens_mean_p|fixed")
crow("s0+s1 앙상블(평균 logit) @0.5", b["ens_mean_logit"]["pooled_auc"], b["ens_mean_logit"]["mean_fold_auc"], b["ens_mean_logit"]["brier"], T["ens_mean_logit"]["fixed_0.5"], "ens_mean_logit|fixed")
for n in ("s0", "s1", "ens_mean_p", "ens_mean_logit"):
    crow(f"{NAME[n]} · LOFO F1 임계", b[n]["pooled_auc"], b[n]["mean_fold_auc"], b[n]["brier"], T[n]["lofo_f1"], f"{n}|lofo")
m = C["s0"]["temperature"]
crow("s0 · 온도(LOFO) · LOFO F1 임계", m["pooled_auc"], m["mean_fold_auc"], m["brier"], m["lofo_f1_threshold"], "s0|temperature|lofo")
m = C["ens_mean_logit"]["temperature"]
crow("앙상블(평균 logit) · 온도(LOFO) @0.5", m["pooled_auc"], m["mean_fold_auc"], m["brier"], m["f1_at_0.5"], "ens_mean_logit|temperature|fixed")
for key in ("mean_logit+logit_prior|C=1.0", "logit_s0+logit_s1+logit_prior|C=1.0", "s0_logit+logit_prior|C=1.0", "logit_s0+logit_s1|C=1.0"):
    m = K[key]
    crow(f"결합 {key} @0.5", m["pooled_auc"], m["mean_fold_auc"], m["brier"], m["f1_at_0.5"], f"{key}|fixed")
    crow(f"결합 {key} · LOFO 임계", m["pooled_auc"], m["mean_fold_auc"], m["brier"], m["lofo_f1_threshold"], f"{key}|lofo")
A("")
A("## 6. 결론과 운영 권장")
A("")
A(f"1. **운영 레시피: s0+s1 앙상블(평균 p) + 고정 임계 0.5.** 합산 OOF F1 {f(T['ens_mean_p']['fixed_0.5']['f1'])} (P {f3(T['ens_mean_p']['fixed_0.5']['precision'])}, R {f3(T['ens_mean_p']['fixed_0.5']['recall'])}), macro F1 {f(T['ens_mean_p']['fixed_0.5']['macro_f1'])}, 합산 AUC {f(b['ens_mean_p']['pooled_auc'])}, Brier {f(b['ens_mean_p']['brier'])}. 분석한 모든 LOFO 임계·보정·결합 후보 가운데 합산 F1이 가장 높았고(온도 스케일링은 0.5 판정을 바꾸지 않아 동률), 다음 후보는 s0 온도 보정 + LOFO 임계 0.6455입니다. 고정 0.5는 추가 파라미터가 없어 fold 간 전이가 가장 단순합니다.")
A("2. **임계 튜닝은 하지 않습니다.** LOFO 최적 임계는 fold_0에서 무너져 고정 0.5보다 크게 나빴습니다. 합산 표본 내 최적 임계(평균 p 0.626)는 낙관적이므로 운영 임계로 쓰지 않습니다.")
A("3. **확률 보정은 판정용이 아니라 확률 보고용으로만.** 온도 스케일링은 NLL·Brier를 개선하지만 F1을 유의하게 올리지 못했습니다. Platt와 결합 회귀는 fold별 절편 이동 때문에 권장하지 않습니다.")
A("4. **빈도사전 결합은 순위(fold 평균 AUC 약 0.94)는 개선하지만 판정 F1은 개선하지 못했습니다.** 결합 확률을 순위로만 쓰는 용도라면 후보가 될 수 있으나, 이번 목표(취약 판정 F1)에서는 채택하지 않습니다.")
A("")
A("### 봉인 test 적용 시 사용할 값 (3 fold 전체 OOF로 적합)")
A("")
F = R["final_fit_all_oof"]
A("| 항목 | 값 |")
A("|---|---|")
A("| 앙상블(평균 p) 임계 | 0.5 (고정) |")
A(f"| 참고: 앙상블(평균 p) 표본 내 최적 임계 | {F['ens_mean_p']['raw_p_thr_f1']:.4f} (사용하지 않음) |")
A(f"| 참고: 앙상블(평균 logit) 온도 T | {F['ens_mean_logit']['temperature_T']:.4f} (확률 보고용) |")
A(f"| 참고: s0 온도 T | {F['s0']['temperature_T']:.4f} |")
A("")
A("test에서 빈도사전 결합을 참고로 보고 싶다면, 사전의 학습 사건은 cv_pool 전체(fold_3 포함)로 계산해야 기존 정의와 맞습니다.")
A("")
(OUT / "lofo_calibration_summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("wrote summary", len(L))
