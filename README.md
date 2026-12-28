# skill-walker

**English** | [한국어](README.ko.md)

> don't sleep. use skill-walker.

People joke about **the Big Sleep Theory**: why spend time writing prompts today when the next model will make them obsolete? For instructions written to patch yesterday's model weaknesses, that's largely true. Once models improve, stale `SKILL.md` files slow responses down, eat context tokens on every turn, and collide on triggers. What actually carries over across model generations is your problem definition and eval set.

`skill-walker` audits and improves local and project skills (`SKILL.md`) and rules across Claude Code, Codex, Antigravity, and Cursor. It checks 30-day usage from local session logs, benchmarks skills against a no-skill baseline (`Bare`), diagnoses dev failures before generating lossless Track A (`references/` split) and Track B (`scripts/` refactor) candidates, and applies changes only after passing the 4-gate **Lossless Replacement Gate** (`SAFE_TO_REPLACE`) and your diff approval.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/architecture-dark.png">
  <img alt="skill-walker architecture diagram" src="docs/architecture-light.png">
</picture>

## Quickstart

Requires Node.js 22+. Runs locally with zero runtime dependencies and no remote server.

```bash
# Scan local skills right away (0 LLM calls)
npx skill-walker

# Include current project's skills/rules
npx skill-walker discover --project

# Register skill-walker inside detected agents (Antigravity, Claude Code, Codex)
npx skill-walker@latest install --clean-duplicates
```

Typical workflow:

```bash
# 1. Find unused, bloated, duplicate, or colliding skills
npx skill-walker

# 2. Benchmark a skill vs no-skill (Bare) and generate diet / scripts/ candidates
npx skill-walker auto <skill-name>

# 3. Preview diff, then back up and apply
npx skill-walker promote <skill-name> challenger_b
npx skill-walker promote <skill-name> challenger_b --apply
```

## How it differs

| Tool | Focus | `skill-walker` |
| :--- | :--- | :--- |
| Linters (`skills-lint`, `skillscore`) | Static syntax and frontmatter | Adds 30-day local session usage, cross-agent duplicate drift, and EN/KO trigger overlap |
| Evaluators (`SkillEvaluator`, `Promptfoo`) | Scoring outputs | Compares against a no-skill (`Bare`) baseline and generates Track A (shorter prompt) and Track B (`scripts/` refactor) candidates |
| `skill-creator` | Authoring or editing one skill | Audits and prunes the full skill portfolio with holdout isolation and `BRIEFING.md` review |

## How it works

- **Scan targets**: `~/.agents/skills`, `~/.claude/skills`, `~/.codex/skills`, `~/.gemini/skills`, `~/.cursor/rules` (`--project` adds repo-local folders). Session usage is cached incrementally in `~/.skill-walker/cache/usage-index.json`. Use `--ci` for 0-LLM-call CI checks (`exit 2` on violations; see [docs/ci-workflow.example.yml](docs/ci-workflow.example.yml)).
- **Lossless Replacement Gate (`SAFE_TO_REPLACE`)**: `prep` indexes every section, `references/`, and `scripts/` file into `inventory.json`, shows complexity-based eval count options with estimated runtime, and flags uncovered capabilities. `promote --apply` requires: (1) 100% capability preservation (including explicit `SKILL.md` pointers for any moved `references/` or `scripts/`), (2) 100% eval coverage, (3) 0 case-level regressions, and (4) proven quality improvement or ≥30% always-loaded `SKILL.md` reduction without latency regression.
- **Integrated improvement & speed**: `auto` captures Champion's dev baseline failures before running Track A/B evolution, early-skips candidates that drop capabilities before holdout evaluation, and separates evaluation reasoning effort (`low` by default) from candidate authoring.
- **No-skill baseline & holdout isolation**: Every benchmark includes `Bare` (no skill). `evals/holdout.yaml` stays inaccessible during candidate generation, and `promote --apply` verifies contracts and bundle hashes before writing with a backup.
- **Reproducible benchmarks**: Deterministic verifier suites live in [benchmarks/](benchmarks/README.md) with isolated CLI execution and parallel workers (`--jobs`).
- **Model backends (`default_backend: auto`)**:
  1. `host`: Inside agent chat sessions (Antigravity, Claude Code, Codex App, Cursor), writes job files to `~/.skill-walker/jobs/` to avoid nested sandbox auth issues.
  2. `cli`: Detects `claude`, `codex`, and `agy` in `PATH` or macOS `.app` bundles.
  3. `api`: Uses Node 22 built-in `fetch` when `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, or `OLLAMA_HOST` is set.
- **Reports**: Summarizes portfolio health and action items in `~/.skill-walker/reports/BRIEFING.md` ([DESIGN.md](DESIGN.md)).

## Commands

Run `npx skill-walker --help` for core commands, or `npx skill-walker --help --all` for the full list.

```bash
npx skill-walker                              # Scan local skills (alias: discover)
npx skill-walker auto <asset>                 # Bare baseline + Track A/B evolve + verify
npx skill-walker promote <asset> <cand>       # Preview diff (--apply to back up & write)
npx skill-walker view --print                 # Refresh and print BRIEFING.md
npx skill-walker doctor                       # Check Node, CLIs, host session, APIs, logs
npx skill-walker install --clean-duplicates   # Install into detected agents
```

<details>
<summary>All other commands (setup, walk, arena, evolve, capture, contract, verify, critic, radar, job, ci)</summary>

```bash
# Initialize ~/.skill-walker and register discovered skills
npx skill-walker setup && npx skill-walker discover --register

# Walk stale or changed assets in batch
npx skill-walker walk --dry-run
npx skill-walker walk

# CI gate (0 LLM calls, exits 2 on collisions/drift/bloat)
npx skill-walker discover --project --ci --max-desc-tokens 1500

# Capture a failure case (manual or from a trace file)
npx skill-walker capture <asset> --input "..." --expected "..." --reason "..."
npx skill-walker capture <asset> --from-trace fail.log --split dev --dry-run

# Compare multiple models / reasoning efforts
npx skill-walker arena <asset> --split holdout --candidates champion,bare \
  --models claude:default@low,codex:default@medium

# Host delegation jobs
npx skill-walker job list
npx skill-walker job submit-batch <job_id> --file results.json --finalize

# Contracts, independent verification, critique, radar, status
npx skill-walker contract <asset> --init
npx skill-walker verify <asset> challenger_b --from-arena
npx skill-walker critic <asset>
npx skill-walker radar --topic "agent harness simplification"
npx skill-walker status
```

</details>

## Development & Docs

```bash
git clone https://github.com/OseungKwon/skill-walker.git
cd skill-walker
npm install
npm run verify
```

- Briefing format: [DESIGN.md](DESIGN.md)
- Contract and bundle hash spec: [assets/skill-walker/references/contract-format.md](assets/skill-walker/references/contract-format.md)
- GitHub Actions CI example: [docs/ci-workflow.example.yml](docs/ci-workflow.example.yml)
- Korean docs: [README.ko.md](README.ko.md)
