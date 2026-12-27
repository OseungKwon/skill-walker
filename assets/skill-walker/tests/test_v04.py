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
import arena_command
import asset_commands
import briefing
import evolution
import model_cli
import packages
import promotion
import review_commands
import workspace
from arena import _parse_model_targets
from contracts import ContractError, check_contract, parse_reviewer_json
from dashboard import build_asset_report_markdown, build_briefing_markdown, write_markdown_reports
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
        with mock.patch.object(model_cli, "_run_cli_prompt", return_value=(mock_response, 0.5, {})):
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
        report = {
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
        }
        asset = {
            "name": "demo",
            "kind": "skill",
            "gate_mode": "strict",
            "contract": {"exists": True, "approved": False, "approved_by": "", "requirement_count": 1},
            "run_indices": [0],
            "representative": 0,
            "triage_status": "verify",
            "triage_reason": "challenger_a · 필수 동작의 독립 검증이 필요합니다.",
        }
        md = build_asset_report_markdown(asset, [report], [])
        self.assertIn("Promotion Gate Checklist", md)
        self.assertIn("Token & time budget check", md)
        self.assertIn("core-north-star", md)
        self.assertIn("abcdef123456", md)

    def test_holdout_health_status_and_walk_do_not_leak_contents(self) -> None:
        # missing
        hh_missing = asset_commands._holdout_health(self.asset)
        self.assertEqual(hh_missing["status"], "missing")
        self.assertEqual(hh_missing["summary"], "none [missing]")

        # empty
        holdout = self.asset / "evals" / "holdout.yaml"
        holdout.write_text("# empty\n", encoding="utf-8")
        hh_empty = asset_commands._holdout_health(self.asset)
        self.assertEqual(hh_empty["status"], "empty")
        self.assertEqual(hh_empty["summary"], "0 cases [empty]")

        # thin (2 cases) with secret payload that must NEVER appear in status/walk output
        secret = "TOP_SECRET_HOLDOUT_STRING_XYZ"
        holdout.write_text(
            f'- id: h-001\n  input: "{secret}"\n'
            '- id: h-002\n  input: "second"\n',
            encoding="utf-8",
        )
        hh_thin = asset_commands._holdout_health(self.asset)
        self.assertEqual(hh_thin["status"], "thin")
        self.assertIn("2 cases [thin]", hh_thin["summary"])

        # stale (3 cases, mtime 45 days ago)
        holdout.write_text(
            f'- id: h-001\n  input: "{secret}"\n'
            '- id: h-002\n  input: "second"\n'
            '- id: h-003\n  input: "third"\n',
            encoding="utf-8",
        )
        old_ts = time.time() - 45 * 86400
        os.utime(holdout, (old_ts, old_ts))
        hh_stale = asset_commands._holdout_health(self.asset, stale_days=30)
        self.assertEqual(hh_stale["status"], "stale")
        self.assertIn("3 cases (45d [stale])", hh_stale["summary"])

        # status & walk --dry-run display metadata without leaking holdout contents
        buf_status = io.StringIO()
        with contextlib.redirect_stdout(buf_status):
            rc_s = walker.main(["--home", str(self.home), "status"])
        self.assertEqual(rc_s, 0)
        self.assertIn("holdout: 3 cases (45d [stale])", buf_status.getvalue())
        self.assertNotIn(secret, buf_status.getvalue())

        buf_walk = io.StringIO()
        with contextlib.redirect_stdout(buf_walk):
            rc_w = walker.main(["--home", str(self.home), "walk", "--dry-run"])
        self.assertEqual(rc_w, 0)
        self.assertIn("holdout", buf_walk.getvalue())
        self.assertIn("3 cases (45d [stale])", buf_walk.getvalue())
        self.assertNotIn(secret, buf_walk.getvalue())

        # ok (3 cases, fresh mtime)
        now_ts = time.time()
        os.utime(holdout, (now_ts, now_ts))
        hh_ok = asset_commands._holdout_health(self.asset, stale_days=30)
        self.assertEqual(hh_ok["status"], "ok")
        self.assertEqual(hh_ok["summary"], "3 cases (0d)")

    def test_evolve_track_a_package_and_single_file(self) -> None:
        self._approve_contract()
        # 1. Single-file Champion still writes challenger_a.md
        with mock.patch.object(model_cli, "_run_cli_prompt", return_value=("# Improved Single\n", 0.2, {})):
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

        with mock.patch.object(model_cli, "_run_cli_prompt", side_effect=fake_cli):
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
        parsed = _parse_model_targets(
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
            _parse_model_targets("codex:gpt-5@turbo", "codex")

    def test_run_cli_prompt_forwards_effort_flags(self) -> None:
        captured: list[tuple[str, list[str]]] = []

        def fake_run(cmd, **_kw):
            captured.append((cmd[0], list(cmd)))
            return mock.Mock(returncode=0, stdout="ok\n", stderr="")

        with mock.patch.object(model_cli, "run_bounded", side_effect=fake_run):
            model_cli._run_cli_prompt("claude", "hi", effort="low")
            model_cli._run_cli_prompt("codex", "hi", effort="high")
            model_cli._run_cli_prompt("antigravity", "hi", effort="medium")

        self.assertEqual(len(captured), 3)
        self.assertIn("--effort", captured[0][1])
        self.assertEqual(captured[0][1][captured[0][1].index("--effort") + 1], "low")
        self.assertIn("model_reasoning_effort=high", captured[1][1])
        self.assertIn("--effort", captured[2][1])
        self.assertEqual(captured[2][1][captured[2][1].index("--effort") + 1], "medium")

        with self.assertRaises(ValueError):
            model_cli._run_cli_prompt("claude", "hi", effort="invalid")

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
        self.assertIn("4 gen + 4 judge", out)

        rc_bad = walker.main([
            "--home", str(self.home),
            "arena", "demo",
            "--split", "holdout",
            "--candidates", "champion,nonexistent",
            "--dry-run",
        ])
        self.assertEqual(rc_bad, 1)

    def test_summarize_active_radar_filters_tags_and_inactive(self) -> None:
        sample = (
            "# Radar\n\n"
            "## P-01. Core\n- **status**: `proven`\n- **tags**: `all`\n- body1\n\n"
            "## P-02. CodeOnly\n- **status**: `proposed`\n- **tags**: `skill, code-gen`\n- body2\n\n"
            "## P-03. SecurityOnly\n- **status**: `proposed`\n- **tags**: `harness, safety`\n- body3\n\n"
            "## P-04. Old\n- status: retired\n- tags: all\n- body4\n"
        )
        out_rule = evolution._summarize_active_radar(sample, asset_kind="rule")
        self.assertIn("## P-01. Core", out_rule)
        self.assertNotIn("- body2", out_rule)
        self.assertNotIn("- body3", out_rule)
        self.assertNotIn("- body4", out_rule)
        self.assertIn("Unrelated-Tag Card Index", out_rule)
        self.assertIn("Inactive Card Index", out_rule)
        self.assertIn("P-04. Old (`retired`)", out_rule)

        out_skill = evolution._summarize_active_radar(sample, asset_kind="skill")
        self.assertIn("- body2", out_skill)
        self.assertNotIn("- body3", out_skill)

    def test_lint_radar_markdown_warnings(self) -> None:
        sample = (
            "## P-01. MissingStatus\n- **tags**: `all`\n- https://example.com/doc\n\n"
            "## P-02. MissingTags\n- **status**: `proposed`\n- https://example.com/doc\n\n"
            "## P-03. RootUrl\n- **status**: `proposed`\n- **tags**: `all`\n- https://arxiv.org\n\n"
            "## P-04. Valid\n- **status**: `proven`\n- **tags**: `all`\n- https://github.com/org/repo\n"
        )
        warnings = evolution._lint_radar_markdown(sample, active_cap=2)
        joined = "\n".join(warnings)
        self.assertIn("P-01. MissingStatus: missing status field", joined)
        self.assertIn("P-02. MissingTags: missing tags field", joined)
        self.assertIn("P-03. RootUrl: source URL is domain root only", joined)
        self.assertIn("Active cards 3 > cap 2", joined)
        self.assertNotIn("P-04. Valid", joined)

    def test_decode_agy_stream_extracts_response_and_usage(self) -> None:
        from accounting import decode_stream

        raw = "\n".join([
            '{"event":"init","conversation_id":"c1","init":{"cwd":"/tmp"}}',
            '{"event":"step_update","step_update":{"step_index":0,"state":"DONE","step_type":"user_input"}}',
            '{"event":"step_update","step_update":{"step_index":1,"state":"DONE","step_type":"agent_response","text_delta":"ok"}}',
            '{"event":"result","result":{"status":"SUCCESS","response":"## 설계 판정\\nKEEP","usage":{"input_tokens":100,"output_tokens":20,"cache_read_tokens":5}}}',
        ])
        decoded = decode_stream(raw)
        self.assertIsNotNone(decoded)
        result, counters = decoded
        self.assertEqual(result["response"], "## 설계 판정\nKEEP")
        self.assertEqual(counters, {"tool_calls": 0, "model_calls": 1})

        # Unknown step types fail closed without fabricating tool counts.
        raw_with_tool = "\n".join([
            '{"event":"init","conversation_id":"c1","init":{"cwd":"/tmp"}}',
            '{"event":"step_update","step_update":{"step_index":0,"state":"DONE","step_type":"user_input"}}',
            '{"event":"step_update","step_update":{"step_index":1,"state":"DONE","step_type":"unknown_tool_step"}}',
            '{"event":"result","result":{"status":"SUCCESS","response":"done","usage":{"input_tokens":10,"output_tokens":5}}}',
        ])
        decoded_tool = decode_stream(raw_with_tool)
        self.assertIsNotNone(decoded_tool)
        self.assertEqual(decoded_tool[0]["response"], "done")
        self.assertEqual(decoded_tool[1], {})

    def test_antigravity_isolated_keeps_home_and_uses_settings_flag(self) -> None:
        captured: list[tuple[list[str], dict | None]] = []

        def fake_run(cmd, **kw):
            captured.append((list(cmd), kw.get("env")))
            return mock.Mock(
                returncode=0,
                stdout=(
                    '{"event":"init","conversation_id":"c1"}\n'
                    '{"event":"step_update","step_update":{"step_index":0,"step_type":"user_input"}}\n'
                    '{"event":"step_update","step_update":{"step_index":1,"step_type":"agent_response"}}\n'
                    '{"event":"result","result":{"status":"SUCCESS","response":"OK","usage":{"input_tokens":1,"output_tokens":1}}}\n'
                ),
                stderr="",
            )

        with mock.patch.object(model_cli, "run_bounded", side_effect=fake_run):
            text, _elapsed, usage = model_cli._run_cli_prompt("antigravity", "ping", isolated=True)

        self.assertEqual(text, "OK")
        self.assertEqual(usage.get("tool_calls"), 0)
        self.assertEqual(len(captured), 1)
        cmd, env = captured[0]
        self.assertIsNone(env)
        self.assertIn("--disable-slash-commands", cmd)
        self.assertIn("--no-server", cmd)
        self.assertIn("--sandbox", cmd)
        self.assertIn("--settings", cmd)
        self.assertEqual(cmd[cmd.index("--settings") + 1], "{}")

    def test_fast_gate_and_auto_dry_run(self) -> None:
        champ = {"avg_score": 91.0, "prompt_chars": 4000, "budget_verified": False}
        better = {"avg_score": 95.0, "prompt_chars": 2400, "total": 2, "passed": 2, "errors": 0, "budget_verified": False}
        ok, reason, badges = promotion._evaluate_fast_gate(champ, better, "PASS")
        self.assertTrue(ok)
        self.assertIn("PASS (fast mode", reason)
        self.assertIn("estimated budget counters", badges)
        self.assertIn("small holdout sample (2)", badges)

        regressed = {"avg_score": 89.0, "prompt_chars": 2000, "total": 2, "passed": 2, "errors": 0}
        ok_reg, reason_reg, _ = promotion._evaluate_fast_gate(champ, regressed, "PASS")
        self.assertFalse(ok_reg)
        self.assertIn("Score regression", reason_reg)

        with_err = {"avg_score": 99.0, "prompt_chars": 2000, "total": 2, "passed": 1, "errors": 1}
        ok_err, reason_err, _ = promotion._evaluate_fast_gate(champ, with_err, "PASS")
        self.assertFalse(ok_err)
        self.assertIn("execution error", reason_err)

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = walker.main(["--home", str(self.home), "auto", "demo", "--dry-run"])
        self.assertEqual(rc, 0)
        self.assertIn("mode=fast", buf.getvalue())
        self.assertIn("final summary", buf.getvalue())

    def test_auto_screens_challengers_before_independent_review(self) -> None:
        self._approve_contract()
        candidate_path = self.asset / "candidates/challenger_b.md"
        candidate_path.write_text("# Alternative demo skill\n", encoding="utf-8")
        suite = self.asset / "evals/holdout.yaml"
        suite.write_text('- id: fixture\n  input: "format status"\n', encoding="utf-8")
        reports = self.home / "reports"
        baseline = {
            "total": 3, "passed": 3, "errors": 0, "avg_score": 90.0,
            "prompt_chars": 500, "avg_latency": 1.0, "budget_verified": True,
            "budget_limits": {},
        }
        champion = {**baseline, "id": "champion"}
        failed = {**baseline, "id": "challenger_a", "avg_score": 95.0, "passed": 2}
        viable = {**baseline, "id": "challenger_b", "avg_score": 93.0, "prompt_chars": 300}

        for mode in ("fast", "strict"):
            for candidate in (None, viable):
                with self.subTest(mode=mode, has_viable_candidate=candidate is not None):
                    summaries = [champion, failed]
                    if candidate is not None:
                        summaries.append(candidate)

                    def fake_arena(args):
                        if args.split == "holdout":
                            args.arena_run_id = "fixture"
                            result = {
                                "run_id": args.arena_run_id, "asset": "demo", "split": "holdout",
                                "engine": "cli", "summaries": summaries,
                                "evaluation": {
                                    "promotion_inputs": promotion._promotion_inputs(self.asset, suite),
                                    "bundles": {
                                        "champion": packages.bundle_hashes(self.asset / "SKILL.md"),
                                        "challenger_b": packages.bundle_hashes(candidate_path),
                                    },
                                },
                            }
                        else:
                            result = {"details": [{"case_id": "dev-001", "output": "observed output"}]}
                        (reports / f"demo-{args.split}-codex-result.json").write_text(
                            json.dumps(result), encoding="utf-8",
                        )
                        return 0

                    with (
                        mock.patch.object(arena_command, "cmd_arena", side_effect=fake_arena) as arena,
                        mock.patch.object(review_commands, "cmd_verify", return_value=0) as verify,
                        mock.patch.object(workspace, "_auto_refresh_dashboard"),
                        contextlib.redirect_stdout(io.StringIO()) as stdout,
                    ):
                        rc = walker.main([
                            "--home", str(self.home), "auto", "demo", "--mode", mode, "--skip-evolve",
                        ])
                    self.assertEqual(rc, 0)
                    record_path = max((reports / "history" / "auto").glob("*.json"), key=lambda p: p.stat().st_mtime_ns)
                    record = json.loads(record_path.read_text(encoding="utf-8"))
                    self.assertIn("holdout", record["stage_seconds"])
                    report = (reports / "demo-improvement.md").read_text(encoding="utf-8")
                    self.assertIn("## What Improved (by case)", report)
                    self.assertIn("## Efficiency Delta", report)
                    self.assertIn("=== Auto Pipeline Summary (1 decision) ===", stdout.getvalue())
                    if candidate is None:
                        self.assertEqual([c.args[0].split for c in arena.call_args_list], ["holdout"])
                        verify.assert_not_called()
                        self.assertEqual(record["stages"]["verify"], "skipped")
                        self.assertEqual(record["verify_status"], "SKIPPED")
                        self.assertNotIn("dev", record["stage_seconds"])
                        self.assertNotIn("verify", record["stage_seconds"])
                        self.assertIn("skipping dev eval and independent verify", stdout.getvalue())
                        self.assertFalse(record["promote_ok"])
                    else:
                        self.assertEqual([c.args[0].split for c in arena.call_args_list], ["holdout", "dev"])
                        self.assertEqual(arena.call_args.args[0].candidates, "challenger_b")
                        verify.assert_called_once()
                        self.assertEqual(verify.call_args.args[0].candidate, "challenger_b")
                        self.assertEqual(record["verify_status"], "PASS")
                        self.assertEqual(record["promote_ok"], mode == "fast")
                        self.assertIn("dev", record["stage_seconds"])
                        self.assertIn("verify", record["stage_seconds"])

    def test_markdown_briefing_and_asset_reports_generation(self) -> None:
        self.assertEqual(briefing._decision_stage_for("promote"), "action_ready")
        self.assertEqual(briefing._decision_stage_for("failed"), "needs_attention")
        self.assertEqual(briefing._decision_stage_for("contract_missing"), "needs_attention")
        self.assertEqual(briefing._decision_stage_for("stale"), "needs_eval")
        self.assertEqual(briefing._decision_stage_for("healthy"), "healthy")

        sleep = briefing._compute_sleep_test({
            "split": "holdout",
            "engine": "cli",
            "summaries": [
                {"id": "champion", "avg_score": 92.0, "errors": 0},
                {"id": "bare", "avg_score": 80.0, "errors": 0},
            ],
        })
        self.assertEqual(sleep["status"], "valuable")
        self.assertEqual(sleep["delta"], 12.0)

        payload = {
            "home": str(self.home),
            "walker_script": "/tmp/walker.py",
            "assets": [{
                "name": "demo",
                "kind": "skill",
                "gate_mode": "fast",
                "decision_stage": "action_ready",
                "triage_status": "promote",
                "triage_reason": "challenger_b · fast 모드 승격 검토 가능",
                "review_candidate": "challenger_b",
                "pipeline": [{"key": "meta", "label": "메타", "status": "done"}],
                "sleep_test": sleep,
                "run_indices": [],
                "representative": None,
            }],
            "reports": [],
            "walks": [],
            "autos": [{
                "run_id": "auto-1",
                "kind": "auto",
                "asset": "demo",
                "status": "succeeded",
                "started_at": "2026-12-26T16:00:00+09:00",
                "stages": {"evolve": "succeeded", "arena": "succeeded", "verify": "succeeded"},
                "best_candidate": "challenger_b",
            }],
            "radar": {"last_pattern_file": "2026-12-26.md", "last_radar_at": "2026-12-26T01:00:00", "cli": "antigravity"},
            "promotions": [],
            "schedule": {"connected": False, "provider": "", "entries": [], "recommended_cron": "0 9 * * 1-5 walker"},
        }
        briefing_md = build_briefing_markdown(payload)
        self.assertIn("# skill-walker brief", briefing_md)
        self.assertIn("ready for promotion review", briefing_md)
        self.assertIn("+12.0pt", briefing_md)
        self.assertIn("auto succeeded", briefing_md)
        self.assertNotIn("python3 /tmp/walker.py", briefing_md)

        reports_dir = self.home / "reports"
        briefing_path, asset_paths = write_markdown_reports(payload, reports_dir)
        self.assertTrue(briefing_path.is_file())
        self.assertIn("demo", asset_paths)
        self.assertTrue(asset_paths["demo"].is_file())
        self.assertIn("# `demo`", asset_paths["demo"].read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
