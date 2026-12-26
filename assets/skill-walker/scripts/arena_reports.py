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
        f"# skill-walker Arena 리포트: `{asset_name}` ({split})",
        "",
        "## 결론 및 추천",
        "",
    ]
    if rec:
        lines.append(f"> **추천: {rec['headline']}**")
        lines.append(">")
        lines.append(f"> {rec['rationale']}")
        if rec.get("next_step"):
            lines.append(">")
            lines.append(f"> **다음 단계:** {rec['next_step']}")
        lines.append("")
        if rec.get("caveats"):
            lines.append("### 판정 해석 시 참고 사항")
            lines.append("")
            for c in rec["caveats"]:
                lines.append(f"- {c}")
            lines.append("")
    else:
        lines.append(f"- 스킬 필요성 점검: **{verdict}**")
        if promotion:
            lines.append(f"- 승격 판정: **{promotion}**")
        lines.append("")

    exec_mode = f"병렬 (`workers={workers}`)" if workers > 1 else "순차 (`workers=1`)"
    model_display = (
        f"`{resolved_model}` (요청: `{requested_model}`, 출처: `{model_source}`)"
        if resolved_model != requested_model
        else f"`{resolved_model}` (출처: `{model_source}`)"
    )
    cost_basis = "pricing.yaml (일부 글자 수 추정치 포함)" if any_estimated else "pricing.yaml (CLI 실측 토큰 기준)"

    lines.extend(
        [
            "## 실행 조건 및 판정 기준",
            "",
            "| 항목 | 값 |",
            "| :--- | :--- |",
            f"| 실행 시각 | `{generated_at}` |",
            f"| 대상 자산 | `{asset_name}` (`kind={asset_kind}`) |",
            f"| 평가셋 | `{eval_path or split}` (`split={split}`, `{case_count}건`, 생성 `{total_jobs}`회 + 채점 `{total_jobs}`회) |",
            f"| 실행 CLI / 모델 | `cli` (`{cli_name}`) · {model_display} |",
            f"| 채점기 | `{cli_name}` · `{resolved_model}` (LLM 채점, 기본 통과 기준 `>= 70점`) |",
            f"| 실행 방식 / 총 소요 시간 | {exec_mode} · 전체 **{wall_time:.1f}s** (호출당 타임아웃 `{timeout_sec}s`, 오류 `{error_count}건`) |",
            "| Bare 격리 방식 | 임시 빈 `HOME`/`CODEX_HOME` 격리 (전역 스킬·사용자 규칙 차단) |",
            f"| 비용 산정 기준 | {cost_basis} |",
            "| 스킬 축소·교체 경고 기준 | `스킬 없음 >= 현재 스킬 - 5점`이면 과잉 설계·노후화 경고 |",
            "| 필수 승격 게이트 | 계약의 모든 항목과 실제 산출물 증거 PASS + holdout 전체 통과 + 현재 입력 해시 일치 |",
            "| 승격 기준 | `점수 > Champion` 또는 (`점수 >= Champion - 2점` 및 규칙 길이 `>= 30%` 축소) |",
            "| 지연 시간 회귀 게이트 | 평균 지연 시간이 Champion 대비 `+35%` 초과하면 승격 보류 |",
            "",
        ]
    )

    if candidates_meta:
        lines.extend(
            [
                "### 평가 후보 목록",
                "",
                "| 후보 | 역할 | 규칙 길이(자) | 경로 |",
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
            "## 요약 점수표",
            "",
            "| 후보 | 규칙 길이 | 평균 점수 | Champion 대비 | 통과율 | 평균 지연 | 평균 토큰 | 추정 비용 | 평균 출력 길이 |",
            "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for s in summaries:
        cost_str = _format_cost(
            float(s.get("total_cost_usd", 0.0)), bool(s.get("cost_estimated", False))
        )
        if champ and s["id"] != "champion":
            delta_str = f"{s['avg_score'] - champ['avg_score']:+.1f}점 / 지연 {_fmt_pct_delta(s['avg_latency'], champ['avg_latency'])}"
        else:
            delta_str = "기준"
        lines.append(
            f"| `{s['id']}` | {s['prompt_chars']} | {s['avg_score']:.1f} | {delta_str} | {s['passed']}/{s['total']} ({s['pass_rate']:.0f}%) | {s['avg_latency']:.1f}s | {s.get('avg_tokens', 0):.0f} | {cost_str} | {s['avg_chars']:.0f} |"
        )
    lines.append("")
    lines.append(f"- **스킬 필요성 점검**: {verdict}")
    if promotion:
        lines.append(f"- **승격 판정**: {promotion}")

    lines.extend(["", "## 케이스별 상세 결과", ""])
    for d in details:
        mark = "PASS" if d["pass"] else "FAIL"
        usage = d.get("usage") if isinstance(d.get("usage"), dict) else {}
        in_tok = _to_int(usage.get("input_tokens"))
        cached_tok = _to_int(usage.get("cached_tokens"))
        out_tok = _to_int(usage.get("output_tokens"))
        tot_tok = in_tok + out_tok
        cost_str = _format_cost(float(d.get("cost_usd", 0.0)), bool(usage.get("estimated", False)))
        lines.append(
            f"### `{d['candidate']}` × `{d['case_id']}` — **{d['score']}점 ({mark})**"
        )
        lines.append(f"- **채점 사유**: {d['reason']}")
        lines.append(
            f"- **지표**: 지연 `{d['latency']:.1f}s` · 토큰 `{tot_tok}` (입력 `{in_tok}`, 캐시 `{cached_tok}`, 출력 `{out_tok}`) · 비용 `{cost_str}` · 출력 길이 `{d['chars']}자`"
        )
        if d.get("input"):
            lines.append(f"- **입력**: {str(d['input']).strip().replace(chr(10), ' ')}")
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
                              headline="승격 보류: 필수 요구사항·증거·Arena 게이트를 모두 통과한 후보가 없다.",
                              rationale="평균 점수와 압축률은 진단용이다. 요구사항·증거·사용량 예산의 FAIL/UNVERIFIED 항목은 승격할 수 없다.",
                              next_step="게이트 사유를 확인한다. 증거만 갱신했으면 view 또는 promote 미리보기에서 다시 판단하고, 평가 입력이나 측정이 바뀌면 Arena를 실행한다.")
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
            "headline": f"부분 평가 완료 ({', '.join(s['id'] for s in summaries)})",
            "rationale": "champion/bare 비교가 포함되지 않아 진단 전용 부분 결과입니다.",
            "next_step": "전체 비교·승격 검토 시 champion, bare를 함께 실행하세요.",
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
            headline = f"`{best['id']}` 승격을 추천한다."
            rationale = (
                f"Champion 대비 점수가 **{score_diff:+.1f}점**({best['avg_score']:.1f} vs {champ['avg_score']:.1f}), "
                f"규칙 길이가 **{size_pct}**({best['prompt_chars']} vs {champ['prompt_chars']}자), "
                f"평균 지연 시간이 **{lat_pct}**({best['avg_latency']:.1f}s vs {champ['avg_latency']:.1f}s), "
                f"추정 비용이 **{cost_pct}**({best_cost} vs {champ_cost}) 변화해 승격 기준을 충족했다."
            )
            next_step = f"`{arena.walker_command} promote {asset_name} {best['id']}`로 변경 내역을 확인한 뒤 `--apply`를 적용한다."
        elif promotion.startswith("REVIEW "):
            action = "REVIEW"
            target = best["id"]
            headline = f"`{best['id']}`는 즉시 승격 대신 수동 검토(REVIEW)를 추천한다."
            rationale = (
                f"품질·길이 조건은 충족({best['avg_score']:.1f} vs {champ['avg_score']:.1f}점, 규칙 길이 {size_pct})했으나, "
                f"평균 지연 시간이 Champion 대비 **{lat_pct}**({best['avg_latency']:.1f}s vs {champ['avg_latency']:.1f}s) "
                f"느려져 지연 시간 회귀 게이트(+35%)에 걸렸다."
            )
            next_step = f"`{arena.walker_command} arena {asset_name} --split {split} --cli {cli_name} -j 1`로 순차 재측정을 실행한다."
        else:
            action = "KEEP"
            target = "champion"
            focus_summary = champ
            headline = "현재 Champion 유지를 추천한다."
            rationale = (
                f"최고 후보 `{best['id']}`({best['avg_score']:.1f}점, 규칙 길이 {size_pct}, 지연 시간 {lat_pct}, 비용 {cost_pct})가 "
                f"승격 기준(점수 우위 또는 2점 이내 + 규칙 길이 30% 이상 축소)을 넘지 못했다."
            )
            next_step = f"구조 점검이 필요하면 `{arena.walker_command} critic {asset_name}`으로 설계 진단을 실행한다."
    else:
        if verdict.startswith("SLEEP-TEST WARNING"):
            action = "COMPRESS_OR_REDESIGN"
            target = "champion"
            headline = "Champion 압축 또는 재설계(`critic` / `evolve`)를 추천한다."
            rationale = (
                f"스킬 없는 Bare({bare['avg_score']:.1f}점)가 Champion({champ['avg_score']:.1f}점)과 "
                f"**{abs(score_delta_bare):.1f}점** 이내로 근접(경고 기준: 5점 이내)해, "
                f"현재 규칙({champ['prompt_chars']}자)이 과잉 설계됐거나 모델 기본 능력에 따라잡혔을 수 있다."
            )
            next_step = f"`{arena.walker_command} critic {asset_name}` 또는 `{arena.walker_command} evolve {asset_name} --run-arena`를 실행한다."
        else:
            action = "KEEP_EFFECTIVE"
            target = "champion"
            headline = "현재 Champion 유지를 추천한다 (스킬 유효)."
            rationale = (
                f"스킬 없는 Bare({bare['avg_score']:.1f}점, {bare['avg_latency']:.1f}s) 대비 "
                f"Champion({champ['avg_score']:.1f}점, {champ['avg_latency']:.1f}s)이 "
                f"**{score_delta_bare:+.1f}점** 앞서 규칙의 실효성이 확인됐다."
            )
            next_step = f"경량화·대안 탐색이 필요하면 `{arena.walker_command} evolve {asset_name} --run-arena`를 실행한다."

    caveats: list[str] = []
    workers = int(run_meta.get("workers", 1))
    case_count = int(run_meta.get("case_count", 0))
    error_count = int(run_meta.get("error_count", 0))

    if workers > 1:
        caveats.append(
            f"**병렬 실행 지연 영향**: `workers={workers}`로 동시 실행되어 개별 평균 지연 시간에 호출 경합이 포함될 수 있다. "
            f"지연 시간을 정밀하게 비교하려면 `-j 1`로 순차 실행한다."
        )
    if focus_summary["passed"] < focus_summary["total"]:
        caveats.append(
            f"**부분 통과 주의**: 추천 대상 `{focus_summary['id']}`는 평균 {focus_summary['avg_score']:.1f}점이지만 "
            f"통과율이 **{focus_summary['passed']}/{focus_summary['total']} ({focus_summary['pass_rate']:.0f}%)**이다. "
            f"아래 실패 케이스의 채점 사유를 확인한다."
        )
    if case_count < 3:
        caveats.append(
            f"**소표본 주의**: 평가 케이스가 {case_count}건으로 적어 단일 케이스 변동이 평균 점수에 크게 영향을 준다."
        )
    if error_count > 0:
        caveats.append(
            f"**실행 오류 발생**: 평가 중 총 **{error_count}건**의 CLI 호출 오류가 발생해 0점 처리됐다."
        )
    if any(bool(s.get("cost_estimated", False)) for s in summaries):
        caveats.append(
            "**추정 토큰 포함**: 일부 호출에서 CLI 토큰 사용량이 반환되지 않아 글자 수 기반 추정치(`~$`)가 포함됐다."
        )
    caveats.append(
        f"**채점기 조건**: 생성과 동일한 백엔드(`{cli_name}` / `{resolved_model}`)가 채점을 수행했다."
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
        f"Arena: {args.name} (종류={meta.get('kind', 'unknown')}, 평가셋={args.split}, 엔진=cli, cli={cli_name}, 모델={model or 'default'}{effort_label})"
    )
    print(f"평가셋 : {eval_path} ({len(cases)}건)")
    print("후보:")
    arena.print_table(
        ["후보", "역할", "경로"],
        [[cid, desc, path] for cid, path, desc, _ in candidate_specs],
    )

    if args.dry_run:
        print(
            f"\n[dry-run] '{cli_name}'(모델={model or 'default'}{effort_label})로 생성 {len(candidate_specs) * len(cases)}회 + 채점 {len(candidate_specs) * len(cases)}회를 실행할 예정이다."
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
                f"SLEEP-TEST WARNING · 스킬 축소·교체 권장 "
                f"(스킬 없음 {bare_score:.1f} vs 현재 스킬 {champ_score:.1f}, Δ={delta:+.1f}) "
                "— 순정 모델과 비슷하거나 낮아, 짧은 후보로 교체하거나 축소·은퇴를 검토한다"
            )
        else:
            verdict = (
                f"CHAMPION EFFECTIVE · 스킬 유지 유효 "
                f"(현재 스킬 {champ_score:.1f} vs 스킬 없음 {bare_score:.1f}, Δ={delta:+.1f})"
            )
    else:
        verdict = "PARTIAL ARENA · 일부 후보만 실행됨 (스킬 필요성 비교에는 champion,bare가 모두 필요하다)"

    gates = arena._gate_summaries(
        args.name, summaries, candidate_specs, args.split, execution.contracts,
        inputs_changed=execution.evidence.get("inputs_changed", False),
    )
    eligible = [row for row in summaries if row["id"].startswith("challenger_")
                and gates[row["id"]]["eligible"]]
    best = max(eligible, key=lambda row: (row["avg_score"], -row["prompt_chars"])) if eligible else None
    promotion = f"PROMOTE {best['id']} · 필수 게이트 전체 PASS (최종 사람 검토 필요)" if best else "BLOCKED: 필수 요구사항·검증 증거·Arena 게이트 미충족"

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

    print("\n=== 점수표 ===")
    arena.print_table(
        [
            "후보",
            "규칙 길이",
            "평균 점수",
            "통과율",
            "평균 지연",
            "평균 토큰",
            "추정 비용",
            "평균 출력 길이",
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
    print(f"\n스킬 필요성 : {verdict}")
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
                f"{pick['id']}(점수 {pick['avg_score']:.1f}, 길이 {pick['prompt_chars']}자)를 검증해 교체 검토"
            )
        else:
            action_hints.append("스킬을 축소·은퇴하거나 새 후보(evolve)를 생성해 다시 비교")
    if len(cases) < 5:
        action_hints.append(f"{args.split} {len(cases)}건으로 표본 부족 → 케이스 추가 권장")
    if action_hints:
        print(f"다음 행동   : {' / '.join(action_hints)}")
    if promotion:
        print(f"승격 판정   : {promotion}")
    print(f"JSON        : {result_path}")
    print(f"리포트      : {report_path}")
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
        f"Arena 매트릭스: {args.name} (종류={meta.get('kind', 'unknown')}, 평가셋={args.split}, 대상={', '.join(target_labels)})"
    )
    print(f"평가셋 : {eval_path} ({len(cases)}건)")
    arena.print_table(
        ["후보", "역할", "경로"],
        [[cid, desc, path] for cid, path, desc, _ in candidate_specs],
    )
    if args.dry_run:
        print(
            f"\n[dry-run] 대상 {len(norm_targets)}개에서 생성 {total_calls}회 + 채점 {total_calls}회를 실행할 예정이다."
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
        f"(점수 {best_quality['avg_score']:.1f}, {_format_cost(best_quality['total_cost_usd'], best_quality['cost_estimated'])}, {best_quality['avg_latency']:.1f}s)"
    )
    value_line = (
        f"{best_value['target']} / {best_value['id']} "
        f"(점수 {best_value['avg_score']:.1f}, {_format_cost(best_value['total_cost_usd'], best_value['cost_estimated'])}, {best_value['avg_latency']:.1f}s)"
    )

    generated_at = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    matrix_caveats: list[str] = []
    if run_stats["workers"] > 1:
        matrix_caveats.append(
            f"**병렬 실행 지연 영향**: `workers={run_stats['workers']}`로 동시 실행되어 개별 평균 지연 시간에 경합이 포함될 수 있다. 정밀 비교 시 `-j 1`로 실행한다."
        )
    if len(cases) < 3:
        matrix_caveats.append(
            f"**소표본 주의**: 평가 케이스가 {len(cases)}건으로 적어 단일 케이스 변동 폭이 크다."
        )
    if run_stats["error_count"] > 0:
        matrix_caveats.append(
            f"**실행 오류 발생**: 평가 중 총 **{run_stats['error_count']}건**의 CLI 호출 오류가 발생해 0점 처리됐다."
        )
    if any(bool(r.get("cost_estimated", False)) for r in rows):
        matrix_caveats.append(
            "**추정 토큰 포함**: 일부 대상에서 글자 수 기반 추정치(`~$`)가 포함됐다."
        )
    matrix_caveats.append(
        "**대상별 자체 채점**: 각 대상은 자신의 CLI/모델을 채점기로 사용했다."
    )

    if (
        best_value["target"] == best_quality["target"]
        and best_value["id"] == best_quality["id"]
    ):
        rec_headline = f"`{best_quality['target']}` + `{best_quality['id']}` 조합을 추천한다 (최고 품질·최고 가성비 동시 1위)."
        rec_rationale = (
            f"평균 **{best_quality['avg_score']:.1f}점**(통과율 {best_quality['passed']}/{best_quality['total']}), "
            f"평균 지연 **{best_quality['avg_latency']:.1f}s**, 추정 비용 **{_format_cost(best_quality['total_cost_usd'], best_quality['cost_estimated'])}**로 "
            f"최고 품질과 최고 가성비 기준을 모두 충족했다."
        )
    else:
        cost_delta = _fmt_pct_delta(best_value["total_cost_usd"], best_quality["total_cost_usd"])
        lat_delta = _fmt_pct_delta(best_value["avg_latency"], best_quality["avg_latency"])
        rec_headline = f"최고 가성비 기준 `{best_value['target']}` + `{best_value['id']}`(최고 품질 기준 `{best_quality['target']}` + `{best_quality['id']}`)을 추천한다."
        rec_rationale = (
            f"`{best_value['target']} / {best_value['id']}`는 최고 품질({best_quality['avg_score']:.1f}점)과 "
            f"**{best_value['avg_score'] - best_quality['avg_score']:+.1f}점** 차이(3점 이내)를 유지하면서 "
            f"비용 **{cost_delta}**, 지연 시간 **{lat_delta}** 이점을 보였다."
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
        rec_headline = f"`{safe_best['target']} / {safe_best['id']}`만 필수 게이트를 통과한 후보 중 승격 검토 대상으로 추천한다."
        rec_rationale = "계약 검증 PASS, Arena 전체 통과, 품질·압축 및 지연 시간 조건 충족. 실제 반영은 사람 검토 후 수행한다."
    else:
        rec_headline = "승격 보류: 필수 요구사항·증거·Arena 게이트를 모두 통과한 후보가 없다."
        rec_rationale = "최고 품질·최고 가성비는 관측 점수 순위일 뿐 승격 추천이 아니다."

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
        f"병렬 (`workers={run_stats['workers']}`)"
        if run_stats["workers"] > 1
        else "순차 (`workers=1`)"
    )
    target_desc = ", ".join(
        f"`{t}` → `{resolved_models[t]['resolved_model']}` ({resolved_models[t]['model_source']})"
        for t in target_labels
    )

    split = args.split
    md_lines = [
        f"# skill-walker Arena 매트릭스 리포트: `{args.name}` ({split})",
        "",
        "## 결론 및 추천",
        "",
        f"> **추천: {rec_headline}**",
        ">",
        f"> {rec_rationale}",
        "",
        f"- **최고 품질**: {quality_line}",
        f"- **최고 가성비 (최고점 3점 이내 중 최저 비용)**: {value_line}",
    ]
    if sleep_notes:
        md_lines.extend(["", "### 대상별 스킬 필요성 점검 요약", ""])
        for note in sleep_notes:
            md_lines.append(f"- {note}")
    md_lines.extend(["", "### 판정 해석 시 참고 사항", ""])
    for c in matrix_caveats:
        md_lines.append(f"- {c}")

    md_lines.extend(
        [
            "",
            "## 실행 조건 및 판정 기준",
            "",
            "| 항목 | 값 |",
            "| :--- | :--- |",
            f"| 실행 시각 | `{generated_at}` |",
            f"| 대상 자산 | `{args.name}` (`kind={meta.get('kind', 'unknown')}`) |",
            f"| 평가셋 | `{eval_path}` (`split={split}`, `{len(cases)}건`, 생성 `{run_stats['total_jobs']}`회 + 채점 `{run_stats['total_jobs']}`회) |",
            f"| 대상 / 감지 모델 | {target_desc} |",
            f"| 실행 방식 / 총 소요 시간 | {exec_mode} · 전체 **{run_stats['wall_time_sec']:.1f}s** (호출당 타임아웃 `120s`, 오류 `{run_stats['error_count']}건`) |",
            "| Bare 격리 방식 | 임시 빈 `HOME`/`CODEX_HOME` 격리 (전역 스킬·사용자 규칙 차단) |",
            "| 최고 품질 기준 | 최고 평균 점수 (동점 시 최저 비용 → 최단 지연) |",
            "| 최고 가성비 기준 | 최고점 `-3점` 이내 후보 중 최저 비용 → 최단 지연 |",
            "",
            "## 매트릭스 점수표",
            "",
            "| 대상 | 감지 모델 | 후보 | 규칙 길이 | 평균 점수 | 통과율 | 평균 지연 | 평균 토큰 | 추정 비용 |",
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
            "## 대상 × 케이스별 결과 요약",
            "",
            "| 대상 | 후보 | 케이스 | 점수 | 결과 | 지연 | 비용 | 채점 사유 |",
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

    print("\n=== 매트릭스 점수표 ===")
    arena.print_table(
        ["대상", "후보", "규칙 길이", "평균 점수", "통과율", "평균 지연", "평균 토큰", "추정 비용"],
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
    print(f"승격 추천: {rec_headline}")
    print(f"\n최고 품질 (관측 순위): {quality_line}")
    print(f"최고 가성비 (관측 순위): {value_line}")
    print(f"JSON         : {result_path}")
    print(f"리포트      : {report_path}")
    arena.refresh_dashboard()
    return 0
