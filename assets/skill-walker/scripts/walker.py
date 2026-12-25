#!/usr/bin/env python3
"""skill-walker CLI — zero-dependency standard-library runner."""

from __future__ import annotations

import argparse
import datetime as dt
import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)
from dashboard import build_dashboard_html

SKILL_DIR = Path(__file__).resolve().parent.parent
BUNDLED_TEMPLATES_DIR = SKILL_DIR / "templates"
_REPO_CANDIDATE = SKILL_DIR.parent.parent
_IN_REPO = (
    (_REPO_CANDIDATE / "assets" / "skill-walker").is_dir()
    and (_REPO_CANDIDATE / "walker.example.yaml").is_file()
)
ROOT_DIR = _REPO_CANDIDATE if _IN_REPO else SKILL_DIR
HOME_DIR = ROOT_DIR
ASSETS_DIR = HOME_DIR / "assets"
TEMPLATE_DIR = (
    BUNDLED_TEMPLATES_DIR / "asset"
    if (BUNDLED_TEMPLATES_DIR / "asset").is_dir()
    else ROOT_DIR / "assets" / "_template"
)
RADAR_DIR = HOME_DIR / "radar"
RADAR_QUERIES_PATH = RADAR_DIR / "queries.yaml"
RADAR_INBOX_PATH = RADAR_DIR / "inbox.md"
RADAR_STATE_PATH = RADAR_DIR / "state.json"
RADAR_PATTERNS_DIR = RADAR_DIR / "patterns"
REPORTS_DIR = HOME_DIR / "reports"
BACKUPS_DIR = HOME_DIR / "backups"
CONFIG_PATH = HOME_DIR / "walker.yaml"
PRICING_PATH = (
    BUNDLED_TEMPLATES_DIR / "pricing.yaml"
    if (BUNDLED_TEMPLATES_DIR / "pricing.yaml").is_file()
    else ROOT_DIR / "pricing.example.yaml"
)
WALK_STATE_PATH = HOME_DIR / "state.json"


def resolve_home_dir(cli_home: str = "") -> Path:
    if cli_home.strip():
        return Path(cli_home).expanduser().resolve()
    env_home = os.environ.get("SKILL_WALKER_HOME", "").strip()
    if env_home:
        return Path(env_home).expanduser().resolve()
    default_personal = Path.home() / ".skill-walker"
    if default_personal.is_dir():
        return default_personal.resolve()
    if _IN_REPO:
        return _REPO_CANDIDATE.resolve()
    return default_personal.resolve()


def _configure_home(home_dir: Path) -> None:
    global HOME_DIR, ASSETS_DIR, TEMPLATE_DIR, RADAR_DIR
    global RADAR_QUERIES_PATH, RADAR_INBOX_PATH
    global RADAR_STATE_PATH, RADAR_PATTERNS_DIR, REPORTS_DIR, BACKUPS_DIR
    global CONFIG_PATH, PRICING_PATH, WALK_STATE_PATH

    HOME_DIR = home_dir
    ASSETS_DIR = HOME_DIR / "assets"
    if (HOME_DIR / "assets" / "_template").is_dir():
        TEMPLATE_DIR = HOME_DIR / "assets" / "_template"
    elif (BUNDLED_TEMPLATES_DIR / "asset").is_dir():
        TEMPLATE_DIR = BUNDLED_TEMPLATES_DIR / "asset"
    else:
        TEMPLATE_DIR = ROOT_DIR / "assets" / "_template"

    RADAR_DIR = HOME_DIR / "radar"
    if (RADAR_DIR / "queries.yaml").is_file():
        RADAR_QUERIES_PATH = RADAR_DIR / "queries.yaml"
    elif (BUNDLED_TEMPLATES_DIR / "queries.yaml").is_file():
        RADAR_QUERIES_PATH = BUNDLED_TEMPLATES_DIR / "queries.yaml"
    else:
        RADAR_QUERIES_PATH = ROOT_DIR / "radar" / "queries.example.yaml"

    RADAR_INBOX_PATH = RADAR_DIR / "inbox.md"
    RADAR_STATE_PATH = RADAR_DIR / "state.json"
    RADAR_PATTERNS_DIR = RADAR_DIR / "patterns"
    REPORTS_DIR = HOME_DIR / "reports"
    BACKUPS_DIR = HOME_DIR / "backups"

    if (HOME_DIR / "walker.yaml").is_file():
        CONFIG_PATH = HOME_DIR / "walker.yaml"
    elif (BUNDLED_TEMPLATES_DIR / "walker.yaml").is_file():
        CONFIG_PATH = BUNDLED_TEMPLATES_DIR / "walker.yaml"
    else:
        CONFIG_PATH = ROOT_DIR / "walker.example.yaml"

    if (HOME_DIR / "pricing.yaml").is_file():
        PRICING_PATH = HOME_DIR / "pricing.yaml"
    elif (BUNDLED_TEMPLATES_DIR / "pricing.yaml").is_file():
        PRICING_PATH = BUNDLED_TEMPLATES_DIR / "pricing.yaml"
    else:
        PRICING_PATH = ROOT_DIR / "pricing.example.yaml"

    WALK_STATE_PATH = HOME_DIR / "state.json"

VALID_KINDS = ("skill", "harness", "rule", "agent")
VALID_SPLITS = ("dev", "holdout")
VALID_ENGINES = ("cli", "promptfoo")
VALID_CLIS = ("claude", "codex", "antigravity")


def _strip_quotes(value: str) -> str:
    value = value.strip()
    if value.startswith('"'):
        end = value.find('"', 1)
        while end != -1 and value[end - 1] == "\\":
            end = value.find('"', end + 1)
        if end != -1:
            return value[1:end].replace('\\"', '"').replace("\\\\", "\\")
    if value.startswith("'"):
        end = value.find("'", 1)
        if end != -1:
            return value[1:end]
    return value.split(" #", 1)[0].strip()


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
    print(f"  engine   : {ROOT_DIR}")
    print(f"  home     : {HOME_DIR}")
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


def _to_int(val: Any) -> int:
    try:
        return max(0, int(val))
    except (TypeError, ValueError):
        return 0


def _to_float(val: Any) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return 0.0


def _estimate_usage_from_chars(prompt: str, output: str) -> dict[str, Any]:
    return {
        "input_tokens": max(1, round(len(prompt) / 3.5)),
        "cached_tokens": 0,
        "output_tokens": max(1, round(len(output) / 3.5)),
        "cost_usd": 0.0,
        "estimated": True,
        "model": "",
    }


def _compute_cost_usd(
    usage: dict[str, Any],
    model_name: str,
    pricing: dict[str, Any],
) -> float:
    direct_cost = _to_float(usage.get("cost_usd", 0.0))
    if direct_cost > 0:
        return direct_cost

    target = (model_name or str(usage.get("model", ""))).strip().lower()
    entry: dict[str, Any] | None = None
    if target:
        for key, val in pricing.items():
            if not isinstance(val, dict):
                continue
            k = key.lower()
            if k == target:
                entry = val
                break
        if entry is None:
            for key, val in pricing.items():
                if not isinstance(val, dict) or key == "default":
                    continue
                k = key.lower()
                if k in target or target in k:
                    entry = val
                    break
    if entry is None:
        raw_def = pricing.get("default")
        entry = raw_def if isinstance(raw_def, dict) else {}

    in_rate = _to_float(entry.get("input_per_1m", 2.0))
    cached_rate = _to_float(entry.get("cached_input_per_1m", 0.5))
    out_rate = _to_float(entry.get("output_per_1m", 8.0))
    return (
        _to_int(usage.get("input_tokens", 0)) * in_rate
        + _to_int(usage.get("cached_tokens", 0)) * cached_rate
        + _to_int(usage.get("output_tokens", 0)) * out_rate
    ) / 1_000_000.0


def _extract_usage_dict(obj: dict[str, Any], prompt: str, output: str) -> dict[str, Any]:
    usage_obj = obj.get("usage") or obj.get("tokenUsage") or obj.get("token_usage")
    model_name = str(obj.get("model", "") or obj.get("model_name", ""))
    direct_cost = _to_float(obj.get("total_cost_usd") or obj.get("cost_usd") or obj.get("cost") or 0.0)
    if isinstance(usage_obj, dict):
        in_tok = _to_int(usage_obj.get("input_tokens") or usage_obj.get("prompt_tokens") or usage_obj.get("inputTokens"))
        cached_tok = _to_int(
            usage_obj.get("cached_input_tokens")
            or usage_obj.get("cache_read_input_tokens")
            or usage_obj.get("cached_tokens")
            or usage_obj.get("cachedInputTokens")
        )
        out_tok = _to_int(usage_obj.get("output_tokens") or usage_obj.get("completion_tokens") or usage_obj.get("outputTokens"))
        if in_tok > 0 or out_tok > 0:
            return {
                "input_tokens": in_tok,
                "cached_tokens": cached_tok,
                "output_tokens": out_tok,
                "cost_usd": direct_cost,
                "estimated": False,
                "model": model_name,
            }
    est = _estimate_usage_from_chars(prompt, output)
    if direct_cost > 0:
        est["cost_usd"] = direct_cost
    if model_name:
        est["model"] = model_name
    return est


def _symlink_if_exists(src: Path, dst: Path) -> None:
    if src.exists() and not dst.exists() and not dst.is_symlink():
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.symlink_to(src)


def _build_isolated_env(real_home: Path, tmp_home: Path) -> dict[str, str]:
    """Create a temporary HOME with empty skill dirs while preserving CLI auth."""
    (tmp_home / ".agents" / "skills").mkdir(parents=True, exist_ok=True)
    (tmp_home / ".claude" / "skills").mkdir(parents=True, exist_ok=True)
    (tmp_home / ".codex").mkdir(parents=True, exist_ok=True)
    (tmp_home / ".gemini").mkdir(parents=True, exist_ok=True)

    _symlink_if_exists(real_home / "Library", tmp_home / "Library")
    _symlink_if_exists(real_home / ".config", tmp_home / ".config")

    # Codex: link auth files only (no config.toml, skills/, or AGENTS.md)
    for fname in ("auth.json", "credentials.json"):
        _symlink_if_exists(real_home / ".codex" / fname, tmp_home / ".codex" / fname)

    # Antigravity / Gemini: link auth & app state (no skills or plugins)
    for item in ("antigravity", "oauth_creds.json", "google_accounts.json", "settings.json"):
        _symlink_if_exists(real_home / ".gemini" / item, tmp_home / ".gemini" / item)

    # Claude: link credentials only (no skills/ or CLAUDE.md)
    for fname in (".credentials.json", "credentials.json"):
        _symlink_if_exists(real_home / ".claude" / fname, tmp_home / ".claude" / fname)

    env = dict(os.environ)
    env["HOME"] = str(tmp_home)
    env["CODEX_HOME"] = str(tmp_home / ".codex")
    return env


def _run_cli_prompt(
    cli_name: str,
    prompt: str,
    timeout: int = 120,
    isolated: bool = False,
    model: str = "",
) -> tuple[str, float, dict[str, Any]]:
    """Run a single headless prompt via a local authenticated AI CLI and capture token usage."""
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as tmp_cwd, tempfile.TemporaryDirectory() as tmp_home:
        run_cwd = tmp_cwd if isolated else None
        run_env = _build_isolated_env(Path.home(), Path(tmp_home)) if isolated else None

        if cli_name == "claude":
            cmd = ["claude", "-p", "--output-format", "json"]
            if model:
                cmd.extend(["--model", model])
            proc = subprocess.run(
                cmd,
                input=prompt,
                text=True,
                capture_output=True,
                cwd=run_cwd,
                env=run_env,
                timeout=timeout,
                check=False,
            )
            elapsed = time.monotonic() - start
            if proc.returncode != 0:
                err = (proc.stderr or proc.stdout).strip()
                raise RuntimeError(f"claude failed (exit {proc.returncode}): {err}")
            raw_out = proc.stdout.strip()
            parsed = _extract_json_object(raw_out)
            if parsed is not None:
                text = str(parsed.get("result") or parsed.get("text") or raw_out).strip()
                usage = _extract_usage_dict(parsed, prompt, text)
                return text, elapsed, usage
            return raw_out, elapsed, _estimate_usage_from_chars(prompt, raw_out)

        if cli_name == "codex":
            with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as tmp:
                out_path = Path(tmp.name)
            try:
                cmd = [
                    "codex",
                    "exec",
                    "--skip-git-repo-check",
                    "--ephemeral",
                    "--sandbox",
                    "read-only",
                    "--json",
                ]
                if model:
                    cmd.extend(["-m", model])
                if isolated:
                    cmd.extend(["--ignore-user-config", "--ignore-rules"])
                cmd.extend(["-o", str(out_path), "-"])
                proc = subprocess.run(
                    cmd,
                    input=prompt,
                    text=True,
                    capture_output=True,
                    cwd=run_cwd,
                    env=run_env,
                    timeout=timeout,
                    check=False,
                )
                elapsed = time.monotonic() - start
                if proc.returncode != 0:
                    err = (proc.stderr or proc.stdout).strip()
                    raise RuntimeError(f"codex failed (exit {proc.returncode}): {err}")
                text = out_path.read_text(encoding="utf-8").strip() if out_path.exists() else ""
                if not text:
                    text = proc.stdout.strip()
                usage = _estimate_usage_from_chars(prompt, text)
                detected_model = model
                for line in proc.stdout.splitlines():
                    line = line.strip()
                    if not line.startswith("{"):
                        continue
                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if not isinstance(event, dict):
                        continue
                    if not detected_model and isinstance(event.get("model"), str):
                        detected_model = event["model"]
                    ev_usage = event.get("usage")
                    if isinstance(ev_usage, dict):
                        in_tok = _to_int(ev_usage.get("input_tokens"))
                        cached_tok = _to_int(ev_usage.get("cached_input_tokens"))
                        out_tok = _to_int(ev_usage.get("output_tokens"))
                        if in_tok > 0 or out_tok > 0:
                            usage = {
                                "input_tokens": in_tok,
                                "cached_tokens": cached_tok,
                                "output_tokens": out_tok,
                                "cost_usd": 0.0,
                                "estimated": False,
                                "model": detected_model,
                            }
                if detected_model and not usage.get("model"):
                    usage["model"] = detected_model
                return text, elapsed, usage
            finally:
                if out_path.exists():
                    out_path.unlink()

        if cli_name == "antigravity":
            cmd = [
                "agy",
                "--disable-slash-commands",
                "--output-format",
                "json",
            ]
            if model:
                cmd.extend(["--model", model])
            cmd.append(f"-p={prompt}")
            proc = subprocess.run(
                cmd,
                text=True,
                capture_output=True,
                cwd=run_cwd,
                env=run_env,
                timeout=timeout,
                check=False,
            )
            elapsed = time.monotonic() - start
            if proc.returncode != 0:
                err = (proc.stderr or proc.stdout).strip()
                raise RuntimeError(f"antigravity (agy) failed (exit {proc.returncode}): {err}")
            raw_out = proc.stdout.strip()
            parsed = _extract_json_object(raw_out)
            if parsed is not None:
                text = str(
                    parsed.get("result")
                    or parsed.get("response")
                    or parsed.get("text")
                    or parsed.get("output")
                    or parsed.get("content")
                    or raw_out
                ).strip()
                usage = _extract_usage_dict(parsed, prompt, text)
                return text, elapsed, usage
            return raw_out, elapsed, _estimate_usage_from_chars(prompt, raw_out)

    raise ValueError(f"Unsupported CLI backend: {cli_name}")


def _extract_json_object(text: str) -> dict[str, Any] | None:
    text = text.strip()
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if match:
        try:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            return None
    return None


def _grade_output(
    cli_name: str,
    case: dict[str, str],
    output: str,
    model: str = "",
) -> dict[str, Any]:
    """Grade a candidate output against an eval case using the configured local CLI."""
    judge_prompt = (
        "You are a strict evaluation judge. Grade the ACTUAL_OUTPUT against EXPECTED and RUBRIC.\n"
        "Respond with ONLY a single JSON object (no markdown fences, no extra prose):\n"
        '{"score": <integer 0-100>, "pass": <true or false>, "reason": "<one-line Korean reason>"}\n\n'
        f"INPUT:\n{case.get('input', '')}\n\n"
        f"EXPECTED:\n{case.get('expected', '')}\n\n"
        f"RUBRIC:\n{case.get('rubric', '')}\n\n"
        f"ACTUAL_OUTPUT:\n{output}\n"
    )
    raw, _, _ = _run_cli_prompt(cli_name, judge_prompt, timeout=120, model=model)
    parsed = _extract_json_object(raw)
    if parsed is None:
        return {"score": 0, "pass": False, "reason": f"채점 JSON 파싱 실패: {raw[:80]}"}
    score_val = parsed.get("score", 0)
    try:
        score = max(0, min(100, int(score_val)))
    except (TypeError, ValueError):
        score = 0
    passed = bool(parsed.get("pass", score >= 70))
    reason = str(parsed.get("reason", "")).strip() or "사유 없음"
    return {"score": score, "pass": passed, "reason": reason}


def _read_inbox_lines() -> list[str]:
    if not RADAR_INBOX_PATH.is_file():
        return []
    lines: list[str] = []
    for raw in RADAR_INBOX_PATH.read_text(encoding="utf-8").splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        lines.append(stripped)
    return lines


def _latest_radar_pattern() -> tuple[Path | None, str]:
    if not RADAR_PATTERNS_DIR.exists():
        return None, ""
    files = sorted(
        RADAR_PATTERNS_DIR.glob("*.md"),
        key=lambda p: (
            1 if re.match(r"^\d{4}-\d{2}-\d{2}\.md$", p.name) else 0,
            p.name,
            p.stat().st_mtime,
        ),
    )
    if not files:
        return None, ""
    latest = files[-1]
    return latest, latest.read_text(encoding="utf-8")


def _format_cost(cost_usd: float, estimated: bool) -> str:
    prefix = "~$" if estimated else "$"
    return f"{prefix}{cost_usd:.4f}"


def _render_cli_report(
    asset_name: str,
    split: str,
    cli_name: str,
    summaries: list[dict[str, Any]],
    details: list[dict[str, Any]],
    verdict: str,
    promotion: str = "",
    model: str = "",
) -> str:
    lines = [
        f"# skill-walker Arena Report: `{asset_name}` ({split})",
        "",
        f"- Engine: `cli` (`{cli_name}`)",
        f"- Model: `{model or 'default'}`",
        f"- Date: {dt.datetime.now().isoformat(timespec='seconds')}",
        f"- Sleep-Test Verdict: **{verdict}**",
    ]
    if promotion:
        lines.append(f"- Promotion: **{promotion}**")
    lines.extend(
        [
            "",
            "## Summary",
            "",
            "| Candidate | Rule Chars | Avg Score | Pass Rate | Avg Latency (s) | Avg Tokens | Est Cost | Avg Chars |",
            "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for s in summaries:
        cost_str = _format_cost(
            float(s.get("total_cost_usd", 0.0)), bool(s.get("cost_estimated", False))
        )
        lines.append(
            f"| `{s['id']}` | {s['prompt_chars']} | {s['avg_score']:.1f} | {s['passed']}/{s['total']} ({s['pass_rate']:.0f}%) | {s['avg_latency']:.1f}s | {s.get('avg_tokens', 0):.0f} | {cost_str} | {s['avg_chars']:.0f} |"
        )
    lines.extend(["", "## Per-Case Results", ""])
    for d in details:
        mark = "PASS" if d["pass"] else "FAIL"
        lines.append(
            f"### `{d['candidate']}` × `{d['case_id']}` — **{d['score']}점 ({mark})**"
        )
        lines.append(f"- Reason: {d['reason']}")
        lines.append(f"- Latency: {d['latency']:.1f}s / Length: {d['chars']} chars")
        lines.append("")
        lines.append("```text")
        lines.append(d["output"])
        lines.append("```")
        lines.append("")
    return "\n".join(lines)


DEFAULT_JOBS = 4


def _resolve_jobs(args: argparse.Namespace) -> int:
    raw = getattr(args, "jobs", 0) or os.environ.get("SKILL_WALKER_JOBS", "") or DEFAULT_JOBS
    try:
        return max(1, int(raw))
    except (TypeError, ValueError):
        return DEFAULT_JOBS


def _eval_one(
    cli_name: str, model: str, cid: str, prefix: str, case: dict[str, str], pricing: dict[str, Any]
) -> dict[str, Any]:
    """Generate + judge a single (candidate × case) pair. Thread-safe (per-call temp dirs)."""
    case_id = case.get("id", "case")
    user_input = case.get("input", "")
    full_prompt = f"{prefix}\n\n---\nUser request:\n{user_input}" if prefix else user_input
    output, latency, usage = _run_cli_prompt(
        cli_name, full_prompt, timeout=120, isolated=(cid == "bare"), model=model
    )
    case_cost = _compute_cost_usd(usage, model, pricing)
    case_tokens = _to_int(usage.get("input_tokens")) + _to_int(usage.get("output_tokens"))
    grade = _grade_output(cli_name, case, output, model=model)
    return {
        "candidate": cid,
        "case_id": case_id,
        "input": user_input,
        "expected": case.get("expected", ""),
        "rubric": case.get("rubric", ""),
        "output": output,
        "latency": latency,
        "chars": len(output),
        "usage": usage,
        "tokens": case_tokens,
        "cost_usd": case_cost,
        "score": grade["score"],
        "pass": grade["pass"],
        "reason": grade["reason"],
    }


def _run_eval_jobs(
    jobs: list[tuple[str, str, str, str, dict[str, str]]],
    pricing: dict[str, Any],
    max_workers: int,
) -> list[dict[str, Any]]:
    """Run (cli, model, cid, prefix, case) jobs in parallel; results keep input order."""
    results: list[dict[str, Any] | None] = [None] * len(jobs)
    total = len(jobs)
    workers = max(1, min(max_workers, total))
    print(f"  Dispatching {total} job(s) with {workers} parallel worker(s)...", flush=True)
    wall_start = time.monotonic()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(_eval_one, cli, model, cid, prefix, case, pricing): i
            for i, (cli, model, cid, prefix, case) in enumerate(jobs)
        }
        done = 0
        for fut in as_completed(futures):
            i = futures[fut]
            cli, model, cid, _prefix, case = jobs[i]
            label = f"{cli}:{model or 'default'} × {cid} × {case.get('id', 'case')}"
            try:
                r = fut.result()
            except Exception as exc:  # noqa: BLE001 - record failure, keep other jobs alive
                r = {
                    "candidate": cid,
                    "case_id": case.get("id", "case"),
                    "input": case.get("input", ""),
                    "expected": case.get("expected", ""),
                    "rubric": case.get("rubric", ""),
                    "output": "",
                    "latency": 0.0,
                    "chars": 0,
                    "usage": {"estimated": True},
                    "tokens": 0,
                    "cost_usd": 0.0,
                    "score": 0,
                    "pass": False,
                    "reason": f"ERROR: {exc}",
                    "error": True,
                }
            results[i] = r
            done += 1
            cost_label = _format_cost(r["cost_usd"], bool(r["usage"].get("estimated", False)))
            print(
                f"  [{done}/{total}] {label} -> {r['score']} ({'PASS' if r['pass'] else 'FAIL'}) "
                f"[{r['latency']:.1f}s, {r['tokens']} tok, {cost_label}] {r['reason']}",
                flush=True,
            )
    print(f"  Wall time: {time.monotonic() - wall_start:.1f}s", flush=True)
    failed = [r for r in results if r and r.get("error")]
    if failed and len(failed) == total:
        raise RuntimeError(f"All {total} job(s) failed. First error: {failed[0]['reason']}")
    return [r for r in results if r is not None]


def _summarize(results: list[dict[str, Any]], prefix: str) -> dict[str, Any]:
    total = len(results) or 1
    return {
        "prompt_chars": len(prefix),
        "avg_score": sum(r["score"] for r in results) / total,
        "passed": sum(1 for r in results if r["pass"]),
        "total": len(results),
        "pass_rate": (sum(1 for r in results if r["pass"]) / total) * 100.0,
        "avg_latency": sum(r["latency"] for r in results) / total,
        "avg_tokens": sum(r["tokens"] for r in results) / total,
        "total_cost_usd": sum(r["cost_usd"] for r in results),
        "cost_estimated": any(bool(r["usage"].get("estimated", False)) for r in results),
        "avg_chars": sum(r["chars"] for r in results) / total,
        "errors": sum(1 for r in results if r.get("error")),
    }


def _run_arena_cli(
    args: argparse.Namespace,
    meta: dict[str, Any],
    cli_name: str,
    model: str,
    eval_path: Path,
    cases: list[dict[str, str]],
    candidate_specs: list[tuple[str, str, str, str]],
) -> int:
    print(
        f"Arena: {args.name} (kind={meta.get('kind', 'unknown')}, split={args.split}, engine=cli, cli={cli_name}, model={model or 'default'})"
    )
    print(f"Eval file : {eval_path} ({len(cases)} case(s))")
    print("Candidates:")
    _print_table(
        ["CANDIDATE", "ROLE", "PATH"],
        [[cid, desc, path] for cid, path, desc, _ in candidate_specs],
    )

    if args.dry_run:
        print(
            f"\n[dry-run] Would execute {len(candidate_specs) * len(cases)} generation(s) + {len(candidate_specs) * len(cases)} judge call(s) via '{cli_name}' (model={model or 'default'})."
        )
        return 0

    pricing = parse_simple_mapping_yaml(PRICING_PATH)
    jobs = [
        (cli_name, model, cid, prefix, case)
        for cid, _path, _desc, prefix in candidate_specs
        for case in cases
    ]
    results = _run_eval_jobs(jobs, pricing, _resolve_jobs(args))
    details: list[dict[str, Any]] = []
    summaries: list[dict[str, Any]] = []
    for cid, _path, _desc, prefix in candidate_specs:
        cand_results = [r for r in results if r["candidate"] == cid]
        details.extend({k: v for k, v in r.items() if k != "tokens"} for r in cand_results)
        summaries.append({"id": cid, **_summarize(cand_results, prefix)})

    by_id = {s["id"]: s for s in summaries}
    champ_score = by_id["champion"]["avg_score"]
    bare_score = by_id["bare"]["avg_score"]
    delta = champ_score - bare_score
    if bare_score >= champ_score - 5:
        verdict = f"SLEEP-TEST WARNING (Bare {bare_score:.1f} vs Champion {champ_score:.1f}, Δ={delta:+.1f}) — 스킬이 과잉 설계/노후화됐을 수 있음"
    else:
        verdict = f"CHAMPION EFFECTIVE (Champion {champ_score:.1f} vs Bare {bare_score:.1f}, Δ={delta:+.1f})"

    promotion = ""
    challengers = [s for s in summaries if s["id"].startswith("challenger_")]
    if challengers:
        champ_prompt_chars = by_id["champion"]["prompt_chars"]
        champ_latency = by_id["champion"]["avg_latency"]
        best = max(challengers, key=lambda s: (s["avg_score"], -s["prompt_chars"], -s["avg_chars"]))
        if champ_prompt_chars > 0:
            size_reduction_pct = (1.0 - best["prompt_chars"] / champ_prompt_chars) * 100.0
            size_note = f"rule {best['prompt_chars']} vs {champ_prompt_chars} chars, {-size_reduction_pct:+.0f}%"
        else:
            size_note = f"rule {best['prompt_chars']} vs {champ_prompt_chars} chars"
        if champ_latency > 0:
            latency_pct = ((best["avg_latency"] - champ_latency) / champ_latency) * 100.0
            latency_note = f"latency {best['avg_latency']:.1f}s vs {champ_latency:.1f}s, {latency_pct:+.0f}%"
        else:
            latency_note = f"latency {best['avg_latency']:.1f}s vs {champ_latency:.1f}s"

        qualified = best["avg_score"] > champ_score or (
            best["avg_score"] >= champ_score - 2
            and champ_prompt_chars > 0
            and best["prompt_chars"] < champ_prompt_chars * 0.70
        )
        if qualified and champ_latency > 0 and best["avg_latency"] > champ_latency * 1.35:
            promotion = (
                f"REVIEW {best['id']} (latency regression {latency_pct:+.0f}%: "
                f"score {best['avg_score']:.1f} vs {champ_score:.1f}, {size_note}, {latency_note})"
            )
        elif qualified:
            promotion = (
                f"PROMOTE {best['id']} (score {best['avg_score']:.1f} vs {champ_score:.1f}, {size_note}, {latency_note})"
            )
        else:
            promotion = (
                f"KEEP champion (best challenger {best['id']}: score {best['avg_score']:.1f} vs {champ_score:.1f}, {size_note}, {latency_note})"
            )

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    result_path = REPORTS_DIR / f"{args.name}-{args.split}-{cli_name}-result.json"
    report_path = REPORTS_DIR / f"{args.name}-{args.split}-{cli_name}-report.md"

    payload = {
        "asset": args.name,
        "split": args.split,
        "engine": "cli",
        "cli": cli_name,
        "model": model or "default",
        "verdict": verdict,
        "promotion": promotion,
        "summaries": summaries,
        "details": details,
    }
    result_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report_path.write_text(
        _render_cli_report(
            args.name,
            args.split,
            cli_name,
            summaries,
            details,
            verdict,
            promotion=promotion,
            model=model,
        ),
        encoding="utf-8",
    )

    print("\n=== Scorecard ===")
    _print_table(
        [
            "CANDIDATE",
            "RULE CHARS",
            "AVG SCORE",
            "PASS RATE",
            "AVG LATENCY",
            "AVG TOKENS",
            "EST COST",
            "AVG CHARS",
        ],
        [
            [
                s["id"],
                str(s["prompt_chars"]),
                f"{s['avg_score']:.1f}",
                f"{s['passed']}/{s['total']} ({s['pass_rate']:.0f}%)",
                f"{s['avg_latency']:.1f}s",
                f"{s.get('avg_tokens', 0):.0f}",
                _format_cost(
                    float(s.get("total_cost_usd", 0.0)), bool(s.get("cost_estimated", False))
                ),
                f"{s['avg_chars']:.0f}",
            ]
            for s in summaries
        ],
    )
    print(f"\nVerdict   : {verdict}")
    if promotion:
        print(f"Promotion : {promotion}")
    print(f"JSON      : {result_path}")
    print(f"Report    : {report_path}")
    return 0


def _parse_model_targets(models_arg: str, default_cli: str) -> list[tuple[str, str]]:
    """Parse comma-separated matrix targets (`model` or `cli:model`)."""
    targets: list[tuple[str, str]] = []
    for raw in models_arg.split(","):
        item = raw.strip()
        if not item:
            continue
        if ":" in item:
            cli_part, model_part = item.split(":", 1)
            cli_part = cli_part.strip().lower()
            model_part = model_part.strip()
            if cli_part in VALID_CLIS:
                targets.append((cli_part, "" if model_part in ("", "default") else model_part))
                continue
        targets.append((default_cli, "" if item == "default" else item))
    return targets


def _run_arena_matrix(
    args: argparse.Namespace,
    meta: dict[str, Any],
    targets: list[tuple[str, str]],
    eval_path: Path,
    cases: list[dict[str, str]],
    candidate_specs: list[tuple[str, str, str, str]],
) -> int:
    total_calls = len(targets) * len(candidate_specs) * len(cases)
    target_labels = [f"{c}:{m or 'default'}" for c, m in targets]
    print(
        f"Arena Matrix: {args.name} (kind={meta.get('kind', 'unknown')}, split={args.split}, targets={', '.join(target_labels)})"
    )
    print(f"Eval file : {eval_path} ({len(cases)} case(s))")
    _print_table(
        ["CANDIDATE", "ROLE", "PATH"],
        [[cid, desc, path] for cid, path, desc, _ in candidate_specs],
    )
    if args.dry_run:
        print(
            f"\n[dry-run] Would execute {total_calls} generation(s) + {total_calls} judge call(s) across {len(targets)} target(s)."
        )
        return 0

    pricing = parse_simple_mapping_yaml(PRICING_PATH)
    jobs = [
        (cli_name, model_name, cid, prefix, case)
        for cli_name, model_name in targets
        for cid, _path, _desc, prefix in candidate_specs
        for case in cases
    ]
    results = _run_eval_jobs(jobs, pricing, _resolve_jobs(args))
    rows: list[dict[str, Any]] = []
    details: list[dict[str, Any]] = []
    idx = 0
    for cli_name, model_name in targets:
        target_label = f"{cli_name}:{model_name or 'default'}"
        for cid, _path, _desc, prefix in candidate_specs:
            cand_results = results[idx : idx + len(cases)]
            idx += len(cases)
            for r in cand_results:
                details.append(
                    {
                        "target": target_label,
                        "cli": cli_name,
                        "model": model_name or "default",
                        **{k: v for k, v in r.items() if k not in ("tokens", "input", "expected", "rubric")},
                    }
                )
            summary = _summarize(cand_results, prefix)
            summary.pop("avg_chars", None)
            rows.append(
                {
                    "target": target_label,
                    "cli": cli_name,
                    "model": model_name or "default",
                    "id": cid,
                    **summary,
                }
            )

    best_quality = max(
        rows, key=lambda r: (r["avg_score"], -r["total_cost_usd"], -r["avg_latency"])
    )
    near_best = [r for r in rows if r["avg_score"] >= best_quality["avg_score"] - 3.0]
    best_value = min(near_best, key=lambda r: (r["total_cost_usd"], r["avg_latency"]))

    quality_line = (
        f"{best_quality['target']} / {best_quality['id']} "
        f"(score {best_quality['avg_score']:.1f}, {_format_cost(best_quality['total_cost_usd'], best_quality['cost_estimated'])}, {best_quality['avg_latency']:.1f}s)"
    )
    value_line = (
        f"{best_value['target']} / {best_value['id']} "
        f"(score {best_value['avg_score']:.1f}, {_format_cost(best_value['total_cost_usd'], best_value['cost_estimated'])}, {best_value['avg_latency']:.1f}s)"
    )

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    result_path = REPORTS_DIR / f"{args.name}-{args.split}-matrix-result.json"
    report_path = REPORTS_DIR / f"{args.name}-{args.split}-matrix-report.md"
    result_path.write_text(
        json.dumps(
            {
                "asset": args.name,
                "split": args.split,
                "engine": "cli-matrix",
                "targets": target_labels,
                "best_quality": quality_line,
                "best_value": value_line,
                "summaries": rows,
                "details": details,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    md_lines = [
        f"# skill-walker Matrix Report: `{args.name}` ({args.split})",
        "",
        f"- Date: {dt.datetime.now().isoformat(timespec='seconds')}",
        f"- Targets: {', '.join(f'`{t}`' for t in target_labels)}",
        f"- Best Quality: **{quality_line}**",
        f"- Best Value (Pareto, within 3pt): **{value_line}**",
        "",
        "| Target | Candidate | Rule Chars | Avg Score | Pass Rate | Avg Latency | Avg Tokens | Est Cost |",
        "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in rows:
        md_lines.append(
            f"| `{r['target']}` | `{r['id']}` | {r['prompt_chars']} | {r['avg_score']:.1f} | {r['passed']}/{r['total']} ({r['pass_rate']:.0f}%) | {r['avg_latency']:.1f}s | {r['avg_tokens']:.0f} | {_format_cost(r['total_cost_usd'], r['cost_estimated'])} |"
        )
    report_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print("\n=== Matrix Scorecard ===")
    _print_table(
        ["TARGET", "CANDIDATE", "RULE CHARS", "AVG SCORE", "PASS RATE", "AVG LATENCY", "AVG TOKENS", "EST COST"],
        [
            [
                r["target"],
                r["id"],
                str(r["prompt_chars"]),
                f"{r['avg_score']:.1f}",
                f"{r['passed']}/{r['total']} ({r['pass_rate']:.0f}%)",
                f"{r['avg_latency']:.1f}s",
                f"{r['avg_tokens']:.0f}",
                _format_cost(r["total_cost_usd"], r["cost_estimated"]),
            ]
            for r in rows
        ],
    )
    print(f"\nBest Quality : {quality_line}")
    print(f"Best Value   : {value_line}")
    print(f"JSON         : {result_path}")
    print(f"Report       : {report_path}")
    return 0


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

    engine = args.engine or str(cfg.get("default_engine", "cli"))
    cli_name = args.cli or str(cfg.get("default_cli", "claude"))
    model = getattr(args, "model", "") or str(cfg.get("default_model", "")).strip()
    provider = args.provider or str(cfg.get("default_provider", "openai:gpt-4.1"))
    bare_model = str(cfg.get("bare_model", provider))
    champion_text = champion_path.read_text(encoding="utf-8")

    candidate_specs: list[tuple[str, str, str, str]] = [
        ("champion", str(champion_path), "Current implementation", champion_text),
        ("bare", "<none>", f"Sleep-test baseline ({cli_name if engine == 'cli' else bare_model})", ""),
    ]
    candidates_dir = asset_dir / "candidates"
    if candidates_dir.is_dir():
        for cand_file in sorted(candidates_dir.glob("challenger_*.md")):
            cand_text = cand_file.read_text(encoding="utf-8")
            candidate_specs.append((cand_file.stem, str(cand_file), "Evolved candidate", cand_text))

    models_arg = getattr(args, "models", "").strip()
    if engine == "cli" and models_arg:
        targets = _parse_model_targets(models_arg, cli_name)
        if targets:
            return _run_arena_matrix(args, meta, targets, eval_path, cases, candidate_specs)

    if engine == "cli":
        return _run_arena_cli(args, meta, cli_name, model, eval_path, cases, candidate_specs)

    prompts: list[dict[str, str]] = []
    for cid, path, _desc, text in candidate_specs:
        if cid == "bare":
            prompts.append({"id": "bare", "label": f"Bare ({bare_model})", "raw": "{{input}}"})
        else:
            label = f"Champion ({Path(path).name})" if cid == "champion" else f"Challenger ({cid})"
            prompts.append(
                {
                    "id": cid,
                    "label": label,
                    "raw": f"{text}\n\n---\nUser request:\n{{{{input}}}}",
                }
            )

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

    print(f"Arena: {args.name} (kind={meta.get('kind', 'unknown')}, split={args.split}, engine=promptfoo)")
    print(f"Eval file : {eval_path} ({len(cases)} case(s))")
    print(f"Provider  : {provider}")
    print(f"Config    : {generated_cfg_path}")
    print("Candidates:")
    _print_table(
        ["CANDIDATE", "ROLE", "PATH"],
        [[cid, desc, path] for cid, path, desc, _ in candidate_specs],
    )
    print(f"\nCommand: {' '.join(cmd)}")

    if args.dry_run:
        print("\n[dry-run] Promptfoo config generated. Promptfoo was not executed.")
        return 0

    proc = subprocess.run(cmd, cwd=ROOT_DIR, check=False)
    return proc.returncode


def _load_json_state(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_json_state(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _file_sha256(path: Path | None) -> str:
    if path is None or not path.is_file():
        return ""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cmd_radar(args: argparse.Namespace) -> int:
    cfg = parse_simple_mapping_yaml(CONFIG_PATH)
    cli_name = args.cli or str(cfg.get("default_cli", "antigravity"))
    model = getattr(args, "model", "") or str(cfg.get("default_model", "")).strip()
    queries = parse_eval_cases_yaml(RADAR_QUERIES_PATH)
    inbox_lines = _read_inbox_lines()
    latest_path, latest_text = _latest_radar_pattern()
    target_path = RADAR_PATTERNS_DIR / f"{dt.date.today().isoformat()}.md"
    topic = getattr(args, "topic", "").strip()

    print(f"Radar (agent-native): home={HOME_DIR} -> {target_path} (cli={cli_name}, model={model or 'default'})")
    print(f"  base    : {latest_path.name if latest_path else 'none'}")
    if topic:
        print(f"  topic   : {topic}")
    print(f"  queries : {len(queries)} ({RADAR_QUERIES_PATH})")
    for q in queries:
        print(f"    - [{q.get('id', '-')}] {q.get('query', '')}")
    print(f"  inbox   : {len(inbox_lines)} note(s) ({RADAR_INBOX_PATH})")

    if args.dry_run:
        print("\n[dry-run] Agent research plan validated. No CLI call performed.")
        return 0

    inbox_block = "\n".join(f"- {line}" for line in inbox_lines) if inbox_lines else "(empty)"
    query_lines = [q.get("query", "") for q in queries if q.get("query")]
    if topic:
        query_lines.insert(0, topic)
    query_block = "\n".join(f"- {q}" for q in query_lines) if query_lines else "(none)"

    synth_prompt = (
        f"오늘은 {dt.date.today().isoformat()}이다. 너는 skill-walker의 에이전트 리서처(Radar)다.\n"
        "아래 기존 패턴 카드를 기준으로, 웹 검색을 활용해 **3개 축이 균형 있게 섞이도록** 조사해 패턴 카드를 갱신해라.\n"
        "조사 3축:\n"
        "1. `practitioner` (실전 인기 GitHub 레포·커뮤니티): Everything Claude Code(ECC) 같은 인기 하네스·스킬·훅·메모리·보안 스캐너 레포의 실무 패턴 (바로 코드·구조로 옮겨 쓸 수 있는 것 우선)\n"
        "2. `official` (공식 가이드·릴리즈): Anthropic, OpenAI, Google 공식 에이전트·스킬·모델 변경점\n"
        "3. `research` (평가·벤치마크·논문): 과적합·보상 해킹·스킬 비대화 방지 기법\n"
        "규칙:\n"
        "- arXiv 논문 위주로만 치우치지 말고 `practitioner` 축의 인기 GitHub 레포 패턴을 반드시 포함한다.\n"
        "- 기존 패턴 카드에 이미 있는 일반론은 길게 반복하지 말고, 새로 추가되거나 기존 카드를 대체(superseded)해야 할 인사이트 위주로 정리한다.\n"
        "- 확인되지 않은 수치·사실·날짜는 절대 지어내지 않고, 찾은 출처 URL을 함께 적는다.\n"
        "- 각 카드(P-01, P-02, ...)마다 `status: active | superseded`, `axis: practitioner | official | research`, `출처`, `적용 대상`, `핵심 원리`, `Track A·B 액션`을 간결하게 적는다.\n"
        "- 설명 문구 없이 바로 파일에 저장할 수 있는 한국어 마크다운 본문만 출력한다.\n\n"
        f"## 기존 패턴 카드 ({latest_path.name if latest_path else 'none'})\n{latest_text}\n\n"
        f"## 탐색 주제\n{query_block}\n\n"
        f"## 사용자 인박스 (radar/inbox.md)\n{inbox_block}\n"
    )
    print(f"  Researching & synthesizing via {cli_name}...", flush=True)
    synthesized, elapsed, _ = _run_cli_prompt(
        cli_name, synth_prompt, timeout=240, isolated=False, model=model
    )
    RADAR_PATTERNS_DIR.mkdir(parents=True, exist_ok=True)
    target_path.write_text(synthesized + "\n", encoding="utf-8")

    radar_state = _load_json_state(RADAR_STATE_PATH)
    radar_state["last_radar_at"] = dt.datetime.now().isoformat(timespec="seconds")
    radar_state["last_pattern_file"] = target_path.name
    radar_state["cli"] = cli_name
    _save_json_state(RADAR_STATE_PATH, radar_state)
    print(f"Saved radar pattern cards to {target_path} [{elapsed:.1f}s]")
    return 0


def cmd_evolve(args: argparse.Namespace) -> int:
    asset_dir = ASSETS_DIR / args.name
    if not asset_dir.is_dir():
        print(f"Error: asset '{args.name}' not found under {ASSETS_DIR}", file=sys.stderr)
        return 1

    meta_path = asset_dir / "meta.yaml"
    dev_path = asset_dir / "evals" / "dev.yaml"
    if not meta_path.exists():
        print(f"Error: missing {meta_path}", file=sys.stderr)
        return 1
    if not dev_path.exists():
        print(f"Error: missing {dev_path}", file=sys.stderr)
        return 1

    meta = parse_simple_mapping_yaml(meta_path)
    cfg = parse_simple_mapping_yaml(CONFIG_PATH)
    cli_name = args.cli or str(cfg.get("default_cli", "codex"))
    model = getattr(args, "model", "") or str(cfg.get("default_model", "")).strip()
    champion_path = _resolve_champion_path(asset_dir, meta)
    if champion_path is None:
        print(f"Error: champion file not found for '{args.name}'", file=sys.stderr)
        return 1

    tracks = [t.strip().lower() for t in args.tracks.split(",") if t.strip()]
    invalid = [t for t in tracks if t not in ("a", "b")]
    if not tracks or invalid:
        print(f"Error: invalid --tracks '{args.tracks}'. Use 'a', 'b', or 'a,b'.", file=sys.stderr)
        return 1

    # Strict boundary: NEVER read evals/holdout.yaml inside evolve.
    meta_text = meta_path.read_text(encoding="utf-8")
    dev_text = dev_path.read_text(encoding="utf-8")
    latest_radar_path, radar_text = _latest_radar_pattern()
    candidates_dir = asset_dir / "candidates"
    north_star_status = (
        "set"
        if str(meta.get("north_star", "")).strip()
        else "MISSING (add north_star to meta.yaml to prevent intent drift)"
    )

    print(f"Evolve: {args.name} (kind={meta.get('kind', 'unknown')}, tracks={','.join(tracks)}, cli={cli_name})")
    print(f"  meta.yaml    : {meta_path}")
    print(f"  north_star   : {north_star_status}")
    print(f"  dev.yaml     : {dev_path}")
    print("  holdout.yaml : EXCLUDED (immutable gate)")
    print(f"  radar        : {latest_radar_path.name if latest_radar_path else 'none'}")
    for t in tracks:
        print(f"  output [{t}]   : {candidates_dir / f'challenger_{t}.md'}")

    if args.dry_run:
        print("\n[dry-run] Evolution plan validated. No candidates generated.")
        return 0

    candidates_dir.mkdir(parents=True, exist_ok=True)
    if "a" in tracks:
        champion_text = champion_path.read_text(encoding="utf-8")
        prompt_a = (
            "너는 skill-walker의 Track A (점진 개선 및 압축) 에이전트다.\n"
            "아래 Champion(현재 구현체), meta.yaml, dev.yaml, 최신 Radar 패턴 카드를 바탕으로 더 정확하고 간결한 개선본을 작성해라.\n"
            "규칙:\n"
            "- meta.yaml의 north_star와 non_goals는 불변 제약이다. 압축이나 dev 점수 상승을 위해 절대 위반하지 않는다.\n"
            "- 중복되거나 장황한 규칙을 과감히 압축한다 (땜질식 예외 추가 금지).\n"
            "- dev.yaml의 실패 포인트와 요구사항을 놓치지 않게 핵심 원칙만 선명하게 남긴다.\n"
            "- evals/holdout.yaml은 절대 추측하거나 참조하지 않는다.\n"
            "- 설명 문구 없이 바로 실행에 쓸 수 있는 최종 마크다운 본문만 출력한다.\n\n"
            f"## meta.yaml\n```yaml\n{meta_text}\n```\n\n"
            f"## dev.yaml\n```yaml\n{dev_text}\n```\n\n"
            f"## Radar Patterns\n{radar_text}\n\n"
            f"## Champion ({champion_path.name})\n{champion_text}\n"
        )
        print("  Generating challenger_a.md (Track A: incremental compression)...", flush=True)
        out_a, elapsed_a, _ = _run_cli_prompt(
            cli_name, prompt_a, timeout=180, isolated=True, model=model
        )
        path_a = candidates_dir / "challenger_a.md"
        path_a.write_text(out_a + "\n", encoding="utf-8")
        print(f"    -> saved {path_a} ({len(out_a)} chars, {elapsed_a:.1f}s)", flush=True)

    if "b" in tracks:
        # Clean-slate: Champion text is intentionally omitted!
        prompt_b = (
            "너는 skill-walker의 Track B (제로베이스 패러다임 전환) 에이전트다.\n"
            "기존 구현체(Champion)는 의도적으로 숨겼다. 오직 meta.yaml, dev.yaml, 최신 Radar 패턴 카드만 보고 완전히 새로운 최소·고효율 구현체를 설계해라.\n"
            "규칙:\n"
            "- meta.yaml의 north_star와 non_goals는 불변 제약이다. 압축이나 dev 점수 상승을 위해 절대 위반하지 않는다.\n"
            "- 장황한 매뉴얼 대신 핵심 규칙·체크리스트·결정 기준 위주로 훨씬 짧고 강력하게 설계한다.\n"
            "- 코드/스크립트로 분리하는 것이 유리한 영역이면 그 구조를 명시한다.\n"
            "- 사실을 지어내지 말고 dev.yaml 요구사항을 모두 충족하도록 설계한다.\n"
            "- 설명 문구 없이 바로 실행에 쓸 수 있는 최종 마크다운 본문만 출력한다.\n\n"
            f"## meta.yaml\n```yaml\n{meta_text}\n```\n\n"
            f"## dev.yaml\n```yaml\n{dev_text}\n```\n\n"
            f"## Radar Patterns\n{radar_text}\n"
        )
        print("  Generating challenger_b.md (Track B: clean-slate paradigm shift)...", flush=True)
        out_b, elapsed_b, _ = _run_cli_prompt(
            cli_name, prompt_b, timeout=180, isolated=True, model=model
        )
        path_b = candidates_dir / "challenger_b.md"
        path_b.write_text(out_b + "\n", encoding="utf-8")
        print(f"    -> saved {path_b} ({len(out_b)} chars, {elapsed_b:.1f}s)", flush=True)

    if args.run_arena:
        print("\nProceeding to holdout Arena...", flush=True)
        arena_args = argparse.Namespace(
            name=args.name,
            split="holdout",
            engine="cli",
            cli=cli_name,
            model=model,
            provider="",
            dry_run=False,
        )
        return cmd_arena(arena_args)
    return 0


def _find_latest_holdout_report(asset_name: str) -> Path | None:
    if not REPORTS_DIR.exists():
        return None
    matches = sorted(
        REPORTS_DIR.glob(f"{asset_name}-holdout-*-result.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return matches[0] if matches else None


def _update_last_verified(meta_path: Path, iso_date: str) -> None:
    text = meta_path.read_text(encoding="utf-8")
    if re.search(r"^last_verified:.*$", text, flags=re.MULTILINE):
        updated = re.sub(
            r"^last_verified:.*$",
            f'last_verified: "{iso_date}"',
            text,
            count=1,
            flags=re.MULTILINE,
        )
    else:
        updated = text.rstrip("\n") + f'\nlast_verified: "{iso_date}"\n'
    meta_path.write_text(updated, encoding="utf-8")


def cmd_promote(args: argparse.Namespace) -> int:
    asset_dir = ASSETS_DIR / args.name
    if not asset_dir.is_dir():
        print(f"Error: asset '{args.name}' not found under {ASSETS_DIR}", file=sys.stderr)
        return 1

    meta_path = asset_dir / "meta.yaml"
    if not meta_path.exists():
        print(f"Error: missing {meta_path}", file=sys.stderr)
        return 1
    meta = parse_simple_mapping_yaml(meta_path)

    champion_path = _resolve_champion_path(asset_dir, meta)
    if champion_path is None:
        print(f"Error: champion file not found for '{args.name}'", file=sys.stderr)
        return 1

    raw_cand = args.candidate.strip()
    cand_name = raw_cand if raw_cand.endswith(".md") else f"{raw_cand}.md"
    cand_id = cand_name[:-3]
    cand_path = asset_dir / "candidates" / cand_name
    if not cand_path.is_file():
        print(f"Error: candidate file not found: {cand_path}", file=sys.stderr)
        return 1

    champion_text = champion_path.read_text(encoding="utf-8")
    cand_text = cand_path.read_text(encoding="utf-8")
    champ_chars = len(champion_text)
    cand_chars = len(cand_text)
    champ_lines = len(champion_text.splitlines())
    cand_lines = len(cand_text.splitlines())
    delta_pct = ((cand_chars - champ_chars) / champ_chars * 100.0) if champ_chars > 0 else 0.0

    print(f"Promote preview: {args.name} <- {cand_id}")
    print(f"  champion  : {champion_path} ({champ_lines} lines / {champ_chars} chars)")
    print(
        f"  candidate : {cand_path} ({cand_lines} lines / {cand_chars} chars, {delta_pct:+.1f}%)"
    )

    latest_report = _find_latest_holdout_report(args.name)
    if latest_report is not None:
        try:
            rep = json.loads(latest_report.read_text(encoding="utf-8"))
            by_id = {s["id"]: s for s in rep.get("summaries", []) if isinstance(s, dict)}
            c_sum = by_id.get("champion")
            t_sum = by_id.get(cand_id)
            print(f"  report    : {latest_report.name}")
            if c_sum and t_sum:
                print(
                    f"  scores    : champion {c_sum.get('avg_score', 0):.1f} ({c_sum.get('passed', 0)}/{c_sum.get('total', 0)})"
                    f" vs {cand_id} {t_sum.get('avg_score', 0):.1f} ({t_sum.get('passed', 0)}/{t_sum.get('total', 0)})"
                )
            if rep.get("promotion"):
                print(f"  verdict   : {rep['promotion']}")
        except (OSError, json.JSONDecodeError, KeyError, TypeError):
            print(f"  report    : {latest_report.name} (unable to parse)")
    else:
        print("  report    : none (run arena --split holdout first)")

    diff_lines = list(
        difflib.unified_diff(
            champion_text.splitlines(keepends=True),
            cand_text.splitlines(keepends=True),
            fromfile=str(champion_path),
            tofile=str(cand_path),
            n=2,
        )
    )
    print("\n--- Unified Diff ---")
    max_lines = len(diff_lines) if args.full_diff else 80
    for line in diff_lines[:max_lines]:
        print(line, end="" if line.endswith("\n") else "\n")
    if not args.full_diff and len(diff_lines) > max_lines:
        print(f"... ({len(diff_lines) - max_lines} more lines; pass --full-diff to see all)")

    if not args.apply:
        print("\n[preview] No files were modified.")
        print(
            f"To backup and apply: python3 scripts/walker.py promote {args.name} {cand_id} --apply"
        )
        return 0

    timestamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_dir = BACKUPS_DIR / args.name
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup_path = backup_dir / f"{timestamp}-{champion_path.name}"
    shutil.copy2(champion_path, backup_path)
    champion_path.write_text(cand_text, encoding="utf-8")
    _update_last_verified(meta_path, dt.date.today().isoformat())

    print(f"\n[applied] Promoted {cand_id} -> {champion_path}")
    print(f"  backup   : {backup_path}")
    print(f'  rollback : cp "{backup_path}" "{champion_path}"')
    return 0


def _compute_dirty_reasons(
    asset_dir: Path,
    meta: dict[str, Any],
    asset_state: dict[str, Any],
    latest_radar_mtime: float,
    stale_days: int,
    force_all: bool,
) -> tuple[list[str], str, str]:
    champion_path = _resolve_champion_path(asset_dir, meta)
    src_hash = _file_sha256(champion_path)
    dev_hash = _file_sha256(asset_dir / "evals" / "dev.yaml")
    reasons: list[str] = []

    if force_all:
        reasons.append("forced")

    last_verified = str(meta.get("last_verified", "")).strip()
    if not last_verified:
        reasons.append("never_verified")
    else:
        try:
            verified_date = dt.date.fromisoformat(last_verified)
            age_days = (dt.date.today() - verified_date).days
            if age_days > stale_days:
                reasons.append(f"stale ({age_days}d > {stale_days}d)")
        except ValueError:
            reasons.append("invalid_last_verified")

    prev_src = str(asset_state.get("source_sha256", ""))
    if prev_src and src_hash != prev_src:
        reasons.append("source_changed")

    prev_dev = str(asset_state.get("dev_sha256", ""))
    if prev_dev and dev_hash != prev_dev:
        reasons.append("dev_changed")

    last_walk_at = str(asset_state.get("last_walk_at", "")).strip()
    if last_walk_at and latest_radar_mtime > 0:
        try:
            last_walk_ts = dt.datetime.fromisoformat(last_walk_at).timestamp()
            if latest_radar_mtime > last_walk_ts:
                reasons.append("new_radar")
        except ValueError:
            pass

    return reasons, src_hash, dev_hash


def cmd_walk(args: argparse.Namespace) -> int:
    cfg = parse_simple_mapping_yaml(CONFIG_PATH)
    cli_name = args.cli or str(cfg.get("default_cli", "antigravity"))
    model = getattr(args, "model", "") or str(cfg.get("default_model", "")).strip()
    stale_days = args.stale_days or int(cfg.get("stale_days", 14) or 14)
    assets = iter_assets()
    if not assets:
        print(f"No registered assets found under {ASSETS_DIR}.")
        return 0

    walk_state = _load_json_state(WALK_STATE_PATH)
    asset_states: dict[str, Any] = dict(walk_state.get("assets", {}))
    latest_radar_path, _ = _latest_radar_pattern()
    latest_radar_mtime = latest_radar_path.stat().st_mtime if latest_radar_path else 0.0

    plan: list[tuple[Path, dict[str, Any], list[str], str, str]] = []
    rows: list[list[str]] = []
    for asset_dir in assets:
        meta = parse_simple_mapping_yaml(asset_dir / "meta.yaml")
        reasons, src_hash, dev_hash = _compute_dirty_reasons(
            asset_dir,
            meta,
            asset_states.get(asset_dir.name, {}),
            latest_radar_mtime,
            stale_days,
            args.all,
        )
        is_dirty = bool(reasons)
        plan.append((asset_dir, meta, reasons, src_hash, dev_hash))
        rows.append(
            [
                asset_dir.name,
                str(meta.get("kind", "unknown")),
                "YES" if is_dirty else "no",
                ", ".join(reasons) if reasons else "clean",
            ]
        )

    dirty_items = [item for item in plan if item[2]]
    print(f"Walk: home={HOME_DIR} (cli={cli_name}, stale_days={stale_days}, mode={'all' if args.all else 'dirty-check'})")
    _print_table(["ASSET", "KIND", "DIRTY", "REASONS"], rows)
    print(f"\nSelected: {len(dirty_items)} / {len(plan)} asset(s)")

    if args.dry_run:
        print("[dry-run] Walk plan validated. No actions executed.")
        return 0

    if not args.skip_radar:
        print("\n=== Step 1: Radar ===", flush=True)
        cmd_radar(argparse.Namespace(cli=cli_name, model=model, topic="", dry_run=False))

    briefing_rows: list[dict[str, str]] = []
    now_iso = dt.datetime.now().isoformat(timespec="seconds")

    for asset_dir, _meta, reasons, src_hash, dev_hash in dirty_items:
        name = asset_dir.name
        print(f"\n=== Walking: {name} ({', '.join(reasons)}) ===", flush=True)
        if not args.arena_only:
            cmd_evolve(
                argparse.Namespace(
                    name=name,
                    tracks=args.tracks,
                    cli=cli_name,
                    model=model,
                    run_arena=False,
                    dry_run=False,
                )
            )
        cmd_arena(
            argparse.Namespace(
                name=name,
                split="holdout",
                engine="cli",
                cli=cli_name,
                model=model,
                provider="",
                dry_run=False,
            )
        )
        latest_rep = _find_latest_holdout_report(name)
        verdict = "-"
        promotion = "-"
        if latest_rep is not None:
            rep_data = _load_json_state(latest_rep)
            verdict = str(rep_data.get("verdict", "-"))
            promotion = str(rep_data.get("promotion", "-"))
        briefing_rows.append(
            {
                "asset": name,
                "reasons": ", ".join(reasons),
                "verdict": verdict,
                "promotion": promotion,
            }
        )
        asset_states[name] = {
            "source_sha256": src_hash,
            "dev_sha256": dev_hash,
            "last_walk_at": now_iso,
        }

    walk_state["assets"] = asset_states
    walk_state["last_walk_at"] = now_iso
    _save_json_state(WALK_STATE_PATH, walk_state)

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    briefing_path = REPORTS_DIR / f"walk-{dt.date.today().isoformat()}.md"
    lines = [
        f"# skill-walker Briefing ({dt.date.today().isoformat()})",
        "",
        f"- Home: `{HOME_DIR}`",
        f"- CLI: `{cli_name}`",
        f"- Selected: {len(dirty_items)} / {len(plan)} asset(s)",
        "",
        "| Asset | Reasons | Sleep-Test Verdict | Promotion |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for br in briefing_rows:
        lines.append(
            f"| `{br['asset']}` | {br['reasons']} | {br['verdict']} | {br['promotion']} |"
        )
    if not briefing_rows:
        lines.append("| (none) | all clean | - | - |")
    briefing_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nBriefing saved to {briefing_path}")
    return 0


def _parse_yaml_list_field(path: Path, field_name: str) -> list[str]:
    """Extract a top-level YAML list of scalar strings (e.g. non_goals)."""
    if not path.is_file():
        return []
    items: list[str] = []
    in_field = False
    field_indent = -1
    for raw_line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        if not in_field:
            if re.match(rf"^{re.escape(field_name)}:\s*$", stripped):
                in_field = True
                field_indent = indent
            continue
        if indent <= field_indent and not stripped.startswith("- "):
            break
        if stripped.startswith("- "):
            val = _strip_quotes(stripped[2:].strip())
            if val:
                items.append(val)
        elif indent <= field_indent:
            break
    return items


def _split_markdown_sections(text: str) -> list[tuple[str, str]]:
    """Split markdown text into ordered (heading, body) tuples using H1-H3 headings."""
    sections: list[tuple[str, list[str]]] = []
    current_heading = "(머리말)"
    current_lines: list[str] = []
    in_fence = False

    for line in text.splitlines():
        if re.match(r"^\s*```", line):
            in_fence = not in_fence
            current_lines.append(line)
            continue
        if not in_fence:
            m = re.match(r"^#{1,3}\s+(.+?)\s*$", line)
            if m:
                body = "\n".join(current_lines).strip()
                if body or current_heading != "(머리말)":
                    sections.append((current_heading, current_lines))
                current_heading = m.group(1).strip()
                current_lines = [line]
                continue
        current_lines.append(line)

    if current_lines or current_heading != "(머리말)":
        if "\n".join(current_lines).strip() or current_heading != "(머리말)":
            sections.append((current_heading, current_lines))

    return [(h, "\n".join(lines).strip()) for h, lines in sections]


def _compute_section_diffs(champ_text: str, cand_text: str) -> list[dict[str, Any]]:
    """Compare markdown section sizes between champion and candidate."""
    champ_list = _split_markdown_sections(champ_text)
    cand_list = _split_markdown_sections(cand_text)

    champ_map: dict[str, int] = {}
    order: list[str] = []
    for heading, body in champ_list:
        if heading not in champ_map:
            order.append(heading)
        champ_map[heading] = champ_map.get(heading, 0) + len(body)

    cand_map: dict[str, int] = {}
    for heading, body in cand_list:
        if heading not in cand_map and heading not in champ_map:
            order.append(heading)
        cand_map[heading] = cand_map.get(heading, 0) + len(body)

    diffs: list[dict[str, Any]] = []
    for heading in order:
        c_len = champ_map.get(heading, 0)
        n_len = cand_map.get(heading, 0)
        if c_len == 0 and n_len == 0:
            continue
        delta = n_len - c_len
        if n_len == 0:
            status = "removed"
        elif c_len == 0:
            status = "added"
        elif delta <= -30:
            status = "compressed"
        elif delta >= 30:
            status = "expanded"
        else:
            status = "unchanged"
        diffs.append(
            {
                "heading": heading,
                "champ_chars": c_len,
                "cand_chars": n_len,
                "delta_chars": delta,
                "status": status,
            }
        )
    return diffs


def _parse_critic_report(path: Path) -> dict[str, Any]:
    """Parse a Track C critic markdown report into structured sections."""
    raw_text = path.read_text(encoding="utf-8", errors="ignore")
    date_str = dt.datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
    date_match = re.search(r"^\s*-\s*Date:\s*(.+?)\s*$", raw_text, flags=re.MULTILINE)
    if date_match:
        date_str = date_match.group(1).strip()

    verdict = "REVIEW"
    verdict_summary = ""
    sections: list[dict[str, Any]] = []

    current_title = ""
    current_lines: list[str] = []

    def _flush_section(title: str, lines: list[str]) -> None:
        nonlocal verdict, verdict_summary
        if not title:
            return
        body = "\n".join(lines).strip()
        if not body:
            return
        if title.lower() == "design verdict":
            m = re.match(r"^`([^`]+)`\s*(?:[—–\-:]\s*)?(.*)$", body, flags=re.DOTALL)
            if m:
                verdict = m.group(1).strip().upper()
                verdict_summary = " ".join(m.group(2).strip().split())
            else:
                verdict_summary = " ".join(body.split())
            return

        items: list[str] = []
        buf: list[str] = []
        for raw in lines:
            st = raw.strip()
            if not st:
                if buf:
                    items.append(" ".join(buf))
                    buf = []
                continue
            if re.match(r"^(?:[-*]|\d+\.)\s+", st):
                if buf:
                    items.append(" ".join(buf))
                    buf = []
                items.append(re.sub(r"^(?:[-*]|\d+\.)\s+", "", st))
            else:
                buf.append(st)
        if buf:
            items.append(" ".join(buf))

        sections.append({"title": title, "items": items})

    for line in raw_text.splitlines():
        hm = re.match(r"^##\s+(.+?)\s*$", line)
        if hm:
            _flush_section(current_title, current_lines)
            current_title = hm.group(1).strip()
            current_lines = []
        elif current_title:
            current_lines.append(line)
    _flush_section(current_title, current_lines)

    return {
        "file": path.name,
        "date": date_str,
        "verdict": verdict,
        "verdict_summary": verdict_summary,
        "sections": sections,
        "raw_md": raw_text[:16000],
    }


def cmd_view(args: argparse.Namespace) -> int:
    result_files: list[Path] = []
    if REPORTS_DIR.exists():
        result_files = sorted(
            REPORTS_DIR.glob("*-result.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )

    asset_dirs = iter_assets()
    if not result_files and not asset_dirs:
        print(
            f"No Arena results or registered assets found under {HOME_DIR}. "
            "Run 'walker init <name>' or 'walker arena <name>' first.",
            file=sys.stderr,
        )
        return 1

    cfg = parse_simple_mapping_yaml(CONFIG_PATH)
    pricing_cfg = cfg.get("pricing", {}) if isinstance(cfg.get("pricing"), dict) else {}
    try:
        input_per_1m = float(pricing_cfg.get("input_per_1m", 3.0))
    except (TypeError, ValueError):
        input_per_1m = 3.0
    try:
        output_per_1m = float(pricing_cfg.get("output_per_1m", 15.0))
    except (TypeError, ValueError):
        output_per_1m = 15.0
    try:
        chars_per_token = float(pricing_cfg.get("chars_per_token", 2.5))
        if chars_per_token <= 0:
            chars_per_token = 2.5
    except (TypeError, ValueError):
        chars_per_token = 2.5

    reports: list[dict[str, Any]] = []
    report_mtimes: list[float] = []
    for rf in result_files:
        data = _load_json_state(rf)
        if not data:
            continue
        asset_name = str(data.get("asset", "")).strip()
        split_name = str(data.get("split", "holdout")).strip() or "holdout"
        data["report_file"] = rf.name
        rf_mtime = rf.stat().st_mtime
        data["updated_at"] = dt.datetime.fromtimestamp(rf_mtime).strftime(
            "%Y-%m-%d %H:%M"
        )
        if not str(data.get("model", "")).strip():
            cli_val = str(data.get("cli", "")).strip()
            if cli_val == "codex":
                codex_cfg = Path.home() / ".codex" / "config.toml"
                detected = ""
                if codex_cfg.is_file():
                    m = re.search(
                        r'^\s*model\s*=\s*"([^"]+)"',
                        codex_cfg.read_text(encoding="utf-8", errors="ignore"),
                        flags=re.MULTILINE,
                    )
                    if m:
                        detected = m.group(1).strip()
                data["model"] = detected or "codex (default)"
            elif cli_val:
                data["model"] = f"{cli_val} (default)"
            elif data.get("provider"):
                data["model"] = str(data.get("provider"))
            else:
                data["model"] = "unknown"
        diffs: dict[str, list[str]] = {}
        section_diffs: dict[str, list[dict[str, Any]]] = {}
        cand_char_map: dict[str, int] = {"bare": 0}
        if asset_name:
            asset_dir = ASSETS_DIR / asset_name
            eval_path = asset_dir / "evals" / f"{split_name}.yaml"
            if eval_path.is_file():
                case_map = {
                    c.get("id", ""): c for c in parse_eval_cases_yaml(eval_path) if c.get("id")
                }
                for detail in data.get("details", []):
                    if not isinstance(detail, dict):
                        continue
                    src_case = case_map.get(str(detail.get("case_id", "")))
                    if src_case is None:
                        continue
                    if not detail.get("input"):
                        detail["input"] = src_case.get("input", "")
                    if not detail.get("expected"):
                        detail["expected"] = src_case.get("expected", "")
                    if not detail.get("rubric"):
                        detail["rubric"] = src_case.get("rubric", "")
            meta_path = asset_dir / "meta.yaml"
            candidates_dir = asset_dir / "candidates"
            if meta_path.is_file():
                meta = parse_simple_mapping_yaml(meta_path)
                champ_path = _resolve_champion_path(asset_dir, meta)
                if champ_path is not None and champ_path.is_file():
                    champ_text = champ_path.read_text(encoding="utf-8")
                    cand_char_map["champion"] = len(champ_text)
                    champ_lines = champ_text.splitlines()
                    if candidates_dir.is_dir():
                        for cand_file in sorted(candidates_dir.glob("challenger_*.md")):
                            cand_text = cand_file.read_text(encoding="utf-8")
                            cand_char_map[cand_file.stem] = len(cand_text)
                            cand_lines = cand_text.splitlines()
                            diff = list(
                                difflib.unified_diff(
                                    champ_lines,
                                    cand_lines,
                                    fromfile=champ_path.name,
                                    tofile=cand_file.name,
                                    lineterm="",
                                    n=2,
                                )
                            )
                            if diff:
                                diffs[cand_file.stem] = diff[:400]
                                section_diffs[cand_file.stem] = _compute_section_diffs(
                                    champ_text, cand_text
                                )

        input_lengths = [
            len(str(d.get("input", "")))
            for d in data.get("details", [])
            if isinstance(d, dict) and d.get("input")
        ]
        avg_input_chars = (sum(input_lengths) / len(input_lengths)) if input_lengths else 120.0

        for summary in data.get("summaries", []):
            if not isinstance(summary, dict):
                continue
            sid = str(summary.get("id", ""))
            raw_prompt_chars = summary.get("prompt_chars")
            if raw_prompt_chars is None or (sid != "bare" and int(raw_prompt_chars or 0) == 0):
                if sid in cand_char_map:
                    summary["prompt_chars"] = cand_char_map[sid]
            prompt_chars = int(summary.get("prompt_chars", 0) or 0)
            avg_out_chars = float(summary.get("avg_chars", 0) or 0.0)
            est_in_tok = round((prompt_chars + avg_input_chars) / chars_per_token)
            est_out_tok = round(avg_out_chars / chars_per_token)
            est_cost_1k = (
                (est_in_tok * input_per_1m + est_out_tok * output_per_1m) / 1_000_000.0
            ) * 1000.0
            summary["est_input_tokens"] = est_in_tok
            summary["est_output_tokens"] = est_out_tok
            summary["est_cost_per_1k"] = round(est_cost_1k, 4)

        data["pricing"] = {
            "input_per_1m": input_per_1m,
            "output_per_1m": output_per_1m,
            "chars_per_token": chars_per_token,
        }
        data["diffs"] = diffs
        data["section_diffs"] = section_diffs
        reports.append(data)
        report_mtimes.append(rf_mtime)

    assets: list[dict[str, Any]] = []
    seen_assets: set[str] = set()
    for asset_dir in asset_dirs:
        meta_path = asset_dir / "meta.yaml"
        meta = parse_simple_mapping_yaml(meta_path)
        name = str(meta.get("name") or asset_dir.name).strip()
        seen_assets.add(name)

        champ_path = _resolve_champion_path(asset_dir, meta)
        champ_chars = 0
        champ_lines = 0
        if champ_path is not None and champ_path.is_file():
            champ_text = champ_path.read_text(encoding="utf-8", errors="ignore")
            champ_chars = len(champ_text)
            champ_lines = len(champ_text.splitlines())

        dev_count = len(parse_eval_cases_yaml(asset_dir / "evals" / "dev.yaml"))
        holdout_count = len(parse_eval_cases_yaml(asset_dir / "evals" / "holdout.yaml"))
        cand_dir = asset_dir / "candidates"
        candidates = (
            [p.stem for p in sorted(cand_dir.glob("challenger_*.md"))]
            if cand_dir.is_dir()
            else []
        )

        critic: dict[str, Any] | None = None
        critic_mtime = 0.0
        if REPORTS_DIR.exists():
            critic_files = sorted(
                REPORTS_DIR.glob(f"{name}-critic-*.md"),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            if critic_files:
                critic_mtime = critic_files[0].stat().st_mtime
                critic = _parse_critic_report(critic_files[0])

        run_indices = [i for i, r in enumerate(reports) if str(r.get("asset", "")).strip() == name]
        latest_run = reports[run_indices[0]] if run_indices else None
        latest_run_mtime = report_mtimes[run_indices[0]] if run_indices else 0.0

        triage_status = "healthy"
        triage_reason = "안정적으로 운영 중입니다."
        if latest_run is not None:
            promo = str(latest_run.get("promotion", "")).strip()
            verdict = str(latest_run.get("verdict", "")).strip()
            if promo.startswith("PROMOTE "):
                triage_status = "promote"
                triage_reason = promo
            elif verdict.startswith("SLEEP-TEST WARNING"):
                triage_status = "sleep"
                triage_reason = verdict
            elif critic is not None and critic.get("verdict") != "KEEP" and critic_mtime >= latest_run_mtime:
                triage_status = "critic"
                triage_reason = f"설계 진단 {critic.get('verdict')}: {critic.get('verdict_summary', '')}"
            elif holdout_count == 0:
                triage_status = "blind_spot"
                triage_reason = "holdout 평가셋이 비어 있어 승격·과적합 검증이 불가합니다."
            else:
                triage_status = "healthy"
                triage_reason = verdict or "Champion이 Bare 대비 유효합니다."
        else:
            if critic is not None and critic.get("verdict") != "KEEP":
                triage_status = "critic"
                triage_reason = f"설계 진단 {critic.get('verdict')}: {critic.get('verdict_summary', '')}"
            elif holdout_count == 0:
                triage_status = "blind_spot"
                triage_reason = "holdout 평가셋이 없고 아직 Arena 실행 기록이 없습니다."
            else:
                triage_status = "blind_spot"
                triage_reason = "등록되었으나 아직 Arena 실행 기록이 없습니다."

        assets.append(
            {
                "name": name,
                "kind": str(meta.get("kind", "skill")).strip(),
                "description": str(meta.get("description", "")).strip(),
                "source_path": str(meta.get("source_path", "")).strip(),
                "north_star": str(meta.get("north_star", "")).strip(),
                "non_goals": _parse_yaml_list_field(meta_path, "non_goals"),
                "constraints": meta.get("constraints", {}) if isinstance(meta.get("constraints"), dict) else {},
                "last_verified": str(meta.get("last_verified", "")).strip(),
                "champion_chars": champ_chars,
                "champion_lines": champ_lines,
                "dev_count": dev_count,
                "holdout_count": holdout_count,
                "candidates": candidates,
                "critic": critic,
                "run_indices": run_indices,
                "triage_status": triage_status,
                "triage_reason": triage_reason,
            }
        )

    for rep in reports:
        rname = str(rep.get("asset", "")).strip()
        if not rname or rname in seen_assets:
            continue
        seen_assets.add(rname)
        promo = str(rep.get("promotion", "")).strip()
        verdict = str(rep.get("verdict", "")).strip()
        if promo.startswith("PROMOTE "):
            ts, tr = "promote", promo
        elif verdict.startswith("SLEEP-TEST WARNING"):
            ts, tr = "sleep", verdict
        else:
            ts, tr = "healthy", verdict or "Arena 결과만 존재합니다."
        assets.append(
            {
                "name": rname,
                "kind": "skill",
                "description": "",
                "source_path": "",
                "north_star": "",
                "non_goals": [],
                "constraints": {},
                "last_verified": "",
                "champion_chars": 0,
                "champion_lines": 0,
                "dev_count": 0,
                "holdout_count": 0,
                "candidates": [],
                "critic": None,
                "run_indices": [i for i, r in enumerate(reports) if str(r.get("asset", "")).strip() == rname],
                "triage_status": ts,
                "triage_reason": tr,
            }
        )

    if not reports and not assets:
        print(f"No readable Arena result JSON or assets found under {HOME_DIR}.", file=sys.stderr)
        return 1

    initial_asset = (args.name or "").strip()
    out_path = Path(args.output).expanduser().resolve() if args.output else (REPORTS_DIR / "dashboard.html")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        build_dashboard_html(
            reports,
            HOME_DIR,
            assets=assets,
            initial_asset=initial_asset,
            walker_script=str(Path(__file__).resolve()),
        ),
        encoding="utf-8",
    )

    print(
        f"Dashboard generated: {out_path} ({len(assets)} asset(s), {len(reports)} report(s))"
    )
    if args.open:
        webbrowser.open(out_path.as_uri())
        print("Opened in default browser.")
    return 0


def cmd_critic(args: argparse.Namespace) -> int:
    asset_dir = ASSETS_DIR / args.name
    if not asset_dir.is_dir():
        print(f"Error: asset '{args.name}' not found under {ASSETS_DIR}", file=sys.stderr)
        return 1

    meta_path = asset_dir / "meta.yaml"
    dev_path = asset_dir / "evals" / "dev.yaml"
    if not meta_path.exists():
        print(f"Error: missing {meta_path}", file=sys.stderr)
        return 1
    if not dev_path.exists():
        print(f"Error: missing {dev_path}", file=sys.stderr)
        return 1

    meta = parse_simple_mapping_yaml(meta_path)
    cfg = parse_simple_mapping_yaml(CONFIG_PATH)
    cli_name = args.cli or str(cfg.get("default_cli", "antigravity"))
    model = getattr(args, "model", "") or str(cfg.get("default_model", "")).strip()
    champion_path = _resolve_champion_path(asset_dir, meta)
    if champion_path is None:
        print(f"Error: champion file not found for '{args.name}'", file=sys.stderr)
        return 1

    # Strict boundary: NEVER read evals/holdout.yaml or per-case holdout details.
    latest_radar_path, radar_text = _latest_radar_pattern()
    latest_report = _find_latest_holdout_report(args.name)
    aggregate_summary = "(no holdout report yet)"
    if latest_report is not None:
        raw_rep = _load_json_state(latest_report)
        if raw_rep:
            sanitized = {
                "model": raw_rep.get("model", "default"),
                "verdict": raw_rep.get("verdict", ""),
                "promotion": raw_rep.get("promotion", ""),
                "summaries": raw_rep.get("summaries", []),
            }
            aggregate_summary = json.dumps(sanitized, ensure_ascii=False, indent=2)

    target_path = REPORTS_DIR / f"{args.name}-critic-{dt.date.today().isoformat()}.md"
    print(f"Critic (Track C): {args.name} (kind={meta.get('kind', 'unknown')}, cli={cli_name}, model={model or 'default'})")
    print(f"  meta.yaml    : {meta_path}")
    print(f"  champion     : {champion_path}")
    print(f"  dev.yaml     : {dev_path}")
    print("  holdout.yaml : EXCLUDED (aggregate metrics only)")
    print(f"  radar        : {latest_radar_path.name if latest_radar_path else 'none'}")
    print(f"  report       : {target_path}")

    if args.dry_run:
        print("\n[dry-run] Critic plan validated. No CLI call performed.")
        return 0

    meta_text = meta_path.read_text(encoding="utf-8")
    champion_text = champion_path.read_text(encoding="utf-8")
    dev_text = dev_path.read_text(encoding="utf-8")

    critic_prompt = (
        "너는 skill-walker의 Track C (초기 설계 결함 진단 Critic)다.\n"
        "구현 문구를 다듬지 말고, **이 자산의 문제 정의·역할 범위·실행 계층 자체가 올바르게 설계됐는지** 냉정하게 진단해라.\n"
        "아래 5개 섹션으로 간결한 한국어 마크다운 리포트만 출력해라:\n"
        "1. `## Design Verdict`: `KEEP_SCOPE` | `SPLIT` | `EXTRACT_CODE_OR_HOOK` | `COMPRESS` | `RETIRE` 중 하나 + 한 줄 근거\n"
        "2. `## 의도·설계 정합성`: `north_star`·`non_goals`와 현재 구현 사이의 충돌·표류 위험\n"
        "3. `## 계층 재배치 제안`: 최신 Radar 패턴을 기준으로 `SKILL.md` / `rules/` / `scripts/` / 라이프사이클 훅(`PreToolUse`·`PostToolUse`) / `references/` 중 어디로 옮겨야 할지\n"
        "4. `## 평가셋 공백 진단`: `dev.yaml`에 빠져 있는 엣지케이스 또는 부정/과교정 방지(guardrail) 케이스\n"
        "5. `## 권장 다음 액션`: 바로 실행 가능한 1~3개 항목\n\n"
        f"## meta.yaml\n```yaml\n{meta_text}\n```\n\n"
        f"## Aggregate Arena Metrics (no holdout cases)\n```json\n{aggregate_summary}\n```\n\n"
        f"## dev.yaml\n```yaml\n{dev_text}\n```\n\n"
        f"## Latest Radar Patterns\n{radar_text}\n\n"
        f"## Champion ({champion_path.name})\n{champion_text}\n"
    )
    print(f"  Diagnosing design via {cli_name}...", flush=True)
    diagnosis, elapsed, _ = _run_cli_prompt(
        cli_name, critic_prompt, timeout=180, isolated=True, model=model
    )
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    header = (
        f"# skill-walker Design Critic (Track C): `{args.name}`\n\n"
        f"- Date: {dt.datetime.now().isoformat(timespec='seconds')}\n"
        f"- Engine: `cli` (`{cli_name}`, model=`{model or 'default'}`)\n"
        f"- Holdout cases: EXCLUDED (aggregate metrics only)\n\n"
    )
    full_report = header + diagnosis + "\n"
    target_path.write_text(full_report, encoding="utf-8")
    print(f"\nSaved critic report to {target_path} [{elapsed:.1f}s]\n")
    print(diagnosis)
    return 0


def _detect_local_cli() -> str:
    for binary, cli_name in (
        ("agy", "antigravity"),
        ("codex", "codex"),
        ("claude", "claude"),
    ):
        if shutil.which(binary):
            return cli_name
    return "antigravity"


def cmd_setup(args: argparse.Namespace) -> int:
    target_home = HOME_DIR
    if not (args.home or os.environ.get("SKILL_WALKER_HOME", "").strip()):
        target_home = (Path.home() / ".skill-walker").resolve()

    detected_cli = _detect_local_cli()
    for subdir in ("assets", "radar/patterns", "reports", "backups"):
        (target_home / subdir).mkdir(parents=True, exist_ok=True)

    copies = [
        ("walker.yaml", target_home / "walker.yaml"),
        ("pricing.yaml", target_home / "pricing.yaml"),
        ("queries.yaml", target_home / "radar" / "queries.yaml"),
        ("inbox.md", target_home / "radar" / "inbox.md"),
        ("2026-12-26.md", target_home / "radar" / "patterns" / "2026-12-26.md"),
    ]
    created: list[str] = []
    skipped: list[str] = []
    for src_name, dst in copies:
        src = BUNDLED_TEMPLATES_DIR / src_name
        if not src.is_file():
            continue
        if dst.exists() and not args.force:
            skipped.append(str(dst))
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        content = src.read_text(encoding="utf-8")
        if src_name == "walker.yaml":
            content = re.sub(
                r"^default_cli:.*$",
                f"default_cli: {detected_cli}",
                content,
                count=1,
                flags=re.MULTILINE,
            )
        dst.write_text(content, encoding="utf-8")
        created.append(str(dst))

    print(f"skill-walker setup complete: {target_home}")
    print(f"  detected CLI : {detected_cli}")
    print(f"  created      : {len(created)} file(s)")
    for path in created:
        print(f"    + {path}")
    if skipped:
        print(f"  skipped      : {len(skipped)} existing file(s) (use --force to overwrite)")
        for path in skipped:
            print(f"    - {path}")
    print("\nNext steps:")
    print("  1. python3 <skill-dir>/scripts/walker.py init <name> --kind skill --source ~/.agents/skills/<name>/SKILL.md")
    print(f"  2. python3 <skill-dir>/scripts/walker.py radar --cli {detected_cli}")
    print(f"  3. python3 <skill-dir>/scripts/walker.py walk --cli {detected_cli}")
    return 0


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
    p_arena.add_argument("--engine", choices=VALID_ENGINES, default="", help="Override default_engine (cli or promptfoo)")
    p_arena.add_argument("--cli", choices=VALID_CLIS, default="", help="Override default_cli (claude, codex, or antigravity)")
    p_arena.add_argument("--model", default="", help="Override default_model passed to the CLI backend")
    p_arena.add_argument("--models", default="", help="Comma-separated matrix targets (e.g. antigravity:default,codex:default)")
    p_arena.add_argument("--provider", default="", help="Override default_provider from walker.yaml")
    p_arena.add_argument("--jobs", "-j", type=int, default=0, help=f"Parallel generation+judge workers (default {DEFAULT_JOBS}, env SKILL_WALKER_JOBS; 1 = sequential)")
    p_arena.add_argument("--dry-run", action="store_true", help="Preview without executing")
    p_arena.set_defaults(func=cmd_arena)

    p_radar = sub.add_parser("radar", help="Research latest AI methodologies via agent and update pattern cards")
    p_radar.add_argument("--cli", choices=VALID_CLIS, default="", help="Override default_cli")
    p_radar.add_argument("--model", default="", help="Override default_model passed to the CLI backend")
    p_radar.add_argument("--topic", default="", help="Optional extra research topic for this run")
    p_radar.add_argument("--dry-run", action="store_true", help="Show research plan without running CLI")
    p_radar.set_defaults(func=cmd_radar)

    p_evolve = sub.add_parser("evolve", help="Generate Track A/B challenger candidates (holdout excluded)")
    p_evolve.add_argument("name", help="Registered asset name")
    p_evolve.add_argument("--tracks", default="a,b", help="Comma-separated tracks: a, b, or a,b")
    p_evolve.add_argument("--cli", choices=VALID_CLIS, default="", help="Override default_cli")
    p_evolve.add_argument("--model", default="", help="Override default_model passed to the CLI backend")
    p_evolve.add_argument("--run-arena", action="store_true", help="Run holdout Arena right after generation")
    p_evolve.add_argument("--dry-run", action="store_true", help="Print plan without generating")
    p_evolve.set_defaults(func=cmd_evolve)

    p_promote = sub.add_parser("promote", help="Preview diff or safely apply a challenger to the champion file")
    p_promote.add_argument("name", help="Registered asset name")
    p_promote.add_argument("candidate", help="Candidate name (e.g. challenger_a)")
    p_promote.add_argument("--apply", action="store_true", help="Backup champion and apply candidate")
    p_promote.add_argument("--full-diff", action="store_true", help="Show full unified diff")
    p_promote.set_defaults(func=cmd_promote)

    p_critic = sub.add_parser("critic", help="Diagnose structural design flaws (Track C, holdout cases excluded)")
    p_critic.add_argument("name", help="Registered asset name")
    p_critic.add_argument("--cli", choices=VALID_CLIS, default="", help="Override default_cli")
    p_critic.add_argument("--model", default="", help="Override default_model passed to the CLI backend")
    p_critic.add_argument("--dry-run", action="store_true", help="Print plan without running CLI")
    p_critic.set_defaults(func=cmd_critic)

    p_setup = sub.add_parser("setup", help="Initialize ~/.skill-walker/ (or --home) with bundled defaults")
    p_setup.add_argument("--force", action="store_true", help="Overwrite existing config and template files")
    p_setup.set_defaults(func=cmd_setup)

    p_walk = sub.add_parser("walk", help="Run dirty-check radar + evolve + arena and emit one briefing")
    p_walk.add_argument("--all", action="store_true", help="Force walking all assets (bypass dirty check)")
    p_walk.add_argument("--skip-radar", action="store_true", help="Skip radar step before walking")
    p_walk.add_argument("--arena-only", action="store_true", help="Skip evolve and run holdout Arena only")
    p_walk.add_argument("--tracks", default="a,b", help="Comma-separated evolve tracks: a, b, or a,b")
    p_walk.add_argument("--cli", choices=VALID_CLIS, default="", help="Override default_cli")
    p_walk.add_argument("--model", default="", help="Override default_model passed to the CLI backend")
    p_walk.add_argument("--stale-days", type=int, default=0, help="Override stale_days from walker.yaml")
    p_walk.add_argument("--dry-run", action="store_true", help="Show dirty-check plan without executing")
    p_walk.set_defaults(func=cmd_walk)

    p_view = sub.add_parser("view", help="Generate a single-file HTML dashboard for Arena results")
    p_view.add_argument("name", nargs="?", default="", help="Optional asset name filter")
    p_view.add_argument("--open", action="store_true", help="Open generated dashboard in default browser")
    p_view.add_argument("--output", default="", help="Custom output HTML file path")
    p_view.set_defaults(func=cmd_view)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    _configure_home(resolve_home_dir(args.home))
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
