#!/usr/bin/env python3
"""KHNP sLLM QLoRA 보고서 그림 생성기.
입력: data/report_data.json + 각 실행의 fp32 점수 파일(jsonl) + 골드 meta_valid.jsonl
출력: assets/figN_*.svg (벡터 원본, 글꼴은 path로 내장) + assets/figN_*.png (300 DPI, Word 삽입용)
실행: /workspace/.venv-report/bin/python build_charts.py
"""
import json, math
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from scipy.stats import pearsonr, spearmanr

ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT / "data" / "report_data.json").read_text(encoding="utf-8"))
ASSETS = ROOT / "assets"; ASSETS.mkdir(exist_ok=True)

# ---------- 글꼴: 실제 한글 글꼴을 찾아 등록(두부 문자 방지) ----------
FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/sand-box/google/Nanum Gothic/NanumGothic-Regular.ttf",
    "/usr/share/fonts/truetype/sand-box/google/Nanum Gothic/NanumGothic-Bold.ttf",
]
for f in FONT_CANDIDATES:
    if Path(f).exists():
        fm.fontManager.addfont(f)
for f in ["/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"]:
    if Path(f).exists():
        fm.fontManager.addfont(f)
names = {f.name for f in fm.fontManager.ttflist}
# Noto Sans CJK KR: 한글 + ①②③ + σ ρ − 모두 포함. 없으면 NanumGothic → DejaVu Sans 순서로 대체
KFONTS = [n for n in ("Noto Sans CJK KR", "Noto Sans CJK JP", "NanumGothic", "DejaVu Sans") if n in names]
KFONT = KFONTS[0]
plt.rcParams.update({
    "font.family": KFONTS, "mathtext.fontset": "dejavusans", "axes.unicode_minus": False, "svg.fonttype": "path",
    "font.size": 11, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": "#8A97A8", "axes.labelcolor": "#1B365D", "xtick.color": "#33415C", "ytick.color": "#33415C",
    "axes.grid": True, "grid.color": "#E3E8EF", "grid.linewidth": 0.8, "figure.dpi": 100,
})
NAVY, SLATE, TEAL, AMBER, GRAY, LIGHT = "#1B365D", "#3B6998", "#2A9D8F", "#E76F51", "#8A97A8", "#F4F6F9"
GOLD_W, GOLD_N = AMBER, SLATE   # 골드 취약 / 비취약 색

def save(fig, stem):
    fig.savefig(ASSETS / f"{stem}.svg", bbox_inches="tight")
    fig.savefig(ASSETS / f"{stem}.png", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("saved", stem)

RUNS = {r["id"]: r for r in DATA["runs_current"]}
FOLDS = ["fold_0", "fold_1", "fold_2"]

def _local(path, kind):
    """기록된 절대 경로가 없으면 저장소 안의 사본(data/scores, data/meta_valid/<fold>)을 쓴다."""
    if Path(path).exists():
        return path
    if kind == "score":
        alt = ROOT / "data" / "scores" / Path(path).name
    else:
        alt = ROOT / "data" / "meta_valid" / Path(path).parent.name / Path(path).name
    return str(alt) if alt.exists() else path

def load_rows(run):
    """(case, attr) -> (p_weak, logit=logp_true-logp_false, gold_weak)"""
    meta = _local(DATA["meta"]["sources"]["meta_valid_pattern"].format(fold=run["fold"]), "meta")
    preds = {}
    for line in open(_local(run["score_file"], "score"), encoding="utf-8"):
        c = json.loads(line)
        for a in c["attributes"]:
            preds[(c["case_id"], a["attribute"])] = a
    out = {}
    for line in open(meta, encoding="utf-8"):
        m = json.loads(line); k = (m["case_id"], m["attributes"][0]); a = preds[k]
        out[k] = (float(a["p_weak"]), float(a["logp_true"]) - float(a["logp_false"]), bool(m["labels"][0]))
    return out

# =====================================================================
# 그림 1. 파이프라인
# =====================================================================
def fig1():
    fig, ax = plt.subplots(figsize=(9.8, 6.9)); ax.set_xlim(0, 110); ax.set_ylim(0, 72); ax.axis("off"); ax.grid(False)
    def box(x, y, w, h, title, body, fc, ec, tc="white", bc="white"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.6", fc=fc, ec=ec, lw=1.4))
        ax.text(x + w / 2, y + h - 2.6, title, ha="center", va="top", fontsize=10.8, fontweight="bold", color=tc)
        ax.text(x + w / 2, y + h - 7.2, body, ha="center", va="top", fontsize=8.9, color=bc, linespacing=1.4)
    def arrow(x1, y1, x2, y2, c=NAVY):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=14, lw=1.6, color=c))
    # 1행: 데이터 준비
    ax.text(1, 70.3, "① 데이터 준비", fontsize=11, fontweight="bold", color=NAVY)
    box(1, 50, 23, 18, "원전 사건보고서", "골드 38건 (커밋 619ed32ee7)\n확정 라벨 A/B 등급만\ntest 8건은 마지막 1회", NAVY, NAVY)
    box(29, 50, 24, 18, "사건 단위 3-Fold 분할", "fold_0 196속성 / 취약 62\nfold_1 195 / 23\nfold_2 172 / 26", SLATE, SLATE)
    box(58, 50, 24, 18, "BM25 발췌 + 속성 질문", "보고서 문단 중 관련 부분\nmax_seq 2048 토큰\n학습·추론 발췌 동일", SLATE, SLATE)
    box(87, 50, 22, 18, "SFT 학습 데이터", "질문 → JSON 답\n{\"vulnerable\": true/false}\ntrain 269 / 327 / 340", SLATE, SLATE)
    for x in (24.6, 53.6, 82.6): arrow(x, 59, x + 3.8, 59)
    # 2행: 학습
    ax.text(16, 45.3, "② QLoRA 학습 (현행 레시피 lr2e5e2)", fontsize=11, fontweight="bold", color=NAVY)
    box(1, 24, 34, 18, "Mac M2 24GB · MLX", "gemma-4-E4B-it-qat-4bit (MLX 4bit)\n기본 모델 고정 + LoRA r16 (모든 층)\nfold당 약 5.5~8시간", TEAL, TEAL)
    box(38, 24, 34, 18, "공통 학습 설정", "LR 2e-5 · 2 에폭 · 유효 배치 8\nwarmup 5% → cosine 감소\nbalanced decision loss (가중 2)", "white", NAVY, NAVY, "#33415C")
    box(75, 24, 34, 18, "Colab 무료 T4 16GB · CUDA", "1차: google/gemma-4-E4B-it → NF4\n재실행: …-qat-q4_0-unquantized\nfp16 + GradScaler, QAT 학습 약 85분", TEAL, TEAL)
    arrow(98, 49.5, 98, 42.8); arrow(55, 49.5, 55, 42.8); arrow(12, 49.5, 12, 42.8)
    arrow(35.6, 33, 37.5, 33, GRAY); arrow(74.4, 33, 72.5, 33, GRAY)
    # 3행: 평가
    ax.text(30, 16.4, "③ 점수화 · 평가 · 채택 판정", fontsize=11, fontweight="bold", color=NAVY)
    box(1, 1, 26, 13.5, "fp32 판정 점수화", "logit = log p(true) − log p(false)\np_weak = σ(logit)", NAVY, NAVY)
    box(30, 1, 26, 13.5, "지표 계산", "AUC · F1@0.5 · 최적 임계\nsd(logit p) (모집단 sd)", SLATE, SLATE)
    box(59, 1, 24, 13.5, "채택 기준", "AUC > 기준선(사전 AUC)\n그리고 sd(logit p) ≥ 1", AMBER, AMBER)
    box(86, 1, 23, 13.5, "다음 단계", "v1.1: 3-fold OOF·앙상블 완료\n남은 것: LOFO·보정 판단\n→ test 8건 1회 채점", "white", GRAY, NAVY, "#33415C")
    arrow(12, 23.5, 12, 15.3)
    ax.plot([98, 98, 18], [23.5, 20.2, 20.2], color=GRAY, lw=1.6); arrow(18, 20.2, 18, 15.3, GRAY)
    ax.text(58, 20.9, "학습된 LoRA 어댑터 → 같은 점수화 코드", fontsize=8, color="#55606E", ha="center")
    for x in (27.6, 56.6, 83.6): arrow(x, 7.7, x + 2.3, 7.7)
    save(fig, "fig1_pipeline")

# =====================================================================
# 그림 2. Fold별 AUC + sd(logit p)
# =====================================================================
def fig2():
    leg = DATA["legacy_by_fold"]
    def cur(seed, key):
        out = []
        for f in FOLDS:
            r = next((x for x in DATA["runs_current"] if x["platform"] == "Mac" and x["seed"] == seed and x["fold"] == f), None)
            out.append(None if r is None else r[key])
        return out
    colab = next(x for x in DATA["runs_current"] if x["platform"] == "Colab" and x["fold"] == "fold_0")
    colab_old = next(x for x in DATA["runs_current"] if x["platform"] == "Colab-old" and x["fold"] == "fold_0")
    series = [
        ("이전 lr 3e-5 · s0", leg["lr3e5 s0"]["auc"], leg["lr3e5 s0"]["sd"], "#C9D3E0", None),
        ("이전 lr 3e-5 · s1", leg["lr3e5 s1"]["auc"], leg["lr3e5 s1"]["sd"], "#A9B8CC", None),
        ("현행 lr 2e-5×2에폭 · Mac s1", cur(1, "auc"), cur(1, "sd_logit_p"), SLATE, None),
        ("현행 lr 2e-5×2에폭 · Mac s0", cur(0, "auc"), cur(0, "sd_logit_p"), NAVY, None),
        ("현행 · Colab QAT s0", [colab["auc"], None, None], [colab["sd_logit_p"], None, None], TEAL, "//"),
        ("현행 · Colab s0 (구 베이스 NF4)", [colab_old["auc"], None, None], [colab_old["sd_logit_p"], None, None], "#B7D9D3", "xx"),
    ]
    prior = [DATA["folds"][f]["prior_auc"] for f in FOLDS]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 10.2), gridspec_kw={"height_ratios": [1.15, 1]})
    x = np.arange(3); w = 0.135; off = (len(series) - 1) / 2
    for i, (name, auc, sd, c, h) in enumerate(series):
        xs = x + (i - off) * w
        for j in range(3):
            if auc[j] is None:
                continue
            a1.bar(xs[j], auc[j] - 0.75, w, bottom=0.75, color=c, ec="white", hatch=h, label=name if j == [k for k in range(3) if auc[k] is not None][0] else None)
            ok = auc[j] > prior[j]
            dark = c in (NAVY, SLATE, TEAL)
            lab = f"{auc[j]:.3f}" + (" ✓" if ok else "")
            if auc[j] < 0.875:   # 낮은 막대: 숫자를 막대 위에 가로로 (축 라벨과 겹침 방지)
                a1.text(xs[j], auc[j] + 0.004, lab, ha="center", va="bottom", fontsize=7.4,
                        color=NAVY, fontweight=("bold" if ok else "normal"))
            else:
                a1.text(xs[j], 0.754, lab, ha="center", va="bottom", fontsize=8.6, rotation=90,
                        color=("white" if dark else NAVY), fontweight=("bold" if ok else "normal"))
    for j in range(3):
        a1.plot([x[j] - 3.2 * w, x[j] + 3.2 * w], [prior[j]] * 2, color=AMBER, lw=2.2, ls="--", label="기준선(사전 AUC)" if j == 0 else None)
    a1.set_xticks(x, [f"{f}  (취약 {DATA['folds'][f]['weak']}/{DATA['folds'][f]['n_attr']})\n기준선 {DATA['folds'][f]['prior_auc']:.4f}" for f in FOLDS])
    a1.text(0.99, 1.005, "막대 아래 숫자 = AUC,  ✓ = 기준선 초과", transform=a1.transAxes, ha="right", va="bottom", fontsize=9, color=NAVY)
    a1.set_ylim(0.75, 0.99); a1.set_ylabel("ROC-AUC (높을수록 좋음)")
    a1.set_title("(a) Fold별 AUC: 레시피·시드·플랫폼 비교")
    a1.legend(fontsize=8.6, loc="upper left", ncol=2, frameon=True, framealpha=0.95)
    # (b) sd
    for i, (name, auc, sd, c, h) in enumerate(series):
        xs = x + (i - off) * w
        for j in range(3):
            if sd[j] is None: continue
            a2.bar(xs[j], sd[j], w, color=c, ec="white", hatch=h)
            a2.text(xs[j], sd[j] * 1.08, f"{sd[j]:.2f}" if sd[j] < 10 else f"{sd[j]:.1f}", ha="center", va="bottom", fontsize=8.6, rotation=90)
    a2.set_yscale("log"); a2.set_ylim(0.04, 90)
    a2.set_yticks([0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20]); a2.set_yticklabels(["0.05", "0.1", "0.2", "0.5", "1", "2", "5", "10", "20"]); a2.minorticks_off()
    a2.axhline(1.0, color=AMBER, lw=2.2, ls="--")
    a2.axhspan(0.04, 1.0, color=AMBER, alpha=0.06)
    a2.text(2.55, 80, "주황 점선 = 채택 하한 sd 1\n음영 = 퍼짐 부족(확률이 한곳에 몰림)", fontsize=9, color=AMBER, va="top", ha="right", fontweight="bold")
    a2.set_xticks(x, FOLDS); a2.set_ylabel("sd(logit p), 로그 축 (모집단 sd)")
    a2.set_title("(b) 점수 퍼짐 sd(logit p): 1 이상이어야 통과")
    fig.tight_layout(); save(fig, "fig2_auc_by_fold")

# =====================================================================
# 그림 3. 검증 손실 곡선
# =====================================================================
def fig3():
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 9.4), gridspec_kw={"height_ratios": [1.25, 1]})
    style = {"R26": (NAVY, "-", "o", 2.4), "R27": (TEAL, "-", "s", 2.4), "R28": (AMBER, "-", "^", 2.4),
             "R23": ("#9AA9BD", "--", None, 1.2), "R24": ("#7FB8B0", "--", None, 1.2), "R25": ("#C9A9A0", "--", None, 1.2)}
    for rid in ["R23", "R24", "R25", "R26", "R27", "R28"]:
        r = RUNS[rid]; c, ls, mk, lw = style[rid]; it, v = r["val_loss"]["iters"], r["val_loss"]["values"]
        a1.plot(it, v, color=c, ls=ls, marker=mk, lw=lw, ms=5, label=f"{r['label']} ({rid})", zorder=3 if mk else 2)
        if mk:
            k = int(np.argmin(v)); a1.scatter([it[k]], [v[k]], s=140, facecolors="none", edgecolors=AMBER, lw=2, zorder=4)
            if k == len(v) - 1 and rid == "R28":
                a1.annotate(f"최저 = 최종 {v[k]:.3f} (iter {it[k]})", (it[k], v[k]), xytext=(-12, 22), textcoords="offset points", fontsize=8, color=c, fontweight="bold", ha="right")
            elif k == len(v) - 1:
                a1.annotate(f"최저 = 최종 {v[k]:.3f}\n(iter {it[k]})", (it[k], v[k]), xytext=(-105, -16), textcoords="offset points", fontsize=8, color=c, fontweight="bold")
            elif rid == "R28":
                a1.annotate(f"최저 {v[k]:.3f} (iter {it[k]})", (it[k], v[k]), xytext=(-118, -14), textcoords="offset points", fontsize=8, color=c, fontweight="bold")
                a1.annotate(f"최종 {v[-1]:.3f}", (it[-1], v[-1]), xytext=(-150, 34), textcoords="offset points", fontsize=8, color=c, fontweight="bold", ha="right")
            else:
                a1.annotate(f"최저 {v[k]:.3f}\n(iter {it[k]})", (it[k], v[k]), xytext=(8, 10), textcoords="offset points", fontsize=8, color=c, fontweight="bold")
                a1.annotate(f"최종 {v[-1]:.3f}", (it[-1], v[-1]), xytext=(-48, 8), textcoords="offset points", fontsize=8, color=c, fontweight="bold")
    for f, c in (("fold_0", NAVY), ("fold_1", TEAL), ("fold_2", AMBER)):
        e = DATA["folds"][f]["iters"] / 2
        a1.axvline(e, color=c, ls=":", lw=1.2); a1.text(e + 4, 0.86 if f != "fold_2" else 2.05, f"{f} 1에폭 끝", fontsize=8.5, color=c, va="bottom", rotation=90)
    a1.set_xlabel("학습 반복(iter)"); a1.set_ylabel("검증 손실 (균형 판정 손실, 낮을수록 좋음)")
    a1.set_title("(a) Mac MLX 현행 레시피: s0 굵은 실선, s1 얇은 점선(참고)")
    a1.set_ylim(0.8, 6.0); a1.legend(fontsize=9, loc="upper left", bbox_to_anchor=(0.12, 1.0), ncol=2, framealpha=0.95)
    for rid, c, ls, mk in (("C-QAT-s0f0", TEAL, "-", "D"), ("C-S7", GRAY, "--", "x")):
        r = RUNS[rid]; it, v = r["val_loss"]["iters"], r["val_loss"]["values"]
        a2.plot(it, v, color=c, ls=ls, marker=mk, lw=2.4 if ls == "-" else 1.6, ms=5, label=r["label"])
        k = int(np.argmin(v)); a2.scatter([it[k]], [v[k]], s=140, facecolors="none", edgecolors=AMBER, lw=2, zorder=4)
        if rid == "C-QAT-s0f0":
            a2.annotate(f"QAT 최저 {v[k]:.4f} (iter {it[k]})\n이후 다시 조금 상승", (it[k], v[k]), xytext=(14, -34), textcoords="offset points", fontsize=8, color=c, fontweight="bold")
        else:
            a2.annotate(f"구 베이스 최저 {v[k]:.4f} (iter {it[k]})\n이후 다시 상승", (it[k], v[k]), xytext=(12, 26), textcoords="offset points", fontsize=8, color="#55606E", fontweight="bold")
        a2.plot([480, 544], [v[-1], v[-1]], color=GRAY, ls=":", lw=1)
        a2.text(544, v[-1] + (0.25 if rid == "C-S7" else -0.55), "iter 544\n미기록", fontsize=7.5, color=GRAY, ha="center")
    a2.axvline(272, color=TEAL, ls=":", lw=1.2); a2.text(276, 7.7, "1에폭 끝", fontsize=7.5, color=TEAL, va="top")
    a2.set_xlim(-20, 580); a2.set_ylim(2.2, 8.3)
    a2.set_xlabel("학습 반복(iter)"); a2.set_ylabel("검증 손실 (Colab, 검증 196개 전체)")
    a2.set_title("(b) Colab T4 s0 fold_0: QAT 베이스 vs 구 베이스 NF4"); a2.legend(fontsize=9, loc="upper right")
    fig.tight_layout(); save(fig, "fig3_val_loss")

# =====================================================================
# 그림 4-1. p_weak / logit 분포,  그림 4-2. 임계값별 F1
# =====================================================================
def fig4():
    ids = ["R26", "R27", "R28", "C-QAT-s0f0"]
    fig, axes = plt.subplots(2, 4, figsize=(14.2, 7.8))
    for j, rid in enumerate(ids):
        r = RUNS[rid]; rows = list(load_rows(r).values())
        p = np.array([x[0] for x in rows]); d = np.array([x[1] for x in rows]); y = np.array([x[2] for x in rows])
        ax = axes[0, j]; bins = np.linspace(0, 1, 21)
        ax.hist([p[~y], p[y]], bins=bins, stacked=True, color=[GOLD_N, GOLD_W], ec="white", lw=0.5, label=["골드 비취약", "골드 취약"])
        ax.axvline(0.5, color=GRAY, ls="--", lw=1.4); ax.axvline(r["best_thr"], color=TEAL, lw=2)
        ax.text(0.5, ax.get_ylim()[1] * 0.97, " 0.5", color=GRAY, fontsize=8, va="top")
        bt = r["best_thr"]
        ax.text(bt, ax.get_ylim()[1] * 0.80, f" 최적 {bt:.3f} " if bt < 0.7 else f"최적 {bt:.3f} ", color=TEAL, fontsize=8.2, fontweight="bold", ha=("left" if bt < 0.7 else "right"), va="top")
        ax.set_title(f"{r['label'].replace(' (구 베이스 NF4)', '\n(구 베이스 NF4)')} ({rid})\nAUC {r['auc']:.4f} · F1@0.5 {r['f1_05']:.3f}", fontsize=10.5)
        ax.set_xlabel("p_weak (취약 확률)"); ax.set_ylabel("속성 수") if j == 0 else None
        if j == 0: ax.legend(fontsize=8, loc="upper right", bbox_to_anchor=(1.0, 0.72))
        ax2 = axes[1, j]; lo, hi = math.floor(d.min()), math.ceil(d.max()); bins = np.arange(lo, hi + 1, 1.0)
        ax2.hist([d[~y], d[y]], bins=bins, stacked=True, color=[GOLD_N, GOLD_W], ec="white", lw=0.5)
        ax2.axvline(0, color=GRAY, ls="--", lw=1.4)
        lt = math.log(bt / (1 - bt)); ax2.axvline(lt, color=TEAL, lw=2)
        ax2.set_xlabel("logit p = log p(true) − log p(false)"); ax2.set_ylabel("속성 수") if j == 0 else None
        ax2.set_ylim(0, ax2.get_ylim()[1] * 1.42)
        ax2.text(0.98, 0.97, f"sd = {d.std():.3f} (모집단)\n평균 = {d.mean():.2f}\n범위 {d.min():.1f} ~ {d.max():.1f}", transform=ax2.transAxes, fontsize=8, va="top", ha="right",
                 bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#C9D3E0"))
    fig.tight_layout(); save(fig, "fig4_score_distribution")

    # 4-2 임계값별 F1 (logit 척도 x축)
    fig, ax = plt.subplots(figsize=(10, 5.0))
    spec = [("R26", NAVY, "-"), ("R27", TEAL, "-"), ("R28", AMBER, "-"), ("R24", "#7FB8B0", "--"), ("C-QAT-s0f0", "#6C8EBF", "-."), ("C-S7", GRAY, ":")]
    ts = np.concatenate([np.linspace(0.002, 0.05, 60), np.linspace(0.05, 0.95, 300), np.linspace(0.95, 0.9985, 120)])
    for rid, c, ls in spec:
        r = RUNS[rid]; rows = list(load_rows(r).values())
        p = np.array([x[0] for x in rows]); y = np.array([x[2] for x in rows])
        f1 = []
        for t in ts:
            dec = p >= t; tp = (dec & y).sum(); fp = (dec & ~y).sum(); fn = (~dec & y).sum()
            f1.append(2 * tp / (2 * tp + fp + fn) if tp else 0)
        ax.plot(ts, f1, color=c, ls=ls, lw=2.2 if ls == "-" else 1.6, label=f"{r['label']} ({rid}) · 최적 {r['best_thr']:.3f}")
        ax.scatter([r["best_thr"]], [r["best_f1"]], color=c, s=45, zorder=4, ec="white")
    ax.axvline(0.5, color=AMBER, ls="--", lw=1.8); ax.text(0.5, 0.06, " 고정 임계 0.5", color=AMBER, fontsize=8.5, fontweight="bold")
    ax.set_xscale("logit"); ax.set_xlim(0.002, 0.9985)
    ax.set_xticks([0.005, 0.01, 0.05, 0.1, 0.3, 0.5, 0.7, 0.9, 0.95, 0.99, 0.995]); ax.set_xticklabels(["0.005", "0.01", "0.05", "0.1", "0.3", "0.5", "0.7", "0.9", "0.95", "0.99", "0.995"])
    ax.minorticks_off()
    ax.set_xlabel("판정 임계값 (logit 눈금: 양 끝을 넓혀 보여줌)"); ax.set_ylabel("micro F1"); ax.set_ylim(0, 0.85)
    ax.set_title("임계값별 F1: fold_0은 낮은 임계, fold_1은 높은 임계에서 최고")
    ax.legend(fontsize=8.6, loc="lower center", ncol=3)
    fig.tight_layout(); save(fig, "fig4b_threshold_sweep")

# =====================================================================
# 그림 5. 시드 간 / 플랫폼 간 산점도
# =====================================================================
def fig5():
    pairs = [("R27", "R24", "(a) 시드 간: fold_1\nMac s0 vs Mac s1"), ("R28", "R25", "(b) 시드 간: fold_2\nMac s0 vs Mac s1"),
             ("R26", "C-QAT-s0f0", "(c) 플랫폼 간: fold_0\nMac s0 vs Colab QAT s0")]
    fig, axes = plt.subplots(1, 3, figsize=(15.6, 5.6))
    for ax, (a, b, title) in zip(axes, pairs):
        A, B = load_rows(RUNS[a]), load_rows(RUNS[b]); ks = sorted(set(A) & set(B))
        x = np.array([A[k][1] for k in ks]); yv = np.array([B[k][1] for k in ks]); g = np.array([A[k][2] for k in ks])
        agree = np.mean((np.array([A[k][0] for k in ks]) >= 0.5) == (np.array([B[k][0] for k in ks]) >= 0.5))
        lim = (min(x.min(), yv.min()) - 1, max(x.max(), yv.max()) + 1)
        ax.plot(lim, lim, color=GRAY, ls=":", lw=1.2, label="y = x (완전 일치선)")
        ax.axhline(0, color=GRAY, lw=0.9); ax.axvline(0, color=GRAY, lw=0.9)
        ax.scatter(x[~g], yv[~g], s=22, color=GOLD_N, alpha=0.65, ec="white", lw=0.4, label="골드 비취약")
        ax.scatter(x[g], yv[g], s=30, color=GOLD_W, alpha=0.9, ec="white", lw=0.4, marker="D", label="골드 취약")
        ax.set_xlim(lim); ax.set_ylim(lim)
        ax.set_xlabel(f"{RUNS[a]['label']} ({a})  logit p"); ax.set_ylabel(f"{RUNS[b]['label'].replace(' (구 베이스 NF4)', '')} ({b})  logit p")
        ax.set_title(title, fontsize=10.5)
        txt = f"n = {len(ks)}\nPearson r = {pearsonr(x, yv)[0]:.3f}\nSpearman ρ = {spearmanr(x, yv)[0]:.3f}\n0.5 판정 일치율 = {agree*100:.1f}%"
        ax.text(0.03, 0.97, txt, transform=ax.transAxes, va="top", fontsize=9, bbox=dict(boxstyle="round,pad=0.4", fc="white", ec=NAVY, lw=1))
        ax.text(0.97, 0.03, "오른쪽 위: 둘 다 취약\n왼쪽 아래: 둘 다 비취약", transform=ax.transAxes, ha="right", va="bottom", fontsize=7.8, color="#55606E")
        ax.legend(fontsize=8, loc="lower left", bbox_to_anchor=(0.0, 0.62) if a == "R27" else (0.0, 0.62))
    fig.tight_layout(); save(fig, "fig5_agreement_scatter")

# =====================================================================
# 그림 6. Colab T4 메모리 예산
# =====================================================================
def fig6():
    c = DATA["colab"]; o, f = c["oom"], c["after_fix"]
    fig, ax = plt.subplots(figsize=(10, 4.4)); ax.set_axisbelow(True)
    ax.barh(1, o["already_allocated_gib"], color=SLATE, height=0.5, label="이미 할당된 GPU 메모리")
    ax.barh(1, o["requested_gib"], left=o["already_allocated_gib"], color=AMBER, height=0.5, hatch="//", ec="white", label="추가 요청: PLE fp32 캐스팅")
    ax.text(o["already_allocated_gib"] / 2, 1, f"{o['already_allocated_gib']:.2f} GiB", ha="center", va="center", color="white", fontweight="bold")
    ax.text(o["already_allocated_gib"] + o["requested_gib"] / 2, 1, f"+{o['requested_gib']:.2f} GiB 요청 → OOM", ha="center", va="center", color="white", fontweight="bold")
    ax.barh(0, f["gpu_after_lora_gib"], color=TEAL, height=0.5, label="수정 후: LoRA 부착 후 상주 메모리")
    ax.barh(0, f["peak_mem_gb"] - f["gpu_after_lora_gib"], left=f["gpu_after_lora_gib"], color="#9ED3CB", height=0.5, label="수정 후: 학습 중 추가(활성값 등) → peak")
    ax.text(f["gpu_after_lora_gib"] / 2, 0, f"{f['gpu_after_lora_gib']:.2f}", ha="center", va="center", color="white", fontweight="bold")
    ax.text(f["peak_mem_gb"] + 0.3, 0, f"peak {f['peak_mem_gb']:.2f} GB", va="center", color=NAVY, fontsize=9, fontweight="bold")
    ax.text(0.1, -0.42, f"※ PLE(embed_tokens_per_layer) {f['ple_on_cpu_gib']:.2f} GiB는 CPU 메모리로 옮김, vision/audio 타워 약 {f['vision_audio_removed_gib']:.2f} GiB 제거", va="center", color="#55606E", fontsize=8)
    ax.axvline(o["vram_gib"], color=AMBER, lw=2.4, ls="--"); ax.text(o["vram_gib"] + 0.2, 1.42, f"T4 사용 가능 VRAM {o['vram_gib']} GiB", color=AMBER, fontweight="bold", fontsize=9)
    ax.set_yticks([1, 0], ["1차 시도 (19:48)\nprepare_model_for_kbit_training", "2차 성공 (20:19)\n메모리 절약 수정 후"])
    ax.set_xlim(0, 22); ax.set_ylim(-0.62, 1.7); ax.set_xlabel("GPU 메모리 (GiB, peak 값은 로그 표기 GB)")
    ax.set_title("Colab T4 메모리 예산: 왜 OOM이 났고 어떻게 줄였나")
    ax.legend(fontsize=7.8, loc="lower right", ncol=2, bbox_to_anchor=(1.0, 0.1)); ax.grid(axis="y", visible=False)
    fig.tight_layout(); save(fig, "fig6_colab_memory")

if __name__ == "__main__":
    print("font:", KFONT)
    fig1(); fig2(); fig3(); fig4(); fig5(); fig6()
