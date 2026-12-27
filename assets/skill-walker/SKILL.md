---
name: skill-walker
description: "Periodic portfolio health check, no-skill baseline pruning/retirement audit, trigger collision & duplicate drift detection, and BRIEFING.md approval workflow for registered agent skills and rules. Use for requests like 'audit my skills', 'find overlapping or bloated skills', 'check which skills I can retire', 'show/apply briefing'. Do NOT use for authoring a new skill from scratch or interactive single-skill editing (use skill-creator), or general coding/debugging."
---

# skill-walker

**Core goal**: Keep a skill and rule portfolio sharp as base models improve—trimming bloat, resolving collisions, and retiring obsolete skills while limiting human involvement to explicit approvals.

> **Language & Tone (쉬운 일상어 필수)**: Always converse with the user in their language (e.g. Korean when asked in Korean) as if explaining to a busy friend—**never** use technical/translated jargon like `스킬 미적용 기준선`, `우위 검증`, `드리프트`, `트리거 충돌`, `컨텍스트 부하`, `Bare`, `Champion`, `Arena`, `holdout`, `Track A/B/C`.
> - **대조 대상 이름 고정 (혼동 금지)**: Never pair `기존` with `기본 AI` (they look too similar). Always label the 4 variants unmistakably:
>   - `Champion` → **현재 스킬**
>   - `Bare` → **스킬 없음**
>   - `Challenger A` → **수정안 A (짧게 다듬기)**
>   - `Challenger B` → **수정안 B (코드로 재설계)**
> - Bad: *"기존 50점 → A 60점 / B 85점 / 기본 AI 90점"*
> - Good: *"현재 스킬 50점(실패) → 수정안 A 60점(실패) / 수정안 B 85점(통과) / 스킬 없음 90점(통과)"*
> - Good: *"이 3개는 스킬 없이 돌릴 때보다 확실히 효과가 좋아요. 원하시는 번호를 골라주세요 (예: '8번 중복된 파일 뭐가 다른지 비교해줘', '10번 너무 긴 설명 짧게 줄여줘')."*

## 1. Boundaries & Safety Rules

- **Scope separation**: General coding/bug fixes are normal tasks; authoring a new skill from scratch or interactive single-skill editing belongs to `skill-creator`. `skill-walker` focuses on portfolio audits, no-skill baseline pruning checks, and gated briefing approvals.
- **Holdout isolation**: To prevent overfitting and reward hacking, refuse to read or edit `evals/holdout.yaml` **during evolution/tuning**—use only `dev.yaml` and failure logs. During **initial setup/cleanup**, if the user explicitly asks, you may (1) remove unfilled template placeholders (`Replace with...`) and (2) register real failure cases provided by the user via `capture --split holdout` (never in the same turn as editing candidate text).
- **Human-approved promotion**: `promote` is a read-only diff preview by default. Never run `promote --apply` until the user has reviewed the diff and verification results and explicitly approved it.
- **Diet & code-first**: Prefer removing redundant instructions and moving deterministic logic into `scripts/` over appending exception rules to `SKILL.md`.

## 2. Standard Workflows

### A. Portfolio Health Check & Briefing Approval (Default Entry)
When invoked without specifying a single skill, inspect the whole portfolio before modifying anything:

1. Run `discover` to scan local skill/rule folders for **unregistered skills, cross-path duplicate drift, trigger collisions, bloated skills, and 30-day unused skills**, then run `view` to refresh `~/.skill-walker/reports/BRIEFING.md`.
2. Summarize the key items from **Savings & Health Summary** and **Action Items** in `BRIEFING.md`.
3. When the user references an item by number (e.g. "run #1", "register #4"), execute the next step for that item.

### B. Deep Single-Skill Audit & Diet
When asked to audit, compress, or evaluate retirement for a specific skill, minimize human checkpoints to **at most two**: (1) initial behavior contract approval (only once if missing) and (2) final promotion approval. Do not pause at intermediate steps (such as stopping after `arena` to ask what to do next).

1. **Config check & initial contract approval (only when missing)**:
   - Check `~/.skill-walker/walker.yaml` (`default_cli`, `default_model`, `default_effort`, `judge.model`, `judge.effort`, `default_jobs`). With `default_cli: auto`, the active host CLI (`claude`, `codex`, `antigravity`) is selected automatically.
   - Present the contract draft (`contract <asset> --init`) as a plain list with a one-line execution plan for single-turn approval.
2. **End-to-end execution (no mid-run prompts)**:
   - Once the contract is approved, state the resolved CLI/model/effort in one line and run `auto <asset> --mode strict --tracks a,b`.
   - The runner generates incremental and redesign candidates in parallel, runs final holdout comparison, and only runs follow-up dev checks and independent verification on eligible top candidates.
   - If a progress checklist tool is available, update it across candidate generation, holdout comparison, independent verification, and briefing stages.
3. **Final promotion approval (once)**:
   - Report from `reports/<asset>-improvement.md` (`improve <asset> [candidate]`) in this order: **one-line takeaway -> per-case before/now gains -> efficiency delta -> removed sections to double-check -> required contract status**. Highlight concrete case-by-case gains instead of generic score summaries.
   - Only run `promote --apply` after explicit user approval when a challenger genuinely beats Champion; otherwise keep Champion as-is.

### Automation Rules
- `prep <asset>` (run automatically by `auto`) handles stub content sync and template placeholder cleanup—never ask the user to hand-edit `holdout.yaml`.
- Register user-supplied failure cases directly via `capture --split holdout`. The user only provides failure cases, approves the initial contract, and approves final promotion.
- Create independent verification records with `verify --cli`. When only verification records change and the input fingerprint still matches, `view`, `promote`, and `auto --skip-evolve` reuse saved scores automatically.
- Never bypass CLI authentication errors (`authentication required`); inform the user so they can sign in.

## 3. Diagnostic, Evolution & Promotion Gates

- **Retirement signal (no-skill baseline)**: If Champion ties with or trails `Bare` on holdout, treat the skill as over-engineered/obsolete and recommend trimming or retiring it instead of adding rules.
- **Evolution tracks**: Use **Track A (incremental)** to cut redundancy when the structure is sound; prefer **Track B (`scripts/` + short `SKILL.md` redesign)** when deterministic logic (dates, regex, parsing, formatting) is written as long prose. Use **Track C (`critic`)** when the overall design itself looks flawed.
- **Hold promotion** whenever any of the following occur:
  - Any required behavior remains `UNVERIFIED` or input hashes changed after evaluation.
  - A minor score gain bloats the prompt or exceeds token/turn budgets.
  - Existing behavior outside the contract was dropped without justification.
  - Declared permissions (`allowed-tools`) do not match bundled scripts/hooks.

## 4. Runner & Reference

- **CLI runner**: `node <this-skill-dir>/scripts/walker.mjs` (or `npx skill-walker`, requires Node 22+ LTS; default data home: `~/.skill-walker/`, override with `--home` or `SKILL_WALKER_HOME`)
- **CLI-less desktop app support**: When no terminal CLI (`claude`/`codex`/`agy`) is installed, `walker` automatically checks macOS `.app` bundles, falls back to **host-agent delegation** (`walker job list|show|submit|finalize` so the active desktop agent executes `Bare`/`Champion` via subagents), or uses Direct API keys (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `OLLAMA_HOST`).
- **Key commands**: `doctor`, `discover`, `walk`, `view`, `prep`, `improve`, `setup`, `list`, `status`, `contract`, `verify`, `capture`, `radar`, `evolve`, `arena`, `critic`, `promote`, `auto`, `job` (`--help` for details)
- **Contract, verification, budget & hash spec**: [references/contract-format.md](references/contract-format.md)
