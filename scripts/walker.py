#!/usr/bin/env python3
"""skill-walker CLI — zero-dependency standard-library runner."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT_DIR / "assets"
TEMPLATE_DIR = ASSETS_DIR / "_template"
RADAR_PATTERNS_DIR = ROOT_DIR / "radar" / "patterns"
REPORTS_DIR = ROOT_DIR / "reports"
CONFIG_PATH = ROOT_DIR / "walker.yaml"

VALID_KINDS = ("skill", "harness", "rule", "agent")
VALID_SPLITS = ("dev", "holdout")


def _strip_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and (
        (value[0] == '"' and value[-1] == '"')
        or (value[0] == "'" and value[-1] == "'")
    ):
        inner = value[1:-1]
        if value[0] == '"':
            inner = inner.replace('\\"', '"').replace("\\\\", "\\")
        return inner
    return value


def _yaml_quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return f'"{escaped}"'


def parse_simple_mapping_yaml(path: Path) -> dict[str, Any]:
    """Parse the simple flat/nested key-value subset used by walker.yaml and meta.yaml."""
    result: dict[str, Any] = {}
    if not path.exists():
        return result

    stack: list[tuple[int, dict[str, Any]]] = [(-1, result)]
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("- "):
            # Skip list items in simple mapping mode
            continue

        indent = len(raw_line) - len(raw_line.lstrip(" "))
        match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", stripped)
        if not match:
            continue

        key, raw_val = match.group(1), match.group(2).strip()
        while stack and indent <= stack[-1][0]:
            stack.pop()
        current = stack[-1][1]

        if raw_val == "":
            nested: dict[str, Any] = {}
            current[key] = nested
            stack.append((indent, nested))
        else:
            current[key] = _strip_quotes(raw_val)
    return result


def parse_eval_cases_yaml(path: Path) -> list[dict[str, str]]:
    """Parse a YAML list of flat eval case mappings."""
    cases: list[dict[str, str]] = []
    if not path.exists():
        return cases

    current: dict[str, str] | None = None
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        if stripped.startswith("- "):
            if current is not None:
                cases.append(current)
            current = {}
            rest = stripped[2:].strip()
            if rest:
                match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", rest)
                if match:
                    current[match.group(1)] = _strip_quotes(match.group(2))
            continue

        if current is not None:
            match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", stripped)
            if match:
                current[match.group(1)] = _strip_quotes(match.group(2))

    if current is not None:
        cases.append(current)
    return cases


def iter_assets() -> list[Path]:
    if not ASSETS_DIR.exists():
        return []
    return sorted(
        p for p in ASSETS_DIR.iterdir() if p.is_dir() and not p.name.startswith("_")
    )


def _next_case_id(split: str, cases: list[dict[str, str]]) -> str:
    prefix = f"{split}-"
    max_num = 0
    for case in cases:
        cid = case.get("id", "")
        match = re.search(r"(\d+)$", cid)
        if match:
            max_num = max(max_num, int(match.group(1)))
    if max_num > 0:
        return f"{prefix}{max_num + 1:03d}"
    ts = dt.datetime.now().strftime("%Y%m%d%H%M%S")
    return f"{prefix}{ts}"


def _print_table(headers: list[str], rows: list[list[str]]) -> None:
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))
    fmt = "  ".join(f"{{:<{w}}}" for w in widths)
    print(fmt.format(*headers))
    print(fmt.format(*("-" * w for w in widths)))
    for row in rows:
        print(fmt.format(*row))


def cmd_list(_args: argparse.Namespace) -> int:
    assets = iter_assets()
    if not assets:
        print("No registered assets found under assets/.")
        return 0

    rows: list[list[str]] = []
    for asset_dir in assets:
        meta = parse_simple_mapping_yaml(asset_dir / "meta.yaml")
        dev_count = len(parse_eval_cases_yaml(asset_dir / "evals" / "dev.yaml"))
        holdout_count = len(parse_eval_cases_yaml(asset_dir / "evals" / "holdout.yaml"))
        rows.append(
            [
                str(meta.get("name", asset_dir.name)),
                str(meta.get("kind", "unknown")),
                str(dev_count),
                str(holdout_count),
                str(meta.get("source_path", "-")),
            ]
        )
    _print_table(["NAME", "KIND", "DEV", "HOLDOUT", "SOURCE"], rows)
    return 0


def cmd_status(_args: argparse.Namespace) -> int:
    assets = iter_assets()
    patterns = (
        sorted(RADAR_PATTERNS_DIR.glob("*.md")) if RADAR_PATTERNS_DIR.exists() else []
    )
    reports = (
        sorted(
            p
            for p in REPORTS_DIR.iterdir()
            if p.is_file() and p.name != ".gitkeep"
        )
        if REPORTS_DIR.exists()
        else []
    )
    cfg = parse_simple_mapping_yaml(CONFIG_PATH)

    print("skill-walker status")
    print("  subtitle : don't sleep. use skill-walker.")
    print(f"  root     : {ROOT_DIR}")
    print(f"  provider : {cfg.get('default_provider', 'unset')}")
    print(f"  assets   : {len(assets)}")
    for asset_dir in assets:
        meta = parse_simple_mapping_yaml(asset_dir / "meta.yaml")
        print(f"    - {asset_dir.name} ({meta.get('kind', 'unknown')})")
    print(f"  radar    : {len(patterns)} pattern card(s)")
    for pat in patterns:
        print(f"    - {pat.name}")
    print(f"  reports  : {len(reports)} report file(s)")
    for rep in reports[-5:]:
        print(f"    - {rep.name}")
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    name = args.name.strip()
    if not re.match(r"^[a-z0-9][a-z0-9_-]*$", name):
        print(
            f"Error: invalid asset name '{name}'. Use lowercase letters, digits, '-' or '_'.",
            file=sys.stderr,
        )
        return 1

    target = ASSETS_DIR / name
    if target.exists():
        print(f"Error: asset '{name}' already exists at {target}", file=sys.stderr)
        return 1
    if not TEMPLATE_DIR.exists():
        print(f"Error: template directory missing at {TEMPLATE_DIR}", file=sys.stderr)
        return 1

    shutil.copytree(TEMPLATE_DIR, target)
    meta_path = target / "meta.yaml"
    meta_text = meta_path.read_text(encoding="utf-8")
    source_path = args.source or f"assets/{name}/SKILL.md"
    description = args.description or f"{name} {args.kind}"
    meta_text = (
        meta_text.replace("__NAME__", name)
        .replace("__KIND__", args.kind)
        .replace("__DESCRIPTION__", description.replace('"', '\\"'))
        .replace("__SOURCE_PATH__", source_path.replace('"', '\\"'))
    )
    meta_path.write_text(meta_text, encoding="utf-8")

    skill_placeholder = target / "SKILL.md"
    if not skill_placeholder.exists():
        skill_placeholder.write_text(
            f"# {name}\n\n{description}\n", encoding="utf-8"
        )

    print(f"Initialized asset '{name}' ({args.kind}) at {target}")
    return 0


def cmd_capture(args: argparse.Namespace) -> int:
    asset_dir = ASSETS_DIR / args.name
    if not asset_dir.is_dir():
        print(f"Error: asset '{args.name}' not found under {ASSETS_DIR}", file=sys.stderr)
        return 1

    eval_path = asset_dir / "evals" / f"{args.split}.yaml"
    eval_path.parent.mkdir(parents=True, exist_ok=True)
    existing = parse_eval_cases_yaml(eval_path)
    case_id = _next_case_id(args.split, existing)
    reason = args.reason or f"Captured via CLI on {dt.date.today().isoformat()}"
    rubric = args.rubric or "Matches expected behavior accurately and concisely"

    entry_lines = [
        "",
        f"- id: {case_id}",
        f"  input: {_yaml_quote(args.input)}",
        f"  expected: {_yaml_quote(args.expected)}",
        f"  rubric: {_yaml_quote(rubric)}",
        f"  captured_reason: {_yaml_quote(reason)}",
        "",
    ]
    with eval_path.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(entry_lines))

    print(f"Captured {case_id} into {eval_path}")
    return 0


def _resolve_champion_path(asset_dir: Path, meta: dict[str, Any]) -> Path | None:
    """Resolve the live champion file from source_path (supports ~) or fallback to entry_file."""
    src = str(meta.get("source_path", "")).strip()
    if src:
        candidate = Path(src).expanduser()
        if not candidate.is_absolute():
            candidate = ROOT_DIR / candidate
        if candidate.is_file():
            return candidate.resolve()

    entry_file = str(meta.get("entry_file", "SKILL.md")).strip()
    fallback = asset_dir / entry_file
    if fallback.is_file():
        return fallback.resolve()
    return None


def cmd_arena(args: argparse.Namespace) -> int:
    asset_dir = ASSETS_DIR / args.name
    if not asset_dir.is_dir():
        print(f"Error: asset '{args.name}' not found under {ASSETS_DIR}", file=sys.stderr)
        return 1

    meta_path = asset_dir / "meta.yaml"
    if not meta_path.exists():
        print(f"Error: missing {meta_path}", file=sys.stderr)
        return 1
    meta = parse_simple_mapping_yaml(meta_path)
    cfg = parse_simple_mapping_yaml(CONFIG_PATH)

    eval_path = asset_dir / "evals" / f"{args.split}.yaml"
    cases = parse_eval_cases_yaml(eval_path)
    if not cases:
        print(f"Error: no eval cases found in {eval_path}", file=sys.stderr)
        return 1

    champion_path = _resolve_champion_path(asset_dir, meta)
    if champion_path is None:
        print(
            f"Error: champion file not found (source_path={meta.get('source_path', '')}, entry_file={meta.get('entry_file', 'SKILL.md')})",
            file=sys.stderr,
        )
        return 1

    provider = args.provider or str(cfg.get("default_provider", "openai:gpt-4.1"))
    bare_model = str(cfg.get("bare_model", provider))
    champion_text = champion_path.read_text(encoding="utf-8")

    prompts: list[dict[str, str]] = [
        {
            "id": "champion",
            "label": f"Champion ({champion_path.name})",
            "raw": f"{champion_text}\n\n---\nUser request:\n{{{{input}}}}",
        },
        {
            "id": "bare",
            "label": f"Bare ({bare_model})",
            "raw": "{{input}}",
        },
    ]
    candidates: list[tuple[str, str, str]] = [
        ("champion", str(champion_path), "Current implementation"),
        ("bare", "<none>", f"Sleep-test baseline ({bare_model})"),
    ]
    candidates_dir = asset_dir / "candidates"
    if candidates_dir.is_dir():
        for cand_file in sorted(candidates_dir.glob("challenger_*.md")):
            cand_text = cand_file.read_text(encoding="utf-8")
            prompts.append(
                {
                    "id": cand_file.stem,
                    "label": f"Challenger ({cand_file.stem})",
                    "raw": f"{cand_text}\n\n---\nUser request:\n{{{{input}}}}",
                }
            )
            candidates.append((cand_file.stem, str(cand_file), "Evolved candidate"))

    tests: list[dict[str, Any]] = []
    for case in cases:
        tests.append(
            {
                "description": case.get("id", "case"),
                "vars": {"input": case.get("input", "")},
                "assert": [
                    {
                        "type": "llm-rubric",
                        "value": (
                            f"Expected: {case.get('expected', '')}\n"
                            f"Rubric: {case.get('rubric', '')}"
                        ),
                    }
                ],
            }
        )

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    generated_cfg_path = REPORTS_DIR / f"{args.name}-{args.split}.promptfoo.json"
    result_path = REPORTS_DIR / f"{args.name}-{args.split}-result.json"
    promptfoo_config = {
        "description": f"skill-walker arena: {args.name} ({args.split})",
        "providers": [provider],
        "prompts": prompts,
        "tests": tests,
        "outputPath": str(result_path),
    }
    generated_cfg_path.write_text(
        json.dumps(promptfoo_config, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    cmd = ["npx", "--yes", "promptfoo@latest", "eval", "-c", str(generated_cfg_path)]

    print(f"Arena: {args.name} (kind={meta.get('kind', 'unknown')}, split={args.split})")
    print(f"Eval file : {eval_path} ({len(cases)} case(s))")
    print(f"Provider  : {provider}")
    print(f"Config    : {generated_cfg_path}")
    print("Candidates:")
    rows = [[cid, desc, path] for cid, path, desc in candidates]
    _print_table(["CANDIDATE", "ROLE", "PATH"], rows)
    print(f"\nCommand: {' '.join(cmd)}")

    if args.dry_run:
        print("\n[dry-run] Promptfoo config generated. Promptfoo was not executed.")
        return 0

    proc = subprocess.run(cmd, cwd=ROOT_DIR, check=False)
    return proc.returncode


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="walker",
        description="skill-walker CLI — don't sleep. use skill-walker.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="List all registered assets")
    p_list.set_defaults(func=cmd_list)

    p_status = sub.add_parser("status", help="Show workspace and radar summary")
    p_status.set_defaults(func=cmd_status)

    p_init = sub.add_parser("init", help="Register a new asset from template")
    p_init.add_argument("name", help="Asset identifier (lowercase, digits, -, _)")
    p_init.add_argument("--kind", choices=VALID_KINDS, required=True)
    p_init.add_argument("--source", default="", help="Original file path or URL")
    p_init.add_argument("--description", default="", help="Short asset description")
    p_init.set_defaults(func=cmd_init)

    p_cap = sub.add_parser("capture", help="Append a new eval case to an asset")
    p_cap.add_argument("name", help="Registered asset name")
    p_cap.add_argument("--input", required=True, help="Task input")
    p_cap.add_argument("--expected", required=True, help="Expected outcome")
    p_cap.add_argument("--split", choices=VALID_SPLITS, default="dev")
    p_cap.add_argument("--rubric", default="", help="Optional grading rubric")
    p_cap.add_argument("--reason", default="", help="Why this case was captured")
    p_cap.set_defaults(func=cmd_capture)

    p_arena = sub.add_parser("arena", help="Run or preview a multi-way Arena eval")
    p_arena.add_argument("name", help="Registered asset name")
    p_arena.add_argument("--split", choices=VALID_SPLITS, default="holdout")
    p_arena.add_argument("--provider", default="", help="Override default_provider from walker.yaml")
    p_arena.add_argument("--dry-run", action="store_true", help="Generate config without executing")
    p_arena.set_defaults(func=cmd_arena)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
