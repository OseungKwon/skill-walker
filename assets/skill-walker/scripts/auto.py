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
    print(f"자동 진화 (auto): {name} (모드={mode}, Track={tracks}, cli={cli_name}, 모델={model or 'default'})")
    print("  단계: 1) 후보 생성(evolve) → 2) holdout Arena → 3) 통과 가능 후보 검증(verify) → 4) 최종 요약 1장")
    if dry_run:
        print("\n[dry-run] 실제 호출 없이 파이프라인 계획만 확인했다.")
        return 0

    for _n in prepare_asset(asset_dir):
        print(f"  [사전 정리] {_n}")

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
            print(f"오류: 후보 생성(evolve) 중 예외 발생: {err_msg}", file=sys.stderr)
            if "authentication required" in err_msg.lower():
                print("안내: CLI 인증이 필요합니다. 로컬 터미널에서 로그인 상태를 확인하고 일반 권한으로 실행하세요.", file=sys.stderr)
            auto_record["stages"]["evolve"] = "failed"
            _finish_auto("failed", f"후보 생성(evolve) 오류: {err_msg[:240]}")
            return 1
        stage_seconds["evolve"] = time.monotonic() - stage_start
        auto_record["stages"]["evolve"] = "succeeded" if rc == 0 else "failed"
        write_history("auto", run_id, auto_record)
        if rc != 0:
            _finish_auto("failed", "후보 생성(evolve) 실패")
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
        print("  기존 최종 비교 결과와 현재 검증 증거로 승격 판단을 갱신한다.")
    else:
        stage_start = time.monotonic()
        try:
            rc = evaluate(arena_ns)
        except Exception as exc:
            stage_seconds["holdout"] = time.monotonic() - stage_start
            err_msg = str(exc)
            print(f"오류: holdout Arena 중 예외 발생: {err_msg}", file=sys.stderr)
            auto_record["stages"]["arena"] = "failed"
            _finish_auto("failed", f"holdout Arena 오류: {err_msg[:240]}")
            return 1
        stage_seconds["holdout"] = time.monotonic() - stage_start
        auto_record["stages"]["arena"] = "succeeded" if rc == 0 else "failed"
        auto_record["arena_run_id"] = str(getattr(arena_ns, "arena_run_id", "") or "")
        write_history("auto", run_id, auto_record)
        if rc != 0:
            _finish_auto("failed", "holdout Arena 실행 실패")
            return rc

        rep = load_result(report_path)
        if not auto_record["arena_run_id"] or rep.get("run_id") != auto_record["arena_run_id"]:
            print("오류: 이번 holdout 실행의 리포트를 찾을 수 없다.", file=sys.stderr)
            _finish_auto("failed", "이번 holdout Arena 리포트 누락 또는 불일치")
            return 1
    by_id = {s["id"]: s for s in rep.get("summaries", []) if isinstance(s, dict)}
    champ_row = by_id.get("champion")
    challengers = [s for s in rep.get("summaries", []) if str(s.get("id", "")).startswith("challenger_")]
    if not challengers:
        auto_record["stages"]["verify"] = "skipped"
        print("\n[요약] 비교할 challenger 후보가 없다.")
        _finish_auto("succeeded", "비교할 challenger 후보 없음")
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
        print("  최종 비교에서 반영 조건을 충족할 수 있는 후보가 없어 후속 평가와 독립 검증을 생략한다.")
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
                print(f"오류: dev Arena 중 예외 발생: {exc}", file=sys.stderr)
                dev_rc = 1
            finally:
                stage_seconds["dev"] = time.monotonic() - stage_start
            if dev_rc == 0:
                dev_rep_path = reports_dir / f"{name}-dev-{cli_name}-result.json"
                if dev_rep_path.is_file():
                    dev_rep = json.loads(dev_rep_path.read_text(encoding="utf-8"))
                    lines = [f"# {best_id} dev Arena 실제 출력 증거\n"]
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
                        print(f"오류: 독립 검증(verify) 중 예외 발생: {exc}", file=sys.stderr)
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

    print("\n=== 자동 진화 최종 요약 (결정 1회) ===")
    candidate_label = "검토 후보" if viable else "비교 후보"
    print(f"  {candidate_label} : {best_id} (모드={mode}, 검증={verify_status})")
    print(f"  성능 비교 : Champion {c_score:.1f} ({c_chars}자) → {best_id} {b_score:.1f} ({b_chars}자, {len_pct:+.1f}%)")
    print(f"  승격 판단 : {reason}")
    if ok:
        print(f"  적용 명령 : {walker_command} promote {name} {best_id} --mode {mode} --apply")
    else:
        print(f"  미리보기  : {walker_command} promote {name} {best_id} --mode {mode}")
    try:
        _imp = render_improvement(name, rep, best_id)
        if _imp:
            (reports_dir / f"{name}-improvement.md").write_text(_imp, encoding="utf-8")
            print("\n=== 무엇이 개선됐나 ===")
            print(_imp)
    except Exception as exc:  # report must never break the pipeline
        print(f"안내: 개선 리포트 생성 실패: {exc}", file=sys.stderr)
    refresh_dashboard()
    return 0
