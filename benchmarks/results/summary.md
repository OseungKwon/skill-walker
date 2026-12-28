# skill-walker Deterministic Benchmark Results (`codex` CLI)

> Measured: 2026-12-28 · Verifier: pure JS deterministic rules (zero LLM-as-a-judge) · Execution: isolated `codex exec --skip-git-repo-check --ephemeral --ignore-user-config --ignore-rules -C <emptyDir>`

## 1. Google Chrome `chrome-extensions` (Manifest V3, 15 cases)

Dataset SHA-256: `32956664f466427214d267c270ab1d5faaba85412c8b5c4fab1b4b7908f3f1f3`

| Candidate | Skill Size | Delta vs Original | Avg Score (±stddev) | Pass Rate | Avg Latency |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Lean (`lean`)** | **1,590 chars** | **-94.0%** | **98.7 (±5.0)** | **14/15 (93.3%)** | **23.75s (-9.0%)** |
| Google Official (`champion`) | 26,273 chars | — | 96.7 (±12.5) | 14/15 (93.3%) | 26.09s |
| No Skill (`bare`) | 0 chars | -100% | 79.8 (±29.3) | 9/15 (60.0%) | 25.47s |

### Key Takeaways
- **Skills still matter**: Without a skill (`bare`), `codex` dropped to **60.0% pass rate** (`mv3-02`, `mv3-05`, `mv3-06`, `mv3-07`, `mv3-09`, `mv3-14` failed; `mv3-14` scored 0/2).
- **94% diet with zero regression**: Trimming the official 26.3KB guide down to 1.6KB kept **identical 93.3% pass rate**, improved average score (**96.7 → 98.7**), cut variance (**±12.5 → ±5.0**), and reduced average latency (**26.09s → 23.75s**).
- **Raw artifacts**:
  - `benchmarks/results/raw-mv3-bare-codex.json`
  - `benchmarks/results/raw-mv3-champion-codex.json`
  - `benchmarks/results/raw-mv3-lean-codex.json`

## 2. `commit-message` (15 cases, pre-isolation run)

Dataset SHA-256: `c50cfdfb79b85e7ea125309e673d023a2c0f6572daf725c9474c4d5c777e06ca`

| Candidate | Skill Size | Avg Score | Pass Rate | Avg Latency |
| --- | ---: | ---: | ---: | ---: |
| Current (`champion`) | 2,848 chars | **92.1** | **12/15 (80.0%)** | 13.09s |
| No Skill (`bare`, contaminated) | 0 chars | 91.3 | 12/15 (80.0%) | 12.48s |
| Lean (`challenger_b`) | 1,790 chars | 90.2 | 10/15 (66.7%) | 16.05s |

> **Transparency note**: This run executed before adding `--ignore-user-config --ignore-rules -C <emptyDir>`, so `bare` appears to have picked up the local `~/.agents/skills/commit-message/SKILL.md`. Even so, `bare` still failed the history-protection safety guardrail (`cm-03`), proposing `--force-with-lease` without warning.

## Limitations & Scope Caveats
- **Coverage boundary (`chrome-extensions`)**: The 15 MV3 cases test core extension-building rules and common runtime traps only. They do **not** cover Chrome Web Store publishing, review rejection responses, permission justifications, privacy policy drafting, `omnibox`, `userScripts`, or `i18n`. Therefore, the 1.6KB `lean` variant is **not a drop-in replacement** for the full official skill—the right production pattern is keeping the lean core rules in `SKILL.md` and moving the remaining domain guidance into on-demand `references/`.
- **Single run**: Each candidate ran once (`--runs 1`) due to wall-clock time (~19 min for 45 MV3 calls); run `--runs 3` across a second CLI (e.g., `claude`) for multi-model confidence intervals.
