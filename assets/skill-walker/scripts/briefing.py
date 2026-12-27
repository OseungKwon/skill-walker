"""Build portfolio briefings, improvement reports, and Markdown section diffs."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
import webbrowser
import workspace
from arena_evaluation import DEFAULT_JOBS
from asset_commands import _discover_dirs_from_config, _registered_asset_metas
from dashboard import write_markdown_reports
from evolution import CRITIC_NO_ACTION, _parse_critic_report
from pathlib import Path
from portfolio import DEFAULT_USAGE_DAYS, analyze_portfolio, scan_skill_usage
from promotion import (
    _candidate_entries,
    _find_latest_holdout_report,
    _promotion_decision,
    _resolve_gate_mode,
)
from typing import Any
from workspace import (
    WALKER_CMD,
    WALKER_PATH,
    _dashboard_report,
    _load_json_state,
    _parse_yaml_list_field,
    _resolve_champion_path,
    iter_assets,
    parse_eval_cases_yaml,
    parse_simple_mapping_yaml,
)


def _short(text: str, limit: int = 90) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _build_improvement_report(asset: str, rep: dict[str, Any], cand_id: str) -> str:
    sums = {str(s.get("id")): s for s in rep.get("summaries", [])}
    champ, cand = sums.get("champion"), sums.get(cand_id)
    if not champ or not cand:
        return ""
    details = rep.get("details", [])
    by_case: dict[str, dict[str, dict[str, Any]]] = {}
    for d in details:
        by_case.setdefault(str(d.get("case_id")), {})[str(d.get("candidate"))] = d
    improved, regressed, same = [], [], []
    for cid, row in sorted(by_case.items()):
        a, b = row.get("champion"), row.get(cand_id)
        if not a or not b:
            continue
        delta = float(b.get("score", 0)) - float(a.get("score", 0))
        item = (cid, a, b, delta)
        (improved if delta > 0 else regressed if delta < 0 else same).append(item)

    def pct(new: float, old: float) -> str:
        return f"{(new - old) / old * 100:+.1f}%" if old else "-"

    lines = [f"# {asset} Improvement Report: champion -> {cand_id}", ""]
    lines.append("## Summary")
    gains = []
    if improved:
        gains.append(f"score improved on {len(improved)} case(s)")
    if cand["prompt_chars"] < champ["prompt_chars"]:
        gains.append(f"length {pct(cand['prompt_chars'], champ['prompt_chars'])}")
    if cand.get("avg_tokens", 0) < champ.get("avg_tokens", 0):
        gains.append(f"avg tokens {pct(cand['avg_tokens'], champ['avg_tokens'])}")
    lines.append(f"**{', '.join(gains) if gains else 'No meaningful improvement'}** (score {champ['avg_score']:.1f} -> {cand['avg_score']:.1f}, pass {champ['passed']}/{champ['total']} -> {cand['passed']}/{cand['total']})")
    lines += ["", "## What Improved (by case)"]
    if not improved:
        lines.append("- No cases improved")
    for cid, a, b, delta in improved:
        lines.append(f"- **{cid}** {a['score']} -> {b['score']} ({delta:+.0f}pt, {'FAIL->PASS' if (not a.get('pass') and b.get('pass')) else 'PASS kept'})")
        lines.append(f"  - Input: {_short(b.get('input', ''))}")
        lines.append(f"  - Before: {_short(a.get('reason', ''), 140)}")
        lines.append(f"  - Now: {_short(b.get('reason', ''), 140)}")
    if regressed:
        lines += ["", "## Regressed Cases (warning)"]
        for cid, a, b, delta in regressed:
            lines.append(f"- **{cid}** {a['score']} -> {b['score']} ({delta:+.0f}pt): {_short(b.get('reason', ''), 140)}")
    if same:
        lines += ["", f"## Unchanged: {', '.join(c for c, *_ in same)}"]
    lines += ["", "## Efficiency Delta", "| Metric | champion | " + cand_id + " | Delta |", "| :-- | --: | --: | --: |"]
    for label, key, fmt in (("Prompt length (chars)", "prompt_chars", "{:.0f}"), ("Avg tokens", "avg_tokens", "{:.0f}"), ("Avg latency (s)", "avg_latency", "{:.1f}"), ("Est. cost ($)", "total_cost_usd", "{:.4f}")):
        o, n = float(champ.get(key, 0) or 0), float(cand.get(key, 0) or 0)
        lines.append(f"| {label} | {fmt.format(o)} | {fmt.format(n)} | {pct(n, o)} |")
    removed = [x for x in rep.get("section_diffs", {}).get(cand_id, []) if x.get("status") == "removed"]
    added = [x for x in rep.get("section_diffs", {}).get(cand_id, []) if x.get("status") == "added"]
    if removed:
        lines += ["", "## Removed / Reorganized Sections (human check needed)"]
        lines.append(f"- {len(removed)} prior section(s) reorganized into {len(added)} new section(s)")
        for x in removed:
            lines.append(f"  - Removed/renamed: {x.get('heading')} ({x.get('champ_chars')} chars)")
    if abs(float(cand["avg_score"]) - float(champ["avg_score"])) < 1e-9:
        lines += ["", "> Note: scores are tied, so this change focuses on efficiency (length/tokens) while preserving required behavior. Consider adding harder eval cases if the suite is saturated."]
    gate = rep.get("promotion_gates", {}).get(cand_id, {})
    reqs = gate.get("requirements", [])
    if reqs:
        lines += ["", "## Required Behavior Contract"]
        for r in reqs:
            lines.append(f"- [{r.get('status')}] `{r.get('id')}`")
    return "\n".join(lines) + "\n"


def cmd_improve(args: argparse.Namespace) -> int:
    cfg = parse_simple_mapping_yaml(workspace.CONFIG_PATH)
    cli_name = workspace.resolve_default_cli(cfg, args.cli)
    path = workspace.REPORTS_DIR / f"{args.name}-{args.split}-{cli_name}-result.json"
    if not path.is_file():
        print(f"Error: Arena result not found ({path}). Run arena first.", file=sys.stderr)
        return 1
    rep = json.loads(path.read_text(encoding="utf-8"))
    cand = args.candidate or next((s["id"] for s in rep.get("summaries", []) if s["id"] not in ("champion", "bare")), "")
    text = _build_improvement_report(args.name, rep, cand)
    if not text:
        print("Error: Arena result must include both champion and candidate.", file=sys.stderr)
        return 1
    out = workspace.REPORTS_DIR / f"{args.name}-improvement.md"
    out.write_text(text, encoding="utf-8")
    print(text)
    print(f"Saved: {out}")
    return 0


def _representative_holdout(report: dict[str, Any]) -> bool:
    if report.get("split") != "holdout" or report.get("engine") != "cli":
        return False
    rows = {row.get("id"): row for row in report.get("summaries", [])}
    return all(rows.get(cid, {}).get("total", 0) > 0 for cid in ("champion", "bare"))


def _dashboard_decision(report, asset_dir, champion, candidates, contract, holdout, critic, critic_mtime):
    if not contract["approved"]:
        status = "contract" if contract["exists"] else "contract_missing"
        return status, "Human approval of required behavior contract is pending.", ""
    if not holdout.is_file():
        return "blind_spot", "No holdout eval suite registered.", ""
    if not report:
        if critic and critic.get("verdict") not in CRITIC_NO_ACTION:
            return "critic", critic.get("verdict_summary", ""), ""
        return "blind_spot", "Needs a holdout Arena run comparing Champion vs Bare.", ""

    rows = {row["id"]: row for row in report["summaries"]}
    if any(rows.get(cid, {}).get("errors") for cid in ("bare", "champion")):
        return "failed", "Execution errors occurred on Champion or Bare.", ""

    gates = report.get("promotion_gates") or {}
    challengers = sorted(
        (row for cid, row in rows.items() if cid.startswith("challenger_")),
        key=lambda row: row["avg_score"], reverse=True,
    )
    decisions = {}
    for row in challengers:
        cid = row["id"]
        if cid in candidates and champion:
            ok, reason, _badges = _promotion_decision(report, asset_dir, champion, candidates[cid], cid, "strict")
            if ok:
                return "promote", f"{cid} passed all strict gates · ready for human review", cid
            decisions[cid] = reason
    for cid, reason in decisions.items():
        if "Arena inputs changed" in reason or "binding" in reason:
            return "stale", "Evaluation inputs changed since the last Arena run.", cid

    if critic and critic.get("verdict") not in CRITIC_NO_ACTION:
        try:
            report_time = dt.datetime.fromisoformat(report["updated_at"]).timestamp()
        except (ValueError, KeyError):
            report_time = 0
        if critic_mtime >= report_time:
            return "critic", critic.get("verdict_summary", ""), ""

    for row in challengers:
        cid = row["id"]
        if row.get("errors") or row.get("passed", 0) < row["total"]:
            return "failed", f"{cid} · {row.get('passed', 0)}/{row['total']} passed", cid
        if not row.get("budget_verified") or not rows.get("champion", {}).get("budget_verified"):
            return "budget", f"{cid} · measured budget verification required", cid
        reason = decisions.get(cid, "")
        if "Contract FAIL" in reason:
            return "rework", f"{cid} · failed required behavior contract", cid
        if "Contract UNVERIFIED" in reason:
            return "verify", f"{cid} · independent verification required", cid
        break
    if str(report.get("verdict", "")).startswith("SLEEP-TEST WARNING"):
        return "sleep", report["verdict"], ""
    if not gates:
        return "legacy", "Legacy report lacks promotion gate metadata.", ""
    return "healthy", "No candidate currently recommended for promotion.", ""


def _decision_stage_for(triage_status: str) -> str:
    """Map granular triage statuses into 4 crisp operator decision stages."""
    if triage_status == "promote":
        return "action_ready"
    if triage_status in ("failed", "rework", "contract", "contract_missing", "verify", "budget", "sleep", "critic"):
        return "needs_attention"
    if triage_status in ("stale", "legacy", "blind_spot"):
        return "needs_eval"
    return "healthy"


def _compute_sleep_test(report: dict[str, Any] | None) -> dict[str, Any]:
    """Compute Bare-vs-Champion value signal for the dashboard."""
    if not report or report.get("split") != "holdout" or report.get("engine") != "cli":
        return {"status": "unmeasured", "delta": None, "champion": None, "bare": None}
    rows = {row.get("id"): row for row in (report.get("summaries") or []) if isinstance(row, dict)}
    champ = rows.get("champion")
    bare = rows.get("bare")
    if not champ or not bare or champ.get("errors") or bare.get("errors"):
        return {"status": "unmeasured", "delta": None, "champion": None, "bare": None}
    try:
        c_score = float(champ["avg_score"])
        b_score = float(bare["avg_score"])
    except (KeyError, TypeError, ValueError):
        return {"status": "unmeasured", "delta": None, "champion": None, "bare": None}
    delta = round(c_score - b_score, 2)
    if delta < 0:
        status = "underperforming"
    elif delta <= 2.0 or str(report.get("verdict", "")).startswith("SLEEP-TEST WARNING"):
        status = "near_bare"
    else:
        status = "valuable"
    return {"status": status, "delta": delta, "champion": round(c_score, 2), "bare": round(b_score, 2)}


def _build_asset_pipeline(
    meta_ok: bool,
    dev_count: int,
    holdout_exists: bool,
    candidates: list[str],
    latest_run: dict[str, Any] | None,
    triage_status: str,
    contract_info: dict[str, Any],
    gate_mode: str,
) -> list[dict[str, str]]:
    """Return 5-step lifecycle progress for an asset."""
    s1 = "done" if meta_ok else "pending"
    s2 = "done" if (holdout_exists and dev_count > 0) else ("warn" if (holdout_exists or dev_count > 0) else "pending")
    s3 = "done" if candidates else "pending"
    if latest_run:
        rows = {r.get("id"): r for r in (latest_run.get("summaries") or []) if isinstance(r, dict)}
        has_err = any(rows.get(cid, {}).get("errors") for cid in ("champion", "bare"))
        s4 = "fail" if has_err else ("warn" if triage_status in ("stale", "legacy", "failed") else "done")
    else:
        s4 = "pending"
    if triage_status == "promote":
        s5 = "done"
    elif triage_status in ("failed", "rework"):
        s5 = "fail"
    elif triage_status in ("contract", "contract_missing", "verify", "budget"):
        s5 = "warn" if gate_mode == "strict" else "pending"
    elif triage_status == "healthy" and latest_run:
        s5 = "done"
    else:
        s5 = "pending"
    return [
        {"key": "meta", "label": "Meta", "status": s1},
        {"key": "evals", "label": "Evals", "status": s2},
        {"key": "evolve", "label": "Candidates", "status": s3},
        {"key": "arena", "label": "Arena", "status": s4},
        {"key": "gate", "label": "Gate", "status": s5},
    ]


def _detect_schedule_status() -> dict[str, Any]:
    """Inspect local launchd/crontab for connected skill-walker automation schedules."""
    entries: list[dict[str, str]] = []
    launch_dir = Path.home() / "Library" / "LaunchAgents"
    if launch_dir.is_dir():
        for plist in sorted(launch_dir.glob("*.plist")):
            name_lower = plist.name.lower()
            if "skill-walker" in name_lower or "skill_walker" in name_lower:
                entries.append({"provider": "launchd", "name": plist.name, "detail": str(plist)})
    try:
        proc = subprocess.run(
            ["crontab", "-l"], capture_output=True, text=True, timeout=2, check=False,
        )
        if proc.returncode == 0:
            for line in proc.stdout.splitlines():
                stripped = line.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                if "walker.py" in stripped or "skill-walker" in stripped:
                    entries.append({"provider": "cron", "name": "crontab", "detail": stripped})
    except (OSError, subprocess.SubprocessError):
        pass
    return {
        "connected": len(entries) > 0,
        "provider": entries[0]["provider"] if entries else "",
        "entries": entries,
        "recommended_cron": f"0 9 * * 1-5 python3 {WALKER_PATH} walk",
    }


def _collect_dashboard_payload(
    initial_asset: str = "",
    base_dir: Path | None = None,
) -> tuple[dict[str, Any], set[str]]:
    """Collect all assets, reports, automation runs, radar, promotions, and schedule state."""
    current_files = sorted(
        workspace.REPORTS_DIR.glob("*-result.json"), key=lambda path: path.stat().st_mtime, reverse=True,
    )
    history_files = sorted((workspace.REPORTS_DIR / "history" / "arena").glob("*.json"), reverse=True)
    result_files = current_files + history_files
    asset_dirs = iter_assets()

    reports: list[dict[str, Any]] = []
    seen_runs: set[str] = set()
    for rf in result_files:
        raw = _load_json_state(rf)
        if not raw.get("asset") or not raw.get("summaries"):
            continue
        run_id = raw.get("run_id")
        if run_id and run_id in seen_runs:
            continue
        if run_id:
            seen_runs.add(run_id)
        data = _dashboard_report(raw)
        data["report_file"] = f"{run_id}.json" if run_id else rf.name
        data["updated_at"] = data.get("generated_at") or dt.datetime.fromtimestamp(
            rf.stat().st_mtime
        ).isoformat(timespec="minutes")
        data["model"] = data.get("resolved_model") or data.get("model") or ""
        data["diffs"] = data.get("diffs", {}) if run_id else {}
        data["case_count"] = (data.get("run_meta") or {}).get("case_count") or max(
            (row.get("total", 0) for row in data["summaries"]), default=0,
        )
        reports.append(data)

    def evaluation_time(report: dict[str, Any]) -> float:
        try:
            return dt.datetime.fromisoformat(report["updated_at"]).timestamp()
        except ValueError:
            return 0.0

    reports.sort(key=evaluation_time, reverse=True)

    assets: list[dict[str, Any]] = []
    seen_assets: set[str] = set()
    for asset_dir in asset_dirs:
        meta_path = asset_dir / "meta.yaml"
        meta = parse_simple_mapping_yaml(meta_path)
        name = str(meta.get("name") or asset_dir.name).strip()
        seen_assets.add(name)
        gate_mode = _resolve_gate_mode(meta, "", default="strict")

        champ_path = _resolve_champion_path(asset_dir, meta)
        champ_chars = 0
        champ_lines = 0
        if champ_path is not None and champ_path.is_file():
            champ_text = champ_path.read_text(encoding="utf-8", errors="ignore")
            champ_chars = len(champ_text)
            champ_lines = len(champ_text.splitlines())

        dev_count = len(parse_eval_cases_yaml(asset_dir / "evals" / "dev.yaml"))
        holdout_path = asset_dir / "evals" / "holdout.yaml"
        holdout_exists = holdout_path.is_file()
        candidates = _candidate_entries(asset_dir)

        critic: dict[str, Any] | None = None
        critic_mtime = 0.0
        if workspace.REPORTS_DIR.exists():
            critic_files = sorted(
                workspace.REPORTS_DIR.glob(f"{name}-critic-*.md"),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            if critic_files:
                critic_mtime = critic_files[0].stat().st_mtime
                critic = _parse_critic_report(critic_files[0])

        run_indices = [i for i, report in enumerate(reports) if report["asset"] == name]
        representative = next((
            i for i in run_indices
            if _representative_holdout(reports[i])
        ), None)
        latest_run = reports[representative] if representative is not None else None
        if representative is not None:
            run_indices.remove(representative)
            run_indices.insert(0, representative)

        contract_info: dict[str, Any] = {
            "exists": False,
            "approved": False,
            "approved_by": "",
            "requirement_count": 0,
        }
        req_file = asset_dir / "requirements.json"
        if req_file.is_file():
            contract_info["exists"] = True
            try:
                raw_req = json.loads(req_file.read_text(encoding="utf-8"))
                if isinstance(raw_req, dict):
                    contract_info["approved"] = raw_req.get("approved") is True
                    contract_info["approved_by"] = str(raw_req.get("approved_by", "")).strip()
                    reqs = raw_req.get("requirements", [])
                    contract_info["requirement_count"] = len(reqs) if isinstance(reqs, list) else 0
            except (OSError, json.JSONDecodeError):
                pass

        decision_path = _find_latest_holdout_report(name)
        decision_report = _load_json_state(decision_path) if decision_path is not None else None
        triage_status, triage_reason, review_candidate = _dashboard_decision(
            decision_report, asset_dir, champ_path, candidates, contract_info,
            holdout_path, critic, critic_mtime,
        )

        fast_gate: dict[str, Any] = {"eligible": False, "candidate": "", "reason": "", "badges": []}
        if decision_report and champ_path:
            ranked = sorted(
                (row for row in decision_report.get("summaries", []) if row.get("id") in candidates),
                key=lambda row: (row.get("avg_score", 0.0), -row.get("prompt_chars", 0)),
                reverse=True,
            )
            for row in ranked:
                cid = row["id"]
                ok, reason, badges = _promotion_decision(
                    decision_report, asset_dir, champ_path, candidates[cid], cid, "fast",
                )
                if ok or not fast_gate["candidate"]:
                    fast_gate = {"eligible": ok, "candidate": cid, "reason": reason, "badges": badges}
                if ok:
                    if gate_mode == "fast":
                        triage_status, triage_reason, review_candidate = (
                            "promote", f"{cid} · eligible in fast mode", cid,
                        )
                    break
            if gate_mode == "fast" and not fast_gate["eligible"] and triage_status == "promote":
                triage_status, triage_reason, review_candidate = "healthy", fast_gate["reason"], ""

        sleep_test = _compute_sleep_test(latest_run)
        pipeline = _build_asset_pipeline(
            meta_ok=meta_path.is_file(),
            dev_count=dev_count,
            holdout_exists=holdout_exists,
            candidates=list(candidates),
            latest_run=latest_run,
            triage_status=triage_status,
            contract_info=contract_info,
            gate_mode=gate_mode,
        )

        assets.append(
            {
                "name": name,
                "kind": str(meta.get("kind", "skill")).strip(),
                "gate_mode": gate_mode,
                "description": str(meta.get("description", "")).strip(),
                "source_path": str(meta.get("source_path", "")).strip(),
                "north_star": str(meta.get("north_star", "")).strip(),
                "non_goals": _parse_yaml_list_field(meta_path, "non_goals"),
                "constraints": meta.get("constraints", {}) if isinstance(meta.get("constraints"), dict) else {},
                "last_verified": str(meta.get("last_verified", "")).strip(),
                "champion_chars": champ_chars,
                "champion_lines": champ_lines,
                "dev_count": dev_count,
                "holdout_count": latest_run["case_count"] if latest_run else None,
                "holdout_exists": holdout_exists,
                "candidates": list(candidates),
                "representative": representative,
                "review_candidate": review_candidate,
                "contract": contract_info,
                "critic": critic,
                "run_indices": run_indices,
                "triage_status": triage_status,
                "triage_reason": triage_reason,
                "decision_stage": _decision_stage_for(triage_status),
                "fast_gate": fast_gate,
                "sleep_test": sleep_test,
                "pipeline": pipeline,
            }
        )

    for rep in reports:
        rname = str(rep.get("asset", "")).strip()
        if not rname or rname in seen_assets:
            continue
        seen_assets.add(rname)
        related = [i for i, report in enumerate(reports) if report["asset"] == rname]
        representative = next((i for i in related if _representative_holdout(reports[i])), None)
        latest_run = reports[representative] if representative is not None else None
        assets.append(
            {
                "name": rname,
                "kind": "skill",
                "gate_mode": "strict",
                "description": "",
                "source_path": "",
                "north_star": "",
                "non_goals": [],
                "constraints": {},
                "last_verified": "",
                "champion_chars": 0,
                "champion_lines": 0,
                "dev_count": 0,
                "holdout_count": latest_run["case_count"] if latest_run is not None else None,
                "holdout_exists": None,
                "candidates": [],
                "critic": None,
                "representative": representative,
                "review_candidate": "",
                "contract": {"exists": False, "approved": False, "approved_by": "", "requirement_count": 0},
                "run_indices": related,
                "triage_status": "archived",
                "triage_reason": "Registered asset directory not found.",
                "decision_stage": "healthy",
                "fast_gate": {"eligible": False, "candidate": "", "reason": "", "badges": []},
                "sleep_test": _compute_sleep_test(latest_run),
                "pipeline": [],
            }
        )

    previews: set[str] = set()
    resolved_base = (base_dir or workspace.REPORTS_DIR).resolve()
    for rep in reports:
        for d in rep.get("details") or []:
            if not isinstance(d, dict) or not isinstance(d.get("artifacts"), dict):
                continue
            for _aname, rec in d["artifacts"].items():
                if not isinstance(rec, dict) or not rec.get("path"):
                    continue
                try:
                    ap = Path(str(rec["path"])).expanduser().resolve()
                    if ap.is_file() and ap.is_relative_to(resolved_base):
                        rel = ap.relative_to(resolved_base).as_posix()
                        rec["rel_url"] = rel
                        previews.add(rel)
                except (OSError, ValueError):
                    pass

    walks = [
        record for path in sorted((workspace.REPORTS_DIR / "history" / "walk").glob("*.json"), reverse=True)[:30]
        if (record := _load_json_state(path))
    ]
    autos = [
        record for path in sorted((workspace.REPORTS_DIR / "history" / "auto").glob("*.json"), reverse=True)[:30]
        if (record := _load_json_state(path))
    ]
    radar = _load_json_state(workspace.RADAR_STATE_PATH)
    latest_radar = {key: radar.get(key) for key in ("last_radar_at", "last_pattern_file", "cli")}
    promotions = [
        event for path in sorted((workspace.REPORTS_DIR / "history" / "promotion").glob("*.json"))
        if (event := _load_json_state(path))
    ]
    schedule = _detect_schedule_status()
    cfg = parse_simple_mapping_yaml(workspace.CONFIG_PATH)
    judge_cfg = cfg.get("judge") if isinstance(cfg.get("judge"), dict) else {}
    raw_default_cli = str(cfg.get("default_cli") or "auto").strip().lower()
    resolved_cli = workspace.resolve_default_cli(cfg)
    default_cli_display = f"auto → {resolved_cli}" if raw_default_cli in ("", "auto") else resolved_cli
    default_model = str(cfg.get("default_model") or "").strip()
    default_effort = str(cfg.get("default_effort") or "").strip()
    config_summary = {
        "default_cli": default_cli_display,
        "default_model": default_model or "CLI default",
        "default_effort": default_effort or "default",
        "judge_cli": str(judge_cfg.get("cli") or "").strip() or resolved_cli,
        "judge_model": str(judge_cfg.get("model") or "").strip() or default_model or "same as generator",
        "judge_effort": str(judge_cfg.get("effort") or "").strip() or "low",
        "default_jobs": int(cfg.get("default_jobs") or DEFAULT_JOBS),
        "stale_days": int(cfg.get("stale_days") or 14),
    }
    portfolio = analyze_portfolio(_discover_dirs_from_config(cfg), _registered_asset_metas())
    try:
        usage_days = max(1, int(cfg.get("usage_days") or DEFAULT_USAGE_DAYS))
    except (TypeError, ValueError):
        usage_days = DEFAULT_USAGE_DAYS
    tracked_names = [
        str(a["name"]) for a in assets
        if a.get("name") and a.get("triage_status") != "archived"
    ]
    usage = scan_skill_usage(tracked_names, days=usage_days)
    payload = {
        "home": str(workspace.HOME_DIR),
        "initial_asset": initial_asset,
        "walker_script": str(WALKER_PATH),
        "config": config_summary,
        "assets": assets,
        "reports": reports,
        "walks": walks,
        "autos": autos,
        "radar": latest_radar,
        "promotions": promotions,
        "schedule": schedule,
        "portfolio": portfolio,
        "usage": usage,
    }
    return payload, previews


def cmd_view(args: argparse.Namespace) -> int:
    initial_asset = (args.name or "").strip()
    out_path = Path(args.output).expanduser().resolve() if args.output else (workspace.REPORTS_DIR / "BRIEFING.md")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload, _previews = _collect_dashboard_payload(initial_asset=initial_asset, base_dir=out_path.parent)
    if not payload["reports"] and not payload["assets"]:
        print(
            f"No Arena reports or registered assets in {workspace.HOME_DIR}. "
            f"Run '{WALKER_CMD} discover --register' or '{WALKER_CMD} init <name>' first.",
            file=sys.stderr,
        )
        return 1

    briefing_path, asset_paths = write_markdown_reports(
        payload,
        workspace.REPORTS_DIR,
        output_path=out_path,
    )
    target_path = asset_paths.get(initial_asset, briefing_path) if initial_asset else briefing_path
    if initial_asset and initial_asset not in asset_paths:
        print(f"Warning: asset '{initial_asset}' not found; showing full briefing.", file=sys.stderr)

    print(
        f"Generated briefing: {briefing_path} ({len(payload['assets'])} assets, {len(payload['reports'])} reports)"
    )
    if initial_asset and initial_asset in asset_paths:
        print(f"Asset report: {target_path}")
    if getattr(args, "print_md", False):
        print("")
        print(target_path.read_text(encoding="utf-8"))
    elif args.open:
        webbrowser.open(target_path.as_uri())
        print("Opened in default app.")
    return 0
