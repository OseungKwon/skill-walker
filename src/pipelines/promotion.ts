/**
 * Promotion preview, fail-closed gate re-evaluation, unified diff, and backup-protected apply.
 */
import fs from "node:fs";
import path from "node:path";
import { checkContract, gatesMarkdown, promotionGate, type ReplacementGateContext } from "../core/contracts.js";
import {
  checkCoverage,
  checkPreservation,
  evaluateReplacementVerdict,
  extractInventory,
  findCaseRegressions,
  loadApprovedDrops,
  loadInventory,
} from "../core/inventory.js";
import { MANIFEST, bundleFiles, bundleHashes, installBundle } from "../core/packages.js";
import {
  WALKER_CMD,
  historyId,
  isDir,
  isFile,
  loadJsonState,
  parseEvalCasesRaw,
  parseYamlMapping,
  paths,
  resolveChampionPath,
  writeHistory,
} from "../core/workspace.js";
import { promotionInputs } from "./arena.js";

export function findLatestHoldoutReport(assetName: string): string | null {
  if (!isDir(paths.reportsDir)) return null;
  const prefix = `${assetName}-holdout-`;
  const suffix = "-result.json";
  const matches = fs
    .readdirSync(paths.reportsDir)
    .filter((f) => f.startsWith(prefix) && f.endsWith(suffix))
    .map((f) => path.join(paths.reportsDir, f))
    .sort((a, b) => fs.statSync(b).mtimeMs - fs.statSync(a).mtimeMs);
  return matches[0] ?? null;
}

export function resolveGateMode(meta: Record<string, any>, explicit = "", def = "strict"): "fast" | "strict" {
  const m = explicit.trim().toLowerCase();
  if (m === "fast" || m === "strict") return m;
  const mm = String(meta.mode ?? "").trim().toLowerCase();
  if (mm === "fast" || mm === "strict") return mm;
  return def as "fast" | "strict";
}

export function evaluateFastGate(
  champRow: Record<string, any> | null,
  candRow: Record<string, any> | null,
  contractStatus = "UNVERIFIED",
): [boolean, string, string[]] {
  const badges: string[] = [];
  if (!champRow || !candRow) return [false, "Missing Champion or candidate holdout scorecard", badges];
  const total = Number(candRow.total ?? 0);
  const passed = Number(candRow.passed ?? 0);
  const errors = Number(candRow.errors ?? 0);
  if (total <= 0) return [false, "Holdout report has 0 evaluated cases", badges];
  if (errors > 0) return [false, `Candidate had ${errors} execution error(s)`, badges];
  if (passed < total) return [false, `Candidate passed ${passed}/${total} holdout cases (regression)`, badges];
  const cScore = Number(champRow.avg_score ?? 0);
  const tScore = Number(candRow.avg_score ?? 0);
  const cChars = Number(champRow.prompt_chars ?? 0);
  const tChars = Number(candRow.prompt_chars ?? 0);
  if (total < 3) {
    return [false, `Holdout sample too small (${total} < 3); add more cases to prevent overfitting`, badges];
  }
  if (cChars > 0 && cChars < 400 && tChars > cChars * 3) {
    return [false, `Champion looks like an unsynced stub (${cChars} chars); run prep first`, badges];
  }
  if (tScore < cScore) return [false, `Score regression (${tScore.toFixed(1)} < Champion ${cScore.toFixed(1)})`, badges];
  if (tScore === cScore && cChars > 0 && tChars > cChars) {
    return [false, `No score gain and longer prompt (${tChars} > ${cChars} chars)`, badges];
  }
  if (!candRow.budget_verified || !champRow.budget_verified) badges.push("estimated budget counters");
  if (contractStatus !== "PASS") badges.push(`contract ${contractStatus}`);
  if (total < 5) badges.push(`small holdout sample (${total})`);
  let reason = "PASS (fast mode: no holdout regression or errors)";
  if (badges.length > 0) reason += ` · warnings: ${badges.join(", ")}`;
  return [true, reason, badges];
}

export function buildReplacementContext(
  assetDir: string,
  champion: string,
  candidate: string,
  candidateId: string,
  report?: Record<string, any> | null,
): ReplacementGateContext {
  const inventory = loadInventory(assetDir) ?? (isFile(champion) ? extractInventory(champion) : null);
  const approvedDrops = loadApprovedDrops(assetDir);
  const preservation = inventory ? checkPreservation(inventory, candidate, approvedDrops) : null;
  const evalCases = [
    ...parseEvalCasesRaw(path.join(assetDir, "evals", "dev.yaml")),
    ...parseEvalCasesRaw(path.join(assetDir, "evals", "holdout.yaml")),
  ];
  const coverage = inventory && evalCases.length > 0 ? checkCoverage(inventory, evalCases) : null;
  const regressions = findCaseRegressions(report?.details, candidateId);
  return { preservation, coverage, regressions };
}

export function formatReplacementSummary(
  ctx: ReplacementGateContext,
  champRow: Record<string, any> | null,
  candRow: Record<string, any> | null,
  contractStatus: string,
): { verdict: "SAFE_TO_REPLACE" | "PARTIAL" | "BLOCKED"; lines: string[] } {
  const lines: string[] = [];
  if (ctx.preservation) {
    const c = ctx.preservation.counts;
    lines.push(
      `  Preservation : ${ctx.preservation.preserved}/${ctx.preservation.total} capabilities preserved (${c.kept_in_skill} in SKILL.md, ${c.moved_to_reference} in references/, ${c.moved_to_script} in scripts/${c.approved_drop > 0 ? `, ${c.approved_drop} approved drop` : ""}, ${c.dropped_unjustified} dropped)`,
    );
    for (const drop of ctx.preservation.unjustified_drops.slice(0, 8)) {
      lines.push(`    - [BLOCK] ${drop.id}: ${drop.reason}`);
    }
    if (ctx.preservation.unjustified_drops.length > 8) {
      lines.push(`    - ... (${ctx.preservation.unjustified_drops.length - 8} more missing)`);
    }
  }
  if (ctx.coverage) {
    lines.push(`  Coverage     : ${ctx.coverage.covered}/${ctx.coverage.total} covered by evals`);
    if (ctx.coverage.uncovered > 0) {
      const sample = ctx.coverage.uncovered_ids.slice(0, 6).join(", ");
      lines.push(
        `    - [UNCOVERED] ${sample}${ctx.coverage.uncovered > 6 ? `, ... (+${ctx.coverage.uncovered - 6})` : ""}`,
      );
    }
  }
  const regs = ctx.regressions ?? [];
  lines.push(`  Regressions  : ${regs.length} case regression(s)`);
  for (const r of regs.slice(0, 5)) {
    lines.push(`    - [REGRESSION] ${r.case_id}: Champion ${r.champion_score} -> Candidate ${r.candidate_score}`);
  }

  let improvementOk = false;
  if (champRow && candRow) {
    const cTotal = Number(champRow.total ?? 0);
    const tTotal = Number(candRow.total ?? 0);
    const cRate = cTotal > 0 ? ((Number(champRow.passed ?? 0) / cTotal) * 100).toFixed(1) : "0.0";
    const tRate = tTotal > 0 ? ((Number(candRow.passed ?? 0) / tTotal) * 100).toFixed(1) : "0.0";
    const cChars = Number(champRow.prompt_chars ?? 0);
    const tChars = Number(candRow.prompt_chars ?? 0);
    const pct = cChars > 0 ? Math.round(((tChars - cChars) / cChars) * 100) : 0;
    lines.push(
      `  Improvement  : Pass rate ${cRate}% -> ${tRate}% · Always-loaded SKILL.md ${(cChars / 1024).toFixed(1)}KB -> ${(tChars / 1024).toFixed(1)}KB (${pct >= 0 ? "+" : ""}${pct}%)`,
    );
    const qualityGain =
      Number(candRow.passed ?? 0) > Number(champRow.passed ?? 0) ||
      Number(candRow.avg_score ?? 0) >= Number(champRow.avg_score ?? 0) + 2 ||
      Number(candRow.avg_score ?? 0) > Number(champRow.avg_score ?? 0);
    const dietGain =
      Number(candRow.passed ?? 0) >= Number(champRow.passed ?? 0) &&
      cChars > 0 &&
      tChars <= cChars * 0.7 &&
      !(Number(champRow.avg_latency ?? 0) > 0 && Number(candRow.avg_latency ?? 0) > Number(champRow.avg_latency ?? 0) * 1.05);
    improvementOk = qualityGain || dietGain;
  }

  const verdict = evaluateReplacementVerdict({
    preservation: ctx.preservation,
    coverage: ctx.coverage,
    regressions: regs,
    improvementOk,
    contractOk: contractStatus === "PASS",
  });
  lines.push(`  Verdict      : ${verdict}`);
  return { verdict, lines };
}

export function promotionDecision(
  report: Record<string, any>,
  assetDir: string,
  champion: string,
  candidate: string,
  candidateId: string,
  mode: "fast" | "strict",
  contractCheck?: Record<string, any>,
): [boolean, string, string[]] {
  if (report.asset !== path.basename(assetDir) || report.split !== "holdout") {
    return [false, "No current gated holdout Arena report", []];
  }
  const evidence = report.evaluation ?? {};
  const binding = evidence.promotion_inputs;
  const suite = path.join(assetDir, "evals", "holdout.yaml");
  if (binding) {
    const bundles = evidence.bundles ?? {};
    if (
      evidence.inputs_changed ||
      !isFile(suite) ||
      JSON.stringify(binding) !== JSON.stringify(promotionInputs(assetDir, suite)) ||
      JSON.stringify(bundles.champion) !== JSON.stringify(bundleHashes(champion)) ||
      JSON.stringify(bundles[candidateId]) !== JSON.stringify(bundleHashes(candidate))
    ) {
      return [false, "Arena inputs changed; rerun Arena", []];
    }
  } else {
    return [false, "Arena input binding missing; rerun Arena", []];
  }

  const check = contractCheck ?? checkContract(assetDir, candidate, champion);
  const summaries: Array<Record<string, any>> = report.summaries ?? [];
  const champRow = summaries.find((r) => r.id === "champion") ?? null;
  const candRow = summaries.find((r) => r.id === candidateId) ?? null;
  const replacement = buildReplacementContext(assetDir, champion, candidate, candidateId, report);

  if (replacement.preservation && !replacement.preservation.ok) {
    const sample = replacement.preservation.unjustified_drops
      .slice(0, 5)
      .map((i) => i.id)
      .join(", ");
    return [
      false,
      `BLOCKED (dropped_unjustified): ${replacement.preservation.dropped} capability(ies) missing (${sample}${replacement.preservation.dropped > 5 ? ", ..." : ""})`,
      ["dropped_unjustified"],
    ];
  }
  if ((replacement.regressions ?? []).length > 0) {
    const sample = (replacement.regressions ?? []).map((r) => r.case_id).slice(0, 5).join(", ");
    return [false, `BLOCKED (regression): failed previously passing case(s) (${sample})`, ["regression"]];
  }

  if (mode === "fast") {
    return evaluateFastGate(champRow, candRow, check.status);
  }
  const fresh = promotionGate(check, candRow, champRow, "holdout", replacement);
  const recorded = (report.promotion_gates ?? {})[candidateId] ?? {};
  if (!fresh.eligible) return [false, (fresh.reasons ?? []).join("; "), []];
  if (!fresh.snapshot || JSON.stringify(recorded.snapshot) !== JSON.stringify(fresh.snapshot)) {
    return [false, "Arena input binding missing or stale; rerun Arena", []];
  }
  return [true, "SAFE_TO_REPLACE (current verified evidence + lossless preservation + matching holdout Arena)", []];
}

function simpleUnifiedDiff(before: string, after: string, fromName: string, toName: string): string[] {
  if (before === after) return [];
  const a = before.split(/\r?\n/);
  const b = after.split(/\r?\n/);
  const lines = [`--- ${fromName}`, `+++ ${toName}`];
  const maxLen = Math.max(a.length, b.length);
  for (let i = 0; i < maxLen; i++) {
    if (a[i] === b[i]) continue;
    if (i < a.length) lines.push(`-${a[i]}`);
    if (i < b.length) lines.push(`+${b[i]}`);
  }
  return lines;
}

function updateLastVerified(metaPath: string, isoDate: string): void {
  const text = fs.readFileSync(metaPath, "utf-8");
  const updated = /^last_verified:.*$/m.test(text)
    ? text.replace(/^last_verified:.*$/m, `last_verified: "${isoDate}"`)
    : `${text.trimEnd()}\nlast_verified: "${isoDate}"\n`;
  fs.writeFileSync(metaPath, updated, "utf-8");
}

export function cmdPromote(args: {
  name: string;
  candidate: string;
  mode?: string;
  apply?: boolean;
  fullDiff?: boolean;
  onRefresh?: () => void;
}): number {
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
  const championPath = resolveChampionPath(assetDir, meta);
  if (!championPath) {
    console.error(`Error: Champion file not found for '${args.name}'`);
    return 1;
  }

  const rawCand = args.candidate.trim();
  if (!/^challenger_[a-z0-9_-]+(?:\.md)?$/.test(rawCand)) {
    console.error("Error: expected a local challenger_<name> candidate");
    return 1;
  }
  const candId = rawCand.endsWith(".md") ? rawCand.slice(0, -3) : rawCand;
  const pkgEntry = path.join(assetDir, "candidates", candId, "SKILL.md");
  const fileEntry = path.join(assetDir, "candidates", `${candId}.md`);
  const candPath = isFile(pkgEntry) ? pkgEntry : fileEntry;
  if (!isFile(candPath)) {
    console.error(`Error: candidate file not found: ${candPath}`);
    return 1;
  }

  const champText = fs.readFileSync(championPath, "utf-8");
  const candText = fs.readFileSync(candPath, "utf-8");
  const deltaPct = champText.length > 0 ? ((candText.length - champText.length) / champText.length) * 100 : 0;

  console.log(`Promotion preview: ${args.name} <- ${candId}`);
  console.log(`  Champion : ${championPath} (${champText.split(/\r?\n/).length} lines / ${champText.length} chars)`);
  console.log(
    `  Candidate: ${candPath} (${candText.split(/\r?\n/).length} lines / ${candText.length} chars, ${deltaPct >= 0 ? "+" : ""}${deltaPct.toFixed(1)}%)`,
  );

  const mode = resolveGateMode(meta, args.mode ?? "", "strict");
  const contractCheck = checkContract(assetDir, candPath, championPath);
  let applyAllowed = false;
  let gateReason = "No current gated holdout Arena report";
  const latestReport = findLatestHoldoutReport(args.name);
  let rep: Record<string, any> = {};

  if (latestReport) {
    rep = loadJsonState(latestReport);
    console.log(`  Mode     : ${mode}`);
    console.log(`  Report   : ${path.basename(latestReport)}`);
    const [ok, reason] = promotionDecision(rep, assetDir, championPath, candPath, candId, mode, contractCheck);
    applyAllowed = ok;
    gateReason = reason;
  } else {
    console.log("  Report   : none (run arena --split holdout first)");
  }

  console.log(`  Gate     : ${gateReason}`);
  const replacementCtx = buildReplacementContext(assetDir, championPath, candPath, candId, latestReport ? rep : null);
  const repSummaries: Array<Record<string, any>> = latestReport ? (rep.summaries ?? []) : [];
  const repSummary = formatReplacementSummary(
    replacementCtx,
    repSummaries.find((r) => r.id === "champion") ?? null,
    repSummaries.find((r) => r.id === candId) ?? null,
    contractCheck.status,
  );
  for (const ln of repSummary.lines) console.log(ln);
  console.log(gatesMarkdown({ [candId]: { ...contractCheck, eligible: applyAllowed } }));

  const beforeFiles = bundleFiles(championPath);
  let afterFiles = bundleFiles(candPath);
  if (!(MANIFEST in afterFiles)) {
    afterFiles = { [path.basename(championPath)]: fs.readFileSync(candPath) };
  }
  const diffLines: string[] = [];
  for (const name of Array.from(new Set([...Object.keys(beforeFiles), ...Object.keys(afterFiles)])).sort()) {
    diffLines.push(
      ...simpleUnifiedDiff(
        (beforeFiles[name] ?? Buffer.alloc(0)).toString("utf-8"),
        (afterFiles[name] ?? Buffer.alloc(0)).toString("utf-8"),
        `champion/${name}`,
        `${candId}/${name}`,
      ),
    );
  }
  console.log("\n--- Changes (diff) ---");
  const maxLines = args.fullDiff ? diffLines.length : 80;
  for (const ln of diffLines.slice(0, maxLines)) console.log(ln);
  if (!args.fullDiff && diffLines.length > maxLines) {
    console.log(`... (${diffLines.length - maxLines} more lines; use --full-diff to view all)`);
  }

  if (!args.apply) {
    const modeFlag = mode === "fast" ? " --mode fast" : "";
    console.log("\n[preview] No files were modified.");
    console.log(`Back up and apply: ${WALKER_CMD} promote ${args.name} ${candId}${modeFlag} --apply`);
    return 0;
  }

  if (applyAllowed) {
    const currentReport = findLatestHoldoutReport(args.name);
    const currentCheck = checkContract(assetDir, candPath, championPath);
    if (
      currentReport !== latestReport ||
      JSON.stringify(currentReport ? loadJsonState(currentReport) : {}) !== JSON.stringify(rep) ||
      JSON.stringify(currentCheck) !== JSON.stringify(contractCheck)
    ) {
      applyAllowed = false;
      gateReason = "Inputs or evidence changed during preview; rerun promote";
    } else {
      const [ok, reason] = promotionDecision(rep, assetDir, championPath, candPath, candId, mode, currentCheck);
      applyAllowed = ok;
      gateReason = reason;
    }
  }

  if (!applyAllowed) {
    console.error(`\n[blocked] Promotion denied: ${gateReason}`);
    return 2;
  }

  const stamp = new Date().toISOString().replace(/[-:]/g, "").replace(/\.\d+Z$/, "");
  const backupDir = path.join(paths.backupsDir, args.name);
  fs.mkdirSync(backupDir, { recursive: true });
  const backupPath = path.join(backupDir, `${stamp}-${path.basename(championPath)}`);
  fs.copyFileSync(championPath, backupPath);

  if (isFile(path.join(path.dirname(candPath), MANIFEST))) {
    const pkgBackup = path.join(backupDir, `${stamp}-package`);
    installBundle(candPath, championPath, pkgBackup);
  } else {
    if (fs.existsSync(path.join(path.dirname(championPath), MANIFEST))) {
      throw new Error("A packaged Champion requires a packaged challenger");
    }
    fs.writeFileSync(championPath, candText, "utf-8");
  }

  updateLastVerified(metaPath, new Date().toISOString().slice(0, 10));
  const eventId = historyId();
  writeHistory("promotion", eventId, {
    run_id: eventId,
    generated_at: new Date().toISOString(),
    asset: args.name,
    candidate: candId,
    arena_run_id: rep.run_id ?? "",
    before: contractCheck.snapshot?.champion_bundle_sha256,
    after: bundleHashes(championPath),
  });
  args.onRefresh?.();

  console.log(`\n[promoted] Applied ${candId} -> ${championPath}`);
  console.log(`  Backup   : ${backupPath}`);
  return 0;
}
