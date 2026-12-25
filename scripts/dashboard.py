"""Thin forwarding shim to the self-contained skill-walker dashboard generator."""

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

build_dashboard_html = _mod.build_dashboard_html
__all__ = ["build_dashboard_html"]
