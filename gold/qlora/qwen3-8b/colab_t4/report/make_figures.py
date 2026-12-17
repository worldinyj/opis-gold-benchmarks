"""결과보고서 그림 생성: python report/make_figures.py

저장소의 결과 파일(results/colab/...)에서 수치를 읽어 그림을 SVG(원본)·PNG(Word 삽입용)로 만든다.
새 결과가 나오면 이 스크립트를 다시 실행하고 build_report.js로 보고서를 다시 만든다.
수치를 결과 파일에서 읽지 못하는 항목(v2 ckpt-20·40·60 등)은 진행현황 문서의 값을 아래 상수로 둔다.
"""
import json
import os
from collections import Counter

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "report", "figures")
R = os.path.join(ROOT, "results", "colab")
os.makedirs(OUT, exist_ok=True)

plt.rcParams.update({
    "font.family": "Malgun Gothic", "axes.unicode_minus": False, "font.size": 10.5,
    "axes.spines.top": False, "axes.spines.right": False, "svg.fonttype": "path",
    "axes.titleweight": "bold", "axes.titlesize": 12,
})
C = {"base": "#9AA5B1", "ft": "#2E6DB4", "warn": "#E07A2E", "B": "#3A9A5B", "bad": "#C8453B",
     "ink": "#1F2933", "soft": "#E8EEF5", "soft2": "#FBEFE5", "soft3": "#E6F2EA", "grid": "#D9DEE4"}


def load(p):
    return json.load(open(os.path.join(R, p), encoding="utf-8"))


def res(p, name=None):
    d = load(p)["results"]
    return d[name] if name else next(iter(d.values()))


def save(fig, name):
    fig.savefig(os.path.join(OUT, name + ".svg"), bbox_inches="tight")
    fig.savefig(os.path.join(OUT, name + ".png"), dpi=200, bbox_inches="tight")
    plt.close(fig)
    print("  ", name)


def box(ax, x, y, w, h, text, fc, ec=None, fs=10, bold=False, color=None):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=fc, ec=ec or C["ink"], lw=1.1))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            fontweight="bold" if bold else "normal", color=color or C["ink"], linespacing=1.35)


def arrow(ax, x1, y1, x2, y2, color=None, style="-|>", lw=1.4):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style, mutation_scale=13,
                                 color=color or C["ink"], lw=lw))


def canvas(w, h, xlim, ylim):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.axis("off")
    return fig, ax


# ---------------------------------------------------------------- 수치
base_valid = res("qwen3-8b-ta-4096/eval_base.json")["metrics"]
base_test = res("qwen3-8b-ta-4096/eval_base_test.json")
ft_test = res("qwen3-8b-ta-4096/eval_final_test.json")
v1 = load("qwen3-8b-ta-4096/eval_v1.json")["results"]
v2 = {20: (0.0, 0.9734, 0), 40: (0.8539, 0.9853, 39), 60: (0.8889, 0.9866, 49)}  # 진행현황 §7(채점 JSON 미보존)
for s, f in ((80, "eval_v2_checkpoint-80.json"), (92, "eval_v2_checkpoint-92.json")):
    m = res("qwen3-8b-ta-4096/" + f)["metrics"]
    v2[s] = (m["micro_f1"], m["auc"], m["predicted_positive"])
bm25 = res("deploy_check/eval_v2ck92_valid_bm25only.json")
orig = res("qwen3-8b-ta-4096/eval_v2_checkpoint-92.json")
win = json.load(open(os.path.join(R, "deploy_check", "windows_summary_v2ck92.json"), encoding="utf-8"))


def confusion(rows, thr=0.5):
    tp = sum(r["label"] and r["p_weak"] >= thr for r in rows)
    fp = sum((not r["label"]) and r["p_weak"] >= thr for r in rows)
    fn = sum(r["label"] and r["p_weak"] < thr for r in rows)
    return tp, fp, fn, len(rows) - tp - fp - fn


def fig_pipeline():
    fig, ax = canvas(11, 2.6, (0, 11), (0.6, 3.15))
    steps = [("사건조사보고서\n(PDF)", C["soft"]), ("문단 나누기\n(poppler)", C["soft"]),
             ("속성별 발췌\n(검색 · 조각)", C["soft2"]), ("sLLM 판정\nQwen3-8B\n+ LoRA", "#D6E4F5"),
             ("p_weak\n(취약 확률)", "#D6E4F5"), ("사람 검토\n확정·수정·드랍", C["soft3"]), ("엑셀 결과", C["soft3"])]
    w, gap, y = 1.32, 0.23, 1.45
    for i, (t, fc) in enumerate(steps):
        x = 0.1 + i * (w + gap)
        box(ax, x, y, w, 1.05, t, fc, fs=9.5, bold=(i == 3))
        if i:
            arrow(ax, x - gap + 0.02, y + 0.52, x - 0.02, y + 0.52)
    ax.text(5.5, 0.85, "40개 속성마다 반복  ·  속성 1개 = 판정 1건  ·  임계값 0.5 이상이면 '취약 후보'",
            ha="center", fontsize=10, color="#52606D")
    ax.annotate("", xy=(2.0, 1.3), xytext=(9.4, 1.3),
                arrowprops=dict(arrowstyle="-", color="#9AA5B1", lw=1, linestyle=(0, (3, 3))))
    ax.text(5.5, 2.85, "그림 1. 시스템이 보고서 한 건을 처리하는 흐름", ha="center", fontsize=11.5, fontweight="bold")
    save(fig, "f01_pipeline")


def fig_data():
    # 고유 예제 기준 원칙별 취약/전체 (진행현황 §7 '원칙별 분포')
    P = ["WP", "CL", "PI", "QA", "CO", "LA", "DM", "PA"]
    d = {"학습(train)": [(39, 45), (6, 32), (3, 39), (1, 25), (1, 38), (3, 73), (3, 29), (2, 22)],
         "검증(valid)": [(20, 23), (4, 21), (4, 25), (6, 19), (2, 26), (6, 43), (5, 13), (3, 13)],
         "시험(test)": [(15, 22), (6, 24), (9, 25), (4, 22), (2, 30), (1, 50), (0, 15), (0, 16)]}
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.6), sharey=True)
    for ax, (name, vals) in zip(axes, d.items()):
        pos = [a for a, _ in vals]
        neg = [b - a for a, b in vals]
        ax.bar(P, neg, color=C["base"], label="비취약")
        ax.bar(P, pos, bottom=neg, color=C["bad"], label="취약")
        for i, (a, b) in enumerate(vals):
            ax.text(i, b + 1, f"{a}", ha="center", fontsize=8.5, color=C["bad"], fontweight="bold")
        n, p = sum(b for _, b in vals), sum(a for a, _ in vals)
        ax.set_title(f"{name}\n예제 {n}건 · 취약 {p}건 ({p / n:.0%})", fontsize=10.5)
        ax.grid(axis="y", color=C["grid"], lw=0.6)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("예제 수 (속성 × 사건)")
    axes[1].legend(frameon=False, loc="upper left")
    fig.suptitle("그림 2. 분할별 · 원칙별 예제 수 (빨간 숫자 = 취약 예제 수)", fontweight="bold", y=1.04)
    fig.tight_layout()
    save(fig, "f02_data")


def fig_qlora():
    fig, ax = canvas(10, 3.8, (0, 10), (0, 3.8))
    box(ax, 0.3, 0.6, 3.6, 2.4, "기본 모델 가중치 W\n(Qwen3-8B, 82억 개)\n\n4비트로 압축해 고정\n— 학습 중 바뀌지 않음",
        "#EEF1F4", fs=10)
    ax.text(2.1, 3.25, "[고정 · frozen]", ha="center", fontsize=10, color="#52606D")
    box(ax, 4.9, 2.0, 1.2, 1.0, "A\n(r=16)", "#D6E4F5", fs=10, bold=True)
    box(ax, 6.4, 2.0, 1.2, 1.0, "B\n(r=16)", "#D6E4F5", fs=10, bold=True)
    arrow(ax, 6.1, 2.5, 6.4, 2.5)
    ax.text(6.25, 3.25, "[학습] LoRA 어댑터 (4,365만 개, 0.53%)", ha="center", fontsize=10, color=C["ft"], fontweight="bold")
    box(ax, 4.9, 0.6, 2.7, 0.9, "출력 = W·x + B·A·x", "white", fs=11, bold=True)
    arrow(ax, 3.9, 1.05, 4.9, 1.05)
    arrow(ax, 6.25, 2.0, 6.25, 1.5)
    box(ax, 8.1, 0.6, 1.6, 2.4, "어댑터 파일\n약 175MB\n\n(기본 모델\n약 5.5GB는\n공개본 사용)", C["soft3"], fs=9.5)
    arrow(ax, 7.6, 2.5, 8.1, 2.2)
    ax.text(5, 0.12, "그림 3. QLoRA: 큰 모델은 4비트로 얼려 두고, 작은 보조 행렬(A·B)만 학습한다", ha="center",
            fontsize=11.5, fontweight="bold")
    save(fig, "f03_qlora")


def fig_pweak():
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3.4), gridspec_kw={"width_ratios": [1.15, 1]})
    a1.axis("off")
    a1.set_xlim(0, 10)
    a1.set_ylim(0, 4)
    a1.text(0.1, 3.4, "모델 입력 끝부분", fontsize=10, color="#52606D")
    box(a1, 0.1, 2.35, 9.6, 0.8, '…WP4 속성의 취약 여부를 JSON으로 판정하세요.\n'
        '<답변 시작>  {"vulnerable":  ■', "#F5F7FA", fs=9)
    a1.text(0.1, 1.75, "■ 자리에 올 다음 단어의 확률만 본다", fontsize=10, color=C["ink"])
    box(a1, 0.5, 0.35, 3.8, 1.0, '" true"   확률 0.93', "#FBE3E1", fs=11, bold=True, color=C["bad"])
    box(a1, 5.0, 0.35, 3.8, 1.0, '" false"  확률 0.07', "#EEF1F4", fs=11, bold=True)
    tp = 0.93
    a2.barh(["취약 확률\np_weak"], [tp], color=C["bad"], height=0.45)
    a2.barh(["취약 확률\np_weak"], [1 - tp], left=[tp], color=C["base"], height=0.45)
    a2.axvline(0.5, color=C["ink"], ls="--", lw=1.2)
    a2.text(0.52, 0.5, "임계값 0.5", ha="left", fontsize=10)
    a2.text(tp / 2, 0, f"{tp:.2f}", ha="center", va="center", color="white", fontweight="bold")
    a2.set_xlim(0, 1)
    a2.set_xlabel("p_weak = P(true) ÷ (P(true) + P(false))")
    a2.text(0.75, -0.55, "0.5 이상 → 취약 후보", ha="center", color=C["bad"], fontsize=10)
    a2.text(0.25, -0.55, "0.5 미만 → 비취약", ha="center", color="#52606D", fontsize=10)
    a2.set_ylim(-0.8, 0.8)
    fig.suptitle("그림 4. 판정 방식: 답의 첫 단어(true/false) 확률로 '취약 확률'을 계산 (예시 값)", fontweight="bold", y=1.02)
    save(fig, "f04_pweak")


def fig_checkpoints():
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3.9))
    s1 = [10, 20, 30, 40, 46]
    f1 = [v1[f"checkpoint-{s}"]["metrics"]["micro_f1"] for s in s1]
    au1 = [v1[f"checkpoint-{s}"]["metrics"]["auc"] for s in s1]
    pp1 = [v1[f"checkpoint-{s}"]["metrics"]["predicted_positive"] for s in s1]
    s2 = sorted(v2)
    a1.plot(s1, f1, "o-", color=C["base"], label="v1 (1에폭, 46스텝)")
    a1.plot(s2, [v2[s][0] for s in s2], "o-", color=C["ft"], lw=2.2, label="v2 (2에폭, 92스텝)")
    a1.axhline(base_valid["micro_f1"], color=C["warn"], ls=":", lw=1.5)
    a1.text(9, base_valid["micro_f1"] + 0.02, f"기본 모델 {base_valid['micro_f1']:.2f}", ha="left", color=C["warn"], fontsize=9.5)
    a1.annotate("최종 선택\nv2 ckpt-92\nF1 0.895", xy=(92, v2[92][0]), xytext=(62, 0.18),
                arrowprops=dict(arrowstyle="->", color=C["ft"]), color=C["ft"], fontsize=9.5, fontweight="bold")
    a1.set(xlabel="학습 스텝(체크포인트)", ylabel="F1 (임계 0.5)", ylim=(-0.03, 1.0), title="F1 점수 변화 (valid 183건)")
    a1.grid(color=C["grid"], lw=0.6)
    a1.legend(frameon=False, loc="lower right", fontsize=9)
    a2.plot(s1, pp1, "o-", color=C["base"], label="v1")
    a2.plot(s2, [v2[s][2] for s in s2], "o-", color=C["ft"], lw=2.2, label="v2")
    a2.axhline(50, color=C["bad"], ls="--", lw=1.3)
    a2.text(4, 53, "실제 취약 50건", color=C["bad"], fontsize=9.5)
    a2.axhline(base_valid["predicted_positive"], color=C["warn"], ls=":", lw=1.5)
    a2.text(4, base_valid["predicted_positive"] - 11, f"기본 모델은 {base_valid['predicted_positive']}건을 취약으로 판정",
            color=C["warn"], fontsize=9.5)
    a2.set(xlabel="학습 스텝(체크포인트)", ylabel="'취약'으로 판정한 수", ylim=(-5, 160), title="모델이 '취약'이라 답한 수")
    a2.grid(color=C["grid"], lw=0.6)
    a2.legend(frameon=False, loc="center right", fontsize=9)
    fig.suptitle("그림 5. 학습이 진행되며 판정이 어떻게 바뀌었나 (AUC는 v1·v2 모든 지점에서 0.97~0.99)",
                 fontweight="bold", y=1.03)
    fig.tight_layout()
    save(fig, "f05_checkpoints")


def fig_test():
    mb, mf = base_test["metrics"], ft_test["metrics"]
    fig, (a1, a2, a3) = plt.subplots(1, 3, figsize=(12, 3.8), gridspec_kw={"width_ratios": [1.6, 1, 1]})
    keys = [("auc", "AUC"), ("micro_f1", "F1"), ("precision", "정밀도"), ("recall", "재현율")]
    import numpy as np
    x = np.arange(len(keys))
    for off, m, col, lab in ((-0.19, mb, C["base"], "기본 Qwen3-8B"), (0.19, mf, C["ft"], "QLoRA 학습 후")):
        vals = [m[k] for k, _ in keys]
        a1.bar(x + off, vals, 0.36, color=col, label=lab)
        for k_i, (xi, v) in enumerate(zip(x + off, vals)):
            a1.text(xi + (0.11 if k_i == 1 else 0), v + 0.02, f"{v:.2f}", ha="left" if k_i == 1 else "center", fontsize=9)
    for off, m in ((-0.19, mb), (0.19, mf)):
        lo, hi = m["f1_ci95"]
        a1.errorbar(1 + off, m["micro_f1"], yerr=[[m["micro_f1"] - lo], [hi - m["micro_f1"]]], color=C["ink"], capsize=4, lw=1)
    a1.set_xticks(x, [n for _, n in keys])
    a1.set_ylim(0, 1.12)
    a1.legend(frameon=False, loc="upper center", ncol=2, fontsize=9)
    a1.set_title("시험(test) 204건 성능 비교")
    a1.grid(axis="y", color=C["grid"], lw=0.6)
    a1.set_axisbelow(True)
    for ax, rows, title in ((a2, base_test["rows"], "기본 모델"), (a3, ft_test["rows"], "QLoRA 학습 후")):
        tp, fp, fn, tn = confusion(rows)
        M = [[tp, fn], [fp, tn]]
        cols = [["#CDE5D3", "#F6D3CF"], ["#F6D3CF", "#CDE5D3"]]
        for i in range(2):
            for j in range(2):
                ax.add_patch(Rectangle((j, 1 - i), 1, 1, fc=cols[i][j], ec="white", lw=2))
                lab = [["맞힌 취약(TP)", "놓친 취약(FN)"], ["오탐(FP)", "맞힌 비취약(TN)"]][i][j]
                ax.text(j + 0.5, 1.5 - i + 0.1, str(M[i][j]), ha="center", va="center", fontsize=17, fontweight="bold")
                ax.text(j + 0.5, 1.5 - i - 0.22, lab, ha="center", va="center", fontsize=8.5)
        ax.set_xlim(0, 2)
        ax.set_ylim(0, 2)
        ax.set_xticks([0.5, 1.5], ["모델: 취약", "모델: 비취약"])
        ax.set_yticks([1.5, 0.5], ["정답:\n취약", "정답:\n비취약"])
        ax.tick_params(length=0)
        for s in ax.spines.values():
            s.set_visible(False)
        ax.set_title(title)
    fig.suptitle("그림 6. 최종 시험 결과: 기본 모델 대비 (막대의 검은 선 = F1의 95% 신뢰구간)", fontweight="bold", y=1.04)
    fig.tight_layout()
    save(fig, "f06_test")


def fig_dist():
    rows = ft_test["rows"]
    pos = [r["p_weak"] for r in rows if r["label"]]
    neg = [r["p_weak"] for r in rows if not r["label"]]
    fig, ax = plt.subplots(figsize=(10, 3.4))
    bins = [i / 20 for i in range(21)]
    ax.hist(neg, bins=bins, color=C["base"], alpha=0.9, label=f"정답 비취약 ({len(neg)}건)")
    ax.hist(pos, bins=bins, color=C["bad"], alpha=0.75, label=f"정답 취약 ({len(pos)}건)")
    ax.axvline(0.5, color=C["ink"], ls="--", lw=1.2)
    ax.text(0.51, 26, "임계값 0.5", fontsize=10)
    cap = 30
    ax.set_ylim(0, cap)
    n0 = sum(v < 0.05 for v in neg)
    ax.text(0.025, cap * 0.93, f"↑ 비취약 {n0}건\n(0~0.05 구간)", ha="left", va="top", fontsize=9.5, color="#52606D")
    ax.set(xlabel="p_weak (모델이 매긴 취약 확률)", ylabel="예제 수 (세로축 30에서 자름)")
    ax.legend(frameon=False)
    ax.grid(axis="y", color=C["grid"], lw=0.6)
    ax.set_title("그림 7. 시험 204건의 취약 확률 분포 (QLoRA 학습 후)")
    save(fig, "f07_dist")


def fig_principle():
    rows = ft_test["rows"]
    P = ["WP", "CL", "PI", "QA", "CO", "LA", "DM", "PA"]
    tp = Counter(); fn = Counter(); fp = Counter()
    for r in rows:
        p = r["attribute"][:2]
        if r["label"]:
            (tp if r["p_weak"] >= 0.5 else fn)[p] += 1
        elif r["p_weak"] >= 0.5:
            fp[p] += 1
    fig, ax = plt.subplots(figsize=(10, 3.4))
    import numpy as np
    x = np.arange(len(P))
    ax.bar(x - 0.27, [tp[p] for p in P], 0.27, color=C["B"], label="맞힌 취약")
    ax.bar(x, [fn[p] for p in P], 0.27, color=C["warn"], label="놓친 취약")
    ax.bar(x + 0.27, [fp[p] for p in P], 0.27, color=C["bad"], label="오탐")
    ax.set_xticks(x, P)
    ax.set_ylabel("건수")
    ax.legend(frameon=False, ncol=3)
    ax.grid(axis="y", color=C["grid"], lw=0.6)
    ax.set_axisbelow(True)
    ax.annotate("PI: 학습 데이터에 취약 사례 3건뿐\n→ 9건 중 4건 놓침", xy=(2, fn["PI"]), xytext=(3.4, 9),
                arrowprops=dict(arrowstyle="->", color=C["warn"]), color=C["warn"], fontsize=9.5)
    ax.set_title("그림 8. 원칙별 시험 결과 (QLoRA 학습 후, 임계 0.5)")
    save(fig, "f08_principle")


def fig_mismatch():
    fig, ax = canvas(11, 4.1, (0, 11), (0, 4.1))
    ax.text(2.7, 3.75, "학습·평가 때 (정답셋 구성)", ha="center", fontsize=11, fontweight="bold", color=C["ft"])
    ax.text(8.3, 3.75, "실제 사용 때", ha="center", fontsize=11, fontweight="bold", color=C["warn"])
    y = 3.2
    for t, fc in [("★ 정답 근거 문단 (맨 앞에 고정)", "#FBE3E1"), ("검색으로 고른 문단", C["soft"]),
                  ("검색으로 고른 문단", C["soft"]), ("검색으로 고른 문단", C["soft"])]:
        box(ax, 0.6, y - 0.55, 4.2, 0.48, t, fc, fs=9.5)
        y -= 0.6
    ax.text(2.7, 0.55, "취약 예제는 근거가 항상 발췌 안, 그것도 맨 앞에 있음", ha="center", fontsize=9.5, color="#52606D")
    y = 3.2
    for t, fc in [("검색으로 고른 문단", C["soft"]), ("검색으로 고른 문단", C["soft"]),
                  ("★ 근거 문단 (있을 수도, 없을 수도)", "#FDF1E7"), ("검색으로 고른 문단", C["soft"])]:
        box(ax, 6.2, y - 0.55, 4.2, 0.48, t, fc, fs=9.5)
        y -= 0.6
    ax.text(8.3, 0.55, "정답을 모르므로 검색만으로 발췌 → 근거가 빠지거나 뒤에 위치", ha="center", fontsize=9.5, color="#52606D")
    arrow(ax, 4.95, 2.0, 6.05, 2.0, color=C["warn"], lw=2)
    ax.text(5.5, 2.2, "조건 차이", ha="center", fontsize=9.5, color=C["warn"])
    ax.text(5.5, 0.08, "그림 9. 학습 조건과 실제 사용 조건의 차이 (발췌 약 2,000토큰)", ha="center", fontsize=11.5, fontweight="bold")
    save(fig, "f09_mismatch")


def fig_deploy():
    wm = win["metrics"]
    names = ["원래 조건\n(근거 맨 앞)", "검색 발췌만\n(0단계)", "조각 판정\n최댓값 (A)", "조각 판정\n상위2 평균 (A)"]
    ms = [orig["metrics"], bm25["metrics"], wm["max"], wm["top2_mean"]]
    import numpy as np
    x = np.arange(len(names))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 3.9), gridspec_kw={"width_ratios": [1.7, 1]})
    for off, k, col, lab in ((-0.27, "precision", C["ft"], "정밀도"), (0, "recall", C["B"], "재현율"),
                             (0.27, "micro_f1", C["ink"], "F1")):
        vals = [m[k] for m in ms]
        a1.bar(x + off, vals, 0.26, color=col, label=lab)
        for xi, v in zip(x + off, vals):
            a1.text(xi, v + 0.015, f"{v:.2f}", ha="center", fontsize=8.5)
    a1.set_xticks(x, names)
    a1.set_ylim(0, 1.1)
    a1.legend(frameon=False, ncol=3, loc="upper right", fontsize=9)
    a1.grid(axis="y", color=C["grid"], lw=0.6)
    a1.set_axisbelow(True)
    a1.set_title("같은 모델(v2 ckpt-92), 같은 valid 183건 — 입력 구성만 다름")
    fp = [m["predicted_positive"] - round(m["recall"] * 50) for m in ms]
    miss = [50 - round(m["recall"] * 50) for m in ms]
    a2.bar(x - 0.2, miss, 0.38, color=C["warn"], label="놓친 취약 (50건 중)")
    a2.bar(x + 0.2, fp, 0.38, color=C["bad"], label="오탐 (133건 중)")
    for xi, v in zip(x - 0.2, miss):
        a2.text(xi, v + 0.6, str(v), ha="center", fontsize=9)
    for xi, v in zip(x + 0.2, fp):
        a2.text(xi, v + 0.6, str(v), ha="center", fontsize=9)
    a2.set_xticks(x, ["원래", "검색만", "조각 최댓값", "조각 상위2"], fontsize=9)
    a2.legend(frameon=False, fontsize=9)
    a2.grid(axis="y", color=C["grid"], lw=0.6)
    a2.set_axisbelow(True)
    a2.set_title("오류 건수")
    fig.suptitle("그림 12. 실제 사용 조건에서의 성능 점검", fontweight="bold", y=1.03)
    fig.tight_layout()
    save(fig, "f10_deploy")


def fig_coverage():
    cats = ["근거 전부 포함\n(6건)", "근거 일부 포함\n(15건)", "근거 없음\n(29건)"]
    o, b = [6 / 6, 14 / 15, 27 / 29], [5 / 6, 10 / 15, 13 / 29]
    import numpy as np
    x = np.arange(3)
    fig, ax = plt.subplots(figsize=(9, 3.3))
    ax.bar(x - 0.2, o, 0.38, color=C["ft"], label="원래 조건")
    ax.bar(x + 0.2, b, 0.38, color=C["warn"], label="검색 발췌만")
    for xi, v, t in zip(np.r_[x - 0.2, x + 0.2], o + b, ["6/6", "14/15", "27/29", "5/6", "10/15", "13/29"]):
        ax.text(xi, v + 0.02, t, ha="center", fontsize=9.5)
    ax.set_xticks(x, cats)
    ax.set_ylim(0, 1.15)
    ax.set_ylabel("재현율 (찾은 비율)")
    ax.legend(frameon=False, loc="upper right")
    ax.grid(axis="y", color=C["grid"], lw=0.6)
    ax.set_axisbelow(True)
    ax.set_title("그림 10. 검색 발췌에 정답 근거가 들어간 정도별 재현율 (valid 취약 50건)")
    save(fig, "f11_coverage")


def fig_windows():
    fig, ax = canvas(11, 3.5, (0, 11), (0, 3.5))
    ax.text(0.2, 3.1, "보고서 전체 (문단 순서대로)", fontsize=10, color="#52606D")
    n = 22
    for i in range(n):
        fc = "#FBE3E1" if i in (12, 13) else "#EEF1F4"
        ax.add_patch(Rectangle((0.2 + i * 0.47, 2.45), 0.42, 0.45, fc=fc, ec="#9AA5B1", lw=0.8))
    ax.text(0.2 + 12.5 * 0.47 + 0.2, 2.2, "★ 근거", ha="center", fontsize=9, color=C["bad"])
    spans = [(0, 7), (5, 12), (10, 17), (15, 22)]
    for k, (a, b) in enumerate(spans):
        y = 1.55 - (k % 2) * 0.45
        ax.add_patch(FancyBboxPatch((0.2 + a * 0.47, y), (b - a) * 0.47 - 0.05, 0.32,
                                    boxstyle="round,pad=0.01", fc=[C["soft"], "#D6E4F5"][k % 2], ec=C["ft"], lw=1))
        p = [0.03, 0.12, 0.96, 0.08][k]
        ax.text(0.2 + (a + b) / 2 * 0.47, y + 0.16, f"조각 {k + 1}: p_weak {p:.2f}", ha="center", va="center", fontsize=9,
                color=C["bad"] if p >= 0.5 else C["ink"], fontweight="bold" if p >= 0.5 else "normal")
    ax.text(0.2, 0.45, "조각마다 판정 → 가장 높은 값(0.96)을 그 속성의 점수로 사용 → 근거가 어느 조각에 있든 찾을 수 있음.\n"
            "단점: 조각 수만큼 판정 횟수가 늘고(속성당 7~40회), 엉뚱한 조각 하나만 높아도 '취약'이 됨(오탐).",
            fontsize=9.8, va="center", linespacing=1.5)
    ax.text(5.5, 0.0, "그림 11. 조각(창) 판정: 보고서를 겹치는 조각으로 나눠 모두 판정 (예시 값)", ha="center",
            fontsize=11.5, fontweight="bold")
    save(fig, "f12_windows")


def fig_nover():
    ex = win["examples"]
    pos = Counter(min(e["n_over"], 6) for e in ex if e["label"])
    neg = Counter(min(e["n_over"], 6) for e in ex if not e["label"])
    ks = list(range(7))
    import numpy as np
    x = np.arange(len(ks))
    fig, ax = plt.subplots(figsize=(9.5, 3.3))
    ax.bar(x - 0.2, [neg[k] for k in ks], 0.38, color=C["base"], label="정답 비취약 (133건)")
    ax.bar(x + 0.2, [pos[k] for k in ks], 0.38, color=C["bad"], label="정답 취약 (50건)")
    for xi, v in zip(np.r_[x - 0.2, x + 0.2], [neg[k] for k in ks] + [pos[k] for k in ks]):
        if v:
            ax.text(xi, v + 1.5, str(v), ha="center", fontsize=9)
    ax.set_xticks(x, ["0개", "1개", "2개", "3개", "4개", "5개", "6개 이상"])
    ax.set(xlabel="0.5를 넘은 조각의 수", ylabel="예제 수")
    ax.legend(frameon=False)
    ax.grid(axis="y", color=C["grid"], lw=0.6)
    ax.set_axisbelow(True)
    ax.set_title("그림 13. 조각 판정에서 '취약'이 나온 조각 수 (방안 A, valid 183건)")
    save(fig, "f13_nover")


def fig_planB():
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3.5), gridspec_kw={"width_ratios": [1, 1.25]})
    vals = [212, 434, 487]
    labs = ["취약 조각\n(근거 포함, 106개×2회)", "비취약 '어려운' 조각\n(다른 속성 근거 포함)", "비취약 일반 조각"]
    a1.pie(vals, labels=[f"{l}\n{v}행" for l, v in zip(labs, vals)], colors=[C["bad"], C["warn"], C["base"]],
           startangle=90, counterclock=False, wedgeprops=dict(width=0.45, edgecolor="white"), textprops=dict(fontsize=9))
    a1.text(0, 0, "1,133행", ha="center", va="center", fontsize=12, fontweight="bold")
    a1.set_title("학습 데이터 구성")
    a2.axis("off")
    a2.set_xlim(0, 10)
    a2.set_ylim(0, 4)
    rows = [("", "v2 (현재 모델)", "방안 B"), ("입력", "근거 맨 앞 + 검색 발췌", "보고서 조각 (운영과 동일)"),
            ("비취약 학습", "검색 발췌", "조각, 절반은 오탐 유발 조각"), ("학습 행", "361행 × 2에폭", "1,133행 × 1에폭"),
            ("시간(T4)", "약 2시간 50분", "약 4시간")]
    for i, r in enumerate(rows):
        for j, t in enumerate(r):
            a2.text([0.1, 2.6, 6.3][j], 3.6 - i * 0.75, t, fontsize=9.8, fontweight="bold" if i == 0 or j == 0 else "normal",
                    color=[C["ink"], "#52606D", C["B"]][j] if i else C["ink"])
        a2.plot([0, 10], [3.35 - i * 0.75, 3.35 - i * 0.75], color=C["grid"], lw=0.7)
    a2.set_title("v2와 비교")
    fig.suptitle("그림 14. 방안 B: 실제 사용 방식(조각)과 같은 형식으로 다시 학습", fontweight="bold", y=1.02)
    save(fig, "f14_planB")


def fig_web():
    fig, ax = canvas(11, 3.0, (0, 11), (0, 3.0))
    steps = [("① PDF 업로드\n파일명에서 날짜·발전소·\n호기·사건명 자동 입력", C["soft"]),
             ("② 자동 판정\n40속성 × p_weak\n후보만 사유·근거 생성", "#D6E4F5"),
             ("③ 사람 검토\n확정 / 수정(이유) /\n드랍(이유) / 추가", C["soft3"]),
             ("④ 목록 등록\n검토 잠금,\n분석 결과 탭에 누적", C["soft3"]),
             ("⑤ 엑셀\n취약속성·근거 상세·\n사건 목록·원칙별 집계", C["soft2"])]
    w, gap = 1.95, 0.24
    for i, (t, fc) in enumerate(steps):
        x = 0.1 + i * (w + gap)
        box(ax, x, 0.75, w, 1.6, t, fc, fs=9.3)
        if i:
            arrow(ax, x - gap + 0.02, 1.55, x - 0.02, 1.55)
    ax.text(5.5, 0.25, "그림 15. 웹 검토 시스템의 작업 흐름 (뒤에서 llama.cpp로 모델 실행)", ha="center", fontsize=11.5, fontweight="bold")
    save(fig, "f15_web")


if __name__ == "__main__":
    for f in (fig_pipeline, fig_data, fig_qlora, fig_pweak, fig_checkpoints, fig_test, fig_dist, fig_principle,
              fig_mismatch, fig_deploy, fig_coverage, fig_windows, fig_nover, fig_planB, fig_web):
        f()
    # 보고서 본문에서 쓰는 수치(빌드 스크립트가 읽음)
    mb, mf = base_test["metrics"], ft_test["metrics"]
    facts = {"base_test": mb, "ft_test": mf, "base_valid": base_valid, "orig_valid": orig["metrics"],
             "bm25_valid": bm25["metrics"], "win_max": win["metrics"]["max"], "win_top2": win["metrics"]["top2_mean"],
             "cm_base": confusion(base_test["rows"]), "cm_ft": confusion(ft_test["rows"])}
    json.dump(facts, open(os.path.join(OUT, "facts.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→", OUT)
