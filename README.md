# skill-walker

**English** | [한국어](README.ko.md)

> don't sleep. use skill-walker.

People often joke about **the Big Sleep Theory**—why spend time crafting prompts and workflows today when the next model will make them obsolete? For model-tied instructions written to patch yesterday's weaknesses, that's mostly true: once models improve, stale prompts only slow responses down, burn context tokens every turn, and collide on triggers. What stays portable across model generations is your **problem definition** and **eval criteria**.

Built around that principle, `skill-walker` audits your local and project skills (`SKILL.md`) and rules, benchmarks each one against a **no-skill baseline (`Bare`)**, and flags trigger overlaps, duplicate copies, and 30-day unused skills. Updates are never applied blindly: every change goes through isolated holdout checks and a diff review first.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/architecture-dark.png">
  <img alt="skill-walker architecture diagram" src="docs/architecture-light.png">
</picture>

## Quick Install & Start

Requires **Node.js 22+**. Everything runs locally with zero runtime dependencies and no remote server.

### Quick Install

```bash
# Install or update across detected agents (Antigravity, Claude Code, Codex) in one command
npx skill-walker@latest install --clean-duplicates

# (Optional) Install CLI globally
npm install -g skill-walker

# (Local dev) Symlink directly to this repo so builds and releases sync immediately
node dist/walker.mjs install --link --clean-duplicates
```

`npx skill-walker install` detects installed Antigravity (`~/.gemini/config/plugins/skill-walker`), Claude Code (`~/.claude/skills/skill-walker`), and Codex (`~/.codex/skills/skill-walker`) setups and installs the right native bundle without duplicates (`--target agy,claude,codex` and `uninstall` supported).

### Quickstart

```bash
# 1. Scan your installed skills (0 LLM calls)
npx skill-walker discover

# 2. Check environment and generate ~/.skill-walker/reports/BRIEFING.md
npx skill-walker doctor
npx skill-walker setup && npx skill-walker discover --register && npx skill-walker view --print
```

---

## Model Backends (`default_backend: auto`)

`skill-walker` adapts to whatever local setup you already have, even without a separate terminal CLI installed:

1. **Host delegation (`host`)**: Inside agent chat sessions (Antigravity, Codex App, Cursor, Claude Code), writes isolated job files to `~/.skill-walker/jobs/` so nested sandbox auth never gets in the way. Results can be submitted and finalized in a single call via `job submit-batch <job_id> --file results.json --finalize`.
2. **Local CLIs (`cli`)**: In a normal terminal, automatically finds `claude`, `codex`, and `agy` in `PATH` or macOS `.app` bundles.
3. **Direct API (`api`)**: When `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, or `OLLAMA_HOST` is set, calls the provider directly with Node 22's built-in `fetch`.

By default, discovery scans `~/.agents/skills`, `~/.claude/skills`, `~/.codex/skills`, `~/.gemini/skills`, and `~/.cursor/rules`. Pass `--project` to include project-local `.agents/skills`, `.claude/skills`, `.codex/skills`, and `.cursor/rules`.

---

## How it compares

| Tool | Scope | What `skill-walker` adds |
| :--- | :--- | :--- |
| **Skill linters** (`cclint`, etc.) | Syntax and frontmatter | Benchmarks against a **no-skill (`Bare`) baseline** so you know which skills to trim or retire |
| **Prompt eval CLIs** (`Promptfoo`) | Generic prompts | Purpose-built for `SKILL.md` bundles with holdout isolation, behavior contracts, SHA-256 bundle binding, **Batch Judge**, and parallel Track A/B edits |
| **`skill-creator`** | Authoring one skill | Audits your **entire skill portfolio**, tracks 30-day usage from local session logs, and gates updates through `BRIEFING.md` |

---

## Main Features

- **Portfolio audit & CI gate (`discover`, `discover --ci`)**: Classifies every skill as `Awake`, `Heavy`, `Asleep`, or `Friction`, catching EN/KO trigger overlaps, diverged copies, description token load, and 30-day unused skills. Session logs are indexed incrementally in `~/.skill-walker/cache/usage-index.json` so only modified files are re-read. `--ci` makes zero LLM calls and exits with code `2` on failures. ([CI example](docs/ci-workflow.example.yml))
- **No-skill baseline & Batch Judge (`arena`)**: Benchmarks every skill alongside a no-skill baseline (`Bare`) and scores all candidate outputs for the same case in a single judge call to reduce judge overhead.
- **Parallel candidates & safe apply (`evolve`, `promote`)**: Generates Track A (shorter prompt) and Track B (`scripts/` refactor) in parallel while keeping `evals/holdout.yaml` strictly isolated. `promote` prints a read-only diff by default; `--apply` backs up the original and verifies contract and input hashes before writing.
- **Single briefing (`BRIEFING.md`)**: Collects health summaries and prioritized actions into `~/.skill-walker/reports/BRIEFING.md` so you can approve follow-up steps by number.

---

## Common Commands

```bash
# Version & environment check
npx skill-walker --version
npx skill-walker doctor

# Audit local + project skills / CI gate (0 LLM calls)
npx skill-walker discover --project
npx skill-walker discover --project --ci --max-desc-tokens 1500

# Register skills and walk stale/changed ones
npx skill-walker discover --register
npx skill-walker walk --dry-run
npx skill-walker walk

# Refresh and print BRIEFING.md
npx skill-walker view --print

# Preview diff, then back up and apply
npx skill-walker promote <asset> <candidate>
npx skill-walker promote <asset> <candidate> --apply
```

<details>
<summary>More commands (auto, arena, evolve, job, capture, radar, critic, contract, verify)</summary>

```bash
# Full single-skill pipeline (evolve -> holdout arena -> verify -> summary)
npx skill-walker auto <asset> --dry-run
npx skill-walker auto <asset>

# Add a failure case to dev.yaml (or extract from a trace file)
npx skill-walker capture <asset> --input "..." --expected "..." --reason "..."
npx skill-walker capture <asset> --from-trace fail.log --split dev --dry-run

# Compare multiple models / reasoning efforts in parallel
npx skill-walker arena <asset> --split holdout --candidates champion,bare \
  --models claude:default@low,codex:default@medium

# Host delegation jobs (one-shot submit + finalize)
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

---

## Development & Release

```bash
git clone https://github.com/OseungKwon/skill-walker.git
cd skill-walker
npm install

# Build (syncs dist, skill bundle, and Antigravity plugin), typecheck, and run E2E tests
npm run verify

# Enable commit-message git hook
npm run setup:hooks

# Bump version, update CHANGELOG, tag, and publish via GitHub Actions OIDC
npm run release -- patch --dry-run
npm run release -- patch --push
```

## Docs

- Briefing format: [DESIGN.md](DESIGN.md)
- Contract, verification, and bundle hash spec: [assets/skill-walker/references/contract-format.md](assets/skill-walker/references/contract-format.md)
- GitHub Actions CI example: [docs/ci-workflow.example.yml](docs/ci-workflow.example.yml)
- Korean docs: [README.ko.md](README.ko.md)
