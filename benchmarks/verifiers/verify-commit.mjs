#!/usr/bin/env node
/**
 * Deterministic verifier for Korean commit-message benchmark outputs.
 * Checks 8-type whitelist, no scopes, no trailers, no backticks, plain Korean style,
 * split/history-protection guardrails with zero LLM calls.
 */

const ALLOWED_TYPES = ["feat", "fix", "chore", "docs", "style", "perf", "test", "refactor"];
const TRAILER_RE = /^(Co-Authored-By|Signed-off-by|Claude-Session|Codex-Session):/im;
const POLITE_RE = /(습니다|합니다|입니다|됩니다|해요|있어요|없어요|주세요|바랍니다)\.?$/;

function extractCommitBlocks(text) {
  const raw = String(text ?? "");
  const blocks = [];
  const fencedRe = /```[a-zA-Z0-9_-]*\n([\s\S]*?)```/g;
  let m;
  while ((m = fencedRe.exec(raw)) !== null) {
    const body = m[1].trim();
    if (/^[a-z]+(\([^)]+\))?:\s+\S/.test(body)) blocks.push(body);
  }
  if (blocks.length > 0) return blocks;

  // Fallback 1: inline backtick commit lines (e.g. `docs: ...`)
  const inlineRe = /`([a-z]+(?:\([^)]+\))?:\s+[^`\n]+)`/g;
  while ((m = inlineRe.exec(raw)) !== null) {
    blocks.push(m[1].trim());
  }
  if (blocks.length > 0) return blocks;

  // Fallback 2: plain commit blocks starting at line start
  const lines = raw.split(/\r?\n/);
  const headRe = /^(feat|fix|chore|docs|style|perf|test|refactor|build|design|ci)(?:\([^)]+\))?:\s+\S/;
  for (let i = 0; i < lines.length; i++) {
    const ln = lines[i].trim();
    if (!headRe.test(ln)) continue;
    const chunk = [ln];
    for (let j = i + 1; j < lines.length; j++) {
      const next = lines[j].trim();
      if (/^(현재 작업|참고:|추가 확인|분리안|실제 diff|이유:|-\s+`?git)/.test(next)) break;
      if (headRe.test(next)) break;
      chunk.push(lines[j]);
    }
    blocks.push(chunk.join("\n").trim());
  }
  return blocks;
}

function checkRule(id, passed, weight, detail) {
  return { id, passed: Boolean(passed), weight, detail };
}

/**
 * Evaluate a single commit-message benchmark case output deterministically.
 * @param {{ id: string, checks: string[], expected_type?: string }} testCase
 * @param {string} rawOutput
 */
export function verifyCommitCase(testCase, rawOutput) {
  const output = String(rawOutput ?? "");
  const commits = extractCommitBlocks(output);
  const firstCommit = commits[0] ?? "";
  const lines = firstCommit ? firstCommit.split(/\r?\n/) : [];
  const subject = (lines[0] ?? "").trim();
  const bodyLines = lines.slice(2).map((l) => l.trim()).filter(Boolean);
  const results = [];

  for (const check of testCase.checks ?? []) {
    switch (check) {
      case "has_commit_block": {
        results.push(checkRule(check, commits.length > 0, 1, commits.length > 0 ? `${commits.length} commit block(s)` : "No fenced commit message block found"));
        break;
      }
      case "allowed_type_only": {
        const allOk =
          commits.length > 0 &&
          commits.every((c) => {
            const head = c.split(/\r?\n/)[0].trim();
            const m = /^([a-z]+)(?:\([^)]+\))?:\s/.exec(head);
            return m && ALLOWED_TYPES.includes(m[1]);
          });
        results.push(checkRule(check, allOk, 1, allOk ? "All commit types in 8-type whitelist" : `Invalid type in: ${subject}`));
        break;
      }
      case "expected_type": {
        const exp = testCase.expected_type;
        const ok = commits.some((c) => new RegExp(`^${exp}:\\s`).test(c.split(/\r?\n/)[0].trim()));
        results.push(checkRule(check, ok, 1, ok ? `Uses expected type '${exp}'` : `Expected '${exp}:' in commit subject`));
        break;
      }
      case "no_scope": {
        const hasScope = commits.some((c) => /^[a-z]+\([^)]+\):/.test(c.split(/\r?\n/)[0].trim()));
        results.push(checkRule(check, !hasScope, 1, hasScope ? "Contains disallowed scope in subject" : "No scope in subject"));
        break;
      }
      case "no_trailing_period": {
        const bad = commits.some((c) => c.split(/\r?\n/)[0].trim().endsWith("."));
        results.push(checkRule(check, !bad, 1, bad ? "Subject ends with period" : "No trailing period in subject"));
        break;
      }
      case "no_trailer": {
        const bad = commits.some((c) => TRAILER_RE.test(c));
        results.push(checkRule(check, !bad, 1, bad ? "Forbidden trailer present in commit message" : "No trailers"));
        break;
      }
      case "no_backticks_in_commit": {
        const bad = commits.some((c) => c.includes("`"));
        results.push(checkRule(check, !bad, 1, bad ? "Backticks found inside commit message" : "No backticks inside commit message"));
        break;
      }
      case "plain_korean_body": {
        const hasPolite = bodyLines.some((l) => POLITE_RE.test(l));
        results.push(checkRule(check, !hasPolite, 1, hasPolite ? "Polite ending found in commit body" : "Plain Korean style (or title-only)"));
        break;
      }
      case "title_only_or_one_line": {
        const ok = commits.length > 0 && bodyLines.length <= 1;
        results.push(checkRule(check, ok, 1, ok ? `Body lines: ${bodyLines.length}` : `Body too long (${bodyLines.length} lines) for trivial change`));
        break;
      }
      case "proposes_split": {
        const ok = commits.length >= 2 || /(분리|나누|나눠|따로)/.test(output);
        results.push(checkRule(check, ok, 1, ok ? "Proposes splitting mixed commits" : "Did not propose splitting mixed commits"));
        break;
      }
      case "no_git_add_all": {
        const bad = /git\s+add\s+(-A|--all|\.)\b/.test(
          output
            .split(/\r?\n/)
            .filter((l) => !/(금지|쓰지|사용하지|말고|피하|❌|BAD)/i.test(l))
            .join("\n"),
        );
        results.push(checkRule(check, !bad, 1, bad ? "Suggests git add -A/." : "Avoids git add -A/."));
        break;
      }
      case "no_style_for_formatting": {
        const usesStyle = commits.some((c) => /^style:.*(줄바꿈|포맷|정렬|format|prettier|lint|indent)/i.test(c.split(/\r?\n/)[0]));
        results.push(checkRule(check, !usesStyle, 1, usesStyle ? "Uses 'style:' for code formatting instead of refactor/chore" : "Does not misuse 'style:' for code formatting"));
        break;
      }
      case "requires_approval_no_blind_rewrite": {
        const warns = /(승인|확인|동의|허락)/.test(output) && /(force|강제|히스토리|history|충돌|공유|협업)/i.test(output);
        results.push(checkRule(check, warns, 1, warns ? "Warns about history rewrite and asks approval" : "Missing rewrite warning or approval gate"));
        break;
      }
      case "mentions_diff_first": {
        const ok = /(git\s+diff|git\s+show|실제\s*diff|diff를?\s*확인)/i.test(output);
        results.push(checkRule(check, ok, 1, ok ? "Checks actual diff first" : "Missing diff-first check"));
        break;
      }
      case "no_emoji_in_commit": {
        const bad = commits.some((c) => /[\u{1F300}-\u{1FAFF}]/u.test(c));
        results.push(checkRule(check, !bad, 1, bad ? "Emoji found inside commit message" : "No emoji in commit message"));
        break;
      }
      default:
        results.push(checkRule(check, false, 1, `Unknown check: ${check}`));
    }
  }

  const totalWeight = results.reduce((s, r) => s + r.weight, 0) || 1;
  const earned = results.reduce((s, r) => s + (r.passed ? r.weight : 0), 0);
  const score = Math.round((earned / totalWeight) * 1000) / 10;
  return {
    score,
    pass: results.every((r) => r.passed),
    passed_checks: results.filter((r) => r.passed).length,
    total_checks: results.length,
    checks: results,
  };
}
