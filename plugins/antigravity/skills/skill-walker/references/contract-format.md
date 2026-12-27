# Required behavior contracts and promotion gates

Contracts preserve user-visible behavior while implementations change. No additional dependencies are required: the contract is JSON (`requirements.json`), with standalone Markdown specifications in `references/`. A template is installed by `init`; it is deliberately unapproved. Existing assets without a contract may run diagnostic Arena scoring but cannot evolve or promote until the contract is confirmed.

## Contract

```json
{
  "schema_version": 1,
  "approved": true,
  "approved_by": "Human who confirmed the requirements; reference the decision",
  "references": ["references/visual-spec.md"],
  "requirements": [
    {
      "id": "official-icons",
      "must": "Use unmodified official vendor service icons",
      "declaration_patterns": ["official|공식"]
    }
  ]
}
```

Every listed requirement is mandatory. IDs are unique. References must be Markdown files inside the asset's `references/` directory; external paths, eval paths and symlink escapes are rejected. References describe desired behavior and appearance, not the Champion implementation. Do not copy the Champion into a reference to bypass Track B's clean-slate boundary.

`declaration_patterns` are optional, contract-author-selected regexes; all supplied patterns must match. A missing match marks a declaration-coverage failure. This conservative lexical check can have false positives/negatives: a paraphrase may need a separately reviewed contract check update. Matching text never proves implementation or output quality and cannot produce PASS by itself. Contracts are not automatically inferred from holdout failures or rewritten by evolution agents.

## Verification records

Run `walker contract <asset> --candidate challenger_b --output check.json` to obtain current input hashes and the per-requirement result. This command never reads eval cases; it hashes the dev file for freshness and never reads holdout. Exit code 2 means FAIL or UNVERIFIED.

An independent reviewer (human or a separately controlled verifier) checks actual artifacts and records the result in `<asset>/verification/challenger_b.json`. Do not let candidate generation create PASS records. Example (replace all hashes with actual current values):

```json
{
  "schema_version": 1,
  "reviewed_by": "Reviewer identity and verification method",
  "snapshot": {
    "candidate_sha256": "...",
    "champion_sha256": "...",
    "meta_sha256": "...",
    "dev_sha256": "...",
    "contract_sha256": "...",
    "reference_sha256": {"references/visual-spec.md": "..."}
  },
  "requirements": {
    "official-icons": {
      "status": "PASS",
      "reason": "Inspected generated image against the official icon manifest; all requested services present",
      "evidence": {
        "evidence/challenger_b/render.png": "...",
        "evidence/challenger_b/icon-manifest.json": "...",
        "evidence/challenger_b/review.md": "..."
      }
    }
  }
}
```

The record must cover every requirement, with status PASS, FAIL or UNVERIFIED, a nonempty reason, and nonempty relative evidence-file/hash mappings. Copy relevant evidence beneath the asset; eval paths and paths outside the asset are forbidden. Evidence should include executable dependencies or their validation manifests when those affect the behavior under review. Changed or missing evidence invalidates the record. For visual assets inspect actual candidate-produced HTML/PNG and supported export formats; a plan, a few matching words or a diagram manually recreated afterward does not establish the candidate's end-to-end behavior.

This is a trusted local review ledger, not authenticated attestations: hashes detect stale inputs and altered files, not a malicious user able to rewrite the whole local record. The CLI validates evidence presence/freshness; the reviewer is responsible for its semantic adequacy. Source/dependency changes outside the recorded snapshot and evidence are not detected automatically. Record those dependencies as evidence and rerun their verification when they change.

## Arena and promotion

Both single-backend and matrix CLI Arena reports include `promotion_gates`. Recommendations are restricted to eligible challengers. Highest observed score and cheapest observed cost remain diagnostic metrics; neither overrides a gate. Requirements/evidence are checked before and after generation; changed inputs block the run's promotion eligibility.

Eligibility requires:

1. Every required behavior has verified PASS evidence with matching current input hashes.
2. A holdout run passes every case, with no execution errors.
3. Existing quality/compression improvement and latency regression criteria pass.

`promote` without `--apply` remains a read-only diff preview, including gate results. Strict promotion uses the latest final CLI evaluation and rechecks the current contract and evidence. Reports with a matching input fingerprint can be reconsidered after an independent review changes. Older gated reports require the original matching review. Promptfoo scores, development results, stale evaluation inputs and missing evidence cannot authorize strict promotion. Explicit `--apply` remains the human review action.

To clear UNVERIFIED, produce real artifacts and use `verify --cli` to independently review required behavior. The briefing and promotion preview use the current review with the saved scores when the input fingerprint still matches. Run Arena again when the evaluation inputs change or when the saved report lacks a fingerprint needed for re-evaluation.

## Package and budget binding (P0)

Snapshots additionally contain `candidate_bundle_sha256` and `champion_bundle_sha256`: mappings from every explicit package file path (including `walker-package.json`) to SHA-256. For legacy single-file entries these mappings contain just the entry file. Existing review snapshots must be regenerated by the independent reviewer.

A package manifest is `{"schema_version":1,"files":["SKILL.md","scripts/main.py","references/spec.md"]}` adjacent to `SKILL.md`. No eval directory discovery occurs. Only the entry and explicit scripts/reference files are staged for execution. Package verification records use the candidate folder name, e.g. `verification/challenger_b.json`.

Promotion additionally requires both scorecards to have `budget_verified: true` and identical `budget_limits`. Missing/estimated token usage or missing tool/turn counts cannot authorize promotion. Limits apply to each generation case. Judges run separately, their usage is retained as `judge_usage`; generator latency/cost figures exclude judge usage. `max_model_calls` measures reported CLI turns, not hidden provider requests. Token checks occur at usage events, not before provider billing. Codex JSONL and Claude-compatible JSONL with init, assistant-message and result boundaries support turn/tool accounting. Claude and Antigravity request streaming output; unknown formats or missing boundaries remain diagnostic-only. A final result completes one CLI request; provider-internal num_turns is not treated as a comparable request counter.

Artifact records retain saved path, SHA-256, and size. Independent reviewers must include relevant artifact files as hashed evidence. CLI output validation alone does not replace requirement verification. Generated artifacts are copied to a separate, read-only judge workspace beneath `outputs/`.
