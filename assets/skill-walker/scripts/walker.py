"""skill-walker CLI entry point."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

import arena_command
import review_commands
from arena_evaluation import DEFAULT_JOBS, VALID_CLIS, VALID_EFFORTS
from asset_commands import cmd_capture, cmd_discover, cmd_doctor, cmd_init, cmd_list, cmd_setup, cmd_status
from briefing import cmd_improve, cmd_view
from evolution import cmd_critic, cmd_evolve, cmd_radar
from promotion import cmd_promote
from review_commands import cmd_contract
from workflows import cmd_auto, cmd_prep, cmd_walk
from workspace import VALID_ENGINES, VALID_KINDS, VALID_SPLITS, _configure_home, resolve_home_dir


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="walker",
        description="skill-walker CLI — don't sleep. use skill-walker.",
    )
    parser.add_argument(
        "--home",
        default="",
        help="Personal data home directory (default: $SKILL_WALKER_HOME, ~/.skill-walker, or repo root)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_contract = sub.add_parser("contract", help="Inspect required behavior coverage/evidence without parsing eval cases")
    p_contract.add_argument("name")
    p_contract.add_argument("--candidate", default="")
    p_contract.add_argument("--output", default="", help="Save contract-check JSON")
    p_contract.add_argument("--init", action="store_true", help="Generate unapproved requirements.json draft from meta.yaml and dev.yaml")
    p_contract.add_argument("--force", action="store_true", help="Overwrite existing requirements.json when used with --init")
    p_contract.set_defaults(func=cmd_contract)

    p_verify = sub.add_parser("verify", help="Scaffold or run an isolated independent reviewer to produce verification/<candidate>.json")
    p_verify.add_argument("name", help="Registered asset name")
    p_verify.add_argument("candidate", help="Candidate name (e.g. challenger_a, challenger_b, champion)")
    p_verify.add_argument("--evidence", action="append", default=[], help="Evidence file path to stage and hash (repeatable)")
    p_verify.add_argument("--from-arena", action="store_true", help="Collect generated artifacts from the latest Arena report")
    p_verify.add_argument("--reviewer", default="", help="Reviewer identifier string (reviewed_by)")
    p_verify.add_argument("--cli", choices=VALID_CLIS, default="", help="Isolated reviewer CLI (omit to scaffold UNVERIFIED)")
    p_verify.add_argument("--model", default="", help="Model override for the independent reviewer CLI")
    p_verify.add_argument("--effort", choices=VALID_EFFORTS, default="", help="Reasoning effort (none|minimal|low|medium|high|xhigh|max)")
    p_verify.add_argument("--dry-run", action="store_true", help="Preview verification plan without running")
    p_verify.set_defaults(func=review_commands.cmd_verify)

    p_list = sub.add_parser("list", help="List registered assets")
    p_list.set_defaults(func=cmd_list)

    p_status = sub.add_parser("status", help="Summarize engine, data home, radar cards, and reports")
    p_status.set_defaults(func=cmd_status)

    p_init = sub.add_parser("init", help="Register a new asset from template")
    p_init.add_argument("name", help="Asset slug (lowercase letters, digits, -, _)")
    p_init.add_argument("--kind", choices=VALID_KINDS, required=True)
    p_init.add_argument("--source", default="", help="Source file path or URL")
    p_init.add_argument("--description", default="", help="One-line asset description")
    p_init.set_defaults(func=cmd_init)

    p_cap = sub.add_parser("capture", help="Add an eval case to an asset (manually or from a failure trace)")
    p_cap.add_argument("name", help="Registered asset name")
    p_cap.add_argument("--input", default="", help="Task input (optional with --from-trace)")
    p_cap.add_argument("--expected", default="", help="Expected output/behavior (optional with --from-trace)")
    p_cap.add_argument("--from-trace", default="", help="Extract a case draft from a failure log/JSON/JSONL trace file")
    p_cap.add_argument("--cli", choices=VALID_CLIS, default="", help="Isolated CLI for --from-trace extraction (omit for heuristic)")
    p_cap.add_argument("--model", default="", help="Model override for --from-trace CLI")
    p_cap.add_argument("--split", choices=VALID_SPLITS, default="dev")
    p_cap.add_argument("--rubric", default="", help="Grading rubric (optional)")
    p_cap.add_argument("--reason", default="", help="Reason for capturing this case")
    p_cap.add_argument("--dry-run", action="store_true", help="Preview extracted case without modifying eval files")
    p_cap.set_defaults(func=cmd_capture)

    p_arena = sub.add_parser("arena", help="Benchmark Champion, Bare (no-skill), and Challengers in Arena")
    p_arena.add_argument("name", help="Registered asset name")
    p_arena.add_argument("--split", choices=VALID_SPLITS, default="holdout")
    p_arena.add_argument("--engine", choices=VALID_ENGINES, default="", help="Engine override (cli or promptfoo)")
    p_arena.add_argument("--cli", choices=VALID_CLIS, default="", help="CLI override (claude, codex, antigravity)")
    p_arena.add_argument("--model", default="", help="Model override passed to CLI")
    p_arena.add_argument("--effort", choices=VALID_EFFORTS, default="", help="Reasoning effort (none|minimal|low|medium|high|xhigh|max)")
    p_arena.add_argument("--models", default="", help="Comma-separated matrix targets (e.g. claude:default@low,codex:default@medium)")
    p_arena.add_argument("--candidates", default="", help="Comma-separated candidate filter (e.g. champion,bare)")
    p_arena.add_argument("--provider", default="", help="Provider override for promptfoo engine")
    p_arena.add_argument("--jobs", "-j", type=int, default=0, help=f"Parallel worker count (default {DEFAULT_JOBS}, env SKILL_WALKER_JOBS, 1=serial)")
    p_arena.add_argument("--no-cache", action="store_true", help="Bypass content-hash cache and re-run generation/judging")
    p_arena.add_argument("--dry-run", action="store_true", help="Preview execution plan without running")
    p_arena.set_defaults(func=arena_command.cmd_arena)

    p_radar = sub.add_parser("radar", help="Research latest agent/skill methodologies and update pattern cards")
    p_radar.add_argument("--cli", choices=VALID_CLIS, default="", help="CLI override")
    p_radar.add_argument("--model", default="", help="Model override")
    p_radar.add_argument("--effort", choices=VALID_EFFORTS, default="", help="Reasoning effort (none|minimal|low|medium|high|xhigh|max)")
    p_radar.add_argument("--topic", default="", help="Extra research topic for this run")
    p_radar.add_argument("--dry-run", action="store_true", help="Preview research plan without calling CLI")
    p_radar.set_defaults(func=cmd_radar)

    p_evolve = sub.add_parser("evolve", help="Generate Track A/B candidates (holdout evals strictly isolated)")
    p_evolve.add_argument("name", help="Registered asset name")
    p_evolve.add_argument("--tracks", default="a,b", help="Tracks to generate: a, b, or a,b")
    p_evolve.add_argument("--cli", choices=VALID_CLIS, default="", help="CLI override")
    p_evolve.add_argument("--model", default="", help="Model override")
    p_evolve.add_argument("--effort", choices=VALID_EFFORTS, default="", help="Reasoning effort (none|minimal|low|medium|high|xhigh|max)")
    p_evolve.add_argument("--run-arena", action="store_true", help="Run holdout Arena immediately after evolution")
    p_evolve.add_argument("--archive-existing", action="store_true", help="Archive existing packaged candidates before regenerating")
    p_evolve.add_argument("--dry-run", action="store_true", help="Preview evolution plan without generating")
    p_evolve.set_defaults(func=cmd_evolve)

    p_promote = sub.add_parser("promote", help="Preview candidate diff or safely promote to Champion with backup")
    p_promote.add_argument("name", help="Registered asset name")
    p_promote.add_argument("candidate", help="Candidate name (e.g. challenger_a)")
    p_promote.add_argument("--mode", choices=("fast", "strict"), default="", help="Promotion gate mode (default: meta.yaml or strict)")
    p_promote.add_argument("--apply", action="store_true", help="Back up Champion and apply candidate")
    p_promote.add_argument("--full-diff", action="store_true", help="Show full unified diff")
    p_promote.set_defaults(func=cmd_promote)

    p_auto = sub.add_parser("auto", help="Run evolve -> holdout Arena -> verify -> improvement summary end-to-end")
    p_auto.add_argument("name", help="Registered asset name")
    p_auto.add_argument("--mode", choices=("fast", "strict"), default="", help="Gate mode (default: meta.yaml or fast)")
    p_auto.add_argument("--tracks", default="a,b", help="Tracks to evolve: a, b, or a,b")
    p_auto.add_argument("--cli", choices=VALID_CLIS, default="", help="CLI override")
    p_auto.add_argument("--model", default="", help="Model override")
    p_auto.add_argument("--effort", choices=VALID_EFFORTS, default="", help="Reasoning effort (none|minimal|low|medium|high|xhigh|max)")
    p_auto.add_argument("--skip-evolve", action="store_true", help="Reuse existing candidates and start at Arena")
    p_auto.add_argument("--skip-verify", action="store_true", help="Skip automatic dev evidence collection and verify")
    p_auto.add_argument("--dry-run", action="store_true", help="Preview plan without running")
    p_auto.set_defaults(func=cmd_auto)

    p_prep = sub.add_parser("prep", help="Pre-eval cleanup: sync stub content, strip template placeholders, check contract")
    p_prep.add_argument("name", help="Registered asset name")
    p_prep.set_defaults(func=cmd_prep)

    p_improve = sub.add_parser("improve", help="Generate a case-by-case improvement report from the latest Arena run")
    p_improve.add_argument("name", help="Registered asset name")
    p_improve.add_argument("candidate", nargs="?", default="", help="Candidate to compare (default: first challenger)")
    p_improve.add_argument("--split", choices=("dev", "holdout"), default="holdout")
    p_improve.add_argument("--cli", choices=VALID_CLIS, default="")
    p_improve.set_defaults(func=cmd_improve)

    p_critic = sub.add_parser("critic", help="Run Track C design critique (holdout cases excluded)")
    p_critic.add_argument("name", help="Registered asset name")
    p_critic.add_argument("--cli", choices=VALID_CLIS, default="", help="CLI override")
    p_critic.add_argument("--model", default="", help="Model override")
    p_critic.add_argument("--effort", choices=VALID_EFFORTS, default="", help="Reasoning effort (none|minimal|low|medium|high|xhigh|max)")
    p_critic.add_argument("--dry-run", action="store_true", help="Preview critique plan without calling CLI")
    p_critic.set_defaults(func=cmd_critic)

    p_setup = sub.add_parser("setup", help="Initialize personal data home (~/.skill-walker/ or --home)")
    p_setup.add_argument("--force", action="store_true", help="Overwrite existing config and template files")
    p_setup.set_defaults(func=cmd_setup)

    p_walk = sub.add_parser("walk", help="Auto-discover and run radar/evolve/Arena on stale or changed assets")
    p_walk.add_argument("--all", action="store_true", help="Walk all assets regardless of staleness")
    p_walk.add_argument("--no-discover", action="store_true", help="Skip local skill folder discovery and auto-registration")
    p_walk.add_argument("--skip-radar", action="store_true", help="Skip radar research step")
    p_walk.add_argument("--arena-only", action="store_true", help="Run holdout Arena only without evolution")
    p_walk.add_argument("--tracks", default="a,b", help="Tracks to evolve: a, b, or a,b")
    p_walk.add_argument("--cli", choices=VALID_CLIS, default="", help="CLI override")
    p_walk.add_argument("--model", default="", help="Model override")
    p_walk.add_argument("--effort", choices=VALID_EFFORTS, default="", help="Reasoning effort (none|minimal|low|medium|high|xhigh|max)")
    p_walk.add_argument("--stale-days", type=int, default=0, help="Override stale_days from walker.yaml")
    p_walk.add_argument("--dry-run", action="store_true", help="Preview walk plan without executing")
    p_walk.set_defaults(func=cmd_walk)

    p_discover = sub.add_parser("discover", help="Scan local/project skill folders for collisions, drift, bloat, and unused skills")
    p_discover.add_argument("--register", action="store_true", help="Auto-register discovered unregistered skills")
    p_discover.add_argument("--path", dest="paths", action="append", default=[], help="Skill/rules directory to scan (repeatable)")
    p_discover.add_argument("--project", dest="include_project", action="store_true", help="Also scan project-local .agents/skills, .claude/skills, .codex/skills, .cursor/rules")
    p_discover.add_argument("--ci", action="store_true", help="CI gate mode (0 LLM calls; exits 2 on high collisions, diverged duplicates, or missing sources)")
    p_discover.add_argument("--fail-on-bloat", action="store_true", help="With --ci, also fail on bloated skills")
    p_discover.add_argument("--max-desc-tokens", type=int, default=0, help="With --ci, fail if always-on description tokens exceed this limit")
    p_discover.add_argument("--json", dest="json_out", action="store_true", help="Output diagnostics as JSON")
    p_discover.add_argument("--dry-run", action="store_true", help="With --register, preview skills that would be registered")
    p_discover.set_defaults(func=cmd_discover)

    p_doctor = sub.add_parser("doctor", help="Check Python, CLIs, data home, skill folders, and local session log access")
    p_doctor.add_argument("--json", dest="json_out", action="store_true", help="Output environment check as JSON")
    p_doctor.set_defaults(func=cmd_doctor)

    p_view = sub.add_parser("view", help="Generate BRIEFING.md and per-asset Markdown reports")
    p_view.add_argument("name", nargs="?", default="", help="Optional asset name to print/open its detailed report")
    p_view.add_argument("--print", dest="print_md", action="store_true", help="Print the generated Markdown report to stdout")
    p_view.add_argument("--open", action="store_true", help="Open the generated Markdown report in the default app")
    p_view.add_argument("--output", default="", help="Output Markdown file path (default: reports/BRIEFING.md)")
    p_view.set_defaults(func=cmd_view)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    _configure_home(resolve_home_dir(args.home))
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
