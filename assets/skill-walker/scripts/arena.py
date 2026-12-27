"""Prepare Arena comparisons and dispatch to evaluation and reporting."""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import subprocess
import sys
import workspace
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from arena_evaluation import VALID_CLIS, VALID_EFFORTS, EvaluationRunner, _summarize
from arena_reports import run_arena_cli, run_arena_matrix
from contracts import check_contract, promotion_gate
from packages import MANIFEST, bundle_files, bundle_hashes


def _resolve_cli_model(
    cli_name: str,
    explicit_model: str,
    results: list[dict[str, Any]] | None = None,
) -> tuple[str, str]:
    """Return (resolved_model_name, source_label) for reporting."""
    if explicit_model.strip():
        return explicit_model.strip(), "explicit"
    if results:
        for r in results:
            usage = r.get("usage")
            if isinstance(usage, dict):
                m = str(usage.get("model", "")).strip()
                if m:
                    return m, "cli_usage"
    if cli_name == "codex":
        codex_cfg = Path.home() / ".codex" / "config.toml"
        if codex_cfg.is_file():
            match = re.search(
                r'^\s*model\s*=\s*"([^"]+)"',
                codex_cfg.read_text(encoding="utf-8", errors="ignore"),
                flags=re.MULTILINE,
            )
            if match and match.group(1).strip():
                return match.group(1).strip(), "~/.codex/config.toml"
    if cli_name == "claude":
        claude_cfg = Path.home() / ".claude" / "settings.json"
        if claude_cfg.is_file():
            try:
                parsed = json.loads(claude_cfg.read_text(encoding="utf-8", errors="ignore"))
                if isinstance(parsed, dict) and str(parsed.get("model", "")).strip():
                    return str(parsed["model"]).strip(), "~/.claude/settings.json"
            except json.JSONDecodeError:
                pass
    return f"{cli_name} default (unreported)", "cli_default"


def _arena_snapshot(eval_path, cases, candidate_specs):
    case_data = json.dumps(cases, ensure_ascii=False, sort_keys=True).encode("utf-8")
    eval_stat = eval_path.stat() if eval_path.is_file() else None
    bundles = {
        cid: bundle_hashes(Path(path))
        for cid, path, _description, _prefix in candidate_specs
        if path != "<none>" and Path(path).is_file()
    }
    return {
        "suite_sha256": hashlib.sha256(case_data).hexdigest(),
        "suite_stat": [eval_stat.st_mtime_ns, eval_stat.st_size] if eval_stat else None,
        "bundles": bundles,
    }


@dataclass
class _ArenaTargetResult:
    resolved_model: str
    model_source: str
    summaries: list[dict[str, Any]]
    cases: list[dict[str, Any]]


@dataclass
class _ArenaExecution:
    targets: list[_ArenaTargetResult]
    policy: dict[str, Any]
    stats: dict[str, Any]
    contracts: dict[str, Any]
    evidence: dict[str, Any]
    diffs: dict[str, Any]
    section_diffs: dict[str, Any]


def _parse_model_targets(
    models_arg: str, default_cli: str, default_effort: str = ""
) -> list[tuple[str, str, str]]:
    """Parse comma-separated matrix targets (`[cli:]model[@effort]`)."""
    targets: list[tuple[str, str, str]] = []
    for raw in models_arg.split(","):
        item = raw.strip()
        if not item:
            continue
        explicit_effort = ""
        if "@" in item:
            item, effort_part = item.rsplit("@", 1)
            explicit_effort = effort_part.strip().lower()
            if explicit_effort and explicit_effort not in VALID_EFFORTS:
                raise ValueError(
                    f"Unsupported reasoning effort: {explicit_effort!r} (expected one of {', '.join(VALID_EFFORTS)})"
                )
        eff = explicit_effort or (default_effort or "").strip().lower()
        if eff and eff not in VALID_EFFORTS:
            raise ValueError(
                f"Unsupported reasoning effort: {eff!r} (expected one of {', '.join(VALID_EFFORTS)})"
            )
        item = item.strip()
        if ":" in item:
            cli_part, model_part = item.split(":", 1)
            cli_part = cli_part.strip().lower()
            model_part = model_part.strip()
            if cli_part in VALID_CLIS:
                targets.append((cli_part, "" if model_part in ("", "default") else model_part, eff))
                continue
        targets.append((default_cli, "" if item in ("", "default") else item, eff))
    return targets


@dataclass
class Arena:
    home_dir: Path
    assets_dir: Path
    reports_dir: Path
    config_path: Path
    pricing_path: Path
    root_dir: Path
    walker_command: str
    evaluator: EvaluationRunner
    read_config: Callable[[Path], dict[str, Any]]
    read_cases: Callable[[Path], list[dict[str, str]]]
    section_diffs: Callable[[str, str], list[dict[str, Any]]]
    print_table: Callable[[list[str], list[list[str]]], None]
    promotion_inputs: Callable[[Path, Path], dict[str, str]]
    save_result: Callable[[Path, dict[str, Any], dict[str, Any]], None]
    refresh_dashboard: Callable[[], None]
    resolve_champion: Callable[[Path, dict[str, Any]], Path | None]

    def _capture_contracts(self, asset_name, candidate_specs):
        asset = self.assets_dir / asset_name
        champion = Path(candidate_specs[0][1])
        return {cid: check_contract(asset, Path(path), champion)
                for cid, path, _desc, _text in candidate_specs if cid != "bare"}


    def _gate_summaries(self, asset_name, summaries, candidate_specs, split, captured, *, inputs_changed=False):
        current = self._capture_contracts(asset_name, candidate_specs)
        by_id = {s["id"]: s for s in summaries}
        gates = {}
        for cid, check in current.items():
            before = captured[cid]
            if inputs_changed or before["snapshot"] != check["snapshot"] or before["review_sha256"] != check["review_sha256"]:
                check["status"] = "UNVERIFIED"
                check["reasons"].append("Contract/candidate/Champion/review changed during Arena; rerun required")
            gates[cid] = promotion_gate(check, by_id.get(cid), by_id.get("champion"), split)
        return gates


    def _arena_diffs(self, candidate_specs):
        entries = {cid: Path(path) for cid, path, _, _ in candidate_specs if Path(path).is_file()}
        if "champion" not in entries:
            return {}, {}
        champion_entry = entries["champion"]
        champion = bundle_files(champion_entry)
        diffs = {}
        section_diffs = {}
        for cid, path in entries.items():
            if not cid.startswith("challenger_"):
                continue
            candidate = bundle_files(path)
            if MANIFEST not in candidate and MANIFEST not in champion:
                candidate = {entries["champion"].name: path.read_bytes()}
            lines = []
            for name in sorted(champion.keys() | candidate.keys()):
                before = champion.get(name, b"").decode("utf-8", "replace").splitlines()
                after = candidate.get(name, b"").decode("utf-8", "replace").splitlines()
                lines.extend(difflib.unified_diff(
                    before, after, fromfile=f"champion/{name}", tofile=f"{cid}/{name}", lineterm=""
                ))
            diffs[cid] = lines[:400]
            section_diffs[cid] = self.section_diffs(
                champion[champion_entry.name].decode("utf-8", "replace"),
                path.read_text(encoding="utf-8", errors="replace"),
            )
        return diffs, section_diffs


    def _execute_cli_arena(
        self,
        args: argparse.Namespace,
        meta: dict[str, Any],
        targets: list[tuple[str, str, str]],
        eval_path: Path,
        cases: list[dict[str, str]],
        candidate_specs: list[tuple[str, str, str, str]],
        *,
        matrix: bool = False,
    ) -> _ArenaExecution:
        """Execute one shared job queue and aggregate results per target and candidate."""
        contracts = self._capture_contracts(args.name, candidate_specs)
        evidence = _arena_snapshot(eval_path, cases, candidate_specs)
        asset = self.assets_dir / args.name
        if eval_path.is_file():
            evidence["promotion_inputs"] = self.promotion_inputs(asset, eval_path)
        diffs, section_diffs = self._arena_diffs(candidate_specs)
        pricing = self.read_config(self.pricing_path)
        jobs = [
            (cli, model, effort, cid, prefix, case) if effort else (cli, model, cid, prefix, case)
            for cli, model, effort in targets
            for cid, _path, _desc, prefix in candidate_specs
            for case in cases
        ]
        policy = self.evaluator._arena_policy(meta, candidate_specs, no_cache=getattr(args, "no_cache", False))
        results, stats = self.evaluator._run_eval_jobs(jobs, pricing, self.evaluator._resolve_jobs(args), policy)
        if "promotion_inputs" in evidence:
            current_cases = self.read_cases(eval_path) if eval_path.is_file() else []
            evidence["inputs_changed"] = (
                evidence["promotion_inputs"] != self.promotion_inputs(asset, eval_path)
                or cases != current_cases
                or evidence["bundles"] != _arena_snapshot(eval_path, cases, candidate_specs)["bundles"]
                or any(Path(path).read_text(encoding="utf-8") != prefix
                       for cid, path, _, prefix in candidate_specs if cid != "bare")
            )
        target_results: list[_ArenaTargetResult] = []
        case_count = len(cases)
        target_size = len(candidate_specs) * case_count
        for index, (cli, model, _effort) in enumerate(targets):
            start = index * target_size
            target_cases = results[start : start + target_size]
            summaries = []
            ordered_cases = []
            for candidate_index, (cid, _path, _desc, prefix) in enumerate(candidate_specs):
                if matrix:
                    # Matrix reports keep repeated candidate selections in their own positional blocks.
                    candidate_start = candidate_index * case_count
                    candidate_cases = target_cases[candidate_start : candidate_start + case_count]
                else:
                    candidate_cases = [row for row in target_cases if row["candidate"] == cid]
                summaries.append({"id": cid, **_summarize(candidate_cases, prefix)})
                ordered_cases.extend(candidate_cases)
            resolved, source = _resolve_cli_model(cli, model, target_cases)
            target_results.append(_ArenaTargetResult(resolved, source, summaries, ordered_cases))
        return _ArenaExecution(target_results, policy, stats, contracts, evidence, diffs, section_diffs)


    def run(self, args: argparse.Namespace) -> int:
        asset_dir = self.assets_dir / args.name
        if not asset_dir.is_dir():
            print(f"Error: asset '{args.name}' not found ({self.assets_dir})", file=sys.stderr)
            return 1

        meta_path = asset_dir / "meta.yaml"
        if not meta_path.exists():
            print(f"Error: missing {meta_path}", file=sys.stderr)
            return 1
        meta = self.read_config(meta_path)
        cfg = self.read_config(self.config_path)

        eval_path = asset_dir / "evals" / f"{args.split}.yaml"
        cases = self.read_cases(eval_path)
        if not cases:
            print(f"Error: no eval cases in {eval_path}", file=sys.stderr)
            return 1

        champion_path = self.resolve_champion(asset_dir, meta)
        if champion_path is None:
            print(
                f"Error: Champion file not found (source_path={meta.get('source_path', '')}, entry_file={meta.get('entry_file', 'SKILL.md')})",
                file=sys.stderr,
            )
            return 1

        engine = args.engine or str(cfg.get("default_engine", "cli"))
        cli_name = workspace.resolve_default_cli(cfg, args.cli)
        model = getattr(args, "model", "") or str(cfg.get("default_model", "")).strip()
        effort = (getattr(args, "effort", "") or "").strip() or str(cfg.get("default_effort", "")).strip()
        provider = args.provider or str(cfg.get("default_provider", "openai:gpt-4.1"))
        bare_model = str(cfg.get("bare_model", provider))
        champion_text = champion_path.read_text(encoding="utf-8")

        candidate_specs: list[tuple[str, str, str, str]] = [
            ("champion", str(champion_path), "Current Champion", champion_text),
            ("bare", "<none>", f"No-skill baseline ({cli_name if engine == 'cli' else bare_model})", ""),
        ]
        candidates_dir = asset_dir / "candidates"
        if candidates_dir.is_dir():
            for cand_file in sorted(candidates_dir.glob("challenger_*.md")):
                cand_text = cand_file.read_text(encoding="utf-8")
                candidate_specs.append((cand_file.stem, str(cand_file), "Evolved candidate", cand_text))

        if candidates_dir.is_dir():
            packaged = set()
            for entry in sorted(candidates_dir.glob("challenger_*/SKILL.md")):
                bundle_files(entry)  # reject malformed/escaping manifests before execution
                packaged.add(entry.parent.name)
                candidate_specs.append((entry.parent.name, str(entry), "Packaged candidate", entry.read_text(encoding="utf-8")))
            candidate_specs = [spec for spec in candidate_specs if not (spec[0] in packaged and Path(spec[1]).suffix == ".md" and Path(spec[1]).name != "SKILL.md")]

        candidates_arg = (getattr(args, "candidates", "") or "").strip()
        if candidates_arg:
            spec_by_id = {spec[0]: spec for spec in candidate_specs}
            requested = [c.strip() for c in candidates_arg.split(",") if c.strip()]
            missing = [c for c in requested if c not in spec_by_id]
            if missing or not requested:
                available = ", ".join(spec_by_id.keys())
                print(
                    f"Error: --candidates '{candidates_arg}' includes unknown id(s) ({', '.join(missing) or 'empty'}). Available: {available}",
                    file=sys.stderr,
                )
                return 1
            candidate_specs = [spec_by_id[c] for c in requested]

        models_arg = getattr(args, "models", "").strip()
        if engine == "cli" and models_arg:
            targets = _parse_model_targets(models_arg, cli_name, default_effort=effort)
            if targets:
                return run_arena_matrix(self, args, meta, targets, eval_path, cases, candidate_specs)

        if engine == "cli":
            return run_arena_cli(self, args, meta, cli_name, model, eval_path, cases, candidate_specs, effort=effort)

        print("Promptfoo scores are diagnostic only; promotion requires a gated CLI holdout Arena.")
        prompts: list[dict[str, str]] = []
        for cid, path, _desc, text in candidate_specs:
            if cid == "bare":
                prompts.append({"id": "bare", "label": f"Bare ({bare_model})", "raw": "{{input}}"})
            else:
                label = f"Champion ({Path(path).name})" if cid == "champion" else f"Challenger ({cid})"
                prompts.append(
                    {
                        "id": cid,
                        "label": label,
                        "raw": f"{text}\n\n---\nUser request:\n{{{{input}}}}",
                    }
                )

        tests: list[dict[str, Any]] = []
        for case in cases:
            tests.append(
                {
                    "description": case.get("id", "case"),
                    "vars": {"input": case.get("input", "")},
                    "assert": [
                        {
                            "type": "llm-rubric",
                            "value": (
                                f"Expected: {case.get('expected', '')}\n"
                                f"Rubric: {case.get('rubric', '')}"
                            ),
                        }
                    ],
                }
            )

        self.reports_dir.mkdir(parents=True, exist_ok=True)
        generated_cfg_path = self.reports_dir / f"{args.name}-{args.split}.promptfoo.json"
        result_path = self.reports_dir / f"{args.name}-{args.split}-result.json"
        promptfoo_config = {
            "description": f"skill-walker arena: {args.name} ({args.split})",
            "providers": [provider],
            "prompts": prompts,
            "tests": tests,
            "outputPath": str(result_path),
        }
        generated_cfg_path.write_text(
            json.dumps(promptfoo_config, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

        cmd = ["npx", "--yes", "promptfoo@latest", "eval", "-c", str(generated_cfg_path)]

        print(f"Arena: {args.name} (kind={meta.get('kind', 'unknown')}, split={args.split}, engine=promptfoo)")
        print(f"Eval suite : {eval_path} ({len(cases)} cases)")
        print(f"Provider   : {provider}")
        print(f"Config     : {generated_cfg_path}")
        print("Candidates:")
        self.print_table(
            ["Candidate", "Role", "Path"],
            [[cid, desc, path] for cid, path, desc, _ in candidate_specs],
        )
        print(f"\nCommand: {' '.join(cmd)}")

        if args.dry_run:
            print("\n[dry-run] Generated Promptfoo config only; skipped execution.")
            return 0

        proc = subprocess.run(cmd, cwd=self.root_dir, check=False)
        return proc.returncode
