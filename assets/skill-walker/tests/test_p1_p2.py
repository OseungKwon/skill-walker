"""Tests for P1/P2 features: doctor, zero-config discover --ci, rules discovery, usage scan, auto CLI."""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import portfolio
import walker
import workspace


class P1P2Tests(unittest.TestCase):
    def test_discover_cursor_rules_and_ci_gate(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            home = root / "home"
            skills_a = root / "skills_a"
            skills_b = root / "skills_b"
            cursor_rules = root / "rules"
            (skills_a / "alpha").mkdir(parents=True)
            (skills_b / "alpha").mkdir(parents=True)
            cursor_rules.mkdir(parents=True)

            (skills_a / "alpha" / "SKILL.md").write_text(
                "---\nname: alpha\ndescription: \"Deploy kubernetes manifests safely\"\n---\n# Alpha\nBody A\n",
                encoding="utf-8",
            )
            # Diverged duplicate copy -> must fail --ci with exit code 2
            (skills_b / "alpha" / "SKILL.md").write_text(
                "---\nname: alpha\ndescription: \"Deploy kubernetes manifests safely\"\n---\n# Alpha\nBody B (drifted)\n",
                encoding="utf-8",
            )
            # Cursor rule file (.mdc) inside a `rules` directory
            (cursor_rules / "ts-style.mdc").write_text(
                "---\ndescription: \"Enforce strict TypeScript style\"\n---\nUse strict mode.\n",
                encoding="utf-8",
            )

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc_fail = walker.main([
                    "--home", str(home),
                    "discover",
                    "--path", str(skills_a),
                    "--path", str(skills_b),
                    "--path", str(cursor_rules),
                    "--ci",
                    "--json",
                ])
            self.assertEqual(rc_fail, 2)
            payload = json.loads(buf.getvalue())
            self.assertFalse(payload["ci"]["passed"])
            names = {s["name"]: s["kind"] for s in payload["skills"]}
            self.assertEqual(names.get("ts-style"), "rule")
            self.assertEqual(names.get("alpha"), "skill")

            # Clean directory without duplicates passes --ci with exit code 0
            buf_ok = io.StringIO()
            with contextlib.redirect_stdout(buf_ok):
                rc_ok = walker.main([
                    "--home", str(home),
                    "discover",
                    "--path", str(skills_a),
                    "--path", str(cursor_rules),
                    "--ci",
                    "--max-desc-tokens", "500",
                ])
            self.assertEqual(rc_ok, 0)
            self.assertIn("[CI PASS]", buf_ok.getvalue())

            # Exceeding max-desc-tokens fails --ci
            buf_tok = io.StringIO()
            with contextlib.redirect_stdout(buf_tok):
                rc_tok = walker.main([
                    "--home", str(home),
                    "discover",
                    "--path", str(skills_a),
                    "--ci",
                    "--max-desc-tokens", "1",
                ])
            self.assertEqual(rc_tok, 2)
            self.assertIn("Always-on description tokens exceeded", buf_tok.getvalue())

    def test_doctor_json_output_without_setup(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            home = Path(td) / "fresh-home"
            buf = io.StringIO()
            with patch("shutil.which", side_effect=lambda b: "/usr/bin/claude" if b == "claude" else None):
                with contextlib.redirect_stdout(buf):
                    rc = walker.main(["--home", str(home), "doctor", "--json"])
            self.assertEqual(rc, 0)
            data = json.loads(buf.getvalue())
            self.assertTrue(data["healthy"])
            self.assertFalse(data["home"]["config_exists"])
            self.assertIn("claude", data["clis"]["installed"])

    def test_scan_skill_usage_ignores_catalog_and_counts_sessions(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ag = root / "brain"
            conv = ag / "c1" / ".system_generated" / "logs"
            conv.mkdir(parents=True)
            (conv / "transcript.jsonl").write_text(
                "/skills/a/SKILL.md /skills/b/SKILL.md /skills/c/SKILL.md /skills/d/SKILL.md\n"
                "read /skills/skill-walker/SKILL.md\n"
                "read /skills/skill-walker/SKILL.md\n",
                encoding="utf-8",
            )
            res = portfolio.scan_skill_usage(
                ["skill-walker", "a", "unused-one"],
                days=30,
                sources=(("Antigravity", str(ag), "antigravity"),),
            )
            self.assertEqual(res["counts"], {"skill-walker": 1})
            self.assertEqual(res["unused_skills"], ["a", "unused-one"])
            self.assertFalse(res["partial"])

    def test_resolve_default_cli_precedence(self) -> None:
        self.assertEqual(
            workspace.resolve_default_cli({"default_cli": "codex"}, "claude", env={"ANTIGRAVITY_AGENT": "1"}),
            "claude",
        )
        self.assertEqual(
            workspace.resolve_default_cli({"default_cli": "auto"}, "", env={"CLAUDECODE": "1"}),
            "claude",
        )
        self.assertEqual(
            workspace.resolve_default_cli({"default_cli": "auto"}, "", env={"CODEX_THREAD_ID": "1"}),
            "codex",
        )
        self.assertEqual(
            workspace.resolve_default_cli({"default_cli": "auto"}, "", env={"ANTIGRAVITY_AGENT": "1"}),
            "antigravity",
        )
        self.assertEqual(
            workspace.resolve_default_cli({"default_cli": "auto", "fallback_cli": "codex"}, "", env={}),
            "codex",
        )


if __name__ == "__main__":
    unittest.main()
