# skill-walker

**English** | [한국어](README.ko.md)

> don't sleep. use skill-walker.

**A local-first maintenance, pruning, and contract-gated evaluation harness for AI agent skills (`SKILL.md`) and rules.**

As base models improve, long instructions written to patch yesterday's model weaknesses quietly turn into dead weight—burning always-on context tokens, colliding on triggers, and slowing agents down. Yet your **problem definition** and **evaluation criteria** stay valuable across model generations.

`skill-walker` continuously audits your local and project skill portfolio, benchmarks every skill against a **no-skill baseline (`Bare`)**, detects trigger collisions, duplicate drift, and unused skills from local logs, and only promotes changes after passing isolated holdout + contract checks and human diff approval.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/architecture-dark.png">
  <img alt="skill-walker Auto Pipeline architecture diagram" src="docs/architecture-light.png">
</picture>

## Quickstart (30 seconds, zero dependencies)

Requires **Python 3.10+** (standard library only — no `pip install` needed).

```bash
git clone https://github.com/<owner>/skill-walker.git
cd skill-walker

# 1. Instant zero-config portfolio health check (0 LLM calls)
#    Finds unregistered skills, trigger collisions, duplicate drift, bloat, and 30d unused skills
python3 scripts/walker.py discover

# 2. Verify your environment (Python, CLIs, data home, skill dirs, local logs)
python3 scripts/walker.py doctor

# 3. Initialize personal data home (~/.skill-walker/) and generate your briefing
python3 scripts/walker.py setup
python3 scripts/walker.py discover --register
python3 scripts/walker.py view --print
```

### Supported CLIs & Skill Paths
- **Auto-detected host CLI (`default_cli: auto`)**: Automatically uses `claude` inside Claude Code, `codex` inside Codex, and `antigravity` inside Antigravity. Outside an agent host, falls back to `fallback_cli` in `walker.yaml` or the first installed CLI (`claude → codex → agy`).
- **Discovered paths**: `~/.agents/skills`, `~/.claude/skills`, `~/.codex/skills`, `~/.gemini/skills`, `~/.cursor/rules` (plus project-local `.agents/skills`, `.claude/skills`, `.codex/skills`, `.cursor/rules` with `--project`).

---

## Why `skill-walker`?

| Tool Category | Examples | What `skill-walker` adds |
| :--- | :--- | :--- |
| **Skill linters** | `cclint`, `agent-skill-linter` | Goes beyond syntax checks: runs **no-skill (`Bare`) baseline evals** to recommend pruning/retiring obsolete skills |
| **Prompt eval CLIs** | `Promptfoo` | Built specifically for `SKILL.md` bundles: **holdout isolation**, **behavior contracts (`requirements.json`)**, **SHA-256 bundle binding**, and **automatic Track A/B evolution** |
| **Skill authors** | `skill-creator` | `skill-creator` builds or edits 1 skill; `skill-walker` governs your **entire portfolio**, tracks **local session usage**, and gates promotions via a single `BRIEFING.md` |

---

## Core Features

1. **Zero-Config Portfolio Diagnostics & CI Gate (`discover`, `discover --ci`)**
   - Scans local and project skill/rule folders for **trigger collisions** (EN/KO aware), **cross-CLI duplicate drift**, **always-on description token cost**, **bloated bodies**, and **30-day unused skills** (read-only scan of Antigravity, Claude, and Codex session logs).
   - `--ci` runs deterministically with **0 LLM calls** and exits with code `2` on high-severity collisions, diverged duplicates, missing sources, or token-budget overruns. See [docs/ci-workflow.example.yml](docs/ci-workflow.example.yml).
2. **No-Skill Baseline Pruning (`Bare` comparison)**
   - Every `arena` run evaluates a no-skill baseline alongside your current skill. When the base model matches your skill, `skill-walker` recommends trimming or retiring it instead of piling on more rules.
3. **Anti-Overfitting & Contract-Gated Promotion**
   - Evolution agents can never read or edit `evals/holdout.yaml`.
   - `promote` is a read-only unified diff preview by default; `promote --apply` backs up the current skill automatically and blocks promotion if required behavior contracts, input hashes, or measured token/turn budgets fail.
4. **Single Briefing Workflow (`BRIEFING.md`)**
   - Both humans and agents read `~/.skill-walker/reports/BRIEFING.md`, featuring an at-a-glance savings summary, prioritized action items, and per-asset drilldowns.

---

## Key Commands

```bash
# Check environment readiness
python3 scripts/walker.py doctor

# Portfolio health check (local + project) and CI gate
python3 scripts/walker.py discover --project
python3 scripts/walker.py discover --project --ci --max-desc-tokens 1500

# Register discovered skills and run periodic portfolio walk
python3 scripts/walker.py discover --register
python3 scripts/walker.py walk --dry-run
python3 scripts/walker.py walk

# Refresh and print BRIEFING.md
python3 scripts/walker.py view --print

# Preview diff and safely promote with automatic backup
python3 scripts/walker.py promote <asset> <candidate>
python3 scripts/walker.py promote <asset> <candidate> --apply
```

<details>
<summary>Advanced commands (auto, arena, capture, radar, critic, contract, verify, tests)</summary>

```bash
# End-to-end single-asset pipeline (evolve -> holdout arena -> verify -> summary)
python3 scripts/walker.py auto <asset> --dry-run
python3 scripts/walker.py auto <asset>

# Capture a real failure case (or extract deterministically from a trace log)
python3 scripts/walker.py capture <asset> --input "..." --expected "..." --reason "..."
python3 scripts/walker.py capture <asset> --from-trace fail.log --split dev --dry-run

# Cross-model / reasoning-effort comparison
python3 scripts/walker.py arena <asset> --split holdout --candidates champion,bare \
  --models claude:default@low,codex:default@medium

# Behavior contracts, independent verification, Track C critic, radar
python3 scripts/walker.py contract <asset> --init
python3 scripts/walker.py verify <asset> challenger_b --from-arena
python3 scripts/walker.py critic <asset>
python3 scripts/walker.py radar --topic "agent harness simplification"

# Status & full unit test suite
python3 scripts/walker.py status
python3 -m unittest discover -s assets/skill-walker/tests -v
```

</details>

---

## Architecture & Docs

- Briefing design & decision flow: [DESIGN.md](DESIGN.md)
- Behavior contracts, verification ledgers, and bundle hashing spec: [assets/skill-walker/references/contract-format.md](assets/skill-walker/references/contract-format.md)
- GitHub Actions CI template: [docs/ci-workflow.example.yml](docs/ci-workflow.example.yml)
- Korean documentation: [README.ko.md](README.ko.md)
