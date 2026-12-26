"""Zero-dependency single-file HTML dashboard generator for skill-walker.

Architecture:
1. Skill Triage Map (Portfolio Survival Map): urgency-grouped view of all registered assets.
2. 1-Page Decision Brief: single-scroll HITL verdict report with Bare-baseline Lift & Weight
   comparison, signal-first decisive cases feed, structured section diff, and Track C critic.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _safe_json_for_script(payload: dict[str, Any]) -> str:
    """Serialize JSON safely for embedding inside a <script type='application/json'> tag."""
    return json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")


_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="ko" data-theme="dark">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="dark light">
  <title>skill-walker — 생존 지도 &amp; 판결문</title>
  <style>
    :root,
    html[data-theme="dark"] {
      color-scheme: dark light;

      --bg-0: #0a0b0d;
      --bg-1: #111317;
      --bg-2: #161920;
      --bg-3: #1d212b;
      --bg-hover: #232834;

      --border-subtle: rgba(255, 255, 255, 0.06);
      --border-primary: #252a35;
      --border-secondary: #343b49;

      --text-primary: #f3f4f6;
      --text-secondary: #cbd2dc;
      --text-tertiary: #8d96a5;
      --text-quaternary: #666f7f;

      --accent: #6c7bff;
      --accent-hover: #8390ff;
      --accent-soft: rgba(108, 123, 255, 0.14);

      --promote: #34d399;
      --promote-soft: rgba(52, 211, 153, 0.12);
      --promote-border: rgba(52, 211, 153, 0.30);

      --sleep: #fbbf24;
      --sleep-soft: rgba(251, 191, 36, 0.12);
      --sleep-border: rgba(251, 191, 36, 0.32);

      --critic: #a78bfa;
      --critic-soft: rgba(167, 139, 250, 0.13);
      --critic-border: rgba(167, 139, 250, 0.32);

      --blind: #94a3b8;
      --blind-soft: rgba(148, 163, 184, 0.12);
      --blind-border: rgba(148, 163, 184, 0.28);

      --champ: #6c7bff;
      --bare: #6b7280;
      --chal-a: #34d399;
      --chal-b: #f59e0b;

      --danger: #f87171;
      --danger-soft: rgba(248, 113, 113, 0.12);
      --danger-border: rgba(248, 113, 113, 0.30);

      --diff-add-bg: rgba(52, 211, 153, 0.11);
      --diff-del-bg: rgba(248, 113, 113, 0.11);
      --diff-hunk-bg: rgba(108, 123, 255, 0.12);
      --diff-hunk-text: #a5b4fc;

      --scrollbar-track: #111317;
      --scrollbar-thumb: #343b49;
      scrollbar-color: var(--scrollbar-thumb) var(--scrollbar-track);
    }

    html[data-theme="light"] {
      color-scheme: light;

      --bg-0: #f8f7f4;
      --bg-1: #ffffff;
      --bg-2: #ffffff;
      --bg-3: #f1f0ec;
      --bg-hover: #eae8e1;

      --border-subtle: rgba(15, 23, 42, 0.07);
      --border-primary: #e2e0d8;
      --border-secondary: #ccc8bd;

      --text-primary: #14161a;
      --text-secondary: #374151;
      --text-tertiary: #5d6470;
      --text-quaternary: #818894;

      --accent: #4f46e5;
      --accent-hover: #4338ca;
      --accent-soft: rgba(79, 70, 229, 0.09);

      --promote: #047857;
      --promote-soft: rgba(4, 120, 87, 0.09);
      --promote-border: rgba(4, 120, 87, 0.25);

      --sleep: #b45309;
      --sleep-soft: rgba(180, 83, 9, 0.09);
      --sleep-border: rgba(180, 83, 9, 0.28);

      --critic: #6d28d9;
      --critic-soft: rgba(109, 40, 217, 0.08);
      --critic-border: rgba(109, 40, 217, 0.25);

      --blind: #475569;
      --blind-soft: rgba(71, 85, 105, 0.08);
      --blind-border: rgba(71, 85, 105, 0.24);

      --champ: #4f46e5;
      --bare: #64748b;
      --chal-a: #047857;
      --chal-b: #c2410c;

      --danger: #b91c1c;
      --danger-soft: rgba(185, 28, 28, 0.08);
      --danger-border: rgba(185, 28, 28, 0.25);

      --diff-add-bg: rgba(4, 120, 87, 0.09);
      --diff-del-bg: rgba(185, 28, 28, 0.09);
      --diff-hunk-bg: rgba(79, 70, 229, 0.08);
      --diff-hunk-text: #4338ca;

      --scrollbar-track: #f1f0ec;
      --scrollbar-thumb: #c5c0b5;
      scrollbar-color: var(--scrollbar-thumb) var(--scrollbar-track);
    }

    @supports not (scrollbar-color: auto) {
      html::-webkit-scrollbar {
        width: 10px;
        height: 10px;
      }
      html::-webkit-scrollbar-thumb {
        background: var(--scrollbar-thumb);
      }
      html::-webkit-scrollbar-track {
        background: var(--scrollbar-track);
      }
    }

    * {
      box-sizing: border-box;
    }

    html, body {
      margin: 0;
      padding: 0;
      min-block-size: 100%;
      background: var(--bg-0);
      color: var(--text-primary);
      font-family: "Inter Variable", "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", "Apple SD Gothic Neo", "Noto Sans KR", sans-serif;
      font-feature-settings: "cv01", "ss03";
      font-size: 14px;
      line-height: 1.55;
      -webkit-font-smoothing: antialiased;
    }

    .mono {
      font-family: ui-monospace, SFMono-Regular, "Berkeley Mono", Menlo, monospace;
      font-variant-numeric: tabular-nums;
    }

    /* Compact Single-Row Top Bar (48px) */
    .topbar {
      position: sticky;
      inset-block-start: 0;
      z-index: 20;
      block-size: 48px;
      background: color-mix(in srgb, var(--bg-1) 88%, transparent);
      backdrop-filter: blur(12px);
      border-block-end: 1px solid var(--border-primary);
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding-inline: 20px;
      gap: 16px;
    }

    .topbar-left {
      display: flex;
      align-items: center;
      gap: 10px;
      min-inline-size: 0;
    }

    .brand-link {
      appearance: none;
      border: none;
      background: transparent;
      color: var(--text-primary);
      font: inherit;
      font-size: 13px;
      font-weight: 600;
      letter-spacing: -0.015em;
      display: inline-flex;
      align-items: center;
      gap: 8px;
      cursor: pointer;
      padding: 4px 6px;
      border-radius: 6px;
      white-space: nowrap;
    }

    .brand-link:hover {
      background: var(--bg-hover);
    }

    .brand-mark {
      inline-size: 20px;
      block-size: 20px;
      border-radius: 5px;
      background: var(--accent);
      color: #fff;
      font-size: 10px;
      font-weight: 700;
      display: inline-grid;
      place-items: center;
    }

    .crumb-sep {
      color: var(--text-quaternary);
      font-size: 12px;
      user-select: none;
    }

    .crumb-btn {
      appearance: none;
      border: none;
      background: transparent;
      color: var(--text-tertiary);
      font: inherit;
      font-size: 13px;
      padding: 4px 6px;
      border-radius: 6px;
      cursor: pointer;
      white-space: nowrap;
    }

    .crumb-btn:hover {
      background: var(--bg-hover);
      color: var(--text-primary);
    }

    .crumb-current {
      font-size: 13px;
      font-weight: 600;
      color: var(--text-primary);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .topbar-right {
      display: flex;
      align-items: center;
      gap: 10px;
      flex-shrink: 0;
    }

    .pulse-strip {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 11px;
      color: var(--text-tertiary);
    }

    .pulse-chip {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 2px 7px;
      border-radius: 999px;
      background: var(--bg-2);
      border: 1px solid var(--border-primary);
      font-variant-numeric: tabular-nums;
      white-space: nowrap;
    }

    .dot {
      inline-size: 7px;
      block-size: 7px;
      border-radius: 50%;
      flex-shrink: 0;
      display: inline-block;
    }

    .dot.promote { background: var(--promote); }
    .dot.sleep { background: var(--sleep); }
    .dot.critic { background: var(--critic); }
    .dot.blind { background: var(--blind); }
    .dot.healthy { background: var(--champ); }

    .theme-btn {
      appearance: none;
      border: 1px solid var(--border-primary);
      background: var(--bg-2);
      color: var(--text-secondary);
      font: inherit;
      font-size: 12px;
      padding: 4px 10px;
      border-radius: 6px;
      cursor: pointer;
      white-space: nowrap;
    }

    .theme-btn:hover {
      background: var(--bg-hover);
      color: var(--text-primary);
    }

    /* Main Page Shell */
    .page {
      max-inline-size: 1040px;
      margin-inline: auto;
      padding: 28px 24px 96px;
    }

    .page.map-page {
      max-inline-size: 1120px;
      padding-block-end: 64px;
    }

    /* Badges */
    .badge {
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
    }

    .badge.promote {
      background: var(--promote-soft);
      color: var(--promote);
      border-color: var(--promote-border);
    }

    .badge.sleep {
      background: var(--sleep-soft);
      color: var(--sleep);
      border-color: var(--sleep-border);
    }

    .badge.critic {
      background: var(--critic-soft);
      color: var(--critic);
      border-color: var(--critic-border);
    }

    .badge.blind {
      background: var(--blind-soft);
      color: var(--blind);
      border-color: var(--blind-border);
    }

    .badge.healthy {
      background: var(--accent-soft);
      color: var(--accent);
      border-color: color-mix(in srgb, var(--accent) 28%, transparent);
    }

    .badge.bad {
      background: var(--danger-soft);
      color: var(--danger);
      border-color: var(--danger-border);
    }

    .badge.muted {
      background: var(--bg-3);
      color: var(--text-tertiary);
      border-color: var(--border-primary);
    }

    /* Triage Map Header & Filter Strip */
    .map-hero {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-end;
      gap: 16px;
      margin-block-end: 20px;
    }

    .map-title {
      margin: 0;
      font-size: 24px;
      font-weight: 650;
      letter-spacing: -0.025em;
      line-height: 1.25;
    }

    .map-sub {
      margin: 6px 0 0;
      font-size: 13px;
      color: var(--text-tertiary);
    }

    .home-tag {
      font-size: 11px;
      color: var(--text-quaternary);
      padding: 4px 10px;
      border-radius: 6px;
      background: var(--bg-2);
      border: 1px solid var(--border-primary);
      max-inline-size: 320px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .filter-strip {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-block-end: 24px;
    }

    .filter-pill {
      appearance: none;
      border: 1px solid var(--border-primary);
      background: var(--bg-1);
      color: var(--text-secondary);
      font: inherit;
      font-size: 12px;
      font-weight: 500;
      padding: 6px 12px;
      border-radius: 999px;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 7px;
      transition: background 0.15s ease, border-color 0.15s ease;
    }

    .filter-pill:hover {
      background: var(--bg-hover);
      color: var(--text-primary);
    }

    .filter-pill[aria-pressed="true"] {
      background: var(--accent-soft);
      border-color: var(--accent);
      color: var(--text-primary);
    }

    .pill-count {
      font-size: 11px;
      color: var(--text-quaternary);
      font-variant-numeric: tabular-nums;
    }

    /* Urgency Lanes */
    .lane {
      margin-block-end: 28px;
    }

    .lane-header {
      display: flex;
      align-items: center;
      gap: 8px;
      margin-block-end: 12px;
      padding-block-end: 8px;
      border-block-end: 1px solid var(--border-subtle);
    }

    .lane-title {
      margin: 0;
      font-size: 13px;
      font-weight: 600;
      color: var(--text-secondary);
      letter-spacing: -0.01em;
    }

    .lane-desc {
      font-size: 12px;
      color: var(--text-quaternary);
    }

    .card-grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
      gap: 14px;
    }

    .skill-card {
      appearance: none;
      text-align: left;
      font: inherit;
      color: inherit;
      width: 100%;
      background: var(--bg-2);
      border: 1px solid var(--border-primary);
      border-radius: 10px;
      padding: 16px;
      display: flex;
      flex-direction: column;
      gap: 12px;
      cursor: pointer;
      transition: border-color 0.15s ease, background 0.15s ease, transform 0.15s ease;
    }

    .skill-card:hover {
      background: var(--bg-3);
      border-color: var(--border-secondary);
      transform: translateY(-1px);
    }

    .skill-card:focus-visible {
      outline: 2px solid var(--accent);
      outline-offset: 2px;
    }

    .skill-card.status-promote {
      border-color: color-mix(in srgb, var(--promote) 35%, var(--border-primary));
    }

    .skill-card.status-sleep {
      border-color: color-mix(in srgb, var(--sleep) 35%, var(--border-primary));
    }

    .skill-card.status-critic {
      border-color: color-mix(in srgb, var(--critic) 32%, var(--border-primary));
    }

    .sc-top {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }

    .sc-name-row {
      display: flex;
      align-items: center;
      gap: 8px;
      min-inline-size: 0;
    }

    .sc-name {
      font-size: 16px;
      font-weight: 650;
      letter-spacing: -0.02em;
      color: var(--text-primary);
    }

    .sc-desc {
      margin: 0;
      font-size: 13px;
      color: var(--text-secondary);
      display: -webkit-box;
      -webkit-line-clamp: 2;
      -webkit-box-orient: vertical;
      overflow: hidden;
    }

    .sc-reason {
      margin: 0;
      font-size: 12px;
      color: var(--text-tertiary);
      background: var(--bg-1);
      border: 1px solid var(--border-subtle);
      border-radius: 6px;
      padding: 8px 10px;
      line-height: 1.45;
    }

    /* Mini Lift Bar inside Survival Card */
    .mini-lift {
      display: flex;
      flex-direction: column;
      gap: 6px;
      padding: 8px 10px;
      border-radius: 6px;
      background: var(--bg-1);
      border: 1px solid var(--border-subtle);
    }

    .mini-lift-top {
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 11px;
      color: var(--text-tertiary);
      gap: 8px;
    }

    .mini-lift-track {
      position: relative;
      block-size: 10px;
      border-radius: 999px;
      background: var(--bg-3);
    }

    .mini-lift-span {
      position: absolute;
      inset-block: 3px;
      border-radius: 999px;
      background: color-mix(in srgb, var(--promote) 45%, transparent);
    }

    .mini-lift-span.sleep {
      background: color-mix(in srgb, var(--sleep) 55%, transparent);
    }

    .mini-tick {
      position: absolute;
      inset-block: -2px;
      inline-size: 2px;
      background: var(--bare);
      border-radius: 1px;
      transform: translateX(-50%);
    }

    .mini-marker {
      position: absolute;
      inset-block-start: 50%;
      inline-size: 10px;
      block-size: 10px;
      border-radius: 50%;
      border: 2px solid var(--bg-1);
      transform: translate(-50%, -50%);
    }

    .mini-marker.champ { background: var(--champ); }
    .mini-marker.chal { background: var(--promote); }

    .size-track {
      position: relative;
      block-size: 6px;
      border-radius: 999px;
      background: var(--bg-3);
      overflow: hidden;
    }

    .size-fill {
      block-size: 100%;
      border-radius: 999px;
      background: var(--accent);
    }

    .size-fill.over {
      background: var(--sleep);
    }

    .sc-footer {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      font-size: 11px;
      color: var(--text-quaternary);
      padding-top: 8px;
      border-top: 1px solid var(--border-subtle);
      margin-top: auto;
    }

    .sc-evals {
      display: inline-flex;
      align-items: center;
      gap: 8px;
    }

    .warn-text {
      color: var(--sleep);
      font-weight: 600;
    }

    .sc-cta {
      color: var(--text-secondary);
      font-weight: 500;
      white-space: nowrap;
    }

    /* Decision Brief View */
    .brief-hero {
      margin-block-end: 24px;
    }

    .back-link {
      appearance: none;
      border: none;
      background: transparent;
      color: var(--text-tertiary);
      font: inherit;
      font-size: 12px;
      padding: 4px 0;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      margin-block-end: 10px;
    }

    .back-link:hover {
      color: var(--text-primary);
    }

    .brief-top-row {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-start;
      gap: 12px;
      margin-block-end: 10px;
    }

    .brief-eyebrow {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
      font-size: 12px;
      color: var(--text-tertiary);
    }

    .run-switcher {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }

    .pill-btn {
      appearance: none;
      border: 1px solid var(--border-primary);
      background: var(--bg-1);
      color: var(--text-tertiary);
      font: inherit;
      font-size: 12px;
      padding: 4px 10px;
      border-radius: 6px;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }

    .pill-btn:hover {
      background: var(--bg-hover);
      color: var(--text-primary);
    }

    .pill-btn[aria-pressed="true"] {
      border-color: var(--accent);
      background: var(--accent-soft);
      color: var(--text-primary);
    }

    .brief-headline {
      margin: 0;
      font-size: 26px;
      font-weight: 680;
      letter-spacing: -0.025em;
      line-height: 1.28;
      color: var(--text-primary);
    }

    .brief-rationale {
      margin: 8px 0 0;
      font-size: 14px;
      color: var(--text-secondary);
      max-inline-size: 72ch;
    }

    /* Intent Guardrail Strip */
    .guardrail-strip {
      margin-block-start: 16px;
      padding: 12px 14px;
      border-radius: 8px;
      background: var(--bg-1);
      border: 1px solid var(--border-primary);
      display: flex;
      flex-direction: column;
      gap: 8px;
    }

    .guardrail-line {
      font-size: 12px;
      color: var(--text-secondary);
      line-height: 1.5;
    }

    .guardrail-label {
      font-size: 11px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--text-quaternary);
      margin-inline-end: 8px;
    }

    /* Native <details>/<summary> Disclosures (Modern Web Guidance) */
    details.disclosure {
      border: 1px solid var(--border-primary);
      border-radius: 8px;
      background: var(--bg-1);
      overflow: hidden;
    }

    details.disclosure.subtle {
      border: none;
      background: transparent;
      border-radius: 0;
    }

    details.disclosure > summary {
      list-style: none;
      display: flex;
      align-items: center;
      gap: 0.5ch;
      padding: 10px 14px;
      font-size: 13px;
      font-weight: 500;
      color: var(--text-secondary);
      cursor: pointer;
      user-select: none;
    }

    details.disclosure.subtle > summary {
      padding: 2px 0;
      font-size: 12px;
      color: var(--text-tertiary);
    }

    details.disclosure > summary::-webkit-details-marker {
      display: none;
    }

    details.disclosure > summary::before {
      content: "";
      inline-size: 10px;
      block-size: 10px;
      flex-shrink: 0;
      background-color: currentColor;
      mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 12 12'%3E%3Cpath d='M2.5 4.25L6 7.75L9.5 4.25' fill='none' stroke='black' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E") no-repeat center / contain;
      rotate: -90deg;
    }

    details.disclosure[open] > summary::before {
      rotate: 0deg;
    }

    @media (prefers-reduced-motion: no-preference) {
      details.disclosure > summary::before {
        transition: rotate 0.18s ease;
      }
      details.disclosure::details-content {
        transition: block-size, content-visibility, display;
        transition-duration: 0.22s;
        transition-timing-function: ease-out;
        transition-behavior: allow-discrete;
      }
    }

    details.disclosure::details-content {
      interpolate-size: allow-keywords;
      overflow: clip;
      contain: layout;
    }

    details.disclosure:not([open])::details-content {
      block-size: 0;
    }

    details.disclosure > summary:hover {
      color: var(--text-primary);
    }

    .disclosure-body {
      padding: 0 14px 14px;
    }

    details.disclosure.subtle .disclosure-body {
      padding: 6px 0 0 14px;
    }

    .non-goal-list {
      margin: 0;
      padding-inline-start: 18px;
      font-size: 12px;
      color: var(--text-tertiary);
      display: flex;
      flex-direction: column;
      gap: 4px;
    }

    /* Section Panels */
    .section {
      background: var(--bg-2);
      border: 1px solid var(--border-primary);
      border-radius: 10px;
      margin-block-end: 20px;
      overflow: hidden;
    }

    .section-head {
      padding: 14px 18px;
      border-block-end: 1px solid var(--border-subtle);
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
    }

    .section-title {
      margin: 0;
      font-size: 14px;
      font-weight: 650;
      letter-spacing: -0.01em;
      color: var(--text-primary);
    }

    .section-hint {
      font-size: 12px;
      color: var(--text-tertiary);
    }

    .section-body {
      padding: 18px;
    }

    /* Signature Visual: Bare Baseline Lift & Weight */
    .lift-matrix {
      display: flex;
      flex-direction: column;
      gap: 14px;
    }

    .lift-cols-head {
      display: grid;
      grid-template-columns: 150px minmax(200px, 1.45fr) minmax(150px, 1fr) 168px;
      gap: 16px;
      font-size: 11px;
      font-weight: 600;
      color: var(--text-quaternary);
      text-transform: uppercase;
      letter-spacing: 0.04em;
      padding-block-end: 4px;
      border-block-end: 1px solid var(--border-subtle);
    }

    .lift-row {
      display: grid;
      grid-template-columns: 150px minmax(200px, 1.45fr) minmax(150px, 1fr) 168px;
      gap: 16px;
      align-items: center;
    }

    .lift-cand {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 13px;
      font-weight: 600;
      min-inline-size: 0;
    }

    .lift-cand-role {
      font-size: 11px;
      font-weight: 400;
      color: var(--text-quaternary);
    }

    .baseline-track {
      position: relative;
      block-size: 28px;
      border-radius: 6px;
      background: var(--bg-1);
      border: 1px solid var(--border-subtle);
    }

    .baseline-ref {
      position: absolute;
      inset-block: 0;
      inline-size: 0;
      border-inline-start: 1.5px dashed var(--bare);
      z-index: 2;
      pointer-events: none;
    }

    .baseline-delta-bar {
      position: absolute;
      inset-block: 8px;
      border-radius: 3px;
      opacity: 0.32;
    }

    .baseline-score-dot {
      position: absolute;
      inset-block-start: 50%;
      inline-size: 12px;
      block-size: 12px;
      border-radius: 50%;
      border: 2px solid var(--bg-2);
      transform: translate(-50%, -50%);
      z-index: 3;
    }

    .baseline-meta {
      display: flex;
      justify-content: space-between;
      font-size: 11px;
      margin-top: 4px;
      color: var(--text-tertiary);
    }

    .weight-track {
      position: relative;
      block-size: 10px;
      border-radius: 999px;
      background: var(--bg-1);
      border: 1px solid var(--border-subtle);
      overflow: hidden;
    }

    .weight-fill {
      block-size: 100%;
      border-radius: 999px;
    }

    .weight-meta {
      display: flex;
      justify-content: space-between;
      font-size: 11px;
      color: var(--text-tertiary);
      margin-top: 4px;
    }

    .telemetry {
      display: flex;
      flex-direction: column;
      align-items: flex-end;
      font-size: 12px;
      color: var(--text-secondary);
      gap: 2px;
    }

    .telemetry-sub {
      font-size: 11px;
      color: var(--text-quaternary);
    }

    .divergence-strip {
      margin-block-start: 18px;
      padding-top: 14px;
      border-top: 1px solid var(--border-subtle);
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }

    .div-label {
      font-size: 11px;
      font-weight: 600;
      color: var(--text-quaternary);
      margin-inline-end: 4px;
    }

    .div-chip {
      appearance: none;
      border: 1px solid var(--border-primary);
      background: var(--bg-1);
      color: var(--text-secondary);
      font: inherit;
      font-size: 11px;
      padding: 4px 9px;
      border-radius: 6px;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }

    .div-chip:hover {
      border-color: var(--accent);
      color: var(--text-primary);
    }

    .div-chip.decisive {
      border-color: var(--promote-border);
      background: var(--promote-soft);
      color: var(--promote);
    }

    .div-chip.fail {
      border-color: var(--danger-border);
      background: var(--danger-soft);
      color: var(--danger);
    }

    /* Callout Banner */
    .callout {
      padding: 12px 14px;
      border-radius: 8px;
      font-size: 13px;
      border: 1px solid var(--border-primary);
      background: var(--bg-1);
      color: var(--text-secondary);
      margin-block-end: 14px;
    }

    .callout.sleep {
      border-color: var(--sleep-border);
      background: var(--sleep-soft);
      color: var(--text-primary);
    }

    .callout.critic {
      border-color: var(--critic-border);
      background: var(--critic-soft);
      color: var(--text-primary);
    }

    /* Decisive Cases Feed */
    .case-card {
      border: 1px solid var(--border-primary);
      border-radius: 8px;
      background: var(--bg-1);
      margin-block-end: 14px;
      overflow: hidden;
      scroll-margin-top: 64px;
    }

    .case-card:last-child {
      margin-block-end: 0;
    }

    .case-head {
      padding: 10px 14px;
      background: var(--bg-3);
      border-block-end: 1px solid var(--border-subtle);
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
    }

    .case-id {
      font-size: 13px;
      font-weight: 600;
      color: var(--text-primary);
    }

    .case-io {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
      padding: 12px 14px;
      border-block-end: 1px solid var(--border-subtle);
      background: var(--bg-1);
    }

    .io-label {
      font-size: 10px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--text-quaternary);
      margin-bottom: 4px;
    }

    .io-text {
      margin: 0;
      font-size: 12px;
      color: var(--text-secondary);
      white-space: pre-wrap;
      word-break: break-word;
      line-height: 1.5;
    }

    .sbs-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 1px;
      background: var(--border-subtle);
    }

    .sbs-pane {
      background: var(--bg-2);
      padding: 12px 14px;
      display: flex;
      flex-direction: column;
      gap: 8px;
      min-inline-size: 0;
    }

    .sbs-pane.winner {
      background: color-mix(in srgb, var(--promote) 4%, var(--bg-2));
    }

    .sbs-top {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 6px;
    }

    .sbs-name {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 13px;
      font-weight: 600;
    }

    .sbs-reason {
      font-size: 12px;
      color: var(--text-secondary);
      background: var(--bg-1);
      border: 1px solid var(--border-subtle);
      border-radius: 6px;
      padding: 7px 10px;
      line-height: 1.45;
    }

    .sbs-output {
      margin: 0;
      font-family: inherit;
      font-size: 12.5px;
      line-height: 1.55;
      color: var(--text-primary);
      white-space: pre-wrap;
      word-break: break-word;
    }

    /* Section Compression Breakdown */
    .sec-diff-list {
      display: flex;
      flex-direction: column;
      gap: 8px;
      margin-block-end: 14px;
    }

    .sec-diff-row {
      display: grid;
      grid-template-columns: minmax(160px, 1.3fr) 72px minmax(120px, 1fr) 110px;
      gap: 12px;
      align-items: center;
      padding: 8px 10px;
      border-radius: 6px;
      background: var(--bg-1);
      border: 1px solid var(--border-subtle);
      font-size: 12px;
    }

    .sec-diff-heading {
      font-weight: 500;
      color: var(--text-primary);
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .sec-bar-track {
      position: relative;
      block-size: 8px;
      border-radius: 999px;
      background: var(--bg-3);
      overflow: hidden;
    }

    .sec-bar-champ {
      position: absolute;
      inset-block: 0;
      inset-inline-start: 0;
      background: color-mix(in srgb, var(--bare) 45%, transparent);
    }

    .sec-bar-cand {
      position: absolute;
      inset-block: 0;
      inset-inline-start: 0;
      background: var(--promote);
    }

    .sec-bar-cand.expanded {
      background: var(--sleep);
    }

    .diff-box {
      font-family: ui-monospace, SFMono-Regular, "Berkeley Mono", Menlo, monospace;
      font-size: 12px;
      line-height: 1.5;
      overflow-x: auto;
      background: var(--bg-0);
      border-radius: 6px;
      border: 1px solid var(--border-primary);
    }

    .diff-line {
      padding: 2px 12px;
      white-space: pre-wrap;
      word-break: break-word;
      border-inline-start: 2px solid transparent;
    }

    .diff-line.add {
      background: var(--diff-add-bg);
      border-inline-start-color: var(--promote);
    }

    .diff-line.del {
      background: var(--diff-del-bg);
      border-inline-start-color: var(--danger);
    }

    .diff-line.hunk {
      background: var(--diff-hunk-bg);
      color: var(--diff-hunk-text);
      padding-block: 4px;
    }

    /* Critic Sections */
    .critic-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
      gap: 12px;
    }

    .critic-card {
      background: var(--bg-1);
      border: 1px solid var(--border-primary);
      border-radius: 8px;
      padding: 14px;
    }

    .critic-card h3 {
      margin: 0 0 8px;
      font-size: 13px;
      font-weight: 600;
      color: var(--text-primary);
    }

    .critic-list {
      margin: 0;
      padding-inline-start: 16px;
      font-size: 12.5px;
      color: var(--text-secondary);
      display: flex;
      flex-direction: column;
      gap: 6px;
      line-height: 1.5;
    }

    /* Sticky Compact Bottom Action Dock */
    .action-bar {
      position: fixed;
      inset-block-end: 0;
      inset-inline: 0;
      z-index: 25;
      min-block-size: 54px;
      padding: 8px 20px;
      background: color-mix(in srgb, var(--bg-1) 94%, transparent);
      backdrop-filter: blur(12px);
      border-block-start: 1px solid var(--border-primary);
      display: flex;
      align-items: center;
      justify-content: center;
    }

    .action-bar-inner {
      max-inline-size: 1120px;
      inline-size: 100%;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      flex-wrap: wrap;
    }

    .action-dock-left {
      display: flex;
      align-items: center;
      gap: 6px;
      flex-wrap: wrap;
      flex-shrink: 0;
    }

    .action-pill {
      appearance: none;
      border: 1px solid var(--border-primary);
      background: var(--bg-2);
      color: var(--text-tertiary);
      font: inherit;
      font-size: 11.5px;
      font-weight: 500;
      padding: 4px 9px;
      border-radius: 999px;
      cursor: pointer;
      white-space: nowrap;
      display: inline-flex;
      align-items: center;
      gap: 4px;
    }

    .action-pill:hover {
      background: var(--bg-hover);
      color: var(--text-primary);
    }

    .action-pill[aria-pressed="true"] {
      background: var(--accent-soft);
      border-color: var(--accent);
      color: var(--text-primary);
      font-weight: 600;
    }

    .action-pill.is-rec::before {
      content: "★";
      font-size: 10px;
      color: var(--promote);
    }

    .action-cmd-wrap {
      display: flex;
      align-items: center;
      gap: 8px;
      min-inline-size: 180px;
      flex: 1;
    }

    .mode-toggle {
      display: inline-flex;
      border: 1px solid var(--border-primary);
      border-radius: 6px;
      background: var(--bg-2);
      padding: 2px;
      flex-shrink: 0;
    }

    .mode-btn {
      appearance: none;
      border: none;
      background: transparent;
      color: var(--text-quaternary);
      font: inherit;
      font-size: 11px;
      font-weight: 600;
      padding: 3px 8px;
      border-radius: 4px;
      cursor: pointer;
      white-space: nowrap;
    }

    .mode-btn:hover {
      color: var(--text-primary);
    }

    .mode-btn[aria-pressed="true"] {
      background: var(--bg-3);
      color: var(--text-primary);
    }

    .action-cmd {
      font-size: 12px;
      color: var(--text-primary);
      background: var(--bg-2);
      border: 1px solid var(--border-primary);
      border-radius: 6px;
      padding: 5px 10px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      max-inline-size: 100%;
      flex: 1;
    }

    .btn-primary {
      appearance: none;
      border: none;
      background: var(--accent);
      color: #fff;
      font: inherit;
      font-size: 12px;
      font-weight: 600;
      height: 32px;
      padding: 0 14px;
      border-radius: 6px;
      cursor: pointer;
      white-space: nowrap;
      flex-shrink: 0;
    }

    .btn-primary:hover {
      background: var(--accent-hover);
    }

    .empty-state {
      padding: 36px 20px;
      text-align: center;
      color: var(--text-tertiary);
      font-size: 13px;
    }

    @media (max-width: 820px) {
      .pulse-strip {
        display: none;
      }
      .lift-cols-head {
        display: none;
      }
      .lift-row {
        grid-template-columns: 1fr;
        gap: 8px;
        padding-bottom: 12px;
        border-bottom: 1px solid var(--border-subtle);
      }
      .telemetry {
        align-items: flex-start;
      }
      .case-io,
      .sbs-grid {
        grid-template-columns: 1fr;
      }
      .sec-diff-row {
        grid-template-columns: 1fr 70px;
      }
      .sec-bar-track {
        display: none;
      }
    }
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-left" id="topbar-left"></div>
    <div class="topbar-right">
      <div class="pulse-strip" id="pulse-strip"></div>
      <button class="theme-btn" id="theme-toggle" type="button">Light</button>
    </div>
  </header>

  <main class="page" id="app"></main>
  <div id="action-bar-root"></div>

  <script id="walker-data" type="application/json">__WALKER_DATA__</script>
  <script>
    (function () {
      const payload = JSON.parse(document.getElementById("walker-data").textContent);
      const reports = payload.reports || [];
      const rawAssets = payload.assets || [];
      const homeDir = payload.home || "";
      const initialAsset = payload.initial_asset || "";
      const walkerScript = payload.walker_script || "";
      const cliBase = "python3 " + (walkerScript || "scripts/walker.py");

      // Backward compatibility if caller passed reports without assets
      const assets = rawAssets.length > 0 ? rawAssets : deriveAssetsFromReports(reports);

      function deriveAssetsFromReports(reps) {
        const map = new Map();
        reps.forEach((r, idx) => {
          const name = r.asset || "unknown";
          if (!map.has(name)) {
            const p = r.promotion || "";
            const v = r.verdict || "";
            let st = "healthy";
            let rs = v || "Arena 결과만 있다.";
            if (p.startsWith("BLOCKED")) { st = "blocked"; rs = p; }
            else if (p.startsWith("PROMOTE ")) { st = "promote"; rs = p; }
            else if (v.startsWith("SLEEP-TEST WARNING")) { st = "sleep"; rs = v; }
            map.set(name, {
              name,
              kind: "skill",
              description: "",
              north_star: "",
              non_goals: [],
              constraints: {},
              champion_chars: 0,
              champion_lines: 0,
              dev_count: 0,
              holdout_count: 0,
              candidates: [],
              critic: null,
              run_indices: [],
              triage_status: st,
              triage_reason: rs,
            });
          }
          map.get(name).run_indices.push(idx);
        });
        return Array.from(map.values());
      }

      const STATUS_META = {
        blocked: { label: "승격 보류", short: "BLOCKED", tone: "critic" },
        promote: { label: "승격 대기", short: "PROMOTE", tone: "promote" },
        sleep: { label: "대수면 경보", short: "SLEEP-TEST", tone: "sleep" },
        critic: { label: "설계 진단", short: "CRITIC", tone: "critic" },
        blind_spot: { label: "평가셋 공백", short: "BLIND SPOT", tone: "blind" },
        healthy: { label: "안정", short: "EFFECTIVE", tone: "healthy" },
      };

      const CAND_COLOR = {
        champion: "var(--champ)",
        bare: "var(--bare)",
        challenger_a: "var(--chal-a)",
        challenger_b: "var(--chal-b)",
      };

      const CAND_ROLE = {
        champion: "현재 운영 버전",
        bare: "스킬 없는 대조군",
        challenger_a: "점진 개선",
        challenger_b: "제로베이스 재설계",
      };

      let savedCmdMode = "skill";
      try {
        const m = localStorage.getItem("sw-cmd-mode");
        if (m === "cli" || m === "skill") savedCmdMode = m;
      } catch (_) {}

      const state = {
        view: "map",
        activeAsset: "",
        filter: "all",
        runPos: 0,
        compareCand: "",
        diffCand: "",
        cmdMode: savedCmdMode,
        selectedActionKey: "",
      };

      const appEl = document.getElementById("app");
      const topbarLeftEl = document.getElementById("topbar-left");
      const pulseStripEl = document.getElementById("pulse-strip");
      const actionBarRootEl = document.getElementById("action-bar-root");
      const themeToggleBtn = document.getElementById("theme-toggle");

      function el(tag, attrs, text) {
        const node = document.createElement(tag);
        if (attrs) {
          for (const [k, v] of Object.entries(attrs)) {
            if (k === "class") node.className = v;
            else if (v !== undefined && v !== null) node.setAttribute(k, String(v));
          }
        }
        if (text !== undefined && text !== null) node.textContent = String(text);
        return node;
      }

      function colorFor(id) {
        return CAND_COLOR[id] || "var(--critic)";
      }

      function fmtDelta(val, unit, decimals) {
        const d = Number(val || 0);
        const fixed = decimals !== undefined ? d.toFixed(decimals) : String(Math.round(d));
        return (d > 0 ? "+" : "") + fixed + (unit || "");
      }

      function scoreTone(score, passed) {
        if (!passed || score < 70) return "bad";
        if (score >= 85) return "promote";
        return "sleep";
      }

      function fallbackCopyText(text) {
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.setAttribute("readonly", "");
        ta.style.position = "fixed";
        ta.style.insetBlockStart = "0";
        ta.style.insetInlineStart = "0";
        ta.style.opacity = "0";
        ta.style.pointerEvents = "none";
        document.body.appendChild(ta);
        ta.focus();
        ta.select();
        ta.setSelectionRange(0, text.length);
        let ok = false;
        try {
          ok = document.execCommand("copy");
        } catch (_) {
          ok = false;
        }
        document.body.removeChild(ta);
        return ok;
      }

      function copyWithFeedback(btn, text, origLabel) {
        const done = (ok) => {
          btn.textContent = ok ? "복사됨 ✓" : "복사 실패 — 직접 선택";
          setTimeout(() => { btn.textContent = origLabel; }, 1400);
        };
        if (navigator.clipboard && window.isSecureContext) {
          navigator.clipboard.writeText(text).then(
            () => done(true),
            () => done(fallbackCopyText(text))
          );
          return;
        }
        done(fallbackCopyText(text));
      }

      function setTheme(theme) {
        document.documentElement.setAttribute("data-theme", theme);
        themeToggleBtn.textContent = theme === "dark" ? "Light" : "Dark";
        try { localStorage.setItem("sw-theme", theme); } catch (_) {}
      }

      try {
        const saved = localStorage.getItem("sw-theme");
        if (saved === "light" || saved === "dark") setTheme(saved);
        else setTheme("dark");
      } catch (_) {
        setTheme("dark");
      }

      themeToggleBtn.addEventListener("click", () => {
        const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
        setTheme(next);
      });

      function navigateToMap(pushHash) {
        state.view = "map";
        state.activeAsset = "";
        state.runPos = 0;
        state.compareCand = "";
        state.diffCand = "";
        state.selectedActionKey = "";
        if (pushHash !== false && location.hash !== "#map") {
          location.hash = "map";
        }
        render();
        window.scrollTo({ top: 0 });
      }

      function navigateToAsset(name, pushHash) {
        const exists = assets.some(a => a.name === name);
        if (!exists) {
          navigateToMap(pushHash);
          return;
        }
        state.view = "asset";
        state.activeAsset = name;
        state.runPos = 0;
        state.compareCand = "";
        state.diffCand = "";
        state.selectedActionKey = "";
        const targetHash = "#asset/" + encodeURIComponent(name);
        if (pushHash !== false && location.hash !== targetHash) {
          location.hash = targetHash;
        }
        render();
        window.scrollTo({ top: 0 });
      }

      function syncFromHash() {
        const h = location.hash || "";
        if (h.startsWith("#asset/")) {
          const name = decodeURIComponent(h.slice(7));
          navigateToAsset(name, false);
        } else {
          navigateToMap(false);
        }
      }

      window.addEventListener("hashchange", syncFromHash);

      function renderTopbar() {
        topbarLeftEl.textContent = "";
        const brand = el("button", { class: "brand-link", type: "button" });
        brand.appendChild(el("span", { class: "brand-mark" }, "sw"));
        brand.appendChild(el("span", null, "skill-walker"));
        brand.addEventListener("click", () => navigateToMap());
        topbarLeftEl.appendChild(brand);

        topbarLeftEl.appendChild(el("span", { class: "crumb-sep" }, "/"));
        if (state.view === "asset" && state.activeAsset) {
          const mapCrumb = el("button", { class: "crumb-btn", type: "button" }, "생존 지도");
          mapCrumb.addEventListener("click", () => navigateToMap());
          topbarLeftEl.appendChild(mapCrumb);
          topbarLeftEl.appendChild(el("span", { class: "crumb-sep" }, "›"));
          topbarLeftEl.appendChild(el("span", { class: "crumb-current mono" }, state.activeAsset));
        } else {
          topbarLeftEl.appendChild(el("span", { class: "crumb-current" }, "전체 생존 지도"));
        }

        // Compact portfolio pulse counts
        pulseStripEl.textContent = "";
        const counts = { promote: 0, sleep: 0, critic: 0, blind_spot: 0, healthy: 0 };
        assets.forEach(a => {
          counts[a.triage_status] = (counts[a.triage_status] || 0) + 1;
        });
        [
          ["promote", "승격"],
          ["sleep", "대수면"],
          ["critic", "진단"],
          ["blind_spot", "공백"],
        ].forEach(([key, label]) => {
          if (!counts[key]) return;
          const chip = el("span", { class: "pulse-chip" });
          chip.appendChild(el("span", { class: "dot " + key }));
          chip.appendChild(el("span", null, label + " " + counts[key]));
          pulseStripEl.appendChild(chip);
        });
      }

      function setCmdMode(mode) {
        state.cmdMode = mode === "cli" ? "cli" : "skill";
        try { localStorage.setItem("sw-cmd-mode", state.cmdMode); } catch (_) {}
        render();
      }

      function buildActionsForMap() {
        return [
          {
            key: "walk",
            label: "순회 (walk)",
            skill: "/skill-walker 전체 자산 walk 순회 실행해줘",
            cli: cliBase + " walk --cli antigravity",
            tone: "healthy",
            recommended: true,
          },
          {
            key: "radar",
            label: "레이더 (radar)",
            skill: "/skill-walker 최신 radar 패턴 카드 갱신해줘",
            cli: cliBase + " radar --cli antigravity",
            tone: "critic",
            recommended: false,
          },
        ];
      }

      function buildActionsForBrief(asset, rep) {
        const cli = (rep && rep.cli) ? rep.cli : "antigravity";
        const name = asset.name;
        const makeEvolve = (rec) => ({
          key: "evolve",
          label: "진화 (evolve)",
          skill: "/skill-walker " + name + " Track A·B 후보를 evolve로 생성하고 holdout Arena까지 실행해줘",
          cli: cliBase + " evolve " + name + " --cli " + cli + " --run-arena",
          tone: "promote",
          recommended: !!rec,
        });
        const makeArena = (rec) => ({
          key: "arena",
          label: "평가 (arena)",
          skill: "/skill-walker " + name + " holdout Arena 실행해줘",
          cli: cliBase + " arena " + name + " --split holdout --cli " + cli,
          tone: "blind",
          recommended: !!rec,
        });
        const makeCritic = (rec) => ({
          key: "critic",
          label: "설계 진단 (critic)",
          skill: "/skill-walker " + name + " Track C 설계 진단(critic) 실행해줘",
          cli: cliBase + " critic " + name + " --cli " + cli,
          tone: "critic",
          recommended: !!rec,
        });

        if (rep) {
          const pText = rep.promotion || "";
          const vText = rep.verdict || "";
          if (pText.startsWith("BLOCKED")) {
            const cInfo = asset.contract || {};
            const actions = [];
            if (!cInfo.exists) {
              actions.push({
                key: "contract-init",
                label: "계약 초안 생성",
                skill: "/skill-walker " + name + " contract --init 으로 계약 초안을 만들어줘",
                cli: cliBase + " contract " + name + " --init",
                tone: "critic",
                recommended: true,
              });
            } else {
              actions.push({
                key: "contract",
                label: "계약·증거 확인",
                skill: "/skill-walker " + name + " contract 확인해줘",
                cli: cliBase + " contract " + name,
                tone: "critic",
                recommended: true,
              });
              const firstCand = (asset.candidates && asset.candidates[0]) || "challenger_a";
              actions.push({
                key: "verify",
                label: "독립 검증 (" + firstCand + ")",
                skill: "/skill-walker " + name + " " + firstCand + " 독립 검증(verify) 실행해줘",
                cli: cliBase + " verify " + name + " " + firstCand + " --from-arena --cli " + cli,
                tone: "promote",
                recommended: false,
              });
            }
            actions.push(makeArena(false));
            return actions;
          }
          const pm = pText.match(/^PROMOTE\\s+(\\S+)/);
          if (pm) {
            return [
              {
                key: "promote",
                label: "승격(" + pm[1] + ")",
                skill: "/skill-walker " + name + "의 " + pm[1] + " 후보를 promote --apply로 승격 적용해줘",
                cli: cliBase + " promote " + name + " " + pm[1] + " --apply",
                tone: "promote",
                recommended: true,
              },
              makeEvolve(false),
              makeCritic(false),
            ];
          }
          if (vText.startsWith("SLEEP-TEST WARNING")) {
            return [makeEvolve(true), makeCritic(false), makeArena(false)];
          }
          return [makeEvolve(true), makeCritic(false), makeArena(false)];
        }
        return [makeArena(true), makeCritic(false), makeEvolve(false)];
      }

      function renderActionDock(actions) {
        actionBarRootEl.textContent = "";
        if (!actions || actions.length === 0) return;
        const active = actions.find(a => a.key === state.selectedActionKey) || actions[0];
        state.selectedActionKey = active.key;
        const text = state.cmdMode === "cli" ? active.cli : active.skill;

        const bar = el("div", { class: "action-bar" });
        const inner = el("div", { class: "action-bar-inner" });

        const left = el("div", { class: "action-dock-left" });
        actions.forEach(act => {
          const pill = el("button", {
            class: "action-pill" + (act.recommended ? " is-rec" : ""),
            type: "button",
            "aria-pressed": act.key === active.key ? "true" : "false",
          }, act.label);
          pill.addEventListener("click", () => {
            state.selectedActionKey = act.key;
            renderActionDock(actions);
          });
          left.appendChild(pill);
        });
        inner.appendChild(left);

        const cw = el("div", { class: "action-cmd-wrap" });
        const toggle = el("div", { class: "mode-toggle", role: "group", "aria-label": "복사 형식" });
        [["skill", "Skill"], ["cli", "CLI"]].forEach(([mode, label]) => {
          const mb = el("button", {
            class: "mode-btn",
            type: "button",
            "aria-pressed": state.cmdMode === mode ? "true" : "false",
          }, label);
          mb.addEventListener("click", () => setCmdMode(mode));
          toggle.appendChild(mb);
        });
        cw.appendChild(toggle);
        cw.appendChild(el("code", { class: "action-cmd mono", title: text }, text));
        inner.appendChild(cw);

        const btnLabel = state.cmdMode === "cli" ? "CLI 복사" : "프롬프트 복사";
        const btn = el("button", { class: "btn-primary", type: "button" }, btnLabel);
        btn.addEventListener("click", () => copyWithFeedback(btn, text, btnLabel));
        inner.appendChild(btn);

        bar.appendChild(inner);
        actionBarRootEl.appendChild(bar);
      }

      function buildHeadlineForBrief(asset, rep) {
        if (rep) {
          const summaries = rep.summaries || [];
          const byId = Object.fromEntries(summaries.map(s => [s.id, s]));
          const champ = byId.champion;
          const pText = rep.promotion || "";
          const vText = rep.verdict || "";
          if (pText.startsWith("BLOCKED")) {
            return { tone: "critic", badge: "승격 보류 · BLOCKED", headline: "승격 보류 — 필수 요구사항·증거 검증 필요",
                     rationale: pText, focusCand: "" };
          }
          const pm = pText.match(/^PROMOTE\\s+(\\S+)/);
          if (pm && champ && byId[pm[1]]) {
            const w = byId[pm[1]];
            const sd = Number(w.avg_score) - Number(champ.avg_score);
            const pct = champ.prompt_chars > 0 ? Math.round((1 - w.prompt_chars / champ.prompt_chars) * 100) : 0;
            return {
              tone: "promote",
              badge: "승격 · PROMOTE " + w.id,
              headline: w.id + " 승격 추천 — 평균 " + fmtDelta(sd, "점", 1) + (pct > 0 ? ", 규칙 길이 " + pct + "% 축소" : ""),
              rationale: "동일 조건 holdout 평가에서 Champion 대비 파레토 우위를 확보했다. 결정적 케이스와 섹션별 변경 내역을 확인한 뒤 승인한다.",
              focusCand: w.id,
            };
          }
          if (vText.startsWith("SLEEP-TEST WARNING")) {
            return {
              tone: "sleep",
              badge: "대수면 경보 · SLEEP-TEST WARNING",
              headline: "대수면 경보 — Bare와 점수 차이가 없다",
              rationale: "현재 스킬이 모델 기준 과잉 설계됐거나, 평가 케이스가 너무 쉬워 변별력이 없을 수 있다.",
              focusCand: "bare",
            };
          }
          const chals = summaries.filter(s => s.id.startsWith("challenger_"));
          return {
            tone: "healthy",
            badge: "유지 · KEEP champion",
            headline: "현재 Champion 유지 권장",
            rationale: vText || "아직 Champion을 의미 있게 앞선 후보가 없다. 실패 사례가 생기면 dev.yaml에 캡처한다.",
            focusCand: chals.length > 0 ? chals[0].id : (byId.bare ? "bare" : ""),
          };
        }
        if (asset.critic && !["KEEP", "KEEP_SCOPE"].includes(asset.critic.verdict)) {
          return {
            tone: "critic",
            badge: "설계 진단 · " + asset.critic.verdict,
            headline: "설계 진단 결과 — " + asset.critic.verdict + " 권장",
            rationale: asset.critic.verdict_summary || "Track C 설계 진단 리포트를 확인해 계층 정리와 평가셋 보강을 진행한다.",
            focusCand: "",
          };
        }
        return {
          tone: "blind",
          badge: asset.holdout_count === 0 ? "평가셋 공백" : "Arena 미실행",
          headline: asset.holdout_count === 0 ? "평가셋 공백 — holdout 검증이 필요하다" : "아직 Arena 실행 기록이 없다",
          rationale: asset.triage_reason || "아래 권장 명령으로 첫 평가를 시작한다.",
          focusCand: "",
        };
      }

      /* ===================== VIEW 1: SKILL TRIAGE MAP ===================== */
      function buildMiniLiftBlock(asset) {
        const hasRun = asset.run_indices && asset.run_indices.length > 0;
        if (hasRun) {
          const rep = reports[asset.run_indices[0]];
          const summaries = rep.summaries || [];
          const byId = Object.fromEntries(summaries.map(s => [s.id, s]));
          const bare = byId.bare;
          const champ = byId.champion;
          const chals = summaries.filter(s => s.id.startsWith("challenger_"));
          const bestChal = chals.length > 0
            ? [...chals].sort((a, b) => b.avg_score - a.avg_score)[0]
            : null;

          const wrap = el("div", { class: "mini-lift" });
          const top = el("div", { class: "mini-lift-top mono" });
          const bareScore = bare ? Number(bare.avg_score) : null;
          const champScore = champ ? Number(champ.avg_score) : null;

          let leftTxt = "Bare " + (bareScore !== null ? bareScore.toFixed(0) : "-");
          let rightTxt = "";
          if (champScore !== null && bareScore !== null) {
            const lift = champScore - bareScore;
            leftTxt += " → Champ " + champScore.toFixed(1) + " (" + fmtDelta(lift, "", 1) + ")";
          }
          if (bestChal && champ && champ.prompt_chars > 0) {
            const pct = Math.round((1 - (bestChal.prompt_chars || 0) / champ.prompt_chars) * 100);
            rightTxt = bestChal.id + " " + Number(bestChal.avg_score).toFixed(1) + (pct > 0 ? " (-" + pct + "%)" : "");
          } else {
            rightTxt = (rep.split || "holdout") + " · " + (rep.cli || rep.engine || "-");
          }
          top.appendChild(el("span", null, leftTxt));
          top.appendChild(el("span", null, rightTxt));
          wrap.appendChild(top);

          const track = el("div", { class: "mini-lift-track" });
          if (bareScore !== null && champScore !== null) {
            const lo = Math.min(bareScore, champScore);
            const hi = Math.max(bareScore, champScore);
            const span = el("div", {
              class: "mini-lift-span" + (asset.triage_status === "sleep" ? " sleep" : ""),
            });
            span.style.left = Math.max(0, Math.min(100, lo)) + "%";
            span.style.width = Math.max(2, Math.min(100, hi) - Math.max(0, lo)) + "%";
            track.appendChild(span);
          }
          if (bareScore !== null) {
            const tick = el("div", { class: "mini-tick", title: "Bare " + bareScore.toFixed(1) });
            tick.style.left = Math.max(2, Math.min(98, bareScore)) + "%";
            track.appendChild(tick);
          }
          if (champScore !== null) {
            const cm = el("div", { class: "mini-marker champ", title: "Champion " + champScore.toFixed(1) });
            cm.style.left = Math.max(2, Math.min(98, champScore)) + "%";
            track.appendChild(cm);
          }
          if (bestChal) {
            const bs = Number(bestChal.avg_score);
            const bm = el("div", { class: "mini-marker chal", title: bestChal.id + " " + bs.toFixed(1) });
            bm.style.left = Math.max(2, Math.min(98, bs)) + "%";
            track.appendChild(bm);
          }
          wrap.appendChild(track);
          return wrap;
        }

        // No Arena run: show rule size vs max_lines constraint
        const maxLines = Number((asset.constraints && asset.constraints.max_lines) || 200);
        const curLines = Number(asset.champion_lines || 0);
        const ratio = maxLines > 0 ? Math.min(100, Math.round((curLines / maxLines) * 100)) : 0;

        const wrap = el("div", { class: "mini-lift" });
        const top = el("div", { class: "mini-lift-top mono" });
        top.appendChild(el("span", null, "규칙 길이 " + curLines + " / " + maxLines + "줄"));
        top.appendChild(el("span", null, asset.champion_chars ? Number(asset.champion_chars).toLocaleString() + "자" : "-"));
        wrap.appendChild(top);

        const track = el("div", { class: "size-track" });
        const fill = el("div", { class: "size-fill" + (curLines > maxLines ? " over" : "") });
        fill.style.width = ratio + "%";
        track.appendChild(fill);
        wrap.appendChild(track);
        return wrap;
      }

      function renderTriageMap() {
        appEl.className = "page map-page";
        appEl.textContent = "";
        actionBarRootEl.textContent = "";

        const hero = el("section", { class: "map-hero" });
        const hLeft = el("div");
        hLeft.appendChild(el("h1", { class: "map-title" }, "생존 지도"));
        hLeft.appendChild(el("p", { class: "map-sub" },
          "등록된 자산 " + assets.length + "개 · Arena 리포트 " + reports.length + "건 — 카드를 눌러 판결문으로 이동한다."));
        hero.appendChild(hLeft);
        if (homeDir) {
          hero.appendChild(el("div", { class: "home-tag mono", title: homeDir }, homeDir));
        }
        appEl.appendChild(hero);

        // Filter Strip
        const counts = { all: assets.length, promote: 0, sleep: 0, critic: 0, blind_spot: 0, healthy: 0 };
        assets.forEach(a => {
          counts[a.triage_status] = (counts[a.triage_status] || 0) + 1;
        });

        const filterStrip = el("div", { class: "filter-strip", role: "group", "aria-label": "상태 필터" });
        [
          ["all", "전체"],
          ["promote", "승격 대기"],
          ["sleep", "대수면 경보"],
          ["critic", "설계 진단"],
          ["blind_spot", "평가셋 공백"],
          ["healthy", "안정"],
        ].forEach(([key, label]) => {
          if (key !== "all" && !counts[key]) return;
          const btn = el("button", {
            class: "filter-pill",
            type: "button",
            "aria-pressed": state.filter === key ? "true" : "false",
          });
          if (key !== "all") btn.appendChild(el("span", { class: "dot " + key }));
          btn.appendChild(el("span", null, label));
          btn.appendChild(el("span", { class: "pill-count mono" }, String(counts[key] || 0)));
          btn.addEventListener("click", () => {
            state.filter = key;
            render();
          });
          filterStrip.appendChild(btn);
        });
        appEl.appendChild(filterStrip);

        const filtered = state.filter === "all"
          ? assets
          : assets.filter(a => a.triage_status === state.filter);

        if (filtered.length === 0) {
          appEl.appendChild(el("div", { class: "section empty-state" }, "해당 상태의 자산이 없다."));
          return;
        }

        const lanes = [
          {
            title: "지금 결정 필요",
            desc: "승격 승인 또는 대수면 경보 확인",
            statuses: ["promote", "sleep"],
          },
          {
            title: "설계 점검 · 평가셋 보강",
            desc: "Track C 설계 진단 또는 평가셋 공백",
            statuses: ["critic", "blind_spot"],
          },
          {
            title: "안정 운영 중",
            desc: "Champion이 Bare보다 유효하다",
            statuses: ["healthy"],
          },
        ];

        lanes.forEach(lane => {
          const items = filtered.filter(a => lane.statuses.includes(a.triage_status));
          if (items.length === 0) return;

          const sec = el("section", { class: "lane" });
          const head = el("div", { class: "lane-header" });
          head.appendChild(el("h2", { class: "lane-title" }, lane.title));
          head.appendChild(el("span", { class: "badge muted mono" }, String(items.length)));
          head.appendChild(el("span", { class: "lane-desc" }, lane.desc));
          sec.appendChild(head);

          const grid = el("div", { class: "card-grid" });
          items.forEach(asset => {
            const sm = STATUS_META[asset.triage_status] || STATUS_META.healthy;
            const card = el("button", {
              class: "skill-card status-" + sm.tone,
              type: "button",
            });

            const top = el("div", { class: "sc-top" });
            const nameRow = el("div", { class: "sc-name-row" });
            nameRow.appendChild(el("span", { class: "badge " + sm.tone }, sm.label));
            nameRow.appendChild(el("span", { class: "sc-name mono" }, asset.name));
            top.appendChild(nameRow);
            top.appendChild(el("span", { class: "badge muted mono" }, asset.kind || "skill"));
            card.appendChild(top);

            if (asset.description) {
              card.appendChild(el("p", { class: "sc-desc" }, asset.description));
            }
            card.appendChild(el("p", { class: "sc-reason" }, asset.triage_reason || "-"));
            card.appendChild(buildMiniLiftBlock(asset));

            const footer = el("div", { class: "sc-footer mono" });
            const evals = el("div", { class: "sc-evals" });
            evals.appendChild(el("span", null, "dev " + (asset.dev_count || 0)));
            const holdSpan = el("span", {
              class: asset.holdout_count === 0 ? "warn-text" : "",
            }, "holdout " + (asset.holdout_count || 0));
            evals.appendChild(holdSpan);
            if (asset.candidates && asset.candidates.length > 0) {
              evals.appendChild(el("span", null, "후보 " + asset.candidates.length));
            }
            footer.appendChild(evals);
            footer.appendChild(el("span", { class: "sc-cta" }, "판결문 →"));
            card.appendChild(footer);

            card.addEventListener("click", () => navigateToAsset(asset.name));
            grid.appendChild(card);
          });

          sec.appendChild(grid);
          appEl.appendChild(sec);
        });

        renderActionDock(buildActionsForMap());
      }

      /* ===================== VIEW 2: 1-PAGE DECISION BRIEF ===================== */
      function renderLiftWeightPanel(rep, summaries, caseIds, detailMap) {
        const sec = el("section", { class: "section" });
        const head = el("div", { class: "section-head" });
        head.appendChild(el("h2", { class: "section-title" }, "Bare 대비 점수 및 규칙 길이"));
        const pricing = rep.pricing || { input_per_1m: 3, output_per_1m: 15 };
        head.appendChild(el("span", { class: "section-hint mono" },
          "모델: " + (rep.model || "-") + " · 입력 $" + pricing.input_per_1m + " / 출력 $" + pricing.output_per_1m + " per 1M"));
        sec.appendChild(head);

        const body = el("div", { class: "section-body" });
        const byId = Object.fromEntries(summaries.map(s => [s.id, s]));
        const bare = byId.bare;
        const champ = byId.champion;
        const bareScore = bare ? Number(bare.avg_score || 0) : 0;
        const champChars = champ ? Number(champ.prompt_chars || 0) : 0;
        const maxChars = Math.max(100, ...summaries.map(s => Number(s.prompt_chars || 0)));

        const ordered = [...summaries].sort((a, b) => {
          const order = { champion: 0, challenger_a: 1, challenger_b: 2, bare: 3 };
          return (order[a.id] ?? 9) - (order[b.id] ?? 9);
        });

        const matrix = el("div", { class: "lift-matrix" });
        const colsHead = el("div", { class: "lift-cols-head" });
        ["후보", "Bare 대비 점수 (0–100)", "규칙 길이(자)", "통과 · 비용 · 지연"].forEach(t => {
          colsHead.appendChild(el("span", null, t));
        });
        matrix.appendChild(colsHead);

        ordered.forEach(s => {
          const row = el("div", { class: "lift-row" });

          // Col 1: Candidate name
          const cName = el("div", { class: "lift-cand" });
          const dot = el("span", { class: "dot" });
          dot.style.background = colorFor(s.id);
          cName.appendChild(dot);
          const nameWrap = el("div");
          nameWrap.appendChild(el("div", { class: "mono" }, s.id));
          if (CAND_ROLE[s.id]) nameWrap.appendChild(el("div", { class: "lift-cand-role" }, CAND_ROLE[s.id]));
          cName.appendChild(nameWrap);
          row.appendChild(cName);

          // Col 2: Baseline track
          const scCol = el("div");
          const score = Number(s.avg_score || 0);
          const track = el("div", { class: "baseline-track" });
          if (bare) {
            const ref = el("div", { class: "baseline-ref", title: "Bare: " + bareScore.toFixed(1) + "점" });
            ref.style.left = Math.max(2, Math.min(98, bareScore)) + "%";
            track.appendChild(ref);

            if (s.id !== "bare") {
              const bar = el("div", { class: "baseline-delta-bar" });
              const lo = Math.min(bareScore, score);
              const hi = Math.max(bareScore, score);
              bar.style.left = Math.max(0, Math.min(100, lo)) + "%";
              bar.style.width = Math.max(1.5, hi - lo) + "%";
              bar.style.background = score >= bareScore ? "var(--promote)" : "var(--danger)";
              track.appendChild(bar);
            }
          }
          const sDot = el("div", { class: "baseline-score-dot" });
          sDot.style.left = Math.max(2, Math.min(98, score)) + "%";
          sDot.style.background = colorFor(s.id);
          track.appendChild(sDot);
          scCol.appendChild(track);

          const bMeta = el("div", { class: "baseline-meta mono" });
          bMeta.appendChild(el("span", null, score.toFixed(1) + "점"));
          if (bare && s.id !== "bare") {
            const lift = score - bareScore;
            bMeta.appendChild(el("span", {
              style: "color:" + (lift > 0 ? "var(--promote)" : (lift < 0 ? "var(--danger)" : "var(--sleep)")),
            }, "vs Bare " + fmtDelta(lift, "점", 1)));
          } else if (s.id === "bare") {
            bMeta.appendChild(el("span", null, "기준선 (0.0)"));
          }
          scCol.appendChild(bMeta);
          row.appendChild(scCol);

          // Col 3: Rule Weight
          const wCol = el("div");
          const chars = Number(s.prompt_chars || 0);
          const wTrack = el("div", { class: "weight-track" });
          const wFill = el("div", { class: "weight-fill" });
          wFill.style.width = (chars === 0 ? 0 : Math.max(3, Math.round((chars / maxChars) * 100))) + "%";
          wFill.style.background = colorFor(s.id);
          wTrack.appendChild(wFill);
          wCol.appendChild(wTrack);

          const wMeta = el("div", { class: "weight-meta mono" });
          wMeta.appendChild(el("span", null, chars.toLocaleString() + "자"));
          if (s.id !== "champion" && champChars > 0) {
            const pct = Math.round(((chars - champChars) / champChars) * 100);
            wMeta.appendChild(el("span", {
              style: pct < 0 ? "color:var(--promote)" : "",
            }, (pct > 0 ? "+" : "") + pct + "%"));
          }
          wCol.appendChild(wMeta);
          row.appendChild(wCol);

          // Col 4: Compact telemetry
          const tel = el("div", { class: "telemetry mono" });
          tel.appendChild(el("div", null, "통과 " + (s.passed || 0) + "/" + (s.total || 0)));
          const costStr = s.est_cost_per_1k !== undefined ? "$" + Number(s.est_cost_per_1k).toFixed(2) + "/1K" : "-";
          tel.appendChild(el("div", { class: "telemetry-sub" }, costStr + " · " + Number(s.avg_latency || 0).toFixed(1) + "s"));
          row.appendChild(tel);

          matrix.appendChild(row);
        });

        body.appendChild(matrix);

        // Case Divergence Strip
        if (caseIds.length > 0) {
          const strip = el("div", { class: "divergence-strip" });
          strip.appendChild(el("span", { class: "div-label" }, "케이스 바로가기"));
          caseIds.forEach(cid => {
            const scores = ordered.map(s => detailMap[cid + "::" + s.id]).filter(Boolean);
            const hasFail = scores.some(d => !d.pass);
            const vals = scores.map(d => Number(d.score || 0));
            const spread = vals.length > 1 ? Math.max(...vals) - Math.min(...vals) : 0;
            const cls = "div-chip mono" + (hasFail ? " fail" : (spread > 0 ? " decisive" : ""));
            const chip = el("button", { class: cls, type: "button" });
            chip.appendChild(el("span", null, cid));
            chip.appendChild(el("span", null, hasFail ? "FAIL" : (spread > 0 ? "Δ" + spread : "동점")));
            chip.addEventListener("click", () => {
              const target = document.getElementById("case-" + cid);
              if (!target) return;
              const parentDetails = target.closest("details");
              if (parentDetails) parentDetails.open = true;
              target.scrollIntoView({ behavior: "smooth", block: "start" });
            });
            strip.appendChild(chip);
          });
          body.appendChild(strip);
        }

        sec.appendChild(body);
        return sec;
      }

      function buildCaseCard(cid, champD, candD, compareCand) {
        const card = el("article", { class: "case-card", id: "case-" + cid });
        const head = el("div", { class: "case-head" });
        head.appendChild(el("span", { class: "case-id mono" }, cid));

        const badges = el("div", { style: "display:flex;gap:6px;flex-wrap:wrap;align-items:center;" });
        if (champD && candD) {
          const diff = Number(candD.score) - Number(champD.score);
          const dTone = diff > 0 ? "promote" : (diff < 0 ? "bad" : "muted");
          badges.appendChild(el("span", { class: "badge " + dTone + " mono" },
            compareCand + " " + fmtDelta(diff, "점", 0) + " vs champion"));
        }
        card.appendChild(head);
        head.appendChild(badges);

        const src = champD || candD;
        if (src && (src.input || src.expected)) {
          const io = el("div", { class: "case-io" });
          const inBox = el("div");
          inBox.appendChild(el("div", { class: "io-label" }, "입력"));
          inBox.appendChild(el("p", { class: "io-text" }, src.input || "-"));
          io.appendChild(inBox);

          const exBox = el("div");
          exBox.appendChild(el("div", { class: "io-label" }, "기대 결과"));
          exBox.appendChild(el("p", { class: "io-text" }, src.expected || "-"));
          io.appendChild(exBox);
          card.appendChild(io);
        }

        const sbs = el("div", { class: "sbs-grid" });
        function makePane(label, d, isWinner) {
          const pane = el("div", { class: "sbs-pane" + (isWinner ? " winner" : "") });
          const top = el("div", { class: "sbs-top" });
          const nm = el("span", { class: "sbs-name mono" });
          const dot = el("span", { class: "dot" });
          dot.style.background = colorFor(label);
          nm.appendChild(dot);
          nm.appendChild(document.createTextNode(label));
          top.appendChild(nm);

          if (d) {
            top.appendChild(el("span", { class: "badge " + scoreTone(d.score, d.pass) + " mono" },
              d.score + (d.pass ? " PASS" : " FAIL")));
            pane.appendChild(top);
            pane.appendChild(el("div", { class: "sbs-reason" }, "채점 사유: " + (d.reason || "-")));
            pane.appendChild(el("pre", { class: "sbs-output" }, d.output || ""));
          } else {
            pane.appendChild(top);
            pane.appendChild(el("div", { class: "empty-state" }, "결과 없음"));
          }
          return pane;
        }

        const champScore = champD ? Number(champD.score) : -1;
        const candScore = candD ? Number(candD.score) : -1;
        sbs.appendChild(makePane("champion", champD, champScore > candScore));
        sbs.appendChild(makePane(compareCand, candD, candScore > champScore));
        card.appendChild(sbs);
        return card;
      }

      function renderDecisiveCases(rep, caseIds, candIds, detailMap, defaultCand) {
        const nonChamp = candIds.filter(c => c !== "champion");
        if (caseIds.length === 0 || nonChamp.length === 0) return null;
        if (!nonChamp.includes(state.compareCand)) state.compareCand = nonChamp.includes(defaultCand) ? defaultCand : nonChamp[0];

        const sec = el("section", { class: "section" });
        const head = el("div", { class: "section-head" });
        head.appendChild(el("h2", { class: "section-title" }, "결정적 케이스 비교"));

        const switcher = el("div", { class: "run-switcher" });
        switcher.appendChild(el("span", { class: "section-hint", style: "align-self:center;" }, "champion vs"));
        nonChamp.forEach(c => {
          const btn = el("button", {
            class: "pill-btn mono",
            type: "button",
            "aria-pressed": c === state.compareCand ? "true" : "false",
          }, c);
          btn.addEventListener("click", () => {
            state.compareCand = c;
            render();
          });
          switcher.appendChild(btn);
        });
        head.appendChild(switcher);
        sec.appendChild(head);

        const body = el("div", { class: "section-body" });
        const decisive = [];
        const tied = [];
        caseIds.forEach(cid => {
          const cD = detailMap[cid + "::champion"];
          const oD = detailMap[cid + "::" + state.compareCand];
          const isDecisive = !cD || !oD || cD.score !== oD.score || !cD.pass || !oD.pass;
          if (isDecisive) decisive.push(cid);
          else tied.push(cid);
        });

        if (decisive.length === 0) {
          body.appendChild(el("div", { class: "callout sleep" },
            "모든 케이스(" + tied.length + "건)가 Champion과 " + state.compareCand + " 사이에서 동점이다. 평가셋 변별력이 낮아졌거나 스킬이 과잉 설계됐을 수 있다."));
        } else {
          decisive.forEach(cid => {
            body.appendChild(buildCaseCard(cid, detailMap[cid + "::champion"], detailMap[cid + "::" + state.compareCand], state.compareCand));
          });
        }

        if (tied.length > 0) {
          const details = el("details", { class: "disclosure", style: decisive.length > 0 ? "margin-top:16px;" : "" });
          details.appendChild(el("summary", null, "동점 통과 케이스 " + tied.length + "건 보기 (" + tied.join(", ") + ")"));
          const dBody = el("div", { class: "disclosure-body" });
          tied.forEach(cid => {
            dBody.appendChild(buildCaseCard(cid, detailMap[cid + "::champion"], detailMap[cid + "::" + state.compareCand], state.compareCand));
          });
          details.appendChild(dBody);
          body.appendChild(details);
        }

        sec.appendChild(body);
        return sec;
      }

      function renderRuleDiff(rep) {
        const diffs = rep.diffs || {};
        const secDiffs = rep.section_diffs || {};
        const entries = Object.keys(diffs).filter(k => Array.isArray(diffs[k]) && diffs[k].length > 0);
        if (entries.length === 0) return null;
        if (!entries.includes(state.diffCand)) state.diffCand = entries[0];

        const sec = el("section", { class: "section" });
        const head = el("div", { class: "section-head" });
        head.appendChild(el("h2", { class: "section-title" }, "규칙 변경 내역"));

        const switcher = el("div", { class: "run-switcher" });
        entries.forEach(cid => {
          const btn = el("button", {
            class: "pill-btn mono",
            type: "button",
            "aria-pressed": cid === state.diffCand ? "true" : "false",
          }, "champion → " + cid);
          btn.addEventListener("click", () => {
            state.diffCand = cid;
            render();
          });
          switcher.appendChild(btn);
        });
        head.appendChild(switcher);
        sec.appendChild(head);

        const body = el("div", { class: "section-body" });
        const sList = secDiffs[state.diffCand] || [];
        if (sList.length > 0) {
          const maxLen = Math.max(100, ...sList.map(x => Math.max(x.champ_chars || 0, x.cand_chars || 0)));
          const statusLabel = {
            removed: ["삭제", "bad"],
            added: ["추가", "healthy"],
            compressed: ["압축", "promote"],
            expanded: ["확장", "sleep"],
            unchanged: ["유지", "muted"],
          };
          const listWrap = el("div", { class: "sec-diff-list" });
          sList.forEach(item => {
            const row = el("div", { class: "sec-diff-row" });
            row.appendChild(el("div", { class: "sec-diff-heading", title: item.heading }, item.heading));
            const [lbl, tone] = statusLabel[item.status] || ["유지", "muted"];
            row.appendChild(el("span", { class: "badge " + tone }, lbl));

            const barTrack = el("div", { class: "sec-bar-track" });
            const cBar = el("div", { class: "sec-bar-champ" });
            cBar.style.width = Math.round(((item.champ_chars || 0) / maxLen) * 100) + "%";
            barTrack.appendChild(cBar);
            const nBar = el("div", { class: "sec-bar-cand" + (item.status === "expanded" || item.status === "added" ? " expanded" : "") });
            nBar.style.width = Math.round(((item.cand_chars || 0) / maxLen) * 100) + "%";
            barTrack.appendChild(nBar);
            row.appendChild(barTrack);

            row.appendChild(el("div", {
              class: "mono",
              style: "text-align:right;color:" + (item.delta_chars < 0 ? "var(--promote)" : (item.delta_chars > 0 ? "var(--sleep)" : "var(--text-quaternary)")),
            }, fmtDelta(item.delta_chars, "자", 0)));
            listWrap.appendChild(row);
          });
          body.appendChild(listWrap);
        }

        const lines = diffs[state.diffCand] || [];
        let adds = 0, dels = 0;
        lines.forEach(l => {
          if (l.startsWith("+") && !l.startsWith("+++")) adds++;
          else if (l.startsWith("-") && !l.startsWith("---")) dels++;
        });
        const details = el("details", { class: "disclosure" });
        details.appendChild(el("summary", { class: "mono" }, "전체 변경 내역 보기 (+" + adds + " / -" + dels + "줄)"));
        const dBody = el("div", { class: "disclosure-body" });
        const box = el("div", { class: "diff-box" });
        lines.forEach(line => {
          let cls = "diff-line";
          if (line.startsWith("+") && !line.startsWith("+++")) cls += " add";
          else if (line.startsWith("-") && !line.startsWith("---")) cls += " del";
          else if (line.startsWith("@@")) cls += " hunk";
          box.appendChild(el("div", { class: cls }, line));
        });
        dBody.appendChild(box);
        details.appendChild(dBody);
        body.appendChild(details);

        sec.appendChild(body);
        return sec;
      }

      function renderCriticAndHealth(asset, hasRun) {
        const critic = asset.critic;
        if (!critic && hasRun && asset.holdout_count > 0) return null;

        const sec = el("section", { class: "section" });
        const head = el("div", { class: "section-head" });
        head.appendChild(el("h2", { class: "section-title" }, critic ? "Track C 설계 진단" : "평가셋 상태 및 다음 단계"));
        if (critic) {
          head.appendChild(el("span", { class: "badge critic mono" }, critic.verdict + " · " + critic.date));
        } else {
          head.appendChild(el("span", { class: "badge blind mono" }, "dev " + asset.dev_count + " · holdout " + asset.holdout_count));
        }
        sec.appendChild(head);

        const body = el("div", { class: "section-body" });
        if (critic) {
          if (critic.verdict_summary) {
            body.appendChild(el("div", { class: "callout critic" }, critic.verdict_summary));
          }
          if (critic.sections && critic.sections.length > 0) {
            const grid = el("div", { class: "critic-grid" });
            critic.sections.forEach(cs => {
              const card = el("div", { class: "critic-card" });
              card.appendChild(el("h3", null, cs.title));
              const ul = el("ul", { class: "critic-list" });
              (cs.items || []).forEach(item => {
                ul.appendChild(el("li", null, item));
              });
              card.appendChild(ul);
              grid.appendChild(card);
            });
            body.appendChild(grid);
          }
        } else {
          const msgs = [];
          if (asset.holdout_count === 0) {
            msgs.push("holdout.yaml이 비어 있어 승격·과적합 여부를 객관적으로 판정할 수 없다.");
          }
          if (!hasRun) {
            msgs.push("아직 Arena 실행 기록이 없다. Bare(스킬 없는 순정 모델)를 포함한 첫 holdout 평가를 실행해 스킬 유지 가치를 확인한다.");
          }
          body.appendChild(el("div", { class: "callout" }, msgs.join(" ")));
          body.appendChild(el("div", { class: "mono", style: "font-size:12px;color:var(--text-tertiary);" },
            "경로: " + (asset.source_path || "-") + " · 길이: " + (asset.champion_lines || 0) + "줄 / " + (asset.champion_chars || 0).toLocaleString() + "자"));
        }

        sec.appendChild(body);
        return sec;
      }

      function renderPromotionGatesPanel(asset, rep, summaries, details) {
        const sec = el("section", { class: "panel" });
        const head = el("div", { class: "panel-head" });
        head.appendChild(el("h2", { class: "panel-title" }, "승격 게이트 · 동일 예산 · 산출물 증거 (P0)"));
        const cInfo = asset.contract || {};
        const cTone = cInfo.approved ? "promote" : (cInfo.exists ? "sleep" : "blind");
        const cLabel = cInfo.approved
          ? "계약 승인됨 (" + (cInfo.requirement_count || 0) + "개)"
          : (cInfo.exists ? "계약 미승인 (" + (cInfo.requirement_count || 0) + "개)" : "계약 미등록");
        head.appendChild(el("span", { class: "badge " + cTone }, cLabel));
        sec.appendChild(head);

        const gates = (rep && rep.promotion_gates) ? rep.promotion_gates : null;
        if (gates && Object.keys(gates).length > 0) {
          Object.entries(gates).forEach(([cid, gate]) => {
            const gStatus = String(gate.status || "UNVERIFIED");
            const gTone = gate.eligible ? "promote" : (gStatus === "FAIL" ? "danger" : "sleep");
            const row = el("div", { class: "guardrail-strip", style: "margin-bottom:10px;" });
            const top = el("div", { class: "guardrail-line", style: "display:flex;align-items:center;gap:8px;flex-wrap:wrap;" });
            top.appendChild(el("strong", { class: "mono" }, cid));
            top.appendChild(el("span", { class: "badge " + gTone }, gStatus + (gate.eligible ? " · 승격 가능" : " · 승격 차단")));
            const reasons = Array.isArray(gate.reasons) ? gate.reasons : [];
            if (reasons.length > 0) {
              top.appendChild(el("span", { style: "color:var(--text-secondary);font-size:13px;" }, reasons.join(" · ")));
            }
            row.appendChild(top);

            const reqs = Array.isArray(gate.requirements) ? gate.requirements : [];
            if (reqs.length > 0) {
              const det = el("details", { class: "disclosure subtle" });
              det.appendChild(el("summary", null, "요구사항 검증 내역 " + reqs.length + "개 보기"));
              const body = el("div", { class: "disclosure-body" });
              const ul = el("ul", { class: "non-goal-list" });
              reqs.forEach(r => {
                const li = el("li", null);
                const rTone = r.status === "PASS" ? "promote" : (r.status === "FAIL" ? "danger" : "sleep");
                li.appendChild(el("span", { class: "badge " + rTone + " mono", style: "margin-right:6px;" }, r.status || "UNVERIFIED"));
                li.appendChild(el("strong", { class: "mono", style: "margin-right:6px;" }, r.id || "-"));
                li.appendChild(document.createTextNode(r.reason || ""));
                ul.appendChild(li);
              });
              body.appendChild(ul);
              det.appendChild(body);
              row.appendChild(det);
            }
            sec.appendChild(row);
          });
        } else {
          sec.appendChild(el("p", { style: "color:var(--text-tertiary);font-size:13px;margin:0 0 10px 0;" },
            "이 리포트에는 promotion_gates 기록이 없다 (레거시 또는 계약 미검증 리포트)."));
        }

        // Budget verification summary per candidate
        const budgetRows = (summaries || []).filter(s => s && s.id !== "bare");
        if (budgetRows.length > 0) {
          const bRow = el("div", { style: "display:flex;gap:8px;flex-wrap:wrap;margin-top:8px;" });
          budgetRows.forEach(s => {
            const ok = s.budget_verified === true;
            const badge = el("span", { class: "badge " + (ok ? "promote" : "sleep") + " mono" },
              s.id + ": " + (ok ? "예산 검증됨" : "예산 미검증(진단용)"));
            bRow.appendChild(badge);
          });
          sec.appendChild(bRow);
        }

        // Generated artifacts evidence list
        const artifactList = [];
        const seenArt = new Set();
        (details || []).forEach(d => {
          const arts = d && d.artifacts;
          if (!arts || typeof arts !== "object") return;
          Object.entries(arts).forEach(([aname, rec]) => {
            if (!rec || typeof rec !== "object") return;
            const key = (d.candidate || "") + "::" + aname + "::" + (rec.sha256 || "");
            if (seenArt.has(key)) return;
            seenArt.add(key);
            artifactList.push({
              candidate: d.candidate || "-",
              case_id: d.case_id || "-",
              name: aname,
              size: rec.size || 0,
              sha256: String(rec.sha256 || "").slice(0, 12),
              path: rec.path || "",
            });
          });
        });
        if (artifactList.length > 0) {
          const det = el("details", { class: "disclosure subtle", style: "margin-top:10px;" });
          det.appendChild(el("summary", null, "생성 산출물 증거(artifacts) " + artifactList.length + "개 보기"));
          const body = el("div", { class: "disclosure-body" });
          const ul = el("ul", { class: "non-goal-list mono" });
          artifactList.forEach(a => {
            ul.appendChild(el("li", null,
              "[" + a.candidate + " / " + a.case_id + "] " + a.name + " (" + a.size + "B, sha256:" + a.sha256 + "...) — " + a.path));
          });
          body.appendChild(ul);
          det.appendChild(body);
          sec.appendChild(det);
        }

        return sec;
      }

      function renderDecisionBrief() {
        appEl.className = "page";
        appEl.textContent = "";

        const asset = assets.find(a => a.name === state.activeAsset);
        if (!asset) {
          navigateToMap();
          return;
        }

        const runIndices = asset.run_indices || [];
        if (state.runPos >= runIndices.length) state.runPos = 0;
        const rep = runIndices.length > 0 ? reports[runIndices[state.runPos]] : null;
        const decision = buildHeadlineForBrief(asset, rep);
        const actions = buildActionsForBrief(asset, rep);

        // Hero
        const hero = el("header", { class: "brief-hero" });
        const back = el("button", { class: "back-link", type: "button" }, "← 생존 지도");
        back.addEventListener("click", () => navigateToMap());
        hero.appendChild(back);

        const topRow = el("div", { class: "brief-top-row" });
        const ey = el("div", { class: "brief-eyebrow" });
        ey.appendChild(el("span", { class: "badge " + decision.tone }, decision.badge));
        ey.appendChild(el("span", { class: "badge muted mono" }, asset.kind || "skill"));
        ey.appendChild(el("span", { class: "mono" }, "dev " + (asset.dev_count || 0) + " · holdout " + (asset.holdout_count || 0)));
        if (rep) {
          ey.appendChild(el("span", { class: "mono" }, (rep.split || "-") + " · " + (rep.cli || rep.engine || "-") + " · " + (rep.updated_at || "")));
        }
        topRow.appendChild(ey);

        if (runIndices.length > 1) {
          const rs = el("div", { class: "run-switcher" });
          runIndices.forEach((ri, pos) => {
            const rr = reports[ri];
            const btn = el("button", {
              class: "pill-btn mono",
              type: "button",
              "aria-pressed": pos === state.runPos ? "true" : "false",
            }, (rr.split || "-") + " · " + (rr.cli || rr.engine || "-"));
            btn.addEventListener("click", () => {
              state.runPos = pos;
              state.compareCand = "";
              state.diffCand = "";
              render();
            });
            rs.appendChild(btn);
          });
          topRow.appendChild(rs);
        }
        hero.appendChild(topRow);
        hero.appendChild(el("h1", { class: "brief-headline" }, decision.headline));
        hero.appendChild(el("p", { class: "brief-rationale" }, decision.rationale));

        if (asset.north_star || (asset.non_goals && asset.non_goals.length > 0)) {
          const g = el("div", { class: "guardrail-strip" });
          if (asset.north_star) {
            const line = el("div", { class: "guardrail-line" });
            line.appendChild(el("span", { class: "guardrail-label" }, "핵심 의도"));
            line.appendChild(document.createTextNode(asset.north_star));
            g.appendChild(line);
          }
          if (asset.non_goals && asset.non_goals.length > 0) {
            const det = el("details", { class: "disclosure subtle" });
            det.appendChild(el("summary", null, "금지 방향 " + asset.non_goals.length + "개 보기"));
            const body = el("div", { class: "disclosure-body" });
            const ul = el("ul", { class: "non-goal-list" });
            asset.non_goals.forEach(ng => ul.appendChild(el("li", null, ng)));
            body.appendChild(ul);
            det.appendChild(body);
            g.appendChild(det);
          }
          hero.appendChild(g);
        }

        appEl.appendChild(hero);

        if (rep) {
          const summaries = rep.summaries || [];
          const details = rep.details || [];
          const caseIds = [];
          details.forEach(d => {
            if (!caseIds.includes(d.case_id)) caseIds.push(d.case_id);
          });
          const candIds = summaries.map(s => s.id);
          const detailMap = {};
          details.forEach(d => { detailMap[d.case_id + "::" + d.candidate] = d; });

          appEl.appendChild(renderLiftWeightPanel(rep, summaries, caseIds, detailMap));
          appEl.appendChild(renderPromotionGatesPanel(asset, rep, summaries, details));

          const casesSec = renderDecisiveCases(rep, caseIds, candIds, detailMap, decision.focusCand);
          if (casesSec) appEl.appendChild(casesSec);

          const diffSec = renderRuleDiff(rep);
          if (diffSec) appEl.appendChild(diffSec);
        }

        const criticSec = renderCriticAndHealth(asset, !!rep);
        if (criticSec) appEl.appendChild(criticSec);

        // Sticky Compact Bottom Action Dock (Skill-first multi-action)
        renderActionDock(actions);
      }

      function render() {
        renderTopbar();
        if (state.view === "asset" && state.activeAsset) {
          renderDecisionBrief();
        } else {
          renderTriageMap();
        }
      }

      // Initial route priority: explicit hash > initial_asset from CLI > Triage Map
      if (location.hash && location.hash.startsWith("#asset/")) {
        syncFromHash();
      } else if (initialAsset && assets.some(a => a.name === initialAsset)) {
        navigateToAsset(initialAsset, true);
      } else {
        navigateToMap(false);
      }
    })();
  </script>
</body>
</html>
"""


def build_dashboard_html(
    reports: list[dict[str, Any]],
    home_dir: Path,
    assets: list[dict[str, Any]] | None = None,
    initial_asset: str = "",
    walker_script: str = "",
) -> str:
    """Render a single-file interactive HTML dashboard (Triage Map + 1-Page Decision Brief)."""
    data_json = _safe_json_for_script(
        {
            "home": str(home_dir),
            "initial_asset": initial_asset,
            "walker_script": walker_script,
            "assets": assets if assets is not None else [],
            "reports": reports,
        }
    )
    return _HTML_TEMPLATE.replace("__WALKER_DATA__", data_json)
