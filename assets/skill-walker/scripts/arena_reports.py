"""Render and publish the single-model and matrix Arena reports."""
from __future__ import annotations

import argparse
import datetime as dt
from dataclasses import asdict
from pathlib import Path
from typing import TYPE_CHECKING, Any

from accounting import to_int as _to_int
from arena_evaluation import _format_cost
from budgets import Budget
from contracts import gates_markdown

if TYPE_CHECKING:
    from arena import Arena


def _fmt_pct_delta(new_val: float, base_val: float) -> str:
    if base_val <= 0:
        return "n/a"
    pct = ((new_val - base_val) / base_val) * 100.0
    return f"{pct:+.0f}%"


def _render_cli_report(
    asset_name: str,
    split: str,
    cli_name: str,
    summaries: list[dict[str, Any]],
    details: list[dict[str, Any]],
    verdict: str,
    promotion: str = "",
    model: str = "",
    run_meta: dict[str, Any] | None = None,
    recommendation: dict[str, Any] | None = None,
) -> str:
    meta = run_meta or {}
    rec = recommendation or {}
    generated_at = str(meta.get("generated_at") or dt.datetime.now().isoformat(timespec="seconds"))
    resolved_model = str(meta.get("resolved_model") or model or "default")
    model_source = str(meta.get("model_source") or "explicit")
    requested_model = model or "default"
    workers = int(meta.get("workers", 1))
    wall_time = float(meta.get("wall_time_sec", 0.0))
    case_count = int(meta.get("case_count", 0))
    total_jobs = int(meta.get("total_jobs", len(details)))
    error_count = int(meta.get("error_count", 0))
    eval_path = str(meta.get("eval_path", ""))
    asset_kind = str(meta.get("kind", "unknown"))
    timeout_sec = int(meta.get("timeout_sec", 120))
    candidates_meta = meta.get("candidates", [])
    any_estimated = any(bool(s.get("cost_estimated", False)) for s in summaries)

    lines = [
        f"# skill-walker Arena Report: `{asset_name}` ({split})",
        "",
        "## Summary & Recommendation",
        "",
    ]
    if rec:
        lines.append(f"> **Recommendation: {rec['headline']}**")
        lines.append(">")
        lines.append(f"> {rec['rationale']}")
        if rec.get("next_step"):
            lines.append(">")
            lines.append(f"> **Next step:** {rec['next_step']}")
        lines.append("")
        if rec.get("caveats"):
            lines.append("### Caveats")
            lines.append("")
            for c in rec["caveats"]:
                lines.append(f"- {c}")
            lines.append("")
    else:
        lines.append(f"- Baseline check: **{verdict}**")
        if promotion:
            lines.append(f"- Promotion decision: **{promotion}**")
        lines.append("")

    exec_mode = f"parallel (`workers={workers}`)" if workers > 1 else "serial (`workers=1`)"
    model_display = (
        f"`{resolved_model}` (requested: `{requested_model}`, source: `{model_source}`)"
        if resolved_model != requested_model
        else f"`{resolved_model}` (source: `{model_source}`)"
    )
    cost_basis = "pricing.yaml (includes char-based token estimates)" if any_estimated else "pricing.yaml (measured CLI tokens)"

    lines.extend(
        [
            "## Run Conditions & Criteria",
            "",
            "| Field | Value |",
            "| :--- | :--- |",
            f"| Timestamp | `{generated_at}` |",
            f"| Asset | `{asset_name}` (`kind={asset_kind}`) |",
            f"| Eval suite | `{eval_path or split}` (`split={split}`, `{case_count}` cases, `{total_jobs}` gen + `{total_jobs}` judge) |",
            f"| CLI / Model | `cli` (`{cli_name}`) · {model_display} |",
            f"| Judge | `{cli_name}` · `{resolved_model}` (LLM judge, pass threshold `>= 70`) |",
            f"| Execution / Elapsed | {exec_mode} · **{wall_time:.1f}s** total (timeout `{timeout_sec}s`/call, `{error_count}` errors) |",
            "| Bare isolation | Isolated empty `HOME`/`CODEX_HOME` (blocks global skills/rules) |",
            f"| Cost basis | {cost_basis} |",
            "| Sleep-test threshold | `Bare >= Champion - 5pt` flags potential over-engineering / staleness |",
            "| Strict promotion gate | All contract requirements & artifacts PASS + 100% holdout pass + matching input hashes |",
            "| Promotion bar | `score > Champion` or (`score >= Champion - 2pt` and prompt length `>= 30%` shorter) |",
            "| Latency regression gate | Blocks promotion if avg latency exceeds Champion by `> +35%` |",
            "",
        ]
    )

    if candidates_meta:
        lines.extend(
            [
                "### Candidates",
                "",
                "| Candidate | Role | Length (chars) | Path |",
                "| :--- | :--- | ---: | :--- |",
            ]
        )
        for c in candidates_meta:
            lines.append(
                f"| `{c['id']}` | {c['role']} | {c['prompt_chars']} | `{c['path']}` |"
            )
        lines.append("")

    by_id = {s["id"]: s for s in summaries}
    champ = by_id.get("champion")

    lines.extend(
        [
            "## Scoreboard",
            "",
            "| Candidate | Length | Avg Score | vs Champion | Pass Rate | Avg Latency | Avg Tokens | Est. Cost | Avg Output |",
            "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for s in summaries:
        cost_str = _format_cost(
            float(s.get("total_cost_usd", 0.0)), bool(s.get("cost_estimated", False))
        )
        if champ and s["id"] != "champion":
            delta_str = f"{s['avg_score'] - champ['avg_score']:+.1f}pt / lat {_fmt_pct_delta(s['avg_latency'], champ['avg_latency'])}"
        else:
            delta_str = "baseline"
        lines.append(
            f"| `{s['id']}` | {s['prompt_chars']} | {s['avg_score']:.1f} | {delta_str} | {s['passed']}/{s['total']} ({s['pass_rate']:.0f}%) | {s['avg_latency']:.1f}s | {s.get('avg_tokens', 0):.0f} | {cost_str} | {s['avg_chars']:.0f} |"
        )
    lines.append("")
    lines.append(f"- **Baseline check**: {verdict}")
    if promotion:
        lines.append(f"- **Promotion decision**: {promotion}")

    lines.extend(["", "## Per-Case Details", ""])
    for d in details:
        mark = "PASS" if d["pass"] else "FAIL"
        usage = d.get("usage") if isinstance(d.get("usage"), dict) else {}
        in_tok = _to_int(usage.get("input_tokens"))
        cached_tok = _to_int(usage.get("cached_tokens"))
        out_tok = _to_int(usage.get("output_tokens"))
        tot_tok = in_tok + out_tok
        cost_str = _format_cost(float(d.get("cost_usd", 0.0)), bool(usage.get("estimated", False)))
        lines.append(
            f"### `{d['candidate']}` × `{d['case_id']}` — **{d['score']} ({mark})**"
        )
        lines.append(f"- **Judge reason**: {d['reason']}")
        lines.append(
            f"- **Metrics**: latency `{d['latency']:.1f}s` · tokens `{tot_tok}` (in `{in_tok}`, cached `{cached_tok}`, out `{out_tok}`) · cost `{cost_str}` · output `{d['chars']} chars`"
        )
        if d.get("input"):
            lines.append(f"- **Input**: {str(d['input']).strip().replace(chr(10), ' ')}")
        lines.append("")
        lines.append("```text")
        lines.append(d["output"])
        lines.append("```")
        lines.append("")
    return "\n".join(lines)


def _gate_recommendation(recommendation, gates):
    eligible = [cid for cid, gate in gates.items() if cid.startswith("challenger_") and gate["eligible"]]
    if not eligible:
        recommendation.update(action="BLOCKED", target="champion",
                              headline="Promotion blocked: no candidate passed all contract, evidence, and Arena gates.",
                              rationale="Average scores and compression are diagnostic only. Any FAIL/UNVERIFIED contract, evidence, or budget check blocks promotion.",
                              next_step="Inspect gate reasons. Refresh view/promote preview after updating evidence, or re-run Arena if inputs changed.")
    return recommendation


def _format_target_label(cli_name: str, model_name: str, effort: str = "") -> str:
    base = f"{cli_name}:{model_name or 'default'}"
    return f"{base}@{effort}" if effort else base


def _build_cli_recommendation(
    arena: Arena,
    asset_name: str,
    split: str,
    cli_name: str,
    resolved_model: str,
    summaries: list[dict[str, Any]],
    verdict: str,
    promotion: str,
    run_meta: dict[str, Any],
) -> dict[str, Any]:
    by_id = {s["id"]: s for s in summaries}
    if "champion" not in by_id or "bare" not in by_id:
        primary = max(summaries, key=lambda s: (s["avg_score"], -s["prompt_chars"])) if summaries else None
        return {
            "action": "PARTIAL",
            "target": primary["id"] if primary else "",
            "headline": f"Partial eval complete ({', '.join(s['id'] for s in summaries)})",
            "rationale": "Diagnostic-only partial run without both champion and bare.",
            "next_step": "Run with both champion and bare for full baseline/promotion evaluation.",
            "metrics": {},
        }
    champ = by_id["champion"]
    bare = by_id["bare"]
    challengers = [s for s in summaries if s["id"].startswith("challenger_")]

    score_delta_bare = champ["avg_score"] - bare["avg_score"]
    action = "KEEP"
    target = "champion"
    headline = ""
    rationale = ""
    next_step = ""
    focus_summary = champ

    if challengers:
        best = max(challengers, key=lambda s: (s["avg_score"], -s["prompt_chars"], -s["avg_chars"]))
        focus_summary = best
        score_diff = best["avg_score"] - champ["avg_score"]
        size_pct = _fmt_pct_delta(best["prompt_chars"], champ["prompt_chars"])
        lat_pct = _fmt_pct_delta(best["avg_latency"], champ["avg_latency"])
        cost_pct = _fmt_pct_delta(best["total_cost_usd"], champ["total_cost_usd"])
        best_cost = _format_cost(float(best.get("total_cost_usd", 0.0)), bool(best.get("cost_estimated", False)))
        champ_cost = _format_cost(float(champ.get("total_cost_usd", 0.0)), bool(champ.get("cost_estimated", False)))

        if promotion.startswith("PROMOTE "):
            action = "PROMOTE"
            target = best["id"]
            headline = f"Recommend promoting `{best['id']}`."
            rationale = (
                f"Delta vs Champion: **{score_diff:+.1f}pt** ({best['avg_score']:.1f} vs {champ['avg_score']:.1f}), "
                f"length **{size_pct}** ({best['prompt_chars']} vs {champ['prompt_chars']} chars), "
                f"avg latency **{lat_pct}** ({best['avg_latency']:.1f}s vs {champ['avg_latency']:.1f}s), "
                f"est. cost **{cost_pct}** ({best_cost} vs {champ_cost})."
            )
            next_step = f"Review diff with `{arena.walker_command} promote {asset_name} {best['id']}` then apply with `--apply`."
        elif promotion.startswith("REVIEW "):
            action = "REVIEW"
            target = best["id"]
            headline = f"Manual review recommended for `{best['id']}` (latency regression)."
            rationale = (
                f"Quality/length criteria passed ({best['avg_score']:.1f} vs {champ['avg_score']:.1f}pt, length {size_pct}), "
                f"but avg latency regressed by **{lat_pct}** ({best['avg_latency']:.1f}s vs {champ['avg_latency']:.1f}s, gate: +35%)."
            )
            next_step = f"Re-measure serially with `{arena.walker_command} arena {asset_name} --split {split} --cli {cli_name} -j 1`."
        else:
            action = "KEEP"
            target = "champion"
            focus_summary = champ
            headline = "Recommend keeping current Champion."
            rationale = (
                f"Best challenger `{best['id']}` ({best['avg_score']:.1f}pt, length {size_pct}, latency {lat_pct}, cost {cost_pct}) "
                f"did not clear the promotion bar (higher score or within 2pt with >=30% shorter prompt)."
            )
            next_step = f"Run `{arena.walker_command} critic {asset_name}` if you want a structural design critique."
    else:
        if verdict.startswith("SLEEP-TEST WARNING"):
            action = "COMPRESS_OR_REDESIGN"
            target = "champion"
            headline = "Recommend trimming or redesigning Champion (`critic` / `evolve`)."
            rationale = (
                f"No-skill Bare ({bare['avg_score']:.1f}pt) scored within **{abs(score_delta_bare):.1f}pt** of Champion ({champ['avg_score']:.1f}pt; threshold: 5pt). "
                f"The current skill ({champ['prompt_chars']} chars) may be over-engineered or superseded by base model capability."
            )
            next_step = f"Run `{arena.walker_command} critic {asset_name}` or `{arena.walker_command} evolve {asset_name} --run-arena`."
        else:
            action = "KEEP_EFFECTIVE"
            target = "champion"
            headline = "Recommend keeping current Champion (skill is effective)."
            rationale = (
                f"Champion ({champ['avg_score']:.1f}pt, {champ['avg_latency']:.1f}s) outperformed Bare "
                f"({bare['avg_score']:.1f}pt, {bare['avg_latency']:.1f}s) by **{score_delta_bare:+.1f}pt**."
            )
            next_step = f"Run `{arena.walker_command} evolve {asset_name} --run-arena` to explore shorter alternatives."

    caveats: list[str] = []
    workers = int(run_meta.get("workers", 1))
    case_count = int(run_meta.get("case_count", 0))
    error_count = int(run_meta.get("error_count", 0))

    if workers > 1:
        caveats.append(
            f"**Parallel latency contention**: ran with `workers={workers}`; use `-j 1` for precise latency comparison."
        )
    if focus_summary["passed"] < focus_summary["total"]:
        caveats.append(
            f"**Partial pass**: `{focus_summary['id']}` averaged {focus_summary['avg_score']:.1f}pt but passed only "
            f"**{focus_summary['passed']}/{focus_summary['total']} ({focus_summary['pass_rate']:.0f}%)**."
        )
    if case_count < 3:
        caveats.append(
            f"**Small sample size**: only {case_count} eval case(s); single-case variance heavily affects averages."
        )
    if error_count > 0:
        caveats.append(
            f"**Execution errors**: **{error_count}** CLI call(s) failed and were scored as 0."
        )
    if any(bool(s.get("cost_estimated", False)) for s in summaries):
        caveats.append(
            "**Estimated tokens**: some calls lacked CLI token usage and used char-based estimates (`~$`)."
        )
    caveats.append(
        f"**Judge backend**: graded by the same backend (`{cli_name}` / `{resolved_model}`)."
    )

    return {
        "action": action,
        "target": target,
        "headline": headline,
        "rationale": rationale,
        "next_step": next_step,
        "caveats": caveats,
    }


def run_arena_cli(
    arena: Arena,
    args: argparse.Namespace,
    meta: dict[str, Any],
    cli_name: str,
    model: str,
    eval_path: Path,
    cases: list[dict[str, str]],
    candidate_specs: list[tuple[str, str, str, str]],
    effort: str = "",
) -> int:
    effort_label = f", effort={effort}" if effort else ""
    print(
        f"Arena: {args.name} (kind={meta.get('kind', 'unknown')}, split={args.split}, engine=cli, cli={cli_name}, model={model or 'default'}{effort_label})"
    )
    print(f"Eval suite : {eval_path} ({len(cases)} cases)")
    print("Candidates:")
    arena.print_table(
        ["Candidate", "Role", "Path"],
        [[cid, desc, path] for cid, path, desc, _ in candidate_specs],
    )

    if args.dry_run:
        print(
            f"\n[dry-run] Would run {len(candidate_specs) * len(cases)} gen + {len(candidate_specs) * len(cases)} judge calls via '{cli_name}' (model={model or 'default'}{effort_label})."
        )
        return 0

    execution = arena._execute_cli_arena(args, meta, [(cli_name, model, effort)], eval_path, cases, candidate_specs)
    target = execution.targets[0]
    summaries = target.summaries
    details = [{k: v for k, v in row.items() if k != "tokens"} for row in target.cases]
    policy = execution.policy
    run_stats = execution.stats

    by_id = {s["id"]: s for s in summaries}
    if "champion" in by_id and "bare" in by_id:
        champ_score = by_id["champion"]["avg_score"]
        bare_score = by_id["bare"]["avg_score"]
        delta = champ_score - bare_score
        if bare_score >= champ_score - 5:
            verdict = (
                f"SLEEP-TEST WARNING · consider trimming or retiring "
                f"(Bare {bare_score:.1f} vs Champion {champ_score:.1f}, Δ={delta:+.1f}) "
                "— close to or below no-skill baseline; swap to a shorter candidate or retire"
            )
        else:
            verdict = (
                f"CHAMPION EFFECTIVE · keep skill "
                f"(Champion {champ_score:.1f} vs Bare {bare_score:.1f}, Δ={delta:+.1f})"
            )
    else:
        verdict = "PARTIAL ARENA · subset of candidates ran (both champion and bare needed for baseline check)"

    gates = arena._gate_summaries(
        args.name, summaries, candidate_specs, args.split, execution.contracts,
        inputs_changed=execution.evidence.get("inputs_changed", False),
    )
    eligible = [row for row in summaries if row["id"].startswith("challenger_")
                and gates[row["id"]]["eligible"]]
    best = max(eligible, key=lambda row: (row["avg_score"], -row["prompt_chars"])) if eligible else None
    promotion = f"PROMOTE {best['id']} · all strict gates PASS (human review required)" if best else "BLOCKED: contract, evidence, or Arena gates not met"

    arena.reports_dir.mkdir(parents=True, exist_ok=True)
    result_path = arena.reports_dir / f"{args.name}-{args.split}-{cli_name}-result.json"
    report_path = arena.reports_dir / f"{args.name}-{args.split}-{cli_name}-report.md"

    generated_at = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    resolved_model, model_source = target.resolved_model, target.model_source
    run_meta = {
        "generated_at": generated_at,
        "kind": str(meta.get("kind", "unknown")),
        "eval_path": str(eval_path),
        "case_count": len(cases),
        "resolved_model": resolved_model,
        "model_source": model_source,
        "judge_cli": policy["judge_cli"] or cli_name,
        "judge_model": policy["judge_model"] or resolved_model,
        "judge_configuration": {"cli": policy["judge_cli"] or "generator backend", "model": policy["judge_model"] or "generator model"},
        "bare_isolated": True,
        "timeout_sec": Budget.from_meta(meta).timeout_sec,
        "budget_limits": asdict(Budget.from_meta(meta)),
        "all_candidates_isolated": True,
        "candidates": [
            {"id": cid, "role": desc, "path": path, "prompt_chars": len(prefix)}
            for cid, path, desc, prefix in candidate_specs
        ],
        **run_stats,
    }
    recommendation = _build_cli_recommendation(
        arena,
        args.name,
        args.split,
        cli_name,
        resolved_model,
        [row for row in summaries if not row["id"].startswith("challenger_") or (best and row["id"] == best["id"])],
        verdict,
        promotion,
        run_meta,
    )
    recommendation = _gate_recommendation(recommendation, gates)
    run_meta["promotion_gates"] = gates

    payload = {
        "asset": args.name,
        "split": args.split,
        "engine": "cli",
        "cli": cli_name,
        "model": model or "default",
        "effort": effort,
        "resolved_model": resolved_model,
        "model_source": model_source,
        "generated_at": generated_at,
        "run_meta": run_meta,
        "verdict": verdict,
        "promotion": promotion,
        "promotion_gates": gates,
        "recommendation": recommendation,
        "summaries": summaries,
        "details": details,
    }
    payload.update(diffs=execution.diffs, section_diffs=execution.section_diffs)
    arena.save_result(result_path, payload, execution.evidence)
    args.arena_run_id = payload["run_id"]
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
            run_meta=run_meta,
            recommendation=recommendation,
        ) + "\n" + gates_markdown(gates),
        encoding="utf-8",
    )

    print("\n=== Scoreboard ===")
    arena.print_table(
        [
            "Candidate",
            "Length",
            "Avg Score",
            "Pass Rate",
            "Avg Latency",
            "Avg Tokens",
            "Est. Cost",
            "Avg Output",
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
    print("\n" + gates_markdown(gates))
    print(f"\nBaseline check : {verdict}")
    action_hints: list[str] = []
    if verdict.startswith("SLEEP-TEST WARNING"):
        better_challengers = [
            s for s in summaries
            if s["id"].startswith("challenger_")
            and s["avg_score"] >= by_id["champion"]["avg_score"]
            and s["prompt_chars"] < by_id["champion"]["prompt_chars"]
        ]
        if better_challengers:
            pick = max(better_challengers, key=lambda r: (r["avg_score"], -r["prompt_chars"]))
            action_hints.append(
                f"verify {pick['id']} (score {pick['avg_score']:.1f}, {pick['prompt_chars']} chars) for replacement"
            )
        else:
            action_hints.append("trim/retire skill or run evolve to generate shorter candidates")
    if len(cases) < 5:
        action_hints.append(f"small {args.split} sample ({len(cases)} cases) -> consider adding more cases")
    if action_hints:
        print(f"Next steps     : {' / '.join(action_hints)}")
    if promotion:
        print(f"Promotion      : {promotion}")
    print(f"JSON           : {result_path}")
    print(f"Report         : {report_path}")
    arena.refresh_dashboard()
    return 0


def run_arena_matrix(
    arena: Arena,
    args: argparse.Namespace,
    meta: dict[str, Any],
    targets: list[tuple[Any, ...]],
    eval_path: Path,
    cases: list[dict[str, str]],
    candidate_specs: list[tuple[str, str, str, str]],
) -> int:
    norm_targets = [
        (str(t[0]), str(t[1]), str(t[2])) if len(t) == 3 else (str(t[0]), str(t[1]), "")
        for t in targets
    ]
    total_calls = len(norm_targets) * len(candidate_specs) * len(cases)
    target_labels = [_format_target_label(c, m, e) for c, m, e in norm_targets]
    print(
        f"Arena Matrix: {args.name} (kind={meta.get('kind', 'unknown')}, split={args.split}, targets={', '.join(target_labels)})"
    )
    print(f"Eval suite : {eval_path} ({len(cases)} cases)")
    arena.print_table(
        ["Candidate", "Role", "Path"],
        [[cid, desc, path] for cid, path, desc, _ in candidate_specs],
    )
    if args.dry_run:
        print(
            f"\n[dry-run] Would run {total_calls} gen + {total_calls} judge calls across {len(norm_targets)} target(s)."
        )
        return 0

    execution = arena._execute_cli_arena(args, meta, norm_targets, eval_path, cases, candidate_specs, matrix=True)
    policy = execution.policy
    run_stats = execution.stats
    rows: list[dict[str, Any]] = []
    details: list[dict[str, Any]] = []
    resolved_models: dict[str, dict[str, str]] = {}
    for (cli_name, model_name, effort), label, target in zip(norm_targets, target_labels, execution.targets):
        resolved_models[label] = {
            "resolved_model": target.resolved_model, "model_source": target.model_source, "effort": effort,
        }
        metadata = {
            "target": label,
            "cli": cli_name,
            "model": model_name or "default",
            "effort": effort,
            "resolved_model": target.resolved_model,
        }
        details.extend(
            {**metadata, **{k: v for k, v in row.items() if k not in ("tokens", "input", "expected", "rubric")}}
            for row in target.cases
        )
        rows.extend({**metadata, **{k: v for k, v in row.items() if k != "avg_chars"}} for row in target.summaries)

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

    generated_at = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    matrix_caveats: list[str] = []
    if run_stats["workers"] > 1:
        matrix_caveats.append(
            f"**Parallel latency contention**: ran with `workers={run_stats['workers']}`; use `-j 1` for precise latency comparisons."
        )
    if len(cases) < 3:
        matrix_caveats.append(
            f"**Small sample size**: only {len(cases)} eval case(s); single-case variance heavily affects averages."
        )
    if run_stats["error_count"] > 0:
        matrix_caveats.append(
            f"**Execution errors**: **{run_stats['error_count']}** CLI call(s) failed and were scored as 0."
        )
    if any(bool(r.get("cost_estimated", False)) for r in rows):
        matrix_caveats.append(
            "**Estimated tokens**: some targets lacked token usage and used char-based estimates (`~$`)."
        )
    matrix_caveats.append(
        "**Per-target self-judging**: each target used its own CLI/model as judge."
    )

    if (
        best_value["target"] == best_quality["target"]
        and best_value["id"] == best_quality["id"]
    ):
        rec_headline = f"Recommend `{best_quality['target']}` + `{best_quality['id']}` (top quality & best value)."
        rec_rationale = (
            f"Averaged **{best_quality['avg_score']:.1f}pt** ({best_quality['passed']}/{best_quality['total']} passed), "
            f"avg latency **{best_quality['avg_latency']:.1f}s**, est. cost **{_format_cost(best_quality['total_cost_usd'], best_quality['cost_estimated'])}**."
        )
    else:
        cost_delta = _fmt_pct_delta(best_value["total_cost_usd"], best_quality["total_cost_usd"])
        lat_delta = _fmt_pct_delta(best_value["avg_latency"], best_quality["avg_latency"])
        rec_headline = f"Best value: `{best_value['target']}` + `{best_value['id']}` (best quality: `{best_quality['target']}` + `{best_quality['id']}`)."
        rec_rationale = (
            f"`{best_value['target']} / {best_value['id']}` stayed within **{best_value['avg_score'] - best_quality['avg_score']:+.1f}pt** "
            f"of top quality ({best_quality['avg_score']:.1f}pt) with cost **{cost_delta}** and latency **{lat_delta}**."
        )

    gates = {}
    for target in target_labels:
        target_rows = [row for row in rows if row["target"] == target]
        target_gates = arena._gate_summaries(
            args.name, target_rows, candidate_specs, args.split, execution.contracts,
            inputs_changed=execution.evidence.get("inputs_changed", False),
        )
        for row in target_rows:
            gate = target_gates.get(row["id"])
            if gate:
                row["promotion_gate"] = gate
                gates[f"{target}/{row['id']}"] = gate
    eligible_rows = [row for row in rows if row["id"].startswith("challenger_") and row.get("promotion_gate", {}).get("eligible")]
    if eligible_rows:
        safe_best = max(eligible_rows, key=lambda row: (row["avg_score"], -row["total_cost_usd"]))
        rec_headline = f"Recommend `{safe_best['target']} / {safe_best['id']}` among gate-eligible candidates."
        rec_rationale = "Contract PASS, 100% holdout pass, and quality/compression/latency gates met. Apply after human review."
    else:
        rec_headline = "Promotion blocked: no candidate passed all contract, evidence, and Arena gates."
        rec_rationale = "Best quality and best value are observed diagnostic rankings only, not promotion recommendations."

    sleep_notes: list[str] = []
    for t_label in target_labels:
        t_rows = {r["id"]: r for r in rows if r["target"] == t_label}
        if "champion" in t_rows and "bare" in t_rows:
            c_s = t_rows["champion"]["avg_score"]
            b_s = t_rows["bare"]["avg_score"]
            d_s = c_s - b_s
            tag = "SLEEP-TEST WARNING" if b_s >= c_s - 5 else "EFFECTIVE"
            sleep_notes.append(
                f"`{t_label}` ({resolved_models[t_label]['resolved_model']}): **{tag}** (Champion {c_s:.1f} vs Bare {b_s:.1f}, Δ={d_s:+.1f}pt)"
            )

    run_meta = {
        "generated_at": generated_at,
        "kind": str(meta.get("kind", "unknown")),
        "eval_path": str(eval_path),
        "case_count": len(cases),
        "resolved_models": resolved_models,
        "judge_configuration": {"cli": policy["judge_cli"] or "generator backend", "model": policy["judge_model"] or "generator model"},
        "bare_isolated": True,
        "timeout_sec": Budget.from_meta(meta).timeout_sec,
        "budget_limits": asdict(Budget.from_meta(meta)),
        "all_candidates_isolated": True,
        "candidates": [
            {"id": cid, "role": desc, "path": path, "prompt_chars": len(prefix)}
            for cid, path, desc, prefix in candidate_specs
        ],
        **run_stats,
    }
    matrix_rec = {
        "headline": rec_headline,
        "rationale": rec_rationale,
        "best_quality": quality_line,
        "best_value": value_line,
        "sleep_notes": sleep_notes,
        "caveats": matrix_caveats,
    }

    arena.reports_dir.mkdir(parents=True, exist_ok=True)
    result_path = arena.reports_dir / f"{args.name}-{args.split}-matrix-result.json"
    report_path = arena.reports_dir / f"{args.name}-{args.split}-matrix-report.md"
    payload = {
        "asset": args.name,
        "split": args.split,
        "engine": "cli-matrix",
        "generated_at": generated_at,
        "targets": target_labels,
        "resolved_models": resolved_models,
        "run_meta": run_meta,
        "best_quality": quality_line,
        "best_value": value_line,
        "recommendation": matrix_rec,
        "promotion_gates": gates,
        "summaries": rows,
        "details": details,
        "diffs": execution.diffs,
        "section_diffs": execution.section_diffs,
    }
    arena.save_result(result_path, payload, execution.evidence)
    args.arena_run_id = payload["run_id"]

    exec_mode = (
        f"parallel (`workers={run_stats['workers']}`)"
        if run_stats["workers"] > 1
        else "serial (`workers=1`)"
    )
    target_desc = ", ".join(
        f"`{t}` -> `{resolved_models[t]['resolved_model']}` ({resolved_models[t]['model_source']})"
        for t in target_labels
    )

    split = args.split
    md_lines = [
        f"# skill-walker Arena Matrix Report: `{args.name}` ({split})",
        "",
        "## Summary & Recommendation",
        "",
        f"> **Recommendation: {rec_headline}**",
        ">",
        f"> {rec_rationale}",
        "",
        f"- **Best quality**: {quality_line}",
        f"- **Best value (within 3pt of best quality, lowest cost)**: {value_line}",
    ]
    if sleep_notes:
        md_lines.extend(["", "### Per-Target Baseline Check", ""])
        for note in sleep_notes:
            md_lines.append(f"- {note}")
    md_lines.extend(["", "### Caveats", ""])
    for c in matrix_caveats:
        md_lines.append(f"- {c}")

    md_lines.extend(
        [
            "",
            "## Run Conditions & Criteria",
            "",
            "| Field | Value |",
            "| :--- | :--- |",
            f"| Timestamp | `{generated_at}` |",
            f"| Asset | `{args.name}` (`kind={meta.get('kind', 'unknown')}`) |",
            f"| Eval suite | `{eval_path}` (`split={split}`, `{len(cases)}` cases, `{run_stats['total_jobs']}` gen + `{run_stats['total_jobs']}` judge) |",
            f"| Targets / Resolved models | {target_desc} |",
            f"| Execution / Elapsed | {exec_mode} · **{run_stats['wall_time_sec']:.1f}s** total (timeout `120s`/call, `{run_stats['error_count']}` errors) |",
            "| Bare isolation | Isolated empty `HOME`/`CODEX_HOME` (blocks global skills/rules) |",
            "| Best quality rule | Highest avg score (tie-break: lowest cost -> fastest latency) |",
            "| Best value rule | Within `-3pt` of best score, lowest cost -> fastest latency |",
            "",
            "## Matrix Scoreboard",
            "",
            "| Target | Resolved Model | Candidate | Length | Avg Score | Pass Rate | Avg Latency | Avg Tokens | Est. Cost |",
            "| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for r in rows:
        md_lines.append(
            f"| `{r['target']}` | `{r['resolved_model']}` | `{r['id']}` | {r['prompt_chars']} | {r['avg_score']:.1f} | {r['passed']}/{r['total']} ({r['pass_rate']:.0f}%) | {r['avg_latency']:.1f}s | {r['avg_tokens']:.0f} | {_format_cost(r['total_cost_usd'], r['cost_estimated'])} |"
        )
    md_lines.extend(
        [
            "",
            "## Target × Case Summary",
            "",
            "| Target | Candidate | Case | Score | Result | Latency | Cost | Judge Reason |",
            "| :--- | :--- | :--- | ---: | :--- | ---: | ---: | :--- |",
        ]
    )
    for d in details:
        usage = d.get("usage") if isinstance(d.get("usage"), dict) else {}
        cost_str = _format_cost(float(d.get("cost_usd", 0.0)), bool(usage.get("estimated", False)))
        reason_clean = str(d.get("reason", "")).replace("|", "\\|").replace("\n", " ")
        md_lines.append(
            f"| `{d['target']}` | `{d['candidate']}` | `{d['case_id']}` | {d['score']} | {'PASS' if d['pass'] else 'FAIL'} | {d['latency']:.1f}s | {cost_str} | {reason_clean} |"
        )
    report_path.write_text("\n".join(md_lines) + "\n" + gates_markdown(gates), encoding="utf-8")

    print("\n=== Matrix Scoreboard ===")
    arena.print_table(
        ["Target", "Candidate", "Length", "Avg Score", "Pass Rate", "Avg Latency", "Avg Tokens", "Est. Cost"],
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
    print("\n" + gates_markdown(gates))
    print(f"Recommendation: {rec_headline}")
    print(f"\nBest quality (observed): {quality_line}")
    print(f"Best value   (observed): {value_line}")
    print(f"JSON                   : {result_path}")
    print(f"Report                 : {report_path}")
    arena.refresh_dashboard()
    return 0
