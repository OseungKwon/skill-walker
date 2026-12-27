"""Discover, register, initialize, and inspect portfolio assets."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import model_cli
import os
import re
import shutil
import sys
import workspace
from pathlib import Path
from portfolio import (
    DEFAULT_DISCOVER_DIRS,
    DEFAULT_USAGE_DAYS,
    PROJECT_DISCOVER_DIRS,
    analyze_portfolio,
    scan_skill_usage,
)
from traces import TraceError, extract_case_heuristic, load_trace_text, parse_trace_extractor_json
from typing import Any
from workspace import (
    BUNDLED_TEMPLATES_DIR,
    ROOT_DIR,
    WALKER_CMD,
    _print_table,
    _yaml_quote,
    iter_assets,
    parse_eval_cases_yaml,
    parse_simple_mapping_yaml,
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


def cmd_list(_args: argparse.Namespace) -> int:
    assets = iter_assets()
    if not assets:
        print(f"No registered assets ({workspace.ASSETS_DIR}).")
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
    _print_table(["Name", "Kind", "dev", "holdout", "Source"], rows)
    return 0


def _holdout_health(asset_dir: Path, stale_days: int = 30) -> dict[str, Any]:
    """Inspect holdout.yaml metadata only (existence, mtime, case id count)."""
    holdout_path = asset_dir / "evals" / "holdout.yaml"
    if not holdout_path.is_file():
        return {
            "exists": False,
            "count": 0,
            "mtime_date": "",
            "age_days": None,
            "status": "missing",
            "summary": "none [missing]",
        }
    mtime_date_obj = dt.date.fromtimestamp(holdout_path.stat().st_mtime)
    mtime_date = mtime_date_obj.isoformat()
    age_days = max(0, (dt.date.today() - mtime_date_obj).days)
    count = 0
    for line in holdout_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if re.match(r"^\s*-\s+id\s*:", line):
            count += 1
    if count == 0:
        status = "empty"
        summary = "0 cases [empty]"
    elif count < 3:
        status = "thin"
        age_part = f"{age_days}d [stale]" if age_days > stale_days else f"{age_days}d"
        summary = f"{count} cases [thin] ({age_part})"
    elif age_days > stale_days:
        status = "stale"
        summary = f"{count} cases ({age_days}d [stale])"
    else:
        status = "ok"
        summary = f"{count} cases ({age_days}d)"
    return {
        "exists": True,
        "count": count,
        "mtime_date": mtime_date,
        "age_days": age_days,
        "status": status,
        "summary": summary,
    }


def cmd_status(_args: argparse.Namespace) -> int:
    assets = iter_assets()
    patterns = (
        sorted(workspace.RADAR_PATTERNS_DIR.glob("*.md")) if workspace.RADAR_PATTERNS_DIR.exists() else []
    )
    reports = (
        sorted(
            p
            for p in workspace.REPORTS_DIR.iterdir()
            if p.is_file() and p.name != ".gitkeep"
        )
        if workspace.REPORTS_DIR.exists()
        else []
    )
    cfg = parse_simple_mapping_yaml(workspace.CONFIG_PATH)
    holdout_stale_days = int(cfg.get("holdout_stale_days", 30) or 30)

    print("skill-walker status — don't sleep. use skill-walker.")
    print(f"  Engine repo    : {ROOT_DIR}")
    print(f"  Data home      : {workspace.HOME_DIR}")
    raw_cli = str(cfg.get("default_cli") or "auto").strip().lower()
    resolved_cli = workspace.resolve_default_cli(cfg)
    cli_label = f"auto -> {resolved_cli}" if raw_cli in ("", "auto") else resolved_cli
    print(f"  Default CLI    : {cli_label}")
    print(f"  Assets         : {len(assets)}")
    for asset_dir in assets:
        meta = parse_simple_mapping_yaml(asset_dir / "meta.yaml")
        hh = _holdout_health(asset_dir, holdout_stale_days)
        print(f"    - {asset_dir.name} ({meta.get('kind', 'unknown')}) — holdout: {hh['summary']}")
    print(f"  Pattern cards  : {len(patterns)}")
    for pat in patterns:
        print(f"    - {pat.name}")
    print(f"  Reports        : {len(reports)} (latest 5)")
    for rep in reports[-5:]:
        print(f"    - {rep.name}")
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    name = args.name.strip()
    if not re.match(r"^[a-z0-9][a-z0-9_-]*$", name):
        print(
            f"Error: invalid asset name '{name}'. Use lowercase letters, digits, '-', or '_'.",
            file=sys.stderr,
        )
        return 1

    target = workspace.ASSETS_DIR / name
    if target.exists():
        print(f"Error: asset '{name}' already exists ({target})", file=sys.stderr)
        return 1
    if not workspace.TEMPLATE_DIR.exists():
        print(f"Error: template directory not found ({workspace.TEMPLATE_DIR})", file=sys.stderr)
        return 1

    shutil.copytree(workspace.TEMPLATE_DIR, target)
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

    print(f"Registered asset '{name}' ({args.kind}): {target}")
    return 0


def _discover_dirs_from_config(
    cfg: dict[str, Any],
    cli_paths: list[str] | None = None,
    *,
    include_project: bool = False,
) -> list[str]:
    if cli_paths:
        base = [p for p in cli_paths if str(p).strip()]
    else:
        disc_cfg = cfg.get("discover")
        if isinstance(disc_cfg, dict) and isinstance(disc_cfg.get("paths"), list):
            paths = [str(p).strip() for p in disc_cfg["paths"] if str(p).strip()]
            base = paths if paths else list(DEFAULT_DISCOVER_DIRS)
        elif isinstance(cfg.get("discover_paths"), list):
            paths = [str(p).strip() for p in cfg["discover_paths"] if str(p).strip()]
            base = paths if paths else list(DEFAULT_DISCOVER_DIRS)
        else:
            base = list(DEFAULT_DISCOVER_DIRS)
    if include_project:
        cwd = Path.cwd()
        for rel in PROJECT_DISCOVER_DIRS:
            candidate = cwd / rel
            if candidate.is_dir():
                cand_str = str(candidate)
                if cand_str not in base:
                    base.append(cand_str)
    return base


def _registered_asset_metas() -> list[dict[str, Any]]:
    metas: list[dict[str, Any]] = []
    for asset_dir in iter_assets():
        meta = parse_simple_mapping_yaml(asset_dir / "meta.yaml")
        metas.append(
            {
                "name": asset_dir.name,
                "kind": str(meta.get("kind", "skill")),
                "description": str(meta.get("description", "")),
                "source_path": str(meta.get("source_path", "")),
            }
        )
    return metas


def _register_discovered_skills(unregistered: list[dict[str, Any]], *, dry_run: bool = False) -> list[str]:
    registered_names: list[str] = []
    if not unregistered:
        return registered_names
    if not workspace.TEMPLATE_DIR.exists():
        print(f"Error: template directory not found ({workspace.TEMPLATE_DIR})", file=sys.stderr)
        return registered_names

    for item in unregistered:
        slug = str(item.get("slug") or item.get("name") or "").strip()
        if not slug or not re.match(r"^[a-z0-9][a-z0-9_-]*$", slug):
            continue
        target = workspace.ASSETS_DIR / slug
        if target.exists():
            continue
        registered_names.append(slug)
        if dry_run:
            continue
        shutil.copytree(workspace.TEMPLATE_DIR, target)
        meta_path = target / "meta.yaml"
        meta_text = meta_path.read_text(encoding="utf-8")
        source_path = str(item.get("source_path") or f"assets/{slug}/SKILL.md")
        description = str(item.get("description") or f"{slug} skill").replace("\n", " ").strip()
        if len(description) > 220:
            description = description[:217].rstrip() + "..."
        meta_text = (
            meta_text.replace("__NAME__", slug)
            .replace("__KIND__", str(item.get("kind") or "skill"))
            .replace("__DESCRIPTION__", description.replace('"', '\\"'))
            .replace("__SOURCE_PATH__", source_path.replace('"', '\\"'))
        )
        meta_path.write_text(meta_text, encoding="utf-8")
        skill_placeholder = target / "SKILL.md"
        if not skill_placeholder.exists():
            skill_placeholder.write_text(f"# {slug}\n\n{description}\n", encoding="utf-8")
    return registered_names


def _print_portfolio_summary(portfolio: dict[str, Any]) -> None:
    summary = portfolio.get("summary") or {}
    scanned = portfolio.get("scanned_dirs") or []
    print(
        f"Portfolio diagnostics: {summary.get('active_skills', 0)} active skills "
        f"(registered {summary.get('registered_count', 0)}, unregistered {summary.get('unregistered_count', 0)}, "
        f"missing source {summary.get('missing_source_count', 0)})"
    )
    if scanned:
        print(f"Scanned paths: {', '.join(scanned)}")
    print(
        f"Always-on descriptions: ~{summary.get('total_desc_tokens', 0):,} tok · "
        f"On-demand bodies: ~{summary.get('total_body_tokens', 0):,} tok"
    )

    unreg = portfolio.get("unregistered") or []
    if unreg:
        print("\n[Unregistered local skills]")
        _print_table(
            ["Skill", "Lines", "Est. tokens", "Path"],
            [
                [s["name"], str(s["lines"]), f"~{s['body_tokens']:,}", s["source_path"]]
                for s in unreg
            ],
        )

    missing = portfolio.get("missing_sources") or []
    if missing:
        print("\n[Missing source files (pruning candidates)]")
        _print_table(
            ["Asset", "Recorded path"],
            [[m["name"], m["source_path"] or "-"] for m in missing],
        )

    dups = portfolio.get("duplicate_copies") or []
    if dups:
        print("\n[Duplicate skill copies (cross-path drift)]")
        _print_table(
            ["Skill", "Status", "Primary path", "Duplicate path"],
            [
                [
                    d["name"],
                    "diverged (drift)" if d["content_differs"] else "identical (symlink recommended)",
                    d["primary_path"],
                    d["duplicate_path"],
                ]
                for d in dups
            ],
        )

    collisions = portfolio.get("collisions") or []
    if collisions:
        print("\n[Potential trigger collisions]")
        _print_table(
            ["Skill A", "Skill B", "Severity", "Score", "Shared terms"],
            [
                [
                    c["skill_a"],
                    c["skill_b"],
                    "high" if c["severity"] == "high" else "medium",
                    f"{c['score']:.2f}",
                    ", ".join(c["shared_terms"][:6]),
                ]
                for c in collisions
            ],
        )

    bloated = portfolio.get("bloated") or []
    if bloated:
        print("\n[Long / bloated skills]")
        _print_table(
            ["Skill", "Status", "Reasons"],
            [
                [
                    b["name"],
                    "registered" if b["status"] == "registered" else "unregistered",
                    ", ".join(b["reasons"]),
                ]
                for b in bloated
            ],
        )

    usage = portfolio.get("usage") or {}
    if usage.get("total_sessions", 0) > 0:
        days = int(usage.get("days") or DEFAULT_USAGE_DAYS)
        unused = list(usage.get("unused_skills") or [])
        sources = list(usage.get("sources") or [])
        ok_parts = [f"{s['name']} {s['sessions']}" for s in sources if s.get("status") == "ok" and s.get("sessions", 0) > 0]
        denied = [str(s["name"]) for s in sources if s.get("status") in ("permission_denied", "unreadable")]
        note = " · ".join(ok_parts) + " sessions"
        if denied:
            note += f" ({', '.join(denied)} skipped: access restricted)"
        print(f"\n[Local usage (last {days}d)] {note}")
        if unused:
            preview = ", ".join(unused[:8])
            extra = f" (+{len(unused) - 8} more)" if len(unused) > 8 else ""
            print(f"  Unused candidates ({len(unused)}): {preview}{extra}")
        else:
            print(f"  All active skills were used at least once in the last {days} days.")


def _evaluate_discover_ci(
    portfolio: dict[str, Any],
    *,
    fail_on_bloat: bool = False,
    max_desc_tokens: int = 0,
) -> list[str]:
    """Return blocking CI violation messages (0 LLM calls, deterministic)."""
    violations: list[str] = []
    high_collisions = [c for c in (portfolio.get("collisions") or []) if c.get("severity") == "high"]
    if high_collisions:
        pairs = ", ".join(f"{c['skill_a']} <-> {c['skill_b']} ({c['score']:.2f})" for c in high_collisions[:5])
        violations.append(f"High-severity trigger collisions ({len(high_collisions)}): {pairs}")
    diverged_dups = [d for d in (portfolio.get("duplicate_copies") or []) if d.get("content_differs")]
    if diverged_dups:
        names = ", ".join(str(d["name"]) for d in diverged_dups[:5])
        violations.append(f"Diverged duplicate copies ({len(diverged_dups)}): {names}")
    missing = list(portfolio.get("missing_sources") or [])
    if missing:
        names = ", ".join(str(m["name"]) for m in missing[:5])
        violations.append(f"Missing source files ({len(missing)}): {names}")
    if fail_on_bloat:
        bloated = list(portfolio.get("bloated") or [])
        if bloated:
            names = ", ".join(str(b["name"]) for b in bloated[:5])
            violations.append(f"Bloated skills ({len(bloated)}): {names}")
    if max_desc_tokens > 0:
        total_desc = int((portfolio.get("summary") or {}).get("total_desc_tokens") or 0)
        if total_desc > max_desc_tokens:
            violations.append(f"Always-on description tokens exceeded: ~{total_desc:,} > limit {max_desc_tokens:,}")
    return violations


def cmd_discover(args: argparse.Namespace) -> int:
    cfg = parse_simple_mapping_yaml(workspace.CONFIG_PATH) if workspace.CONFIG_PATH.is_file() else {}
    include_project = bool(getattr(args, "include_project", False))
    search_dirs = _discover_dirs_from_config(cfg, getattr(args, "paths", None), include_project=include_project)
    portfolio = analyze_portfolio(search_dirs, _registered_asset_metas())

    try:
        usage_days = max(1, int(cfg.get("usage_days") or DEFAULT_USAGE_DAYS))
    except (TypeError, ValueError):
        usage_days = DEFAULT_USAGE_DAYS
    active_names = [
        str(s["name"]) for s in (portfolio.get("skills") or [])
        if s.get("status") in ("registered", "unregistered")
    ]
    if not getattr(args, "ci", False):
        portfolio["usage"] = scan_skill_usage(active_names, days=usage_days)

    ci_mode = bool(getattr(args, "ci", False))
    ci_violations: list[str] = []
    if ci_mode:
        ci_violations = _evaluate_discover_ci(
            portfolio,
            fail_on_bloat=bool(getattr(args, "fail_on_bloat", False)),
            max_desc_tokens=int(getattr(args, "max_desc_tokens", 0) or 0),
        )
        portfolio["ci"] = {"passed": len(ci_violations) == 0, "violations": ci_violations}

    if getattr(args, "json_out", False):
        print(json.dumps(portfolio, ensure_ascii=False, indent=2))
        return 2 if (ci_mode and ci_violations) else 0

    _print_portfolio_summary(portfolio)

    if ci_mode:
        if ci_violations:
            print("\n[CI FAIL] Portfolio gate violations:")
            for v in ci_violations:
                print(f"  - {v}")
            return 2
        print("\n[CI PASS] No high-severity collisions, diverged duplicates, or missing sources.")
        return 0

    unreg = portfolio.get("unregistered") or []
    if getattr(args, "register", False):
        added = _register_discovered_skills(unreg, dry_run=bool(getattr(args, "dry_run", False)))
        if not added:
            print("\nNo new unregistered skills to register.")
        elif getattr(args, "dry_run", False):
            print(f"\n[dry-run] Would register ({len(added)}): {', '.join(added)}")
        else:
            print(f"\nRegistered {len(added)} skills: {', '.join(added)}")
            workspace._auto_refresh_dashboard()
    elif unreg:
        if not (workspace.HOME_DIR / "walker.yaml").is_file():
            print(f"\nTip: run '{WALKER_CMD} setup' then '{WALKER_CMD} discover --register' to track {len(unreg)} unregistered skills.")
        else:
            print(f"\nTip: run '{WALKER_CMD} discover --register' to register {len(unreg)} unregistered skills.")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    """Check Python version, installed CLIs, data home, skill dirs, and log access."""
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    py_ok = sys.version_info >= (3, 10)

    installed_clis: dict[str, str] = {}
    for binary, cli_name in (("claude", "claude"), ("codex", "codex"), ("agy", "antigravity")):
        found = shutil.which(binary)
        if found:
            installed_clis[cli_name] = found

    cfg_exists = (workspace.HOME_DIR / "walker.yaml").is_file()
    cfg = parse_simple_mapping_yaml(workspace.HOME_DIR / "walker.yaml") if cfg_exists else {}
    raw_cli = str(cfg.get("default_cli") or "auto").strip().lower()
    host_cli = workspace.detect_host_cli()
    resolved_cli = workspace.resolve_default_cli(cfg)

    search_dirs = _discover_dirs_from_config(cfg, include_project=True)
    existing_dirs = [str(Path(d).expanduser()) for d in search_dirs if Path(d).expanduser().is_dir()]
    usage = scan_skill_usage(days=DEFAULT_USAGE_DAYS)

    report = {
        "python": {"version": py_ver, "ok": py_ok},
        "clis": {
            "installed": installed_clis,
            "host_detected": host_cli or None,
            "configured_default": raw_cli,
            "resolved": resolved_cli,
            "ok": len(installed_clis) > 0,
        },
        "home": {
            "path": str(workspace.HOME_DIR),
            "config_exists": cfg_exists,
            "assets_count": len(iter_assets()),
        },
        "discover_dirs": {"existing": existing_dirs, "total_checked": len(search_dirs)},
        "usage_logs": usage["sources"],
        "healthy": py_ok and len(installed_clis) > 0,
    }

    if getattr(args, "json_out", False):
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["healthy"] else 1

    print("skill-walker doctor — environment check\n")
    print(f"  [{'OK' if py_ok else 'FAIL'}] Python        : {py_ver} (3.10+ required)")
    cli_list = ", ".join(installed_clis.keys()) if installed_clis else "none"
    cli_status = "OK" if installed_clis else "WARN"
    host_note = f" (host: {host_cli})" if host_cli else ""
    print(f"  [{cli_status}] Agent CLIs    : installed [{cli_list}] · default `{raw_cli}` -> `{resolved_cli}`{host_note}")
    home_status = "OK" if cfg_exists else "INFO"
    home_note = f"{report['home']['assets_count']} assets" if cfg_exists else f"not initialized (run '{WALKER_CMD} setup')"
    print(f"  [{home_status}] Data home     : {workspace.HOME_DIR} ({home_note})")
    dir_status = "OK" if existing_dirs else "INFO"
    print(f"  [{dir_status}] Skill folders : {len(existing_dirs)} found" + (f" ({', '.join(existing_dirs[:4])})" if existing_dirs else ""))
    log_bits = []
    for row in usage["sources"]:
        st = row["status"]
        if st == "ok":
            log_bits.append(f"{row['name']} {row['sessions']} sessions")
        elif st == "permission_denied":
            log_bits.append(f"{row['name']} restricted")
        else:
            log_bits.append(f"{row['name']} missing")
    print(f"  [INFO] Session logs  : {' · '.join(log_bits)}")

    if not installed_clis:
        print("\nNote: install claude, codex, or agy CLI to run evals and evolution.")
        print("      (Portfolio diagnostics via `discover` work without any agent CLI.)")
        return 1
    print("\nReady to run.")
    return 0


def cmd_capture(args: argparse.Namespace) -> int:
    asset_dir = workspace.ASSETS_DIR / args.name
    if not asset_dir.is_dir():
        print(f"Error: asset '{args.name}' not found ({workspace.ASSETS_DIR})", file=sys.stderr)
        return 1

    inp = (args.input or "").strip()
    expected = (args.expected or "").strip()
    rubric = (args.rubric or "").strip()
    reason = (args.reason or "").strip()

    from_trace = (getattr(args, "from_trace", "") or "").strip()
    if from_trace:
        try:
            trace_text = load_trace_text(Path(from_trace))
        except TraceError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        cli_name = (getattr(args, "cli", "") or "").strip()
        if cli_name:
            cfg = parse_simple_mapping_yaml(workspace.CONFIG_PATH)
            model = (getattr(args, "model", "") or "").strip() or str(cfg.get("default_model", "")).strip()
            extract_prompt = (
                "Extract a single reusable dev evaluation case from the following failure trace.\n"
                "Respond with RAW JSON ONLY matching:\n"
                '{"input": "...", "expected": "...", "rubric": "...", "reason": "..."}\n\n'
                f"## Trace ({Path(from_trace).name})\n{trace_text}\n"
            )
            raw_out, _, _ = model_cli._run_cli_prompt(cli_name, extract_prompt, timeout=120, isolated=True, model=model)
            try:
                extracted = parse_trace_extractor_json(raw_out)
            except TraceError as exc:
                print(f"Error: failed to parse trace extraction: {exc}", file=sys.stderr)
                return 1
        else:
            extracted = extract_case_heuristic(trace_text)
        inp = inp or extracted["input"]
        expected = expected or extracted["expected"]
        rubric = rubric or extracted["rubric"]
        reason = reason or extracted["reason"]

    if not inp or not expected:
        print("Error: provide --input and --expected, or use --from-trace <file>.", file=sys.stderr)
        return 1

    eval_path = asset_dir / "evals" / f"{args.split}.yaml"
    eval_path.parent.mkdir(parents=True, exist_ok=True)
    existing = parse_eval_cases_yaml(eval_path)
    case_id = _next_case_id(args.split, existing)
    reason = reason or f"Captured via CLI on {dt.date.today().isoformat()}"
    rubric = rubric or "Matches expected behavior accurately and concisely"

    entry_lines = [
        "",
        f"- id: {case_id}",
        f"  input: {_yaml_quote(inp)}",
        f"  expected: {_yaml_quote(expected)}",
        f"  rubric: {_yaml_quote(rubric)}",
        f"  captured_reason: {_yaml_quote(reason)}",
        "",
    ]
    if getattr(args, "dry_run", False):
        print(f"[dry-run] Case preview for {eval_path}:")
        print("\n".join(entry_lines))
        return 0

    with eval_path.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(entry_lines))

    print(f"Added case {case_id}: {eval_path}")
    return 0


def _detect_local_cli() -> str:
    return workspace.resolve_default_cli({"default_cli": "auto"})


def cmd_setup(args: argparse.Namespace) -> int:
    target_home = workspace.HOME_DIR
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
                "default_cli: auto  # auto (detect host CLI) | claude | codex | antigravity",
                content,
                count=1,
                flags=re.MULTILINE,
            )
        dst.write_text(content, encoding="utf-8")
        created.append(str(dst))

    print(f"Initialized skill-walker home: {target_home}")
    print(f"  Default CLI : auto (detected: {detected_cli})")
    print(f"  Created     : {len(created)} files")
    for path in created:
        print(f"    + {path}")
    if skipped:
        print(f"  Skipped     : {len(skipped)} existing files (use --force to overwrite)")
        for path in skipped:
            print(f"    - {path}")
    print("\nNext steps:")
    print(f"  1. {WALKER_CMD} discover --register")
    print(f"  2. {WALKER_CMD} view --print")
    print(f"  3. {WALKER_CMD} walk --dry-run")
    return 0
