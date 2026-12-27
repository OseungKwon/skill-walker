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
            "\n\n## Unrelated-Tag Card Index (details omitted)\n"
            + "\n".join(f"- {t}" for t in filtered_titles)
            + "\n"
        )
    if inactive_titles:
        result += (
            "\n\n## Inactive Card Index (superseded/rejected/retired)\n"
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
            warnings.append(f"{title}: missing status field")
        elif status in _RADAR_ACTIVE_STATUSES:
            active_count += 1
        if status not in _RADAR_INACTIVE_STATUSES and not _parse_radar_tags(sec):
            warnings.append(f"{title}: missing tags field")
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
                warnings.append(f"{title}: source URL is domain root only (specific doc/repo/paper path required)")
    if active_count > active_cap:
        warnings.append(f"Active cards {active_count} > cap {active_cap} (consolidate or retire)")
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
    cli_name = workspace.resolve_default_cli(cfg, args.cli)
    model = getattr(args, "model", "") or str(cfg.get("default_model", "")).strip()
    effort = (getattr(args, "effort", "") or "").strip() or str(cfg.get("default_effort", "")).strip()
    queries = parse_eval_cases_yaml(workspace.RADAR_QUERIES_PATH)
    inbox_lines = _read_inbox_lines()
    latest_path, latest_text = _latest_radar_pattern()
    target_path = workspace.RADAR_PATTERNS_DIR / f"{dt.date.today().isoformat()}.md"
    topic = getattr(args, "topic", "").strip()

    print(f"Radar: home={workspace.HOME_DIR} -> {target_path} (cli={cli_name}, model={model or 'default'})")
    print(f"  Baseline card  : {latest_path.name if latest_path else 'none'}")
    if topic:
        print(f"  Extra topic    : {topic}")
    print(f"  Queries        : {len(queries)} ({workspace.RADAR_QUERIES_PATH})")
    for q in queries:
        axis_tag = q.get("axis", "")
        cadence_tag = q.get("cadence", "")
        meta_bits = ", ".join(b for b in (axis_tag, cadence_tag) if b)
        suffix = f" ({meta_bits})" if meta_bits else ""
        print(f"    - [{q.get('id', '-')}]{suffix} {q.get('query', '')}")
    print(f"  Inbox          : {len(inbox_lines)} ({workspace.RADAR_INBOX_PATH})")

    if args.dry_run:
        if latest_text:
            for warn in _lint_radar_markdown(latest_text):
                print(f"  [warning] {warn}")
        print("\n[dry-run] Radar plan verified; no CLI calls made.")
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
            f"This run is a **targeted topic investigation (--topic)**: `{topic}`.\n"
            "Do not re-survey all 3 axes broadly; add only **1-3** new changes/counterexamples directly relevant to this topic or update existing card statuses.\n"
        )
    else:
        scope_instruction = (
            "Use web search to update pattern cards with a **balanced mix across all 3 axes**:\n"
            "1. `practitioner` (GitHub repos & community): concrete harness/skill/hook/memory/security patterns (avoid relying on a single repo)\n"
            "2. `official` (official guides & releases): Anthropic, OpenAI, Google agent/skill/model updates\n"
            "3. `research` (evals, benchmarks & papers): preventing overfitting, reward hacking, skill bloat, and obsolete techniques (subtraction radar)\n"
        )
    query_block = "\n".join(f"- {q}" for q in query_lines) if query_lines else "(none)"

    synth_prompt = (
        f"Today is {dt.date.today().isoformat()}. You are skill-walker's radar research agent.\n"
        f"{scope_instruction}"
        "Rules:\n"
        "- Do not repeat generalities already covered in existing cards; focus on new shifts, superseded methods, and retired practices.\n"
        f"- Keep active (`proposed`/`trialed`/`proven`) cards at or below **{_RADAR_ACTIVE_CAP}**. Consolidate or retire older/overlapping cards when adding new ones.\n"
        "- Never fabricate numbers, facts, or dates.\n"
        "- Only include **specific document/repo/paper URLs with a path (`/...`)**; omit claims backed only by a bare domain root.\n"
        "- For each card (`## P-01. Title`), include concisely:\n"
        "  - `status`: `proposed | trialed | proven | rejected | retired | superseded` (new external findings start as `proposed`)\n"
        "  - `axis`: `practitioner | official | research`\n"
        "  - `tags`: comma-separated tags for asset filtering (e.g. `all` or `skill, rule, code-gen, writing, visual, safety, harness`)\n"
        "  - `source_url`: direct specific URL\n"
        "  - `verified_on`: date (`YYYY-MM-DD`)\n"
        "  - `evidence`: Arena validation result (omit if unverified)\n"
        "  - `Core principle`, `Track A/B guidance`\n"
        "- Output clean Markdown ready to save directly to disk with no wrapper commentary.\n\n"
        f"## Existing Pattern Cards ({latest_path.name if latest_path else 'none'})\n{latest_text}\n\n"
        f"## Research Queries\n{query_block}\n\n"
        f"## User Inbox (radar/inbox.md)\n{inbox_block}\n"
    )
    print(f"  Researching with {cli_name}...", flush=True)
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
    print(f"Saved pattern cards: {target_path} [{elapsed:.1f}s]")
    if radar_warnings:
        print(f"  [Radar quality warnings: {len(radar_warnings)}]")
        for warn in radar_warnings:
            print(f"    - {warn}")
    return 0


def cmd_evolve(args: argparse.Namespace) -> int:
    asset_dir = workspace.ASSETS_DIR / args.name
    if not asset_dir.is_dir():
        print(f"Error: asset '{args.name}' not found ({workspace.ASSETS_DIR})", file=sys.stderr)
        return 1

    meta_path = asset_dir / "meta.yaml"
    dev_path = asset_dir / "evals" / "dev.yaml"
    if not meta_path.exists():
        print(f"Error: missing {meta_path}", file=sys.stderr)
        return 1
    if not dev_path.exists():
        print(f"Error: missing {dev_path}", file=sys.stderr)
        return 1

    meta = parse_simple_mapping_yaml(meta_path)
    cfg = parse_simple_mapping_yaml(workspace.CONFIG_PATH)
    cli_name = workspace.resolve_default_cli(cfg, args.cli)
    model = getattr(args, "model", "") or str(cfg.get("default_model", "")).strip()
    effort = (getattr(args, "effort", "") or "").strip() or str(cfg.get("default_effort", "")).strip()
    champion_path = _resolve_champion_path(asset_dir, meta)
    if champion_path is None:
        print(f"Error: Champion file not found for '{args.name}'", file=sys.stderr)
        return 1

    tracks = [t.strip().lower() for t in args.tracks.split(",") if t.strip()]
    invalid = [t for t in tracks if t not in ("a", "b")]
    if not tracks or invalid:
        print(f"Error: invalid --tracks '{args.tracks}'. Use 'a', 'b', or 'a,b'.", file=sys.stderr)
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
        "configured"
        if str(meta.get("north_star", "")).strip()
        else "missing (add north_star to meta.yaml to prevent intent drift)"
    )

    champion_is_package = (champion_path.parent / MANIFEST).is_file()
    print(f"Evolve: {args.name} (kind={meta.get('kind', 'unknown')}, tracks={','.join(t.upper() for t in tracks)}, cli={cli_name})")
    print(f"  meta.yaml    : {meta_path}")
    print(f"  north_star   : {north_star_status}")
    print(f"  dev.yaml     : {dev_path}")
    print(f"  contract     : {asset_dir / 'requirements.json'} (approved; included in A/B)")
    print("  holdout.yaml : excluded (never exposed to evolution agents)")
    print(f"  Pattern card : {latest_radar_path.name if latest_radar_path else 'none'}")
    raw_needs_tools = str(meta.get("needs_tools", "true")).strip().lower()
    exec_mode = "No-Tools (text only)" if raw_needs_tools in ("false", "0", "no", "off") else "Full (tools enabled)"
    print(f"  Exec mode    : {exec_mode}")
    ns_text = str(meta.get("north_star", "")).strip()
    non_goals = _parse_yaml_list_field(meta_path, "non_goals")
    reqs = _contract.get("requirements", []) if isinstance(_contract, dict) else []
    print("\n  === Core Rules Summary (Preflight) ===")
    if ns_text:
        print(f"  - north_star : {ns_text}")
    if non_goals:
        print(f"  - non_goals  : {' | '.join(non_goals[:4])}")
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
        print(f"  Output [{t.upper()}]   : {out_label}")

    if args.dry_run:
        print("\n[dry-run] Evolution plan verified; no candidates generated.")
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
        print(f"  Archived existing candidate: {cand_dir.name} -> _archive/{dest.name}", flush=True)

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
                "You are skill-walker's Track A (incremental refinement) agent.\n"
                "Using the Champion multi-file package, meta.yaml, dev.yaml, and latest Radar pattern cards below, produce a sharper, more concise improved package.\n"
                "Rules:\n"
                "- Preserve north_star and non_goals from meta.yaml as hard constraints.\n"
                "- Aggressively cut redundancy and bloat (do not patch by piling on exception rules).\n"
                "- Prefer brief explanations of *why* over walls of ALWAYS/NEVER bans, and make description triggers and non-trigger boundaries explicit.\n"
                "- Address dev.yaml failure modes cleanly without guessing or referencing evals/holdout.yaml.\n"
                "- Preserve the language of the Champion skill.\n"
                "- Respond with RAW JSON ONLY (no markdown fences): "
                '{"schema_version":1,"files":{"SKILL.md":"instructions","scripts/example.py":"executable code if needed"}}. '
                "Include only SKILL.md and needed scripts/ or references/ files.\n\n"
                f"{contract_context}\n\n"
                f"## meta.yaml\n```yaml\n{meta_text}\n```\n\n"
                f"## dev.yaml\n```yaml\n{dev_text}\n```\n\n"
                f"## Latest Pattern Cards\n{radar_text}\n\n"
                f"## Champion Package ({champion_path.parent.name})\n{champion_block}\n"
            )
            print("  Generating challenger_a/ package (Track A: incremental)...", flush=True)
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
            "You are skill-walker's Track A (incremental refinement) agent.\n"
            "Using Champion, meta.yaml, dev.yaml, and latest Radar pattern cards below, produce a sharper, more concise improved version.\n"
            "Rules:\n"
            "- Preserve north_star and non_goals from meta.yaml as hard constraints.\n"
            "- Aggressively cut redundancy and bloat (do not patch by piling on exception rules).\n"
            "- Prefer brief explanations of *why* over walls of ALWAYS/NEVER bans, and make description triggers and non-trigger boundaries explicit.\n"
            "- Address dev.yaml failure modes cleanly without guessing or referencing evals/holdout.yaml.\n"
            "- Preserve the language of the Champion skill.\n"
            "- Output only the final Markdown body ready to run with no wrapper commentary.\n\n"
            f"{contract_context}\n\n"
            f"## meta.yaml\n```yaml\n{meta_text}\n```\n\n"
            f"## dev.yaml\n```yaml\n{dev_text}\n```\n\n"
            f"## Latest Pattern Cards\n{radar_text}\n\n"
            f"## Champion ({champion_path.name})\n{champion_text}\n"
        )
        print("  Generating challenger_a.md (Track A: incremental)...", flush=True)
        out_a, elapsed_a, _ = model_cli._run_cli_prompt(
            cli_name, prompt_a, timeout=180, isolated=True, model=model, effort=effort
        )
        path_a = candidates_dir / "challenger_a.md"
        path_a.write_text(out_a + "\n", encoding="utf-8")
        return path_a, len(out_a), elapsed_a

    def _run_track_b() -> tuple[Path, int, float]:
        # Clean-slate: Champion text is intentionally omitted!
        prompt_b = (
            "You are skill-walker's Track B (clean-slate redesign) agent.\n"
            "The current Champion implementation is intentionally hidden. Design a minimal, high-leverage replacement from scratch using the required behavior contract, references, meta.yaml, dev.yaml, and latest Radar pattern cards.\n"
            "Rules:\n"
            "- Preserve north_star and non_goals from meta.yaml as hard constraints.\n"
            "- Favor crisp rules, checklists, and decision criteria over verbose manuals.\n"
            "- Prefer brief explanations of *why* over ALWAYS/NEVER walls, place detailed specs in references/, and include clear trigger + non-trigger boundaries in description.\n"
            "- Extract deterministic logic into real executable scripts/ files when beneficial, and reference them by relative path from SKILL.md.\n"
            "- Satisfy all dev.yaml requirements without fabricating facts.\n\n"
            f"{contract_context}\n\n"
            f"## meta.yaml\n```yaml\n{meta_text}\n```\n\n"
            f"## dev.yaml\n```yaml\n{dev_text}\n```\n\n"
            f"## Latest Pattern Cards\n{radar_text}\n"
            '\nRespond with RAW JSON ONLY (no markdown fences): '
            '{"schema_version":1,"files":{"SKILL.md":"instructions","scripts/example.py":"executable code if needed"}}. '
            'Include only SKILL.md and needed scripts/ or references/ files. Do not create empty placeholder scripts.'
        )
        print("  Generating challenger_b/ package (Track B: clean-slate redesign)...", flush=True)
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
        print(f"    -> [{label}] saved: {out_path} ({out_len} chars, {elapsed:.1f}s)", flush=True)
    else:
        with ThreadPoolExecutor(max_workers=2) as pool:
            futs = {pool.submit(fn): label for label, fn in track_tasks}
            for fut in as_completed(futs):
                label = futs[fut]
                out_path, out_len, elapsed = fut.result()
                print(f"    -> [{label}] saved: {out_path} ({out_len} chars, {elapsed:.1f}s)", flush=True)

    if args.run_arena:
        print("\nRunning follow-up holdout Arena...", flush=True)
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
        print(f"Error: asset '{args.name}' not found ({workspace.ASSETS_DIR})", file=sys.stderr)
        return 1

    meta_path = asset_dir / "meta.yaml"
    dev_path = asset_dir / "evals" / "dev.yaml"
    if not meta_path.exists():
        print(f"Error: missing {meta_path}", file=sys.stderr)
        return 1
    if not dev_path.exists():
        print(f"Error: missing {dev_path}", file=sys.stderr)
        return 1

    meta = parse_simple_mapping_yaml(meta_path)
    cfg = parse_simple_mapping_yaml(workspace.CONFIG_PATH)
    cli_name = workspace.resolve_default_cli(cfg, args.cli)
    model = getattr(args, "model", "") or str(cfg.get("default_model", "")).strip()
    effort = (getattr(args, "effort", "") or "").strip() or str(cfg.get("default_effort", "")).strip()
    champion_path = _resolve_champion_path(asset_dir, meta)
    if champion_path is None:
        print(f"Error: Champion file not found for '{args.name}'", file=sys.stderr)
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
    print(f"Design critique (Track C): {args.name} (kind={meta.get('kind', 'unknown')}, cli={cli_name}, model={model or 'default'})")
    print(f"  meta.yaml    : {meta_path}")
    print(f"  Champion     : {champion_path}")
    print(f"  dev.yaml     : {dev_path}")
    print("  holdout.yaml : excluded (aggregate metrics only)")
    print(f"  Pattern card : {latest_radar_path.name if latest_radar_path else 'none'}")
    print(f"  Report       : {target_path}")

    if args.dry_run:
        print("\n[dry-run] Critique plan verified; no CLI calls made.")
        return 0

    meta_text = meta_path.read_text(encoding="utf-8")
    champion_text = champion_path.read_text(encoding="utf-8")
    dev_text = dev_path.read_text(encoding="utf-8")

    critic_prompt = (
        "You are skill-walker's Track C (design critique) agent.\n"
        "Do not wordsmith phrasing; critically audit whether this asset's problem framing, scope, and execution layer are well designed.\n"
        "Output a concise Markdown report with these exact 5 sections:\n"
        "1. `## Design Verdict`: one of `KEEP_SCOPE` | `SPLIT` | `EXTRACT_CODE_OR_HOOK` | `COMPRESS` | `RETIRE` + one-line rationale\n"
        "2. `## Intent & Scope Alignment`: conflicts or drift between `north_star`/`non_goals` and the current implementation\n"
        "3. `## Layer Placement`: based on Radar patterns, what belongs in `SKILL.md` / `rules/` / `scripts/` / lifecycle hooks (`PreToolUse`/`PostToolUse`) / `references/`\n"
        "4. `## Eval Coverage Gaps`: missing edge cases or negative/guardrail cases in `dev.yaml`\n"
        "5. `## Recommended Next Actions`: 1-3 concrete, immediately actionable steps\n\n"
        f"## meta.yaml\n```yaml\n{meta_text}\n```\n\n"
        f"## Arena Aggregate Metrics (holdout cases excluded)\n```json\n{aggregate_summary}\n```\n\n"
        f"## dev.yaml\n```yaml\n{dev_text}\n```\n\n"
        f"## Latest Pattern Cards\n{radar_text}\n\n"
        f"## Champion ({champion_path.name})\n{champion_text}\n"
    )
    print(f"  Running design critique with {cli_name}...", flush=True)
    diagnosis, elapsed, _ = model_cli._run_cli_prompt(
        cli_name, critic_prompt, timeout=180, isolated=True, model=model, effort=effort
    )
    workspace.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    header = (
        f"# skill-walker Design Critique (Track C): `{args.name}`\n\n"
        f"- Date: {dt.datetime.now().isoformat(timespec='seconds')}\n"
        f"- Engine: `cli` (`{cli_name}`, model=`{model or 'default'}`)\n"
        f"- Holdout cases: excluded (aggregate metrics only)\n\n"
    )
    full_report = header + diagnosis + "\n"
    target_path.write_text(full_report, encoding="utf-8")
    print(f"\nSaved design critique report: {target_path} [{elapsed:.1f}s]\n")
    print(diagnosis)
    return 0
