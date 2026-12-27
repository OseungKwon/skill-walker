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
from portfolio import DEFAULT_DISCOVER_DIRS, analyze_portfolio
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
        print(f"등록된 자산이 없다 ({workspace.ASSETS_DIR}).")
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
    _print_table(["이름", "종류", "dev", "holdout", "원본 경로"], rows)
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
            "summary": "없음 [미등록]",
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
        summary = "0건 [공백]"
    elif count < 3:
        status = "thin"
        age_part = f"{age_days}d [정체]" if age_days > stale_days else f"{age_days}d"
        summary = f"{count}건 [부족] ({age_part})"
    elif age_days > stale_days:
        status = "stale"
        summary = f"{count}건 ({age_days}d [정체])"
    else:
        status = "ok"
        summary = f"{count}건 ({age_days}d)"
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

    print("skill-walker 상태 — don't sleep. use skill-walker.")
    print(f"  엔진 레포      : {ROOT_DIR}")
    print(f"  개인 데이터 홈 : {workspace.HOME_DIR}")
    raw_cli = str(cfg.get("default_cli") or "auto").strip().lower()
    resolved_cli = workspace.resolve_default_cli(cfg)
    cli_label = f"auto → {resolved_cli}" if raw_cli in ("", "auto") else resolved_cli
    print(f"  기본 CLI       : {cli_label}")
    print(f"  자산           : {len(assets)}개")
    for asset_dir in assets:
        meta = parse_simple_mapping_yaml(asset_dir / "meta.yaml")
        hh = _holdout_health(asset_dir, holdout_stale_days)
        print(f"    - {asset_dir.name} ({meta.get('kind', 'unknown')}) — holdout: {hh['summary']}")
    print(f"  패턴 카드      : {len(patterns)}개")
    for pat in patterns:
        print(f"    - {pat.name}")
    print(f"  리포트         : {len(reports)}개 (최근 5개)")
    for rep in reports[-5:]:
        print(f"    - {rep.name}")
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    name = args.name.strip()
    if not re.match(r"^[a-z0-9][a-z0-9_-]*$", name):
        print(
            f"오류: 자산 이름 '{name}'이 올바르지 않다. 소문자·숫자·'-'·'_'만 쓸 수 있다.",
            file=sys.stderr,
        )
        return 1

    target = workspace.ASSETS_DIR / name
    if target.exists():
        print(f"오류: 자산 '{name}'이 이미 있다 ({target})", file=sys.stderr)
        return 1
    if not workspace.TEMPLATE_DIR.exists():
        print(f"오류: 템플릿 디렉터리가 없다 ({workspace.TEMPLATE_DIR})", file=sys.stderr)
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

    print(f"자산 '{name}'({args.kind})을 등록했다: {target}")
    return 0


def _discover_dirs_from_config(cfg: dict[str, Any], cli_paths: list[str] | None = None) -> list[str]:
    if cli_paths:
        return [p for p in cli_paths if str(p).strip()]
    disc_cfg = cfg.get("discover")
    if isinstance(disc_cfg, dict) and isinstance(disc_cfg.get("paths"), list):
        paths = [str(p).strip() for p in disc_cfg["paths"] if str(p).strip()]
        if paths:
            return paths
    if isinstance(cfg.get("discover_paths"), list):
        paths = [str(p).strip() for p in cfg["discover_paths"] if str(p).strip()]
        if paths:
            return paths
    return list(DEFAULT_DISCOVER_DIRS)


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
        print(f"오류: 템플릿 디렉터리가 없다 ({workspace.TEMPLATE_DIR})", file=sys.stderr)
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
        f"포트폴리오 진단: 전체 {summary.get('active_skills', 0)}개 활성 스킬 "
        f"(등록 {summary.get('registered_count', 0)}, 미등록 {summary.get('unregistered_count', 0)}, "
        f"원본 누락 {summary.get('missing_source_count', 0)})"
    )
    if scanned:
        print(f"스캔 경로: {', '.join(scanned)}")
    print(
        f"매 턴 상주 설명 합계: ~{summary.get('total_desc_tokens', 0):,}토큰 · "
        f"호출 시 로드 본문 합계: ~{summary.get('total_body_tokens', 0):,}토큰"
    )

    unreg = portfolio.get("unregistered") or []
    if unreg:
        print("\n[미등록 로컬 스킬]")
        _print_table(
            ["스킬", "줄수", "추정토큰", "경로"],
            [
                [s["name"], str(s["lines"]), f"~{s['body_tokens']:,}", s["source_path"]]
                for s in unreg
            ],
        )

    missing = portfolio.get("missing_sources") or []
    if missing:
        print("\n[원본 파일 누락 (은퇴/정리 후보)]")
        _print_table(
            ["자산", "기존 경로"],
            [[m["name"], m["source_path"] or "-"] for m in missing],
        )

    dups = portfolio.get("duplicate_copies") or []
    if dups:
        print("\n[동일 스킬 중복 복사본 (경로 간 드리프트)]")
        _print_table(
            ["스킬", "내용 일치", "기준 경로", "중복 경로"],
            [
                [
                    d["name"],
                    "불일치(드리프트)" if d["content_differs"] else "동일(심볼릭링크 권장)",
                    d["primary_path"],
                    d["duplicate_path"],
                ]
                for d in dups
            ],
        )

    collisions = portfolio.get("collisions") or []
    if collisions:
        print("\n[스킬 간 트리거 충돌·중복 의심]")
        _print_table(
            ["스킬 A", "스킬 B", "위험도", "유사도", "겹치는 핵심어"],
            [
                [
                    c["skill_a"],
                    c["skill_b"],
                    "높음" if c["severity"] == "high" else "보통",
                    f"{c['score']:.2f}",
                    ", ".join(c["shared_terms"][:6]),
                ]
                for c in collisions
            ],
        )

    bloated = portfolio.get("bloated") or []
    if bloated:
        print("\n[비대화 / 다이어트 후보]")
        _print_table(
            ["스킬", "상태", "사유"],
            [
                [
                    b["name"],
                    "등록" if b["status"] == "registered" else "미등록",
                    ", ".join(b["reasons"]),
                ]
                for b in bloated
            ],
        )


def cmd_discover(args: argparse.Namespace) -> int:
    cfg = parse_simple_mapping_yaml(workspace.CONFIG_PATH)
    search_dirs = _discover_dirs_from_config(cfg, getattr(args, "paths", None))
    portfolio = analyze_portfolio(search_dirs, _registered_asset_metas())

    if getattr(args, "json_out", False):
        print(json.dumps(portfolio, ensure_ascii=False, indent=2))
        return 0

    _print_portfolio_summary(portfolio)

    unreg = portfolio.get("unregistered") or []
    if getattr(args, "register", False):
        added = _register_discovered_skills(unreg, dry_run=bool(getattr(args, "dry_run", False)))
        if not added:
            print("\n새로 편입할 미등록 스킬이 없다.")
        elif getattr(args, "dry_run", False):
            print(f"\n[dry-run] 자동 편입 예정 ({len(added)}개): {', '.join(added)}")
        else:
            print(f"\n미등록 스킬 {len(added)}개를 자동 편입했다: {', '.join(added)}")
            workspace._auto_refresh_dashboard()
    elif unreg:
        print(f"\n팁: '{WALKER_CMD} discover --register'로 미등록 스킬 {len(unreg)}개를 한 번에 편입할 수 있다.")
    return 0


def cmd_capture(args: argparse.Namespace) -> int:
    asset_dir = workspace.ASSETS_DIR / args.name
    if not asset_dir.is_dir():
        print(f"오류: 자산 '{args.name}'을 찾을 수 없다 ({workspace.ASSETS_DIR})", file=sys.stderr)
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
            print(f"오류: {exc}", file=sys.stderr)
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
                print(f"오류: 트레이스 추출 파싱 실패: {exc}", file=sys.stderr)
                return 1
        else:
            extracted = extract_case_heuristic(trace_text)
        inp = inp or extracted["input"]
        expected = expected or extracted["expected"]
        rubric = rubric or extracted["rubric"]
        reason = reason or extracted["reason"]

    if not inp or not expected:
        print("오류: --input 과 --expected 를 지정하거나 --from-trace <file> 을 사용하라.", file=sys.stderr)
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
        print(f"[dry-run] {eval_path} 에 추가될 케이스 미리보기:")
        print("\n".join(entry_lines))
        return 0

    with eval_path.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(entry_lines))

    print(f"{case_id} 케이스를 추가했다: {eval_path}")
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
                "default_cli: auto  # auto (현재 실행 환경 자동 감지) | claude | codex | antigravity",
                content,
                count=1,
                flags=re.MULTILINE,
            )
        dst.write_text(content, encoding="utf-8")
        created.append(str(dst))

    print(f"skill-walker 초기화 완료: {target_home}")
    print(f"  기본 CLI   : auto (현재 환경 감지: {detected_cli})")
    print(f"  생성       : {len(created)}개")
    for path in created:
        print(f"    + {path}")
    if skipped:
        print(f"  건너뜀     : 기존 파일 {len(skipped)}개 (덮어쓰려면 --force)")
        for path in skipped:
            print(f"    - {path}")
    print("\n다음 단계:")
    print(f"  1. {WALKER_CMD} init <name> --kind skill --source ~/.agents/skills/<name>/SKILL.md")
    print(f"  2. {WALKER_CMD} radar --cli {detected_cli}")
    print(f"  3. {WALKER_CMD} walk --cli {detected_cli}")
    return 0
