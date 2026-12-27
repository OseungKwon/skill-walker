"""Manage contracts and independently verify candidate evidence."""
from __future__ import annotations

import argparse
import json
import model_cli
import sys
import workspace
from contracts import (
    ContractError,
    build_verification_record,
    check_contract,
    draft_contract,
    gates_markdown,
    load_contract,
    parse_reviewer_json,
    stage_evidence_files,
)
from pathlib import Path
from promotion import _find_latest_holdout_report
from workspace import (
    _load_json_state,
    _resolve_champion_path,
    parse_eval_cases_yaml,
    parse_simple_mapping_yaml,
)


def _collect_arena_artifact_paths(asset_name: str, candidate_id: str) -> list[Path]:
    """Collect saved artifact paths for a candidate from the latest Arena result JSON (no holdout inputs)."""
    latest = _find_latest_holdout_report(asset_name)
    if latest is None:
        return []
    raw = _load_json_state(latest)
    if not isinstance(raw, dict):
        return []
    results = raw.get("results")
    if not isinstance(results, list):
        return []
    paths: list[Path] = []
    seen: set[Path] = set()
    for row in results:
        if not isinstance(row, dict) or str(row.get("candidate", "")) != candidate_id:
            continue
        artifacts = row.get("artifacts")
        if not isinstance(artifacts, dict):
            continue
        for rec in artifacts.values():
            if not isinstance(rec, dict):
                continue
            p_str = str(rec.get("path", "")).strip()
            if not p_str:
                continue
            p = Path(p_str).expanduser()
            if p.is_file():
                resolved = p.resolve()
                if resolved not in seen and "evals" not in resolved.parts and resolved.name != "holdout.yaml":
                    seen.add(resolved)
                    paths.append(resolved)
    return paths


def cmd_contract(args: argparse.Namespace) -> int:
    asset = workspace.ASSETS_DIR / args.name
    if not asset.is_dir():
        print(f"Error: asset '{args.name}' not found ({workspace.ASSETS_DIR})", file=sys.stderr)
        return 1
    meta = parse_simple_mapping_yaml(asset / "meta.yaml")

    if getattr(args, "init", False):
        req_path = asset / "requirements.json"
        if req_path.exists() and not getattr(args, "force", False):
            print(f"Error: {req_path} already exists (use --force to overwrite)", file=sys.stderr)
            return 1
        dev_path = asset / "evals" / "dev.yaml"
        dev_cases = parse_eval_cases_yaml(dev_path) if dev_path.is_file() else []
        draft = draft_contract(asset, meta, dev_cases)
        req_path.write_text(json.dumps(draft, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Generated unapproved contract draft: {req_path}")
        print(f"  {len(draft['requirements'])} requirement(s), {len(draft['references'])} reference(s)")
        print("  Next: review requirements.json and set approved=true with approved_by.")
        return 0

    champion = _resolve_champion_path(asset, meta)
    if not champion:
        print("Error: Champion not found", file=sys.stderr)
        return 1
    paths = {"champion": champion}
    paths.update({p.stem: p for p in sorted((asset / "candidates").glob("challenger_*.md"))})
    paths.update({p.parent.name: p for p in sorted((asset / "candidates").glob("challenger_*/SKILL.md"))})
    if args.candidate:
        paths = {k: p for k, p in paths.items() if k == args.candidate.removesuffix(".md")}
        if not paths:
            print("Error: candidate not found", file=sys.stderr)
            return 1
    checks = {cid: check_contract(asset, path, champion) for cid, path in paths.items()}
    payload = {"asset": args.name, "contract_checks": checks}
    if args.output:
        output = Path(args.output).expanduser()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(gates_markdown({cid: check | {"eligible": False} for cid, check in checks.items()}))
    return 0 if all(c["status"] == "PASS" for c in checks.values()) else 2


def cmd_verify(args: argparse.Namespace) -> int:
    asset = workspace.ASSETS_DIR / args.name
    if not asset.is_dir():
        print(f"Error: asset '{args.name}' not found ({workspace.ASSETS_DIR})", file=sys.stderr)
        return 1
    meta = parse_simple_mapping_yaml(asset / "meta.yaml")
    champion = _resolve_champion_path(asset, meta)
    if not champion:
        print("Error: Champion not found", file=sys.stderr)
        return 1

    cand_id = args.candidate.removesuffix(".md")
    if cand_id == "champion":
        candidate_path = champion
    else:
        pkg_entry = asset / "candidates" / cand_id / "SKILL.md"
        file_entry = asset / "candidates" / f"{cand_id}.md"
        candidate_path = pkg_entry if pkg_entry.is_file() else file_entry if file_entry.is_file() else None
    if not candidate_path:
        print(f"Error: candidate '{args.candidate}' not found", file=sys.stderr)
        return 1

    try:
        contract, contract_text = load_contract(asset)
    except ContractError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    sources: list[Path] = [Path(p).expanduser() for p in (args.evidence or [])]
    if args.from_arena or not sources:
        for p in _collect_arena_artifact_paths(args.name, cand_id):
            if p not in sources:
                sources.append(p)

    verification_path = asset / "verification" / f"{cand_id}.json"
    print(f"Independent contract verification (verify): {args.name} / {cand_id}")
    print(f"  Candidate  : {candidate_path}")
    print(f"  Evidence   : {len(sources)} file(s)")
    print(f"  Output     : {verification_path}")

    if args.dry_run:
        mode = f"independent-cli ({args.cli})" if args.cli else "scaffold (UNVERIFIED)"
        print(f"  Mode       : {mode}")
        print("\n[dry-run] Verification plan checked; no files written.")
        return 0

    try:
        evidence_map = stage_evidence_files(asset, cand_id, sources)
    except ContractError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if not evidence_map:
        # Include candidate entry file itself only as a fallback placeholder when scaffolding?
        # No: contract-format.md requires actual evidence files. Warn clearly if empty.
        print("Warning: no staged evidence files. Pass --evidence <path> or --from-arena.", file=sys.stderr)

    req_results: dict[str, dict[str, str]] | None = None
    reviewed_by = (args.reviewer or "").strip()

    if args.cli:
        cfg = parse_simple_mapping_yaml(workspace.CONFIG_PATH)
        cli_name = args.cli
        model = getattr(args, "model", "") or str(cfg.get("default_model", "")).strip()
        effort = (getattr(args, "effort", "") or "").strip() or str(cfg.get("default_effort", "")).strip()
        if not evidence_map:
            print("Error: --cli independent verification requires at least 1 evidence file (--evidence or --from-arena).", file=sys.stderr)
            return 2
        evidence_snippets: list[str] = []
        for rel, digest in evidence_map.items():
            full = (asset / rel).resolve()
            size = full.stat().st_size
            try:
                body = full.read_text(encoding="utf-8")[:4000]
            except UnicodeError:
                body = f"(binary file, {size} bytes, sha256={digest})"
            evidence_snippets.append(f"### Evidence: {rel} (sha256={digest[:12]}..., {size} bytes)\n{body}")

        req_ids = [r["id"] for r in contract["requirements"]]
        reviewer_prompt = (
            "You are an independent contract verifier for skill-walker.\n"
            "Inspect the candidate and the actual staged evidence files against every requirement.\n"
            "Do NOT assume PASS from declaration keywords alone; mark UNVERIFIED if evidence does not prove the requirement, or FAIL if violated.\n"
            "Respond with RAW JSON ONLY (no markdown fences) matching this exact schema:\n"
            '{"requirements": {"<id>": {"status": "PASS|FAIL|UNVERIFIED", "reason": "concise concrete evidence-based reason"}}}\n'
            f"Required IDs: {json.dumps(req_ids, ensure_ascii=False)}\n\n"
            f"## Contract & References\n{contract_text}\n\n"
            f"## Candidate ({candidate_path.name})\n{candidate_path.read_text(encoding='utf-8')[:8000]}\n\n"
            f"## Staged Evidence Files\n" + "\n\n".join(evidence_snippets) + "\n"
        )
        print(f"  Running independent reviewer ({cli_name}, model={model or 'default'})...", flush=True)
        raw_out, elapsed, _ = model_cli._run_cli_prompt(
            cli_name, reviewer_prompt, timeout=180, isolated=True, model=model, effort=effort
        )
        try:
            req_results = parse_reviewer_json(raw_out, req_ids)
        except ContractError as exc:
            print(f"Error: failed to parse independent reviewer response: {exc}", file=sys.stderr)
            return 2
        reviewed_by = reviewed_by or f"independent-cli:{cli_name}:{model or 'default'}"
        print(f"  Independent reviewer finished [{elapsed:.1f}s]")
    else:
        reviewed_by = reviewed_by or "scaffold:pending-human-review"

    try:
        record = build_verification_record(
            asset,
            candidate_path,
            champion,
            reviewed_by=reviewed_by,
            evidence=evidence_map,
            requirement_results=req_results,
        )
    except ContractError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    verification_path.parent.mkdir(parents=True, exist_ok=True)
    verification_path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Saved verification record: {verification_path}")

    check = check_contract(asset, candidate_path, champion)
    print(gates_markdown({cand_id: check | {"eligible": False}}))
    workspace._auto_refresh_dashboard()
    return 0 if check["status"] == "PASS" else 2
