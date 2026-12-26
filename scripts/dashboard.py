"""Thin forwarding shim to the self-contained skill-walker Markdown briefing renderer."""

from __future__ import annotations

import importlib.util
from pathlib import Path

_TARGET = (
    Path(__file__).resolve().parent.parent
    / "assets"
    / "skill-walker"
    / "scripts"
    / "dashboard.py"
)

_spec = importlib.util.spec_from_file_location("_skill_walker_dashboard", _TARGET)
if _spec is None or _spec.loader is None:
    raise ImportError(f"Cannot load dashboard module from {_TARGET}")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

build_briefing_markdown = _mod.build_briefing_markdown
build_asset_report_markdown = _mod.build_asset_report_markdown
write_markdown_reports = _mod.write_markdown_reports
__all__ = ["build_briefing_markdown", "build_asset_report_markdown", "write_markdown_reports"]
