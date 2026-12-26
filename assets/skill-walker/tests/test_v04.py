"""Tests for v0.4 features: contract --init, verify, capture --from-trace, dashboard P0 gates."""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import walker
from contracts import ContractError, check_contract, parse_reviewer_json
from dashboard import build_dashboard_html
from traces import TraceError, extract_case_heuristic, load_trace_text


class V04Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.asset = self.home / "assets" / "demo"
        (self.asset / "evals").mkdir(parents=True)
        (self.asset / "candidates").mkdir(parents=True)
        (self.asset / "references").mkdir(parents=True)
        (self.home / "reports").mkdir(parents=True)
        (self.home / "walker.yaml").write_text("default_cli: codex\n", encoding="utf-8")
        (self.asset / "SKILL.md").write_text("# Demo Skill\nKeep output concise.\n", encoding="utf-8")
        (self.asset / "meta.yaml").write_text(
            "name: demo\n"
            "kind: skill\n"
            "entry_file: SKILL.md\n"
            'north_star: "Keep outputs concise and deterministic"\n'
            "non_goals:\n"
            '  - "Never invent undocumented flags"\n',
            encoding="utf-8",
        )
        (self.asset / "references" / "spec.md").write_text("# Spec\nMust output JSON.\n", encoding="utf-8")
        (self.asset / "evals" / "dev.yaml").write_text(
            '- id: dev-001\n  input: "format status"\n  expected: "Returns compact JSON status"\n',
            encoding="utf-8",
        )
        (self.asset / "candidates" / "challenger_a.md").write_text(
            "# Demo Skill v2\nReturn compact JSON status.\n", encoding="utf-8"
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_contract_init_creates_unapproved_draft_and_refuses_overwrite(self) -> None:
        rc = walker.main(["--home", str(self.home), "contract", "demo", "--init"])
        self.assertEqual(rc, 0)
        req_path = self.asset / "requirements.json"
        self.assertTrue(req_path.is_file())
        data = json.loads(req_path.read_text(encoding="utf-8"))
        self.assertFalse(data["approved"])
        self.assertEqual(data["approved_by"], "")
        self.assertEqual(data["references"], ["references/spec.md"])
        self.assertGreaterEqual(len(data["requirements"]), 2)

        # Second call without --force must fail
        rc2 = walker.main(["--home", str(self.home), "contract", "demo", "--init"])
        self.assertEqual(rc2, 1)

        # With --force succeeds
        rc3 = walker.main(["--home", str(self.home), "contract", "demo", "--init", "--force"])
        self.assertEqual(rc3, 0)

    def _approve_contract(self) -> None:
        walker.main(["--home", str(self.home), "contract", "demo", "--init"])
        req_path = self.asset / "requirements.json"
        data = json.loads(req_path.read_text(encoding="utf-8"))
        data["approved"] = True
        data["approved_by"] = "tester"
        req_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def test_verify_scaffold_and_isolated_cli_reviewer(self) -> None:
        self._approve_contract()
        ev_file = self.home / "sample_output.json"
        ev_file.write_text('{"status": "ok"}\n', encoding="utf-8")

        # Scaffold mode writes UNVERIFIED record (exit 2 because not PASS yet)
        rc = walker.main([
            "--home", str(self.home), "verify", "demo", "challenger_a",
            "--evidence", str(ev_file),
        ])
        self.assertEqual(rc, 2)
        ver_path = self.asset / "verification" / "challenger_a.json"
        self.assertTrue(ver_path.is_file())
        rec = json.loads(ver_path.read_text(encoding="utf-8"))
        self.assertTrue(all(v["status"] == "UNVERIFIED" for v in rec["requirements"].values()))
        self.assertTrue((self.asset / "evidence" / "challenger_a" / "sample_output.json").is_file())

        # Isolated CLI reviewer mode produces PASS record verified by check_contract
        req_ids = list(rec["requirements"].keys())
        mock_response = json.dumps({
            "requirements": {rid: {"status": "PASS", "reason": "Verified in sample_output.json"} for rid in req_ids}
        })
        with mock.patch.object(walker, "_run_cli_prompt", return_value=(mock_response, 0.5, {})):
            rc_cli = walker.main([
                "--home", str(self.home), "verify", "demo", "challenger_a",
                "--evidence", str(ev_file), "--cli", "codex",
            ])
        self.assertEqual(rc_cli, 0)
        check = check_contract(self.asset, self.asset / "candidates" / "challenger_a.md", self.asset / "SKILL.md")
        self.assertEqual(check["status"], "PASS")

    def test_verify_rejects_evals_evidence_and_fenced_reviewer_json(self) -> None:
        self._approve_contract()
        bad_ev = self.asset / "evals" / "dev.yaml"
        rc = walker.main([
            "--home", str(self.home), "verify", "demo", "challenger_a",
            "--evidence", str(bad_ev),
        ])
        self.assertEqual(rc, 2)

        with self.assertRaises(ContractError):
            parse_reviewer_json("```json\n{}\n```", ["core-north-star"])

    def test_capture_from_trace_heuristic_and_boundary(self) -> None:
        trace_file = self.home / "fail.log"
        trace_file.write_text(
            "Input: deploy prod without dry-run\n"
            "Error: skipped confirmation prompt\n"
            "Expected: Always require explicit confirmation before destructive deploy\n",
            encoding="utf-8",
        )
        rc_dry = walker.main([
            "--home", str(self.home), "capture", "demo",
            "--from-trace", str(trace_file), "--dry-run",
        ])
        self.assertEqual(rc_dry, 0)
        rc = walker.main([
            "--home", str(self.home), "capture", "demo",
            "--from-trace", str(trace_file),
        ])
        self.assertEqual(rc, 0)
        dev_text = (self.asset / "evals" / "dev.yaml").read_text(encoding="utf-8")
        self.assertIn("deploy prod without dry-run", dev_text)
        self.assertIn("Always require explicit confirmation", dev_text)

        # JSONL extraction
        jsonl = (
            '{"role":"user","content":"parse invoice PDF"}\n'
            '{"role":"error","is_error":true,"content":"KeyError: total_amount"}\n'
        )
        case = extract_case_heuristic(jsonl)
        self.assertIn("parse invoice PDF", case["input"])
        self.assertIn("KeyError", case["expected"])

        # Forbidden holdout trace
        holdout = self.asset / "evals" / "holdout.yaml"
        holdout.write_text("- id: h1\n", encoding="utf-8")
        with self.assertRaises(TraceError):
            load_trace_text(holdout)

    def test_dashboard_renders_p0_gates_budget_and_artifacts(self) -> None:
        html = build_dashboard_html(
            reports=[{
                "asset": "demo",
                "split": "holdout",
                "cli": "codex",
                "promotion": "BLOCKED: contract UNVERIFIED",
                "verdict": "HOLD",
                "summaries": [
                    {"id": "champion", "avg_score": 85, "passed": 1, "total": 1, "budget_verified": True},
                    {"id": "challenger_a", "avg_score": 92, "passed": 1, "total": 1, "budget_verified": False},
                ],
                "promotion_gates": {
                    "challenger_a": {
                        "status": "UNVERIFIED",
                        "eligible": False,
                        "reasons": ["Contract UNVERIFIED"],
                        "requirements": [{"id": "core-north-star", "status": "UNVERIFIED", "reason": "No evidence"}],
                    }
                },
                "details": [{
                    "case_id": "h-1",
                    "candidate": "challenger_a",
                    "score": 92,
                    "passed": True,
                    "artifacts": {"out.json": {"path": "/tmp/out.json", "sha256": "abcdef1234567890", "size": 42}},
                }],
            }],
            home_dir=self.home,
            assets=[{
                "name": "demo",
                "kind": "skill",
                "contract": {"exists": True, "approved": False, "approved_by": "", "requirement_count": 1},
                "run_indices": [0],
                "triage_status": "blocked",
                "triage_reason": "BLOCKED",
            }],
        )
        self.assertIn("renderPromotionGatesPanel", html)
        self.assertIn("promotion_gates", html)
        self.assertIn("budget_verified", html)
        self.assertIn("abcdef1234567890", html)

    def test_holdout_health_status_and_walk_do_not_leak_contents(self) -> None:
        # missing
        hh_missing = walker._holdout_health(self.asset)
        self.assertEqual(hh_missing["status"], "missing")
        self.assertEqual(hh_missing["summary"], "없음 [미등록]")

        # empty
        holdout = self.asset / "evals" / "holdout.yaml"
        holdout.write_text("# empty\n", encoding="utf-8")
        hh_empty = walker._holdout_health(self.asset)
        self.assertEqual(hh_empty["status"], "empty")
        self.assertEqual(hh_empty["summary"], "0건 [공백]")

        # thin (2 cases) with secret payload that must NEVER appear in status/walk output
        secret = "TOP_SECRET_HOLDOUT_STRING_XYZ"
        holdout.write_text(
            f'- id: h-001\n  input: "{secret}"\n'
            '- id: h-002\n  input: "second"\n',
            encoding="utf-8",
        )
        hh_thin = walker._holdout_health(self.asset)
        self.assertEqual(hh_thin["status"], "thin")
        self.assertIn("2건 [부족]", hh_thin["summary"])

        # stale (3 cases, mtime 45 days ago)
        holdout.write_text(
            f'- id: h-001\n  input: "{secret}"\n'
            '- id: h-002\n  input: "second"\n'
            '- id: h-003\n  input: "third"\n',
            encoding="utf-8",
        )
        old_ts = time.time() - 45 * 86400
        os.utime(holdout, (old_ts, old_ts))
        hh_stale = walker._holdout_health(self.asset, stale_days=30)
        self.assertEqual(hh_stale["status"], "stale")
        self.assertIn("3건 (45d [정체])", hh_stale["summary"])

        # status & walk --dry-run display metadata without leaking holdout contents
        buf_status = io.StringIO()
        with contextlib.redirect_stdout(buf_status):
            rc_s = walker.main(["--home", str(self.home), "status"])
        self.assertEqual(rc_s, 0)
        self.assertIn("holdout: 3건 (45d [정체])", buf_status.getvalue())
        self.assertNotIn(secret, buf_status.getvalue())

        buf_walk = io.StringIO()
        with contextlib.redirect_stdout(buf_walk):
            rc_w = walker.main(["--home", str(self.home), "walk", "--dry-run"])
        self.assertEqual(rc_w, 0)
        self.assertIn("holdout", buf_walk.getvalue())
        self.assertIn("3건 (45d [정체])", buf_walk.getvalue())
        self.assertNotIn(secret, buf_walk.getvalue())

        # ok (3 cases, fresh mtime)
        now_ts = time.time()
        os.utime(holdout, (now_ts, now_ts))
        hh_ok = walker._holdout_health(self.asset, stale_days=30)
        self.assertEqual(hh_ok["status"], "ok")
        self.assertEqual(hh_ok["summary"], "3건 (0d)")

    def test_evolve_track_a_package_and_single_file(self) -> None:
        self._approve_contract()
        # 1. Single-file Champion still writes challenger_a.md
        with mock.patch.object(walker, "_run_cli_prompt", return_value=("# Improved Single\n", 0.2, {})):
            rc_single = walker.main(["--home", str(self.home), "evolve", "demo", "--tracks", "a", "--cli", "codex"])
        self.assertEqual(rc_single, 0)
        self.assertTrue((self.asset / "candidates" / "challenger_a.md").is_file())
        self.assertFalse((self.asset / "candidates" / "challenger_a").exists())

        # 2. Multi-file package Champion writes candidates/challenger_a/ with manifest
        pkg_home = Path(tempfile.mkdtemp(dir=self.home))
        pkg_asset = pkg_home / "assets" / "pkgdemo"
        (pkg_asset / "evals").mkdir(parents=True)
        (pkg_asset / "scripts").mkdir(parents=True)
        (pkg_asset / "references").mkdir(parents=True)
        (pkg_home / "walker.yaml").write_text("default_cli: codex\n", encoding="utf-8")
        (pkg_asset / "SKILL.md").write_text("# Pkg Demo\nRun scripts/helper.py\n", encoding="utf-8")
        (pkg_asset / "scripts" / "helper.py").write_text("print('ok')\n", encoding="utf-8")
        (pkg_asset / "walker-package.json").write_text(
            json.dumps({"schema_version": 1, "files": ["SKILL.md", "scripts/helper.py"]}, indent=2),
            encoding="utf-8",
        )
        (pkg_asset / "meta.yaml").write_text(
            'name: pkgdemo\nkind: skill\nentry_file: SKILL.md\nnorth_star: "Deterministic helper"\n',
            encoding="utf-8",
        )
        (pkg_asset / "evals" / "dev.yaml").write_text(
            '- id: dev-001\n  input: "run"\n  expected: "prints ok"\n',
            encoding="utf-8",
        )
        walker.main(["--home", str(pkg_home), "contract", "pkgdemo", "--init"])
        req_p = pkg_asset / "requirements.json"
        req_d = json.loads(req_p.read_text(encoding="utf-8"))
        req_d["approved"] = True
        req_d["approved_by"] = "tester"
        req_p.write_text(json.dumps(req_d, indent=2), encoding="utf-8")

        bundle_reply = json.dumps({
            "schema_version": 1,
            "files": {
                "SKILL.md": "# Pkg Demo v2\nRun scripts/helper.py\n",
                "scripts/helper.py": "print('ok v2')\n",
            },
        })
        captured_prompts: list[str] = []

        def fake_cli(_cli: str, prompt: str, **_kw: object):
            captured_prompts.append(prompt)
            return bundle_reply, 0.3, {}

        with mock.patch.object(walker, "_run_cli_prompt", side_effect=fake_cli):
            rc_pkg = walker.main(["--home", str(pkg_home), "evolve", "pkgdemo", "--tracks", "a", "--cli", "codex"])
        self.assertEqual(rc_pkg, 0)
        self.assertIn("scripts/helper.py", captured_prompts[0])
        cand_dir = pkg_asset / "candidates" / "challenger_a"
        self.assertTrue((cand_dir / "SKILL.md").is_file())
        self.assertTrue((cand_dir / "scripts" / "helper.py").is_file())
        self.assertTrue((cand_dir / "walker-package.json").is_file())

        # Refuses overwrite when challenger_a/ package already exists
        with self.assertRaises(ValueError):
            walker.main(["--home", str(pkg_home), "evolve", "pkgdemo", "--tracks", "a", "--cli", "codex"])

    def test_parse_model_targets_with_effort_and_validation(self) -> None:
        parsed = walker._parse_model_targets(
            "antigravity:default@low,codex:gpt-5@high,claude:sonnet,default@medium",
            "antigravity",
            default_effort="minimal",
        )
        self.assertEqual(
            parsed,
            [
                ("antigravity", "", "low"),
                ("codex", "gpt-5", "high"),
                ("claude", "sonnet", "minimal"),
                ("antigravity", "", "medium"),
            ],
        )
        with self.assertRaises(ValueError):
            walker._parse_model_targets("codex:gpt-5@turbo", "codex")

    def test_run_cli_prompt_forwards_effort_flags(self) -> None:
        captured: list[tuple[str, list[str]]] = []

        def fake_run(cmd, **_kw):
            captured.append((cmd[0], list(cmd)))
            return mock.Mock(returncode=0, stdout="ok\n", stderr="")

        with mock.patch.object(walker, "run_bounded", side_effect=fake_run):
            walker._run_cli_prompt("claude", "hi", effort="low")
            walker._run_cli_prompt("codex", "hi", effort="high")
            walker._run_cli_prompt("antigravity", "hi", effort="medium")

        self.assertEqual(len(captured), 3)
        self.assertIn("--effort", captured[0][1])
        self.assertEqual(captured[0][1][captured[0][1].index("--effort") + 1], "low")
        self.assertIn("model_reasoning_effort=high", captured[1][1])
        self.assertIn("--effort", captured[2][1])
        self.assertEqual(captured[2][1][captured[2][1].index("--effort") + 1], "medium")

        with self.assertRaises(ValueError):
            walker._run_cli_prompt("claude", "hi", effort="invalid")

    def test_arena_candidates_filter_and_effort_matrix_dry_run(self) -> None:
        holdout = self.asset / "evals" / "holdout.yaml"
        holdout.write_text('- id: h-001\n  input: "hi"\n  expected: "hello"\n', encoding="utf-8")

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = walker.main([
                "--home", str(self.home),
                "arena", "demo",
                "--split", "holdout",
                "--candidates", "champion,bare",
                "--models", "antigravity:default@low,antigravity:default@medium",
                "--dry-run",
            ])
        self.assertEqual(rc, 0)
        out = buf.getvalue()
        self.assertIn("antigravity:default@low", out)
        self.assertIn("antigravity:default@medium", out)
        self.assertIn("champion", out)
        self.assertIn("bare", out)
        self.assertNotIn("challenger_a", out)
        self.assertIn("생성 4회 + 채점 4회", out)

        rc_bad = walker.main([
            "--home", str(self.home),
            "arena", "demo",
            "--split", "holdout",
            "--candidates", "champion,nonexistent",
            "--dry-run",
        ])
        self.assertEqual(rc_bad, 1)


if __name__ == "__main__":
    unittest.main()
