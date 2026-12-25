#!/usr/bin/env python3
"""Thin forwarding shim to the self-contained skill-walker CLI."""

from __future__ import annotations

import runpy
from pathlib import Path

TARGET = (
    Path(__file__).resolve().parent.parent
    / "assets"
    / "skill-walker"
    / "scripts"
    / "walker.py"
)

if __name__ == "__main__":
    runpy.run_path(str(TARGET), run_name="__main__")
