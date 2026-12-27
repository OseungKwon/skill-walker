"""Coordinate automatic evolution, evaluation preparation, and portfolio walks."""
from __future__ import annotations

import arena_command
import argparse
import datetime as dt
import hashlib
import json
import review_commands
import sys
import workspace
from asset_commands import (
    _discover_dirs_from_config,
    _holdout_health,
    _register_discovered_skills,
    _registered_asset_metas,
)
from auto import run_auto
from briefing import _build_improvement_report
from contracts import ContractError, check_contract, load_contract
from evolution import _latest_radar_pattern, cmd_evolve, cmd_radar
from packages import bundle_hashes
from pathlib import Path
from portfolio import DEFAULT_DISCOVER_DIRS, analyze_portfolio
from promotion import (
    _candidate_entries,
    _evaluate_fast_gate,
    _promotion_decision,
    _promotion_inputs,
    _resolve_gate_mode,
)
from typing import Any
from workspace import (
    WALKER_CMD,
    _file_sha256,
    _history_id,
    _load_json_state,
    _print_table,
    _resolve_champion_path,
    _save_json_state,
    _write_history,
    iter_assets,
    parse_simple_mapping_yaml,
)


def cmd_auto(args: argparse.Namespace) -> int:
    """Single-command pipeline: evolve -> holdout arena -> auto dev evidence/verify -> summary card."""
    asset_dir = workspace.ASSETS_DIR / args.name
    if not asset_dir.is_dir():
        print(f"Error: asset '{args.name}' not found ({workspace.ASSETS_DIR})", file=sys.stderr)
        return 1
    meta_path = asset_dir / "meta.yaml"
    if not meta_path.is_file():
        print(f"Error: missing {meta_path}", file=sys.stderr)
        return 1
    meta = parse_simple_mapping_yaml(meta_path)
    cfg = parse_simple_mapping_yaml(workspace.CONFIG_PATH)
    cli_name = workspace.resolve_default_cli(cfg, args.cli)
    model = getattr(args, "model", "") or str(cfg.get("default_model", "")).strip()
    effort = (getattr(args, "effort", "") or "").strip() or str(cfg.get("default_effort", "")).strip()
    mode = _resolve_gate_mode(meta, getattr(args, "mode", ""), default="fast")
    tracks = getattr(args, "tracks", "a,b")

    def decision(report, candidate_id):
        champion = _resolve_champion_path(asset_dir, parse_simple_mapping_yaml(meta_path))
        candidate = _candidate_entries(asset_dir).get(candidate_id)
        if champion is None or candidate is None:
            return False, "Missing Champion or candidate", []
        return _promotion_decision(report, asset_dir, champion, candidate, candidate_id, mode)

    def can_reuse(report):
        if (not report.get("run_id") or report.get("asset") != args.name
                or report.get("split") != "holdout" or report.get("engine") != "cli"
                or report.get("cli") != cli_name or report.get("model") != (model or "default")
                or report.get("effort", "") != effort or report.get("run_meta", {}).get("error_count")):
            return False
        evidence = report.get("evaluation") or {}
        suite = asset_dir / "evals" / "holdout.yaml"
        if (not evidence.get("promotion_inputs") or evidence.get("inputs_changed")
                or not suite.is_file() or evidence["promotion_inputs"] != _promotion_inputs(asset_dir, suite)):
            return False
        champion = _resolve_champion_path(asset_dir, parse_simple_mapping_yaml(meta_path))
        if champion is None:
            return False
        candidates = _candidate_entries(asset_dir)
        bundles = {cid: bundle_hashes(path) for cid, path in candidates.items()}
        bundles["champion"] = bundle_hashes(champion)
        ids = {row.get("id") for row in report.get("summaries", [])}
        if ids != {"champion", "bare", *candidates} or bundles != evidence.get("bundles"):
            return False
        gates = report.get("promotion_gates") or {}
        for cid, path in candidates.items():
            check = check_contract(asset_dir, path, champion)
            recorded = gates.get(cid) or {}
            if (check["review_sha256"] and check["snapshot"] == recorded.get("snapshot")
                    and (check["status"] == "PASS" or check["review_sha256"] != recorded.get("review_sha256"))):
                return True
        return False

    def render_improvement(name, report, candidate_id):
        champion = _resolve_champion_path(asset_dir, parse_simple_mapping_yaml(meta_path))
        candidate = _candidate_entries(asset_dir).get(candidate_id)
        if champion is not None and candidate is not None:
            check = check_contract(asset_dir, candidate, champion)
            gates = {**(report.get("promotion_gates") or {}), candidate_id: check}
            report = {**report, "promotion_gates": gates}
        return _build_improvement_report(name, report, candidate_id)

    return run_auto(
        name=args.name,
        asset_dir=asset_dir,
        reports_dir=workspace.REPORTS_DIR,
        walker_command=WALKER_CMD,
        cli_name=cli_name,
        model=model,
        effort=effort,
        mode=mode,
        tracks=tracks,
        dry_run=args.dry_run,
        skip_evolve=getattr(args, "skip_evolve", False),
        skip_verify=getattr(args, "skip_verify", False),
        prepare_asset=_prep_asset,
        new_run_id=_history_id,
        write_history=_write_history,
        evolve=cmd_evolve,
        evaluate=arena_command.cmd_arena,
        verify=review_commands.cmd_verify,
        load_result=_load_json_state,
        evaluate_fast_gate=_evaluate_fast_gate,
        decision=decision,
        can_reuse=can_reuse,
        render_improvement=render_improvement,
        refresh_dashboard=workspace._auto_refresh_dashboard,
    )


_PLACEHOLDER_MARK = "Replace with"


def _split_eval_blocks(text: str) -> tuple[str, list[str]]:
    """Split an eval YAML list into (header, blocks) without reformatting content."""
    lines = text.splitlines(keepends=True)
    header: list[str] = []
    blocks: list[list[str]] = []
    for ln in lines:
        if ln.startswith("- id:"):
            blocks.append([ln])
        elif blocks:
            blocks[-1].append(ln)
        else:
            header.append(ln)
    return "".join(header), ["".join(b) for b in blocks]


def _prune_placeholder_cases(asset_dir: Path) -> list[str]:
    """Remove untouched template cases once at least one real case exists in the split."""
    notes: list[str] = []
    for split in ("dev", "holdout"):
        path = asset_dir / "evals" / f"{split}.yaml"
        if not path.is_file():
            continue
        header, blocks = _split_eval_blocks(path.read_text(encoding="utf-8"))
        real = [b for b in blocks if _PLACEHOLDER_MARK not in b]
        if not real or len(real) == len(blocks):
            continue
        path.write_text(header + "".join(real), encoding="utf-8")
        notes.append(f"{split}: removed {len(blocks) - len(real)} template placeholder case(s) ({len(real)} real case(s) kept)")
    return notes


def _sync_stub_entry(asset_dir: Path, meta: dict[str, Any]) -> list[str]:
    """If the registered SKILL.md is only a discover stub, copy the live champion body in."""
    notes: list[str] = []
    entry = asset_dir / str(meta.get("entry_file", "SKILL.md"))
    champ = _resolve_champion_path(asset_dir, meta)
    live = _find_live_skill_file(str(meta.get("name", asset_dir.name)))
    if entry.is_file() and entry.stat().st_size < 400 and live and live.is_file() and live.stat().st_size > entry.stat().st_size:
        entry.write_text(live.read_text(encoding="utf-8"), encoding="utf-8")
        notes.append(f"synced stub asset body from live skill file ({live})")
    if (champ is None or not champ.is_file()) and live and live.is_file():
        notes.append(f"source_path unreachable -> recommend using live skill file: {live}")
    return notes


def _find_live_skill_file(name: str) -> Path | None:
    for base in DEFAULT_DISCOVER_DIRS:
        cand = Path(str(base)).expanduser() / name / "SKILL.md"
        if cand.is_file():
            return cand
    return None


def _prep_asset(asset_dir: Path) -> list[str]:
    meta = parse_simple_mapping_yaml(asset_dir / "meta.yaml") if (asset_dir / "meta.yaml").is_file() else {}
    notes = _sync_stub_entry(asset_dir, meta) + _prune_placeholder_cases(asset_dir)
    req = asset_dir / "requirements.json"
    if req.is_file():
        try:
            if not json.loads(req.read_text(encoding="utf-8")).get("approved"):
                notes.append("behavior contract unapproved: review and approve draft (single human checkpoint)")
        except (OSError, ValueError):
            pass
    return notes


def cmd_prep(args: argparse.Namespace) -> int:
    asset_dir = workspace.ASSETS_DIR / args.name
    if not asset_dir.is_dir():
        print(f"Error: asset '{args.name}' not found ({workspace.ASSETS_DIR})", file=sys.stderr)
        return 1
    notes = _prep_asset(asset_dir)
    print(f"Pre-eval prep: {args.name}")
    for n in notes or ["Nothing to clean up"]:
        print(f"  - {n}")
    return 0


def _contract_fingerprint(asset):
    path = asset / "requirements.json"
    if not path.is_file():
        return ""
    try:
        _contract, context = load_contract(asset)
    except ContractError as exc:
        context = path.read_text(encoding="utf-8") + str(exc)
    return hashlib.sha256(context.encode("utf-8")).hexdigest()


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

    if _contract_fingerprint(asset_dir) != asset_state.get("contract_sha256", ""):
        reasons.append("requirements_changed")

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


def _walk_stage(command, args: argparse.Namespace) -> str:
    try:
        return "succeeded" if command(args) == 0 else "failed"
    except Exception as exc:
        print(f"Walk stage failed ({command.__name__}): {exc}", file=sys.stderr)
        return "failed"


def cmd_walk(args: argparse.Namespace) -> int:
    cfg = parse_simple_mapping_yaml(workspace.CONFIG_PATH)
    cli_name = workspace.resolve_default_cli(cfg, args.cli)
    model = getattr(args, "model", "") or str(cfg.get("default_model", "")).strip()
    effort = (getattr(args, "effort", "") or "").strip() or str(cfg.get("default_effort", "")).strip()
    stale_days = args.stale_days or int(cfg.get("stale_days", 14) or 14)
    holdout_stale_days = int(cfg.get("holdout_stale_days", 30) or 30)

    if not getattr(args, "no_discover", False):
        search_dirs = _discover_dirs_from_config(cfg)
        portfolio = analyze_portfolio(search_dirs, _registered_asset_metas())
        unreg = portfolio.get("unregistered") or []
        if unreg:
            added = _register_discovered_skills(unreg, dry_run=bool(args.dry_run))
            if added:
                prefix = "[dry-run] Would auto-register" if args.dry_run else "Auto-registered local skills"
                print(f"{prefix} ({len(added)}): {', '.join(added)}")
        collisions = portfolio.get("collisions") or []
        if collisions:
            high_cnt = sum(1 for c in collisions if c["severity"] == "high")
            print(f"Portfolio diagnostics: {len(collisions)} potential collision pair(s) ({high_cnt} high)")

    assets = iter_assets()
    if not assets:
        print(f"No registered assets ({workspace.ASSETS_DIR}).")
        return 0

    walk_state = _load_json_state(workspace.WALK_STATE_PATH)
    asset_states: dict[str, Any] = dict(walk_state.get("assets", {}))
    latest_radar_path, _ = _latest_radar_pattern()
    latest_radar_mtime = latest_radar_path.stat().st_mtime if latest_radar_path else 0.0

    plan: list[tuple[Path, dict[str, Any], list[str], str, str]] = []
    holdout_warnings: list[tuple[str, dict[str, Any]]] = []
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
        hh = _holdout_health(asset_dir, holdout_stale_days)
        if hh["status"] in ("missing", "empty", "thin", "stale"):
            holdout_warnings.append((asset_dir.name, hh))
        is_dirty = bool(reasons)
        plan.append((asset_dir, meta, reasons, src_hash, dev_hash))
        rows.append(
            [
                asset_dir.name,
                str(meta.get("kind", "unknown")),
                "yes" if is_dirty else "-",
                hh["summary"],
                ", ".join(reasons) if reasons else "unchanged",
            ]
        )

    dirty_items = [item for item in plan if item[2]]
    print(f"Walk: home={workspace.HOME_DIR} (cli={cli_name}, stale_days={stale_days}, mode={'all' if args.all else 'dirty-only'})")
    _print_table(["Asset", "Kind", "Walk", "holdout", "Reason"], rows)
    print(f"\nQueued: {len(dirty_items)} / {len(plan)}")

    if args.dry_run:
        print("[dry-run] Walk plan verified; skipped execution.")
        return 0

    run_id = _history_id()
    now_iso = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    walk_record = {
        "run_id": run_id, "started_at": now_iso, "status": "running",
        "cli": cli_name, "model": model, "effort": effort, "radar": "skipped",
        "assets": {
            asset_dir.name: {"status": "pending" if reasons else "skipped", "reasons": reasons}
            for asset_dir, _, reasons, _, _ in plan
        },
    }
    _write_history("walk", run_id, walk_record)

    if not args.skip_radar:
        print("\n=== Stage 1: Radar ===", flush=True)
        walk_record["radar"] = _walk_stage(
            cmd_radar, argparse.Namespace(cli=cli_name, model=model, effort=effort, topic="", dry_run=False)
        )

    briefing_rows: list[dict[str, str]] = []

    for asset_dir, _meta, reasons, src_hash, dev_hash in dirty_items:
        name = asset_dir.name
        print(f"\n=== Walk: {name} ({', '.join(reasons)}) ===", flush=True)
        item = walk_record["assets"][name]
        item["evolve"] = "skipped"
        if not args.arena_only:
            item["evolve"] = _walk_stage(cmd_evolve, argparse.Namespace(
                name=name, tracks=args.tracks, cli=cli_name, model=model, effort=effort,
                run_arena=False, dry_run=False, archive_existing=True,
            ))
        arena_args = argparse.Namespace(
            name=name, split="holdout", engine="cli", cli=cli_name, model=model, effort=effort,
            candidates="", provider="", dry_run=False,
        )
        item["arena"] = _walk_stage(arena_command.cmd_arena, arena_args)
        arena_id = getattr(arena_args, "arena_run_id", "")
        arena_record = {}
        if item["arena"] == "succeeded" and arena_id:
            item["arena_run_id"] = arena_id
            arena_record = _load_json_state(workspace.REPORTS_DIR / "history" / "arena" / f"{arena_id}.json")
        if item["arena"] == "succeeded" and (
            not arena_record or (arena_record.get("run_meta") or {}).get("error_count")
        ):
            item["arena"] = "failed"
        item["status"] = "failed" if "failed" in (item["evolve"], item["arena"]) else "succeeded"
        briefing_rows.append({
            "asset": name, "reasons": ", ".join(reasons),
            "verdict": arena_record.get("verdict", "Arena failed"),
            "promotion": arena_record.get("promotion", "-"),
        })
        if item["status"] == "succeeded":
            asset_states[name] = {
                "source_sha256": src_hash,
                "dev_sha256": dev_hash,
                "contract_sha256": _contract_fingerprint(asset_dir),
                "last_walk_at": now_iso,
            }
        _write_history("walk", run_id, walk_record)

    failed = walk_record["radar"] == "failed" or any(
        item["status"] == "failed" for item in walk_record["assets"].values()
    )
    walk_record["status"] = "failed" if failed else "succeeded"
    walk_record["finished_at"] = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    _write_history("walk", run_id, walk_record)

    walk_state["assets"] = asset_states
    walk_state["last_walk_at"] = now_iso
    _save_json_state(workspace.WALK_STATE_PATH, walk_state)

    workspace.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    briefing_path = workspace.REPORTS_DIR / f"walk-{dt.date.today().isoformat()}.md"
    lines = [
        f"# skill-walker Walk Briefing ({dt.date.today().isoformat()})",
        "",
        f"- Data home: `{workspace.HOME_DIR}`",
        f"- CLI: `{cli_name}`",
        f"- Queued: {len(dirty_items)} / {len(plan)}",
        "",
        "| Asset | Reason | Baseline Check | Promotion Decision |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for br in briefing_rows:
        lines.append(
            f"| `{br['asset']}` | {br['reasons']} | {br['verdict']} | {br['promotion']} |"
        )
    if not briefing_rows:
        lines.append("| (none) | unchanged | - | - |")
    if holdout_warnings:
        lines.extend([
            "",
            f"## Holdout Health Warnings (threshold: {holdout_stale_days}d / min 3 cases)",
            "",
        ])
        for w_name, w_hh in holdout_warnings:
            lines.append(f"- `{w_name}`: {w_hh['summary']}")
    briefing_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nSaved walk briefing: {briefing_path}")
    workspace._auto_refresh_dashboard()
    return 1 if failed else 0
