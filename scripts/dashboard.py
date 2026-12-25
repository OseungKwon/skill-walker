"""Zero-dependency single-file HTML dashboard generator for skill-walker."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _safe_json_for_script(payload: dict[str, Any]) -> str:
    """Serialize JSON safely for embedding inside a <script type='application/json'> tag."""
    return json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")


def build_dashboard_html(reports: list[dict[str, Any]], home_dir: Path) -> str:
    """Render a self-contained interactive HTML dashboard from Arena result dicts."""
    data_json = _safe_json_for_script(
        {
            "home": str(home_dir),
            "reports": reports,
        }
    )

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>skill-walker Dashboard</title>
  <style>
    :root {{
      --bg-light: #f6f7f9;
      --surface-light: #ffffff;
      --surface-muted-light: #f0f2f5;
      --border-light: #dce1e8;
      --text-light: #161b22;
      --text-muted-light: #57606a;
      --accent-light: #2563eb;
      --good-bg-light: #e6f6ec;
      --good-text-light: #116329;
      --good-border-light: #9ad7ae;
      --warn-bg-light: #fff4df;
      --warn-text-light: #9a6700;
      --warn-border-light: #e6c675;
      --bad-bg-light: #ffeae8;
      --bad-text-light: #b42318;
      --bad-border-light: #f3b1ab;
      --diff-add-bg-light: #e6ffec;
      --diff-del-bg-light: #ffebe9;
      --diff-hunk-bg-light: #eef2ff;
      --diff-hunk-text-light: #3730a3;
      --scroll-track-light: #eaecef;
      --scroll-thumb-light: #8c959f;

      --bg-dark: #0d1117;
      --surface-dark: #161b22;
      --surface-muted-dark: #1f2630;
      --border-dark: #30363d;
      --text-dark: #e6edf3;
      --text-muted-dark: #8b949e;
      --accent-dark: #60a5fa;
      --good-bg-dark: #0f2e1d;
      --good-text-dark: #56d364;
      --good-border-dark: #238636;
      --warn-bg-dark: #302409;
      --warn-text-dark: #e3b341;
      --warn-border-dark: #9e6a03;
      --bad-bg-dark: #361414;
      --bad-text-dark: #f85149;
      --bad-border-dark: #da3633;
      --diff-add-bg-dark: #122d1b;
      --diff-del-bg-dark: #34171a;
      --diff-hunk-bg-dark: #1b2238;
      --diff-hunk-text-dark: #93c5fd;
      --scroll-track-dark: #161b22;
      --scroll-thumb-dark: #6e7681;

      --bg: var(--bg-light);
      --surface: var(--surface-light);
      --surface-muted: var(--surface-muted-light);
      --border: var(--border-light);
      --text: var(--text-light);
      --text-muted: var(--text-muted-light);
      --accent: var(--accent-light);
      --good-bg: var(--good-bg-light);
      --good-text: var(--good-text-light);
      --good-border: var(--good-border-light);
      --warn-bg: var(--warn-bg-light);
      --warn-text: var(--warn-text-light);
      --warn-border: var(--warn-border-light);
      --bad-bg: var(--bad-bg-light);
      --bad-text: var(--bad-text-light);
      --bad-border: var(--bad-border-light);
      --diff-add-bg: var(--diff-add-bg-light);
      --diff-del-bg: var(--diff-del-bg-light);
      --diff-hunk-bg: var(--diff-hunk-bg-light);
      --diff-hunk-text: var(--diff-hunk-text-light);
      --scroll-track: var(--scroll-track-light);
      --scroll-thumb: var(--scroll-thumb-light);

      color-scheme: light dark;
      scrollbar-color: var(--scroll-thumb) var(--scroll-track);
    }}

    @media (prefers-color-scheme: dark) {{
      :root {{
        --bg: var(--bg-dark);
        --surface: var(--surface-dark);
        --surface-muted: var(--surface-muted-dark);
        --border: var(--border-dark);
        --text: var(--text-dark);
        --text-muted: var(--text-muted-dark);
        --accent: var(--accent-dark);
        --good-bg: var(--good-bg-dark);
        --good-text: var(--good-text-dark);
        --good-border: var(--good-border-dark);
        --warn-bg: var(--warn-bg-dark);
        --warn-text: var(--warn-text-dark);
        --warn-border: var(--warn-border-dark);
        --bad-bg: var(--bad-bg-dark);
        --bad-text: var(--bad-text-dark);
        --bad-border: var(--bad-border-dark);
        --diff-add-bg: var(--diff-add-bg-dark);
        --diff-del-bg: var(--diff-del-bg-dark);
        --diff-hunk-bg: var(--diff-hunk-bg-dark);
        --diff-hunk-text: var(--diff-hunk-text-dark);
        --scroll-track: var(--scroll-track-dark);
        --scroll-thumb: var(--scroll-thumb-dark);
      }}
    }}

    @supports (color: light-dark(white, black)) {{
      :root {{
        --bg: light-dark(var(--bg-light), var(--bg-dark));
        --surface: light-dark(var(--surface-light), var(--surface-dark));
        --surface-muted: light-dark(var(--surface-muted-light), var(--surface-muted-dark));
        --border: light-dark(var(--border-light), var(--border-dark));
        --text: light-dark(var(--text-light), var(--text-dark));
        --text-muted: light-dark(var(--text-muted-light), var(--text-muted-dark));
        --accent: light-dark(var(--accent-light), var(--accent-dark));
        --good-bg: light-dark(var(--good-bg-light), var(--good-bg-dark));
        --good-text: light-dark(var(--good-text-light), var(--good-text-dark));
        --good-border: light-dark(var(--good-border-light), var(--good-border-dark));
        --warn-bg: light-dark(var(--warn-bg-light), var(--warn-bg-dark));
        --warn-text: light-dark(var(--warn-text-light), var(--warn-text-dark));
        --warn-border: light-dark(var(--warn-border-light), var(--warn-border-dark));
        --bad-bg: light-dark(var(--bad-bg-light), var(--bad-bg-dark));
        --bad-text: light-dark(var(--bad-text-light), var(--bad-text-dark));
        --bad-border: light-dark(var(--bad-border-light), var(--bad-border-dark));
        --diff-add-bg: light-dark(var(--diff-add-bg-light), var(--diff-add-bg-dark));
        --diff-del-bg: light-dark(var(--diff-del-bg-light), var(--diff-del-bg-dark));
        --diff-hunk-bg: light-dark(var(--diff-hunk-bg-light), var(--diff-hunk-bg-dark));
        --diff-hunk-text: light-dark(var(--diff-hunk-text-light), var(--diff-hunk-text-dark));
        --scroll-track: light-dark(var(--scroll-track-light), var(--scroll-track-dark));
        --scroll-thumb: light-dark(var(--scroll-thumb-light), var(--scroll-thumb-dark));
      }}
    }}

    @supports not (scrollbar-color: auto) {{
      .table-wrapper::-webkit-scrollbar,
      pre::-webkit-scrollbar {{
        width: 10px;
        height: 10px;
      }}
      .table-wrapper::-webkit-scrollbar-thumb,
      pre::-webkit-scrollbar-thumb {{
        background: var(--scroll-thumb);
      }}
      .table-wrapper::-webkit-scrollbar-track,
      pre::-webkit-scrollbar-track {{
        background: var(--scroll-track);
      }}
    }}

    * {{
      box-sizing: border-box;
    }}

    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Apple SD Gothic Neo", "Noto Sans KR", sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }}

    .container {{
      max-inline-size: 1180px;
      margin-inline: auto;
      padding: 24px 20px 64px;
    }}

    header {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-end;
      gap: 12px;
      padding-block-end: 16px;
      border-block-end: 1px solid var(--border);
      margin-block-end: 20px;
    }}

    h1 {{
      margin: 0;
      font-size: 1.65rem;
      letter-spacing: -0.02em;
    }}

    .subtitle {{
      margin: 4px 0 0;
      color: var(--text-muted);
      font-size: 0.95rem;
    }}

    .home-path {{
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.8rem;
      color: var(--text-muted);
      background: var(--surface-muted);
      border: 1px solid var(--border);
      padding: 4px 10px;
      border-radius: 6px;
    }}

    .run-tabs {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-block-end: 20px;
    }}

    .run-tab {{
      appearance: none;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      padding: 8px 14px;
      border-radius: 8px;
      font: inherit;
      font-size: 0.88rem;
      cursor: pointer;
      display: inline-flex;
      flex-direction: column;
      align-items: flex-start;
      gap: 2px;
    }}

    .run-tab:hover {{
      border-color: var(--accent);
    }}

    .run-tab[aria-pressed="true"] {{
      border-color: var(--accent);
      background: var(--surface-muted);
      box-shadow: inset 0 0 0 1px var(--accent);
    }}

    .run-tab-meta {{
      font-size: 0.75rem;
      color: var(--text-muted);
    }}

    .banner-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: 12px;
      margin-block-end: 20px;
    }}

    .banner {{
      padding: 14px 16px;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: var(--surface);
    }}

    .banner.good {{
      background: var(--good-bg);
      color: var(--good-text);
      border-color: var(--good-border);
    }}

    .banner.warn {{
      background: var(--warn-bg);
      color: var(--warn-text);
      border-color: var(--warn-border);
    }}

    .banner-label {{
      font-size: 0.75rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      opacity: 0.85;
    }}

    .banner-value {{
      margin-top: 4px;
      font-size: 0.96rem;
      font-weight: 600;
    }}

    .promote-bar {{
      margin-block-end: 20px;
      padding: 12px 16px;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: var(--surface);
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
    }}

    .promote-cmd {{
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.85rem;
      background: var(--surface-muted);
      padding: 6px 10px;
      border-radius: 6px;
      overflow-x: auto;
    }}

    .copy-btn {{
      appearance: none;
      border: 1px solid var(--border);
      background: var(--accent);
      color: #ffffff;
      font: inherit;
      font-size: 0.85rem;
      font-weight: 600;
      padding: 6px 12px;
      border-radius: 6px;
      cursor: pointer;
    }}

    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px 20px;
      margin-block-end: 20px;
    }}

    .card h2 {{
      margin: 0 0 12px;
      font-size: 1.08rem;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }}

    .card-note {{
      font-size: 0.82rem;
      font-weight: 400;
      color: var(--text-muted);
    }}

    .pareto-wrap {{
      inline-size: 100%;
      overflow-x: auto;
    }}

    .pareto-svg {{
      inline-size: 100%;
      max-inline-size: 860px;
      block-size: auto;
      display: block;
      margin-inline: auto;
    }}

    .legend {{
      display: flex;
      flex-wrap: wrap;
      gap: 14px;
      margin-top: 10px;
      font-size: 0.82rem;
      color: var(--text-muted);
      justify-content: center;
    }}

    .legend-dot {{
      display: inline-block;
      inline-size: 10px;
      block-size: 10px;
      border-radius: 50%;
      margin-inline-end: 6px;
      vertical-align: middle;
    }}

    .table-wrapper {{
      overflow: auto;
      max-inline-size: 100%;
      max-block-size: min(560px, 80vh);
      container-type: inline-size;
      border: 1px solid var(--border);
      border-radius: 8px;
    }}

    table {{
      inline-size: 100%;
      border-collapse: separate;
      border-spacing: 0;
      font-size: 0.9rem;
    }}

    caption {{
      position: absolute;
      inline-size: 1px;
      block-size: 1px;
      overflow: hidden;
      clip-path: inset(50%);
    }}

    thead {{
      position: sticky;
      inset-block-start: 0;
      z-index: 2;
      background: var(--surface-muted);
    }}

    th, td {{
      padding: 10px 12px;
      text-align: left;
      border-block-end: 1px solid var(--border);
      white-space: nowrap;
    }}

    tbody th {{
      position: sticky;
      inset-inline-start: 0;
      z-index: 1;
      background: var(--surface);
      font-weight: 600;
    }}

    tbody tr:last-child th,
    tbody tr:last-child td {{
      border-block-end: none;
    }}

    .num {{
      text-align: right;
      font-variant-numeric: tabular-nums;
    }}

    .score-bar-wrap {{
      display: flex;
      align-items: center;
      gap: 8px;
      justify-content: flex-end;
    }}

    .score-bar {{
      inline-size: 72px;
      block-size: 8px;
      border-radius: 999px;
      background: var(--surface-muted);
      overflow: hidden;
    }}

    .score-bar-fill {{
      block-size: 100%;
      border-radius: 999px;
      background: var(--accent);
    }}

    .badge {{
      display: inline-flex;
      align-items: center;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 0.78rem;
      font-weight: 600;
      border: 1px solid transparent;
    }}

    .badge.pass {{
      background: var(--good-bg);
      color: var(--good-text);
      border-color: var(--good-border);
    }}

    .badge.warn {{
      background: var(--warn-bg);
      color: var(--warn-text);
      border-color: var(--warn-border);
    }}

    .badge.fail {{
      background: var(--bad-bg);
      color: var(--bad-text);
      border-color: var(--bad-border);
    }}

    .matrix-btn {{
      appearance: none;
      border: none;
      background: transparent;
      padding: 0;
      font: inherit;
      cursor: pointer;
    }}

    .matrix-btn:hover .badge {{
      box-shadow: 0 0 0 2px var(--accent);
    }}

    .accordion {{
      display: flex;
      flex-direction: column;
      gap: 8px;
    }}

    details {{
      border: 1px solid var(--border);
      border-radius: 8px;
      background: var(--surface);
      overflow: clip;
    }}

    summary {{
      list-style: none;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
      padding: 10px 14px;
      cursor: pointer;
      background: var(--surface-muted);
      font-weight: 600;
      font-size: 0.9rem;
    }}

    summary::-webkit-details-marker {{
      display: none;
    }}

    summary::before {{
      content: "▸";
      display: inline-block;
      color: var(--text-muted);
    }}

    details[open] > summary::before {{
      transform: rotate(90deg);
    }}

    @media (prefers-reduced-motion: no-preference) {{
      summary::before {{
        transition: transform 0.2s ease;
      }}
      details::details-content {{
        interpolate-size: allow-keywords;
        overflow: clip;
        contain: layout;
        transition: block-size 0.24s ease, content-visibility 0.24s ease allow-discrete;
      }}
    }}

    details:not([open])::details-content {{
      block-size: 0;
    }}

    .detail-body {{
      padding: 12px 14px;
      border-block-start: 1px solid var(--border);
    }}

    .detail-meta {{
      font-size: 0.84rem;
      color: var(--text-muted);
      margin: 0 0 8px;
    }}

    .detail-reason {{
      margin: 10px 0 0;
      font-size: 0.9rem;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }}

    .io-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
      gap: 10px;
      margin-block-end: 10px;
    }}

    .io-block {{
      display: flex;
      flex-direction: column;
      gap: 4px;
    }}

    .io-label {{
      font-size: 0.78rem;
      font-weight: 700;
      color: var(--text-muted);
      letter-spacing: 0.02em;
    }}

    .io-text {{
      margin: 0;
      padding: 10px 12px;
      border-radius: 6px;
      background: var(--surface-muted);
      border: 1px solid var(--border);
      font-size: 0.85rem;
      line-height: 1.5;
      white-space: pre-wrap;
      word-break: break-word;
    }}

    pre {{
      margin: 0;
      padding: 12px;
      border-radius: 6px;
      background: var(--surface-muted);
      border: 1px solid var(--border);
      overflow-x: auto;
      white-space: pre-wrap;
      word-break: break-word;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.83rem;
      line-height: 1.5;
    }}

    .diff-box {{
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.8rem;
      line-height: 1.45;
      overflow-x: auto;
      border: 1px solid var(--border);
      border-radius: 6px;
    }}

    .diff-line {{
      padding: 1px 10px;
      white-space: pre-wrap;
      word-break: break-word;
    }}

    .diff-add {{
      background: var(--diff-add-bg);
    }}

    .diff-del {{
      background: var(--diff-del-bg);
    }}

    .diff-hunk {{
      background: var(--diff-hunk-bg);
      color: var(--diff-hunk-text);
      font-weight: 600;
    }}

    .empty {{
      color: var(--text-muted);
      font-size: 0.9rem;
      margin: 0;
    }}

    @container (width < 600px) {{
      table, thead, tbody, tr, th, td {{
        display: block;
      }}
      thead {{
        display: none;
      }}
      tr {{
        margin-block-end: 12px;
        border: 1px solid var(--border);
        border-radius: 8px;
        overflow: hidden;
      }}
      tbody th {{
        position: sticky;
        inset-block-start: 0;
        background: var(--surface-muted);
        z-index: 2;
      }}
      td {{
        white-space: normal;
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 12px;
      }}
      td[data-label]::before {{
        content: attr(data-label);
        font-weight: 600;
        color: var(--text-muted);
      }}
    }}
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div>
        <h1>skill-walker</h1>
        <p class="subtitle">don't sleep. use skill-walker. — Arena &amp; Evolution Dashboard</p>
      </div>
      <div class="home-path" id="home-path"></div>
    </header>

    <nav class="run-tabs" id="run-tabs" aria-label="Arena 실행 결과 선택"></nav>

    <main id="dashboard-main"></main>
  </div>

  <script id="walker-data" type="application/json">{data_json}</script>
  <script>
    (function () {{
      const payload = JSON.parse(document.getElementById("walker-data").textContent);
      const reports = payload.reports || [];
      document.getElementById("home-path").textContent = "home: " + (payload.home || "-");

      const tabsEl = document.getElementById("run-tabs");
      const mainEl = document.getElementById("dashboard-main");

      const COLORS = {{
        champion: "#2563eb",
        bare: "#8b949e",
        challenger_a: "#16a34a",
        challenger_b: "#d97706",
      }};

      function colorFor(id) {{
        return COLORS[id] || "#7c3aed";
      }}

      function el(tag, attrs, text) {{
        const node = document.createElement(tag);
        if (attrs) {{
          for (const [k, v] of Object.entries(attrs)) {{
            if (k === "class") node.className = v;
            else node.setAttribute(k, String(v));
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

      function scoreBadgeClass(score, passed) {{
        if (!passed || score < 70) return "fail";
        if (score >= 85) return "pass";
        return "warn";
      }}

      function formatPctDelta(value, base) {{
        if (!base || base <= 0) return "";
        const pct = ((value - base) / base) * 100;
        const sign = pct > 0 ? "+" : "";
        return " (" + sign + pct.toFixed(0) + "%)";
      }}

      function buildParetoSvg(summaries) {{
        const W = 760, H = 300;
        const padL = 62, padR = 36, padT = 26, padB = 46;
        const innerW = W - padL - padR;
        const innerH = H - padT - padB;
        const maxChars = Math.max(100, ...summaries.map(s => Number(s.prompt_chars || 0))) * 1.12;

        const xOf = c => padL + (Math.max(0, Number(c || 0)) / maxChars) * innerW;
        const yOf = sc => padT + innerH - (Math.max(0, Math.min(100, Number(sc || 0))) / 100) * innerH;

        const svg = svgEl("svg", {{
          class: "pareto-svg",
          viewBox: "0 0 " + W + " " + H,
          role: "img",
          "aria-label": "규칙 파일 크기 대비 평균 점수 파레토 차트",
        }});

        // Ideal top-left zone
        svg.appendChild(svgEl("rect", {{
          x: padL,
          y: padT,
          width: innerW * 0.45,
          height: innerH * 0.30,
          rx: 6,
          fill: "var(--good-bg)",
          opacity: "0.55",
        }}));
        svg.appendChild(svgEl("text", {{
          x: padL + 10,
          y: padT + 18,
          fill: "var(--good-text)",
          "font-size": "11",
          "font-weight": "600",
        }}, "이상적 영역 (작은 규칙 · 높은 점수)"));

        // Grid lines
        [0, 25, 50, 75, 100].forEach(val => {{
          const y = yOf(val);
          svg.appendChild(svgEl("line", {{
            x1: padL, y1: y, x2: W - padR, y2: y,
            stroke: "var(--border)", "stroke-dasharray": val === 0 ? "" : "3,3",
          }}));
          svg.appendChild(svgEl("text", {{
            x: padL - 10, y: y + 4,
            "text-anchor": "end", fill: "var(--text-muted)", "font-size": "11",
          }}, String(val)));
        }});

        const xSteps = 4;
        for (let i = 0; i <= xSteps; i++) {{
          const v = Math.round((maxChars / xSteps) * i);
          const x = xOf(v);
          svg.appendChild(svgEl("line", {{
            x1: x, y1: padT, x2: x, y2: H - padB,
            stroke: "var(--border)", "stroke-dasharray": i === 0 ? "" : "3,3",
          }}));
          svg.appendChild(svgEl("text", {{
            x: x, y: H - padB + 18,
            "text-anchor": "middle", fill: "var(--text-muted)", "font-size": "11",
          }}, v.toLocaleString()));
        }}

        svg.appendChild(svgEl("text", {{
          x: padL + innerW / 2, y: H - 10,
          "text-anchor": "middle", fill: "var(--text-muted)", "font-size": "12",
        }}, "Rule Chars (규칙 파일 크기, 작을수록 저렴)"));

        svg.appendChild(svgEl("text", {{
          x: 16, y: padT + innerH / 2,
          "text-anchor": "middle", fill: "var(--text-muted)", "font-size": "12",
          transform: "rotate(-90 16 " + (padT + innerH / 2) + ")",
        }}, "Avg Score"));

        // Points
        summaries.forEach(s => {{
          const cx = xOf(s.prompt_chars);
          const cy = yOf(s.avg_score);
          const col = colorFor(s.id);
          const g = svgEl("g");
          const title = svgEl("title", null, s.id + ": score " + Number(s.avg_score).toFixed(1) + ", rule " + Number(s.prompt_chars || 0).toLocaleString() + " chars");
          g.appendChild(title);
          g.appendChild(svgEl("circle", {{
            cx, cy, r: 9, fill: col, stroke: "var(--surface)", "stroke-width": 2,
          }}));
          const anchor = cx > W - padR - 110 ? "end" : "start";
          const dx = anchor === "end" ? -14 : 14;
          g.appendChild(svgEl("text", {{
            x: cx + dx, y: cy + 4,
            "text-anchor": anchor,
            fill: "var(--text)",
            "font-size": "12",
            "font-weight": "600",
          }}, s.id + " (" + Number(s.avg_score).toFixed(1) + ")"));
          svg.appendChild(g);
        }});

        return svg;
      }}

      function renderReport(index) {{
        const rep = reports[index];
        Array.from(tabsEl.children).forEach((btn, i) => {{
          btn.setAttribute("aria-pressed", i === index ? "true" : "false");
        }});
        mainEl.textContent = "";
        if (!rep) {{
          mainEl.appendChild(el("p", {{ class: "empty" }}, "표시할 Arena 결과 JSON이 없습니다."));
          return;
        }}

        const summaries = rep.summaries || [];
        const details = rep.details || [];
        const byId = Object.fromEntries(summaries.map(s => [s.id, s]));
        const champ = byId.champion;
        const champChars = champ ? Number(champ.prompt_chars || 0) : 0;

        // Verdict banners
        const banners = el("section", {{ class: "banner-grid" }});
        const vText = rep.verdict || "판정 정보 없음";
        const vGood = vText.startsWith("CHAMPION EFFECTIVE");
        const vCard = el("div", {{ class: "banner " + (vGood ? "good" : "warn") }});
        vCard.appendChild(el("div", {{ class: "banner-label" }}, "Sleep-Test Verdict"));
        vCard.appendChild(el("div", {{ class: "banner-value" }}, vText));
        banners.appendChild(vCard);

        const pText = rep.promotion || "후보 비교 없음 (Champion vs Bare)";
        const pGood = pText.startsWith("PROMOTE ");
        const pCard = el("div", {{ class: "banner " + (pGood ? "good" : "") }});
        pCard.appendChild(el("div", {{ class: "banner-label" }}, "Promotion Verdict"));
        pCard.appendChild(el("div", {{ class: "banner-value" }}, pText));
        banners.appendChild(pCard);
        mainEl.appendChild(banners);

        if (pGood) {{
          const match = pText.match(/^PROMOTE\\s+(\\S+)/);
          if (match) {{
            const cmd = "python3 scripts/walker.py promote " + rep.asset + " " + match[1] + " --apply";
            const bar = el("div", {{ class: "promote-bar" }});
            bar.appendChild(el("code", {{ class: "promote-cmd" }}, cmd));
            const copyBtn = el("button", {{ class: "copy-btn", type: "button" }}, "승격 명령 복사");
            copyBtn.addEventListener("click", () => {{
              if (navigator.clipboard) {{
                navigator.clipboard.writeText(cmd).then(() => {{
                  copyBtn.textContent = "복사됨!";
                  setTimeout(() => {{ copyBtn.textContent = "승격 명령 복사"; }}, 1500);
                }});
              }}
            }});
            bar.appendChild(copyBtn);
            mainEl.appendChild(bar);
          }}
        }}

        // Pareto chart
        if (summaries.length > 0 && summaries.some(s => s.prompt_chars !== undefined)) {{
          const paretoCard = el("section", {{ class: "card" }});
          const h2 = el("h2", null, "파레토 효율 (Rule Chars vs Avg Score)");
          h2.appendChild(el("span", {{ class: "card-note" }}, "왼쪽 위일수록 작고 정확함"));
          paretoCard.appendChild(h2);
          const wrap = el("div", {{ class: "pareto-wrap" }});
          wrap.appendChild(buildParetoSvg(summaries));
          paretoCard.appendChild(wrap);
          const legend = el("div", {{ class: "legend" }});
          summaries.forEach(s => {{
            const item = el("span");
            const dot = el("span", {{ class: "legend-dot" }});
            dot.style.background = colorFor(s.id);
            item.appendChild(dot);
            item.appendChild(document.createTextNode(s.id));
            legend.appendChild(item);
          }});
          paretoCard.appendChild(legend);
          mainEl.appendChild(paretoCard);
        }}

        // Scorecard table
        const scoreCard = el("section", {{ class: "card" }});
        scoreCard.appendChild(el("h2", null, "후보별 점수표"));
        const scoreWrap = el("div", {{
          class: "table-wrapper",
          tabindex: "0",
          role: "region",
          "aria-labelledby": "scorecard-caption",
        }});
        const sTable = el("table");
        sTable.appendChild(el("caption", {{ id: "scorecard-caption" }}, "후보별 평균 점수와 규칙 크기 비교"));
        const sThead = el("thead");
        const sHeadRow = el("tr");
        ["Candidate", "Rule Chars", "Avg Score", "Pass Rate", "Avg Latency", "Avg Output Chars"].forEach((lbl, i) => {{
          sHeadRow.appendChild(el("th", {{ scope: "col", class: i >= 1 ? "num" : "" }}, lbl));
        }});
        sThead.appendChild(sHeadRow);
        sTable.appendChild(sThead);

        const sTbody = el("tbody");
        summaries.forEach(s => {{
          const tr = el("tr");
          tr.appendChild(el("th", {{ scope: "row" }}, s.id));
          const ruleText = s.prompt_chars !== undefined
            ? Number(s.prompt_chars).toLocaleString() + (s.id === "champion" ? "" : formatPctDelta(s.prompt_chars, champChars))
            : "-";
          tr.appendChild(el("td", {{ class: "num", "data-label": "Rule Chars" }}, ruleText));

          const scoreTd = el("td", {{ class: "num", "data-label": "Avg Score" }});
          const sbWrap = el("div", {{ class: "score-bar-wrap" }});
          const sb = el("div", {{ class: "score-bar" }});
          const fill = el("div", {{ class: "score-bar-fill" }});
          fill.style.width = Math.max(0, Math.min(100, Number(s.avg_score || 0))) + "%";
          fill.style.background = colorFor(s.id);
          sb.appendChild(fill);
          sbWrap.appendChild(sb);
          sbWrap.appendChild(el("strong", null, Number(s.avg_score || 0).toFixed(1)));
          scoreTd.appendChild(sbWrap);
          tr.appendChild(scoreTd);

          tr.appendChild(el("td", {{ class: "num", "data-label": "Pass Rate" }},
            (s.passed || 0) + "/" + (s.total || 0) + " (" + Number(s.pass_rate || 0).toFixed(0) + "%)"));
          tr.appendChild(el("td", {{ class: "num", "data-label": "Avg Latency" }},
            Number(s.avg_latency || 0).toFixed(1) + "s"));
          tr.appendChild(el("td", {{ class: "num", "data-label": "Avg Output Chars" }},
            Math.round(Number(s.avg_chars || 0)).toLocaleString()));
          sTbody.appendChild(tr);
        }});
        sTable.appendChild(sTbody);
        scoreWrap.appendChild(sTable);
        scoreCard.appendChild(scoreWrap);
        mainEl.appendChild(scoreCard);

        // Case x Candidate heatmap matrix
        const caseIds = [];
        details.forEach(d => {{
          if (!caseIds.includes(d.case_id)) caseIds.push(d.case_id);
        }});
        const candIds = summaries.map(s => s.id);
        const detailMap = {{}};
        details.forEach(d => {{
          detailMap[d.case_id + "::" + d.candidate] = d;
        }});

        if (caseIds.length > 0 && candIds.length > 0) {{
          const mCard = el("section", {{ class: "card" }});
          const mh2 = el("h2", null, "케이스 × 후보 매트릭스");
          mh2.appendChild(el("span", {{ class: "card-note" }}, "셀 클릭 시 아래 상세 출력으로 이동"));
          mCard.appendChild(mh2);

          const mWrap = el("div", {{
            class: "table-wrapper",
            tabindex: "0",
            role: "region",
            "aria-labelledby": "matrix-caption",
          }});
          const mTable = el("table");
          mTable.appendChild(el("caption", {{ id: "matrix-caption" }}, "케이스별 후보 통과 여부 및 점수"));
          const mThead = el("thead");
          const mHeadRow = el("tr");
          mHeadRow.appendChild(el("th", {{ scope: "col" }}, "Case"));
          candIds.forEach(cid => mHeadRow.appendChild(el("th", {{ scope: "col", class: "num" }}, cid)));
          mThead.appendChild(mHeadRow);
          mTable.appendChild(mThead);

          const mTbody = el("tbody");
          caseIds.forEach(caseId => {{
            const tr = el("tr");
            tr.appendChild(el("th", {{ scope: "row" }}, caseId));
            candIds.forEach(cid => {{
              const d = detailMap[caseId + "::" + cid];
              const td = el("td", {{ class: "num", "data-label": cid }});
              if (!d) {{
                td.textContent = "-";
              }} else {{
                const targetId = "detail-" + caseId + "-" + cid;
                const btn = el("button", {{ class: "matrix-btn", type: "button" }});
                const cls = scoreBadgeClass(d.score, d.pass);
                btn.appendChild(el("span", {{ class: "badge " + cls }}, d.score + " " + (d.pass ? "PASS" : "FAIL")));
                btn.addEventListener("click", () => {{
                  const target = document.getElementById(targetId);
                  if (target) {{
                    target.open = true;
                    target.scrollIntoView({{ behavior: "smooth", block: "center" }});
                  }}
                }});
                td.appendChild(btn);
              }}
              tr.appendChild(td);
            }});
            mTbody.appendChild(tr);
          }});
          mTable.appendChild(mTbody);
          mWrap.appendChild(mTable);
          mCard.appendChild(mWrap);
          mainEl.appendChild(mCard);
        }}

        // Unified Diffs
        const diffs = rep.diffs || {{}};
        const diffEntries = Object.entries(diffs).filter(([, lines]) => Array.isArray(lines) && lines.length > 0);
        if (diffEntries.length > 0) {{
          const dCard = el("section", {{ class: "card" }});
          dCard.appendChild(el("h2", null, "Champion vs Challenger Diff"));
          const acc = el("div", {{ class: "accordion" }});
          diffEntries.forEach(([cid, lines]) => {{
            const det = el("details");
            const sum = el("summary", null, "champion → " + cid + " (" + lines.length + " diff lines)");
            det.appendChild(sum);
            const body = el("div", {{ class: "detail-body" }});
            const box = el("div", {{ class: "diff-box" }});
            lines.forEach(line => {{
              let cls = "diff-line";
              if (line.startsWith("+") && !line.startsWith("+++")) cls += " diff-add";
              else if (line.startsWith("-") && !line.startsWith("---")) cls += " diff-del";
              else if (line.startsWith("@@")) cls += " diff-hunk";
              box.appendChild(el("div", {{ class: cls }}, line));
            }});
            body.appendChild(box);
            det.appendChild(body);
            acc.appendChild(det);
          }});
          dCard.appendChild(acc);
          mainEl.appendChild(dCard);
        }}

        // Per-case inspector
        const iCard = el("section", {{ class: "card" }});
        iCard.appendChild(el("h2", null, "케이스별 실행 결과 및 채점"));
        const acc = el("div", {{ class: "accordion" }});
        details.forEach(d => {{
          const det = el("details", {{ id: "detail-" + d.case_id + "-" + d.candidate }});
          const sum = el("summary");
          const cls = scoreBadgeClass(d.score, d.pass);
          sum.appendChild(el("span", {{ class: "badge " + cls }}, d.score + " " + (d.pass ? "PASS" : "FAIL")));
          sum.appendChild(document.createTextNode(d.case_id + " × " + d.candidate));
          det.appendChild(sum);

          const body = el("div", {{ class: "detail-body" }});
          body.appendChild(el("p", {{ class: "detail-meta" }},
            "Latency: " + Number(d.latency || 0).toFixed(1) + "s · Output: " + Number(d.chars || 0).toLocaleString() + " chars"));

          if (d.input || d.expected) {{
            const ioGrid = el("div", {{ class: "io-grid" }});
            if (d.input) {{
              const inBlock = el("div", {{ class: "io-block" }});
              inBlock.appendChild(el("div", {{ class: "io-label" }}, "입력 (Input)"));
              inBlock.appendChild(el("pre", null, d.input));
              ioGrid.appendChild(inBlock);
            }}
            if (d.expected) {{
              const expBlock = el("div", {{ class: "io-block" }});
              expBlock.appendChild(el("div", {{ class: "io-label" }}, "기대 기준 (Expected)"));
              expBlock.appendChild(el("p", {{ class: "io-text" }}, d.expected));
              ioGrid.appendChild(expBlock);
            }}
            body.appendChild(ioGrid);
          }}

          const outBlock = el("div", {{ class: "io-block" }});
          outBlock.appendChild(el("div", {{ class: "io-label" }}, "실제 실행 출력 (Actual Output)"));
          outBlock.appendChild(el("pre", null, d.output || ""));
          body.appendChild(outBlock);

          const judgeLine = el("p", {{ class: "detail-reason" }});
          judgeLine.appendChild(el("span", {{ class: "badge " + cls }}, d.score + " " + (d.pass ? "PASS" : "FAIL")));
          judgeLine.appendChild(document.createTextNode("채점 사유: " + (d.reason || "-")));
          body.appendChild(judgeLine);

          det.appendChild(body);
          acc.appendChild(det);
        }});
        iCard.appendChild(acc);
        mainEl.appendChild(iCard);
      }}

      if (reports.length === 0) {{
        mainEl.appendChild(el("p", {{ class: "empty" }}, "표시할 Arena 결과 파일이 없습니다. 먼저 walker arena <name>을 실행하세요."));
        return;
      }}

      reports.forEach((rep, idx) => {{
        const btn = el("button", {{ class: "run-tab", type: "button", "aria-pressed": "false" }});
        btn.appendChild(el("strong", null, (rep.asset || "unknown") + " (" + (rep.split || "-") + ")"));
        btn.appendChild(el("span", {{ class: "run-tab-meta" }},
          (rep.cli || rep.engine || "-") + " · " + (rep.updated_at || "")));
        btn.addEventListener("click", () => renderReport(idx));
        tabsEl.appendChild(btn);
      }});

      renderReport(0);
    }})();
  </script>
</body>
</html>
"""
