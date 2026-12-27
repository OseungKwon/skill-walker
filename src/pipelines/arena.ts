/**
 * Arena benchmark: Champion vs Bare (no-skill baseline) vs Challengers.
 * Supports parallel execution, content-hash cache, Batch Judge, and Host-Agent delegation.
 */
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { computeCostUsd, toFloat, toInt } from "../core/accounting.js";
import { Budget } from "../core/budgets.js";
import { artifactsValid, loadCacheEntry, makeGenKey, makeJudgeKey, saveCacheEntry } from "../core/cache.js";
import { checkContract, gatesMarkdown, promotionGate } from "../core/contracts.js";
import { bundleFiles, bundleHashes } from "../core/packages.js";
import {
  VALID_EFFORTS,
  dashboardReport,
  fileSha256,
  historyId,
  isDir,
  isFile,
  parseEvalCasesYaml,
  parseYamlMapping,
  paths,
  printTable,
  resolveChampionPath,
  writeHistory,
  writeJsonAtomically,
} from "../core/workspace.js";
import { resolveBackend, resolveDefaultCli } from "../adapters/detect.js";
import { createHostJob } from "../adapters/host-adapter.js";
import { runModelPrompt } from "../adapters/runner.js";
import { bareVerdict } from "../diagnosis/sleep-model.js";

export const DEFAULT_JOBS = 8;

export interface ArenaArgs {
  name: string;
  split?: string;
  engine?: string;
  cli?: string;
  backend?: string;
  model?: string;
  effort?: string;
  models?: string;
  candidates?: string;
  provider?: string;
  jobs?: number;
  noCache?: boolean;
  dryRun?: boolean;
  arenaRunId?: string;
}

export function candidateEntries(assetDir: string): Record<string, string> {
  const dir = path.join(assetDir, "candidates");
  const out: Record<string, string> = {};
  if (!isDir(dir)) return out;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
    if (entry.isFile() && entry.name.startsWith("challenger_") && entry.name.endsWith(".md")) {
      out[entry.name.slice(0, -3)] = path.join(dir, entry.name);
    } else if (entry.isDirectory() && entry.name.startsWith("challenger_")) {
      const skillMd = path.join(dir, entry.name, "SKILL.md");
      if (isFile(skillMd)) out[entry.name] = skillMd;
    }
  }
  return out;
}

export function promotionInputs(assetDir: string, suitePath: string): Record<string, string> {
  const cfg = parseYamlMapping(paths.configPath);
  const settings: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(cfg)) {
    if (k === "judge" || k === "budget" || k.startsWith("judge_") || k.startsWith("default_")) {
      if (k !== "default_jobs") settings[k] = v;
    }
  }
  const sortedKeys = Object.keys(settings).sort();
  const normalized: Record<string, unknown> = {};
  for (const k of sortedKeys) normalized[k] = settings[k];
  return {
    suite: fileSha256(suitePath),
    meta: fileSha256(path.join(assetDir, "meta.yaml")),
    settings: crypto.createHash("sha256").update(JSON.stringify(normalized)).digest("hex"),
    pricing: fileSha256(paths.pricingPath),
  };
}

function buildGenerationPrompt(
  candId: string,
  candText: string,
  caseInput: string,
): string {
  if (candId === "bare") {
    return (
      "Solve the following task directly and accurately without any external skill instructions.\n\n" +
      `## Task\n${caseInput}\n`
    );
  }
  return (
    "Follow the provided skill instructions carefully to solve the task below.\n\n" +
    `## Skill Instructions\n${candText}\n\n` +
    `## Task\n${caseInput}\n`
  );
}

function parseJudgeResponse(raw: string): { score: number; pass: boolean; reason: string } {
  let text = raw.trim();
  if (text.startsWith("```")) {
    text = text.replace(/^```[a-zA-Z0-9_-]*\s*|\s*```$/g, "").trim();
  }
  const match = /\{[\s\S]*\}/.exec(text);
  if (match) {
    try {
      const obj = JSON.parse(match[0]);
      const score = Math.max(0, Math.min(100, toFloat(obj.score ?? 0)));
      const pass = typeof obj.pass === "boolean" ? obj.pass : score >= 70;
      const reason = String(obj.reason ?? "").trim() || "Evaluated by judge";
      return { score, pass, reason };
    } catch {
      // fallback
    }
  }
  return { score: 0, pass: false, reason: `Judge parse error: ${text.slice(0, 120)}` };
}

function parseBatchJudgeResponse(
  raw: string,
  expectedCandidates: string[],
): Record<string, { score: number; pass: boolean; reason: string }> {
  let text = raw.trim();
  if (text.startsWith("```")) {
    text = text.replace(/^```[a-zA-Z0-9_-]*\s*|\s*```$/g, "").trim();
  }
  const match = /\{[\s\S]*\}/.exec(text);
  if (!match) return {};
  try {
    const obj = JSON.parse(match[0]);
    const container = obj.results && typeof obj.results === "object" && !Array.isArray(obj.results) ? obj.results : obj;
    const out: Record<string, { score: number; pass: boolean; reason: string }> = {};
    for (const cid of expectedCandidates) {
      const entry = container[cid];
      if (!entry || typeof entry !== "object") continue;
      const score = Math.max(0, Math.min(100, toFloat(entry.score ?? 0)));
      const pass = typeof entry.pass === "boolean" ? entry.pass : score >= 70;
      const reason = String(entry.reason ?? "").trim() || "Evaluated by batch judge";
      out[cid] = { score, pass, reason };
    }
    return out;
  } catch {
    return {};
  }
}

async function runPool<T, R>(items: T[], concurrency: number, fn: (item: T) => Promise<R>): Promise<R[]> {
  const results = new Array<R>(items.length);
  let nextIdx = 0;
  const workers = Array.from({ length: Math.max(1, Math.min(concurrency, items.length)) }, async () => {
    while (nextIdx < items.length) {
      const i = nextIdx++;
      results[i] = await fn(items[i]);
    }
  });
  await Promise.all(workers);
  return results;
}

export function summarizeArenaResults(
  details: Array<Record<string, any>>,
  candidateMeta: Record<string, { chars: number; budgetLimits: Record<string, any> }>,
): Array<Record<string, any>> {
  const byCand = new Map<string, Array<Record<string, any>>>();
  for (const row of details) {
    const cid = String(row.candidate ?? "");
    const list = byCand.get(cid) ?? [];
    list.push(row);
    byCand.set(cid, list);
  }

  const summaries: Array<Record<string, any>> = [];
  for (const [cid, rows] of byCand.entries()) {
    const total = rows.length;
    const passed = rows.filter((r) => r.pass === true && !r.error).length;
    const errors = rows.filter((r) => Boolean(r.error)).length;
    const avgScore = total > 0 ? rows.reduce((a, r) => a + toFloat(r.score), 0) / total : 0;
    const avgLatency = total > 0 ? rows.reduce((a, r) => a + toFloat(r.latency_sec), 0) / total : 0;
    const totalIn = rows.reduce((a, r) => a + toInt(r.usage?.input_tokens), 0);
    const totalOut = rows.reduce((a, r) => a + toInt(r.usage?.output_tokens), 0);
    const totalCost = rows.reduce((a, r) => a + toFloat(r.cost_usd), 0);
    const budgetVerified = rows.length > 0 && rows.every((r) => r.budget_check?.verified === true);
    summaries.push({
      id: cid,
      total,
      passed,
      errors,
      avg_score: Math.round(avgScore * 10) / 10,
      avg_latency: Math.round(avgLatency * 100) / 100,
      total_input_tokens: totalIn,
      total_output_tokens: totalOut,
      total_cost_usd: Math.round(totalCost * 100000) / 100000,
      prompt_chars: candidateMeta[cid]?.chars ?? 0,
      budget_verified: budgetVerified,
      budget_limits: candidateMeta[cid]?.budgetLimits ?? {},
    });
  }
  const order = (id: string) => (id === "champion" ? 0 : id === "bare" ? 1 : 2);
  summaries.sort((a, b) => order(a.id) - order(b.id) || a.id.localeCompare(b.id));
  return summaries;
}

export async function cmdArena(args: ArenaArgs): Promise<number> {
  // Support comma-separated --models matrix (e.g. claude:default@low,codex:default@medium)
  if (args.models && args.models.trim()) {
    const targets = args.models.split(",").map((t) => t.trim()).filter(Boolean);
    const modelConcurrency = Math.min(targets.length, 3);
    const codes = await runPool(targets, modelConcurrency, async (target) => {
      const [cliAndModel, eff = ""] = target.split("@");
      const [targetCli, targetModel = ""] = cliAndModel.split(":");
      return await cmdArena({
        ...args,
        models: "",
        cli: targetCli || args.cli,
        model: targetModel === "default" ? "" : targetModel || args.model,
        effort: eff || args.effort,
      });
    });
    return codes.find((c) => c !== 0) ?? 0;
  }

  const assetDir = path.join(paths.assetsDir, args.name);
  if (!isDir(assetDir)) {
    console.error(`Error: asset '${args.name}' not found (${paths.assetsDir})`);
    return 1;
  }
  const metaPath = path.join(assetDir, "meta.yaml");
  if (!isFile(metaPath)) {
    console.error(`Error: missing ${metaPath}`);
    return 1;
  }
  const meta = parseYamlMapping(metaPath);
  const cfg = parseYamlMapping(paths.configPath);
  const pricing = parseYamlMapping(paths.pricingPath);
  const split = args.split || "holdout";
  const suitePath = path.join(assetDir, "evals", `${split}.yaml`);
  if (!isFile(suitePath)) {
    console.error(`Error: eval suite not found: ${suitePath}`);
    return 1;
  }
  const cases = parseEvalCasesYaml(suitePath);
  if (cases.length === 0) {
    console.error(`Error: eval suite '${suitePath}' has 0 cases.`);
    return 1;
  }

  const championPath = resolveChampionPath(assetDir, meta);
  if (!championPath) {
    console.error(`Error: Champion file not found for '${args.name}'`);
    return 1;
  }

  const allCandidates: Record<string, string | null> = {
    champion: championPath,
    bare: null,
    ...candidateEntries(assetDir),
  };
  let selectedIds = Object.keys(allCandidates);
  if (args.candidates) {
    const wanted = new Set(args.candidates.split(",").map((s) => s.trim()).filter(Boolean));
    selectedIds = selectedIds.filter((id) => wanted.has(id));
  }
  if (selectedIds.length === 0) {
    console.error("Error: no matching candidates selected.");
    return 1;
  }

  const resolved = resolveBackend(cfg, args.backend ?? "", args.cli ?? "");
  const cliName = resolved.cli ?? resolveDefaultCli(cfg, args.cli ?? "");
  const model = (args.model || String(cfg.default_model ?? "")).trim();
  const effort = (args.effort || String(cfg.default_effort ?? "")).trim().toLowerCase();
  if (effort && !(VALID_EFFORTS as readonly string[]).includes(effort)) {
    console.error(`Error: invalid effort '${effort}'`);
    return 1;
  }
  const jobs = Math.max(1, args.jobs || Number(process.env.SKILL_WALKER_JOBS || cfg.default_jobs || DEFAULT_JOBS));
  const budget = Budget.fromMeta(meta);

  console.log(
    `Arena [${args.name}] split=${split} backend=${resolved.mode}` +
      `${resolved.cli ? `(${resolved.cli})` : resolved.apiProvider ? `(${resolved.apiProvider.provider})` : ""} ` +
      `model=${model || "default"} cases=${cases.length} candidates=${selectedIds.join(",")}`,
  );

  if (args.dryRun) {
    console.log(`[dry-run] Would evaluate ${cases.length} case(s) x ${selectedIds.length} candidate(s) (jobs=${jobs}).`);
    return 0;
  }

  // Host-agent delegation mode when no terminal CLI or API key is available
  if (resolved.mode === "host") {
    const jobItems: Array<{ item_id: string; candidate: string; case_id: string; prompt: string }> = [];
    for (const cid of selectedIds) {
      const cPath = allCandidates[cid];
      const cText = cPath ? fs.readFileSync(cPath, "utf-8") : "";
      for (const c of cases) {
        const caseId = String(c.id ?? "case");
        jobItems.push({
          item_id: `${cid}__${caseId}`,
          candidate: cid,
          case_id: caseId,
          prompt: buildGenerationPrompt(cid, cText, String(c.input ?? "")),
        });
      }
    }
    const manifest = createHostJob({
      asset: args.name,
      split,
      hostAgent: resolved.hostAgent ?? "host-agent",
      items: jobItems,
    });
    console.log(`\n[host-mode] Created host-agent evaluation job: ${manifest.job_id}`);
    console.log(`  Manifest : ${path.join(paths.jobsDir, `${manifest.job_id}.json`)}`);
    console.log(`  Items    : ${manifest.items.length} prompt(s) (${selectedIds.join(", ")})`);
    console.log("  Next     : Execute each item via host subagent and submit in one shot:");
    console.log(`             skill-walker job submit-batch ${manifest.job_id} --file <results.json> --finalize`);
    console.log(`             (or per item: skill-walker job submit ${manifest.job_id} --item <item_id> --output "<text>")`);
    return 0;
  }

  if (resolved.mode === "none") {
    console.error(`Error: ${resolved.reason}`);
    return 1;
  }

  const cacheDir = path.join(paths.homeDir, "cache");
  const cacheEnabled = !args.noCache && cfg.cache?.enabled !== false;
  const cacheTtl = Number(cfg.cache?.ttl_days ?? 14);
  const judgeCli = String(cfg.judge?.cli ?? "").trim() || cliName;
  const judgeModel = String(cfg.judge?.model ?? "").trim() || model;
  const judgeEffort = String(cfg.judge?.effort ?? "low").trim();

  const beforeInputs = promotionInputs(assetDir, suitePath);
  const beforeBundles: Record<string, Record<string, string>> = {};
  const candidateMeta: Record<string, { chars: number; budgetLimits: Record<string, any> }> = {};
  const candidateTexts: Record<string, string> = {};
  const candidateBundleMap: Record<string, Record<string, Buffer> | null> = {};
  for (const cid of selectedIds) {
    const cPath = allCandidates[cid];
    if (cPath) {
      const text = fs.readFileSync(cPath, "utf-8");
      candidateTexts[cid] = text;
      candidateBundleMap[cid] = bundleFiles(cPath);
      beforeBundles[cid] = bundleHashes(cPath);
      candidateMeta[cid] = { chars: text.length, budgetLimits: budget.toLimits() };
    } else {
      candidateTexts[cid] = "";
      candidateBundleMap[cid] = null;
      candidateMeta[cid] = { chars: 0, budgetLimits: budget.toLimits() };
    }
  }

  const judgeResolved = resolveBackend(cfg, args.backend ?? "", judgeCli);

  interface Task {
    cid: string;
    caseObj: Record<string, string>;
  }
  const tasks: Task[] = [];
  for (const cid of selectedIds) {
    for (const caseObj of cases) {
      tasks.push({ cid, caseObj });
    }
  }

  const runId = historyId();
  args.arenaRunId = runId;

  interface GenItem {
    cid: string;
    caseId: string;
    caseInput: string;
    expected: string;
    rubric: string;
    output: string;
    latencySec: number;
    usage: Record<string, any>;
    errMsg: string;
    judgeKey: string;
    score: number;
    pass: boolean;
    reason: string;
    judged: boolean;
  }

  // Phase 1: Parallel candidate generation (with pre-loaded files & content-hash cache)
  const genItems: GenItem[] = await runPool(tasks, jobs, async (task) => {
    const caseId = String(task.caseObj.id ?? "case");
    const caseInput = String(task.caseObj.input ?? "");
    const expected = String(task.caseObj.expected ?? "");
    const rubric = String(task.caseObj.rubric ?? "Matches expected behavior accurately and concisely");
    const cText = candidateTexts[task.cid] ?? "";
    const filesMap = candidateBundleMap[task.cid] ?? null;
    const prompt = buildGenerationPrompt(task.cid, cText, caseInput);

    let output = "";
    let latencySec = 0;
    let usage: Record<string, any> = {};
    let errMsg = "";

    const genKey = makeGenKey({
      cliName: resolved.cli ?? resolved.apiProvider?.provider ?? "api",
      model,
      effort,
      prompt,
      bundleFilesMap: filesMap,
      caseId,
      caseInput,
    });

    const cachedGen = cacheEnabled ? loadCacheEntry(cacheDir, "gen", genKey, cacheTtl) : null;
    if (cachedGen && artifactsValid(cachedGen.usage?.artifacts)) {
      output = String(cachedGen.output ?? "");
      latencySec = toFloat(cachedGen.latency_sec);
      usage = cachedGen.usage ?? {};
    } else {
      const artifactDir = path.join(paths.reportsDir, "artifacts", runId, task.cid, caseId);
      try {
        const { result } = await runModelPrompt(cfg, {
          backend: args.backend,
          cli: args.cli,
          resolved,
          prompt,
          timeoutSec: budget.timeout_sec,
          isolated: true,
          model,
          effort,
          workspaceFiles: filesMap,
          artifactDir,
          evaluation: true,
          allowTools: task.cid !== "bare",
          budget,
        });
        output = result.text;
        latencySec = result.elapsedSec;
        usage = result.usage;
        if (cacheEnabled) {
          saveCacheEntry(cacheDir, "gen", genKey, { output, latency_sec: latencySec, usage });
        }
      } catch (err: any) {
        errMsg = err?.message ?? String(err);
      }
    }

    const judgeKey = errMsg
      ? ""
      : makeJudgeKey({
          judgeCli,
          judgeModel,
          judgeEffort,
          output,
          expected,
          rubric,
          artifacts: usage.artifacts,
        });

    let score = 0;
    let pass = false;
    let reason = errMsg || "";
    let judged = Boolean(errMsg);
    if (!errMsg && cacheEnabled) {
      const cachedJudge = loadCacheEntry(cacheDir, "judge", judgeKey, cacheTtl);
      if (cachedJudge) {
        score = toFloat(cachedJudge.score);
        pass = Boolean(cachedJudge.pass);
        reason = String(cachedJudge.reason ?? "");
        judged = true;
      }
    }

    return {
      cid: task.cid,
      caseId,
      caseInput,
      expected,
      rubric,
      output,
      latencySec,
      usage,
      errMsg,
      judgeKey,
      score,
      pass,
      reason,
      judged,
    };
  });

  // Phase 2: Batch Judge grouped by case_id (reduces judge calls by ~75% when evaluating multiple candidates)
  const unjudgedByCase = new Map<string, GenItem[]>();
  for (const item of genItems) {
    if (item.judged) continue;
    const list = unjudgedByCase.get(item.caseId) ?? [];
    list.push(item);
    unjudgedByCase.set(item.caseId, list);
  }

  const judgeSingle = async (item: GenItem): Promise<void> => {
    const judgePrompt =
      "You are a strict, impartial evaluator. Score the response from 0 to 100.\n" +
      'Respond with RAW JSON ONLY: {"score": 0-100, "pass": true|false, "reason": "one-line reason"}\n\n' +
      `## Input\n${item.caseInput}\n\n` +
      `## Expected\n${item.expected}\n\n` +
      `## Rubric\n${item.rubric}\n\n` +
      `## Model Output\n${item.output.slice(0, 8000)}\n`;
    try {
      const { result: jRes } = await runModelPrompt(cfg, {
        backend: args.backend,
        cli: judgeCli,
        resolved: judgeResolved,
        prompt: judgePrompt,
        timeoutSec: 90,
        isolated: true,
        model: judgeModel,
        effort: judgeEffort,
        allowTools: false,
      });
      const parsed = parseJudgeResponse(jRes.text);
      item.score = parsed.score;
      item.pass = parsed.pass;
      item.reason = parsed.reason;
      item.judged = true;
      if (cacheEnabled) saveCacheEntry(cacheDir, "judge", item.judgeKey, parsed);
    } catch (err: any) {
      item.errMsg = `Judge failed: ${err?.message ?? err}`;
      item.reason = item.errMsg;
      item.judged = true;
    }
  };

  await runPool([...unjudgedByCase.values()], jobs, async (group) => {
    if (group.length === 1) {
      await judgeSingle(group[0]);
      return;
    }
    const sample = group[0];
    const perCandCap = Math.max(2000, Math.floor(14000 / group.length));
    const outputsSection = group
      .map((item) => `### Candidate: ${item.cid}\n${item.output.slice(0, perCandCap)}`)
      .join("\n\n");
    const batchPrompt =
      "You are a strict, impartial evaluator. Score each candidate response independently from 0 to 100 against the Expected output and Rubric.\n" +
      'Respond with RAW JSON ONLY matching: {"results": {"<candidate_id>": {"score": 0-100, "pass": true|false, "reason": "one-line reason"}}}\n' +
      `Required candidate IDs: ${JSON.stringify(group.map((g) => g.cid))}\n\n` +
      `## Input\n${sample.caseInput}\n\n` +
      `## Expected\n${sample.expected}\n\n` +
      `## Rubric\n${sample.rubric}\n\n` +
      `## Candidate Outputs\n${outputsSection}\n`;

    let parsedBatch: Record<string, { score: number; pass: boolean; reason: string }> = {};
    try {
      const { result: jRes } = await runModelPrompt(cfg, {
        backend: args.backend,
        cli: judgeCli,
        resolved: judgeResolved,
        prompt: batchPrompt,
        timeoutSec: 120,
        isolated: true,
        model: judgeModel,
        effort: judgeEffort,
        allowTools: false,
      });
      parsedBatch = parseBatchJudgeResponse(jRes.text, group.map((g) => g.cid));
    } catch {
      // Fall back to individual judging below
    }

    const missing: GenItem[] = [];
    for (const item of group) {
      const hit = parsedBatch[item.cid];
      if (hit) {
        item.score = hit.score;
        item.pass = hit.pass;
        item.reason = hit.reason;
        item.judged = true;
        if (cacheEnabled) saveCacheEntry(cacheDir, "judge", item.judgeKey, hit);
      } else {
        missing.push(item);
      }
    }
    if (missing.length > 0) {
      await Promise.all(missing.map((m) => judgeSingle(m)));
    }
  });

  const details = genItems.map((item) => {
    const budgetCheck = budget.check(item.usage, item.latencySec, item.output);
    const costUsd = computeCostUsd(item.usage, model, pricing);
    return {
      candidate: item.cid,
      case_id: item.caseId,
      score: item.score,
      pass: !item.errMsg && item.pass,
      reason: item.reason,
      error: item.errMsg || undefined,
      output: item.output,
      latency_sec: Math.round(item.latencySec * 100) / 100,
      cost_usd: Math.round(costUsd * 100000) / 100000,
      usage: item.usage,
      artifacts: item.usage.artifacts ?? {},
      budget_check: budgetCheck,
    };
  });

  const summaries = summarizeArenaResults(details, candidateMeta);
  const byId = new Map(summaries.map((s) => [s.id, s]));
  const champSum = byId.get("champion") ?? null;
  const bareSum = byId.get("bare") ?? null;
  const bVerdict = bareVerdict(champSum?.avg_score, bareSum?.avg_score);

  const afterInputs = promotionInputs(assetDir, suitePath);
  const inputsChanged = JSON.stringify(beforeInputs) !== JSON.stringify(afterInputs);

  const promotionGates: Record<string, Record<string, any>> = {};
  for (const cid of selectedIds) {
    if (!cid.startsWith("challenger_")) continue;
    const cPath = allCandidates[cid];
    if (!cPath) continue;
    const cCheck = checkContract(assetDir, cPath, championPath);
    promotionGates[cid] = promotionGate(cCheck, byId.get(cid) ?? null, champSum, split);
  }

  const errorCount = details.filter((d) => Boolean(d.error)).length;
  const report: Record<string, any> = {
    run_id: runId,
    generated_at: new Date().toISOString(),
    asset: args.name,
    split,
    engine: resolved.mode === "api" ? "api" : "cli",
    cli: cliName,
    model: model || "default",
    effort,
    verdict: bVerdict.badge,
    bare_delta: bVerdict.delta,
    promotion: Object.entries(promotionGates)
      .filter(([, g]) => g.eligible)
      .map(([id]) => id)
      .join(", ") || "Keep Champion",
    summaries,
    details,
    promotion_gates: promotionGates,
    run_meta: { error_count: errorCount, backend: resolved.mode },
    evaluation: {
      promotion_inputs: beforeInputs,
      inputs_changed: inputsChanged,
      bundles: beforeBundles,
    },
  };

  fs.mkdirSync(paths.reportsDir, { recursive: true });
  const resultPath = path.join(paths.reportsDir, `${args.name}-${split}-${cliName}-result.json`);
  writeJsonAtomically(resultPath, report);
  writeHistory("arena", runId, dashboardReport(report));

  const mdLines = [
    `# Arena Report: ${args.name} (${split})`,
    "",
    `- Verdict: **${bVerdict.badge}**`,
    `- Backend: \`${resolved.mode}\` (${cliName}, model=${model || "default"})`,
    "",
    "| Candidate | Avg Score | Passed | Latency | Chars | Budget |",
    "| --- | ---: | ---: | ---: | ---: | --- |",
    ...summaries.map(
      (s) =>
        `| ${s.id} | ${s.avg_score.toFixed(1)} | ${s.passed}/${s.total} | ${s.avg_latency.toFixed(1)}s | ${s.prompt_chars} | ${s.budget_verified ? "OK" : "EST"} |`,
    ),
    "",
  ];
  if (Object.keys(promotionGates).length > 0) {
    mdLines.push(gatesMarkdown(promotionGates));
  }
  const mdPath = path.join(paths.reportsDir, `${args.name}-${split}-${cliName}-report.md`);
  fs.writeFileSync(mdPath, mdLines.join("\n"), "utf-8");

  console.log(`\nVerdict: ${bVerdict.badge}`);
  printTable(
    ["Candidate", "Avg Score", "Passed", "Errors", "Latency", "Chars"],
    summaries.map((s) => [
      s.id,
      s.avg_score.toFixed(1),
      `${s.passed}/${s.total}`,
      String(s.errors),
      `${s.avg_latency.toFixed(1)}s`,
      String(s.prompt_chars),
    ]),
  );
  console.log(`\nSaved: ${resultPath}`);
  return errorCount > 0 ? 1 : 0;
}
