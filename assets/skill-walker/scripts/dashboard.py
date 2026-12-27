"""Concise, conversation-first Markdown briefing and per-asset report renderer for skill-walker."""

from __future__ import annotations

import datetime as dt
import os
import re
from pathlib import Path
from typing import Any


_STATUS_LABEL: dict[str, tuple[str, int, str]] = {
    "promote":          ("Ready to promote", 0, "action_ready"),
    "verify":           ("Needs verification", 1, "needs_attention"),
    "failed":           ("Candidate failed", 2, "needs_attention"),
    "rework":           ("Contract failed", 3, "needs_attention"),
    "sleep":            ("Near baseline (trim/retire)", 4, "needs_attention"),
    "critic":           ("Review design critique", 5, "needs_attention"),
    "contract":         ("Contract approval pending", 6, "needs_attention"),
    "contract_missing": ("Contract missing", 7, "needs_attention"),
    "budget":           ("Budget unverified", 8, "needs_attention"),
    "stale":            ("Needs re-evaluation", 9, "needs_eval"),
    "legacy":           ("Needs re-evaluation", 10, "needs_eval"),
    "blind_spot":       ("Not evaluated", 11, "needs_eval"),
    "healthy":          ("Healthy", 12, "healthy"),
    "archived":         ("Archived", 13, "healthy"),
}

_VERSION_LABELS: dict[str, str] = {
    "bare": "No skill (Bare)",
    "champion": "Current (Champion)",
    "challenger_a": "Track A (Incremental)",
    "challenger_b": "Track B (Redesign)",
}

_GATE_LABEL: dict[str, str] = {
    "PASS": "PASS",
    "FAIL": "FAIL",
    "UNVERIFIED": "UNVERIFIED",
}

_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}


def _vlabel(cid: str) -> str:
    return _VERSION_LABELS.get(cid, cid or "-")


def _vshort(cid: str) -> str:
    return {
        "challenger_a": "Track A",
        "challenger_b": "Track B",
        "champion": "Champion",
        "bare": "Bare",
    }.get(cid, cid or "-")


def _status_info(asset: dict[str, Any], rep: dict[str, Any] | None = None) -> tuple[str, int, str]:
    raw = str(asset.get("triage_status", "healthy"))
    if rep is None and raw in ("contract_missing", "contract", "blind_spot"):
        sub = "contract pending" if raw == "contract" else ""
        label = f"Not evaluated ({sub})" if sub else "Not evaluated"
        return (label, 11, "needs_eval")
    return _STATUS_LABEL.get(raw, ("Healthy", 12, "healthy"))


def _stage_for(asset: dict[str, Any]) -> str:
    return str(asset.get("decision_stage") or _status_info(asset)[2])


def _fmt_num(value: Any, digits: int = 1) -> str:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return "—"
    if num == int(num) and digits <= 1:
        return f"{int(num)}" if digits == 0 else f"{num:.1f}"
    return f"{num:.{digits}f}"


def _fmt_delta(value: Any, unit: str = "pt") -> str:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return "—"
    sign = "+" if num > 0 else ""
    return f"{sign}{num:.1f}{unit}"


def _date_short(value: Any) -> str:
    s = str(value or "").replace("T", " ").strip()
    return s[:16] if s else "never"


def _esc_cell(text: Any) -> str:
    return str(text or "").replace("|", "\\|").replace("\n", " ").strip()


def _humanize_reason(msg: Any) -> str:
    s = str(msg or "").strip()
    if not s:
        return ""
    if re.search(r"\[Errno 2\].*verification/|No such file.*verification", s, re.I):
        return "Independent verification record is missing"
    if re.search(r"stale or has no matching input snapshot", s, re.I):
        return "Candidate changed; refresh verification record"
    if re.search(r"Actual behavior / artifacts have not been verified", s, re.I):
        return "Actual output artifacts have not been verified yet"
    if re.search(r"Contract UNVERIFIED", s, re.I):
        return "Required behavior verification evidence is needed"
    if re.search(r"Contract FAIL", s, re.I):
        return "Failed required behavior contract"
    if re.search(r"Every Arena case must pass", s, re.I):
        return "One or more holdout eval cases failed"
    if re.search(r"No qualifying quality/compression improvement", s, re.I):
        return "Insufficient score or compression gain over Champion"
    if re.search(r"budget", s, re.I) and re.search(r"unverified|missing|estimated", s, re.I):
        return "Measured token/turn budget verification required"
    if re.search(r"latency", s, re.I):
        return "Latency exceeded allowed threshold"
    if re.search(r"legacy/score-only", s, re.I):
        return "Legacy report format; re-evaluation required"
    if re.search(r"No evidence", s, re.I):
        return "No verified evidence files attached"
    return s


def _summary_for(report: dict[str, Any] | None, cid: str) -> dict[str, Any] | None:
    if not report or not isinstance(report.get("summaries"), list):
        return None
    for row in report["summaries"]:
        if isinstance(row, dict) and row.get("id") == cid:
            return row
    return None


def _best_challenger_insight(asset: dict[str, Any], rep: dict[str, Any] | None) -> dict[str, Any] | None:
    """Extract the strongest challenger comparison against Champion for human-readable summaries."""
    if not rep:
        return None
    champ = _summary_for(rep, "champion")
    cands = [
        r for r in (rep.get("summaries") or [])
        if isinstance(r, dict) and str(r.get("id", "")).startswith("challenger_")
    ]
    if not champ or not cands:
        return None
    cands.sort(
        key=lambda r: (
            int(r.get("passed", 0) == r.get("total", 0) and not r.get("errors")),
            float(r.get("avg_score", 0.0) or 0.0),
            -int(r.get("prompt_chars", 0) or 0),
        ),
        reverse=True,
    )
    best = cands[0]
    c_score = float(champ.get("avg_score", 0.0) or 0.0)
    b_score = float(best.get("avg_score", 0.0) or 0.0)
    c_chars = int(champ.get("prompt_chars", 0) or 0)
    b_chars = int(best.get("prompt_chars", 0) or 0)
    len_pct = round((b_chars - c_chars) / c_chars * 100) if (c_chars > 0 and b_chars > 0) else None
    return {
        "id": str(best["id"]),
        "label": _vshort(str(best["id"])),
        "score": b_score,
        "champ_score": c_score,
        "score_delta": round(b_score - c_score, 1),
        "passed": int(best.get("passed", 0) or 0),
        "total": int(best.get("total", 0) or 0),
        "chars": b_chars,
        "champ_chars": c_chars,
        "len_pct": len_pct,
    }


def _sleep_cell(asset: dict[str, Any]) -> str:
    st = asset.get("sleep_test") or {}
    delta = st.get("delta")
    if delta is None:
        return "—"
    champ = st.get("champion")
    bare = st.get("bare")
    prefix = "⚠️ " if st.get("status") in ("near_bare", "underperforming") else ""
    return f"{prefix}**{_fmt_delta(delta)}** ({_fmt_num(champ, 0)} vs {_fmt_num(bare, 0)})"


def _describe_action_item(
    asset: dict[str, Any],
    rep: dict[str, Any] | None,
    idx: int,
) -> tuple[str, list[str]]:
    """Build a crisp, human-first action item (headline, bullet lines) with chat trigger."""
    name = str(asset.get("name", ""))
    st = str(asset.get("triage_status", "healthy"))
    insight = _best_challenger_insight(asset, rep)
    sleep = asset.get("sleep_test") or {}

    if st == "promote":
        cand = str(asset.get("review_candidate") or (insight["id"] if insight else "candidate"))
        headline = f"[`{name}`](assets/{name}.md) — {_vshort(cand)} ready for promotion review"
        bullets = []
        if insight:
            comp = f"length {insight['champ_chars']:,} -> {insight['chars']:,} chars ({insight['len_pct']:+d}%)" if insight["len_pct"] is not None else ""
            bullets.append(
                f"**{_vshort(cand)}** scored **{insight['score']:.0f}** ({_fmt_delta(insight['score_delta'])} vs Champion)"
                + (f", {comp}" if comp else "")
                + " and passed all promotion gates."
            )
        bullets.append(f'-> **"Review diff and promote #{idx}"**')
        return headline, bullets

    if st == "verify":
        headline = f"[`{name}`](assets/{name}.md) — ready to promote after verification"
        bullets = []
        if insight and insight["len_pct"] is not None and insight["len_pct"] <= -15 and insight["score_delta"] >= 0:
            bullets.append(
                f"**{insight['label']}** kept **{insight['score']:.0f}** while trimming length by **{abs(insight['len_pct'])}%** ({insight['champ_chars']:,} -> {insight['chars']:,} chars)."
            )
        elif insight:
            bullets.append(f"**{insight['label']}** scored **{insight['score']:.0f}** ({insight['passed']}/{insight['total']} passed) on holdout.")
        bullets.append(f'-> **"Verify #{idx} and show diff"**')
        return headline, bullets

    if st in ("contract_missing", "contract"):
        has_eval = rep is not None
        headline = f"[`{name}`](assets/{name}.md) — behavior contract approval needed"
        bullets = []
        if has_eval and sleep.get("delta") is not None:
            bullets.append(f"Currently **{_fmt_delta(sleep['delta'])}** over Bare. Approve the required behavior contract to unlock evolution.")
        else:
            bullets.append("Approve the required behavior contract before running evolution.")
        bullets.append(f'-> **"Show contract draft for #{idx}"**')
        return headline, bullets

    if st in ("failed", "rework"):
        headline = f"[`{name}`](assets/{name}.md) — candidate failed holdout, needs rework"
        bullets = []
        if insight:
            bullets.append(
                f"**{insight['label']}** passed {insight['passed']}/{insight['total']} holdout cases."
                + (f" (Champion is **{_fmt_delta(sleep['delta'])}** vs Bare)" if sleep.get("delta") is not None else "")
            )
        else:
            bullets.append(str(asset.get("triage_reason") or "Recent evaluation failed."))
        bullets.append(f'-> **"Inspect failures and re-evolve #{idx}"**')
        return headline, bullets

    if st == "sleep":
        headline = f"[`{name}`](assets/{name}.md) — near no-skill baseline (trim/retire candidate)"
        bullets = [
            f"Little to no gain over the bare model ({_sleep_cell(asset)}). Consider trimming instructions or retiring the skill.",
            f'-> **"Run design critique on #{idx} to decide trim vs retire"**',
        ]
        return headline, bullets

    headline = f"[`{name}`](assets/{name}.md) — {_status_info(asset)[0]}"
    bullets = [
        str(asset.get("triage_reason") or "Fresh evaluation needed."),
        f'-> **"Run arena on #{idx}"**',
    ]
    return headline, bullets


def _short_memo(asset: dict[str, Any], rep: dict[str, Any] | None) -> str:
    insight = _best_challenger_insight(asset, rep)
    fg = asset.get("fast_gate") or {}
    st = str(asset.get("triage_status", ""))
    if insight and insight["passed"] == insight["total"] and insight["total"] > 0:
        if insight["len_pct"] is not None and insight["len_pct"] <= -15 and insight["score_delta"] >= 0:
            return f"{insight['label']} {insight['len_pct']}% shorter (tie)"
        if fg.get("eligible"):
            return f"{insight['label']} fast pass"
    if insight and insight["passed"] < insight["total"]:
        return f"{insight['label']} {insight['passed']}/{insight['total']} passed"
    if st in ("contract_missing", "contract") and rep is None:
        return "Needs initial setup"
    return _status_info(asset)[0]


def _latest_automation_line(
    walks: list[dict[str, Any]],
    autos: list[dict[str, Any]],
    radar: dict[str, Any],
) -> str:
    combined = [
        *({**w, "kind": "walk"} for w in walks if isinstance(w, dict)),
        *({**a, "kind": "auto"} for a in autos if isinstance(a, dict)),
    ]
    combined.sort(key=lambda r: str(r.get("started_at") or ""), reverse=True)
    # Prefer the most recent completed run over abandoned "running" entries
    latest = next((r for r in combined if r.get("status") in ("succeeded", "failed")), combined[0] if combined else None)
    parts: list[str] = []
    if latest:
        st_lbl = {"succeeded": "succeeded", "failed": "failed", "running": "running"}.get(str(latest.get("status")), "-")
        if latest["kind"] == "auto":
            parts.append(f"`{latest.get('asset', '-')}` auto {st_lbl} ({_date_short(latest.get('started_at'))})")
        else:
            parts.append(f"portfolio walk {st_lbl} ({_date_short(latest.get('started_at'))})")
    else:
        parts.append("no runs yet")
    if radar.get("last_pattern_file"):
        parts.append(f"latest radar `{radar['last_pattern_file']}`")
    return " · ".join(parts)


def _usage_source_note(usage: dict[str, Any]) -> str:
    """Format a transparent, concise note of which local CLI logs were scanned."""
    sources = list(usage.get("sources") or [])
    ok_parts = [f"{s['name']} {s['sessions']}" for s in sources if s.get("status") == "ok" and s.get("sessions", 0) > 0]
    denied = [str(s["name"]) for s in sources if s.get("status") in ("permission_denied", "unreadable")]
    parts: list[str] = []
    if ok_parts:
        parts.append(" · ".join(ok_parts) + " sessions")
    if denied:
        parts.append(", ".join(denied) + " skipped (restricted)")
    return " / ".join(parts)


def _compute_portfolio_roi(
    assets: list[dict[str, Any]],
    reports: list[dict[str, Any]],
    promotions: list[dict[str, Any]],
    portfolio: dict[str, Any],
) -> dict[str, Any]:
    """Derive concise, grounded diet/retirement ROI metrics from existing local data."""
    pf_summary: dict[str, Any] = dict(portfolio.get("summary") or {})
    pf_bloated: list[dict[str, Any]] = list(portfolio.get("bloated") or [])

    retire_candidates: list[str] = []
    for asset in assets:
        st = (asset.get("sleep_test") or {}).get("status")
        if st in ("near_bare", "underperforming"):
            retire_candidates.append(str(asset.get("name", "")))

    bloated_body_tokens = sum(int(b.get("body_tokens") or 0) for b in pf_bloated)
    total_desc_tokens = int(pf_summary.get("total_desc_tokens") or 0)

    # Estimate description tokens reclaimable if sleep-test candidates are retired
    skill_desc_map = {
        str(s.get("name", "")): int(s.get("desc_tokens") or 0)
        for s in (portfolio.get("skills") or [])
        if isinstance(s, dict)
    }
    retire_desc_tokens = sum(skill_desc_map.get(name, 0) for name in retire_candidates)

    # Actual savings recorded across applied promotions matched to Arena reports
    report_by_run: dict[str, dict[str, Any]] = {
        str(r.get("run_id")): r for r in reports if r.get("run_id")
    }
    promoted_count = len(promotions)
    before_chars_total = 0
    after_chars_total = 0
    measured_promotions = 0
    for ev in promotions:
        rep = report_by_run.get(str(ev.get("arena_run_id") or ""))
        if not rep:
            continue
        champ = _summary_for(rep, "champion")
        cand = _summary_for(rep, str(ev.get("candidate") or ""))
        if not champ or not cand:
            continue
        c_chars = int(champ.get("prompt_chars") or 0)
        t_chars = int(cand.get("prompt_chars") or 0)
        if c_chars > 0 and t_chars > 0:
            before_chars_total += c_chars
            after_chars_total += t_chars
            measured_promotions += 1

    saved_chars = before_chars_total - after_chars_total
    saved_pct = round(saved_chars / before_chars_total * 100.0, 1) if before_chars_total > 0 else None

    return {
        "total_desc_tokens": total_desc_tokens,
        "retire_candidates": retire_candidates,
        "retire_desc_tokens": retire_desc_tokens,
        "bloated_count": len(pf_bloated),
        "bloated_body_tokens": bloated_body_tokens,
        "collision_count": int(pf_summary.get("collision_count") or 0),
        "high_collision_count": int(pf_summary.get("high_collision_count") or 0),
        "duplicate_copy_count": int(pf_summary.get("duplicate_copy_count") or 0),
        "promoted_count": promoted_count,
        "measured_promotions": measured_promotions,
        "saved_chars": saved_chars,
        "saved_pct": saved_pct,
    }


def build_briefing_markdown(
    payload: dict[str, Any],
    *,
    generated_at: str = "",
) -> str:
    """Render a crisp, conversation-first 1-page briefing (reports/BRIEFING.md)."""
    assets: list[dict[str, Any]] = list(payload.get("assets") or [])
    reports: list[dict[str, Any]] = list(payload.get("reports") or [])
    walks: list[dict[str, Any]] = list(payload.get("walks") or [])
    autos: list[dict[str, Any]] = list(payload.get("autos") or [])
    radar: dict[str, Any] = dict(payload.get("radar") or {})
    promotions: list[dict[str, Any]] = list(payload.get("promotions") or [])
    schedule: dict[str, Any] = dict(payload.get("schedule") or {})
    portfolio: dict[str, Any] = dict(payload.get("portfolio") or {})
    usage: dict[str, Any] = dict(payload.get("usage") or {})
    usage_days = int(usage.get("days") or 30)
    usage_counts: dict[str, int] = dict(usage.get("counts") or {})
    usage_total_sessions = int(usage.get("total_sessions") or 0)
    usage_unused: list[str] = list(usage.get("unused_skills") or [])
    usage_note = _usage_source_note(usage)
    pf_summary: dict[str, Any] = dict(portfolio.get("summary") or {})
    roi = _compute_portfolio_roi(assets, reports, promotions, portfolio)
    now_str = generated_at or dt.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")

    sorted_assets = sorted(assets, key=lambda a: (_status_info(a)[1], str(a.get("name", ""))))
    deltas = [
        float(a["sleep_test"]["delta"])
        for a in assets
        if isinstance(a.get("sleep_test"), dict) and a["sleep_test"].get("delta") is not None
    ]
    avg_delta_str = f"**{_fmt_delta(sum(deltas) / len(deltas))}**" if deltas else "unmeasured"
    sched_str = f"connected (`{schedule.get('provider')}`)" if schedule.get("connected") else "not configured"

    meta_parts = [
        f"Updated: `{now_str}`",
        f"{len(assets)} assets",
        f"Avg skill lift {avg_delta_str}",
    ]
    if pf_summary.get("unregistered_count"):
        meta_parts.append(f"**{pf_summary['unregistered_count']}** unregistered")
    if pf_summary.get("collision_count"):
        meta_parts.append(f"**{pf_summary['collision_count']}** collision pair(s)")
    if pf_summary.get("total_desc_tokens"):
        meta_parts.append(f"always-on ~{pf_summary['total_desc_tokens']:,} tok")
    meta_parts.append(f"Schedule: {sched_str}")

    lines: list[str] = [
        "# skill-walker brief",
        "",
        "Benchmarks your local skills against a no-skill baseline, surfaces trigger collisions, bloat, and unused skills, and gates updates behind human diff approval.",
        "",
        f"> {' · '.join(meta_parts)}",
        "",
        "## Savings & Health Summary",
        "",
        "| Metric | Current | Details |",
        "| :--- | :---: | :--- |",
        f"| **Always-on descriptions** | ~{roi['total_desc_tokens']:,} tok/turn | Combined active skill descriptions |",
        (
            f"| **Trim / retire candidates** | **{len(roi['retire_candidates'])}** | "
            + (
                "`"
                + "`, `".join(roi["retire_candidates"][:3])
                + ("`" if len(roi["retire_candidates"]) <= 3 else "` +more")
                + f" (~{roi['retire_desc_tokens']:,} tok/turn reclaimable)"
                if roi["retire_candidates"]
                else "No assets tied with or below no-skill baseline"
            )
            + " |"
        ),
        (
            f"| **Long body skills** | **{roi['bloated_count']}** | "
            + (
                f"~{roi['bloated_body_tokens']:,} on-demand tok (trim or extract into scripts)"
                if roi["bloated_count"]
                else "No skills above bloat threshold"
            )
            + " |"
        ),
        (
            f"| **Unused (last {usage_days}d)** | "
            + (f"**{len(usage_unused)}**" if usage_total_sessions > 0 else "unknown")
            + " | "
            + (
                (
                    "`"
                    + "`, `".join(usage_unused[:4])
                    + ("`" if len(usage_unused) <= 4 else f"` +{len(usage_unused) - 4} more")
                    + (f" ({usage_note})" if usage_note else "")
                )
                if usage_total_sessions > 0 and usage_unused
                else (
                    f"All active skills used at least once in last {usage_days}d" + (f" ({usage_note})" if usage_note else "")
                    if usage_total_sessions > 0
                    else (usage_note or "No readable recent local logs")
                )
            )
            + " |"
        ),
        (
            f"| **Collisions & duplicates** | {roi['collision_count']} pairs · {roi['duplicate_copy_count']} dupes | "
            + (
                f"{roi['high_collision_count']} high-severity collision(s)"
                if roi["high_collision_count"]
                else "No high-severity collisions"
            )
            + " |"
        ),
        (
            f"| **Applied promotions** | **{roi['promoted_count']}** | "
            + (
                (
                    f"{roi['saved_chars']:,} chars trimmed (-{roi['saved_pct']:.1f}%) across {roi['measured_promotions']} measured"
                    if roi["saved_chars"] > 0
                    else (
                        f"+{abs(roi['saved_chars']):,} chars (+{abs(roi['saved_pct']):.1f}%) across {roi['measured_promotions']} measured"
                        if roi["saved_chars"] < 0
                        else f"0 chars net change (0.0%) across {roi['measured_promotions']} measured"
                    )
                )
                if roi["measured_promotions"] and roi["saved_pct"] is not None
                else "No length-compared promotions recorded yet"
            )
            + " |"
        ),
        "",
        "## Action Items",
        "",
    ]

    # Group unmeasured contract-pending assets together so the list stays scannable
    unmeasured_setup: list[dict[str, Any]] = []
    primary_items: list[dict[str, Any]] = []
    for asset in sorted_assets:
        if _stage_for(asset) == "healthy":
            continue
        rep_idx = asset.get("representative")
        rep = reports[rep_idx] if isinstance(rep_idx, int) and 0 <= rep_idx < len(reports) else None
        if rep is None and asset.get("triage_status") in ("contract_missing", "contract", "blind_spot"):
            unmeasured_setup.append(asset)
        else:
            primary_items.append(asset)

    pf_unreg: list[dict[str, Any]] = list(portfolio.get("unregistered") or [])
    pf_collisions: list[dict[str, Any]] = list(portfolio.get("collisions") or [])
    pf_high_collisions = [c for c in pf_collisions if c.get("severity") == "high"]
    pf_bloated: list[dict[str, Any]] = list(portfolio.get("bloated") or [])
    pf_missing: list[dict[str, Any]] = list(portfolio.get("missing_sources") or [])
    pf_dups: list[dict[str, Any]] = list(portfolio.get("duplicate_copies") or [])

    if not primary_items and not unmeasured_setup and not pf_unreg and not pf_high_collisions and not pf_missing and not pf_dups:
        lines.append("- Nothing needs attention right now. All assets are healthy.")
        lines.append("")
    else:
        idx = 1
        for asset in primary_items:
            rep_idx = asset.get("representative")
            rep = reports[rep_idx] if isinstance(rep_idx, int) and 0 <= rep_idx < len(reports) else None
            headline, bullets = _describe_action_item(asset, rep, idx)
            lines.append(f"{idx}. **{headline}**")
            for b in bullets:
                lines.append(f"   - {b}")
            lines.append("")
            idx += 1

        if pf_high_collisions:
            pairs = ", ".join(f"`{c['skill_a']}` <-> `{c['skill_b']}`" for c in pf_high_collisions[:3])
            lines.append(f"{idx}. **High-severity trigger collisions ({len(pf_high_collisions)}): {pairs}**")
            lines.append("   - Descriptions overlap heavily and risk misrouting. Merge them or add explicit non-trigger boundaries.")
            lines.append(f'   - -> **"Separate boundaries for #{idx}"**')
            lines.append("")
            idx += 1

        if pf_unreg:
            names_preview = ", ".join(f"`{s['name']}`" for s in pf_unreg[:5])
            extra = f" +{len(pf_unreg) - 5} more" if len(pf_unreg) > 5 else ""
            lines.append(f"{idx}. **Unregistered local skills ({len(pf_unreg)}): {names_preview}{extra}**")
            lines.append("   - Found in local skill folders but not tracked yet. Register them to include in periodic walks.")
            lines.append(f'   - -> **"Register all skills in #{idx}"** (`walker discover --register`)')
            lines.append("")
            idx += 1

        if pf_missing:
            missing_names = ", ".join(f"`{m['name']}`" for m in pf_missing[:5])
            lines.append(f"{idx}. **Missing source files ({len(pf_missing)}): {missing_names}**")
            lines.append("   - Registered source files no longer exist at their recorded paths. Update paths or retire them.")
            lines.append("")
            idx += 1

        if pf_dups:
            dup_names = ", ".join(f"`{d['name']}`" for d in pf_dups[:5])
            lines.append(f"{idx}. **Duplicate skill copies ({len(pf_dups)}): {dup_names}**")
            lines.append("   - The same skill is duplicated across CLI folders and drifting out of sync. Consolidate to one canonical copy (symlink).")
            lines.append("")
            idx += 1

        if unmeasured_setup:
            links = ", ".join(f"[`{a['name']}`](assets/{a['name']}.md)" for a in unmeasured_setup)
            lines.append(f"{idx}. **{links} — approve behavior contract before first eval**")
            lines.append("   - Not evaluated yet. Review and approve the required behavior contract draft to get started.")
            lines.append(f'   - -> **"Show contract draft for #{idx}"**')
            lines.append("")

    # Portfolio Diagnostics Section (cross-skill collisions, bloat, discovery)
    if pf_collisions or pf_bloated or pf_unreg or pf_missing or pf_dups:
        lines.extend([
            "---",
            "",
            "## Portfolio Diagnostics (Collisions · Bloat · Drift)",
            "",
            f"- **{pf_summary.get('active_skills', 0)}** active skills · always-on descriptions **~{pf_summary.get('total_desc_tokens', 0):,} tok** · on-demand bodies **~{pf_summary.get('total_body_tokens', 0):,} tok**",
            "",
        ])
        if pf_collisions:
            lines.extend([
                "### Trigger Collisions",
                "",
                "| Skill A | Skill B | Severity | Score | Shared Terms | Recommendation |",
                "| :--- | :--- | :---: | :---: | :--- | :--- |",
            ])
            for c in pf_collisions:
                sev = "**high**" if c.get("severity") == "high" else "medium"
                shared = ", ".join(c.get("shared_terms") or [])
                lines.append(
                    f"| `{_esc_cell(c['skill_a'])}` | `{_esc_cell(c['skill_b'])}` | {sev} | {c['score']:.2f} | {_esc_cell(shared)} | {_esc_cell(c['recommendation'])} |"
                )
            lines.append("")

        if pf_bloated:
            lines.extend([
                "### Long / Bloated Skills",
                "",
                "| Skill | Status | Reasons |",
                "| :--- | :---: | :--- |",
            ])
            for b in pf_bloated:
                st = "registered" if b.get("status") == "registered" else "unregistered"
                lines.append(
                    f"| `{_esc_cell(b['name'])}` | {st} | {_esc_cell(', '.join(b.get('reasons') or []))} |"
                )
            lines.append("")

        if pf_dups:
            lines.extend([
                "### Duplicate Copies (Cross-Path Drift)",
                "",
                "| Skill | Status | Primary Path | Duplicate Path |",
                "| :--- | :---: | :--- | :--- |",
            ])
            for d in pf_dups:
                st = "**diverged**" if d.get("content_differs") else "identical"
                lines.append(
                    f"| `{_esc_cell(d['name'])}` | {st} | `{_esc_cell(d['primary_path'])}` | `{_esc_cell(d['duplicate_path'])}` |"
                )
            lines.append("")

        if pf_unreg:
            unreg_list = ", ".join(f"`{s['name']}` ({s['lines']} lines)" for s in pf_unreg)
            lines.append(f"- **Unregistered local skills**: {unreg_list}")
        if pf_missing:
            miss_list = ", ".join(f"`{m['name']}` (`{m['source_path']}`)" for m in pf_missing)
            lines.append(f"- **Missing source files**: {miss_list}")
        if pf_unreg or pf_missing:
            lines.append("")

    # Compact Asset Table
    lines.extend([
        "---",
        "",
        "## Assets at a Glance",
        "",
        f"| Asset | Status | Last {usage_days}d | Skill Lift (vs Bare) | Notes | Report |",
        "| :--- | :--- | :---: | :--- | :--- | :---: |",
    ])
    for asset in sorted_assets:
        name = str(asset.get("name", ""))
        rep_idx = asset.get("representative")
        rep = reports[rep_idx] if isinstance(rep_idx, int) and 0 <= rep_idx < len(reports) else None
        st_label = _status_info(asset, rep)[0]
        memo = _short_memo(asset, rep)
        use_cell = f"{usage_counts.get(name, 0)}" if usage_total_sessions > 0 else "—"
        lines.append(
            f"| `{_esc_cell(name)}` | {_esc_cell(st_label)} | {use_cell} | {_sleep_cell(asset)} | {_esc_cell(memo)} | [view](assets/{name}.md) |"
        )
    lines.append("")

    # Minimal Automation & Default Config
    cfg = dict(payload.get("config") or {})
    lines.extend([
        "---",
        "",
        "## Automation & Config",
        "",
        f"- **Latest run**: {_latest_automation_line(walks, autos, radar)}",
    ])
    if schedule.get("connected"):
        entries = schedule.get("entries") or []
        names = ", ".join(f"`{e.get('name', '')}`" for e in entries[:3])
        lines.append(f"- **Schedule**: connected ({names})")
    else:
        lines.append('- **Schedule**: not configured — run `walker walk` via cron or launchd for periodic checks.')
    if cfg:
        lines.append(
            f"- **Generator**: `{cfg.get('default_cli', 'auto')}` · model `{cfg.get('default_model', 'CLI default')}` · effort `{cfg.get('default_effort', 'default')}` · jobs `{cfg.get('default_jobs', 4)}`"
        )
        lines.append(
            f"- **Judge**: `{cfg.get('judge_cli', cfg.get('default_cli', 'auto'))}` · model `{cfg.get('judge_model', 'same as generator')}` · effort `{cfg.get('judge_effort', 'low')}` · stale `{cfg.get('stale_days', 14)}d`"
        )
    lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def build_asset_report_markdown(
    asset: dict[str, Any],
    reports: list[dict[str, Any]],
    promotions: list[dict[str, Any]],
    *,
    walker_script: str = "walker.py",
    asset_report_dir: Path | None = None,
) -> str:
    """Render a clean, decision-oriented per-asset report (reports/assets/<name>.md)."""
    del walker_script  # Conversation-first report does not dump raw python command lines
    name = str(asset.get("name", ""))
    st_label = _status_info(asset)[0]

    run_indices = list(asset.get("run_indices") or [])
    rep_idx = asset.get("representative")
    rep = reports[rep_idx] if isinstance(rep_idx, int) and 0 <= rep_idx < len(reports) else (
        reports[run_indices[0]] if run_indices and run_indices[0] < len(reports) else None
    )
    st_label = _status_info(asset, rep)[0]
    _, action_bullets = _describe_action_item(asset, rep, 1)

    lines: list[str] = [
        "[← skill-walker brief](../BRIEFING.md)",
        "",
        f"# `{name}`",
        "",
        f"> Status: **{st_label}** · Skill lift (vs Bare): {_sleep_cell(asset)}",
        "",
        "## Next Action",
        "",
    ]
    for b in action_bullets:
        lines.append(f"- {b.replace('#1', f'`{name}`')}")
    lines.append("")

    if asset.get("north_star"):
        lines.extend([
            "## North Star",
            "",
            f"> {asset['north_star']}",
            "",
        ])
        if asset.get("non_goals"):
            lines.append("**Non-goals**")
            for ng in asset["non_goals"]:
                lines.append(f"- {ng}")
            lines.append("")

    # Version comparison
    if rep:
        summaries = list(rep.get("summaries") or [])
        gates = rep.get("promotion_gates") or {}
        order = ["bare", "champion", "challenger_a", "challenger_b"]
        summaries.sort(key=lambda r: order.index(r.get("id")) if r.get("id") in order else len(order))
        champ = _summary_for(rep, "champion")
        bare = _summary_for(rep, "bare")
        split_lbl = {"holdout": "holdout", "dev": "dev"}.get(str(rep.get("split", "")), str(rep.get("split", "-")))

        lines.extend([
            f"## Version Comparison (`{split_lbl}` · `{_date_short(rep.get('updated_at'))}`)",
            "",
            "| Version | Score | Delta | Pass | Length | Tokens | Budget | Latency | Gate |",
            "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
        ])
        for row in summaries:
            cid = str(row.get("id", ""))
            score = row.get("avg_score")
            is_cand = cid.startswith("challenger_")
            base = champ if is_cand else (bare if cid == "champion" else None)
            delta_txt = "—"
            if base and not row.get("errors") and not base.get("errors") and score is not None and base.get("avg_score") is not None:
                ref_lbl = "vs Champ" if is_cand else "vs Bare"
                delta_txt = f"{ref_lbl} {_fmt_delta(float(score) - float(base['avg_score']))}"
            chars = int(row.get("prompt_chars") or 0)
            champ_chars = int(champ.get("prompt_chars") or 0) if champ else 0
            if chars and champ_chars and is_cand:
                pct = (chars - champ_chars) / champ_chars * 100.0
                chars_txt = f"{chars:,} ({pct:+.0f}%)"
            else:
                chars_txt = f"{chars:,}" if chars else "—"
            tok_txt = f"{int(round(float(row['avg_tokens']))):,}" if row.get("avg_tokens") is not None else "—"
            budget_txt = "PASS" if row.get("budget_verified") else "UNVERIFIED"
            lat_txt = f"{_fmt_num(row.get('avg_latency'), 1)}s" if row.get("avg_latency") is not None else "—"
            gate = gates.get(cid) if is_cand else None
            gate_txt = ("ELIGIBLE" if gate.get("eligible") else _GATE_LABEL.get(str(gate.get("status", "")).upper(), "UNVERIFIED")) if gate else "—"
            lines.append(
                f"| {_vlabel(cid)} | **{_fmt_num(score)}** | {delta_txt} | `{row.get('passed', 0)}/{row.get('total', 0)}` | {chars_txt} | {tok_txt} | {budget_txt} | {lat_txt} | {gate_txt} |"
            )
        lines.append("")

        # Promotion gates & contract checklist
        c_info = asset.get("contract") or {}
        non_bare = [s for s in summaries if s.get("id") != "bare"]
        budget_ok = bool(non_bare) and all(s.get("budget_verified") is True for s in non_bare)
        lines.extend([
            "## Promotion Gate Checklist",
            "",
            f"- **Behavior contract**: "
            + (f"approved ({c_info.get('requirement_count', 0)})" if c_info.get("approved") else ("pending approval" if c_info.get("exists") else "missing")),
            f"- **Token & time budget check**: {'PASS' if budget_ok else 'UNVERIFIED'}",
        ])
        for cid, gate in gates.items():
            if not str(cid).split("/")[-1].startswith("challenger_"):
                continue
            g_lbl = "ELIGIBLE" if gate.get("eligible") else _GATE_LABEL.get(str(gate.get("status", "")).upper(), "UNVERIFIED")
            reasons = [_humanize_reason(r) for r in (gate.get("reasons") or []) if _humanize_reason(r)]
            reason_txt = " · ".join(dict.fromkeys(reasons)) if reasons else "none"
            lines.append(f"- **{_vlabel(cid)}**: `{g_lbl}` — {reason_txt}")
            reqs = gate.get("requirements") or []
            if reqs:
                lines.append("  <details><summary>View " + str(len(reqs)) + " requirement(s)</summary>")
                lines.append("")
                for req in reqs:
                    rlbl = _GATE_LABEL.get(str(req.get("status", "")).upper(), "UNVERIFIED")
                    lines.append(f"  - `{req.get('id', '-')}` [{rlbl}]: {_humanize_reason(req.get('reason'))}")
                lines.append("  </details>")
        lines.append("")

        # Artifacts
        artifacts: list[dict[str, Any]] = []
        seen_art: set[str] = set()
        for d in rep.get("details") or []:
            if not isinstance(d, dict) or not isinstance(d.get("artifacts"), dict):
                continue
            for aname, rec in d["artifacts"].items():
                if not isinstance(rec, dict):
                    continue
                key = f"{d.get('candidate')}::{aname}::{rec.get('sha256')}"
                if key in seen_art:
                    continue
                seen_art.add(key)
                artifacts.append({
                    "candidate": d.get("candidate", "-"),
                    "case_id": d.get("case_id", "-"),
                    "name": aname,
                    "size": rec.get("size", 0),
                    "sha256": str(rec.get("sha256", ""))[:12],
                    "path": str(rec.get("path", "")),
                })
        if artifacts:
            lines.extend(["## Generated Artifacts", ""])
            for art in artifacts:
                target_link = art["path"]
                if asset_report_dir and art["path"]:
                    try:
                        target_link = os.path.relpath(art["path"], asset_report_dir).replace("\\", "/")
                    except ValueError:
                        target_link = art["path"]
                lines.append(
                    f"- **{_vshort(art['candidate'])} / `{art['case_id']}`** — [`{art['name']}`]({target_link}) (`{art['size']}B`, `sha256:{art['sha256']}`)"
                )
                if Path(art["name"]).suffix.lower() in _IMAGE_EXTS:
                    lines.append(f"  ![{art['candidate']} {art['name']}]({target_link})")
            lines.append("")

        # Diffs
        diffs = rep.get("diffs") or {}
        sec_diffs = rep.get("section_diffs") or {}
        diff_cands = [k for k, v in diffs.items() if isinstance(v, list) and v]
        if diff_cands:
            lines.extend(["## Changes (Diff)", ""])
            st_map = {"removed": "removed", "added": "added", "compressed": "compressed", "expanded": "expanded", "unchanged": "unchanged"}
            for cid in diff_cands:
                d_lines = diffs[cid]
                adds = sum(1 for ln in d_lines if ln.startswith("+") and not ln.startswith("+++"))
                dels = sum(1 for ln in d_lines if ln.startswith("-") and not ln.startswith("---"))
                lines.append(f"### Champion -> {_vlabel(cid)} (`+{adds} / -{dels} lines`)")
                lines.append("")
                s_list = sec_diffs.get(cid) or []
                if s_list:
                    lines.extend([
                        "<details><summary>Section length changes</summary>",
                        "",
                        "| Section | Status | Champion | Candidate | Delta |",
                        "| :--- | :---: | :---: | :---: | :---: |",
                    ])
                    for it in s_list:
                        dv = int(it.get("delta_chars") or 0)
                        lines.append(
                            f"| {_esc_cell(it.get('heading'))} | {st_map.get(str(it.get('status')), 'unchanged')} | {int(it.get('champ_chars') or 0):,} | {int(it.get('cand_chars') or 0):,} | {dv:+,} |"
                        )
                    lines.extend(["", "</details>", ""])
                lines.extend([
                    f"<details><summary>Unified Diff (+{adds} / -{dels} lines)</summary>",
                    "",
                    "```diff",
                    *d_lines,
                    "```",
                    "",
                    "</details>",
                    "",
                ])

    # Design critic
    critic = asset.get("critic")
    if isinstance(critic, dict):
        lines.extend(["## Design Critique", ""])
        if critic.get("verdict_summary"):
            lines.append(f"> {critic['verdict_summary']}")
            lines.append("")
        for sec in critic.get("sections") or []:
            lines.append(f"### {sec.get('title', '')}")
            for item in sec.get("items") or []:
                lines.append(f"- {item}")
            lines.append("")

    # Compact History (last 5)
    asset_promos = [p for p in promotions if p.get("asset") == name]
    if run_indices or asset_promos:
        lines.extend([
            "## Recent Evaluation & Promotion History",
            "",
            "| Time | Type | Result |",
            "| :---: | :---: | :--- |",
        ])
        for idx in run_indices[:5]:
            if idx >= len(reports):
                continue
            r = reports[idx]
            c_row = _summary_for(r, "champion")
            b_row = _summary_for(r, "bare")
            if c_row and b_row and not c_row.get("errors") and not b_row.get("errors"):
                delta = float(c_row["avg_score"]) - float(b_row["avg_score"])
                summary = f"Champion {_fmt_num(c_row['avg_score'], 0)} vs Bare {_fmt_num(b_row['avg_score'], 0)} ({_fmt_delta(delta)})"
            elif c_row:
                summary = f"Champion {_fmt_num(c_row.get('avg_score'), 0)} ({c_row.get('passed', 0)}/{c_row.get('total', 0)})"
            else:
                summary = str(r.get("verdict") or "done")
            lines.append(f"| `{_date_short(r.get('updated_at'))}` | `{r.get('split', '-')}` | {_esc_cell(summary)} |")
        for ev in asset_promos[:5]:
            lines.append(f"| `{_date_short(ev.get('generated_at'))}` | `promote` | **{_vshort(str(ev.get('candidate', '')))} promoted** |")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def write_markdown_reports(
    payload: dict[str, Any],
    reports_dir: Path,
    *,
    output_path: Path | None = None,
) -> tuple[Path, dict[str, Path]]:
    """Write BRIEFING.md and per-asset reports/assets/<name>.md files."""
    reports_dir.mkdir(parents=True, exist_ok=True)
    briefing_path = output_path or (reports_dir / "BRIEFING.md")
    briefing_path.parent.mkdir(parents=True, exist_ok=True)
    assets_dir = briefing_path.parent / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    briefing_path.write_text(build_briefing_markdown(payload), encoding="utf-8")

    asset_paths: dict[str, Path] = {}
    reports = list(payload.get("reports") or [])
    promotions = list(payload.get("promotions") or [])
    walker_script = str(payload.get("walker_script") or "walker.py")
    for asset in payload.get("assets") or []:
        aname = str(asset.get("name") or "").strip()
        if not aname:
            continue
        ap = assets_dir / f"{aname}.md"
        ap.write_text(
            build_asset_report_markdown(
                asset,
                reports,
                promotions,
                walker_script=walker_script,
                asset_report_dir=assets_dir,
            ),
            encoding="utf-8",
        )
        asset_paths[aname] = ap
    return briefing_path, asset_paths
