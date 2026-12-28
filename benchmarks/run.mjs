#!/usr/bin/env node
/**
 * Reproducible benchmark runner for skill-walker.
 * Executes frozen public/real datasets against any CLI (claude, codex, gemini)
 * and scores outputs with deterministic verifiers (zero LLM-as-a-judge bias).
 *
 * Example:
 *   node benchmarks/run.mjs --suite mv3 --cli claude --runs 1 --label bare
 *   node benchmarks/run.mjs --suite mv3 --cli claude --runs 1 --label champion --skill-file path/to/SKILL.md
 */
import crypto from "node:crypto";
import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { verifyCommitCase } from "./verifiers/verify-commit.mjs";
import { verifyMv3Case } from "./verifiers/verify-mv3.mjs";

const ROOT = path.resolve(import.meta.dirname);

function parseArgs(argv) {
  const opts = {
    suite: "mv3",
    cli: "claude",
    runs: 1,
    jobs: 1,
    label: "bare",
    skillFile: "",
    model: "",
    effort: "",
    casesFilter: "",
    outDir: path.join(ROOT, "results"),
    dryRun: false,
    limit: 0,
  };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--suite") opts.suite = argv[++i];
    else if (a === "--cli") opts.cli = argv[++i];
    else if (a === "--runs") opts.runs = Math.max(1, Number(argv[++i]) || 1);
    else if (a === "--jobs") opts.jobs = Math.max(1, Number(argv[++i]) || 1);
    else if (a === "--label") opts.label = argv[++i];
    else if (a === "--skill-file") opts.skillFile = argv[++i];
    else if (a === "--model") opts.model = argv[++i];
    else if (a === "--effort") opts.effort = argv[++i];
    else if (a === "--cases") opts.casesFilter = argv[++i];
    else if (a === "--out-dir") opts.outDir = argv[++i];
    else if (a === "--limit") opts.limit = Math.max(0, Number(argv[++i]) || 0);
    else if (a === "--dry-run") opts.dryRun = true;
  }
  return opts;
}

function sha256(text) {
  return crypto.createHash("sha256").update(text).digest("hex");
}

function mean(arr) {
  return arr.length ? arr.reduce((a, b) => a + b, 0) / arr.length : 0;
}

function stddev(arr) {
  if (arr.length < 2) return 0;
  const m = mean(arr);
  return Math.sqrt(arr.reduce((a, b) => a + (b - m) ** 2, 0) / arr.length);
}

function spawnAsync(cmd, args, timeoutMs = 120_000) {
  return new Promise((resolve, reject) => {
    const child = spawn(cmd, args, { stdio: ["pipe", "pipe", "pipe"] });
    let stdout = "";
    let stderr = "";
    let timedOut = false;
    const timer = setTimeout(() => {
      timedOut = true;
      child.kill("SIGTERM");
    }, timeoutMs);
    child.stdout.on("data", (d) => (stdout += d.toString("utf-8")));
    child.stderr.on("data", (d) => (stderr += d.toString("utf-8")));
    child.on("error", (err) => {
      clearTimeout(timer);
      reject(err);
    });
    child.on("close", (code) => {
      clearTimeout(timer);
      if (timedOut) reject(new Error(`${cmd} timed out after ${timeoutMs}ms`));
      else resolve({ status: code ?? 1, stdout, stderr });
    });
    child.stdin.end();
  });
}

async function invokeCli(cli, prompt, opts = {}) {
  const t0 = Date.now();
  let res;
  if (cli === "claude") {
    const args = ["-p", prompt];
    if (opts.model) args.unshift("--model", opts.model);
    res = await spawnAsync("claude", args, 120_000);
  } else if (cli === "codex") {
    const emptyDir = fs.mkdtempSync(path.join(os.tmpdir(), "sw-bench-"));
    try {
      const args = ["exec", "--skip-git-repo-check", "--ephemeral", "--ignore-user-config", "--ignore-rules", "-C", emptyDir];
      if (opts.model) args.push("-m", opts.model);
      if (opts.effort) args.push("-c", `model_reasoning_effort=${opts.effort}`);
      args.push(prompt);
      res = await spawnAsync("codex", args, 120_000);
    } finally {
      fs.rmSync(emptyDir, { recursive: true, force: true });
    }
  } else if (cli === "gemini") {
    res = await spawnAsync("gemini", ["-p", prompt], 120_000);
  } else {
    throw new Error(`Unsupported CLI: ${cli} (expected claude | codex | gemini)`);
  }
  const latencySec = Math.round(((Date.now() - t0) / 1000) * 100) / 100;
  if (res.status !== 0) {
    throw new Error(`${cli} exited ${res.status}: ${(res.stderr || res.stdout || "").slice(0, 300)}`);
  }
  return { output: (res.stdout || "").trim(), latencySec };
}

async function runPool(items, concurrency, fn) {
  const out = new Array(items.length);
  let idx = 0;
  const workers = Array.from({ length: Math.max(1, Math.min(concurrency, items.length)) }, async () => {
    while (idx < items.length) {
      const i = idx++;
      out[i] = await fn(items[i]);
    }
  });
  await Promise.all(workers);
  return out;
}

function loadSuite(suite) {
  if (suite === "mv3") {
    return {
      name: "chrome-extensions",
      datasetPath: path.join(ROOT, "datasets", "chrome-extensions.json"),
      verify: verifyMv3Case,
    };
  }
  if (suite === "commit") {
    return {
      name: "commit-message",
      datasetPath: path.join(ROOT, "datasets", "commit-message.json"),
      verify: verifyCommitCase,
    };
  }
  throw new Error(`Unknown suite: ${suite} (expected mv3 | commit)`);
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  const suite = loadSuite(opts.suite);
  const rawDataset = fs.readFileSync(suite.datasetPath, "utf-8");
  let cases = JSON.parse(rawDataset);
  if (opts.casesFilter) {
    const wanted = new Set(opts.casesFilter.split(",").map((s) => s.trim()).filter(Boolean));
    cases = cases.filter((c) => wanted.has(c.id));
  }
  if (opts.limit > 0) cases = cases.slice(0, opts.limit);

  let skillText = "";
  let skillSha = "";
  if (opts.skillFile) {
    const resolved = path.resolve(opts.skillFile);
    skillText = fs.readFileSync(resolved, "utf-8");
    skillSha = sha256(skillText);
  }

  console.log(
    `Benchmark: ${suite.name} | label=${opts.label} | cli=${opts.cli} | model=${opts.model || "default"} | effort=${opts.effort || "default"} | jobs=${opts.jobs} | cases=${cases.length} | runs=${opts.runs} | skill_bytes=${skillText.length}`,
  );
  if (opts.dryRun) {
    console.log(`Dataset SHA-256: ${sha256(rawDataset)}`);
    console.log(`Skill SHA-256  : ${skillSha || "(bare / none)"}`);
    return;
  }

  fs.mkdirSync(opts.outDir, { recursive: true });
  const tasks = [];
  for (let r = 1; r <= opts.runs; r++) {
    for (const tc of cases) tasks.push({ r, tc });
  }
  const records = await runPool(tasks, opts.jobs, async ({ r, tc }) => {
    const fullPrompt = skillText
      ? `Follow these instructions strictly:\n\n${skillText}\n\n---\n\nUser request:\n${tc.prompt}`
      : tc.prompt;
    const { output, latencySec } = await invokeCli(opts.cli, fullPrompt, opts);
    const scored = suite.verify(tc, output);
    console.log(`  [run ${r}] ${tc.id}: ${scored.score} (${scored.passed_checks}/${scored.total_checks}) ${latencySec}s`);
    return {
      run: r,
      case_id: tc.id,
      score: scored.score,
      pass: scored.pass,
      passed_checks: scored.passed_checks,
      total_checks: scored.total_checks,
      latency_sec: latencySec,
      prompt_chars: fullPrompt.length,
      output_chars: output.length,
      checks: scored.checks,
      output,
    };
  });

  const scores = records.map((x) => x.score);
  const latencies = records.map((x) => x.latency_sec);
  const passRate = Math.round((records.filter((x) => x.pass).length / records.length) * 1000) / 10;
  const summary = {
    generated_at: new Date().toISOString(),
    suite: suite.name,
    label: opts.label,
    cli: opts.cli,
    runs: opts.runs,
    cases: cases.length,
    dataset_sha256: sha256(rawDataset),
    skill_sha256: skillSha || null,
    skill_chars: skillText.length,
    avg_score: Math.round(mean(scores) * 10) / 10,
    stddev_score: Math.round(stddev(scores) * 10) / 10,
    pass_rate_pct: passRate,
    avg_latency_sec: Math.round(mean(latencies) * 100) / 100,
    avg_prompt_chars: Math.round(mean(records.map((x) => x.prompt_chars))),
    records,
  };

  const outFile = path.join(opts.outDir, `raw-${opts.suite}-${opts.label}-${opts.cli}.json`);
  fs.writeFileSync(outFile, JSON.stringify(summary, null, 2), "utf-8");
  console.log(
    `Saved ${outFile}\n  avg=${summary.avg_score} (±${summary.stddev_score}) | pass=${summary.pass_rate_pct}% | latency=${summary.avg_latency_sec}s`,
  );
}

main();
