---
name: skill-walker
description: "Portfolio health check, no-skill baseline retirement audit, bloated/unused/collision & duplicate drift detection, and BRIEFING.md approval for agent skills/rules. Use for 'audit/retire skills' or 'show/apply briefing'. Do NOT use for authoring/editing a skill (use skill-creator) or general coding/debugging."
---

# skill-walker

Keep a skill/rule portfolio sharp as base models improve—trimming bloat, resolving collisions, and retiring obsolete skills with minimal human checkpoints.

> **Language & Tone (쉬운 일상어 필수)**: Reply in the user's language as if explaining to a busy friend. Never use jargon like `스킬 미적용 기준선`, `우위 검증`, `드리프트`, `트리거 충돌`, `컨텍스트 부하`, `Bare`, `Champion`, `Arena`, `holdout`, `Track A/B/C`.
> - **대조 이름 고정** (`기존`/`기본 AI` 혼용 금지): `Champion` → **현재 스킬**, `Bare` → **스킬 없음**, `Challenger A` → **수정안 A (짧게 다듬기)**, `Challenger B` → **수정안 B (코드로 재설계)**.
> - Example: *"현재 스킬 50점(실패) → 수정안 A 60점(실패) / 수정안 B 85점(통과) / 스킬 없음 90점(통과)"*

## 1. Boundaries & Safety Rules

- **Scope separation**: Authoring a new skill from scratch or interactive single-skill editing belongs to `skill-creator`; general coding/debugging is a normal task. `skill-walker` handles portfolio audits, no-skill baseline pruning, and gated briefing approvals.
- **Holdout isolation**: Never read or edit `evals/holdout.yaml` during evolution/tuning (use only `dev.yaml` and failure logs). During initial setup/cleanup, if explicitly requested, you may remove unfilled template placeholders or add user-provided failure cases via `capture --split holdout` (never in the same turn as editing candidate text).
- **Human-approved promotion**: `promote` is a read-only diff preview by default. Never run `promote --apply` without explicit user approval after reviewing the diff and verification results.
- **Diet & code-first**: Prefer cutting redundant prose and moving deterministic logic to `scripts/` over appending exception rules.

## 2. Standard Workflows

### A. Portfolio Health Check & Briefing Approval (Default)
When no single skill is specified:
1. Run `discover` (scans unregistered skills, duplicate drift, trigger collisions, bloated skills, 30-day unused skills) and `view` to refresh `~/.skill-walker/reports/BRIEFING.md`.
2. Summarize **Savings & Health Summary** and **Action Items** from `BRIEFING.md`.
3. Execute the next step when the user picks an item by number (e.g. "run #1", "register #4").

### B. Deep Single-Skill Audit & Diet
Limit human checkpoints to **at most two**: (1) initial contract approval (if missing) and (2) final promotion approval. Never pause mid-run.
1. **Config, contract & eval sample size (ask once up front)**: Check `~/.skill-walker/walker.yaml` (`default_cli: auto` selects the active host CLI: `claude`, `codex`, `antigravity`). Run `prep <asset>` to sync the live skill (`source_path`) and read the **3 complexity-based eval count options** (simple / moderate / complex). Present `contract <asset> --init` (if missing) **together with the 3 eval count options** (marking the recommended option) and ask the user to pick one before generating cases or running comparisons.
2. **Auto-backfill & end-to-end run**: State resolved CLI/model/effort in one line. If `dev` or `holdout` has fewer cases than the chosen target, **automatically backfill the missing cases** via `capture` (never ask the user to hand-write them)—splitting coverage across normal cases, edge/exception cases, anti-pattern/failure traps, and (for qualitative skills like writing/design) 1–2 full-length outputs. Generate `holdout` backfill in an isolated step without exposing existing `holdout.yaml` contents to candidate editing. Then run `auto <asset> --mode strict --tracks a,b` (for qualitative skills, add a blind pairwise comparison across the 5 readability/structure questions). Update the progress checklist if available.
3. **Final approval (once)**: Report from `reports/<asset>-improvement.md` (`improve <asset> [candidate]`) in order: **one-line takeaway → per-case before/now gains → efficiency delta → removed sections to double-check → required contract status**. Run `promote --apply` only after explicit approval when a challenger beats Champion; otherwise keep Champion.

### Automation Rules
- `prep <asset>` (auto-run by `auto`) handles stub sync and placeholder cleanup—never ask the user to hand-edit `holdout.yaml`.
- Register user failure cases via `capture --split holdout`; create independent verifications via `verify --cli` (saved scores are reused when input fingerprints match).
- Never bypass CLI authentication errors; ask the user to sign in.

## 3. Diagnostic, Evolution & Promotion Gates

- **Retirement signal (no-skill baseline)**: If Champion ties with or trails `Bare` on holdout, recommend trimming or retiring instead of adding rules.
- **Tracks**: **Track A** (incremental diet when structure is sound), **Track B** (`scripts/` + short `SKILL.md` for deterministic logic like dates/regex/parsing), **Track C** (`critic` when overall design is flawed).
- **Hold promotion if**: any required behavior is `UNVERIFIED` or input hashes changed; minor gain bloats prompt/exceeds token or turn budgets; non-contract behavior was dropped without justification; `allowed-tools` mismatches bundled scripts/hooks.

## 4. Runner & Reference

- **CLI**: `node <this-skill-dir>/scripts/walker.mjs` (or `npx skill-walker`, Node 22+ LTS; home: `~/.skill-walker/`, override via `--home` or `SKILL_WALKER_HOME`).
- **CLI-less fallback**: Checks macOS `.app` bundles, falls back to host-agent delegation (`walker job submit-batch <id> --file <json> --finalize` for 1-shot submission, or `list|show|submit|finalize`), or uses Direct API keys (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `OLLAMA_HOST`).
- **Commands**: `doctor`, `discover`, `walk`, `view`, `prep`, `improve`, `setup`, `list`, `status`, `contract`, `verify`, `capture`, `radar`, `evolve`, `arena`, `critic`, `promote`, `auto`, `job` (`--help`).
- **Spec**: [references/contract-format.md](references/contract-format.md)
