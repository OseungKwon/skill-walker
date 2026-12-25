#!/usr/bin/env python3
"""skill-walker CLI — zero-dependency standard-library runner."""

from __future__ import annotations

import argparse
import datetime as dt
import difflib
import hashlib
from html.parser import HTMLParser
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
HOME_DIR = ROOT_DIR
ASSETS_DIR = HOME_DIR / "assets"
TEMPLATE_DIR = ROOT_DIR / "assets" / "_template"
RADAR_DIR = HOME_DIR / "radar"
RADAR_SOURCES_PATH = RADAR_DIR / "sources.yaml"
RADAR_QUERIES_PATH = RADAR_DIR / "queries.yaml"
RADAR_INBOX_PATH = RADAR_DIR / "inbox.md"
RADAR_STATE_PATH = RADAR_DIR / "state.json"
RADAR_PATTERNS_DIR = RADAR_DIR / "patterns"
REPORTS_DIR = HOME_DIR / "reports"
BACKUPS_DIR = HOME_DIR / "backups"
CONFIG_PATH = HOME_DIR / "walker.yaml"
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
    return ROOT_DIR


def _configure_home(home_dir: Path) -> None:
    global HOME_DIR, ASSETS_DIR, TEMPLATE_DIR, RADAR_DIR
    global RADAR_SOURCES_PATH, RADAR_QUERIES_PATH, RADAR_INBOX_PATH
    global RADAR_STATE_PATH, RADAR_PATTERNS_DIR, REPORTS_DIR, BACKUPS_DIR
    global CONFIG_PATH, WALK_STATE_PATH

    HOME_DIR = home_dir
    ASSETS_DIR = HOME_DIR / "assets"
    TEMPLATE_DIR = (
        HOME_DIR / "assets" / "_template"
        if (HOME_DIR / "assets" / "_template").is_dir()
        else ROOT_DIR / "assets" / "_template"
    )
    RADAR_DIR = HOME_DIR / "radar"
    RADAR_SOURCES_PATH = (
        RADAR_DIR / "sources.yaml"
        if (RADAR_DIR / "sources.yaml").is_file()
        else ROOT_DIR / "radar" / "sources.example.yaml"
    )
    RADAR_QUERIES_PATH = (
        RADAR_DIR / "queries.yaml"
        if (RADAR_DIR / "queries.yaml").is_file()
        else ROOT_DIR / "radar" / "queries.example.yaml"
    )
    RADAR_INBOX_PATH = RADAR_DIR / "inbox.md"
    RADAR_STATE_PATH = RADAR_DIR / "state.json"
    RADAR_PATTERNS_DIR = RADAR_DIR / "patterns"
    REPORTS_DIR = HOME_DIR / "reports"
    BACKUPS_DIR = HOME_DIR / "backups"
    CONFIG_PATH = (
        HOME_DIR / "walker.yaml"
        if (HOME_DIR / "walker.yaml").is_file()
        else ROOT_DIR / "walker.example.yaml"
    )
    WALK_STATE_PATH = HOME_DIR / "state.json"

VALID_KINDS = ("skill", "harness", "rule", "agent")
VALID_SPLITS = ("dev", "holdout")
VALID_ENGINES = ("cli", "promptfoo")
VALID_CLIS = ("claude", "codex", "antigravity")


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


def _run_cli_prompt(
    cli_name: str,
    prompt: str,
    timeout: int = 120,
    isolated: bool = False,
) -> tuple[str, float]:
    """Run a single headless prompt via a local authenticated AI CLI."""
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as tmp_cwd:
        run_cwd = tmp_cwd if isolated else None

        if cli_name == "claude":
            cmd = ["claude", "-p"]
            proc = subprocess.run(
                cmd,
                input=prompt,
                text=True,
                capture_output=True,
                cwd=run_cwd,
                timeout=timeout,
                check=False,
            )
            elapsed = time.monotonic() - start
            if proc.returncode != 0:
                err = (proc.stderr or proc.stdout).strip()
                raise RuntimeError(f"claude failed (exit {proc.returncode}): {err}")
            return proc.stdout.strip(), elapsed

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
                ]
                if isolated:
                    cmd.extend(["--ignore-user-config", "--ignore-rules"])
                cmd.extend(["-o", str(out_path), "-"])
                proc = subprocess.run(
                    cmd,
                    input=prompt,
                    text=True,
                    capture_output=True,
                    cwd=run_cwd,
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
                return text, elapsed
            finally:
                if out_path.exists():
                    out_path.unlink()

        if cli_name == "antigravity":
            cmd = [
                "agy",
                "--disable-slash-commands",
                "--output-format",
                "text",
                f"-p={prompt}",
            ]
            proc = subprocess.run(
                cmd,
                text=True,
                capture_output=True,
                cwd=run_cwd,
                timeout=timeout,
                check=False,
            )
            elapsed = time.monotonic() - start
            if proc.returncode != 0:
                err = (proc.stderr or proc.stdout).strip()
                raise RuntimeError(f"antigravity (agy) failed (exit {proc.returncode}): {err}")
            return proc.stdout.strip(), elapsed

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


def _grade_output(cli_name: str, case: dict[str, str], output: str) -> dict[str, Any]:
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
    raw, _ = _run_cli_prompt(cli_name, judge_prompt, timeout=120)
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


class _HTMLTextExtractor(HTMLParser):
    """Minimal HTML-to-text extractor stripping script/style tags."""

    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self.chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style", "noscript"):
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "noscript") and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            cleaned = data.strip()
            if cleaned:
                self.chunks.append(cleaned)


def _fetch_url_text(url: str, max_chars: int = 3500, timeout: int = 10) -> str:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "skill-walker-radar/0.1"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(200_000).decode("utf-8", errors="ignore")
    extractor = _HTMLTextExtractor()
    extractor.feed(raw)
    text = re.sub(r"\s+", " ", " ".join(extractor.chunks)).strip()
    return text[:max_chars]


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


def _fetch_github_release(repo: str, timeout: int = 10) -> dict[str, str]:
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "skill-walker-radar/0.2",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    return {
        "tag": str(data.get("tag_name", "")),
        "name": str(data.get("name", "")),
        "published_at": str(data.get("published_at", "")),
        "url": str(data.get("html_url", "")),
        "body": str(data.get("body", ""))[:1500],
    }


def _fetch_rss_items(url: str, limit: int = 5, timeout: int = 10) -> list[dict[str, str]]:
    req = urllib.request.Request(url, headers={"User-Agent": "skill-walker-radar/0.2"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        xml_bytes = resp.read(300_000)
    root = ET.fromstring(xml_bytes)
    items: list[dict[str, str]] = []

    def _local_tag(elem: ET.Element) -> str:
        return elem.tag.split("}", 1)[-1]

    for elem in root.iter():
        tag = _local_tag(elem)
        if tag not in ("item", "entry"):
            continue
        title = link = pub = ""
        for child in elem:
            ctag = _local_tag(child)
            if ctag == "title" and not title:
                title = (child.text or "").strip()
            elif ctag == "link" and not link:
                link = (child.attrib.get("href") or child.text or "").strip()
            elif ctag in ("pubDate", "published", "updated") and not pub:
                pub = (child.text or "").strip()
        if title:
            items.append({"title": title, "link": link, "date": pub})
        if len(items) >= limit:
            break
    return items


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
    files = sorted(RADAR_PATTERNS_DIR.glob("*.md"))
    if not files:
        return None, ""
    latest = files[-1]
    return latest, latest.read_text(encoding="utf-8")


def _render_cli_report(
    asset_name: str,
    split: str,
    cli_name: str,
    summaries: list[dict[str, Any]],
    details: list[dict[str, Any]],
    verdict: str,
    promotion: str = "",
) -> str:
    lines = [
        f"# skill-walker Arena Report: `{asset_name}` ({split})",
        "",
        f"- Engine: `cli` (`{cli_name}`)",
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
            "| Candidate | Rule Chars | Avg Score | Pass Rate | Avg Latency (s) | Avg Chars |",
            "| :--- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for s in summaries:
        lines.append(
            f"| `{s['id']}` | {s['prompt_chars']} | {s['avg_score']:.1f} | {s['passed']}/{s['total']} ({s['pass_rate']:.0f}%) | {s['avg_latency']:.1f}s | {s['avg_chars']:.0f} |"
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


def _run_arena_cli(
    args: argparse.Namespace,
    meta: dict[str, Any],
    cli_name: str,
    eval_path: Path,
    cases: list[dict[str, str]],
    candidate_specs: list[tuple[str, str, str, str]],
) -> int:
    print(
        f"Arena: {args.name} (kind={meta.get('kind', 'unknown')}, split={args.split}, engine=cli, cli={cli_name})"
    )
    print(f"Eval file : {eval_path} ({len(cases)} case(s))")
    print("Candidates:")
    _print_table(
        ["CANDIDATE", "ROLE", "PATH"],
        [[cid, desc, path] for cid, path, desc, _ in candidate_specs],
    )

    if args.dry_run:
        print(
            f"\n[dry-run] Would execute {len(candidate_specs) * len(cases)} generation(s) + {len(candidate_specs) * len(cases)} judge call(s) via '{cli_name}'."
        )
        return 0

    details: list[dict[str, Any]] = []
    summaries: list[dict[str, Any]] = []
    for cid, _path, _desc, prefix in candidate_specs:
        scores: list[int] = []
        pass_count = 0
        latencies: list[float] = []
        lengths: list[int] = []
        for case in cases:
            case_id = case.get("id", "case")
            user_input = case.get("input", "")
            full_prompt = f"{prefix}\n\n---\nUser request:\n{user_input}" if prefix else user_input
            print(f"  Running {cid} × {case_id}...", flush=True)
            output, latency = _run_cli_prompt(
                cli_name, full_prompt, timeout=120, isolated=(cid == "bare")
            )
            grade = _grade_output(cli_name, case, output)
            print(
                f"    -> {grade['score']} ({'PASS' if grade['pass'] else 'FAIL'}) [{latency:.1f}s] {grade['reason']}",
                flush=True,
            )
            scores.append(grade["score"])
            if grade["pass"]:
                pass_count += 1
            latencies.append(latency)
            lengths.append(len(output))
            details.append(
                {
                    "candidate": cid,
                    "case_id": case_id,
                    "output": output,
                    "latency": latency,
                    "chars": len(output),
                    "score": grade["score"],
                    "pass": grade["pass"],
                    "reason": grade["reason"],
                }
            )
        total = len(cases)
        summaries.append(
            {
                "id": cid,
                "prompt_chars": len(prefix),
                "avg_score": sum(scores) / total,
                "passed": pass_count,
                "total": total,
                "pass_rate": (pass_count / total) * 100.0,
                "avg_latency": sum(latencies) / total,
                "avg_chars": sum(lengths) / total,
            }
        )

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
        best = max(challengers, key=lambda s: (s["avg_score"], -s["prompt_chars"], -s["avg_chars"]))
        if champ_prompt_chars > 0:
            size_reduction_pct = (1.0 - best["prompt_chars"] / champ_prompt_chars) * 100.0
            size_note = f"rule {best['prompt_chars']} vs {champ_prompt_chars} chars, {-size_reduction_pct:+.0f}%"
        else:
            size_note = f"rule {best['prompt_chars']} vs {champ_prompt_chars} chars"
        if best["avg_score"] > champ_score or (
            best["avg_score"] >= champ_score - 2
            and champ_prompt_chars > 0
            and best["prompt_chars"] < champ_prompt_chars * 0.70
        ):
            promotion = (
                f"PROMOTE {best['id']} (score {best['avg_score']:.1f} vs {champ_score:.1f}, {size_note})"
            )
        else:
            promotion = (
                f"KEEP champion (best challenger {best['id']}: score {best['avg_score']:.1f} vs {champ_score:.1f}, {size_note})"
            )

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    result_path = REPORTS_DIR / f"{args.name}-{args.split}-{cli_name}-result.json"
    report_path = REPORTS_DIR / f"{args.name}-{args.split}-{cli_name}-report.md"

    payload = {
        "asset": args.name,
        "split": args.split,
        "engine": "cli",
        "cli": cli_name,
        "verdict": verdict,
        "promotion": promotion,
        "summaries": summaries,
        "details": details,
    }
    result_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report_path.write_text(
        _render_cli_report(
            args.name, args.split, cli_name, summaries, details, verdict, promotion=promotion
        ),
        encoding="utf-8",
    )

    print("\n=== Scorecard ===")
    _print_table(
        ["CANDIDATE", "RULE CHARS", "AVG SCORE", "PASS RATE", "AVG LATENCY", "AVG CHARS"],
        [
            [
                s["id"],
                str(s["prompt_chars"]),
                f"{s['avg_score']:.1f}",
                f"{s['passed']}/{s['total']} ({s['pass_rate']:.0f}%)",
                f"{s['avg_latency']:.1f}s",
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

    if engine == "cli":
        return _run_arena_cli(args, meta, cli_name, eval_path, cases, candidate_specs)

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


def cmd_radar(args: argparse.Namespace) -> int:
    cfg = parse_simple_mapping_yaml(CONFIG_PATH)
    cli_name = args.cli or str(cfg.get("default_cli", "antigravity"))
    sources = parse_eval_cases_yaml(RADAR_SOURCES_PATH)
    queries = parse_eval_cases_yaml(RADAR_QUERIES_PATH)
    inbox_lines = _read_inbox_lines()
    target_path = RADAR_PATTERNS_DIR / f"{dt.date.today().isoformat()}.md"

    print(f"Radar: home={HOME_DIR} -> {target_path} (cli={cli_name})")
    print(f"  sources : {len(sources)} ({RADAR_SOURCES_PATH})")
    if sources:
        _print_table(
            ["ID", "KIND", "CADENCE", "TARGET"],
            [
                [
                    s.get("id", "-"),
                    s.get("kind", "-"),
                    s.get("cadence", "-"),
                    s.get("repo") or s.get("url") or "-",
                ]
                for s in sources
            ],
        )
    print(f"  queries : {len(queries)} ({RADAR_QUERIES_PATH})")
    for q in queries:
        print(f"    - [{q.get('id', '-')}] {q.get('query', '')}")
    print(f"  inbox   : {len(inbox_lines)} note(s) ({RADAR_INBOX_PATH})")

    if args.dry_run:
        print("\n[dry-run] Radar plan validated. No network fetches performed.")
        return 0

    radar_state = _load_json_state(RADAR_STATE_PATH)
    seen_releases: dict[str, str] = dict(radar_state.get("seen_releases", {}))
    digests: list[str] = []

    for src in sources:
        sid = src.get("id", "source")
        kind = src.get("kind", "rss")
        print(f"  Fetching {sid} ({kind})...", flush=True)
        try:
            if kind == "github_release":
                repo = src.get("repo", "")
                if not repo:
                    continue
                rel = _fetch_github_release(repo, timeout=10)
                is_new = seen_releases.get(repo) != rel["tag"]
                status = "NEW" if is_new else "UNCHANGED"
                seen_releases[repo] = rel["tag"]
                digests.append(
                    f"### GitHub Release [{status}]: {repo} {rel['tag']} ({rel['published_at']})\n"
                    f"URL: {rel['url']}\nTitle: {rel['name']}\n{rel['body']}"
                )
            elif kind == "rss":
                url = src.get("url", "")
                if not url:
                    continue
                items = _fetch_rss_items(url, limit=5, timeout=10)
                bullet_lines = [
                    f"- [{it['date']}] {it['title']} ({it['link']})" for it in items
                ]
                digests.append(f"### RSS: {sid} ({url})\n" + "\n".join(bullet_lines))
            else:
                url = src.get("url", "")
                if not url:
                    continue
                text = _fetch_url_text(url, max_chars=2500, timeout=10)
                digests.append(f"### Page: {sid} ({url})\n{text}")
        except (urllib.error.URLError, TimeoutError, ValueError, ET.ParseError, json.JSONDecodeError) as exc:
            print(f"    ! skipped ({exc})", flush=True)
            digests.append(f"### Source: {sid}\n[FETCH FAILED: {exc}]")

    inbox_block = "\n".join(f"- {line}" for line in inbox_lines) if inbox_lines else "(empty)"
    query_block = (
        "\n".join(f"- {q.get('query', '')}" for q in queries if q.get("query"))
        if queries
        else "(none)"
    )

    latest_path, latest_text = _latest_radar_pattern()
    synth_prompt = (
        "너는 AI 스킬·하네스 아키텍처 자율 수집기(skill-walker Radar)다.\n"
        "1. 가능하면 웹 검색 도구로 아래 탐색 쿼리의 최신 변화(프롬프트·하네스·스킬 평가·신규 모델)를 확인한다.\n"
        "2. 아래 구조화 피드(GitHub Releases / RSS)와 인박스 메모, 기존 패턴 카드를 함께 종합한다.\n"
        "3. 오늘 날짜 기준의 실행 가능한 패턴 카드(P-01, P-02, ...)를 한국어 마크다운으로 갱신한다.\n"
        "규칙:\n"
        "- 확인되지 않은 수치·사실은 절대 지어내지 않는다.\n"
        "- 각 카드에 `status: active | superseded`, `출처`, `적용 대상`, `핵심 원리`, `Track A·B 액션`을 적는다.\n"
        "- 결과 마크다운 본문만 출력한다.\n\n"
        f"## 기존 패턴 카드 ({latest_path.name if latest_path else 'none'})\n{latest_text}\n\n"
        f"## 자율 웹 검색 쿼리\n{query_block}\n\n"
        f"## 사용자 인박스 (radar/inbox.md)\n{inbox_block}\n\n"
        "## 구조화 피드 수집 결과\n" + "\n\n".join(digests)
    )
    print(f"  Synthesizing pattern cards via {cli_name}...", flush=True)
    synthesized, elapsed = _run_cli_prompt(cli_name, synth_prompt, timeout=240, isolated=False)
    RADAR_PATTERNS_DIR.mkdir(parents=True, exist_ok=True)
    target_path.write_text(synthesized + "\n", encoding="utf-8")
    radar_state["seen_releases"] = seen_releases
    radar_state["last_radar_at"] = dt.datetime.now().isoformat(timespec="seconds")
    radar_state["last_pattern_file"] = target_path.name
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
        out_a, elapsed_a = _run_cli_prompt(cli_name, prompt_a, timeout=180, isolated=True)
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
        out_b, elapsed_b = _run_cli_prompt(cli_name, prompt_b, timeout=180, isolated=True)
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
        cmd_radar(argparse.Namespace(cli=cli_name, dry_run=False))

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
    p_arena.add_argument("--provider", default="", help="Override default_provider from walker.yaml")
    p_arena.add_argument("--dry-run", action="store_true", help="Preview without executing")
    p_arena.set_defaults(func=cmd_arena)

    p_radar = sub.add_parser("radar", help="Fetch external sources and update radar pattern cards")
    p_radar.add_argument("--cli", choices=VALID_CLIS, default="", help="Override default_cli")
    p_radar.add_argument("--dry-run", action="store_true", help="List sources without fetching")
    p_radar.set_defaults(func=cmd_radar)

    p_evolve = sub.add_parser("evolve", help="Generate Track A/B challenger candidates (holdout excluded)")
    p_evolve.add_argument("name", help="Registered asset name")
    p_evolve.add_argument("--tracks", default="a,b", help="Comma-separated tracks: a, b, or a,b")
    p_evolve.add_argument("--cli", choices=VALID_CLIS, default="", help="Override default_cli")
    p_evolve.add_argument("--run-arena", action="store_true", help="Run holdout Arena right after generation")
    p_evolve.add_argument("--dry-run", action="store_true", help="Print plan without generating")
    p_evolve.set_defaults(func=cmd_evolve)

    p_promote = sub.add_parser("promote", help="Preview diff or safely apply a challenger to the champion file")
    p_promote.add_argument("name", help="Registered asset name")
    p_promote.add_argument("candidate", help="Candidate name (e.g. challenger_a)")
    p_promote.add_argument("--apply", action="store_true", help="Backup champion and apply candidate")
    p_promote.add_argument("--full-diff", action="store_true", help="Show full unified diff")
    p_promote.set_defaults(func=cmd_promote)

    p_walk = sub.add_parser("walk", help="Run dirty-check radar + evolve + arena and emit one briefing")
    p_walk.add_argument("--all", action="store_true", help="Force walking all assets (bypass dirty check)")
    p_walk.add_argument("--skip-radar", action="store_true", help="Skip radar step before walking")
    p_walk.add_argument("--arena-only", action="store_true", help="Skip evolve and run holdout Arena only")
    p_walk.add_argument("--tracks", default="a,b", help="Comma-separated evolve tracks: a, b, or a,b")
    p_walk.add_argument("--cli", choices=VALID_CLIS, default="", help="Override default_cli")
    p_walk.add_argument("--stale-days", type=int, default=0, help="Override stale_days from walker.yaml")
    p_walk.add_argument("--dry-run", action="store_true", help="Show dirty-check plan without executing")
    p_walk.set_defaults(func=cmd_walk)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    _configure_home(resolve_home_dir(args.home))
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
