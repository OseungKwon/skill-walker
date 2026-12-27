"""Concise, conversation-first Markdown briefing and per-asset report renderer for skill-walker."""

from __future__ import annotations

import datetime as dt
import os
import re
from pathlib import Path
from typing import Any


_STATUS_LABEL: dict[str, tuple[str, int, str]] = {
    "promote":          ("진행 중 (승격 승인 대기)", 0, "action_ready"),
    "verify":           ("진행 중 (검증 필요)", 1, "needs_attention"),
    "failed":           ("진행 중 (후보 실패)", 2, "needs_attention"),
    "rework":           ("진행 중 (필수 규칙 실패)", 3, "needs_attention"),
    "sleep":            ("진행 중 (압축·은퇴 검토)", 4, "needs_attention"),
    "critic":           ("진행 중 (설계 진단 확인)", 5, "needs_attention"),
    "contract":         ("진행 중 (규칙 승인 대기)", 6, "needs_attention"),
    "contract_missing": ("진행 중 (규칙 미등록)", 7, "needs_attention"),
    "budget":           ("진행 중 (예산 실측 필요)", 8, "needs_attention"),
    "stale":            ("진행 중 (재평가 필요)", 9, "needs_eval"),
    "legacy":           ("진행 중 (재평가 필요)", 10, "needs_eval"),
    "blind_spot":       ("진행 전", 11, "needs_eval"),
    "healthy":          ("완료", 12, "healthy"),
    "archived":         ("완료 (과거 기록)", 13, "healthy"),
}

_VERSION_LABELS: dict[str, str] = {
    "bare": "스킬 없음",
    "champion": "현재 버전",
    "challenger_a": "점진 개선안",
    "challenger_b": "재설계안",
}

_GATE_KO: dict[str, str] = {
    "PASS": "통과",
    "FAIL": "실패",
    "UNVERIFIED": "미검증",
}

_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}


def _vlabel(cid: str) -> str:
    return _VERSION_LABELS.get(cid, cid or "-")


def _vshort(cid: str) -> str:
    return {
        "challenger_a": "점진 개선안",
        "challenger_b": "재설계안",
        "champion": "현재 버전",
        "bare": "스킬 없음",
    }.get(cid, cid or "-")


def _status_info(asset: dict[str, Any], rep: dict[str, Any] | None = None) -> tuple[str, int, str]:
    raw = str(asset.get("triage_status", "healthy"))
    if rep is None and raw in ("contract_missing", "contract", "blind_spot"):
        sub = "규칙 승인 대기" if raw == "contract" else ""
        label = f"진행 전 ({sub})" if sub else "진행 전"
        return (label, 11, "needs_eval")
    return _STATUS_LABEL.get(raw, ("완료", 12, "healthy"))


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


def _fmt_delta(value: Any, unit: str = "점") -> str:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return "—"
    sign = "+" if num > 0 else ""
    return f"{sign}{num:.1f}{unit}"


def _date_short(value: Any) -> str:
    s = str(value or "").replace("T", " ").strip()
    return s[:16] if s else "미실행"


def _esc_cell(text: Any) -> str:
    return str(text or "").replace("|", "\\|").replace("\n", " ").strip()


def _humanize_reason(msg: Any) -> str:
    s = str(msg or "").strip()
    if not s:
        return ""
    if re.search(r"\[Errno 2\].*verification/|No such file.*verification", s, re.I):
        return "독립 검증 기록이 아직 없습니다"
    if re.search(r"stale or has no matching input snapshot", s, re.I):
        return "후보가 변경되어 검증 기록을 다시 갱신해야 합니다"
    if re.search(r"Actual behavior / artifacts have not been verified", s, re.I):
        return "실제 산출물 검증이 아직 완료되지 않았습니다"
    if re.search(r"Contract UNVERIFIED", s, re.I):
        return "필수 동작 검증 증거가 필요합니다"
    if re.search(r"Contract FAIL", s, re.I):
        return "필수 동작 기준을 통과하지 못했습니다"
    if re.search(r"Every Arena case must pass", s, re.I):
        return "실패한 holdout 평가 케이스가 있습니다"
    if re.search(r"No qualifying quality/compression improvement", s, re.I):
        return "현재 버전 대비 점수·길이 개선이 부족합니다"
    if re.search(r"budget", s, re.I) and re.search(r"unverified|missing|estimated", s, re.I):
        return "실측 토큰·시간 예산 검증이 필요합니다"
    if re.search(r"latency", s, re.I):
        return "응답 시간이 허용 기준을 초과했습니다"
    if re.search(r"legacy/score-only", s, re.I):
        return "이전 형식 리포트라 재평가가 필요합니다"
    if re.search(r"No evidence", s, re.I):
        return "확인된 증거 파일이 없습니다"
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
        return "미평가"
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
    fg = asset.get("fast_gate") or {}
    insight = _best_challenger_insight(asset, rep)
    sleep = asset.get("sleep_test") or {}

    if st == "promote":
        cand = str(asset.get("review_candidate") or (insight["id"] if insight else "후보"))
        headline = f"[`{name}`](assets/{name}.md) — {_vshort(cand)} 승격 검토 준비 완료"
        bullets = []
        if insight:
            comp = f"길이 {insight['champ_chars']:,}자 → {insight['chars']:,}자 ({insight['len_pct']:+d}%)" if insight["len_pct"] is not None else ""
            bullets.append(
                f"**{_vshort(cand)}**이 **{insight['score']:.0f}점** (현재 버전 대비 {_fmt_delta(insight['score_delta'])})"
                + (f", {comp}" if comp else "")
                + "으로 모든 게이트를 통과했습니다."
            )
        bullets.append(f'→ **"{idx}번 변경 내역 보고 승격해줘"**')
        return headline, bullets

    if st == "verify":
        cand = str(asset.get("review_candidate") or (insight["id"] if insight else "후보"))
        headline = f"[`{name}`](assets/{name}.md) — 검증만 마치면 반영 검토 가능"
        bullets = []
        if insight and insight["len_pct"] is not None and insight["len_pct"] <= -15 and insight["score_delta"] >= 0:
            bullets.append(
                f"**{insight['label']}**이 현재 버전과 같은 **{insight['score']:.0f}점**을 유지하면서 길이를 **{abs(insight['len_pct'])}% 압축**({insight['champ_chars']:,}자 → {insight['chars']:,}자)했습니다."
            )
        elif insight:
            bullets.append(f"**{insight['label']}**이 최종 평가 **{insight['score']:.0f}점** ({insight['passed']}/{insight['total']} 통과)을 기록했습니다.")
        bullets.append(f'→ **"{idx}번 검증하고 변경 내역 보여줘"**')
        return headline, bullets

    if st in ("contract_missing", "contract"):
        has_eval = rep is not None
        headline = f"[`{name}`](assets/{name}.md) — 필수 규칙 확정 필요"
        bullets = []
        if has_eval and sleep.get("delta") is not None:
            bullets.append(f"현재 스킬이 없을 때보다 **{_fmt_delta(sleep['delta'])}** 높습니다. 개선 시 절대 깨지면 안 되는 필수 규칙만 확정하면 바로 진행할 수 있습니다.")
        else:
            bullets.append("개선 시 절대 깨지면 안 되는 필수 규칙을 먼저 확정해야 합니다.")
        bullets.append(f'→ **"{idx}번 필수 규칙 초안 보여줘"**')
        return headline, bullets

    if st in ("failed", "rework"):
        headline = f"[`{name}`](assets/{name}.md) — 후보 평가 실패, 원인 확인 후 재개선 필요"
        bullets = []
        if insight:
            bullets.append(
                f"**{insight['label']}**이 최종 평가 {insight['passed']}/{insight['total']} 통과에 그쳤습니다."
                + (f" (현재 버전은 스킬 없을 때보다 **{_fmt_delta(sleep['delta'])}**)" if sleep.get("delta") is not None else "")
            )
        else:
            bullets.append(str(asset.get("triage_reason") or "최근 평가에서 실패가 발생했습니다."))
        bullets.append(f'→ **"{idx}번 실패 원인 보고 다시 개선해줘"**')
        return headline, bullets

    if st == "sleep":
        headline = f"[`{name}`](assets/{name}.md) — 스킬 없이 실행한 결과와 차이 거의 없음 (압축·은퇴 검토)"
        bullets = [
            f"스킬 없이 순정 모델만 쓴 결과와 큰 차이가 없습니다 ({_sleep_cell(asset)}). 과잉 지시문을 줄이거나 은퇴할 시점입니다.",
            f'→ **"{idx}번 설계 진단해서 압축할지 은퇴할지 판단해줘"**',
        ]
        return headline, bullets

    headline = f"[`{name}`](assets/{name}.md) — {_status_info(asset)[0]}"
    bullets = [
        str(asset.get("triage_reason") or "최신 평가가 필요합니다."),
        f'→ **"{idx}번 평가 돌려줘"**',
    ]
    return headline, bullets


def _short_memo(asset: dict[str, Any], rep: dict[str, Any] | None) -> str:
    insight = _best_challenger_insight(asset, rep)
    fg = asset.get("fast_gate") or {}
    st = str(asset.get("triage_status", ""))
    if insight and insight["passed"] == insight["total"] and insight["total"] > 0:
        if insight["len_pct"] is not None and insight["len_pct"] <= -15 and insight["score_delta"] >= 0:
            return f"{insight['label']} {insight['len_pct']}% 압축 (동점)"
        if fg.get("eligible"):
            return f"{insight['label']} fast 통과"
    if insight and insight["passed"] < insight["total"]:
        return f"{insight['label']} {insight['passed']}/{insight['total']} 통과"
    if st in ("contract_missing", "contract") and rep is None:
        return "초기 설정 필요"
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
        st_ko = {"succeeded": "성공", "failed": "실패", "running": "진행 중"}.get(str(latest.get("status")), "-")
        if latest["kind"] == "auto":
            parts.append(f"`{latest.get('asset', '-')}` 자동 진화 {st_ko} ({_date_short(latest.get('started_at'))})")
        else:
            parts.append(f"전체 순회 {st_ko} ({_date_short(latest.get('started_at'))})")
    else:
        parts.append("실행 기록 없음")
    if radar.get("last_pattern_file"):
        parts.append(f"최신 동향 `{radar['last_pattern_file']}`")
    return " · ".join(parts)


def _usage_source_note(usage: dict[str, Any]) -> str:
    """Format a transparent, concise note of which local CLI logs were scanned."""
    sources = list(usage.get("sources") or [])
    ok_parts = [f"{s['name']} {s['sessions']}" for s in sources if s.get("status") == "ok" and s.get("sessions", 0) > 0]
    denied = [str(s["name"]) for s in sources if s.get("status") in ("permission_denied", "unreadable")]
    parts: list[str] = []
    if ok_parts:
        parts.append(" · ".join(ok_parts) + "세션 기준")
    if denied:
        parts.append(", ".join(denied) + " 접근 제한으로 제외")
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
    avg_delta_str = f"**{_fmt_delta(sum(deltas) / len(deltas))}**" if deltas else "미평가"
    sched_str = f"연결됨 (`{schedule.get('provider')}`)" if schedule.get("connected") else "미연결"

    meta_parts = [
        f"기준: `{now_str}`",
        f"등록 자산 {len(assets)}개",
        f"스킬 효과 평균 {avg_delta_str}",
    ]
    if pf_summary.get("unregistered_count"):
        meta_parts.append(f"미등록 로컬 스킬 **{pf_summary['unregistered_count']}개**")
    if pf_summary.get("collision_count"):
        meta_parts.append(f"트리거 충돌 의심 **{pf_summary['collision_count']}쌍**")
    if pf_summary.get("total_desc_tokens"):
        meta_parts.append(f"상주 설명 ~{pf_summary['total_desc_tokens']:,}토큰")
    meta_parts.append(f"자동 스케줄: {sched_str}")

    lines: list[str] = [
        "# skill-walker brief",
        "",
        "개인 스킬·하네스를 스킬 없이 실행한 결과와 비교해 노후화를 점검하고, 포트폴리오 전체의 충돌·비대화·은퇴 대상을 찾아 사람 승인으로 정리하는 시스템입니다.",
        "",
        f"> {' · '.join(meta_parts)}",
        "",
        "## 한눈에 보는 절감 효과",
        "",
        "| 항목 | 현재 | 설명 |",
        "| :--- | :---: | :--- |",
        f"| **매 턴 상주 설명** | ~{roi['total_desc_tokens']:,}토큰 | 활성 스킬 설명 합계 |",
        (
            f"| **정리 · 축소 후보** | **{len(roi['retire_candidates'])}개** | "
            + (
                "`"
                + "`, `".join(roi["retire_candidates"][:3])
                + ("`" if len(roi["retire_candidates"]) <= 3 else "` 외")
                + f" 정리 시 ~{roi['retire_desc_tokens']:,}토큰/턴 절감"
                if roi["retire_candidates"]
                else "스킬 없을 때와 비슷한 자산 없음"
            )
            + " |"
        ),
        (
            f"| **긴 본문 스킬** | **{roi['bloated_count']}개** | "
            + (
                f"호출 시 본문 ~{roi['bloated_body_tokens']:,}토큰 (줄이거나 스크립트로 분리 권장)"
                if roi["bloated_count"]
                else "길이가 과한 스킬 없음"
            )
            + " |"
        ),
        (
            f"| **최근 {usage_days}일 미사용** | "
            + (f"**{len(usage_unused)}개**" if usage_total_sessions > 0 else "미확인")
            + " | "
            + (
                (
                    "`"
                    + "`, `".join(usage_unused[:4])
                    + ("`" if len(usage_unused) <= 4 else f"` 외 {len(usage_unused) - 4}개")
                    + (f" ({usage_note})" if usage_note else "")
                )
                if usage_total_sessions > 0 and usage_unused
                else (
                    f"최근 {usage_days}일 내 모두 1회 이상 사용" + (f" ({usage_note})" if usage_note else "")
                    if usage_total_sessions > 0
                    else (usage_note or "읽을 수 있는 최근 로컬 로그 없음")
                )
            )
            + " |"
        ),
        (
            f"| **충돌 · 중복** | {roi['collision_count']}쌍 · {roi['duplicate_copy_count']}건 | "
            + (
                f"위험도 높음 {roi['high_collision_count']}쌍"
                if roi["high_collision_count"]
                else "즉시 조치할 고위험 충돌 없음"
            )
            + " |"
        ),
        (
            f"| **누적 반영 결과** | **{roi['promoted_count']}회** | "
            + (
                (
                    f"측정 {roi['measured_promotions']}회 기준 {roi['saved_chars']:,}자 감소 (-{roi['saved_pct']:.1f}%)"
                    if roi["saved_chars"] > 0
                    else (
                        f"측정 {roi['measured_promotions']}회 기준 {abs(roi['saved_chars']):,}자 증가 (+{abs(roi['saved_pct']):.1f}%)"
                        if roi["saved_chars"] < 0
                        else f"측정 {roi['measured_promotions']}회 기준 길이 변동 없음 (0.0%)"
                    )
                )
                if roi["measured_promotions"] and roi["saved_pct"] is not None
                else "아직 길이 비교 가능한 반영 기록 없음"
            )
            + " |"
        ),
        "",
        "## 지금 결정할 일",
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
        lines.append("- 지금 당장 손볼 자산이 없습니다. 모든 자산이 안정 유지 중입니다.")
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
            pairs = ", ".join(f"`{c['skill_a']}` ↔ `{c['skill_b']}`" for c in pf_high_collisions[:3])
            lines.append(f"{idx}. **스킬 간 트리거 충돌 의심 ({len(pf_high_collisions)}쌍): {pairs}**")
            lines.append("   - 두 스킬의 설명(description)이 크게 겹쳐 엉뚱한 스킬이 호출될 위험이 있습니다. 하나로 병합하거나 비트리거 경계를 분리하세요.")
            lines.append(f'   - → **"{idx}번 충돌 스킬 경계 분리해줘"**')
            lines.append("")
            idx += 1

        if pf_unreg:
            names_preview = ", ".join(f"`{s['name']}`" for s in pf_unreg[:5])
            extra = f" 외 {len(pf_unreg) - 5}개" if len(pf_unreg) > 5 else ""
            lines.append(f"{idx}. **미등록 로컬 스킬 {len(pf_unreg)}개 발견: {names_preview}{extra}**")
            lines.append("   - 로컬 스킬 폴더에 있지만 아직 자동 추적 대상이 아닙니다. 편입하면 다음 순회부터 노후화·은퇴 점검을 함께 받습니다.")
            lines.append(f'   - → **"{idx}번 미등록 스킬 전부 편입해줘"** (`walker discover --register`)')
            lines.append("")
            idx += 1

        if pf_missing:
            missing_names = ", ".join(f"`{m['name']}`" for m in pf_missing[:5])
            lines.append(f"{idx}. **원본 파일 누락 자산 {len(pf_missing)}개: {missing_names}**")
            lines.append("   - 등록된 원본 스킬 파일이 경로에서 사라졌습니다. 경로를 갱신하거나 은퇴 정리하세요.")
            lines.append("")
            idx += 1

        if pf_dups:
            dup_names = ", ".join(f"`{d['name']}`" for d in pf_dups[:5])
            lines.append(f"{idx}. **동일 스킬 중복 복사본 {len(pf_dups)}건: {dup_names}**")
            lines.append("   - 여러 CLI 스킬 폴더에 같은 이름의 파일이 따로 복제되어 버전이 어긋나고 있습니다. 원본 1곳으로 통합(심볼릭 링크)하세요.")
            lines.append("")
            idx += 1

        if unmeasured_setup:
            links = ", ".join(f"[`{a['name']}`](assets/{a['name']}.md)" for a in unmeasured_setup)
            lines.append(f"{idx}. **{links} — 필수 규칙 확정 후 첫 평가 필요**")
            lines.append("   - 아직 평가 전입니다. 개선 시 꼭 지켜야 할 필수 규칙 초안부터 확인하고 진행합니다.")
            lines.append(f'   - → **"{idx}번 필수 규칙 초안 보여줘"**')
            lines.append("")

    # Portfolio Diagnostics Section (cross-skill collisions, bloat, discovery)
    if pf_collisions or pf_bloated or pf_unreg or pf_missing or pf_dups:
        lines.extend([
            "---",
            "",
            "## 포트폴리오 진단 (스킬 간 충돌 · 비대화 · 동기화)",
            "",
            f"- 활성 스킬 **{pf_summary.get('active_skills', 0)}개** · 매 턴 상주 설명 합계 **~{pf_summary.get('total_desc_tokens', 0):,}토큰** · 호출 시 로드되는 본문 합계 **~{pf_summary.get('total_body_tokens', 0):,}토큰**",
            "",
        ])
        if pf_collisions:
            lines.extend([
                "### 트리거 충돌 · 중복 의심",
                "",
                "| 스킬 A | 스킬 B | 위험도 | 유사도 | 겹치는 핵심어 | 권장 조치 |",
                "| :--- | :--- | :---: | :---: | :--- | :--- |",
            ])
            for c in pf_collisions:
                sev = "**높음**" if c.get("severity") == "high" else "보통"
                shared = ", ".join(c.get("shared_terms") or [])
                lines.append(
                    f"| `{_esc_cell(c['skill_a'])}` | `{_esc_cell(c['skill_b'])}` | {sev} | {c['score']:.2f} | {_esc_cell(shared)} | {_esc_cell(c['recommendation'])} |"
                )
            lines.append("")

        if pf_bloated:
            lines.extend([
                "### 비대화 · 다이어트 후보",
                "",
                "| 스킬 | 상태 | 진단 사유 |",
                "| :--- | :---: | :--- |",
            ])
            for b in pf_bloated:
                st = "등록" if b.get("status") == "registered" else "미등록"
                lines.append(
                    f"| `{_esc_cell(b['name'])}` | {st} | {_esc_cell(', '.join(b.get('reasons') or []))} |"
                )
            lines.append("")

        if pf_dups:
            lines.extend([
                "### 동일 스킬 중복 복사본 (경로 간 드리프트)",
                "",
                "| 스킬 | 상태 | 기준 경로 | 중복 경로 |",
                "| :--- | :---: | :--- | :--- |",
            ])
            for d in pf_dups:
                st = "**내용 불일치**" if d.get("content_differs") else "동일 복사본"
                lines.append(
                    f"| `{_esc_cell(d['name'])}` | {st} | `{_esc_cell(d['primary_path'])}` | `{_esc_cell(d['duplicate_path'])}` |"
                )
            lines.append("")

        if pf_unreg:
            unreg_list = ", ".join(f"`{s['name']}` ({s['lines']}줄)" for s in pf_unreg)
            lines.append(f"- **미등록 로컬 스킬**: {unreg_list}")
        if pf_missing:
            miss_list = ", ".join(f"`{m['name']}` (`{m['source_path']}`)" for m in pf_missing)
            lines.append(f"- **원본 파일 누락**: {miss_list}")
        if pf_unreg or pf_missing:
            lines.append("")

    # Compact Asset Table
    lines.extend([
        "---",
        "",
        "## 한눈에 보는 자산 현황",
        "",
        f"| 자산 | 상태 | 최근 {usage_days}일 | 스킬 효과 (없을 때 대비) | 핵심 메모 | 상세 |",
        "| :--- | :--- | :---: | :--- | :--- | :---: |",
    ])
    for asset in sorted_assets:
        name = str(asset.get("name", ""))
        rep_idx = asset.get("representative")
        rep = reports[rep_idx] if isinstance(rep_idx, int) and 0 <= rep_idx < len(reports) else None
        st_label = _status_info(asset, rep)[0]
        memo = _short_memo(asset, rep)
        use_cell = f"{usage_counts.get(name, 0)}회" if usage_total_sessions > 0 else "—"
        lines.append(
            f"| `{_esc_cell(name)}` | {_esc_cell(st_label)} | {use_cell} | {_sleep_cell(asset)} | {_esc_cell(memo)} | [보기](assets/{name}.md) |"
        )
    lines.append("")

    # Minimal Automation & Default Config
    cfg = dict(payload.get("config") or {})
    lines.extend([
        "---",
        "",
        "## 자동화 & 기본 설정",
        "",
        f"- **최근 실행**: {_latest_automation_line(walks, autos, radar)}",
    ])
    if schedule.get("connected"):
        entries = schedule.get("entries") or []
        names = ", ".join(f"`{e.get('name', '')}`" for e in entries[:3])
        lines.append(f"- **주기 스케줄**: 연결됨 ({names})")
    else:
        lines.append('- **주기 스케줄**: 미연결 — *"평일 아침 9시마다 자동 순회 스케줄 걸어줘"*라고 말하면 설정합니다.')
    if cfg:
        lines.append(
            f"- **생성 설정**: `{cfg.get('default_cli', 'antigravity')}` · 모델 `{cfg.get('default_model', '미지정')}` · 추론 `{cfg.get('default_effort', '기본')}` · 병렬 `{cfg.get('default_jobs', 4)}`"
        )
        lines.append(
            f"- **채점 설정**: `{cfg.get('judge_cli', cfg.get('default_cli', 'antigravity'))}` · 모델 `{cfg.get('judge_model', '생성 모델과 동일')}` · 추론 `{cfg.get('judge_effort', 'low')}` · 노후 기준 `{cfg.get('stale_days', 14)}일`"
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
    mode = str(asset.get("gate_mode") or "strict")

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
        f"> 상태: **{st_label}** · 스킬 효과 (없을 때 대비): {_sleep_cell(asset)}",
        "",
        "## 지금 할 일",
        "",
    ]
    for b in action_bullets:
        lines.append(f"- {b.replace('1번', f'`{name}`')}")
    lines.append("")

    if asset.get("north_star"):
        lines.extend([
            "## 핵심 목표",
            "",
            f"> {asset['north_star']}",
            "",
        ])
        if asset.get("non_goals"):
            lines.append("**금지 사항**")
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
        split_ko = {"holdout": "최종 평가", "dev": "개선용 평가"}.get(str(rep.get("split", "")), str(rep.get("split", "-")))

        lines.extend([
            f"## 버전별 평가 비교 (`{split_ko}` · `{_date_short(rep.get('updated_at'))}`)",
            "",
            "| 버전 | 점수 | 대비 | 통과 | 길이 | 토큰 | 예산 검증 | 지연 | 반영 가능 |",
            "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
        ])
        for row in summaries:
            cid = str(row.get("id", ""))
            score = row.get("avg_score")
            is_cand = cid.startswith("challenger_")
            base = champ if is_cand else (bare if cid == "champion" else None)
            delta_txt = "—"
            if base and not row.get("errors") and not base.get("errors") and score is not None and base.get("avg_score") is not None:
                ref_lbl = "현재 대비" if is_cand else "없을 때 대비"
                delta_txt = f"{ref_lbl} {_fmt_delta(float(score) - float(base['avg_score']))}"
            chars = int(row.get("prompt_chars") or 0)
            champ_chars = int(champ.get("prompt_chars") or 0) if champ else 0
            if chars and champ_chars and is_cand:
                pct = (chars - champ_chars) / champ_chars * 100.0
                chars_txt = f"{chars:,}자 ({pct:+.0f}%)"
            else:
                chars_txt = f"{chars:,}자" if chars else "—"
            tok_txt = f"{int(round(float(row['avg_tokens']))):,}" if row.get("avg_tokens") is not None else "—"
            budget_txt = "통과" if row.get("budget_verified") else "미검증"
            lat_txt = f"{_fmt_num(row.get('avg_latency'), 1)}s" if row.get("avg_latency") is not None else "—"
            gate = gates.get(cid) if is_cand else None
            gate_txt = ("승격 가능" if gate.get("eligible") else _GATE_KO.get(str(gate.get("status", "")).upper(), "미검증")) if gate else "—"
            lines.append(
                f"| {_vlabel(cid)} | **{_fmt_num(score)}** | {delta_txt} | `{row.get('passed', 0)}/{row.get('total', 0)}` | {chars_txt} | {tok_txt} | {budget_txt} | {lat_txt} | {gate_txt} |"
            )
        lines.append("")

        # Promotion gates & contract checklist
        c_info = asset.get("contract") or {}
        non_bare = [s for s in summaries if s.get("id") != "bare"]
        budget_ok = bool(non_bare) and all(s.get("budget_verified") is True for s in non_bare)
        lines.extend([
            "## 반영 조건 점검",
            "",
            f"- **필수 규칙**: "
            + (f"승인됨 ({c_info.get('requirement_count', 0)}개)" if c_info.get("approved") else ("승인 대기" if c_info.get("exists") else "미등록")),
            f"- **토큰·시간 예산 검증**: {'통과' if budget_ok else '미검증'}",
        ])
        for cid, gate in gates.items():
            if not str(cid).split("/")[-1].startswith("challenger_"):
                continue
            g_lbl = "승격 가능" if gate.get("eligible") else _GATE_KO.get(str(gate.get("status", "")).upper(), "미검증")
            reasons = [_humanize_reason(r) for r in (gate.get("reasons") or []) if _humanize_reason(r)]
            reason_txt = " · ".join(dict.fromkeys(reasons)) if reasons else "사유 없음"
            lines.append(f"- **{_vlabel(cid)}**: `{g_lbl}` — {reason_txt}")
            reqs = gate.get("requirements") or []
            if reqs:
                lines.append("  <details><summary>세부 요구사항 " + str(len(reqs)) + "개 보기</summary>")
                lines.append("")
                for req in reqs:
                    rlbl = _GATE_KO.get(str(req.get("status", "")).upper(), "미검증")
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
            lines.extend(["## 생성 산출물", ""])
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
            lines.extend(["## 변경 내역 (Diff)", ""])
            st_map = {"removed": "삭제", "added": "추가", "compressed": "축소", "expanded": "확장", "unchanged": "유지"}
            for cid in diff_cands:
                d_lines = diffs[cid]
                adds = sum(1 for ln in d_lines if ln.startswith("+") and not ln.startswith("+++"))
                dels = sum(1 for ln in d_lines if ln.startswith("-") and not ln.startswith("---"))
                lines.append(f"### 현재 버전 → {_vlabel(cid)} (`+{adds} / -{dels}줄`)")
                lines.append("")
                s_list = sec_diffs.get(cid) or []
                if s_list:
                    lines.extend([
                        "<details><summary>섹션별 길이 변화 보기</summary>",
                        "",
                        "| 섹션 | 상태 | 현재 버전 | 후보 | 변화 |",
                        "| :--- | :---: | :---: | :---: | :---: |",
                    ])
                    for it in s_list:
                        dv = int(it.get("delta_chars") or 0)
                        lines.append(
                            f"| {_esc_cell(it.get('heading'))} | {st_map.get(str(it.get('status')), '유지')} | {int(it.get('champ_chars') or 0):,}자 | {int(it.get('cand_chars') or 0):,}자 | {dv:+,}자 |"
                        )
                    lines.extend(["", "</details>", ""])
                lines.extend([
                    f"<details><summary>Unified Diff 보기 (+{adds} / -{dels}줄)</summary>",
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
        lines.extend(["## 설계 진단", ""])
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
            "## 최근 평가·승격 이력",
            "",
            "| 시각 | 구분 | 결과 |",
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
                summary = f"현재 버전 {_fmt_num(c_row['avg_score'], 0)} vs 스킬 없음 {_fmt_num(b_row['avg_score'], 0)} ({_fmt_delta(delta)})"
            elif c_row:
                summary = f"현재 버전 {_fmt_num(c_row.get('avg_score'), 0)} ({c_row.get('passed', 0)}/{c_row.get('total', 0)})"
            else:
                summary = str(r.get("verdict") or "완료")
            lines.append(f"| `{_date_short(r.get('updated_at'))}` | `{r.get('split', '-')}` | {_esc_cell(summary)} |")
        for ev in asset_promos[:5]:
            lines.append(f"| `{_date_short(ev.get('generated_at'))}` | `승격` | **{_vshort(str(ev.get('candidate', '')))} 반영 완료** |")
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
