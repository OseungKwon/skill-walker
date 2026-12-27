"""Workspace configuration, asset paths, and common file operations."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import tempfile
import unicodedata
from pathlib import Path
from typing import Any
from uuid import uuid4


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


VALID_CLIS = ("claude", "codex", "antigravity")


def detect_host_cli(env: dict[str, str] | None = None) -> str:
    """Detect which coding-agent CLI is currently hosting this process, if any."""
    source = os.environ if env is None else env
    if any(
        source.get(k)
        for k in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SESSION_ID")
    ):
        return "claude"
    if any(
        source.get(k)
        for k in ("CODEX_THREAD_ID", "CODEX_SESSION_ID", "CODEX_SANDBOX", "CODEX_CI", "CODEX_MANAGED_BY_NPM")
    ):
        return "codex"
    if any(
        source.get(k)
        for k in (
            "ANTIGRAVITY_AGENT",
            "ANTIGRAVITY_CONVERSATION_ID",
            "ANTIGRAVITY_LS_ADDRESS",
            "AGY_REQUIRE_AUTHENTICATED_UI_BOOTSTRAP",
        )
    ):
        return "antigravity"
    return ""


def detect_installed_cli() -> str:
    """Return the first locally installed supported CLI binary."""
    for binary, cli_name in (
        ("claude", "claude"),
        ("codex", "codex"),
        ("agy", "antigravity"),
    ):
        if shutil.which(binary):
            return cli_name
    return "claude"


def resolve_default_cli(
    cfg: dict[str, Any] | None = None,
    explicit_cli: str = "",
    *,
    env: dict[str, str] | None = None,
) -> str:
    """Resolve the active CLI consistently across all commands.

    Precedence:
      1. Explicit `--cli` flag
      2. `SKILL_WALKER_CLI` environment variable
      3. Pinned `default_cli` in walker.yaml (claude|codex|antigravity)
      4. When `default_cli` is `auto` or empty: current host CLI -> `fallback_cli` -> first installed CLI
    """
    explicit = (explicit_cli or "").strip().lower()
    if explicit in VALID_CLIS:
        return explicit

    source = os.environ if env is None else env
    env_cli = str(source.get("SKILL_WALKER_CLI", "")).strip().lower()
    if env_cli in VALID_CLIS:
        return env_cli

    cfg_map = cfg if isinstance(cfg, dict) else {}
    configured = str(cfg_map.get("default_cli", "")).strip().lower()
    if configured in VALID_CLIS:
        return configured

    host_cli = detect_host_cli(env)
    if host_cli:
        return host_cli

    fallback = str(cfg_map.get("fallback_cli", "")).strip().lower()
    if fallback in VALID_CLIS:
        return fallback

    return detect_installed_cli()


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


def _display_width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def _pad(text: str, width: int) -> str:
    return text + " " * max(0, width - _display_width(text))


def _print_table(headers: list[str], rows: list[list[str]]) -> None:
    widths = [_display_width(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], _display_width(cell))

    def _line(cells: list[str]) -> str:
        return "  ".join(_pad(c, w) for c, w in zip(cells, widths)).rstrip()

    print(_line(headers))
    print(_line(["-" * w for w in widths]))
    for row in rows:
        print(_line(row))


def _resolve_champion_path(asset_dir: Path, meta: dict[str, Any]) -> Path | None:
    """Resolve the live champion file from source_path (supports ~) or fallback to entry_file."""
    src = str(meta.get("source_path", "")).strip()
    if src:
        candidate = Path(src).expanduser()
        if not candidate.is_absolute():
            candidate = ROOT_DIR / candidate
        try:
            if candidate.is_file():
                return candidate.resolve()
        except OSError:
            pass

    entry_file = str(meta.get("entry_file", "SKILL.md")).strip()
    fallback = asset_dir / entry_file
    if fallback.is_file():
        return fallback.resolve()
    return None


WALKER_PATH = Path(__file__).resolve().with_name("walker.py")
WALKER_CMD = f"python3 {WALKER_PATH}"


def _history_id() -> str:
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S")
    return f"{stamp}-{uuid4().hex}"


def _dashboard_report(report: dict[str, Any]) -> dict[str, Any]:
    """Keep holdout examples, judgments and generated content in the Arena report."""
    if report.get("split") != "holdout":
        return report
    artifact_counts = dict(report.get("artifact_counts") or {})
    for row in report.get("details") or []:
        if not isinstance(row, dict) or not isinstance(row.get("artifacts"), dict):
            continue
        key = str(row.get("candidate", ""))
        artifact_counts[key] = artifact_counts.get(key, 0) + len(row["artifacts"])
    return {**report, "details": [], "artifact_counts": artifact_counts}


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


def _write_json_atomically(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, encoding="utf-8", mode="w", delete=False) as f:
        temporary = Path(f.name)
        try:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
            f.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def _write_history(kind: str, run_id: str, data: dict[str, Any]) -> None:
    _write_json_atomically(REPORTS_DIR / "history" / kind / f"{run_id}.json", data)


def _file_sha256(path: Path | None) -> str:
    if path is None or not path.is_file():
        return ""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _auto_refresh_dashboard() -> None:
    """Silently refresh reports/BRIEFING.md and per-asset Markdown reports after runs."""
    from briefing import cmd_view

    try:
        ns = argparse.Namespace(name="", output="", open=False, print_md=False)
        cmd_view(ns)
    except Exception:
        pass
