"""torch/transformers 없이 도는 단위 테스트: python -m unittest discover -s tests"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

from build_dataset import balance_train, drop_last_paragraph, shorten_target, split_user_content  # noqa: E402
from metrics import auc, metrics, prf  # noqa: E402

USER = (
    "[사건] ROOT-001\n[평가 속성] PA1 (규정): 정의\n\n[보고서 발췌]\n"
    "[ROOT-001-p010-03] (PDF 10쪽) 근거 문단\n줄바꿈\n\n"
    "[ROOT-001-p005-03] (PDF 5쪽) 다른 문단\n\n"
    "[ROOT-001-p032-04] (PDF 32쪽) 마지막 문단"
    "\n\n[과제] 위 발췌만을 근거로 PA1 속성의 취약 여부를 JSON으로 판정하세요."
)


class BuildTests(unittest.TestCase):
    def test_split_user_content(self):
        head, paras, tail = split_user_content(USER)
        self.assertTrue(head.endswith("[보고서 발췌]\n"))
        self.assertEqual(len(paras), 3)
        self.assertTrue(tail.startswith("\n\n[과제]"))

    def test_drop_keeps_evidence(self):
        keep = {"ROOT-001-p032-04"}
        out = drop_last_paragraph(USER, keep)
        self.assertIn("p032-04", out)
        self.assertNotIn("p005-03", out)
        self.assertTrue(out.endswith("판정하세요."))
        out2 = drop_last_paragraph(out, keep)
        self.assertNotIn("p010-03", out2)
        self.assertIsNone(drop_last_paragraph(out2, keep))  # 근거 문단만 남으면 더 못 줄임

    def test_shorten_target(self):
        t = {
            "vulnerable": True,
            "rationale": "첫 문장이다. 둘째 문장이다.",
            "evidence": [{"span_id": f"s{i}", "quote": "q"} for i in range(3)],
        }
        s = shorten_target(t)
        self.assertEqual(list(s), ["vulnerable", "rationale", "evidence"])
        self.assertEqual(s["rationale"], "첫 문장이다.")
        self.assertEqual(len(s["evidence"]), 2)
        n = shorten_target({"vulnerable": False, "rationale": "x", "evidence": [{"span_id": "a", "quote": "b"}]})
        self.assertEqual(n, {"vulnerable": False, "rationale": "", "evidence": []})

    def test_balance(self):
        rows = [{"example_id": f"p{i}", "label": True} for i in range(10)]
        rows += [{"example_id": f"n{i}", "label": False} for i in range(40)]
        out = balance_train(rows, 2, 0.5, 42)
        self.assertEqual(sum(r["label"] for r in out), 20)
        self.assertEqual(sum(not r["label"] for r in out), 20)
        self.assertEqual(out, balance_train(rows, 2, 0.5, 42))  # 결정적


class MetricTests(unittest.TestCase):
    def test_auc(self):
        self.assertEqual(auc([0.9, 0.8, 0.2, 0.1], [1, 1, 0, 0]), 1.0)
        self.assertEqual(auc([0.1, 0.2, 0.8, 0.9], [1, 1, 0, 0]), 0.0)
        self.assertEqual(auc([0.5, 0.5], [1, 0]), 0.5)

    def test_prf(self):
        self.assertEqual(prf([True, True, False, False], [True, False, True, False]), (0.5, 0.5, 0.5))
        self.assertEqual(prf([False] * 3, [True, False, False]), (0.0, 0.0, 0.0))

    def test_metrics(self):
        rows = [
            {"case_id": "A", "p_weak": 0.9, "label": True},
            {"case_id": "A", "p_weak": 0.3, "label": False},
            {"case_id": "B", "p_weak": 0.6, "label": False},
            {"case_id": "B", "p_weak": 0.4, "label": True},
        ]
        m = metrics(rows, 0.5, n_boot=200)
        self.assertEqual(m["micro_f1"], 0.5)
        self.assertEqual(m["auc"], 0.75)
        self.assertEqual(m["sweep_best_f1"], 0.8)
        self.assertEqual(m["predicted_positive"], 2)


if __name__ == "__main__":
    unittest.main()
