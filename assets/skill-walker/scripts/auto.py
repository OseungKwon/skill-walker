"""Coordinate a single asset's candidate generation, evaluation, and review."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from contracts import promotion_gate


def run_auto(
    *,
    name: str,
    asset_dir: Path,
    reports_dir: Path,
    walker_command: str,
    cli_name: str,
    model: str,
    effort: str,
    mode: str,
    tracks: str,
    dry_run: bool,
    skip_evolve: bool,
    skip_verify: bool,
    prepare_asset: Callable[[Path], list[str]],
    new_run_id: Callable[[], str],
    write_history: Callable[[str, str, dict[str, Any]], None],
    evolve: Callable[[argparse.Namespace], int],
    evaluate: Callable[[argparse.Namespace], int],
    verify: Callable[[argparse.Namespace], int],
    load_result: Callable[[Path], dict[str, Any]],
    evaluate_fast_gate: Callable[..., tuple[bool, str, list[str]]],
    decision: Callable[[dict[str, Any], str], tuple[bool, str, list[str]]],
    can_reuse: Callable[[dict[str, Any]], bool],
    render_improvement: Callable[[str, dict[str, Any], str], str],
    refresh_dashboard: Callable[[], None],
) -> int:
    print(f"Auto pipeline: {name} (mode={mode}, tracks={tracks}, cli={cli_name}, model={model or 'default'})")
    print("  Stages: 1) evolve -> 2) holdout Arena -> 3) verify eligible candidate -> 4) final summary")
    if dry_run:
        print("\n[dry-run] Pipeline plan verified; no CLI calls made.")
        return 0

    for _n in prepare_asset(asset_dir):
        print(f"  [prep] {_n}")

    run_id = new_run_id()
    now_iso = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    stage_seconds: dict[str, float] = {}
    auto_record: dict[str, Any] = {
        "run_id": run_id,
        "kind": "auto",
        "asset": name,
        "mode": mode,
        "tracks": tracks,
        "cli": cli_name,
        "model": model,
        "effort": effort,
        "started_at": now_iso,
        "status": "running",
        "stage_seconds": stage_seconds,
        "stages": {
            "evolve": "skipped" if skip_evolve else "pending",
            "arena": "pending",
            "verify": "skipped" if skip_verify else "pending",
        },
        "best_candidate": "",
        "verify_status": "SKIPPED",
        "promote_ok": False,
        "reason": "",
        "arena_run_id": "",
    }
    write_history("auto", run_id, auto_record)

    def _finish_auto(status: str, reason: str = "") -> None:
        auto_record["status"] = status
        if reason:
            auto_record["reason"] = reason
        auto_record["finished_at"] = dt.datetime.now().astimezone().isoformat(timespec="seconds")
        write_history("auto", run_id, auto_record)

    # Step 1: evolve (skip only when candidate already exists and caller passes --skip-evolve)
    if not skip_evolve:
        evolve_ns = argparse.Namespace(
            name=name,
            tracks=tracks,
            cli=cli_name,
            model=model,
            effort=effort,
            run_arena=False,
            dry_run=False,
            mode=mode,
            archive_existing=True,
        )
        stage_start = time.monotonic()
        try:
            rc = evolve(evolve_ns)
        except Exception as exc:
            stage_seconds["evolve"] = time.monotonic() - stage_start
            err_msg = str(exc)
            print(f"Error: exception during evolve: {err_msg}", file=sys.stderr)
            if "authentication required" in err_msg.lower():
                print("Hint: CLI authentication required. Check login status in your terminal.", file=sys.stderr)
            auto_record["stages"]["evolve"] = "failed"
            _finish_auto("failed", f"evolve error: {err_msg[:240]}")
            return 1
        stage_seconds["evolve"] = time.monotonic() - stage_start
        auto_record["stages"]["evolve"] = "succeeded" if rc == 0 else "failed"
        write_history("auto", run_id, auto_record)
        if rc != 0:
            _finish_auto("failed", "evolve failed")
            return rc

    # Step 2: holdout Arena
    arena_ns = argparse.Namespace(
        name=name,
        engine="cli",
        split="holdout",
        cli=cli_name,
        model=model,
        effort=effort,
        models="",
        candidates="",
        provider="",
        jobs=0,
        parallel=8,
        batch_judge=4,
        no_cache=False,
        cache_ttl_days=14,
        judge_cli="",
        judge_model="",
        judge_effort="",
        dry_run=False,
        no_judge=False,
        allow_tools=None,
    )
    report_path = reports_dir / f"{name}-holdout-{cli_name}-result.json"
    rep = load_result(report_path) if skip_evolve else {}
    reused = skip_evolve and can_reuse(rep)
    if reused:
        auto_record["stages"]["arena"] = "reused"
        auto_record["arena_run_id"] = rep["run_id"]
        print("  Reusing latest holdout scores with current verification evidence.")
    else:
        stage_start = time.monotonic()
        try:
            rc = evaluate(arena_ns)
        except Exception as exc:
            stage_seconds["holdout"] = time.monotonic() - stage_start
            err_msg = str(exc)
            print(f"Error: exception during holdout Arena: {err_msg}", file=sys.stderr)
            auto_record["stages"]["arena"] = "failed"
            _finish_auto("failed", f"holdout Arena error: {err_msg[:240]}")
            return 1
        stage_seconds["holdout"] = time.monotonic() - stage_start
        auto_record["stages"]["arena"] = "succeeded" if rc == 0 else "failed"
        auto_record["arena_run_id"] = str(getattr(arena_ns, "arena_run_id", "") or "")
        write_history("auto", run_id, auto_record)
        if rc != 0:
            _finish_auto("failed", "holdout Arena failed")
            return rc

        rep = load_result(report_path)
        if not auto_record["arena_run_id"] or rep.get("run_id") != auto_record["arena_run_id"]:
            print("Error: could not find report for this holdout Arena run.", file=sys.stderr)
            _finish_auto("failed", "holdout Arena report missing or mismatched")
            return 1
    by_id = {s["id"]: s for s in rep.get("summaries", []) if isinstance(s, dict)}
    champ_row = by_id.get("champion")
    challengers = [s for s in rep.get("summaries", []) if str(s.get("id", "")).startswith("challenger_")]
    if not challengers:
        auto_record["stages"]["verify"] = "skipped"
        print("\n[Summary] No challenger candidates to compare.")
        _finish_auto("succeeded", "no challenger candidates")
        return 0
    # Screen only conditions that a new independent review cannot change.
    blockers: dict[str, str] = {}
    for candidate in challengers:
        candidate_id = candidate["id"]
        if mode == "fast":
            ok, reason, _ = evaluate_fast_gate(champ_row, candidate)
            if not ok:
                blockers[candidate_id] = reason
        else:
            gate = promotion_gate({"status": "PASS", "reasons": []}, candidate, champ_row, "holdout")
            if not gate["eligible"]:
                blockers[candidate_id] = "; ".join(gate["reasons"])
    viable = [candidate for candidate in challengers if candidate["id"] not in blockers]
    eligible = [candidate for candidate in viable if decision(rep, candidate["id"])[0]] if reused else []
    best = max(eligible or viable or challengers, key=lambda s: (s.get("avg_score", 0.0), -s.get("prompt_chars", 0)))
    best_id = str(best["id"])
    auto_record["best_candidate"] = best_id

    # Step 3: automatic dev evidence extraction + verify (best candidate only)
    verify_status = "SKIPPED"
    if reused:
        auto_record["stages"]["verify"] = "skipped"
    elif not viable:
        auto_record["stages"]["verify"] = "skipped"
        print("  No challenger is eligible for promotion on holdout; skipping dev eval and independent verify.")
    elif not skip_verify:
        req_path = asset_dir / "requirements.json"
        if req_path.is_file():
            dev_ns = argparse.Namespace(
                name=name,
                engine="cli",
                split="dev",
                cli=cli_name,
                model=model,
                effort=effort,
                models="",
                candidates=best_id,
                provider="",
                jobs=0,
                parallel=8,
                batch_judge=4,
                no_cache=False,
                cache_ttl_days=14,
                judge_cli="",
                judge_model="",
                judge_effort="",
                dry_run=False,
                no_judge=False,
                allow_tools=None,
            )
            stage_start = time.monotonic()
            try:
                dev_rc = evaluate(dev_ns)
            except Exception as exc:
                print(f"Error: exception during dev Arena: {exc}", file=sys.stderr)
                dev_rc = 1
            finally:
                stage_seconds["dev"] = time.monotonic() - stage_start
            if dev_rc == 0:
                dev_rep_path = reports_dir / f"{name}-dev-{cli_name}-result.json"
                if dev_rep_path.is_file():
                    dev_rep = json.loads(dev_rep_path.read_text(encoding="utf-8"))
                    lines = [f"# {best_id} dev Arena output evidence\n"]
                    for r in dev_rep.get("details", []):
                        cid = r.get("case_id", "")
                        out = str(r.get("output", "")).strip()
                        if len(out) > 450:
                            out = out[:450].rstrip() + "..."
                        lines.append(f"## {cid} — {r.get('score', '')} (pass={r.get('pass', '')})\n{out}\n")
                    ev_path = asset_dir / "evidence" / best_id / "dev-arena-outputs.md"
                    ev_path.parent.mkdir(parents=True, exist_ok=True)
                    ev_path.write_text("\n".join(lines), encoding="utf-8")
                    verify_ns = argparse.Namespace(
                        name=name,
                        candidate=best_id,
                        evidence=[str(ev_path)],
                        from_arena=False,
                        init=False,
                        reviewer="",
                        dry_run=False,
                        cli=cli_name,
                        model=model,
                        effort=effort,
                    )
                    stage_start = time.monotonic()
                    try:
                        v_rc = verify(verify_ns)
                    except Exception as exc:
                        print(f"Error: exception during verify: {exc}", file=sys.stderr)
                        v_rc = 1
                    finally:
                        stage_seconds["verify"] = time.monotonic() - stage_start
                    verify_status = "PASS" if v_rc == 0 else "UNVERIFIED"
            auto_record["stages"]["verify"] = "succeeded" if verify_status == "PASS" else "failed"
        else:
            verify_status = "NO_CONTRACT"
            auto_record["stages"]["verify"] = "skipped"
    auto_record["verify_status"] = verify_status

    # Step 4: Single final decision card
    if not viable:
        ok, reason = False, blockers.get(best_id, "No eligible candidate")
    else:
        ok, reason, _badges = decision(rep, best_id)
    auto_record["promote_ok"] = bool(ok)
    _finish_auto("succeeded", reason)

    c_score = float(champ_row.get("avg_score", 0.0)) if champ_row else 0.0
    c_chars = int(champ_row.get("prompt_chars", 0)) if champ_row else 0
    b_score = float(best.get("avg_score", 0.0))
    b_chars = int(best.get("prompt_chars", 0))
    len_pct = ((b_chars - c_chars) / c_chars * 100.0) if c_chars > 0 else 0.0

    print("\n=== Auto Pipeline Summary (1 decision) ===")
    candidate_label = "Candidate" if viable else "Best seen"
    print(f"  {candidate_label:<10}: {best_id} (mode={mode}, verify={verify_status})")
    print(f"  Comparison: Champion {c_score:.1f} ({c_chars} chars) -> {best_id} {b_score:.1f} ({b_chars} chars, {len_pct:+.1f}%)")
    print(f"  Decision  : {reason}")
    if ok:
        print(f"  Apply cmd : {walker_command} promote {name} {best_id} --mode {mode} --apply")
    else:
        print(f"  Preview   : {walker_command} promote {name} {best_id} --mode {mode}")
    try:
        _imp = render_improvement(name, rep, best_id)
        if _imp:
            (reports_dir / f"{name}-improvement.md").write_text(_imp, encoding="utf-8")
            print("\n=== Improvement Details ===")
            print(_imp)
    except Exception as exc:  # report must never break the pipeline
        print(f"Note: failed to write improvement report: {exc}", file=sys.stderr)
    refresh_dashboard()
    return 0
