/**
 * Contract management, independent verification, failure-trace capture, and host-job commands.
 */
import fs from "node:fs";
import path from "node:path";
import { Budget } from "../core/budgets.js";
import {
  ContractError,
  buildVerificationRecord,
  checkContract,
  draftContract,
  gatesMarkdown,
  loadContract,
  parseReviewerJson,
  promotionGate,
  stageEvidenceFiles,
} from "../core/contracts.js";
import { bundleHashes, saveCandidateRationale, writeGeneratedBundle } from "../core/packages.js";
import { TraceError, extractCaseHeuristic, loadTraceText, parseTraceExtractorJson } from "../core/traces.js";
import {
  dashboardReport,
  expandHome,
  historyId,
  isDir,
  isFile,
  loadJsonState,
  parseEvalCasesYaml,
  parseYamlMapping,
  paths,
  printTable,
  resolveChampionPath,
  writeHistory,
  writeJsonAtomically,
  yamlQuote,
} from "../core/workspace.js";
import { HostJobSubmission, listHostJobs, loadHostJob, submitHostJobBatch, submitHostJobItem } from "../adapters/host-adapter.js";
import { runModelPrompt } from "../adapters/runner.js";
import { bareVerdict } from "../diagnosis/sleep-model.js";
import { candidateEntries, promotionInputs, summarizeArenaResults } from "./arena.js";
import { findLatestHoldoutReport } from "./promotion.js";

function collectArenaArtifactPaths(assetName: string, candidateId: string): string[] {
  const latest = findLatestHoldoutReport(assetName);
  if (!latest) return [];
  const raw = loadJsonState(latest);
  const rows = Array.isArray(raw.details) ? raw.details : Array.isArray(raw.results) ? raw.results : [];
  const out: string[] = [];
  const seen = new Set<string>();
  for (const row of rows) {
    if (!row || String(row.candidate ?? "") !== candidateId) continue;
    const artifacts = row.artifacts;
    if (!artifacts || typeof artifacts !== "object") continue;
    for (const rec of Object.values(artifacts) as any[]) {
      const pStr = String(rec?.path ?? "").trim();
      if (!pStr) continue;
      const full = expandHome(pStr);
      if (isFile(full)) {
        const resolved = fs.realpathSync(full);
        if (!seen.has(resolved) && !resolved.split(path.sep).includes("evals") && path.basename(resolved) !== "holdout.yaml") {
          seen.add(resolved);
          out.push(resolved);
        }
      }
    }
  }
  return out;
}

export function cmdContract(args: {
  name: string;
  candidate?: string;
  output?: string;
  init?: boolean;
  force?: boolean;
}): number {
  const asset = path.join(paths.assetsDir, args.name);
  if (!isDir(asset)) {
    console.error(`Error: asset '${args.name}' not found (${paths.assetsDir})`);
    return 1;
  }
  const meta = parseYamlMapping(path.join(asset, "meta.yaml"));

  if (args.init) {
    const reqPath = path.join(asset, "requirements.json");
    if (fs.existsSync(reqPath) && !args.force) {
      console.error(`Error: ${reqPath} already exists (use --force to overwrite)`);
      return 1;
    }
    const devPath = path.join(asset, "evals", "dev.yaml");
    const devCases = isFile(devPath) ? parseEvalCasesYaml(devPath) : [];
    const draft = draftContract(asset, meta, devCases);
    fs.writeFileSync(reqPath, JSON.stringify(draft, null, 2) + "\n", "utf-8");
    console.log(`Generated unapproved contract draft: ${reqPath}`);
    console.log(`  ${draft.requirements.length} requirement(s), ${draft.references.length} reference(s)`);
    console.log("  Next: review requirements.json and set approved=true with approved_by.");
    return 0;
  }

  const champion = resolveChampionPath(asset, meta);
  if (!champion) {
    console.error("Error: Champion not found");
    return 1;
  }
  let targetPaths: Record<string, string> = { champion, ...candidateEntries(asset) };
  if (args.candidate) {
    const wanted = args.candidate.replace(/\.md$/, "");
    if (!(wanted in targetPaths)) {
      console.error("Error: candidate not found");
      return 1;
    }
    targetPaths = { [wanted]: targetPaths[wanted] };
  }
  const checks: Record<string, Record<string, any>> = {};
  for (const [cid, p] of Object.entries(targetPaths)) {
    checks[cid] = checkContract(asset, p, champion);
  }
  if (args.output) {
    const outPath = expandHome(args.output);
    fs.mkdirSync(path.dirname(outPath), { recursive: true });
    fs.writeFileSync(outPath, JSON.stringify({ asset: args.name, contract_checks: checks }, null, 2) + "\n", "utf-8");
  }
  const displayGates: Record<string, Record<string, any>> = {};
  for (const [cid, c] of Object.entries(checks)) displayGates[cid] = { ...c, eligible: false };
  console.log(gatesMarkdown(displayGates));
  return Object.values(checks).every((c) => c.status === "PASS") ? 0 : 2;
}

export async function cmdVerify(args: {
  name: string;
  candidate: string;
  evidence?: string[];
  fromArena?: boolean;
  reviewer?: string;
  cli?: string;
  backend?: string;
  model?: string;
  effort?: string;
  dryRun?: boolean;
  onRefresh?: () => void;
}): Promise<number> {
  const asset = path.join(paths.assetsDir, args.name);
  if (!isDir(asset)) {
    console.error(`Error: asset '${args.name}' not found (${paths.assetsDir})`);
    return 1;
  }
  const meta = parseYamlMapping(path.join(asset, "meta.yaml"));
  const champion = resolveChampionPath(asset, meta);
  if (!champion) {
    console.error("Error: Champion not found");
    return 1;
  }
  const candId = args.candidate.replace(/\.md$/, "");
  let candPath: string | null = null;
  if (candId === "champion") {
    candPath = champion;
  } else {
    const pkg = path.join(asset, "candidates", candId, "SKILL.md");
    const flat = path.join(asset, "candidates", `${candId}.md`);
    candPath = isFile(pkg) ? pkg : isFile(flat) ? flat : null;
  }
  if (!candPath) {
    console.error(`Error: candidate '${args.candidate}' not found`);
    return 1;
  }

  let contract: Record<string, any>;
  let contractText: string;
  try {
    [contract, contractText] = loadContract(asset);
  } catch (err: any) {
    console.error(`Error: ${err?.message ?? err}`);
    return 2;
  }

  const sources = (args.evidence ?? []).map((p) => expandHome(p));
  if (args.fromArena || sources.length === 0) {
    for (const p of collectArenaArtifactPaths(args.name, candId)) {
      if (!sources.includes(p)) sources.push(p);
    }
  }
  const verificationPath = path.join(asset, "verification", `${candId}.json`);
  console.log(`Independent contract verification (verify): ${args.name} / ${candId}`);
  console.log(`  Candidate  : ${candPath}`);
  console.log(`  Evidence   : ${sources.length} file(s)`);
  console.log(`  Output     : ${verificationPath}`);

  if (args.dryRun) {
    console.log(`  Mode       : ${args.cli ? `independent (${args.cli})` : "scaffold (UNVERIFIED)"}`);
    console.log("\n[dry-run] Verification plan checked; no files written.");
    return 0;
  }

  let evidenceMap: Record<string, string>;
  try {
    evidenceMap = stageEvidenceFiles(asset, candId, sources);
  } catch (err: any) {
    console.error(`Error: ${err?.message ?? err}`);
    return 2;
  }

  let reqResults: Record<string, { status: string; reason: string }> | undefined;
  let reviewedBy = (args.reviewer ?? "").trim();

  if (args.cli || args.backend === "api") {
    if (Object.keys(evidenceMap).length === 0) {
      console.error("Error: independent verification requires at least 1 evidence file (--evidence or --from-arena).");
      return 2;
    }
    const cfg = parseYamlMapping(paths.configPath);
    const model = (args.model || String(cfg.default_model ?? "")).trim();
    const effort = (args.effort || String(cfg.default_effort ?? "")).trim();
    const snippets: string[] = [];
    for (const [rel, digest] of Object.entries(evidenceMap)) {
      const full = path.resolve(asset, rel);
      const size = fs.statSync(full).size;
      const body = fs.readFileSync(full, "utf-8").slice(0, 4000);
      snippets.push(`### Evidence: ${rel} (sha256=${digest.slice(0, 12)}..., ${size} bytes)\n${body}`);
    }
    const reqIds = contract.requirements.map((r: any) => String(r.id));
    const prompt =
      "You are an independent contract verifier for skill-walker.\n" +
      "Inspect the candidate and staged evidence files against every requirement.\n" +
      'Respond with RAW JSON ONLY: {"requirements": {"<id>": {"status": "PASS|FAIL|UNVERIFIED", "reason": "..."}}}\n' +
      `Required IDs: ${JSON.stringify(reqIds)}\n\n` +
      `## Contract & References\n${contractText}\n\n` +
      `## Candidate\n${fs.readFileSync(candPath, "utf-8").slice(0, 8000)}\n\n` +
      `## Staged Evidence Files\n${snippets.join("\n\n")}\n`;
    const { result, resolved } = await runModelPrompt(cfg, {
      backend: args.backend,
      cli: args.cli,
      prompt,
      timeoutSec: 180,
      isolated: true,
      model,
      effort,
      allowTools: false,
    });
    try {
      reqResults = parseReviewerJson(result.text, reqIds);
    } catch (err: any) {
      console.error(`Error: failed to parse reviewer response: ${err?.message ?? err}`);
      return 2;
    }
    reviewedBy = reviewedBy || `independent-${resolved.mode}:${resolved.cli ?? resolved.apiProvider?.provider ?? "api"}:${model || "default"}`;
  } else {
    reviewedBy = reviewedBy || "scaffold:pending-human-review";
  }

  let record: Record<string, any>;
  try {
    record = buildVerificationRecord(asset, candPath, champion, reviewedBy, evidenceMap, reqResults);
  } catch (err: any) {
    console.error(`Error: ${err?.message ?? err}`);
    return 2;
  }

  fs.mkdirSync(path.dirname(verificationPath), { recursive: true });
  fs.writeFileSync(verificationPath, JSON.stringify(record, null, 2) + "\n", "utf-8");
  console.log(`Saved verification record: ${verificationPath}`);
  const check = checkContract(asset, candPath, champion);
  console.log(gatesMarkdown({ [candId]: { ...check, eligible: false } }));
  args.onRefresh?.();
  return check.status === "PASS" ? 0 : 2;
}

export async function cmdCapture(args: {
  name: string;
  input?: string;
  expected?: string;
  fromTrace?: string;
  cli?: string;
  backend?: string;
  model?: string;
  split?: string;
  rubric?: string;
  reason?: string;
  dryRun?: boolean;
}): Promise<number> {
  const assetDir = path.join(paths.assetsDir, args.name);
  if (!isDir(assetDir)) {
    console.error(`Error: asset '${args.name}' not found (${paths.assetsDir})`);
    return 1;
  }
  let inp = (args.input ?? "").trim();
  let expected = (args.expected ?? "").trim();
  let rubric = (args.rubric ?? "").trim();
  let reason = (args.reason ?? "").trim();

  if (args.fromTrace?.trim()) {
    let traceText: string;
    try {
      traceText = loadTraceText(args.fromTrace.trim());
    } catch (err: any) {
      console.error(`Error: ${err?.message ?? err}`);
      return 1;
    }
    if (args.cli) {
      const cfg = parseYamlMapping(paths.configPath);
      const prompt =
        "Extract a single reusable dev evaluation case from the following failure trace.\n" +
        'Respond with RAW JSON ONLY: {"input": "...", "expected": "...", "rubric": "...", "reason": "..."}\n\n' +
        `## Trace\n${traceText}\n`;
      const { result } = await runModelPrompt(cfg, {
        backend: args.backend,
        cli: args.cli,
        prompt,
        timeoutSec: 120,
        isolated: true,
        model: (args.model || String(cfg.default_model ?? "")).trim(),
        allowTools: false,
      });
      try {
        const extracted = parseTraceExtractorJson(result.text);
        inp = inp || extracted.input;
        expected = expected || extracted.expected;
        rubric = rubric || extracted.rubric;
        reason = reason || extracted.reason;
      } catch (err: any) {
        console.error(`Error: ${err instanceof TraceError ? err.message : err}`);
        return 1;
      }
    } else {
      const extracted = extractCaseHeuristic(traceText);
      inp = inp || extracted.input;
      expected = expected || extracted.expected;
      rubric = rubric || extracted.rubric;
      reason = reason || extracted.reason;
    }
  }

  if (!inp || !expected) {
    console.error("Error: provide --input and --expected, or use --from-trace <file>.");
    return 1;
  }

  const split = args.split || "dev";
  const evalPath = path.join(assetDir, "evals", `${split}.yaml`);
  fs.mkdirSync(path.dirname(evalPath), { recursive: true });
  const existing = parseEvalCasesYaml(evalPath);
  let maxNum = 0;
  for (const c of existing) {
    const m = /(\d+)$/.exec(String(c.id ?? ""));
    if (m) maxNum = Math.max(maxNum, Number(m[1]));
  }
  const caseId = maxNum > 0 ? `${split}-${String(maxNum + 1).padStart(3, "0")}` : `${split}-${Date.now()}`;
  reason = reason || `Captured via CLI on ${new Date().toISOString().slice(0, 10)}`;
  rubric = rubric || "Matches expected behavior accurately and concisely";

  const entry = [
    "",
    `- id: ${caseId}`,
    `  input: ${yamlQuote(inp)}`,
    `  expected: ${yamlQuote(expected)}`,
    `  rubric: ${yamlQuote(rubric)}`,
    `  captured_reason: ${yamlQuote(reason)}`,
    "",
  ].join("\n");

  if (args.dryRun) {
    console.log(`[dry-run] Case preview for ${evalPath}:${entry}`);
    return 0;
  }
  fs.appendFileSync(evalPath, entry, "utf-8");
  console.log(`Added case ${caseId}: ${evalPath}`);
  return 0;
}

export function cmdJob(args: {
  action: string;
  jobId?: string;
  item?: string;
  output?: string;
  outputFile?: string;
  file?: string;
  jsonInput?: string;
  finalize?: boolean;
  score?: number;
  pass?: string;
  reason?: string;
  onRefresh?: () => void;
}): number {
  if (args.action === "list") {
    const jobs = listHostJobs();
    if (jobs.length === 0) {
      console.log(`No host-delegation jobs (${paths.jobsDir}).`);
      return 0;
    }
    printTable(
      ["Job ID", "Kind", "Asset", "Split", "Host", "Progress", "Status"],
      jobs.map((j) => {
        const done = j.items.filter((i) => i.status !== "pending").length;
        return [j.job_id, j.kind, j.asset || "-", j.split || "-", j.host_agent, `${done}/${j.items.length}`, j.status];
      }),
    );
    return 0;
  }

  if (args.action === "submit") {
    if (!args.jobId || !args.item) {
      console.error("Error: job submit requires <job_id> and --item <item_id>");
      return 1;
    }
    const text = args.outputFile ? fs.readFileSync(expandHome(args.outputFile), "utf-8") : (args.output ?? "");
    const passVal =
      args.pass === "true" ? true : args.pass === "false" ? false : undefined;
    const updated = submitHostJobItem(args.jobId, args.item, text, {
      score: typeof args.score === "number" && Number.isFinite(args.score) ? args.score : undefined,
      pass: passVal,
      reason: args.reason || undefined,
    });
    const done = updated.items.filter((i) => i.status !== "pending").length;
    console.log(`Submitted ${args.item} (${done}/${updated.items.length}, status=${updated.status})`);
    return 0;
  }

  if (args.action === "submit-batch") {
    if (!args.jobId) {
      console.error("Error: job submit-batch requires <job_id> and --file <path> or --json <payload>");
      return 1;
    }
    let raw = "";
    if (args.file) {
      raw = fs.readFileSync(expandHome(args.file), "utf-8");
    } else if (args.jsonInput) {
      raw = args.jsonInput;
    } else {
      console.error("Error: provide --file <results.json> or --json '<array>'");
      return 1;
    }
    let parsed: any;
    try {
      parsed = JSON.parse(raw);
    } catch (err: any) {
      console.error(`Error: invalid JSON payload: ${err?.message ?? err}`);
      return 1;
    }
    const entries: HostJobSubmission[] = Array.isArray(parsed)
      ? parsed
      : Array.isArray(parsed?.items)
        ? parsed.items
        : [];
    if (entries.length === 0) {
      console.error("Error: batch payload must be a non-empty JSON array (or { items: [...] })");
      return 1;
    }
    const updated = submitHostJobBatch(args.jobId, entries);
    const done = updated.items.filter((i) => i.status !== "pending").length;
    console.log(`Submitted ${entries.length} item(s) in batch (${done}/${updated.items.length}, status=${updated.status})`);
    if (args.finalize && updated.status === "completed") {
      return cmdJob({ action: "finalize", jobId: args.jobId, onRefresh: args.onRefresh });
    }
    return 0;
  }

  if (args.action === "show" || args.action === "finalize") {
    if (!args.jobId) {
      console.error(`Error: job ${args.action} requires <job_id>`);
      return 1;
    }
    const job = loadHostJob(args.jobId);
    if (!job) {
      console.error(`Error: job '${args.jobId}' not found`);
      return 1;
    }
    if (args.action === "show") {
      console.log(JSON.stringify(job, null, 2));
      return 0;
    }
    const pending = job.items.filter((i) => i.status === "pending");
    if (pending.length > 0) {
      console.error(`Error: ${pending.length} item(s) still pending in job ${job.job_id}`);
      return 2;
    }

    if (job.kind === "evolve") {
      const assetDir = path.join(paths.assetsDir, job.asset);
      const candDir = path.join(assetDir, "candidates");
      fs.mkdirSync(candDir, { recursive: true });
      for (const item of job.items) {
        let raw = String(item.output ?? "").trim();
        if (raw.startsWith("```")) raw = raw.replace(/^```[a-zA-Z0-9_-]*\s*|\s*```$/g, "").trim();
        const targetDir = path.join(candDir, item.candidate);
        if (fs.existsSync(targetDir)) fs.rmSync(targetDir, { recursive: true, force: true });
        try {
          const written = writeGeneratedBundle(raw, targetDir);
          console.log(`  Wrote bundle: ${written}`);
          const ratPath = saveCandidateRationale(raw, candDir, item.candidate);
          if (ratPath) console.log(`  Saved rationale: ${ratPath}`);
        } catch {
          const mdOut = path.join(candDir, `${item.candidate}.md`);
          fs.writeFileSync(mdOut, raw + "\n", "utf-8");
          console.log(`  Wrote candidate markdown: ${mdOut}`);
        }
      }
      console.log(`Finalized host evolve job ${job.job_id} (${job.items.length} candidate(s)).`);
      return 0;
    }

    if (job.kind === "critic" || job.kind === "radar") {
      const text = job.items.map((i) => String(i.output ?? "")).join("\n\n");
      const today = new Date().toISOString().slice(0, 10);
      const outPath =
        job.kind === "critic"
          ? path.join(paths.reportsDir, `${job.asset}-critic-${today}.md`)
          : path.join(paths.radarPatternsDir, `${today}.md`);
      fs.mkdirSync(path.dirname(outPath), { recursive: true });
      fs.writeFileSync(outPath, text + "\n", "utf-8");
      console.log(`Finalized host ${job.kind} job ${job.job_id}: ${outPath}`);
      return 0;
    }

    // Default: finalize arena host job into standard Arena report + BRIEFING refresh
    const assetDir = path.join(paths.assetsDir, job.asset);
    if (isDir(assetDir)) {
      const meta = parseYamlMapping(path.join(assetDir, "meta.yaml"));
      const championPath = resolveChampionPath(assetDir, meta);
      const suitePath = path.join(assetDir, "evals", `${job.split}.yaml`);
      const budget = Budget.fromMeta(meta);
      const allCands: Record<string, string | null> = {
        champion: championPath,
        bare: null,
        ...candidateEntries(assetDir),
      };
      const candidateMeta: Record<string, { chars: number; budgetLimits: Record<string, any> }> = {};
      const bundles: Record<string, Record<string, string>> = {};
      for (const [cid, cPath] of Object.entries(allCands)) {
        if (cPath && isFile(cPath)) {
          candidateMeta[cid] = { chars: fs.readFileSync(cPath, "utf-8").length, budgetLimits: budget.toLimits() };
          bundles[cid] = bundleHashes(cPath);
        } else {
          candidateMeta[cid] = { chars: 0, budgetLimits: budget.toLimits() };
        }
      }

      const details = job.items.map((item) => {
        const score = typeof item.score === "number" ? item.score : 100;
        const pass = typeof item.pass === "boolean" ? item.pass : !item.error && score >= 70;
        const usage = item.usage ?? {};
        return {
          candidate: item.candidate,
          case_id: item.case_id,
          score,
          pass: !item.error && pass,
          reason: item.reason ?? (item.error || "Evaluated via host-agent delegation"),
          error: item.error,
          output: item.output ?? "",
          latency_sec: item.elapsed_sec ?? 1.0,
          cost_usd: 0,
          usage,
          artifacts: {},
          budget_check: budget.check(usage, item.elapsed_sec ?? 1.0, item.output ?? ""),
        };
      });

      const summaries = summarizeArenaResults(details, candidateMeta);
      const byId = new Map(summaries.map((s) => [s.id, s]));
      const champSum = byId.get("champion") ?? null;
      const bareSum = byId.get("bare") ?? null;
      const bv = bareVerdict(champSum?.avg_score, bareSum?.avg_score);

      const promotionGates: Record<string, Record<string, any>> = {};
      if (championPath) {
        for (const [cid, cPath] of Object.entries(allCands)) {
          if (!cid.startsWith("challenger_") || !cPath) continue;
          const cCheck = checkContract(assetDir, cPath, championPath);
          promotionGates[cid] = promotionGate(cCheck, byId.get(cid) ?? null, champSum, job.split);
        }
      }

      const runId = historyId();
      const report = {
        run_id: runId,
        generated_at: new Date().toISOString(),
        asset: job.asset,
        split: job.split,
        engine: "host",
        cli: "host",
        model: job.host_agent,
        effort: "",
        verdict: bv.badge,
        bare_delta: bv.delta,
        promotion:
          Object.entries(promotionGates)
            .filter(([, g]) => g.eligible)
            .map(([id]) => id)
            .join(", ") || "Keep Champion",
        summaries,
        details,
        promotion_gates: promotionGates,
        run_meta: { error_count: details.filter((d) => Boolean(d.error)).length, backend: "host", job_id: job.job_id },
        evaluation: {
          promotion_inputs: isFile(suitePath) ? promotionInputs(assetDir, suitePath) : {},
          inputs_changed: false,
          bundles,
        },
      };

      fs.mkdirSync(paths.reportsDir, { recursive: true });
      const resultPath = path.join(paths.reportsDir, `${job.asset}-${job.split}-host-result.json`);
      writeJsonAtomically(resultPath, report);
      writeHistory("arena", runId, dashboardReport(report));
      args.onRefresh?.();
      console.log(`Finalized host job ${job.job_id} (${job.items.length} completed item(s)) -> ${resultPath}`);
      console.log(`Verdict: ${bv.badge}`);
      return 0;
    }

    console.log(`Finalized host job ${job.job_id} (${job.items.length} completed item(s)).`);
    return 0;
  }

  console.error(`Error: unknown job action '${args.action}' (expected: list, show, submit, submit-batch, finalize)`);
  return 1;
}
