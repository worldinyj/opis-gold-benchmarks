# -*- coding: utf-8 -*-
"""오프라인 테스트(MLX·네트워크 불필요): python -m unittest discover -s tests -v"""
import collections
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import gold_source as G  # noqa: E402
import prompts as P  # noqa: E402
import eval_gold as E  # noqa: E402
from build_data import resolve_tokenizer  # noqa: E402

REPO = G.resolve_repo(None)
PY = sys.executable
SMALL = "ROOT-001,ROOT-002,ROOT-012,ROOT-023,ROOT-031,ROOT-004,ROOT-014"


def run(*args):
    r = subprocess.run([PY, *args], cwd=HERE, capture_output=True, text=True)
    if r.returncode != 0:
        raise AssertionError(r.stdout + r.stderr)
    return r.stdout


class TestGold(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tax = G.load_taxonomy(REPO)
        cls.sp = G.load_splits(REPO)
        cls.labels = G.load_labels(REPO, None)
        cls.tc = P.TokenCounter(P.load_hf_tokenizer(resolve_tokenizer(None)))

    def test_pin(self):
        self.assertEqual(G.check_pin(REPO), G.load_pin()["commit"])

    def test_splits(self):
        self.assertEqual(len(self.sp["test"]), 8)
        self.assertEqual([len(self.sp[f]) for f in G.FOLDS], [8, 8, 7, 7])
        allc = self.sp["test"] + self.sp["cv_pool"]
        self.assertEqual(len(set(allc)), 38)
        tr, va = G.split_cases(self.sp, "fold_2")
        self.assertFalse(set(tr) & set(va))
        self.assertFalse(set(tr) & set(self.sp["test"]))

    def test_label_counts(self):
        u = [l for l in self.labels.values() if l.usable]
        self.assertEqual(sum(l.vulnerable for l in u), 166)
        self.assertEqual(sum(not l.vulnerable for l in u), 796)
        self.assertTrue(all(l.grade == "B" for l in u))
        self.assertFalse(any(l.usable for l in self.labels.values() if l.grade == "X"))
        self.assertEqual({l.loss_weight for l in u}, {0.5, 1.0})

    def test_expert_override_hook(self):
        masked = next(k for k, l in self.labels.items() if l.status == "MASKED_INSUFFICIENT")
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as f:
            f.write(json.dumps({"case_id": masked[0], "attribute": masked[1], "decision": "weak", "reviewer": "test"}) + "\n")
        L = G.load_labels(REPO, Path(f.name))
        os.unlink(f.name)
        self.assertTrue(L[masked].usable and L[masked].vulnerable and L[masked].grade == "A" and L[masked].loss_weight == 1.0)

    def test_bm25_same_as_repo(self):
        scripts = REPO / "scripts"
        if not (scripts / "build_qlora_dataset.py").exists():
            self.skipTest("골드 저장소 scripts/ 없음(스냅샷)")
        sys.path.insert(0, str(scripts))
        import build_qlora_dataset as B
        paras = G.Paragraphs(REPO).of("ROOT-005")
        q = "WP2 변경관리 " + self.tax.by_code["WP2"]["definition"]
        self.assertEqual([p["para_id"] for _s, p in B.rank_paragraphs_bm25(q, paras)][:50],
                         [p["para_id"] for _s, p in G.rank_paragraphs_bm25(q, paras)][:50])

    def test_parse_robust(self):
        self.assertTrue(P.parse_single("PA1", '```json\n{"vulnerable": true, "rationale": "x", "evidence": []}\n```')["vulnerable"])
        self.assertTrue(P.parse_single("PA1", 'blah {"vulnerable": "true", "rationale": "{x}"} tail')["parse_ok"])
        self.assertFalse(P.parse_single("PA1", "<|channel>thought\nhm<channel|>{\"vulnerable\": false}")["vulnerable"])
        self.assertFalse(P.parse_single("PA1", "판정 불가")["parse_ok"])
        g = P.parse_group(["QA1", "QA2"], '{"principle":"QA","attributes":[{"attribute":"QA2","vulnerable":true,"evidence":[{"span_id":"a","quote":"b"}]}]}')
        self.assertEqual([x["parse_ok"] for x in g], [False, True])

    def test_group_chunks(self):
        self.assertEqual([len(c) for c in P.group_chunks(self.tax.attrs_of("LA"))], [3, 3, 2])
        self.assertEqual(sum(len(P.group_chunks(self.tax.attrs_of(p))) for p in self.tax.principles), 18)

    def test_build_small_and_leakage(self):
        with tempfile.TemporaryDirectory() as d:
            for fmt, seq in (("single", 2048), ("group", 3072)):
                run("build_data.py", "--split", "fold_0", "--max-seq", str(seq), "--format", fmt, "--out", d, "--cases", SMALL)
                base = Path(d) / f"{fmt}_s{seq}_sample" / "fold_0"
                meta = [json.loads(l) for l in open(base / "meta_train.jsonl", encoding="utf-8")]
                tr_cases = {m["case_id"] for m in meta}
                self.assertTrue(tr_cases)
                self.assertFalse(tr_cases & set(self.sp["test"]), "시험 사건이 학습에 들어감")
                self.assertFalse(tr_cases & set(self.sp["fold_0"]), "검증 fold 가 학습에 들어감")
                for split in ("train", "valid", "test"):
                    for line in open(base / f"{split}.jsonl", encoding="utf-8"):
                        r = json.loads(line)
                        self.assertEqual([m["role"] for m in r["messages"]], ["system", "user", "assistant"])
                        self.assertLessEqual(self.tc.chat(r["messages"]), seq - 8)  # SEQ_FIT_MARGIN
                        ans = json.loads(r["messages"][-1]["content"])
                        items = ans["attributes"] if fmt == "group" else [ans]
                        for it in items:
                            for e in it["evidence"]:
                                self.assertIn(f"[{e['span_id']}]", r["messages"][1]["content"], "근거 문단이 프롬프트에 없음")
                ws = [w for m in meta if not m.get("dropped") for w in m["loss_weights"]]
                full = sum(1 for (c, a), l in self.labels.items() if c in tr_cases and l.usable and l.loss_weight == 1.0)
                self.assertGreaterEqual(sum(1 for w in ws if w == 1.0), full - 2)   # 1.0 은 전부(2048 초과 긴 양성 몇 건 허용)
                half = sum(1 for (c, a), l in self.labels.items() if c in tr_cases and l.usable and l.loss_weight == 0.5)
                self.assertLess(sum(1 for w in ws if w == 0.5), half)             # 0.5 는 일부만

    def test_mock_infer_eval(self):
        with tempfile.TemporaryDirectory() as d:
            cases = "ROOT-004,ROOT-005,ROOT-014"
            for mode, fmt, check in (("oracle", "single", 1.0), ("fence", "group", 1.0), ("negative", "single", 0.0), ("garbage", "single", 0.0)):
                out = Path(d) / f"{mode}_{fmt}.jsonl"
                run("infer_gold.py", "--mock", mode, "--format", fmt, "--max-seq", "2048" if fmt == "single" else "3072",
                    "--cases", cases, "--out", str(out), "--retries", "0")
                run("eval_gold.py", "--pred", str(out), "--cases", cases, "--out", str(Path(d) / mode))
                m = json.loads((Path(d) / mode / "metrics.json").read_text(encoding="utf-8"))["model"]
                self.assertAlmostEqual(m["attribute_micro"]["f1"], check, msg=mode)
                if mode in ("oracle", "fence"):
                    self.assertEqual(m["evidence"]["quote_in_span_rate"], 1.0)
                    self.assertEqual(m["json_parse_fail_rate"], 0.0)
                if mode == "garbage":
                    self.assertEqual(m["json_parse_fail_rate"], 1.0)

    def test_score_only_threshold_sweep(self):
        import infer_gold as I
        self.assertAlmostEqual(I.p_weak_from_logps(-3.0, -0.05), 1 / (1 + 2.718281828 ** (3.0 - 0.05)), places=4)
        self.assertEqual(I.p_weak_from_logps(-1e4, 0.0), 0.0)
        self.assertEqual(I.p_weak_from_logps(0.0, -1e4), 1.0)
        self.assertEqual(E.auc_of([0.9, 0.8], [0.1, 0.2]), 1.0)
        self.assertEqual(E.auc_of([0.5], [0.5]), 0.5)
        hf = P.load_hf_tokenizer(resolve_tokenizer(None))
        common, t, f = I.decision_ids(hf)
        self.assertNotEqual(t, f)
        self.assertEqual(hf.decode([t]).strip(), "true")
        self.assertEqual(hf.decode([f]).strip(), "false")
        full = hf.apply_chat_template([{"role": "user", "content": "q"}, {"role": "assistant", "content": '{"vulnerable": true}'}],
                                      tokenize=True, return_dict=False)
        full = full["input_ids"] if hasattr(full, "keys") else list(full)
        pi = I.chat_prompt_ids(hf, [{"role": "user", "content": "q"}])
        self.assertEqual(full[:len(pi) + len(common)], pi + common)        # 학습 때 토큰화와 같은 자리
        self.assertEqual(full[len(pi) + len(common)], t)
        with tempfile.TemporaryDirectory() as d:
            cases = "ROOT-004,ROOT-005,ROOT-014"
            out = Path(d) / "s.jsonl"
            run("infer_gold.py", "--mock", "oracle", "--score-only", "--cases", cases, "--out", str(out))
            row = json.loads(out.read_text(encoding="utf-8").splitlines()[0])["attributes"][0]
            self.assertIn("p_weak", row)
            self.assertTrue(row["parse_ok"])
            run("eval_gold.py", "--pred", str(out), "--cases", cases, "--out", str(Path(d) / "r"), "--sweep")
            m = json.loads((Path(d) / "r" / "metrics.json").read_text(encoding="utf-8"))
            self.assertEqual(m["sweep"]["auc"], 1.0)
            self.assertEqual(m["sweep"]["best"]["f1"], 1.0)
            self.assertEqual(m["model"]["attribute_micro"]["f1"], 1.0)             # 기본 임계 0.5
            run("eval_gold.py", "--pred", str(out), "--cases", cases, "--out", str(Path(d) / "hi"), "--threshold", "0.95")
            hi = json.loads((Path(d) / "hi" / "metrics.json").read_text(encoding="utf-8"))["model"]
            self.assertEqual(hi["attribute_micro"]["recall"], 0.0)                 # 임계 0.95 면 아무것도 취약 아님
            run("eval_gold.py", "--pred", str(out), "--cases", cases, "--out", str(Path(d) / "lo"), "--threshold", "0.05")
            lo = json.loads((Path(d) / "lo" / "metrics.json").read_text(encoding="utf-8"))["model"]
            self.assertEqual(lo["attribute_micro"]["recall"], 1.0)
            self.assertLess(lo["attribute_micro"]["precision"], 1.0)               # 전부 취약 -> 정밀도 하락
            neg = Path(d) / "n.jsonl"
            run("infer_gold.py", "--mock", "negative", "--score-only", "--cases", cases, "--out", str(neg))
            run("eval_gold.py", "--pred", str(neg), "--cases", cases, "--out", str(Path(d) / "nr"), "--sweep")
            nm = json.loads((Path(d) / "nr" / "metrics.json").read_text(encoding="utf-8"))
            self.assertEqual(nm["model"]["attribute_micro"]["f1"], 0.0)            # 임계 0.5 에선 전부 비취약
            self.assertEqual(nm["sweep"]["auc"], 0.5)                              # 상수 점수 -> AUC 0.5
        with self.assertRaises(AssertionError):
            run("infer_gold.py", "--mock", "oracle", "--score-only", "--format", "group", "--cases", "ROOT-004", "--out", "/tmp/_x.jsonl")

    def test_shorten_target(self):
        long_rat = "첫 문장은 " + "아주 길게 이어지는 사유 " * 20 + "끝났다. 둘째 문장."
        ev = [{"span_id": "ROOT-001-p001-01", "quote": "가나다 라마바 " * 30}, {"span_id": "ROOT-001-p002-01", "quote": "짧은 인용"},
              {"span_id": "ROOT-001-p003-01", "quote": "셋째"}]
        t = P.shorten_target({"vulnerable": True, "rationale": long_rat, "evidence": ev, "source": "x"})
        self.assertLessEqual(len(t["rationale"]), 80)
        self.assertEqual(len(t["evidence"]), 2)
        self.assertLessEqual(len(t["evidence"][0]["quote"]), 80)
        self.assertTrue(ev[0]["quote"].startswith(t["evidence"][0]["quote"]))      # 원문 앞부분(부분 문자열 유지)
        self.assertEqual(t["evidence"][1]["quote"], "짧은 인용")
        n = P.shorten_target({"vulnerable": False, "rationale": "없다.", "evidence": [], "source": "x"})
        self.assertEqual((n["rationale"], n["evidence"]), ("", []))
        self.assertTrue(P.parse_single("WP1", P.answer_single(True, t["rationale"], t["evidence"]))["parse_ok"])

    def test_build_v2_oversample_short(self):
        with tempfile.TemporaryDirectory() as d:
            run("build_data.py", "--split", "fold_0", "--max-seq", "2048", "--out", d, "--cases", SMALL)
            run("build_data.py", "--split", "fold_0", "--max-seq", "2048", "--out", d, "--cases", SMALL,
                "--answer", "short", "--weak-copies", "2", "--neg-keep", "0.5", "--tag", "v2")
            b1 = Path(d) / "single_s2048_sample" / "fold_0"
            b2 = Path(d) / "single_s2048_sample_v2" / "fold_0"
            m1 = [m for m in (json.loads(l) for l in open(b1 / "meta_train.jsonl", encoding="utf-8")) if not m.get("dropped")]
            m2 = [m for m in (json.loads(l) for l in open(b2 / "meta_train.jsonl", encoding="utf-8")) if not m.get("dropped")]
            w1 = sum(1 for m in m1 if m["labels"][0]); w2 = [m for m in m2 if m["labels"][0]]
            n1 = sum(1 for m in m1 if not m["labels"][0]); n2 = sum(1 for m in m2 if not m["labels"][0])
            self.assertEqual(len(w2), w1)                                  # 취약 예시는 하나도 버리지 않음
            self.assertTrue(all(m["copies"] == 2 for m in w2))
            self.assertLess(n2, n1)                                        # 비취약만 줄어듦
            self.assertGreater(n2, 0)
            rows2 = [json.loads(l) for l in open(b2 / "train.jsonl", encoding="utf-8")]
            self.assertEqual(len(rows2), 2 * len(w2) + n2)
            va1 = sum(1 for _ in open(b1 / "valid.jsonl", encoding="utf-8")); va2 = sum(1 for _ in open(b2 / "valid.jsonl", encoding="utf-8"))
            self.assertTrue(va1 <= va2 <= va1 + 3)                         # 검증은 오버샘플·부분 유지 없음(짧은 답 덕에 길이 초과로 빠졌던 몇 건만 복귀)
            for r in rows2:
                a = json.loads(r["messages"][-1]["content"])
                self.assertTrue(list(a)[0] == "vulnerable")                # 판정이 맨 앞
                if not a["vulnerable"]:
                    self.assertEqual((a["rationale"], a["evidence"]), ("", []))
                else:
                    self.assertLessEqual(len(a["evidence"]), 2)
                    for e in a["evidence"]:
                        self.assertIn(f"[{e['span_id']}]", r["messages"][1]["content"])
            a1 = sum(m["answer_tokens"] for m in w2) / len(w2)
            a0 = sum(m["answer_tokens"] for m in m1 if m["labels"][0]) / w1
            self.assertLess(a1, a0 * 0.8)                                  # 약한 답이 확실히 짧아짐

    def test_excerpt_infer_matches_inference_prompt(self):
        """정답 근거 문단 강제 삽입(inject)은 약한 항목의 학습·검증 프롬프트를 추론 프롬프트와 다르게 만든다(정답 누출).
        --excerpt infer 는 모든 항목에서 추론 프롬프트와 같아야 하고, 정답(판정) 분포는 바뀌지 않아야 한다."""
        paras = G.Paragraphs(REPO)
        tax = self.tax
        with tempfile.TemporaryDirectory() as d:
            for ex in ("inject", "infer"):
                run("build_data.py", "--split", "fold_0", "--max-seq", "2048", "--out", d, "--cases", SMALL,
                    "--answer", "short", "--weak-copies", "2", "--neg-keep", "0.5", "--tag", "v2", "--excerpt", ex)
            res = {}
            for ex, sub in (("inject", "single_s2048_sample_v2"), ("infer", "single_s2048_sample_v2_inf")):
                diffs = collections.Counter()
                labels = collections.Counter()
                for split in ("train", "valid"):
                    base = Path(d) / sub / "fold_0"
                    rows = [json.loads(l) for l in open(base / f"{split}.jsonl", encoding="utf-8")]
                    meta = [m for m in (json.loads(l) for l in open(base / f"meta_{split}.jsonl", encoding="utf-8")) if not m.get("dropped")]
                    seen = set()
                    for r, m in zip(rows, [x for x in meta for _ in range(x.get("copies", 1))]):
                        key = (m["case_id"], m["attributes"][0])
                        if key in seen:
                            continue
                        seen.add(key)
                        inf, _ = P.build_single(key[0], tax.by_code[key[1]], paras.of(key[0]), self.tc, max_seq=2048, body_cap=2048)
                        lab = "weak" if m["labels"][0] else "not_weak"
                        labels[(split, lab)] += 1
                        if r["messages"][1]["content"] != inf[1]["content"]:
                            diffs[(split, lab)] += 1
                res[ex] = (diffs, labels)
            inj, inj_lab = res["inject"]
            ali, ali_lab = res["infer"]
            self.assertGreater(sum(v for (sp, lab), v in inj.items() if lab == "weak"), 0, "inject 는 약한 항목에서 추론과 다른 프롬프트를 만든다")
            self.assertEqual(sum(v for (sp, lab), v in inj.items() if lab == "not_weak"), 0)
            self.assertEqual(sum(ali.values()), 0, "infer 발췌는 학습·검증 모두 추론 프롬프트와 같아야 함")
            self.assertEqual(inj_lab, ali_lab)                                   # 판정 분포 불변

    def test_decision_loss_matches_default(self):
        try:
            import mlx.core as mx, mlx.nn as nn
            from mlx_lm.tuner.datasets import ChatDataset
            from mlx_lm.tuner.trainer import default_loss
            from mlx_lm.tokenizer_utils import TokenizerWrapper
        except Exception:
            self.skipTest("mlx 없음")
        import decision_loss as D
        with tempfile.TemporaryDirectory() as d:
            run("build_data.py", "--split", "fold_0", "--max-seq", "2048", "--out", d, "--cases", SMALL, "--answer", "short", "--tag", "v2")
            rows = [json.loads(l) for l in open(Path(d) / "single_s2048_sample_v2" / "fold_0" / "train.jsonl", encoding="utf-8")]
        hf = P.load_hf_tokenizer(resolve_tokenizer(None))
        ds = ChatDataset(rows, TokenizerWrapper(hf), chat_key="messages", mask_prompt=True)
        proc = [ds.process(r) for r in rows]
        off, tid, fid = D.decision_token_ids()
        self.assertEqual(off, 4)
        for toks, o in proc:
            self.assertIn(toks[o + off], (tid, fid))                   # 가중 자리가 정확히 판정 토큰
        self.assertTrue(any(t[o + off] == tid for t, o in proc) and any(t[o + off] == fid for t, o in proc))

        class Tiny(nn.Module):
            def __init__(self):
                super().__init__()
                self.e = nn.Embedding(262144, 4)
                self.o = nn.Linear(4, 262144)

            def __call__(self, x):
                return self.o(self.e(x))
        mx.random.seed(0)
        m = Tiny()
        toks, o = proc[0]
        batch = mx.array([toks + [0] * (len(toks) + 8 - len(toks))])
        lens = mx.array([[o, len(toks)]])
        l1, n1 = default_loss(m, batch, lens)
        lw1, nw1 = D.make_loss(1.0, off, tid, fid)(m, batch, lens)
        self.assertAlmostEqual(float(l1), float(lw1), places=4)
        self.assertEqual(int(n1), int(nw1))
        lw, _ = D.make_loss(8.0, off, tid, fid)(m, batch, lens)
        ce = nn.losses.cross_entropy(m(batch[:, :-1]), batch[:, 1:])
        exp = float(l1) + 7.0 * float(ce[0, o + off - 1]) / int(n1)
        self.assertAlmostEqual(float(lw), exp, places=3)

    def test_balanced_decision_loss_is_length_independent(self):
        try:
            import mlx.core as mx, mlx.nn as nn
        except Exception:
            self.skipTest("mlx 없음")
        import decision_loss as D
        off, tid, fid = D.decision_token_ids()

        class Tiny(nn.Module):
            def __init__(self):
                super().__init__()
                self.e = nn.Embedding(262144, 4)
                self.o = nn.Linear(4, 262144)

            def __call__(self, x):
                return self.o(self.e(x))
        mx.random.seed(1)
        m = Tiny()
        common = [14937, 236766, 175267, 1083]
        prompt = [2, 105, 7, 8, 9]
        for dec, tail_len in ((tid, 3), (fid, 150)):                    # 짧은 비취약형 / 긴 취약형
            toks = prompt + common + [dec] + [500 + i for i in range(tail_len)]
            o = len(prompt)
            batch = mx.array([toks + [0] * 4])
            lens = mx.array([[o, len(toks)]])
            l0, n0 = D.make_loss(0.0, off, tid, fid, "balanced")(m, batch, lens)
            l5, n5 = D.make_loss(5.0, off, tid, fid, "balanced")(m, batch, lens)
            ce = nn.losses.cross_entropy(m(batch[:, :-1]), batch[:, 1:])
            ce_dec = float(ce[0, o + off - 1])
            self.assertAlmostEqual(float(l5) - float(l0), 5.0 * ce_dec, places=3)   # 판정 항 = weight × CE, 답 길이와 무관
            ntok = len(toks) - o + 1                                    # steps o..len (포함)
            rest = sum(float(ce[0, j]) for j in range(o - 1, len(toks)) if j != o + off - 1) / (ntok - 1)
            self.assertAlmostEqual(float(l0), rest, places=3)
            self.assertEqual(int(n0), ntok)
        # token 모드에서는 같은 weight 의 판정 기여가 1/답길이 로 줄어든다(진단 근거)
        t_short = [prompt + common + [tid] + [500, 501, 502]]
        t_long = [prompt + common + [tid] + [500 + i for i in range(150)]]
        g = []
        for toks in t_short + t_long:
            batch = mx.array([toks]); lens = mx.array([[len(prompt), len(toks)]])
            a, _ = D.make_loss(5.0, off, tid, fid, "token")(m, batch, lens)
            b, _ = D.make_loss(0.0, off, tid, fid, "token")(m, batch, lens)
            g.append(float(a) - float(b))
        self.assertGreater(g[0] / g[1], 10)

    def test_calibrate_platt_and_implied_prior(self):
        import calibrate_gold as C
        import random
        rnd = random.Random(0)
        pts = []
        for _ in range(4000):                                           # 진짜 모형: p_true = sigmoid(0.8*x+2.0), 점수 p = sigmoid(x-3)
            x = rnd.gauss(0, 2)
            p = C.sigmoid(x - 3.0)
            y = rnd.random() < C.sigmoid(0.8 * (x - 3.0) + 2.4)
            pts.append((p, y))
        a, b = C.fit_platt(pts)
        self.assertAlmostEqual(a, 0.8, delta=0.1)
        self.assertAlmostEqual(b, 2.4, delta=0.25)
        self.assertLess(C.logloss(pts, a, b), C.logloss(pts))
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            meta = [{"labels": [True], "answer_tokens": 200, "copies": 2}, {"labels": [False], "answer_tokens": 20, "copies": 1}]
            (d / "meta_train.jsonl").write_text("\n".join(json.dumps(x) for x in meta) + "\n", encoding="utf-8")
            r = C.implied_prior(d, 16.0)
            self.assertAlmostEqual(r["implied_prior"], (2 / 200) / (2 / 200 + 1 / 20), places=3)
            self.assertAlmostEqual(r["count_prior"], 2 / 3, places=3)
            # apply: 보정 후 순위 보존, p_weak_raw 보관
            src = d / "s.jsonl"
            src.write_text(json.dumps({"case_id": "c", "attributes": [{"attribute": "A", "p_weak": 0.05}, {"attribute": "B", "p_weak": 0.2}]}) + "\n", encoding="utf-8")
            out = d / "o.jsonl"
            C.apply_platt(src, 1.0, 2.348, out, 0.5)
            at = {x["attribute"]: x for x in json.loads(out.read_text(encoding="utf-8"))["attributes"]}
            self.assertAlmostEqual(at["A"]["p_weak_raw"], 0.05)
            self.assertLess(at["A"]["p_weak"], at["B"]["p_weak"])
            self.assertFalse(at["A"]["vulnerable"])
            self.assertTrue(at["B"]["vulnerable"])

    def test_calib_cli_with_mock_scores(self):
        cases = "ROOT-004,ROOT-005,ROOT-014"
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            sc = d / "s.jsonl"
            run("infer_gold.py", "--mock", "oracle", "--score-only", "--only-labeled", "--cases", cases, "--out", str(sc))
            # 눌린 점수를 흉내: p -> sigmoid(logit(p)-2.3). 보정으로 되돌아와야 한다.
            import calibrate_gold as C
            sq = d / "sq.jsonl"
            C.apply_platt(sc, 1.0, -2.3, sq, 0.5)
            out = run("calibrate_gold.py", "fit", "--pred", str(sq), "--cases", cases, "--out", str(d / "fit.json"))
            fit = json.loads((d / "fit.json").read_text(encoding="utf-8"))
            self.assertGreater(fit["b"], 0.5)                           # 눌림을 되돌리는 방향
            self.assertLess(fit["logloss_after"], fit["logloss_before"])
            run("calibrate_gold.py", "apply", "--pred", str(sq), "--a", str(fit["a"]), "--b", str(fit["b"]), "--out", str(d / "cal.jsonl"))
            run("eval_gold.py", "--pred", str(d / "cal.jsonl"), "--cases", cases, "--threshold", "0.5", "--out", str(d / "r"))
            m = json.loads((d / "r" / "metrics.json").read_text(encoding="utf-8"))
            self.assertTrue(m)

    def test_neg_keep_subset_hybrid_and_ckscore(self):
        import shutil
        cases = "ROOT-004,ROOT-005,ROOT-014"
        gold = E.Gold(REPO, None)
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            sub = d / "sub.jsonl"
            run("infer_gold.py", "--mock", "oracle", "--score-only", "--only-labeled", "--neg-keep", "0.5", "--cases", cases, "--out", str(sub))
            full = d / "full.jsonl"
            run("infer_gold.py", "--mock", "oracle", "--score-only", "--only-labeled", "--cases", cases, "--out", str(full))
            ns = [a for l in open(sub, encoding="utf-8") for a in json.loads(l)["attributes"]]
            nf = [a for l in open(full, encoding="utf-8") for a in json.loads(l)["attributes"]]
            self.assertEqual(sum(a["p_weak"] > 0.5 for a in ns), sum(a["p_weak"] > 0.5 for a in nf))   # 취약은 전부 유지
            self.assertLess(len(ns), len(nf))
            run("eval_gold.py", "--pred", str(sub), "--cases", cases, "--sweep", "--neg-keep", "0.5", "--out", str(d / "r1"))
            run("eval_gold.py", "--pred", str(full), "--cases", cases, "--sweep", "--neg-keep", "0.5", "--out", str(d / "r2"))
            s1 = json.loads((d / "r1" / "metrics.json").read_text(encoding="utf-8"))["sweep"]
            s2 = json.loads((d / "r2" / "metrics.json").read_text(encoding="utf-8"))["sweep"]
            self.assertEqual((s1["n"], s1["auc"]), (s2["n"], s2["auc"]))       # 전체 파일을 같은 부분집합으로 걸러도 같은 값
            self.assertEqual(s1["at"]["0.5"], s2["at"]["0.5"])
            # 하이브리드: 판정은 점수 파일, 근거는 (모의) 어댑터 생성
            hy = d / "hy.jsonl"
            run("infer_gold.py", "--mock", "oracle", "--only-labeled", "--cases", cases, "--decide-from", str(full), "--decide-threshold", "0.5", "--out", str(hy))
            run("eval_gold.py", "--pred", str(hy), "--cases", cases, "--out", str(d / "hy_r"))
            m = json.loads((d / "hy_r" / "metrics.json").read_text(encoding="utf-8"))["model"]
            self.assertEqual(m["attribute_micro"]["f1"], 1.0)
            self.assertEqual(m["evidence"]["tp_gold_para_hit_rate"], 1.0)      # 근거는 생성기에서 옴
            self.assertTrue(all(a.get("decided_by") == "base_score" for l in open(hy, encoding="utf-8") for a in json.loads(l)["attributes"]))
            hy0 = d / "hy0.jsonl"                                               # 임계가 너무 높으면 아무것도 취약 아님(생성 없음)
            run("infer_gold.py", "--mock", "oracle", "--only-labeled", "--cases", cases, "--decide-from", str(full), "--decide-threshold", "0.99", "--out", str(hy0))
            self.assertFalse(any(a["vulnerable"] for l in open(hy0, encoding="utf-8") for a in json.loads(l)["attributes"]))
            # run.sh ckscore / hybrid (모의 생성기, 복사본 디렉터리)
            kit = d / "kit"
            kit.mkdir()
            for f in HERE.iterdir():
                if f.name in ("run.sh", "__pycache__", "adapters", "logs", "preds", "results", "tests", "sft_data"):
                    continue
                os.symlink(f, kit / f.name)
            shutil.copy(HERE / "run.sh", kit / "run.sh")
            env = {**os.environ, "PATH": str(Path(PY).parent) + os.pathsep + os.environ["PATH"], "MOCK": "oracle", "V": "2",
                   "CASES": cases, "CKPTS": "48 final", "ADAPTER": str(d / "noadapter"), "SCORE_NEG": "0.5"}
            (kit / "preds").mkdir()
            shutil.copy(full, kit / "preds" / "base-score-ROOT-004_ROOT-005_ROOT-014.jsonl")
            r = subprocess.run(["bash", "run.sh", "ckscore"], cwd=kit, capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            table = next((kit / "results" / "ckscore").glob("single_s2048_sample_v2*-fold_0-table.md")).read_text(encoding="utf-8")
            self.assertIn("ck48", table)
            self.assertIn("final", table)
            self.assertIn("base(어댑터 없음)", table)
            self.assertIn("1.0", table)
            r = subprocess.run(["bash", "run.sh", "hybrid"], cwd=kit, capture_output=True, text=True,
                               env={**env, "DECIDE_THR": "0.5", "DECIDE_FROM": str(full)})
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            hm = next((kit / "results").glob("*hybrid*")) / "metrics.json"
            self.assertEqual(json.loads(hm.read_text(encoding="utf-8"))["model"]["attribute_micro"]["f1"], 1.0)

    def test_diag_retrieval_counts(self):
        import copy
        import diag_retrieval as D
        cases = ["ROOT-004", "ROOT-005", "ROOT-014"]
        gold = E.Gold(REPO, None)
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "o.jsonl"
            run("infer_gold.py", "--mock", "oracle", "--only-labeled", "--cases", ",".join(cases), "--out", str(src))
            preds = E.load_preds([str(src)])
            tc = P.TokenCounter(P.load_hf_tokenizer(resolve_tokenizer(None)))
            res = D.analyze(gold, preds, cases, tc, [3072])
            rows = res["rows"]
            n_weak = sum(1 for c in cases for g in gold.attr_gold(c).values() if g)
            self.assertEqual(len(rows), n_weak)
            self.assertTrue(all(r["recomputed_same"] for r in rows))               # 예측의 발췌 = 재계산
            self.assertTrue(all(r["tp"] and r["cited_gold"] for r in rows if r["gold"]))      # oracle: 전부 TP, 골드 인용
            self.assertGreaterEqual(sum(r["sizes"][(3072, 3072)]["para_ids"] != r["sizes"][(2048, 2048)]["para_ids"] for r in rows), 1)
            for r in rows:                                                          # 발췌가 커져도 골드 포함은 줄지 않음(순위 순서 접두)
                if r["any"]:
                    self.assertTrue(set(r["gold"]) & set(r["sizes"][(3072, 3072)]["para_ids"]))
            # 손으로 만든 변형: 하나는 FN, 하나는 TP 인데 골드를 인용하지 않음
            mod = copy.deepcopy(preds)
            targets = [r for r in rows if r["any"]][:2]
            self.assertEqual(len(targets), 2)
            fn_r, miss_r = targets
            for r, mode in ((fn_r, "fn"), (miss_r, "miss")):
                a = next(x for x in mod[r["case"]]["attributes"] if x["attribute"] == r["code"])
                if mode == "fn":
                    a["vulnerable"] = False
                    a["evidence"] = []
                else:
                    a["evidence"] = [{"span_id": next(p for p in a["context_para_ids"] if p not in r["gold"]), "quote": "x"}]
            res2 = D.analyze(gold, mod, cases, tc, [])
            md, summary, out = D.summarize(res2, "t")
            self.assertEqual(out["n_fn"], 1)
            self.assertEqual(out["n_tp"], n_weak - 1)
            self.assertEqual(out["tp_hit"], out["n_tp"] - 1)
            self.assertIn("(a)", md)
            self.assertIn("골드 취약", summary)
            # eval_gold 의 TP 골드문단 적중과 같은 값
            m = E.score(gold, mod, cases)
            self.assertAlmostEqual(m["evidence"]["tp_gold_para_hit_rate"], out["tp_hit"] / out["n_tp"], places=3)
            # CLI
            mp = Path(d) / "m.jsonl"
            mp.write_text("\n".join(json.dumps(v, ensure_ascii=False) for v in mod.values()) + "\n", encoding="utf-8")
            o = run("diag_retrieval.py", "--pred", str(mp), "--cases", ",".join(cases), "--sizes", "3072", "--out", str(Path(d) / "r.md"))
            self.assertIn("[검색 진단]", o)
            self.assertIn("| 3072 |", (Path(d) / "r.md").read_text(encoding="utf-8"))

    def test_v31_profile_guard_and_ckscore_resume(self):
        import shutil
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            kit = d / "kit"
            kit.mkdir()
            for f in HERE.iterdir():
                if f.name in ("run.sh", "__pycache__", "adapters", "logs", "preds", "results", "tests", "sft_data"):
                    continue
                os.symlink(f, kit / f.name)
            shutil.copy(HERE / "run.sh", kit / "run.sh")
            env0 = {k: v for k, v in os.environ.items() if k not in ("V", "LR", "SAVE_EVERY", "EVAL_EVERY", "VAL_EVERY", "RUN_TAG", "SCORE_NEG", "CK_EVERY", "NAME", "ADAPTER", "CASES")}
            env0["PATH"] = str(Path(PY).parent) + os.pathsep + env0["PATH"]

            def sh(*args, **env):
                return subprocess.run(["bash", "run.sh", *args], cwd=kit, capture_output=True, text=True, env={**env0, **env})
            r3 = sh("names", V="3").stdout
            r31 = sh("names", V="31").stdout
            self.assertIn("ADAPTER=adapters/single_s2048_sample_v2_inf_bal-fold_0\n", r3)
            self.assertIn("LR=5e-5 SAVE_EVERY=48 EVAL_EVERY=96", r3)
            self.assertIn("ADAPTER=adapters/single_s2048_sample_v2_inf_bal_lr3e5-fold_0\n", r31)       # v3 와 다른 이름
            self.assertIn("LR=3e-5 SAVE_EVERY=24 EVAL_EVERY=96 DECISION_MODE=balanced DECISION_WEIGHT=2", r31)
            self.assertIn("DATA=sft_data/single_s2048_sample_v2_inf/fold_0", r31)                       # 데이터는 v2 와 공유(재빌드 없음)
            self.assertIn("SCORE_NEG=0.3 CK_EVERY=2", r31)
            ov = sh("names", V="31", LR="2e-5", SAVE_EVERY="16", VAL_EVERY="48", RUN_TAG="t2").stdout
            self.assertIn("LR=2e-5 SAVE_EVERY=16 EVAL_EVERY=48", ov)
            self.assertIn("single_s2048_sample_v2_inf_bal_t2-fold_0", ov)
            # 기존 어댑터 덮어쓰기 방지
            ad = kit / "adapters" / "single_s2048_sample_v2_inf_bal_lr3e5-fold_0"
            ad.mkdir(parents=True)
            for n in (24, 48, 72, 96):
                (ad / f"{n:07d}_adapters.safetensors").write_bytes(b"x")
            g = sh("train", V="31")
            self.assertNotEqual(g.returncode, 0)
            self.assertIn("덮어쓰지 않습니다", g.stdout)
            # ckscore: CK_EVERY=2 → 48 96 final, 두 번째 실행은 점수 파일을 건너뜀
            cases = "ROOT-004,ROOT-005"
            (kit / "preds").mkdir(exist_ok=True)
            e = dict(V="31", MOCK="oracle", CASES=cases, SCORE_NEG="0.5")
            r = sh("ckscore", **e)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("채점할 체크포인트: 48 96 final", r.stdout)
            self.assertTrue(list((kit / "preds").glob("*-ck48-score-*-nk0.5.jsonl")))
            self.assertFalse(list((kit / "preds").glob("*.part")))
            r2 = sh("ckscore", **e)
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
            self.assertEqual(r2.stdout.count("건너뜀"), 3)
            r3b = sh("ckscore", RESCORE="1", **e)
            self.assertNotIn("건너뜀", r3b.stdout)

    def test_config_stability_options(self):
        with tempfile.TemporaryDirectory() as d:
            data = Path(d) / "data"
            data.mkdir()
            (data / "train.jsonl").write_text("{}\n" * 269)
            run("make_config_gold.py", "--data", str(data), "--adapter-path", str(Path(d) / "a"), "--out", str(Path(d) / "c.json"), "--max-seq", "2048",
                "--epochs", "1", "--grad-accum", "8", "--lr", "3e-5", "--save-every", "24", "--eval-every", "96", "--seed", "7")
            c = json.load(open(Path(d) / "c.json"))
            self.assertEqual((c["iters"], c["save_every"], c["steps_per_eval"], c["seed"], c["learning_rate"]), (272, 24, 96, 7, 3e-5))
            self.assertEqual(sum(1 for k in range(1, c["iters"] + 1) if k % c["save_every"] == 0), 11)       # 숫자 체크포인트 11개 + final

    def test_infer_excerpt_override(self):
        import shutil
        cases = "ROOT-004,ROOT-005"
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            kit = d / "kit"
            kit.mkdir()
            for f in HERE.iterdir():
                if f.name in ("run.sh", "__pycache__", "adapters", "logs", "preds", "results", "tests", "sft_data"):
                    continue
                os.symlink(f, kit / f.name)
            shutil.copy(HERE / "run.sh", kit / "run.sh")
            env0 = {k: v for k, v in os.environ.items() if not k.startswith(("INFER_", "EXCERPT_FILL", "CKPT", "SCORE", "PRED_FILE")) and k not in ("V", "CASES", "NAME", "ADAPTER", "MOCK", "ONLY_LABELED", "THRESHOLD", "DECIDE_FROM", "DECIDE_THR", "CKPTS", "SCORE_NEG")}
            env0["PATH"] = str(Path(PY).parent) + os.pathsep + env0["PATH"]

            def sh(*args, **env):
                r = subprocess.run(["bash", "run.sh", *args], cwd=kit, capture_output=True, text=True, env={**env0, **env})
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                return r.stdout
            ad0 = kit / "adapters" / "single_s2048_sample_v2_inf_bal-fold_0"
            ad0.mkdir(parents=True)
            (ad0 / "0000096_adapters.safetensors").write_bytes(b"x")
            (ad0 / "adapter_config.json").write_text("{}")
            base = dict(V="3", MOCK="oracle", CASES=cases, ONLY_LABELED="1", SCORE="1", CKPT="96")
            sh("infer", **base)
            sh("infer", INFER_MAX_SEQ="4096", **base)
            sh("infer", INFER_MAX_SEQ="3072", EXCERPT_FILL="greedy", **base)
            n = "single_s2048_sample_v2_inf_bal-fold_0-ck96-score-ROOT-004_ROOT-005"
            p0, p4, pg = (kit / "preds" / f"{n}{x}.jsonl" for x in ("", "-x4096", "-x3072-greedy"))
            for p in (p0, p4, pg):
                self.assertTrue(p.exists(), p)
            rows = lambda p: {a["attribute"]: a for l in open(p, encoding="utf-8") for a in json.loads(l)["attributes"]}
            r0, r4, rg = rows(p0), rows(p4), rows(pg)
            cfg = lambda p: json.loads(open(p, encoding="utf-8").readline())["config"]
            self.assertEqual((cfg(p0)["max_seq"], cfg(p0)["body_cap"]), (2048, 2048))
            self.assertEqual((cfg(p4)["max_seq"], cfg(p4)["body_cap"]), (4096, 4096))       # INFER_MAX_SEQ 만 주면 body_cap 도 같은 값
            self.assertEqual(cfg(pg)["excerpt_fill"], "greedy")
            self.assertTrue(all(a.get("p_weak") is not None for a in r4.values()))          # score-only 동작
            self.assertGreater(sum(len(r4[k]["context_para_ids"]) for k in r4), sum(len(r0[k]["context_para_ids"]) for k in r0))
            self.assertTrue(all(set(r0[k]["context_para_ids"]) <= set(r4[k]["context_para_ids"]) for k in r0))
            self.assertGreaterEqual(sum(len(rg[k]["context_para_ids"]) for k in rg), sum(len(r0[k]["context_para_ids"]) for k in r0))
            # 기존 2048 파일은 그대로
            self.assertEqual(rows(p0), r0)
            # 이름·어댑터는 바뀌지 않음
            out = sh("names", V="3", INFER_MAX_SEQ="4096")
            self.assertIn("ADAPTER=adapters/single_s2048_sample_v2_inf_bal-fold_0\n", out)
            self.assertIn("DATA=sft_data/single_s2048_sample_v2_inf/fold_0", out)
            self.assertIn("꼬리표=-x4096", out)
            # eval: 접미 파일을 읽고 접미 결과 폴더에 씀
            sh("eval", SCORE="1", INFER_MAX_SEQ="4096", **{k: v for k, v in base.items() if k != "SCORE"})
            self.assertTrue((kit / "results" / f"{n}-x4096").is_dir())
            # hybrid: 판정 점수 파일과 출력 모두 접미
            sh("hybrid", V="3", MOCK="oracle", CASES=cases, INFER_MAX_SEQ="4096", DECIDE_THR="0.5", DECIDE_FROM=str(p4))
            hp = kit / "preds" / "single_s2048_sample_v2_inf_bal-fold_0-hybrid-ROOT-004_ROOT-005-x4096.jsonl"
            self.assertTrue(hp.exists())
            hc = json.loads(open(hp, encoding="utf-8").readline())["config"]
            self.assertEqual((hc["max_seq"], hc["body_cap"]), (4096, 4096))
            self.assertTrue((kit / "results" / "single_s2048_sample_v2_inf_bal-fold_0-hybrid-ROOT-004_ROOT-005-x4096").is_dir())
            # diag 기본 입력도 접미 파일, 발췌 설정은 파일의 config 에서
            o = sh("diag", V="3", DIAG_CASES=cases, INFER_MAX_SEQ="4096")
            self.assertIn("max_seq=4096 body_cap=4096", o)
            self.assertTrue((kit / "results" / "diag_retrieval-single_s2048_sample_v2_inf_bal-fold_0-hybrid-ROOT-004_ROOT-005-x4096.md").exists())
            # ckscore 접미 + 기존 ckscore 표와 분리
            ad = kit / "adapters" / "x"
            ad.mkdir(parents=True)
            (ad / "0000096_adapters.safetensors").write_bytes(b"x")
            sh("ckscore", V="3", MOCK="oracle", CASES=cases, CKPTS="96 final", ADAPTER=str(ad), INFER_MAX_SEQ="4096")
            self.assertTrue(list((kit / "preds").glob("*-ck96-score-*-nk0.5-x4096.jsonl")))
            self.assertTrue((kit / "results" / "ckscore" / "single_s2048_sample_v2_inf_bal-fold_0-x4096-table.md").exists())
            self.assertFalse((kit / "results" / "ckscore" / "single_s2048_sample_v2_inf_bal-fold_0-table.md").exists())

    def test_greedy_fill_and_generation_budget(self):
        gold = E.Gold(REPO, None)
        tc = P.TokenCounter(P.load_hf_tokenizer(resolve_tokenizer(None)))
        paras = gold.paras.of("ROOT-004")
        diff = 0
        for code in gold.tax.codes:
            a = gold.tax.by_code[code]
            _, s0 = P.build_single("ROOT-004", a, paras, tc, max_seq=2048, body_cap=2048)
            _, s1 = P.build_single("ROOT-004", a, paras, tc, max_seq=2048, body_cap=2048, fill="stop")
            self.assertEqual(s0["para_ids"], s1["para_ids"])                     # 기본값 = 기존 규칙
            for ms in (3072, 4096):
                _, big = P.build_single("ROOT-004", a, paras, tc, max_seq=ms, body_cap=ms)
                self.assertLessEqual(big["prompt_tokens"], ms - 8)
                self.assertGreaterEqual(ms - big["prompt_tokens"], 300)          # 생성 max_tokens 여유(mt = max_seq - prompt_tokens)
                _, gr = P.build_single("ROOT-004", a, paras, tc, max_seq=ms, body_cap=ms, fill="greedy")
                self.assertTrue(set(big["para_ids"]) <= set(gr["para_ids"]))
                self.assertGreaterEqual(ms - gr["prompt_tokens"], 300)
                diff += gr["para_ids"] != big["para_ids"]
        self.assertGreaterEqual(diff, 0)

    def test_baselines(self):
        g = E.Gold(REPO, None)
        b = E.baselines(g, "test")
        self.assertEqual(b["gold_oracle"]["attribute_micro"]["f1"], 1.0)
        self.assertEqual(b["all_negative"]["attribute_micro"]["f1"], 0.0)
        self.assertEqual(b["_info"]["train_cases"], self.sp["cv_pool"])

    def test_config_official(self):
        with tempfile.TemporaryDirectory() as d:
            data = Path(d) / "data"
            data.mkdir()
            (data / "train.jsonl").write_text("{}\n" * 320)
            run("make_config_gold.py", "--data", str(data), "--adapter-path", str(Path(d) / "a"), "--out", str(Path(d) / "c.yaml"), "--max-seq", "2048")
            c = json.load(open(Path(d) / "c.yaml"))
            self.assertEqual((c["lora_parameters"]["rank"], c["lora_parameters"]["scale"], c["lora_parameters"]["dropout"]), (16, 2.0, 0.0))
            self.assertEqual(c["batch_size"] * c["grad_accumulation_steps"], 16)
            self.assertTrue(c["mask_prompt"])
            self.assertEqual(c["learning_rate"], 2e-4)
            self.assertEqual(c["optimizer_config"]["adamw"]["weight_decay"], 0.01)
            self.assertEqual(c["iters"] % c["grad_accumulation_steps"], 0)
            self.assertEqual(c["lr_schedule"]["warmup"], 2)      # 40 갱신 x 5%
            self.assertEqual(c["val_batches"], -1)


    def test_best_ckpt_parses_mlx032_and_old(self):
        import best_ckpt_gold as B
        fx = HERE / "tests" / "fixtures" / "train_fold0_lite_smoke_excerpt.log"
        vals = B.parse_val_losses(fx.read_text(encoding="utf-8"))
        self.assertEqual(vals, [(1, 1.847), (8, 0.923), (160, 0.901)])
        with tempfile.TemporaryDirectory() as d:
            ad = Path(d)
            (ad / "0000008_adapters.safetensors").write_bytes(b"x")
            self.assertEqual(B.pick_best(vals, {8}), (8, 0.923))
            self.assertEqual(B.main([str(fx), str(ad)]), 0)

    def test_smoke_config_warmup_zero_two_updates(self):
        with tempfile.TemporaryDirectory() as d:
            data = Path(d) / "data"
            data.mkdir()
            (data / "train.jsonl").write_text("{}\n" * 334)
            out = Path(d) / "c.yaml"
            run("make_config_gold.py", "--data", str(data), "--adapter-path", str(Path(d) / "a"),
                "--out", str(out), "--max-seq", "2048", "--iters", "32", "--val-batches", "2", "--warmup", "0")
            c = json.loads(out.read_text())
            self.assertEqual(c["iters"], 32)
            self.assertEqual(c["iters"] // c["grad_accumulation_steps"], 2)
            self.assertEqual(c["lr_schedule"]["warmup"], 0)
            self.assertEqual(c["lr_schedule"]["warmup_init"], c["learning_rate"])
            self.assertEqual(c["val_batches"], 2)

    def test_estimate_fold0_two_epoch_answer_tokens(self):
        import estimate_time as E
        st = HERE / "sft_data" / "single_s2048_sample" / "fold_0"
        if not (st / "stats.json").exists():
            self.skipTest("sft_data 없음")
        n = E.answer_tokens_per_epoch(st)
        two = n * 2
        self.assertGreater(n, 30000)
        self.assertAlmostEqual(E.hours(n, 15, 2), two / 15 / 3600, places=6)
        # 권장 데이터는 34,202 × 2 = 68,404 (검토 메모의 68,400)
        if n == 34202:
            self.assertEqual(two, 68404)

    def test_mem_callback_format(self):
        import io, contextlib
        import train_gold as T
        cb = T.MemCallback()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cb.on_train_loss_report({"iteration": 16, "train_loss": 1.2, "learning_rate": 2e-4,
                                     "tokens_per_second": 15.0, "peak_memory": 11.5})
        s = buf.getvalue()
        self.assertIn("[mem]", s)
        self.assertIn("tok/s=15.0 (정답 토큰만)", s)
        self.assertIn("peak_mem=11.50GB", s)
        self.assertIn("lr=2.000e-04", s)


    # ---------------- v3.3: SCORE_FP32 ----------------
    def _kit_copy(self, d):
        import shutil
        kit = Path(d) / "kit"
        kit.mkdir()
        for f in HERE.iterdir():
            if f.name in ("run.sh", "__pycache__", "adapters", "logs", "preds", "results", "tests", "sft_data"):
                continue
            os.symlink(f, kit / f.name)
        shutil.copy(HERE / "run.sh", kit / "run.sh")
        return kit

    def test_fp32_default_off_and_suffix_naming(self):
        import shutil
        cases = "ROOT-004,ROOT-005"
        with tempfile.TemporaryDirectory() as d:
            kit = self._kit_copy(d)
            env0 = {k: v for k, v in os.environ.items() if not k.startswith(("INFER_", "EXCERPT_FILL", "CKPT", "SCORE", "PRED_FILE", "COMBINE"))
                    and k not in ("V", "CASES", "NAME", "ADAPTER", "MOCK", "ONLY_LABELED", "THRESHOLD", "DECIDE_FROM", "DECIDE_THR", "CKPTS", "SCORE_NEG")}
            env0["PATH"] = str(Path(PY).parent) + os.pathsep + env0["PATH"]

            def sh(*args, ok=True, **env):
                r = subprocess.run(["bash", "run.sh", *args], cwd=kit, capture_output=True, text=True, env={**env0, **env})
                if ok:
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                return r

            # names: 기본은 기존 이름 그대로, SCORE_FP32=1 이면 -fp32
            n0 = sh("names", V="31", SPLIT="fold_1", SCORE="1").stdout
            self.assertIn("PRED=preds/single_s2048_sample_v2_inf_bal_lr3e5-fold_1-score-fold_1.jsonl\n", n0)
            self.assertIn("SCORE_FP32=0", n0)
            n1 = sh("names", V="31", SPLIT="fold_1", SCORE="1", SCORE_FP32="1").stdout
            self.assertIn("PRED=preds/single_s2048_sample_v2_inf_bal_lr3e5-fold_1-score-fold_1-fp32.jsonl\n", n1)
            self.assertIn("ADAPTER=adapters/single_s2048_sample_v2_inf_bal_lr3e5-fold_1\n", n1)   # 어댑터 이름은 그대로
            self.assertIn("-x4096-fp32.jsonl", sh("names", V="31", SCORE="1", SCORE_FP32="1", INFER_MAX_SEQ="4096").stdout)
            self.assertNotEqual(sh("names", SCORE_FP32="2", ok=False).returncode, 0)

            base = dict(V="31", MOCK="oracle", CASES=cases, ONLY_LABELED="1", SCORE="1")
            sh("infer", **base)
            p0 = kit / "preds" / "single_s2048_sample_v2_inf_bal_lr3e5-fold_0-score-ROOT-004_ROOT-005.jsonl"
            self.assertTrue(p0.exists())
            before = p0.read_bytes()
            self.assertNotIn("score_fp32", json.loads(before.decode().splitlines()[0])["config"])   # 기본 경로: config 도 기존과 같음
            sh("infer", SCORE_FP32="1", **base)
            p1 = kit / "preds" / "single_s2048_sample_v2_inf_bal_lr3e5-fold_0-score-ROOT-004_ROOT-005-fp32.jsonl"
            self.assertTrue(p1.exists())
            self.assertEqual(p0.read_bytes(), before)                                           # 기존 점수 파일은 그대로
            self.assertTrue(json.loads(p1.read_text(encoding="utf-8").splitlines()[0])["config"]["score_fp32"])
            # SCORE=1 없이 SCORE_FP32=1 로 생성 추론하면 멈춤
            r = sh("infer", V="31", MOCK="", CASES=cases, SCORE_FP32="1", ok=False)
            self.assertNotEqual(r.returncode, 0)
            # eval 은 같은 꼬리표의 파일을 읽고 꼬리표 결과 폴더에 씀
            sh("eval", SCORE_FP32="1", **base)
            self.assertTrue((kit / "results" / "single_s2048_sample_v2_inf_bal_lr3e5-fold_0-score-ROOT-004_ROOT-005-fp32").is_dir())
            sh("eval", **base)
            self.assertTrue((kit / "results" / "single_s2048_sample_v2_inf_bal_lr3e5-fold_0-score-ROOT-004_ROOT-005").is_dir())
            # ckscore 꼬리표
            ad = kit / "adapters" / "x"
            ad.mkdir(parents=True)
            (ad / "0000096_adapters.safetensors").write_bytes(b"x")
            sh("ckscore", V="31", MOCK="oracle", CASES=cases, CKPTS="96 final", ADAPTER=str(ad), SCORE_FP32="1")
            self.assertTrue(list((kit / "preds").glob("*-ck96-score-*-nk0.3-fp32.jsonl")))
            self.assertFalse(list((kit / "preds").glob("*-ck96-score-*-nk0.3.jsonl")))
            self.assertTrue((kit / "results" / "ckscore" / "single_s2048_sample_v2_inf_bal_lr3e5-fold_0-fp32-table.md").exists())

    def test_fp32_logits_tiny_gemma4(self):
        try:
            import mlx.core as mx
            import mlx.nn as nn
            from mlx_lm.models import gemma4
        except Exception:
            self.skipTest("mlx / mlx_lm 없음")
        import infer_gold as I
        tc = json.loads((HERE / "tokenizer" / "config.json").read_text(encoding="utf-8"))["text_config"] if (HERE / "tokenizer" / "config.json").exists() else {}
        tc.update(hidden_size=128, intermediate_size=256, num_hidden_layers=6, num_attention_heads=4, num_key_value_heads=2, head_dim=32,
                  global_head_dim=64, num_kv_shared_layers=2, hidden_size_per_layer_input=16, vocab_size=4096, vocab_size_per_layer_input=4096,
                  layer_types=["sliding_attention"] * 3 + ["full_attention", "sliding_attention", "full_attention"], sliding_window=64)
        tc.pop("quantization", None)
        m = gemma4.Model(gemma4.ModelArgs.from_dict({"model_type": "gemma4", "text_config": tc}))
        mx.eval(m.parameters())
        m.set_dtype(mx.bfloat16)
        nn.quantize(m, group_size=64, bits=4, class_predicate=lambda pth, mod: isinstance(mod, (nn.Linear, nn.Embedding))
                    and getattr(mod, "weight", mx.zeros((64, 64))).shape[-1] % 64 == 0)
        ids = list(range(5, 300))
        stock = m(mx.array(ids)[None])[:, -1, :].astype(mx.float32)
        new = I.fp32_last_logits(m, ids, mx)
        self.assertEqual(tuple(new.shape), tuple(stock.shape))
        self.assertEqual(new.dtype, mx.float32)
        d_old = (stock[0, 7] - stock[0, 9]).item()
        d_new = (new[0, 7] - new[0, 9]).item()
        self.assertAlmostEqual(d_old, d_new, delta=0.07)          # 같은 값을 더 정밀하게: 차이는 bf16 반올림 수준

    def test_score_fp32_requires_score_only(self):
        r = subprocess.run([PY, str(HERE / "infer_gold.py"), "--mock", "oracle", "--score-fp32", "--cases", "ROOT-004", "--out", "/tmp/_fp32_x.jsonl"],
                           cwd=HERE, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("--score-only", r.stderr)

    def test_combine_cli(self):
        import combine_gold as C
        with tempfile.TemporaryDirectory() as d:
            outs = {}
            for f in ("fold_0", "fold_1"):
                o = Path(d) / f"{f}.jsonl"
                run("infer_gold.py", "--mock", "oracle", "--score-only", "--only-labeled", "--cases", f, "--out", str(o))
                outs[f] = o
            rc = C.main(["--oof", f"fold_0={outs['fold_0']}", "--oof", f"fold_1={outs['fold_1']}", "--out", str(Path(d) / "comb")])
            self.assertEqual(rc, 0)
            res = json.loads((Path(d) / "comb" / "combine.json").read_text(encoding="utf-8"))
            self.assertEqual([r["setting"] for r in res], ["fold_0", "fold_1", "pooled"])
            self.assertEqual(res[0]["fit_on"], ["fold_1"])
            for r in res:
                self.assertIn("freq_prior", r)


if __name__ == "__main__":
    unittest.main()
