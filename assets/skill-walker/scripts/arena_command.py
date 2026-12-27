"""Wire the evaluation engine to the current Walker workspace."""
from __future__ import annotations

import argparse
import model_cli
import re
import workspace
from arena import Arena
from arena_evaluation import EvaluationRunner
from pathlib import Path
from promotion import _promotion_inputs
from typing import Any
from workspace import (
    ROOT_DIR,
    WALKER_CMD,
    _dashboard_report,
    _history_id,
    _print_table,
    _resolve_champion_path,
    _write_history,
    _write_json_atomically,
    parse_eval_cases_yaml,
    parse_simple_mapping_yaml,
)


def _split_markdown_sections(text: str) -> list[tuple[str, str]]:
    """Split markdown text into ordered (heading, body) tuples using H1-H3 headings."""
    sections: list[tuple[str, list[str]]] = []
    current_heading = "(intro)"
    current_lines: list[str] = []
    in_fence = False

    for line in text.splitlines():
        if re.match(r"^\s*```", line):
            in_fence = not in_fence
            current_lines.append(line)
            continue
        if not in_fence:
            m = re.match(r"^#{1,3}\s+(.+?)\s*$", line)
            if m:
                body = "\n".join(current_lines).strip()
                if body or current_heading != "(intro)":
                    sections.append((current_heading, current_lines))
                current_heading = m.group(1).strip()
                current_lines = [line]
                continue
        current_lines.append(line)

    if current_lines or current_heading != "(intro)":
        if "\n".join(current_lines).strip() or current_heading != "(intro)":
            sections.append((current_heading, current_lines))

    return [(h, "\n".join(lines).strip()) for h, lines in sections]


def _compute_section_diffs(champ_text: str, cand_text: str) -> list[dict[str, Any]]:
    """Compare markdown section sizes between champion and candidate."""
    champ_list = _split_markdown_sections(champ_text)
    cand_list = _split_markdown_sections(cand_text)

    champ_map: dict[str, int] = {}
    order: list[str] = []
    for heading, body in champ_list:
        if heading not in champ_map:
            order.append(heading)
        champ_map[heading] = champ_map.get(heading, 0) + len(body)

    cand_map: dict[str, int] = {}
    for heading, body in cand_list:
        if heading not in cand_map and heading not in champ_map:
            order.append(heading)
        cand_map[heading] = cand_map.get(heading, 0) + len(body)

    diffs: list[dict[str, Any]] = []
    for heading in order:
        c_len = champ_map.get(heading, 0)
        n_len = cand_map.get(heading, 0)
        if c_len == 0 and n_len == 0:
            continue
        delta = n_len - c_len
        if n_len == 0:
            status = "removed"
        elif c_len == 0:
            status = "added"
        elif delta <= -30:
            status = "compressed"
        elif delta >= 30:
            status = "expanded"
        else:
            status = "unchanged"
        diffs.append(
            {
                "heading": heading,
                "champ_chars": c_len,
                "cand_chars": n_len,
                "delta_chars": delta,
                "status": status,
            }
        )
    return diffs


def _save_arena_result(path: Path, payload: dict[str, Any], evidence: dict[str, Any]) -> None:
    run_id = _history_id()
    payload.update(run_id=run_id, evaluation=evidence)
    _write_history("arena", run_id, _dashboard_report(payload))
    _write_json_atomically(path, payload)


def _arena() -> Arena:
    return Arena(
        home_dir=workspace.HOME_DIR,
        assets_dir=workspace.ASSETS_DIR,
        reports_dir=workspace.REPORTS_DIR,
        config_path=workspace.CONFIG_PATH,
        pricing_path=workspace.PRICING_PATH,
        root_dir=ROOT_DIR,
        walker_command=WALKER_CMD,
        evaluator=EvaluationRunner(
            home_dir=workspace.HOME_DIR,
            reports_dir=workspace.REPORTS_DIR,
            config_path=workspace.CONFIG_PATH,
            run_prompt=model_cli._run_cli_prompt,
            read_config=parse_simple_mapping_yaml,
        ),
        read_config=parse_simple_mapping_yaml,
        read_cases=parse_eval_cases_yaml,
        section_diffs=_compute_section_diffs,
        print_table=_print_table,
        promotion_inputs=_promotion_inputs,
        save_result=_save_arena_result,
        refresh_dashboard=workspace._auto_refresh_dashboard,
        resolve_champion=_resolve_champion_path,
    )


def cmd_arena(args: argparse.Namespace) -> int:
    return _arena().run(args)
