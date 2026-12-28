---
name: skill-walker
description: "Portfolio health check, no-skill baseline retirement audit, bloated/unused/collision & duplicate drift detection, and BRIEFING.md approval for agent skills/rules. Use for 'audit/retire skills' or 'show/apply briefing'. Do NOT use for authoring/editing a skill (use skill-creator) or general coding/debugging."
---

# skill-walker

Keep a skill/rule portfolio sharp as base models improve—improving real output quality, trimming bloat without losing capabilities, resolving collisions, and retiring obsolete skills with minimal human checkpoints.

> **Language & Tone (쉬운 일상어 필수)**: Reply in the user's language as if explaining to a busy friend. Never use jargon like `스킬 미적용 기준선`, `우위 검증`, `드리프트`, `트리거 충돌`, `컨텍스트 부하`, `Bare`, `Champion`, `Arena`, `holdout`, `Track A/B/C`.
> - **대조 이름 고정** (`기존`/`기본 AI` 혼용 금지): `Champion` → **현재 스킬**, `Bare` → **스킬 없음**, `Challenger A` → **수정안 A (품질 보완 + 무손실 정리)**, `Challenger B` → **수정안 B (코드 기반 재설계)**.
> - Example: *"현재 스킬 50점(실패) → 수정안 A 85점(통과) / 수정안 B 92점(통과) / 스킬 없음 60점(실패)"*

## 1. Boundaries & Safety Rules

- **Scope separation**: Authoring a new skill from scratch or interactive single-skill editing belongs to `skill-creator`; general coding/debugging is a normal task. `skill-walker` handles portfolio audits, no-skill baseline pruning, and gated briefing approvals.
- **Holdout isolation**: Never read or edit `evals/holdout.yaml` during evolution/tuning (use only `dev.yaml` and failure logs). During initial setup/cleanup, if explicitly requested, you may remove unfilled template placeholders or add user-provided failure cases via `capture --split holdout` (never in the same turn as editing candidate text).
- **Human-approved promotion**: `promote` is a read-only diff preview by default. Never run `promote --apply` without explicit user approval after reviewing the diff and verification results.
- **Lossless improvement & code-first**: Fix real benchmark failures first, preserve 100% of original capabilities (keep core rules in `SKILL.md` and move bulky details to `references/` or deterministic logic to `scripts/` with explicit `SKILL.md` loading pointers), and only trim redundant prose.

## 2. Standard Workflows

### A. Portfolio Health Check & Briefing Approval (Default)
When no single skill is specified:
1. Run `discover` (scans unregistered skills, duplicate drift, trigger collisions, bloated skills, 30-day unused skills) and `view` to refresh `~/.skill-walker/reports/BRIEFING.md`.
2. Summarize **Savings & Health Summary** and **Action Items** from `BRIEFING.md`.
3. Execute the next step when the user picks an item by number (e.g. "run #1", "register #4").

### B. Deep Single-Skill Improvement & Lossless Replacement
Limit human checkpoints to **at most two**: (1) initial contract approval (if missing) and (2) final promotion approval. Never pause mid-run.
1. **Config, inventory, contract & eval sample size (ask once up front)**: Check `~/.skill-walker/walker.yaml` (`default_cli: auto` selects the active host CLI: `claude`, `codex`, `antigravity`). Run `prep <asset>` to sync the live skill (`source_path`), refresh `inventory.json` (capability list + coverage gaps), and read the **3 complexity-based eval count options** (simple / moderate / complex). Present `contract <asset> --init` (if missing) **together with the 3 eval count options** (marking the recommended option) and ask the user to pick one before generating cases or running comparisons.
2. **Coverage backfill, baseline diagnosis & end-to-end run**: State resolved CLI/model/effort in one line. If `dev` or `holdout` has fewer cases than the chosen target or has uncovered capabilities from `inventory.json`, **automatically backfill the missing cases** via `capture` (never ask the user to hand-write them)—prioritizing uncovered capabilities across normal cases, edge/exception cases, anti-pattern/failure traps, and (for qualitative skills like writing/design) 1–2 full-length outputs. Generate `holdout` backfill in an isolated step without exposing existing `holdout.yaml` contents to candidate editing. Then run `auto <asset> --mode strict --tracks a,b`: it captures Champion's dev baseline failures, generates Track A & Track B using both failure diagnostics and `inventory.json` preservation/pointer rules, and evaluates them against the 4-gate replacement check (`SAFE_TO_REPLACE` / `PARTIAL` / `BLOCKED`). Update the progress checklist if available.
3. **Final approval (once)**: Report from `reports/<asset>-improvement.md` (`improve <asset> [candidate]`) and `promote` preview in order: **one-line takeaway → per-case before/now gains & zero-regression check → capability preservation & coverage summary → efficiency delta → required contract status**. Run `promote --apply` only after explicit approval when the replacement gate is `SAFE_TO_REPLACE` (or user-approved); otherwise keep Champion.

### Automation Rules
- `prep <asset>` (auto-run by `auto`) handles stub sync and placeholder cleanup—never ask the user to hand-edit `holdout.yaml`.
- Register user failure cases via `capture --split holdout`; create independent verifications via `verify --cli` (saved scores are reused when input fingerprints match).
- Never bypass CLI authentication errors; ask the user to sign in.

## 3. Diagnostic, Evolution & Promotion Gates

- **Retirement signal (no-skill baseline)**: If Champion ties with or trails `Bare` on holdout, recommend trimming or retiring instead of adding rules.
- **Tracks**: **Track A** (fix dev failures + clarify rules + lossless `references/` split with `SKILL.md` pointers), **Track B** (fix dev failures via executable `scripts/` + lossless `references/` + minimal `SKILL.md`), **Track C** (`critic` when overall design is flawed).
- **4-Gate Lossless Replacement (`SAFE_TO_REPLACE`)**: Require (1) 100% capability preservation (`kept_in_skill`, `moved_to_reference`/`moved_to_script` with `SKILL.md` pointer, or `approved_drops`), (2) 100% capability coverage in evals, (3) 0 case-level regressions (`champion.pass && !candidate.pass`), and (4) proven quality improvement or ≥30% lossless `SKILL.md` reduction without latency regression. Hold promotion if any gate fails, any contract behavior is `UNVERIFIED`, or input hashes changed.

## 4. Runner & Reference

- **CLI**: `node <this-skill-dir>/scripts/walker.mjs` (or `npx skill-walker`, Node 22+ LTS; home: `~/.skill-walker/`, override via `--home` or `SKILL_WALKER_HOME`).
- **CLI-less fallback**: Checks macOS `.app` bundles, falls back to host-agent delegation (`walker job submit-batch <id> --file <json> --finalize` for 1-shot submission, or `list|show|submit|finalize`), or uses Direct API keys (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `OLLAMA_HOST`).
- **Commands**: `doctor`, `discover`, `walk`, `view`, `prep`, `improve`, `setup`, `list`, `status`, `contract`, `verify`, `capture`, `radar`, `evolve`, `arena`, `critic`, `promote`, `auto`, `job` (`--help`).
- **Spec**: [references/contract-format.md](references/contract-format.md)
