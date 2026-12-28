# skill-walker Reproducible Benchmarks

Deterministic, zero-LLM-judge benchmark suites for measuring actual skill effectiveness (`Bare` vs `Before` vs `After`) with full SHA-256 provenance and reproducible raw outputs.

## Design Principles

1. **No LLM-as-a-Judge for objective checks**: Manifest validity, forbidden APIs, permission rules, commit type whitelists, trailers, scopes, and backticks are checked by pure JavaScript verifiers (`verifiers/`).
2. **Real/public problem sources**:
   - `datasets/chrome-extensions.json` (15 cases): grounded in official Chrome Extensions MV3 docs (URL cited per case).
   - `datasets/commit-message.json` (15 cases): includes real `skill-walker` repository commits (`6041aa0`, `b9f4857`, `b5df2b6`, `ae80b83`) and convention edge cases.
3. **Cross-CLI & repeated runs**: pass `--cli claude|codex|gemini` and `--runs 3` to measure variance (`stddev_score`), `pass_rate_pct`, latency, and prompt character overhead.

## Usage

```bash
# Dry run (verify dataset + skill SHA-256, 0 LLM calls)
node benchmarks/run.mjs --suite mv3 --label bare --dry-run

# Run against Bare (no skill) vs Champion vs Lean challenger
node benchmarks/run.mjs --suite mv3 --cli claude --runs 3 --label bare
node benchmarks/run.mjs --suite mv3 --cli claude --runs 3 --label champion --skill-file path/to/chrome-extensions/SKILL.md
node benchmarks/run.mjs --suite mv3 --cli claude --runs 3 --label lean --skill-file path/to/lean/SKILL.md

# Commit-message deterministic suite
node benchmarks/run.mjs --suite commit --cli codex --runs 3 --label bare
node benchmarks/run.mjs --suite commit --cli codex --runs 3 --label champion --skill-file path/to/commit-message/SKILL.md
```

Outputs are saved to `benchmarks/results/raw-<suite>-<label>-<cli>.json` with SHA-256 hashes of both the dataset and skill file.

## Limitations

- Deterministic verifiers catch objective contract violations cleanly, but nuanced prose quality (e.g., blog narrative flow, visual taste) still requires blind cross-model pairwise comparison and human spot-checking.
- Always run at least 3 repetitions across different model families before publishing claims.
