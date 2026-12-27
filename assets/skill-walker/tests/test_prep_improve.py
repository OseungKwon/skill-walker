"""Tests for prep (placeholder pruning) and improve (improvement report)."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import walker
import briefing
import workflows

TEMPLATE = '- id: dev-001\n  input: "Replace with a representative task input"\n  expected: "Replace with the desired outcome"\n'
REAL = '- id: dev-002\n  input: "real case"\n  expected: "real outcome"\n'


class PrepImproveTests(unittest.TestCase):
    def test_prune_removes_template_only_when_real_case_exists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            asset = Path(tmp)
            (asset / "evals").mkdir()
            dev = asset / "evals" / "dev.yaml"
            dev.write_text("# header\n\n" + TEMPLATE + REAL, encoding="utf-8")
            hold = asset / "evals" / "holdout.yaml"
            hold.write_text(TEMPLATE, encoding="utf-8")
            notes = workflows._prune_placeholder_cases(asset)
            self.assertEqual(len(notes), 1)
            self.assertNotIn("Replace with", dev.read_text(encoding="utf-8"))
            self.assertIn("real case", dev.read_text(encoding="utf-8"))
            # template-only split is left untouched (nothing real to keep)
            self.assertIn("Replace with", hold.read_text(encoding="utf-8"))

    def test_improvement_report_lists_case_gains_and_efficiency(self) -> None:
        rep = {
            "summaries": [
                {"id": "champion", "prompt_chars": 1000, "avg_score": 60.0, "passed": 0, "total": 1, "avg_tokens": 100, "avg_latency": 10.0, "total_cost_usd": 0.2},
                {"id": "challenger_b", "prompt_chars": 400, "avg_score": 95.0, "passed": 1, "total": 1, "avg_tokens": 80, "avg_latency": 9.0, "total_cost_usd": 0.1},
            ],
            "details": [
                {"candidate": "champion", "case_id": "c1", "score": 60, "pass": False, "input": "q", "reason": "롤백 명령 누락"},
                {"candidate": "challenger_b", "case_id": "c1", "score": 95, "pass": True, "input": "q", "reason": "롤백 명령 제시"},
            ],
            "section_diffs": {"challenger_b": [{"heading": "old", "champ_chars": 10, "status": "removed"}]},
            "promotion_gates": {},
        }
        text = briefing._build_improvement_report("demo", rep, "challenger_b")
        self.assertIn("FAIL->PASS", text)
        self.assertIn("롤백 명령 누락", text)
        self.assertIn("-60.0%", text)
        self.assertIn("Removed / Reorganized Sections", text)


if __name__ == "__main__":
    unittest.main()
