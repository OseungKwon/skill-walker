"""Bind saved evaluation scores to current inputs and verification evidence."""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import hashlib
import json
import re
import shutil
import sys
import workspace
from contracts import check_contract, gates_markdown, promotion_gate
from packages import MANIFEST, bundle_files, bundle_hashes, install_bundle
from pathlib import Path
from typing import Any
from workspace import (
    WALKER_CMD,
    _file_sha256,
    _history_id,
    _load_json_state,
    _resolve_champion_path,
    _write_history,
    parse_eval_cases_yaml,
    parse_simple_mapping_yaml,
)


def _promotion_inputs(asset: Path, suite: Path) -> dict[str, str]:
    """Fingerprint the suite and local evaluation settings without exposing case text."""
    cfg = parse_simple_mapping_yaml(workspace.CONFIG_PATH)
    settings = {key: value for key, value in cfg.items()
                if key in ("judge", "budget") or key.startswith(("judge_", "default_"))}
    settings.pop("default_jobs", None)
    return {
        "suite": _file_sha256(suite),
        "meta": _file_sha256(asset / "meta.yaml"),
        "settings": hashlib.sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest(),
        "pricing": _file_sha256(workspace.PRICING_PATH),
    }


def _find_latest_holdout_report(asset_name: str) -> Path | None:
    if not workspace.REPORTS_DIR.exists():
        return None
    matches = sorted(
        workspace.REPORTS_DIR.glob(f"{asset_name}-holdout-*-result.json"),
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


def _resolve_gate_mode(meta: dict[str, Any], explicit_mode: str = "", default: str = "strict") -> str:
    mode = (explicit_mode or "").strip().lower()
    if mode in ("fast", "strict"):
        return mode
    meta_mode = str(meta.get("mode", "")).strip().lower()
    if meta_mode in ("fast", "strict"):
        return meta_mode
    return default


def _evaluate_fast_gate(
    champ_row: dict[str, Any] | None,
    cand_row: dict[str, Any] | None,
    contract_status: str = "UNVERIFIED",
) -> tuple[bool, str, list[str]]:
    """Lightweight personal-skill gate: require clean holdout parity/gain; report soft warnings."""
    badges: list[str] = []
    if not champ_row or not cand_row:
        return False, "Missing Champion or candidate holdout scorecard", badges
    total = int(cand_row.get("total", 0) or 0)
    passed = int(cand_row.get("passed", 0) or 0)
    errors = int(cand_row.get("errors", 0) or 0)
    if total <= 0:
        return False, "Holdout report has 0 evaluated cases", badges
    if errors > 0:
        return False, f"Candidate had {errors} execution error(s)", badges
    if passed < total:
        return False, f"Candidate passed {passed}/{total} holdout cases (regression)", badges
    c_score = float(champ_row.get("avg_score", 0.0) or 0.0)
    t_score = float(cand_row.get("avg_score", 0.0) or 0.0)
    c_chars = int(champ_row.get("prompt_chars", 0) or 0)
    t_chars = int(cand_row.get("prompt_chars", 0) or 0)
    if t_score < c_score:
        return False, f"Score regression ({t_score:.1f} < Champion {c_score:.1f})", badges
    if t_score == c_score and c_chars > 0 and t_chars > c_chars:
        return False, f"No score gain and longer prompt ({t_chars} > {c_chars} chars)", badges
    if not cand_row.get("budget_verified", False) or not champ_row.get("budget_verified", False):
        badges.append("estimated budget counters")
    if contract_status != "PASS":
        badges.append(f"contract {contract_status}")
    if total < 5:
        badges.append(f"small holdout sample ({total})")
    reason = "PASS (fast mode: no holdout regression or errors)"
    if badges:
        reason += " · warnings: " + ", ".join(badges)
    return True, reason, badges


def _promotion_decision(report, asset, champion, candidate, candidate_id, mode, *, contract_check=None):
    """Re-evaluate saved scores against current inputs and independent evidence."""
    if report.get("asset") != asset.name or report.get("split") != "holdout":
        return False, "No current gated holdout Arena report", []
    engine = report.get("engine")
    if engine not in (None, "cli", "cli-matrix"):
        return False, "A CLI holdout Arena is required", []
    evidence = report.get("evaluation") or {}
    binding = evidence.get("promotion_inputs")
    if binding is not None:
        suite = asset / "evals" / "holdout.yaml"
        bundles = evidence.get("bundles", {})
        if (evidence.get("inputs_changed") or not suite.is_file()
                or binding != _promotion_inputs(asset, suite)
                or bundles.get("champion") != bundle_hashes(champion)
                or bundles.get(candidate_id) != bundle_hashes(candidate)):
            return False, "Arena inputs changed; rerun Arena", []
    elif evidence.get("suite_stat"):
        suite = asset / "evals" / "holdout.yaml"
        bundles = evidence.get("bundles", {})
        if (not suite.is_file()
                or evidence["suite_stat"] != [suite.stat().st_mtime_ns, suite.stat().st_size]
                or bundles.get("champion") != bundle_hashes(champion)
                or bundles.get(candidate_id) != bundle_hashes(candidate)):
            return False, "Arena inputs changed; rerun Arena", []
        suite_data = json.dumps(parse_eval_cases_yaml(suite), ensure_ascii=False, sort_keys=True).encode("utf-8")
        if evidence.get("suite_sha256") != hashlib.sha256(suite_data).hexdigest():
            return False, "Arena inputs changed; rerun Arena", []

    check = contract_check if contract_check is not None else check_contract(asset, candidate, champion)
    rows = {(r.get("target"), r["id"]): r for r in report.get("summaries", []) if isinstance(r, dict)}
    reason = "Missing Champion or candidate holdout scorecard"
    badges = []
    for (target, cid), row in rows.items():
        if cid != candidate_id:
            continue
        champion_row = rows.get((target, "champion"))
        if mode == "fast":
            if binding is None and not evidence.get("suite_stat"):
                return False, "Arena input binding missing; rerun Arena", []
            ok, reason, badges = _evaluate_fast_gate(champion_row, row, check["status"])
            if ok:
                return ok, reason, badges
            continue
        fresh = promotion_gate(check, row, champion_row, "holdout")
        key = f"{target}/{cid}" if target else cid
        recorded = (report.get("promotion_gates") or {}).get(key, {})
        if not fresh["eligible"]:
            reason = "; ".join(fresh["reasons"])
            continue
        if not fresh["snapshot"] or recorded.get("snapshot") != fresh["snapshot"]:
            reason = "Arena input binding missing or stale; rerun Arena"
            continue
        if binding is not None or (
            recorded.get("eligible") is True and recorded.get("review_sha256") == fresh["review_sha256"]
        ):
            return True, "PASS (current verified evidence + matching gated holdout Arena)", []
        reason = "Legacy Arena binding cannot refresh independent evidence; rerun Arena"
    return False, reason, badges


def _candidate_entries(asset: Path) -> dict[str, Path]:
    directory = asset / "candidates"
    entries = {p.stem: p for p in sorted(directory.glob("challenger_*.md"))}
    entries.update({p.parent.name: p for p in sorted(directory.glob("challenger_*/SKILL.md"))})
    return entries


def cmd_promote(args: argparse.Namespace) -> int:
    asset_dir = workspace.ASSETS_DIR / args.name
    if not asset_dir.is_dir():
        print(f"Error: asset '{args.name}' not found ({workspace.ASSETS_DIR})", file=sys.stderr)
        return 1

    meta_path = asset_dir / "meta.yaml"
    if not meta_path.exists():
        print(f"Error: missing {meta_path}", file=sys.stderr)
        return 1
    meta = parse_simple_mapping_yaml(meta_path)

    champion_path = _resolve_champion_path(asset_dir, meta)
    if champion_path is None:
        print(f"Error: Champion file not found for '{args.name}'", file=sys.stderr)
        return 1

    raw_cand = args.candidate.strip()
    if not re.fullmatch(r"challenger_[a-z0-9_-]+(?:\.md)?", raw_cand):
        print("Error: expected a local challenger_<name> candidate", file=sys.stderr)
        return 1
    cand_name = raw_cand if raw_cand.endswith(".md") else f"{raw_cand}.md"
    cand_id = cand_name[:-3]
    cand_path = asset_dir / "candidates" / cand_name
    package_entry = asset_dir / "candidates" / cand_id / "SKILL.md"
    if package_entry.is_file():
        cand_path = package_entry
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

    print(f"Promotion preview: {args.name} <- {cand_id}")
    print(f"  Champion : {champion_path} ({champ_lines} lines / {champ_chars} chars)")
    print(
        f"  Candidate: {cand_path} ({cand_lines} lines / {cand_chars} chars, {delta_pct:+.1f}%)"
    )

    mode = _resolve_gate_mode(meta, getattr(args, "mode", ""), default="strict")
    contract_check = check_contract(asset_dir, cand_path, champion_path)
    apply_allowed = False
    gate_reason = "No current gated holdout Arena report"
    latest_report = _find_latest_holdout_report(args.name)
    if latest_report is not None:
        try:
            rep = json.loads(latest_report.read_text(encoding="utf-8"))
            by_id = {s["id"]: s for s in rep.get("summaries", []) if isinstance(s, dict)}
            c_sum = by_id.get("champion")
            t_sum = by_id.get(cand_id)
            print(f"  Mode     : {mode}")
            print(f"  Report   : {latest_report.name}")
            if c_sum and t_sum:
                print(
                    f"  Score    : Champion {c_sum.get('avg_score', 0):.1f} ({c_sum.get('passed', 0)}/{c_sum.get('total', 0)})"
                    f" vs {cand_id} {t_sum.get('avg_score', 0):.1f} ({t_sum.get('passed', 0)}/{t_sum.get('total', 0)})"
                )
            if rep.get("promotion"):
                print(f"  Decision : {rep['promotion']}")
            apply_allowed, gate_reason, _badges = _promotion_decision(
                rep, asset_dir, champion_path, cand_path, cand_id, mode, contract_check=contract_check,
            )
        except (OSError, json.JSONDecodeError, KeyError, TypeError):
            print(f"  Report   : {latest_report.name} (parse error)")
    else:
        print("  Report   : none (run arena --split holdout first)")

    print(f"  gate      : {gate_reason}")
    print(gates_markdown({cand_id: contract_check | {"eligible": apply_allowed}}))

    before_files = bundle_files(champion_path)
    after_files = bundle_files(cand_path)
    # Legacy single-file candidates may use challenger_a.md as their filename.
    if MANIFEST not in after_files:
        after_files = {champion_path.name: cand_path.read_bytes()}
    diff_lines = []
    for name in sorted(set(before_files) | set(after_files)):
        diff_lines.extend(difflib.unified_diff(
            before_files.get(name, b"").decode("utf-8", "replace").splitlines(keepends=True),
            after_files.get(name, b"").decode("utf-8", "replace").splitlines(keepends=True),
            fromfile=f"champion/{name}", tofile=f"{cand_id}/{name}", n=2))
    print("\n--- Changes (unified diff) ---")
    max_lines = len(diff_lines) if args.full_diff else 80
    for line in diff_lines[:max_lines]:
        print(line, end="" if line.endswith("\n") else "\n")
    if not args.full_diff and len(diff_lines) > max_lines:
        print(f"... ({len(diff_lines) - max_lines} more lines; use --full-diff to view all)")

    if not args.apply:
        mode_flag = f" --mode {mode}" if mode == "fast" else ""
        print("\n[preview] No files were modified.")
        print(
            f"Back up and apply: {WALKER_CMD} promote {args.name} {cand_id}{mode_flag} --apply"
        )
        return 0

    if apply_allowed:
        current_report = _find_latest_holdout_report(args.name)
        current_check = check_contract(asset_dir, cand_path, champion_path)
        if current_report != latest_report or _load_json_state(current_report) != rep or current_check != contract_check:
            apply_allowed = False
            gate_reason = "Inputs or evidence changed during preview; rerun promote"
        else:
            apply_allowed, gate_reason, _badges = _promotion_decision(
                rep, asset_dir, champion_path, cand_path, cand_id, mode, contract_check=current_check,
            )
    if not apply_allowed:
        print(f"\n[blocked] Promotion denied: {gate_reason}", file=sys.stderr)
        return 2

    timestamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_dir = workspace.BACKUPS_DIR / args.name
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup_path = backup_dir / f"{timestamp}-{champion_path.name}"
    shutil.copy2(champion_path, backup_path)
    if (cand_path.parent / MANIFEST).is_file():
        package_backup = backup_dir / f"{timestamp}-package"
        install_bundle(cand_path, champion_path, package_backup)
    else:
        if (champion_path.parent / MANIFEST).exists():
            raise ValueError("A packaged Champion requires a packaged challenger")
        champion_path.write_text(cand_text, encoding="utf-8")
    _update_last_verified(meta_path, dt.date.today().isoformat())
    event_id = _history_id()
    _write_history("promotion", event_id, {
        "run_id": event_id,
        "generated_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "asset": args.name, "candidate": cand_id,
        "arena_run_id": rep.get("run_id"),
        "before": contract_check["snapshot"].get("champion_bundle_sha256"),
        "after": bundle_hashes(champion_path),
    })
    workspace._auto_refresh_dashboard()

    print(f"\n[promoted] Applied {cand_id} -> {champion_path}")
    print(f"  Backup   : {backup_path}")
    if (cand_path.parent / MANIFEST).is_file():
        print(f"  Pkg backup: {package_backup} (restore.json lists added files to remove)")
    else:
        print(f'  Rollback : cp "{backup_path}" "{champion_path}"')
    return 0
