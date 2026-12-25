"""Zero-dependency single-file HTML dashboard generator for skill-walker (Linear-inspired)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _safe_json_for_script(payload: dict[str, Any]) -> str:
    """Serialize JSON safely for embedding inside a <script type='application/json'> tag."""
    return json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")


def build_dashboard_html(reports: list[dict[str, Any]], home_dir: Path) -> str:
    """Render a Linear-inspired, evaluator-first interactive HTML dashboard."""
    data_json = _safe_json_for_script(
        {
            "home": str(home_dir),
            "reports": reports,
        }
    )

    return f"""<!DOCTYPE html>
<html lang="ko" data-theme="dark">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="dark light">
  <title>skill-walker — Arena Dashboard</title>
  <style>
    :root,
    html[data-theme="dark"] {{
      --bg-0: #08090a;
      --bg-1: #0f1011;
      --bg-2: #141516;
      --bg-3: #1c1c1f;
      --bg-hover: #28282c;

      --border-subtle: rgba(255, 255, 255, 0.06);
      --border-primary: #23252a;
      --border-secondary: #34343a;

      --text-primary: #f7f8f8;
      --text-secondary: #d0d6e0;
      --text-tertiary: #8a8f98;
      --text-quaternary: #62666d;

      --accent: #5e6ad2;
      --accent-hover: #7170ff;
      --accent-soft: rgba(94, 106, 210, 0.14);

      --success: #4cb782;
      --success-soft: rgba(76, 183, 130, 0.12);
      --success-border: rgba(76, 183, 130, 0.28);

      --warning: #f2994a;
      --warning-soft: rgba(242, 153, 74, 0.12);
      --warning-border: rgba(242, 153, 74, 0.28);

      --danger: #eb5757;
      --danger-soft: rgba(235, 87, 87, 0.12);
      --danger-border: rgba(235, 87, 87, 0.28);

      --diff-add-bg: rgba(76, 183, 130, 0.11);
      --diff-del-bg: rgba(235, 87, 87, 0.11);
      --diff-hunk-bg: rgba(94, 106, 210, 0.12);
      --diff-hunk-text: #a5b4fc;

      color-scheme: dark;
      scrollbar-color: #34343a #0f1011;
    }}

    html[data-theme="light"] {{
      --bg-0: #f7f8fa;
      --bg-1: #ffffff;
      --bg-2: #ffffff;
      --bg-3: #f2f3f5;
      --bg-hover: #e9ebef;

      --border-subtle: rgba(15, 23, 42, 0.08);
      --border-primary: #e2e5ea;
      --border-secondary: #cbd2da;

      --text-primary: #111318;
      --text-secondary: #374151;
      --text-tertiary: #5f6672;
      --text-quaternary: #8b929e;

      --accent: #5e6ad2;
      --accent-hover: #4e59c4;
      --accent-soft: rgba(94, 106, 210, 0.10);

      --success: #16794f;
      --success-soft: rgba(22, 121, 79, 0.09);
      --success-border: rgba(22, 121, 79, 0.25);

      --warning: #b45309;
      --warning-soft: rgba(180, 83, 9, 0.09);
      --warning-border: rgba(180, 83, 9, 0.25);

      --danger: #b42318;
      --danger-soft: rgba(180, 35, 24, 0.09);
      --danger-border: rgba(180, 35, 24, 0.25);

      --diff-add-bg: rgba(22, 121, 79, 0.09);
      --diff-del-bg: rgba(180, 35, 24, 0.09);
      --diff-hunk-bg: rgba(94, 106, 210, 0.09);
      --diff-hunk-text: #4338ca;

      color-scheme: light;
      scrollbar-color: #cbd2da #f2f3f5;
    }}

    * {{
      box-sizing: border-box;
    }}

    html, body {{
      margin: 0;
      padding: 0;
      min-block-size: 100%;
      background: var(--bg-0);
      color: var(--text-primary);
      font-family: "Inter Variable", "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", "Apple SD Gothic Neo", "Noto Sans KR", sans-serif;
      font-feature-settings: "cv01", "ss03";
      font-size: 14px;
      line-height: 1.5;
      -webkit-font-smoothing: antialiased;
    }}

    .mono {{
      font-family: ui-monospace, SFMono-Regular, "Berkeley Mono", Menlo, monospace;
      font-variant-numeric: tabular-nums;
    }}

    /* Linear App Shell */
    .app-shell {{
      display: grid;
      grid-template-columns: 248px minmax(0, 1fr);
      min-block-size: 100vh;
    }}

    .sidebar {{
      background: var(--bg-1);
      border-inline-end: 1px solid var(--border-primary);
      display: flex;
      flex-direction: column;
      padding: 16px 12px;
      gap: 16px;
      position: sticky;
      inset-block-start: 0;
      block-size: 100vh;
      overflow-y: auto;
    }}

    .brand {{
      padding: 4px 8px;
    }}

    .brand-title {{
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 14px;
      font-weight: 600;
      letter-spacing: -0.015em;
      color: var(--text-primary);
    }}

    .brand-mark {{
      inline-size: 18px;
      block-size: 18px;
      border-radius: 5px;
      background: var(--accent);
      display: inline-grid;
      place-items: center;
      color: #fff;
      font-size: 10px;
      font-weight: 700;
      box-shadow: 0 0 16px rgba(94, 106, 210, 0.35);
    }}

    .brand-sub {{
      margin: 4px 0 0;
      font-size: 11px;
      color: var(--text-quaternary);
    }}

    .sidebar-label {{
      font-size: 11px;
      font-weight: 500;
      color: var(--text-quaternary);
      padding: 0 8px;
      margin-bottom: 6px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }}

    .run-list {{
      display: flex;
      flex-direction: column;
      gap: 2px;
      flex: 1;
    }}

    .run-item {{
      appearance: none;
      border: 1px solid transparent;
      background: transparent;
      color: var(--text-secondary);
      width: 100%;
      text-align: left;
      padding: 8px 10px;
      border-radius: 6px;
      cursor: pointer;
      display: flex;
      flex-direction: column;
      gap: 2px;
      font: inherit;
    }}

    .run-item:hover {{
      background: var(--bg-hover);
      color: var(--text-primary);
    }}

    .run-item[aria-current="true"] {{
      background: var(--bg-3);
      border-color: var(--border-secondary);
      color: var(--text-primary);
    }}

    .run-item-top {{
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 13px;
      font-weight: 500;
    }}

    .status-dot {{
      inline-size: 7px;
      block-size: 7px;
      border-radius: 50%;
      flex-shrink: 0;
    }}

    .status-dot.good {{ background: var(--success); }}
    .status-dot.warn {{ background: var(--warning); }}
    .status-dot.neutral {{ background: var(--accent); }}

    .run-item-meta {{
      font-size: 11px;
      color: var(--text-quaternary);
      padding-inline-start: 15px;
    }}

    .sidebar-footer {{
      border-top: 1px solid var(--border-subtle);
      padding-top: 12px;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }}

    .home-pill {{
      font-size: 11px;
      color: var(--text-quaternary);
      padding: 4px 8px;
      border-radius: 5px;
      background: var(--bg-2);
      border: 1px solid var(--border-subtle);
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }}

    .theme-btn {{
      appearance: none;
      border: 1px solid var(--border-primary);
      background: var(--bg-2);
      color: var(--text-secondary);
      font: inherit;
      font-size: 12px;
      padding: 6px 10px;
      border-radius: 6px;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }}

    .theme-btn:hover {{
      background: var(--bg-hover);
      color: var(--text-primary);
    }}

    /* Main Workspace */
    .workspace {{
      padding: 28px 32px 64px;
      max-inline-size: 1100px;
      inline-size: 100%;
      margin-inline: auto;
    }}

    /* Decision Hero */
    .decision-header {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-start;
      gap: 16px;
      margin-block-end: 20px;
    }}

    .decision-left {{
      flex: 1 1 360px;
      min-inline-size: 0;
    }}

    .eyebrow {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
      margin-block-end: 8px;
      font-size: 12px;
      color: var(--text-tertiary);
    }}

    .decision-title {{
      margin: 0;
      font-size: 22px;
      font-weight: 600;
      letter-spacing: -0.02em;
      line-height: 1.3;
      color: var(--text-primary);
    }}

    .decision-sub {{
      margin: 6px 0 0;
      font-size: 13px;
      color: var(--text-tertiary);
    }}

    .cta-group {{
      display: flex;
      flex-direction: column;
      align-items: flex-start;
      gap: 6px;
      max-inline-size: 100%;
    }}

    .btn-primary {{
      appearance: none;
      border: 1px solid rgba(255, 255, 255, 0.1);
      background: var(--accent);
      color: #ffffff;
      font: inherit;
      font-size: 13px;
      font-weight: 500;
      height: 34px;
      padding: 0 14px;
      border-radius: 6px;
      cursor: pointer;
      white-space: nowrap;
      transition: background 0.15s ease;
    }}

    .btn-primary:hover {{
      background: var(--accent-hover);
    }}

    .btn-secondary {{
      appearance: none;
      border: 1px solid var(--border-primary);
      background: var(--bg-2);
      color: var(--text-secondary);
      font: inherit;
      font-size: 12px;
      font-weight: 500;
      height: 30px;
      padding: 0 10px;
      border-radius: 6px;
      cursor: pointer;
      white-space: nowrap;
    }}

    .btn-secondary:hover {{
      background: var(--bg-hover);
      color: var(--text-primary);
    }}

    .cta-cmd {{
      font-size: 11px;
      color: var(--text-quaternary);
      max-inline-size: 380px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }}

    /* Badges */
    .badge {{
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 2px 8px;
      border-radius: 4px;
      font-size: 11px;
      font-weight: 600;
      letter-spacing: 0.01em;
      border: 1px solid transparent;
      font-variant-numeric: tabular-nums;
      white-space: nowrap;
    }}

    .badge.good {{
      background: var(--success-soft);
      color: var(--success);
      border-color: var(--success-border);
    }}

    .badge.warn {{
      background: var(--warning-soft);
      color: var(--warning);
      border-color: var(--warning-border);
    }}

    .badge.bad {{
      background: var(--danger-soft);
      color: var(--danger);
      border-color: var(--danger-border);
    }}

    .badge.neutral {{
      background: var(--accent-soft);
      color: var(--accent);
      border-color: rgba(94, 106, 210, 0.25);
    }}

    .badge.muted {{
      background: var(--bg-3);
      color: var(--text-tertiary);
      border-color: var(--border-primary);
    }}

    /* Adaptive KPI Strip */
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(185px, 1fr));
      gap: 12px;
      margin-block-end: 20px;
    }}

    .kpi-card {{
      background: var(--bg-2);
      border: 1px solid var(--border-primary);
      border-radius: 8px;
      padding: 14px 16px;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }}

    .kpi-label {{
      font-size: 12px;
      color: var(--text-tertiary);
      display: flex;
      justify-content: space-between;
      align-items: center;
    }}

    .kpi-value {{
      font-size: 24px;
      font-weight: 600;
      letter-spacing: -0.025em;
      color: var(--text-primary);
      font-variant-numeric: tabular-nums;
      display: flex;
      align-items: baseline;
      gap: 8px;
    }}

    .kpi-delta {{
      font-size: 13px;
      font-weight: 500;
    }}

    .kpi-delta.good {{ color: var(--success); }}
    .kpi-delta.warn {{ color: var(--warning); }}
    .kpi-delta.bad {{ color: var(--danger); }}
    .kpi-delta.muted {{ color: var(--text-tertiary); }}

    .kpi-desc {{
      font-size: 12px;
      color: var(--text-quaternary);
    }}

    /* Workspace Tabs */
    .tab-bar {{
      display: flex;
      gap: 4px;
      border-block-end: 1px solid var(--border-primary);
      margin-block-end: 20px;
    }}

    .tab-btn {{
      appearance: none;
      border: none;
      background: transparent;
      color: var(--text-tertiary);
      font: inherit;
      font-size: 13px;
      font-weight: 500;
      padding: 8px 12px 10px;
      cursor: pointer;
      position: relative;
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }}

    .tab-btn:hover {{
      color: var(--text-primary);
    }}

    .tab-btn[aria-selected="true"] {{
      color: var(--text-primary);
    }}

    .tab-btn[aria-selected="true"]::after {{
      content: "";
      position: absolute;
      inset-inline: 8px;
      inset-block-end: -1px;
      block-size: 2px;
      background: var(--accent);
      border-radius: 2px 2px 0 0;
    }}

    .tab-count {{
      font-size: 11px;
      color: var(--text-quaternary);
      background: var(--bg-3);
      padding: 1px 6px;
      border-radius: 999px;
      font-variant-numeric: tabular-nums;
    }}

    /* Panel */
    .panel {{
      background: var(--bg-2);
      border: 1px solid var(--border-primary);
      border-radius: 8px;
      overflow: hidden;
      margin-block-end: 16px;
    }}

    .panel-header {{
      padding: 12px 16px;
      border-block-end: 1px solid var(--border-subtle);
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
    }}

    .panel-title {{
      margin: 0;
      font-size: 13px;
      font-weight: 600;
      color: var(--text-primary);
    }}

    .panel-hint {{
      font-size: 12px;
      color: var(--text-quaternary);
    }}

    .panel-body {{
      padding: 16px;
    }}

    /* Overview Grid */
    .overview-grid {{
      display: grid;
      grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr);
      gap: 16px;
      margin-block-end: 16px;
    }}

    /* Tables */
    .table-wrap {{
      overflow-x: auto;
      container-type: inline-size;
    }}

    table {{
      inline-size: 100%;
      border-collapse: collapse;
      font-size: 13px;
    }}

    thead th {{
      font-size: 11px;
      font-weight: 500;
      color: var(--text-quaternary);
      text-transform: uppercase;
      letter-spacing: 0.03em;
      padding: 9px 10px;
      text-align: left;
      border-block-end: 1px solid var(--border-primary);
      background: var(--bg-1);
      white-space: nowrap;
    }}

    tbody th,
    tbody td {{
      padding: 9px 10px;
      border-block-end: 1px solid var(--border-subtle);
      white-space: nowrap;
      vertical-align: middle;
    }}

    @container (width < 680px) {{
      table {{
        font-size: 12px;
      }}
      thead th,
      tbody th,
      tbody td {{
        padding: 8px 6px;
      }}
      .mini-track {{
        display: none;
      }}
    }}

    tbody th {{
      text-align: left;
      font-weight: 500;
      color: var(--text-primary);
    }}

    tbody tr:last-child th,
    tbody tr:last-child td {{
      border-block-end: none;
    }}

    tbody tr:hover {{
      background: var(--bg-hover);
    }}

    .num {{
      text-align: right;
      font-variant-numeric: tabular-nums;
    }}

    .score-inline {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      justify-content: flex-end;
    }}

    .mini-track {{
      inline-size: 56px;
      block-size: 4px;
      border-radius: 999px;
      background: var(--bg-3);
      overflow: hidden;
    }}

    .mini-fill {{
      block-size: 100%;
      border-radius: 999px;
    }}

    .cell-btn {{
      appearance: none;
      border: none;
      background: transparent;
      padding: 0;
      cursor: pointer;
      font: inherit;
    }}

    .cell-btn:hover .badge {{
      box-shadow: 0 0 0 1px var(--accent);
    }}

    /* Pareto SVG */
    .pareto-svg {{
      inline-size: 100%;
      block-size: auto;
      display: block;
    }}

    /* Side-by-Side Compare View */
    .compare-toolbar {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      margin-block-end: 14px;
    }}

    .pill-group {{
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      align-items: center;
    }}

    .pill-btn {{
      appearance: none;
      border: 1px solid var(--border-primary);
      background: var(--bg-2);
      color: var(--text-tertiary);
      font: inherit;
      font-size: 12px;
      padding: 5px 10px;
      border-radius: 6px;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }}

    .pill-btn:hover {{
      color: var(--text-primary);
      background: var(--bg-hover);
    }}

    .pill-btn[aria-pressed="true"] {{
      border-color: var(--accent);
      background: var(--accent-soft);
      color: var(--text-primary);
    }}

    .io-context {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
      margin-block-end: 14px;
    }}

    .io-card {{
      background: var(--bg-2);
      border: 1px solid var(--border-primary);
      border-radius: 8px;
      padding: 12px 14px;
    }}

    .io-label {{
      font-size: 11px;
      font-weight: 600;
      color: var(--text-quaternary);
      text-transform: uppercase;
      letter-spacing: 0.04em;
      margin-bottom: 6px;
    }}

    .io-text {{
      margin: 0;
      font-size: 13px;
      color: var(--text-secondary);
      white-space: pre-wrap;
      word-break: break-word;
      line-height: 1.55;
    }}

    .sbs-grid {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 14px;
    }}

    .sbs-card {{
      background: var(--bg-2);
      border: 1px solid var(--border-primary);
      border-radius: 8px;
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }}

    .sbs-card.highlight {{
      border-color: var(--success-border);
    }}

    .sbs-head {{
      padding: 12px 14px;
      background: var(--bg-1);
      border-block-end: 1px solid var(--border-subtle);
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
    }}

    .sbs-name {{
      font-size: 13px;
      font-weight: 600;
      display: flex;
      align-items: center;
      gap: 8px;
    }}

    .sbs-meta {{
      font-size: 11px;
      color: var(--text-quaternary);
    }}

    .sbs-judge {{
      padding: 10px 14px;
      border-block-end: 1px solid var(--border-subtle);
      font-size: 12px;
      color: var(--text-secondary);
      background: var(--bg-2);
    }}

    .sbs-output {{
      margin: 0;
      padding: 14px;
      font-family: inherit;
      font-size: 13px;
      line-height: 1.6;
      color: var(--text-primary);
      white-space: pre-wrap;
      word-break: break-word;
      background: var(--bg-2);
      flex: 1;
    }}

    /* Diff Viewer */
    .diff-stats {{
      display: inline-flex;
      gap: 8px;
      font-size: 12px;
      font-variant-numeric: tabular-nums;
    }}

    .diff-add-stat {{ color: var(--success); }}
    .diff-del-stat {{ color: var(--danger); }}

    .diff-box {{
      font-family: ui-monospace, SFMono-Regular, "Berkeley Mono", Menlo, monospace;
      font-size: 12px;
      line-height: 1.5;
      overflow-x: auto;
      background: var(--bg-1);
    }}

    .diff-line {{
      padding: 2px 14px;
      white-space: pre-wrap;
      word-break: break-word;
      border-inline-start: 2px solid transparent;
    }}

    .diff-line.add {{
      background: var(--diff-add-bg);
      border-inline-start-color: var(--success);
    }}

    .diff-line.del {{
      background: var(--diff-del-bg);
      border-inline-start-color: var(--danger);
    }}

    .diff-line.hunk {{
      background: var(--diff-hunk-bg);
      color: var(--diff-hunk-text);
      font-weight: 500;
      padding-block: 4px;
    }}

    .empty-state {{
      padding: 32px 20px;
      text-align: center;
      color: var(--text-tertiary);
      font-size: 13px;
    }}

    @media (max-width: 900px) {{
      .app-shell {{
        grid-template-columns: 1fr;
      }}
      .sidebar {{
        position: static;
        block-size: auto;
        border-inline-end: none;
        border-block-end: 1px solid var(--border-primary);
      }}
      .run-list {{
        flex-direction: row;
        overflow-x: auto;
      }}
      .run-item {{
        min-inline-size: 190px;
      }}
      .workspace {{
        padding: 20px 16px 48px;
      }}
      .kpi-grid,
      .overview-grid,
      .io-context,
      .sbs-grid {{
        grid-template-columns: 1fr;
      }}
      .cta-group {{
        align-items: flex-start;
      }}
    }}
  </style>
</head>
<body>
  <div class="app-shell">
    <aside class="sidebar">
      <div class="brand">
        <div class="brand-title">
          <span class="brand-mark">sw</span>
          <span>skill-walker</span>
        </div>
        <p class="brand-sub">don't sleep. use skill-walker.</p>
      </div>

      <div>
        <div class="sidebar-label">Arena Runs</div>
        <nav class="run-list" id="run-list" aria-label="Arena 실행 결과 목록"></nav>
      </div>

      <div class="sidebar-footer">
        <div class="home-pill mono" id="home-pill"></div>
        <button class="theme-btn" id="theme-toggle" type="button">
          <span>Theme</span>
          <span class="mono" id="theme-label">Dark</span>
        </button>
      </div>
    </aside>

    <main class="workspace" id="workspace"></main>
  </div>

  <script id="walker-data" type="application/json">{data_json}</script>
  <script>
    (function () {{
      const payload = JSON.parse(document.getElementById("walker-data").textContent);
      const reports = payload.reports || [];
      document.getElementById("home-pill").textContent = payload.home || "-";
      document.getElementById("home-pill").title = payload.home || "";

      const runListEl = document.getElementById("run-list");
      const workspaceEl = document.getElementById("workspace");
      const themeToggleBtn = document.getElementById("theme-toggle");
      const themeLabelEl = document.getElementById("theme-label");

      const state = {{
        runIndex: 0,
        tab: "overview",
        compareCase: "",
        compareCand: "",
        diffCand: "",
      }};

      const CAND_COLOR = {{
        champion: "#5e6ad2",
        bare: "#62666d",
        challenger_a: "#4cb782",
        challenger_b: "#f2994a",
      }};

      function colorFor(id) {{
        return CAND_COLOR[id] || "#a78bfa";
      }}

      function el(tag, attrs, text) {{
        const node = document.createElement(tag);
        if (attrs) {{
          for (const [k, v] of Object.entries(attrs)) {{
            if (k === "class") node.className = v;
            else if (v !== undefined && v !== null) node.setAttribute(k, String(v));
          }}
        }}
        if (text !== undefined && text !== null) node.textContent = String(text);
        return node;
      }}

      function svgEl(tag, attrs, text) {{
        const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
        if (attrs) {{
          for (const [k, v] of Object.entries(attrs)) {{
            node.setAttribute(k, String(v));
          }}
        }}
        if (text !== undefined && text !== null) node.textContent = String(text);
        return node;
      }}

      function statusKindForReport(rep) {{
        const p = rep.promotion || "";
        const v = rep.verdict || "";
        if (p.startsWith("PROMOTE ")) return "good";
        if (v.startsWith("SLEEP-TEST WARNING")) return "warn";
        return "neutral";
      }}

      function scoreTone(score, passed) {{
        if (!passed || score < 70) return "bad";
        if (score >= 85) return "good";
        return "warn";
      }}

      function fmtDelta(val, unit, decimals) {{
        const d = Number(val || 0);
        const fixed = decimals !== undefined ? d.toFixed(decimals) : String(Math.round(d));
        return (d > 0 ? "+" : "") + fixed + (unit || "");
      }}

      function copyWithFeedback(btn, text, origLabel) {{
        if (!navigator.clipboard) return;
        navigator.clipboard.writeText(text).then(() => {{
          btn.textContent = "복사됨 ✓";
          setTimeout(() => {{ btn.textContent = origLabel; }}, 1400);
        }});
      }}

      function setTheme(theme) {{
        document.documentElement.setAttribute("data-theme", theme);
        themeLabelEl.textContent = theme === "dark" ? "Dark" : "Light";
        try {{ localStorage.setItem("sw-theme", theme); }} catch (_) {{}}
      }}

      try {{
        const saved = localStorage.getItem("sw-theme");
        if (saved === "light" || saved === "dark") setTheme(saved);
      }} catch (_) {{}}

      themeToggleBtn.addEventListener("click", () => {{
        const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
        setTheme(next);
      }});

      function buildDecisionSummary(rep) {{
        const summaries = rep.summaries || [];
        const byId = Object.fromEntries(summaries.map(s => [s.id, s]));
        const champ = byId.champion;
        const bare = byId.bare;
        const pText = rep.promotion || "";
        const vText = rep.verdict || "";
        const promoteMatch = pText.match(/^PROMOTE\\s+(\\S+)/);

        if (promoteMatch && champ && byId[promoteMatch[1]]) {{
          const winner = byId[promoteMatch[1]];
          const scoreDiff = Number(winner.avg_score) - Number(champ.avg_score);
          const pct = champ.prompt_chars > 0
            ? Math.round((1 - winner.prompt_chars / champ.prompt_chars) * 100)
            : 0;
          const headline = winner.id + " 승격 추천 — 평균 " + fmtDelta(scoreDiff, "점", 1) +
            (pct > 0 ? ", 규칙 크기 " + pct + "% 축소" : "");
          return {{
            tone: "good",
            badge: "PROMOTE " + winner.id,
            headline,
            sub: "holdout 동일 조건 비교 결과 파레토 우위를 확보했습니다. 아래 '케이스 비교'와 '규칙 Diff'를 확인한 뒤 승인하세요.",
            ctaLabel: "promote 명령 복사",
            ctaCmd: "python3 scripts/walker.py promote " + rep.asset + " " + winner.id + " --apply",
            focusCand: winner.id,
          }};
        }}

        if (vText.startsWith("SLEEP-TEST WARNING")) {{
          return {{
            tone: "warn",
            badge: "SLEEP-TEST WARNING",
            headline: "대수면 경보 — 순정 모델(Bare)과 점수 차이가 없습니다",
            sub: "스킬·규칙이 현재 모델 기준 과잉 설계됐거나, eval 케이스가 너무 쉬워 변별력이 없을 수 있습니다. 환경 오염 여부를 함께 확인하세요.",
            ctaLabel: "evolve 명령 복사",
            ctaCmd: "python3 scripts/walker.py evolve " + rep.asset + " --cli " + (rep.cli || "antigravity") + " --run-arena",
            focusCand: "bare",
          }};
        }}

        const challengers = summaries.filter(s => s.id.startsWith("challenger_"));
        const fallbackCand = challengers.length > 0 ? challengers[0].id : (bare ? "bare" : "");
        return {{
          tone: "neutral",
          badge: "KEEP champion",
          headline: "현재 Champion 유지 권장",
          sub: "아직 Champion을 의미 있게 앞선 후보가 없습니다. 새 실패 사례가 생기면 walker capture로 dev.yaml에 추가하세요.",
          ctaLabel: "evolve 명령 복사",
          ctaCmd: "python3 scripts/walker.py evolve " + rep.asset + " --cli " + (rep.cli || "antigravity") + " --run-arena",
          focusCand: fallbackCand,
        }};
      }}

      function buildParetoSvg(summaries) {{
        const W = 760, H = 220;
        const padL = 48, padR = 32, padT = 24, padB = 38;
        const innerW = W - padL - padR;
        const innerH = H - padT - padB;
        const maxChars = Math.max(100, ...summaries.map(s => Number(s.prompt_chars || 0))) * 1.15;

        const xOf = c => padL + (Math.max(0, Number(c || 0)) / maxChars) * innerW;
        const yOf = sc => padT + innerH - (Math.max(0, Math.min(100, Number(sc || 0))) / 100) * innerH;

        const svg = svgEl("svg", {{
          class: "pareto-svg",
          viewBox: "0 0 " + W + " " + H,
          role: "img",
          "aria-label": "규칙 크기 대비 평균 점수 파레토 차트",
        }});

        // Ideal corner highlight
        svg.appendChild(svgEl("rect", {{
          x: padL, y: padT,
          width: innerW * 0.40, height: innerH * 0.30,
          rx: 4, fill: "var(--success-soft)",
        }}));
        svg.appendChild(svgEl("text", {{
          x: padL + 8, y: padT + 15,
          fill: "var(--success)", "font-size": "10", "font-weight": "600",
        }}, "이상적 영역 (작고 정확함)"));

        [0, 25, 50, 75, 100].forEach(val => {{
          const y = yOf(val);
          svg.appendChild(svgEl("line", {{
            x1: padL, y1: y, x2: W - padR, y2: y,
            stroke: "var(--border-subtle)",
          }}));
          svg.appendChild(svgEl("text", {{
            x: padL - 8, y: y + 3,
            "text-anchor": "end", fill: "var(--text-quaternary)", "font-size": "10",
          }}, String(val)));
        }});

        for (let i = 0; i <= 4; i++) {{
          const v = Math.round((maxChars / 4) * i);
          const x = xOf(v);
          svg.appendChild(svgEl("text", {{
            x: x, y: H - padB + 15,
            "text-anchor": "middle", fill: "var(--text-quaternary)", "font-size": "10",
          }}, v >= 1000 ? (v / 1000).toFixed(1) + "k" : String(v)));
        }}

        svg.appendChild(svgEl("text", {{
          x: padL + innerW / 2, y: H - 6,
          "text-anchor": "middle", fill: "var(--text-tertiary)", "font-size": "11",
        }}, "Rule Chars (규칙 파일 크기, 작을수록 저렴)"));

        const placed = [];
        summaries.forEach(s => {{
          const cx = xOf(s.prompt_chars);
          const cy = yOf(s.avg_score);
          const collide = placed.some(p => Math.abs(p.x - cx) < 60 && Math.abs(p.y - cy) < 18);
          const labelY = collide ? (cy + 16) : (cy - 10);
          placed.push({{ x: cx, y: labelY }});

          const g = svgEl("g");
          g.appendChild(svgEl("title", null, s.id + ": " + Number(s.avg_score).toFixed(1) + "점 / " + Number(s.prompt_chars || 0).toLocaleString() + " chars"));
          g.appendChild(svgEl("circle", {{
            cx, cy, r: 6, fill: colorFor(s.id), stroke: "var(--bg-2)", "stroke-width": 2,
          }}));
          const anchor = cx > W - padR - 110 ? "end" : "start";
          const dx = anchor === "end" ? -10 : 10;
          g.appendChild(svgEl("text", {{
            x: cx + dx, y: labelY,
            "text-anchor": anchor,
            fill: "var(--text-secondary)",
            "font-size": "11",
            "font-weight": "500",
          }}, s.id + " (" + Number(s.avg_score).toFixed(1) + ")"));
          svg.appendChild(g);
        }});

        return svg;
      }}

      function renderSidebar() {{
        runListEl.textContent = "";
        reports.forEach((rep, idx) => {{
          const btn = el("button", {{
            class: "run-item",
            type: "button",
            "aria-current": idx === state.runIndex ? "true" : "false",
          }});
          const top = el("div", {{ class: "run-item-top" }});
          top.appendChild(el("span", {{ class: "status-dot " + statusKindForReport(rep) }}));
          top.appendChild(el("span", null, rep.asset || "unknown"));
          btn.appendChild(top);
          btn.appendChild(el("div", {{ class: "run-item-meta mono" }},
            (rep.split || "-") + " · " + (rep.cli || rep.engine || "-") + (rep.model ? " · " + rep.model : "")));
          btn.addEventListener("click", () => {{
            state.runIndex = idx;
            state.compareCase = "";
            state.compareCand = "";
            state.diffCand = "";
            render();
          }});
          runListEl.appendChild(btn);
        }});
      }}

      function renderOverview(rep, summaries, details, caseIds, candIds, detailMap) {{
        const wrap = document.createDocumentFragment();
        const byId = Object.fromEntries(summaries.map(s => [s.id, s]));
        const champChars = byId.champion ? Number(byId.champion.prompt_chars || 0) : 0;
        const pricing = rep.pricing || {{ input_per_1m: 3, output_per_1m: 15 }};

        // Full-width Scorecard Panel (so all 7 columns stay readable at a glance)
        const scPanel = el("section", {{ class: "panel" }});
        const scHead = el("div", {{ class: "panel-header" }});
        scHead.appendChild(el("h2", {{ class: "panel-title" }}, "후보별 점수 · 비용 비교표"));
        scHead.appendChild(el("span", {{ class: "panel-hint mono" }},
          "모델: " + (rep.model || "-") + " · 추정 단가: 입력 $" + pricing.input_per_1m + "/1M · 출력 $" + pricing.output_per_1m + "/1M"));
        scPanel.appendChild(scHead);

        const scWrap = el("div", {{ class: "table-wrap" }});
        const table = el("table");
        const thead = el("thead");
        const hr = el("tr");
        ["Candidate", "Rule Chars", "Est. Tokens", "Cost / 1K", "Avg Score", "Pass", "Latency"].forEach((h, i) => {{
          hr.appendChild(el("th", {{ scope: "col", class: i >= 1 ? "num" : "" }}, h));
        }});
        thead.appendChild(hr);
        table.appendChild(thead);

        const tbody = el("tbody");
        summaries.forEach(s => {{
          const tr = el("tr");
          const th = el("th", {{ scope: "row" }});
          const dot = el("span", {{ class: "status-dot", style: "display:inline-block;margin-right:8px;background:" + colorFor(s.id) }});
          th.appendChild(dot);
          th.appendChild(document.createTextNode(s.id));
          tr.appendChild(th);

          let sizeTxt = "-";
          if (s.prompt_chars !== undefined) {{
            sizeTxt = Number(s.prompt_chars).toLocaleString();
            if (s.id !== "champion" && champChars > 0) {{
              const pct = Math.round(((s.prompt_chars - champChars) / champChars) * 100);
              sizeTxt += " (" + (pct > 0 ? "+" : "") + pct + "%)";
            }}
          }}
          tr.appendChild(el("td", {{ class: "num mono" }}, sizeTxt));

          const tokTxt = s.est_input_tokens !== undefined
            ? Number(s.est_input_tokens).toLocaleString() + " / " + Number(s.est_output_tokens || 0).toLocaleString()
            : "-";
          tr.appendChild(el("td", {{ class: "num mono" }}, tokTxt));

          const costTxt = s.est_cost_per_1k !== undefined
            ? "$" + Number(s.est_cost_per_1k).toFixed(2)
            : "-";
          tr.appendChild(el("td", {{ class: "num mono" }}, costTxt));

          const scoreTd = el("td", {{ class: "num" }});
          const si = el("div", {{ class: "score-inline" }});
          const track = el("div", {{ class: "mini-track" }});
          const fill = el("div", {{ class: "mini-fill" }});
          fill.style.width = Math.max(0, Math.min(100, Number(s.avg_score || 0))) + "%";
          fill.style.background = colorFor(s.id);
          track.appendChild(fill);
          si.appendChild(track);
          si.appendChild(el("span", {{ class: "mono" }}, Number(s.avg_score || 0).toFixed(1)));
          scoreTd.appendChild(si);
          tr.appendChild(scoreTd);

          tr.appendChild(el("td", {{ class: "num mono" }}, (s.passed || 0) + "/" + (s.total || 0)));
          tr.appendChild(el("td", {{ class: "num mono" }}, Number(s.avg_latency || 0).toFixed(1) + "s"));
          tbody.appendChild(tr);
        }});
        table.appendChild(tbody);
        scWrap.appendChild(table);
        scPanel.appendChild(scWrap);
        wrap.appendChild(scPanel);

        // Full-width Pareto Panel
        const pPanel = el("section", {{ class: "panel" }});
        const pHead = el("div", {{ class: "panel-header" }});
        pHead.appendChild(el("h2", {{ class: "panel-title" }}, "파레토 효율"));
        pHead.appendChild(el("span", {{ class: "panel-hint" }}, "Rule Chars vs Avg Score"));
        pPanel.appendChild(pHead);
        const pBody = el("div", {{ class: "panel-body" }});
        pBody.appendChild(buildParetoSvg(summaries));
        pPanel.appendChild(pBody);
        wrap.appendChild(pPanel);

        // Case x Candidate Matrix
        if (caseIds.length > 0) {{
          const mPanel = el("section", {{ class: "panel" }});
          const mHead = el("div", {{ class: "panel-header" }});
          mHead.appendChild(el("h2", {{ class: "panel-title" }}, "케이스 × 후보 매트릭스"));
          mHead.appendChild(el("span", {{ class: "panel-hint" }}, "셀 클릭 → Champion과 나란히 비교"));
          mPanel.appendChild(mHead);

          const mWrap = el("div", {{ class: "table-wrap" }});
          const mt = el("table");
          const mthead = el("thead");
          const mhr = el("tr");
          mhr.appendChild(el("th", {{ scope: "col" }}, "Case"));
          candIds.forEach(cid => mhr.appendChild(el("th", {{ scope: "col", class: "num" }}, cid)));
          mthead.appendChild(mhr);
          mt.appendChild(mthead);

          const mtbody = el("tbody");
          caseIds.forEach(cid => {{
            const tr = el("tr");
            tr.appendChild(el("th", {{ scope: "row", class: "mono" }}, cid));
            candIds.forEach(cand => {{
              const d = detailMap[cid + "::" + cand];
              const td = el("td", {{ class: "num" }});
              if (!d) {{
                td.textContent = "-";
              }} else {{
                const btn = el("button", {{ class: "cell-btn", type: "button" }});
                btn.appendChild(el("span", {{ class: "badge " + scoreTone(d.score, d.pass) }},
                  d.score + (d.pass ? " PASS" : " FAIL")));
                btn.addEventListener("click", () => {{
                  state.compareCase = cid;
                  if (cand !== "champion") state.compareCand = cand;
                  state.tab = "compare";
                  render();
                }});
                td.appendChild(btn);
              }}
              tr.appendChild(td);
            }});
            mtbody.appendChild(tr);
          }});
          mt.appendChild(mtbody);
          mWrap.appendChild(mt);
          mPanel.appendChild(mWrap);
          wrap.appendChild(mPanel);
        }}

        return wrap;
      }}

      function renderCompare(caseIds, candIds, detailMap) {{
        const wrap = document.createDocumentFragment();
        const nonChamp = candIds.filter(c => c !== "champion");
        if (caseIds.length === 0 || nonChamp.length === 0) {{
          wrap.appendChild(el("div", {{ class: "panel empty-state" }}, "비교할 케이스나 후보 데이터가 부족합니다."));
          return wrap;
        }}
        if (!caseIds.includes(state.compareCase)) state.compareCase = caseIds[0];
        if (!nonChamp.includes(state.compareCand)) state.compareCand = nonChamp[0];

        const toolbar = el("div", {{ class: "compare-toolbar" }});
        const caseGroup = el("div", {{ class: "pill-group" }});
        caseIds.forEach(cid => {{
          const champD = detailMap[cid + "::champion"];
          const candD = detailMap[cid + "::" + state.compareCand];
          const btn = el("button", {{
            class: "pill-btn mono",
            type: "button",
            "aria-pressed": cid === state.compareCase ? "true" : "false",
          }});
          btn.appendChild(document.createTextNode(cid));
          if (champD && candD) {{
            const diff = candD.score - champD.score;
            const dTone = diff > 0 ? "good" : (diff < 0 ? "bad" : "muted");
            btn.appendChild(el("span", {{ class: "badge " + dTone }}, (diff > 0 ? "+" : "") + diff));
          }}
          btn.addEventListener("click", () => {{
            state.compareCase = cid;
            render();
          }});
          caseGroup.appendChild(btn);
        }});
        toolbar.appendChild(caseGroup);

        const candGroup = el("div", {{ class: "pill-group" }});
        candGroup.appendChild(el("span", {{ class: "panel-hint" }}, "비교 대상:"));
        nonChamp.forEach(c => {{
          const btn = el("button", {{
            class: "pill-btn",
            type: "button",
            "aria-pressed": c === state.compareCand ? "true" : "false",
          }}, c);
          btn.addEventListener("click", () => {{
            state.compareCand = c;
            render();
          }});
          candGroup.appendChild(btn);
        }});
        toolbar.appendChild(candGroup);
        wrap.appendChild(toolbar);

        const champD = detailMap[state.compareCase + "::champion"];
        const candD = detailMap[state.compareCase + "::" + state.compareCand];
        const ctxSrc = champD || candD;

        if (ctxSrc && (ctxSrc.input || ctxSrc.expected)) {{
          const io = el("div", {{ class: "io-context" }});
          const inCard = el("div", {{ class: "io-card" }});
          inCard.appendChild(el("div", {{ class: "io-label" }}, "입력 (Input)"));
          inCard.appendChild(el("p", {{ class: "io-text" }}, ctxSrc.input || "-"));
          io.appendChild(inCard);

          const expCard = el("div", {{ class: "io-card" }});
          expCard.appendChild(el("div", {{ class: "io-label" }}, "기대 기준 (Expected)"));
          expCard.appendChild(el("p", {{ class: "io-text" }}, ctxSrc.expected || "-"));
          io.appendChild(expCard);
          wrap.appendChild(io);
        }}

        const sbs = el("div", {{ class: "sbs-grid" }});

        function buildSideCard(label, d, compareBase) {{
          const delta = (d && compareBase) ? (d.score - compareBase.score) : 0;
          const card = el("section", {{ class: "sbs-card" + (delta > 0 ? " highlight" : "") }});
          const head = el("div", {{ class: "sbs-head" }});
          const nameWrap = el("div", {{ class: "sbs-name" }});
          nameWrap.appendChild(el("span", {{ class: "status-dot", style: "background:" + colorFor(label) }}));
          nameWrap.appendChild(document.createTextNode(label));
          if (d) {{
            nameWrap.appendChild(el("span", {{ class: "badge " + scoreTone(d.score, d.pass) }},
              d.score + (d.pass ? " PASS" : " FAIL")));
            if (compareBase && delta !== 0) {{
              nameWrap.appendChild(el("span", {{ class: "badge " + (delta > 0 ? "good" : "bad") }},
                (delta > 0 ? "+" : "") + delta + " vs champion"));
            }}
          }}
          head.appendChild(nameWrap);
          if (d) {{
            head.appendChild(el("span", {{ class: "sbs-meta mono" }},
              Number(d.latency || 0).toFixed(1) + "s · " + Number(d.chars || 0).toLocaleString() + " chars"));
          }}
          card.appendChild(head);
          if (d) {{
            card.appendChild(el("div", {{ class: "sbs-judge" }}, "채점 사유: " + (d.reason || "-")));
            card.appendChild(el("pre", {{ class: "sbs-output" }}, d.output || ""));
          }} else {{
            card.appendChild(el("div", {{ class: "empty-state" }}, "결과 없음"));
          }}
          return card;
        }}

        sbs.appendChild(buildSideCard("champion", champD, null));
        sbs.appendChild(buildSideCard(state.compareCand, candD, champD));
        wrap.appendChild(sbs);
        return wrap;
      }}

      function renderDiff(rep) {{
        const wrap = document.createDocumentFragment();
        const diffs = rep.diffs || {{}};
        const entries = Object.entries(diffs).filter(([, lines]) => Array.isArray(lines) && lines.length > 0);
        if (entries.length === 0) {{
          wrap.appendChild(el("div", {{ class: "panel empty-state" }}, "이 실행에는 비교할 Challenger 규칙 파일 Diff가 없습니다."));
          return wrap;
        }}
        if (!entries.some(([k]) => k === state.diffCand)) state.diffCand = entries[0][0];

        const toolbar = el("div", {{ class: "compare-toolbar" }});
        const grp = el("div", {{ class: "pill-group" }});
        entries.forEach(([cid]) => {{
          const btn = el("button", {{
            class: "pill-btn",
            type: "button",
            "aria-pressed": cid === state.diffCand ? "true" : "false",
          }}, "champion → " + cid);
          btn.addEventListener("click", () => {{
            state.diffCand = cid;
            render();
          }});
          grp.appendChild(btn);
        }});
        toolbar.appendChild(grp);
        wrap.appendChild(toolbar);

        const activeLines = diffs[state.diffCand] || [];
        let adds = 0, dels = 0;
        activeLines.forEach(l => {{
          if (l.startsWith("+") && !l.startsWith("+++")) adds++;
          else if (l.startsWith("-") && !l.startsWith("---")) dels++;
        }});

        const panel = el("section", {{ class: "panel" }});
        const head = el("div", {{ class: "panel-header" }});
        head.appendChild(el("h2", {{ class: "panel-title" }}, "champion → " + state.diffCand));
        const stats = el("div", {{ class: "diff-stats mono" }});
        stats.appendChild(el("span", {{ class: "diff-add-stat" }}, "+" + adds));
        stats.appendChild(el("span", {{ class: "diff-del-stat" }}, "-" + dels));
        head.appendChild(stats);
        panel.appendChild(head);

        const box = el("div", {{ class: "diff-box" }});
        activeLines.forEach(line => {{
          let cls = "diff-line";
          if (line.startsWith("+") && !line.startsWith("+++")) cls += " add";
          else if (line.startsWith("-") && !line.startsWith("---")) cls += " del";
          else if (line.startsWith("@@")) cls += " hunk";
          box.appendChild(el("div", {{ class: cls }}, line));
        }});
        panel.appendChild(box);
        wrap.appendChild(panel);
        return wrap;
      }}

      function render() {{
        renderSidebar();
        workspaceEl.textContent = "";

        const rep = reports[state.runIndex];
        if (!rep) {{
          workspaceEl.appendChild(el("div", {{ class: "panel empty-state" }}, "표시할 Arena 결과가 없습니다."));
          return;
        }}

        const summaries = rep.summaries || [];
        const details = rep.details || [];
        const byId = Object.fromEntries(summaries.map(s => [s.id, s]));
        const champ = byId.champion;
        const bare = byId.bare;
        const decision = buildDecisionSummary(rep);

        if (!state.compareCand) state.compareCand = decision.focusCand;

        // Decision Header
        const header = el("header", {{ class: "decision-header" }});
        const hLeft = el("div", {{ class: "decision-left" }});
        const eyebrow = el("div", {{ class: "eyebrow" }});
        eyebrow.appendChild(el("span", {{ class: "badge " + decision.tone }}, decision.badge));
        eyebrow.appendChild(el("span", {{ class: "mono" }}, (rep.asset || "-") + " · " + (rep.split || "-") + " · " + (rep.cli || rep.engine || "-")));
        if (rep.model) {{
          eyebrow.appendChild(el("span", {{ class: "badge muted mono" }}, "model: " + rep.model));
        }}
        hLeft.appendChild(eyebrow);
        hLeft.appendChild(el("h1", {{ class: "decision-title" }}, decision.headline));
        hLeft.appendChild(el("p", {{ class: "decision-sub" }}, decision.sub));
        header.appendChild(hLeft);

        const ctaGroup = el("div", {{ class: "cta-group" }});
        const ctaBtn = el("button", {{ class: "btn-primary", type: "button" }}, decision.ctaLabel);
        ctaBtn.addEventListener("click", () => copyWithFeedback(ctaBtn, decision.ctaCmd, decision.ctaLabel));
        ctaGroup.appendChild(ctaBtn);
        ctaGroup.appendChild(el("div", {{ class: "cta-cmd mono", title: decision.ctaCmd }}, decision.ctaCmd));
        header.appendChild(ctaGroup);
        workspaceEl.appendChild(header);

        // 3-KPI Strip
        const challengers = summaries.filter(s => s.id.startsWith("challenger_"));
        const bestCand = challengers.length > 0
          ? [...challengers].sort((a, b) => (b.avg_score - a.avg_score) || ((a.prompt_chars || 0) - (b.prompt_chars || 0)))[0]
          : champ;

        const kpi = el("section", {{ class: "kpi-grid" }});

        // KPI 1: Quality
        const k1 = el("div", {{ class: "kpi-card" }});
        k1.appendChild(el("div", {{ class: "kpi-label" }}, bestCand && bestCand.id !== "champion" ? "품질 (" + bestCand.id + " vs champion)" : "Champion 평균 점수"));
        const k1v = el("div", {{ class: "kpi-value" }});
        k1v.appendChild(el("span", null, bestCand ? Number(bestCand.avg_score).toFixed(1) : "-"));
        if (bestCand && champ && bestCand.id !== "champion") {{
          const sd = Number(bestCand.avg_score) - Number(champ.avg_score);
          k1v.appendChild(el("span", {{ class: "kpi-delta " + (sd > 0 ? "good" : (sd < 0 ? "bad" : "muted")) }}, fmtDelta(sd, "점", 1)));
        }}
        k1.appendChild(k1v);
        k1.appendChild(el("div", {{ class: "kpi-desc mono" }}, bestCand ? "통과 " + (bestCand.passed || 0) + "/" + (bestCand.total || 0) + " (" + Number(bestCand.pass_rate || 0).toFixed(0) + "%)" : "-"));
        kpi.appendChild(k1);

        // KPI 2: Rule Compression
        const k2 = el("div", {{ class: "kpi-card" }});
        k2.appendChild(el("div", {{ class: "kpi-label" }}, "규칙 파일 크기"));
        const k2v = el("div", {{ class: "kpi-value" }});
        if (bestCand && champ && champ.prompt_chars > 0 && bestCand.id !== "champion") {{
          const pct = Math.round(((bestCand.prompt_chars - champ.prompt_chars) / champ.prompt_chars) * 100);
          k2v.appendChild(el("span", null, Number(bestCand.prompt_chars).toLocaleString()));
          k2v.appendChild(el("span", {{ class: "kpi-delta " + (pct < 0 ? "good" : "muted") }}, (pct > 0 ? "+" : "") + pct + "%"));
          k2.appendChild(k2v);
          k2.appendChild(el("div", {{ class: "kpi-desc mono" }}, "Champion " + Number(champ.prompt_chars).toLocaleString() + " chars 대비"));
        }} else {{
          k2v.appendChild(el("span", null, champ ? Number(champ.prompt_chars || 0).toLocaleString() : "-"));
          k2.appendChild(k2v);
          k2.appendChild(el("div", {{ class: "kpi-desc" }}, "현재 Champion 규칙 문자 수"));
        }}
        kpi.appendChild(k2);

        // KPI 3: Estimated Cost / 1K runs
        const kCost = el("div", {{ class: "kpi-card" }});
        kCost.appendChild(el("div", {{ class: "kpi-label" }}, "추정 비용 (1,000회)"));
        const kCostV = el("div", {{ class: "kpi-value" }});
        if (bestCand && bestCand.est_cost_per_1k !== undefined) {{
          kCostV.appendChild(el("span", null, "$" + Number(bestCand.est_cost_per_1k).toFixed(2)));
          if (champ && bestCand.id !== "champion" && champ.est_cost_per_1k > 0) {{
            const cpct = Math.round(((bestCand.est_cost_per_1k - champ.est_cost_per_1k) / champ.est_cost_per_1k) * 100);
            kCostV.appendChild(el("span", {{ class: "kpi-delta " + (cpct < 0 ? "good" : "muted") }}, (cpct > 0 ? "+" : "") + cpct + "%"));
            kCost.appendChild(kCostV);
            kCost.appendChild(el("div", {{ class: "kpi-desc mono" }}, "Champion $" + Number(champ.est_cost_per_1k).toFixed(2) + " 대비"));
          }} else {{
            kCost.appendChild(kCostV);
            kCost.appendChild(el("div", {{ class: "kpi-desc mono" }}, "Bare $" + Number(bare ? bare.est_cost_per_1k || 0 : 0).toFixed(2) + " / 1K회"));
          }}
        }} else {{
          kCostV.appendChild(el("span", null, "-"));
          kCost.appendChild(kCostV);
        }}
        kpi.appendChild(kCost);

        // KPI 4: Sleep-Test Lift
        const k3 = el("div", {{ class: "kpi-card" }});
        k3.appendChild(el("div", {{ class: "kpi-label" }}, "대수면 방어력 (Skill Lift)"));
        const k3v = el("div", {{ class: "kpi-value" }});
        if (champ && bare) {{
          const lift = Number(champ.avg_score) - Number(bare.avg_score);
          k3v.appendChild(el("span", null, fmtDelta(lift, "점", 1)));
          k3v.appendChild(el("span", {{ class: "kpi-delta " + (lift > 5 ? "good" : "warn") }}, lift > 5 ? "유효" : "경고"));
          k3.appendChild(k3v);
          k3.appendChild(el("div", {{ class: "kpi-desc mono" }}, "Champion " + Number(champ.avg_score).toFixed(1) + " vs Bare " + Number(bare.avg_score).toFixed(1)));
        }} else {{
          k3v.appendChild(el("span", null, "-"));
          k3.appendChild(k3v);
        }}
        kpi.appendChild(k3);
        workspaceEl.appendChild(kpi);

        // Derive case & candidate lists
        const caseIds = [];
        details.forEach(d => {{
          if (!caseIds.includes(d.case_id)) caseIds.push(d.case_id);
        }});
        const candIds = summaries.map(s => s.id);
        const detailMap = {{}};
        details.forEach(d => {{ detailMap[d.case_id + "::" + d.candidate] = d; }});
        const diffCount = Object.keys(rep.diffs || {{}}).filter(k => (rep.diffs[k] || []).length > 0).length;

        // Tab Bar
        const tabBar = el("div", {{ class: "tab-bar", role: "tablist" }});
        [
          ["overview", "요약", summaries.length],
          ["compare", "케이스 비교", caseIds.length],
          ["diff", "규칙 Diff", diffCount],
        ].forEach(([id, label, count]) => {{
          const btn = el("button", {{
            class: "tab-btn",
            type: "button",
            role: "tab",
            "aria-selected": state.tab === id ? "true" : "false",
          }});
          btn.appendChild(document.createTextNode(label));
          btn.appendChild(el("span", {{ class: "tab-count" }}, String(count)));
          btn.addEventListener("click", () => {{
            state.tab = id;
            render();
          }});
          tabBar.appendChild(btn);
        }});
        workspaceEl.appendChild(tabBar);

        if (state.tab === "overview") {{
          workspaceEl.appendChild(renderOverview(rep, summaries, details, caseIds, candIds, detailMap));
        }} else if (state.tab === "compare") {{
          workspaceEl.appendChild(renderCompare(caseIds, candIds, detailMap));
        }} else {{
          workspaceEl.appendChild(renderDiff(rep));
        }}
      }}

      render();
    }})();
  </script>
</body>
</html>
"""
