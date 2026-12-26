"""Generate candidates, synthesize radar cards, and diagnose skill design."""
from __future__ import annotations

import arena_command
import argparse
import datetime as dt
import json
import model_cli
import re
import sys
import tempfile
import workspace
from concurrent.futures import ThreadPoolExecutor, as_completed
from contracts import ContractError, load_contract
from packages import MANIFEST, bundle_files, write_generated_bundle
from pathlib import Path
from promotion import _find_latest_holdout_report
from typing import Any
from urllib.parse import urlparse
from workspace import (
    _load_json_state,
    _parse_yaml_list_field,
    _resolve_champion_path,
    _save_json_state,
    parse_eval_cases_yaml,
    parse_simple_mapping_yaml,
)


_RADAR_INACTIVE_STATUSES = {"superseded", "rejected", "retired"}


_RADAR_ACTIVE_STATUSES = {"active", "proposed", "trialed", "proven"}


_RADAR_ACTIVE_CAP = 12


def _parse_radar_tags(section: str) -> set[str]:
    match = re.search(r"(?im)^\s*[-*]?\s*\*{0,2}`?tags`?\*{0,2}\s*:\s*(.+)$", section)
    if not match:
        return set()
    raw = match.group(1).strip().strip("`")
    raw = re.sub(r"#.*$", "", raw).strip().strip("[]")
    return {t.strip().strip("`'\"").lower() for t in re.split(r"[,/]", raw) if t.strip()}


def _parse_radar_status(section: str) -> str:
    match = re.search(r"(?im)^\s*[-*]?\s*\*{0,2}`?status`?\*{0,2}\s*:\s*`?([a-z_-]+)`?", section)
    return match.group(1).strip().lower() if match else ""


def _summarize_active_radar(
    radar_text: str,
    asset_kind: str = "",
    asset_tags: list[str] | None = None,
) -> str:
    """Keep relevant active pattern cards verbatim and collapse inactive/off-tag cards into indexes."""
    if not radar_text.strip() or not re.search(r"(?im)^\s*[-*]?\s*\*{0,2}`?status`?\*{0,2}\s*:", radar_text):
        return radar_text
    target_tags = {t.strip().lower() for t in (asset_tags or []) if str(t).strip()}
    if asset_kind.strip():
        target_tags.add(asset_kind.strip().lower())

    sections = re.split(r"(?=^#{2,3}\s+)", radar_text, flags=re.MULTILINE)
    kept: list[str] = []
    inactive_titles: list[str] = []
    filtered_titles: list[str] = []
    for sec in sections:
        header = sec.strip().splitlines()[0] if sec.strip() else ""
        is_card = bool(re.match(r"^#{2,3}\s+P-\d+", header))
        status = _parse_radar_status(sec)
        if status in _RADAR_INACTIVE_STATUSES:
            first_line = header.lstrip("#").strip()
            inactive_titles.append(f"{first_line} (`{status}`)")
            continue
        if is_card and target_tags:
            card_tags = _parse_radar_tags(sec)
            if card_tags and "all" not in card_tags and not (card_tags & target_tags):
                first_line = header.lstrip("#").strip()
                filtered_titles.append(f"{first_line} (tags: {', '.join(sorted(card_tags))})")
                continue
        kept.append(sec)
    if not inactive_titles and not filtered_titles:
        return radar_text
    result = "".join(kept).rstrip()
    if filtered_titles:
        result += (
            "\n\n## 비관련 태그 카드 인덱스 (세부 생략)\n"
            + "\n".join(f"- {t}" for t in filtered_titles)
            + "\n"
        )
    if inactive_titles:
        result += (
            "\n\n## 비활성 카드 인덱스 (superseded/rejected/retired)\n"
            + "\n".join(f"- {t}" for t in inactive_titles)
            + "\n"
        )
    return result


def _lint_radar_markdown(radar_text: str, active_cap: int = _RADAR_ACTIVE_CAP) -> list[str]:
    """Return lightweight quality warnings for a radar pattern card markdown document."""
    warnings: list[str] = []
    sections = re.split(r"(?=^#{2,3}\s+P-\d+)", radar_text, flags=re.MULTILINE)
    active_count = 0
    for sec in sections:
        stripped = sec.strip()
        if not re.match(r"^#{2,3}\s+P-\d+", stripped):
            continue
        title = stripped.splitlines()[0].lstrip("#").strip()
        status = _parse_radar_status(sec)
        if not status:
            warnings.append(f"{title}: status 필드 누락")
        elif status in _RADAR_ACTIVE_STATUSES:
            active_count += 1
        if status not in _RADAR_INACTIVE_STATUSES and not _parse_radar_tags(sec):
            warnings.append(f"{title}: tags 필드 누락")
        urls = re.findall(r"https?://[^\s\)\]>\"'`]+", sec)
        if status not in _RADAR_INACTIVE_STATUSES and urls:
            has_specific = False
            for url in urls:
                cleaned = url.rstrip(".,;:")
                parsed = urlparse(cleaned)
                if parsed.path and parsed.path != "/":
                    has_specific = True
                    break
            if not has_specific:
                warnings.append(f"{title}: 출처 URL이 도메인 루트뿐임 (구체 문서/레포/논문 경로 필요)")
    if active_count > active_cap:
        warnings.append(f"활성 계열 카드 {active_count}장 > 상한 {active_cap}장 (통합/retired 검토 필요)")
    return warnings


def _read_inbox_lines() -> list[str]:
    if not workspace.RADAR_INBOX_PATH.is_file():
        return []
    lines: list[str] = []
    for raw in workspace.RADAR_INBOX_PATH.read_text(encoding="utf-8").splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        lines.append(stripped)
    return lines


def _latest_radar_pattern() -> tuple[Path | None, str]:
    if not workspace.RADAR_PATTERNS_DIR.exists():
        return None, ""
    files = sorted(
        workspace.RADAR_PATTERNS_DIR.glob("*.md"),
        key=lambda p: (
            1 if re.match(r"^\d{4}-\d{2}-\d{2}\.md$", p.name) else 0,
            p.name,
            p.stat().st_mtime,
        ),
    )
    if not files:
        return None, ""
    latest = files[-1]
    return latest, latest.read_text(encoding="utf-8")


def cmd_radar(args: argparse.Namespace) -> int:
    cfg = parse_simple_mapping_yaml(workspace.CONFIG_PATH)
    cli_name = args.cli or str(cfg.get("default_cli", "antigravity"))
    model = getattr(args, "model", "") or str(cfg.get("default_model", "")).strip()
    effort = (getattr(args, "effort", "") or "").strip() or str(cfg.get("default_effort", "")).strip()
    queries = parse_eval_cases_yaml(workspace.RADAR_QUERIES_PATH)
    inbox_lines = _read_inbox_lines()
    latest_path, latest_text = _latest_radar_pattern()
    target_path = workspace.RADAR_PATTERNS_DIR / f"{dt.date.today().isoformat()}.md"
    topic = getattr(args, "topic", "").strip()

    print(f"레이더: 홈={workspace.HOME_DIR} -> {target_path} (cli={cli_name}, 모델={model or 'default'})")
    print(f"  기준 패턴 카드 : {latest_path.name if latest_path else '없음'}")
    if topic:
        print(f"  추가 주제      : {topic}")
    print(f"  조사 주제      : {len(queries)}개 ({workspace.RADAR_QUERIES_PATH})")
    for q in queries:
        axis_tag = q.get("axis", "")
        cadence_tag = q.get("cadence", "")
        meta_bits = ", ".join(b for b in (axis_tag, cadence_tag) if b)
        suffix = f" ({meta_bits})" if meta_bits else ""
        print(f"    - [{q.get('id', '-')}]{suffix} {q.get('query', '')}")
    print(f"  인박스         : {len(inbox_lines)}건 ({workspace.RADAR_INBOX_PATH})")

    if args.dry_run:
        if latest_text:
            for warn in _lint_radar_markdown(latest_text):
                print(f"  [경고] {warn}")
        print("\n[dry-run] 조사 계획만 확인했고 CLI는 호출하지 않았다.")
        return 0

    inbox_block = "\n".join(f"- {line}" for line in inbox_lines) if inbox_lines else "(empty)"
    query_lines = []
    for q in queries:
        text = q.get("query", "")
        if not text:
            continue
        axis_tag = q.get("axis", "")
        cadence_tag = q.get("cadence", "")
        prefix = f"[{axis_tag}/{cadence_tag}] " if (axis_tag or cadence_tag) else ""
        query_lines.append(f"{prefix}{text}")
    if topic:
        scope_instruction = (
            f"이번 실행은 **타깃 주제 조사(--topic)**다: `{topic}`.\n"
            "전체 3축을 넓게 재조사하지 말고, 이 주제와 직접 관련된 신규 변화·반례 **1~3장만** 추가하거나 기존 카드 상태를 갱신한다.\n"
        )
    else:
        scope_instruction = (
            "웹 검색을 활용해 **3개 축이 균형 있게 섞이도록** 조사해 패턴 카드를 갱신해라.\n"
            "조사 3축:\n"
            "1. `practitioner` (실전 GitHub 레포·커뮤니티): 하네스·스킬·훅·메모리·보안 스캐너의 구체적 실무 패턴 (특정 단일 레포에 편중 금지)\n"
            "2. `official` (공식 가이드·릴리즈): Anthropic, OpenAI, Google 등 공식 에이전트·스킬·모델 변경점\n"
            "3. `research` (평가·벤치마크·논문): 과적합·보상 해킹·스킬 비대화 방지 및 불필요해진 기법(뺄셈 레이더)\n"
        )
    query_block = "\n".join(f"- {q}" for q in query_lines) if query_lines else "(none)"

    synth_prompt = (
        f"오늘은 {dt.date.today().isoformat()}이다. 너는 skill-walker의 레이더(최신 방법론 조사) 에이전트다.\n"
        f"{scope_instruction}"
        "규칙:\n"
        "- 기존 카드에 이미 있는 일반론은 길게 반복하지 말고, 신규 변화·대체(superseded)·불필요화(retired) 중심으로 정리한다.\n"
        f"- 활성 계열(`proposed`/`trialed`/`proven`) 카드는 **최대 {_RADAR_ACTIVE_CAP}장** 이하로 유지한다. 새 카드를 넣을 때는 오래되거나 중복된 카드를 통합/은퇴시킨다.\n"
        "- 확인되지 않은 수치·사실·날짜는 절대 지어내지 않는다.\n"
        "- 출처 URL은 **경로(`/...`)가 포함된 구체 문서·레포·논문 URL만** 적는다. 도메인 루트(`https://arxiv.org` 등)만 찾을 수 있는 주장은 카드에 넣지 않는다.\n"
        "- 각 카드(`## P-01. 제목`)마다 아래 필드를 간결하게 적는다:\n"
        "  - `status`: `proposed | trialed | proven | rejected | retired | superseded` (외부 신규 수집은 `proposed`로 시작)\n"
        "  - `axis`: `practitioner | official | research`\n"
        "  - `tags`: 자산 필터링용 쉼표 구분 태그 (예: `all` 또는 `skill, rule, code-gen, writing, visual, safety, harness`)\n"
        "  - `source_url`: 구체 직결 URL\n"
        "  - `verified_on`: 확인일 (`YYYY-MM-DD`)\n"
        "  - `evidence`: Arena 검증 결과 (미검증 시 생략)\n"
        "  - `핵심 원리`, `Track A·B 적용 방향`\n"
        "- 설명 문구 없이 바로 파일에 저장할 수 있는 한국어 마크다운 본문만 출력한다.\n\n"
        f"## 기존 패턴 카드 ({latest_path.name if latest_path else 'none'})\n{latest_text}\n\n"
        f"## 탐색 주제\n{query_block}\n\n"
        f"## 사용자 인박스 (radar/inbox.md)\n{inbox_block}\n"
    )
    print(f"  {cli_name}로 조사·정리 중...", flush=True)
    synthesized, elapsed, _ = model_cli._run_cli_prompt(
        cli_name, synth_prompt, timeout=240, isolated=False, model=model, effort=effort
    )
    radar_warnings = _lint_radar_markdown(synthesized)
    workspace.RADAR_PATTERNS_DIR.mkdir(parents=True, exist_ok=True)
    target_path.write_text(synthesized + "\n", encoding="utf-8")

    radar_state = _load_json_state(workspace.RADAR_STATE_PATH)
    radar_state["last_radar_at"] = dt.datetime.now().isoformat(timespec="seconds")
    radar_state["last_pattern_file"] = target_path.name
    radar_state["cli"] = cli_name
    _save_json_state(workspace.RADAR_STATE_PATH, radar_state)
    print(f"패턴 카드를 저장했다: {target_path} [{elapsed:.1f}s]")
    if radar_warnings:
        print(f"  [레이더 품질 경고 {len(radar_warnings)}건]")
        for warn in radar_warnings:
            print(f"    - {warn}")
    return 0


def cmd_evolve(args: argparse.Namespace) -> int:
    asset_dir = workspace.ASSETS_DIR / args.name
    if not asset_dir.is_dir():
        print(f"오류: 자산 '{args.name}'을 찾을 수 없다 ({workspace.ASSETS_DIR})", file=sys.stderr)
        return 1

    meta_path = asset_dir / "meta.yaml"
    dev_path = asset_dir / "evals" / "dev.yaml"
    if not meta_path.exists():
        print(f"오류: {meta_path} 파일이 없다", file=sys.stderr)
        return 1
    if not dev_path.exists():
        print(f"오류: {dev_path} 파일이 없다", file=sys.stderr)
        return 1

    meta = parse_simple_mapping_yaml(meta_path)
    cfg = parse_simple_mapping_yaml(workspace.CONFIG_PATH)
    cli_name = args.cli or str(cfg.get("default_cli", "codex"))
    model = getattr(args, "model", "") or str(cfg.get("default_model", "")).strip()
    effort = (getattr(args, "effort", "") or "").strip() or str(cfg.get("default_effort", "")).strip()
    champion_path = _resolve_champion_path(asset_dir, meta)
    if champion_path is None:
        print(f"오류: '{args.name}'의 Champion 파일을 찾을 수 없다", file=sys.stderr)
        return 1

    tracks = [t.strip().lower() for t in args.tracks.split(",") if t.strip()]
    invalid = [t for t in tracks if t not in ("a", "b")]
    if not tracks or invalid:
        print(f"오류: --tracks '{args.tracks}'가 올바르지 않다. 'a', 'b', 'a,b' 중 하나를 쓴다.", file=sys.stderr)
        return 1

    allow_fast_contract = getattr(args, "mode", "") == "fast" or str(meta.get("mode", "")).strip().lower() == "fast"
    try:
        _contract, contract_context = load_contract(asset_dir)
    except ContractError as exc:
        if not allow_fast_contract:
            print(f"Evolution blocked: {exc}", file=sys.stderr)
            return 2
        _contract = {"requirements": []}
        contract_context = (
            "## Fast-mode contract fallback (meta.yaml north_star/non_goals)\n"
            f"Note: strict requirements.json is unavailable ({exc}). Preserve north_star and non_goals.\n"
        )
    contract_context = (
        "## Required behavior contract (immutable; applies to A and B)\n"
        "Preserve every must requirement and referenced visual specification. Change implementation, not required behavior. "
        "Do not alter the contract or fabricate verification records. If a requirement cannot be preserved, state the blocker.\n"
        + contract_context
    )

    # Strict boundary: NEVER read evals/holdout.yaml inside evolve.
    meta_text = meta_path.read_text(encoding="utf-8")
    dev_text = dev_path.read_text(encoding="utf-8")
    asset_tags = _parse_yaml_list_field(meta_path, "tags")
    if not asset_tags and str(meta.get("tags", "")).strip():
        asset_tags = [t.strip() for t in re.split(r"[,/]", str(meta.get("tags", "")).strip("[]")) if t.strip()]
    latest_radar_path, radar_text = _latest_radar_pattern()
    radar_text = _summarize_active_radar(
        radar_text, asset_kind=str(meta.get("kind", "")), asset_tags=asset_tags
    )
    candidates_dir = asset_dir / "candidates"
    north_star_status = (
        "설정됨"
        if str(meta.get("north_star", "")).strip()
        else "없음 (의도 표류를 막으려면 meta.yaml에 north_star를 추가한다)"
    )

    champion_is_package = (champion_path.parent / MANIFEST).is_file()
    print(f"진화: {args.name} (종류={meta.get('kind', 'unknown')}, Track={','.join(t.upper() for t in tracks)}, cli={cli_name})")
    print(f"  meta.yaml    : {meta_path}")
    print(f"  north_star   : {north_star_status}")
    print(f"  dev.yaml     : {dev_path}")
    print(f"  contract     : {asset_dir / 'requirements.json'} (approved; included in A/B)")
    print("  holdout.yaml : 제외 (진화 에이전트 열람 금지)")
    print(f"  패턴 카드    : {latest_radar_path.name if latest_radar_path else '없음'}")
    raw_needs_tools = str(meta.get("needs_tools", "true")).strip().lower()
    exec_mode = "No-Tools (순수 텍스트)" if raw_needs_tools in ("false", "0", "no", "off") else "Full (도구 허용)"
    print(f"  실행 모드    : {exec_mode}")
    ns_text = str(meta.get("north_star", "")).strip()
    non_goals = _parse_yaml_list_field(meta_path, "non_goals")
    reqs = _contract.get("requirements", []) if isinstance(_contract, dict) else []
    print("\n  === 핵심 규칙 요약 (Preflight) ===")
    if ns_text:
        print(f"  - north_star : {ns_text}")
    if non_goals:
        print(f"  - 금지(non_goals): {' | '.join(non_goals[:4])}")
    for req in reqs[:6]:
        if isinstance(req, dict):
            must_short = str(req.get("must", "")).strip()
            if len(must_short) > 100:
                must_short = must_short[:97] + "..."
            print(f"  - [{req.get('id', 'req')}] {must_short}")
    print("")
    for t in tracks:
        if t == "b":
            out_label = candidates_dir / "challenger_b/SKILL.md"
        elif champion_is_package:
            out_label = candidates_dir / "challenger_a/SKILL.md"
        else:
            out_label = candidates_dir / "challenger_a.md"
        print(f"  출력 [{t.upper()}]     : {out_label}")

    if args.dry_run:
        print("\n[dry-run] 진화 계획만 확인했고 후보는 만들지 않았다.")
        return 0

    candidates_dir.mkdir(parents=True, exist_ok=True)
    archive_existing = bool(getattr(args, "archive_existing", False))

    def _archive_candidate_dir(cand_dir: Path) -> None:
        archive_root = candidates_dir / "_archive"
        archive_root.mkdir(parents=True, exist_ok=True)
        stamp = dt.datetime.now().strftime("%Y%m%dT%H%M%S")
        dest = archive_root / f"{stamp}-{cand_dir.name}"
        suffix = 1
        while dest.exists():
            dest = archive_root / f"{stamp}-{cand_dir.name}-{suffix}"
            suffix += 1
        cand_dir.rename(dest)
        print(f"  기존 후보 아카이브: {cand_dir.name} → _archive/{dest.name}", flush=True)

    if "a" in tracks and champion_is_package and (candidates_dir / "challenger_a").exists():
        if archive_existing:
            _archive_candidate_dir(candidates_dir / "challenger_a")
        else:
            raise ValueError("Package candidate already exists; archive it before regenerating")
    if "b" in tracks and (candidates_dir / "challenger_b").exists():
        if archive_existing:
            _archive_candidate_dir(candidates_dir / "challenger_b")
        else:
            raise ValueError("Package candidate already exists; archive it before regenerating")

    def _run_track_a() -> tuple[Path, int, float]:
        if champion_is_package:
            champ_bundle = bundle_files(champion_path)
            bundle_sections = [
                f"### {rel_name}\n{content.decode('utf-8')}"
                for rel_name, content in sorted(champ_bundle.items())
                if rel_name != MANIFEST
            ]
            champion_block = "\n\n".join(bundle_sections)
            prompt_a = (
                "너는 skill-walker의 Track A(점진 개선) 에이전트다.\n"
                "아래 Champion 멀티파일 패키지(현재 운영 버전), meta.yaml, dev.yaml, 최신 Radar 패턴 카드를 바탕으로 더 정확하고 간결한 개선본 패키지를 작성해라.\n"
                "규칙:\n"
                "- meta.yaml의 north_star와 non_goals는 불변 제약이다. 압축이나 dev 점수 상승을 위해 절대 위반하지 않는다.\n"
                "- 중복되거나 장황한 규칙을 과감히 압축한다 (땜질식 예외 추가 금지).\n"
                "- 강압적 금지 문구(ALWAYS/NEVER) 나열보다 규칙의 이유(Why)를 짧게 설명해 일반화력을 높이고, description에는 실제 사용자 발화 맥락과 비트리거 경계를 명확히 담는다.\n"
                "- dev.yaml의 실패 포인트와 요구사항을 놓치지 않게 핵심 원칙만 선명하게 남긴다.\n"
                "- evals/holdout.yaml은 절대 추측하거나 참조하지 않는다.\n"
                "- 출력은 마크다운 펜스 없이 JSON 객체만: "
                '{"schema_version":1,"files":{"SKILL.md":"실행 지침","scripts/example.py":"필요한 실제 코드"}}. '
                "files에는 SKILL.md와 필요한 scripts/, references/ 파일만 포함한다.\n\n"
                f"{contract_context}\n\n"
                f"## meta.yaml\n```yaml\n{meta_text}\n```\n\n"
                f"## dev.yaml\n```yaml\n{dev_text}\n```\n\n"
                f"## 최신 패턴 카드\n{radar_text}\n\n"
                f"## Champion Package ({champion_path.parent.name})\n{champion_block}\n"
            )
            print("  challenger_a/ 패키지 생성 중 (Track A: 점진 개선)...", flush=True)
            out_a, elapsed_a, _ = model_cli._run_cli_prompt(
                cli_name, prompt_a, timeout=180, isolated=True, model=model, effort=effort
            )
            destination_a = candidates_dir / "challenger_a"
            if destination_a.exists():
                raise ValueError("Package candidate already exists; archive it before regenerating")
            with tempfile.TemporaryDirectory(dir=candidates_dir) as staging:
                generated = Path(staging) / "bundle"
                write_generated_bundle(out_a, generated)
                generated.rename(destination_a)
            return destination_a / "SKILL.md", len(out_a), elapsed_a
        champion_text = champion_path.read_text(encoding="utf-8")
        prompt_a = (
            "너는 skill-walker의 Track A(점진 개선) 에이전트다.\n"
            "아래 Champion(현재 운영 버전), meta.yaml, dev.yaml, 최신 Radar 패턴 카드를 바탕으로 더 정확하고 간결한 개선본을 작성해라.\n"
            "규칙:\n"
            "- meta.yaml의 north_star와 non_goals는 불변 제약이다. 압축이나 dev 점수 상승을 위해 절대 위반하지 않는다.\n"
            "- 중복되거나 장황한 규칙을 과감히 압축한다 (땜질식 예외 추가 금지).\n"
            "- 강압적 금지 문구(ALWAYS/NEVER) 나열보다 규칙의 이유(Why)를 짧게 설명해 일반화력을 높이고, description에는 실제 사용자 발화 맥락과 비트리거 경계를 명확히 담는다.\n"
            "- dev.yaml의 실패 포인트와 요구사항을 놓치지 않게 핵심 원칙만 선명하게 남긴다.\n"
            "- evals/holdout.yaml은 절대 추측하거나 참조하지 않는다.\n"
            "- 설명 문구 없이 바로 실행에 쓸 수 있는 최종 마크다운 본문만 출력한다.\n\n"
            f"{contract_context}\n\n"
            f"## meta.yaml\n```yaml\n{meta_text}\n```\n\n"
            f"## dev.yaml\n```yaml\n{dev_text}\n```\n\n"
            f"## 최신 패턴 카드\n{radar_text}\n\n"
            f"## Champion ({champion_path.name})\n{champion_text}\n"
        )
        print("  challenger_a.md 생성 중 (Track A: 점진 개선)...", flush=True)
        out_a, elapsed_a, _ = model_cli._run_cli_prompt(
            cli_name, prompt_a, timeout=180, isolated=True, model=model, effort=effort
        )
        path_a = candidates_dir / "challenger_a.md"
        path_a.write_text(out_a + "\n", encoding="utf-8")
        return path_a, len(out_a), elapsed_a

    def _run_track_b() -> tuple[Path, int, float]:
        # Clean-slate: Champion text is intentionally omitted!
        prompt_b = (
            "너는 skill-walker의 Track B(제로베이스 재설계) 에이전트다.\n"
            "기존 구현체(Champion)는 의도적으로 숨겼다. 필수 요구사항 계약·참조 명세와 meta.yaml, dev.yaml, 최신 Radar 패턴 카드를 보고 완전히 새로운 최소·고효율 구현체를 설계해라.\n"
            "규칙:\n"
            "- meta.yaml의 north_star와 non_goals는 불변 제약이다. 압축이나 dev 점수 상승을 위해 절대 위반하지 않는다.\n"
            "- 장황한 매뉴얼 대신 핵심 규칙·체크리스트·결정 기준 위주로 훨씬 짧고 강력하게 설계한다.\n"
            "- 강압적 금지 문구(ALWAYS/NEVER) 나열보다 규칙의 이유(Why)를 짧게 설명해 일반화력을 높이고, 상세 명세는 references/로, description에는 실제 사용자 발화 맥락과 비트리거 경계를 명확히 담는다.\n"
            "- 코드/스크립트로 분리하는 것이 유리하면 실제 실행 가능한 scripts/ 파일을 포함한다. SKILL.md에서 상대 경로로 실행 방법을 지시한다.\n"
            "- 사실을 지어내지 말고 dev.yaml 요구사항을 모두 충족하도록 설계한다.\n"
            "- 설명 문구 없이 바로 실행에 쓸 수 있는 최종 마크다운 본문만 출력한다.\n\n"
            f"{contract_context}\n\n"
            f"## meta.yaml\n```yaml\n{meta_text}\n```\n\n"
            f"## dev.yaml\n```yaml\n{dev_text}\n```\n\n"
            f"## 최신 패턴 카드\n{radar_text}\n"
            '\n출력은 마크다운 펜스 없이 JSON 객체만: '
            '{"schema_version":1,"files":{"SKILL.md":"실행 지침","scripts/example.py":"필요한 실제 코드"}}. '
            'files에는 SKILL.md와 필요한 scripts/, references/ 파일만 포함한다. 예시용 빈 스크립트는 만들지 않는다.'
        )
        print("  challenger_b/ 패키지 생성 중 (Track B: 제로베이스 재설계)...", flush=True)
        out_b, elapsed_b, _ = model_cli._run_cli_prompt(
            cli_name, prompt_b, timeout=180, isolated=True, model=model, effort=effort
        )
        destination = candidates_dir / "challenger_b"
        if destination.exists():
            raise ValueError("Package candidate already exists; archive it before regenerating")
        with tempfile.TemporaryDirectory(dir=candidates_dir) as staging:
            generated = Path(staging) / "bundle"
            write_generated_bundle(out_b, generated)
            generated.rename(destination)
        return destination / "SKILL.md", len(out_b), elapsed_b

    track_tasks = []
    if "a" in tracks:
        track_tasks.append(("A", _run_track_a))
    if "b" in tracks:
        track_tasks.append(("B", _run_track_b))

    if len(track_tasks) == 1:
        label, fn = track_tasks[0]
        out_path, out_len, elapsed = fn()
        print(f"    -> [{label}] 저장: {out_path} ({out_len}자, {elapsed:.1f}s)", flush=True)
    else:
        with ThreadPoolExecutor(max_workers=2) as pool:
            futs = {pool.submit(fn): label for label, fn in track_tasks}
            for fut in as_completed(futs):
                label = futs[fut]
                out_path, out_len, elapsed = fut.result()
                print(f"    -> [{label}] 저장: {out_path} ({out_len}자, {elapsed:.1f}s)", flush=True)

    if args.run_arena:
        print("\nholdout Arena를 이어서 실행한다...", flush=True)
        arena_args = argparse.Namespace(
            name=args.name,
            split="holdout",
            engine="cli",
            cli=cli_name,
            model=model,
            provider="",
            dry_run=False,
        )
        return arena_command.cmd_arena(arena_args)
    return 0


CRITIC_NO_ACTION = ("KEEP", "KEEP_SCOPE")


def _parse_critic_report(path: Path) -> dict[str, Any]:
    """Parse a Track C critic markdown report into structured sections."""
    raw_text = path.read_text(encoding="utf-8", errors="ignore")
    date_str = dt.datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
    date_match = re.search(r"^\s*-\s*(?:Date|일시):\s*(.+?)\s*$", raw_text, flags=re.MULTILINE)
    if date_match:
        date_str = date_match.group(1).strip()

    verdict = "REVIEW"
    verdict_summary = ""
    sections: list[dict[str, Any]] = []

    current_title = ""
    current_lines: list[str] = []

    def _flush_section(title: str, lines: list[str]) -> None:
        nonlocal verdict, verdict_summary
        if not title:
            return
        body = "\n".join(lines).strip()
        if not body:
            return
        if title.lower() in ("design verdict", "설계 판정"):
            m = re.match(r"^`([^`]+)`\s*(?:[—–\-:]\s*)?(.*)$", body, flags=re.DOTALL)
            if m:
                verdict = m.group(1).strip().upper()
                verdict_summary = " ".join(m.group(2).strip().split())
            else:
                verdict_summary = " ".join(body.split())
            return

        items: list[str] = []
        buf: list[str] = []
        for raw in lines:
            st = raw.strip()
            if not st:
                if buf:
                    items.append(" ".join(buf))
                    buf = []
                continue
            if re.match(r"^(?:[-*]|\d+\.)\s+", st):
                if buf:
                    items.append(" ".join(buf))
                    buf = []
                items.append(re.sub(r"^(?:[-*]|\d+\.)\s+", "", st))
            else:
                buf.append(st)
        if buf:
            items.append(" ".join(buf))

        sections.append({"title": title, "items": items})

    for line in raw_text.splitlines():
        hm = re.match(r"^##\s+(.+?)\s*$", line)
        if hm:
            _flush_section(current_title, current_lines)
            current_title = hm.group(1).strip()
            current_lines = []
        elif current_title:
            current_lines.append(line)
    _flush_section(current_title, current_lines)

    return {
        "file": path.name,
        "date": date_str,
        "verdict": verdict,
        "verdict_summary": verdict_summary,
        "sections": sections,
        "raw_md": raw_text[:16000],
    }


def cmd_critic(args: argparse.Namespace) -> int:
    asset_dir = workspace.ASSETS_DIR / args.name
    if not asset_dir.is_dir():
        print(f"오류: 자산 '{args.name}'을 찾을 수 없다 ({workspace.ASSETS_DIR})", file=sys.stderr)
        return 1

    meta_path = asset_dir / "meta.yaml"
    dev_path = asset_dir / "evals" / "dev.yaml"
    if not meta_path.exists():
        print(f"오류: {meta_path} 파일이 없다", file=sys.stderr)
        return 1
    if not dev_path.exists():
        print(f"오류: {dev_path} 파일이 없다", file=sys.stderr)
        return 1

    meta = parse_simple_mapping_yaml(meta_path)
    cfg = parse_simple_mapping_yaml(workspace.CONFIG_PATH)
    cli_name = args.cli or str(cfg.get("default_cli", "antigravity"))
    model = getattr(args, "model", "") or str(cfg.get("default_model", "")).strip()
    effort = (getattr(args, "effort", "") or "").strip() or str(cfg.get("default_effort", "")).strip()
    champion_path = _resolve_champion_path(asset_dir, meta)
    if champion_path is None:
        print(f"오류: '{args.name}'의 Champion 파일을 찾을 수 없다", file=sys.stderr)
        return 1

    # Strict boundary: NEVER read evals/holdout.yaml or per-case holdout details.
    asset_tags = _parse_yaml_list_field(meta_path, "tags")
    if not asset_tags and str(meta.get("tags", "")).strip():
        asset_tags = [t.strip() for t in re.split(r"[,/]", str(meta.get("tags", "")).strip("[]")) if t.strip()]
    latest_radar_path, radar_text = _latest_radar_pattern()
    radar_text = _summarize_active_radar(
        radar_text, asset_kind=str(meta.get("kind", "")), asset_tags=asset_tags
    )
    latest_report = _find_latest_holdout_report(args.name)
    aggregate_summary = "(no holdout report yet)"
    if latest_report is not None:
        raw_rep = _load_json_state(latest_report)
        if raw_rep:
            sanitized = {
                "model": raw_rep.get("model", "default"),
                "verdict": raw_rep.get("verdict", ""),
                "promotion": raw_rep.get("promotion", ""),
                "summaries": raw_rep.get("summaries", []),
            }
            aggregate_summary = json.dumps(sanitized, ensure_ascii=False, indent=2)

    target_path = workspace.REPORTS_DIR / f"{args.name}-critic-{dt.date.today().isoformat()}.md"
    print(f"설계 진단 (Track C): {args.name} (종류={meta.get('kind', 'unknown')}, cli={cli_name}, 모델={model or 'default'})")
    print(f"  meta.yaml    : {meta_path}")
    print(f"  Champion     : {champion_path}")
    print(f"  dev.yaml     : {dev_path}")
    print("  holdout.yaml : 제외 (집계 지표만 참고)")
    print(f"  패턴 카드    : {latest_radar_path.name if latest_radar_path else '없음'}")
    print(f"  리포트       : {target_path}")

    if args.dry_run:
        print("\n[dry-run] 설계 진단 계획만 확인했고 CLI는 호출하지 않았다.")
        return 0

    meta_text = meta_path.read_text(encoding="utf-8")
    champion_text = champion_path.read_text(encoding="utf-8")
    dev_text = dev_path.read_text(encoding="utf-8")

    critic_prompt = (
        "너는 skill-walker의 Track C(설계 진단) 에이전트다.\n"
        "구현 문구를 다듬지 말고, **이 자산의 문제 정의·역할 범위·실행 계층 자체가 올바르게 설계됐는지** 냉정하게 진단해라.\n"
        "아래 5개 섹션으로 간결한 한국어 마크다운 리포트만 출력해라:\n"
        "1. `## 설계 판정`: `KEEP_SCOPE` | `SPLIT` | `EXTRACT_CODE_OR_HOOK` | `COMPRESS` | `RETIRE` 중 하나 + 한 줄 근거\n"
        "2. `## 의도·설계 정합성`: `north_star`·`non_goals`와 현재 구현 사이의 충돌·표류 위험\n"
        "3. `## 계층 재배치 제안`: 최신 Radar 패턴을 기준으로 `SKILL.md` / `rules/` / `scripts/` / 라이프사이클 훅(`PreToolUse`·`PostToolUse`) / `references/` 중 어디로 옮겨야 할지\n"
        "4. `## 평가셋 공백 진단`: `dev.yaml`에 빠져 있는 엣지케이스 또는 부정/과교정 방지(guardrail) 케이스\n"
        "5. `## 권장 다음 액션`: 바로 실행 가능한 1~3개 항목\n\n"
        f"## meta.yaml\n```yaml\n{meta_text}\n```\n\n"
        f"## Arena 집계 지표 (holdout 케이스 제외)\n```json\n{aggregate_summary}\n```\n\n"
        f"## dev.yaml\n```yaml\n{dev_text}\n```\n\n"
        f"## 최신 패턴 카드\n{radar_text}\n\n"
        f"## Champion ({champion_path.name})\n{champion_text}\n"
    )
    print(f"  {cli_name}로 설계 진단 중...", flush=True)
    diagnosis, elapsed, _ = model_cli._run_cli_prompt(
        cli_name, critic_prompt, timeout=180, isolated=True, model=model, effort=effort
    )
    workspace.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    header = (
        f"# skill-walker 설계 진단 (Track C): `{args.name}`\n\n"
        f"- 일시: {dt.datetime.now().isoformat(timespec='seconds')}\n"
        f"- 엔진: `cli` (`{cli_name}`, 모델=`{model or 'default'}`)\n"
        f"- holdout 케이스: 제외 (집계 지표만 참고)\n\n"
    )
    full_report = header + diagnosis + "\n"
    target_path.write_text(full_report, encoding="utf-8")
    print(f"\n설계 진단 리포트를 저장했다: {target_path} [{elapsed:.1f}s]\n")
    print(diagnosis)
    return 0
