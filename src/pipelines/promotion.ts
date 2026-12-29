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
  verifyBundledScripts,
  type ScriptCheckResult,
} from "../core/inventory.js";
import { MANIFEST, bundleFiles, bundleHashes, installBundle, loadCandidateRationale } from "../core/packages.js";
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

export interface ExtendedReplacementContext extends ReplacementGateContext {
  scripts?: ScriptCheckResult | null;
}

export function buildReplacementContext(
  assetDir: string,
  champion: string,
  candidate: string,
  candidateId: string,
  report?: Record<string, any> | null,
): ExtendedReplacementContext {
  const inventory = loadInventory(assetDir) ?? (isFile(champion) ? extractInventory(champion) : null);
  const approvedDrops = loadApprovedDrops(assetDir);
  const preservation = inventory ? checkPreservation(inventory, candidate, approvedDrops) : null;
  const evalCases = [
    ...parseEvalCasesRaw(path.join(assetDir, "evals", "dev.yaml")),
    ...parseEvalCasesRaw(path.join(assetDir, "evals", "holdout.yaml")),
  ];
  const coverage = inventory && evalCases.length > 0 ? checkCoverage(inventory, evalCases) : null;
  const regressions = findCaseRegressions(report?.details, candidateId);
  const scripts = verifyBundledScripts(candidate);
  return { preservation, coverage, regressions, scripts };
}

export function formatReplacementSummary(
  ctx: ExtendedReplacementContext,
  champRow: Record<string, any> | null,
  candRow: Record<string, any> | null,
  contractStatus: string,
): { verdict: "SAFE_TO_REPLACE" | "PARTIAL" | "BLOCKED"; lines: string[] } {
  const lines: string[] = [];
  const regs = ctx.regressions ?? [];
  const safetyParts: string[] = [];
  const issueLines: string[] = [];

  if (ctx.preservation) {
    if (ctx.preservation.ok) {
      safetyParts.push(`기존 기능 빠짐 없음 (${ctx.preservation.preserved}/${ctx.preservation.total})`);
    } else {
      safetyParts.push(`빠진 기능 ${ctx.preservation.dropped}개`);
      for (const drop of ctx.preservation.unjustified_drops.slice(0, 6)) {
        issueLines.push(`    - [기능 누락] ${drop.title || drop.id}: ${drop.reason}`);
      }
      if (ctx.preservation.unjustified_drops.length > 6) {
        issueLines.push(`    - ... 외 ${ctx.preservation.unjustified_drops.length - 6}개 더 있어요.`);
      }
    }
  }
  if (ctx.coverage && !ctx.coverage.ok) {
    safetyParts.push(`미검증 기능 ${ctx.coverage.uncovered}개`);
    const sample = ctx.coverage.uncovered_ids.slice(0, 5).join(", ");
    issueLines.push(
      `    - [미검증 기능] ${sample}${ctx.coverage.uncovered > 5 ? ` 외 ${ctx.coverage.uncovered - 5}개` : ""}`,
    );
  }
  if (regs.length === 0) {
    safetyParts.push("기존 통과 사례 모두 유지");
  } else {
    safetyParts.push(`기존 통과 사례 ${regs.length}건 하락`);
    for (const r of regs.slice(0, 5)) {
      issueLines.push(`    - [사례 하락] ${r.case_id}: 현재 스킬 ${r.champion_score}점 -> 수정안 ${r.candidate_score}점`);
    }
  }
  if (ctx.scripts && ctx.scripts.total > 0) {
    if (ctx.scripts.ok) {
      safetyParts.push(`스크립트 실행 정상 (${ctx.scripts.passed}/${ctx.scripts.total})`);
    } else {
      safetyParts.push(`스크립트 오류 ${ctx.scripts.failures.length}건`);
      for (const f of ctx.scripts.failures) {
        issueLines.push(`    - [스크립트 오류] ${f.file}: ${f.reason}`);
      }
    }
  }

  let improvementOk = false;
  let improvementLine = "";
  if (champRow && candRow) {
    const cTotal = Number(champRow.total ?? 0);
    const tTotal = Number(candRow.total ?? 0);
    const cRate = cTotal > 0 ? ((Number(champRow.passed ?? 0) / cTotal) * 100).toFixed(1) : "0.0";
    const tRate = tTotal > 0 ? ((Number(candRow.passed ?? 0) / tTotal) * 100).toFixed(1) : "0.0";
    const cChars = Number(champRow.prompt_chars ?? 0);
    const tChars = Number(candRow.prompt_chars ?? 0);
    const pct = cChars > 0 ? Math.round(((tChars - cChars) / cChars) * 100) : 0;
    improvementLine = `  개선 효과  : 통과율 ${cRate}% -> ${tRate}% · 상시 읽는 분량 ${(cChars / 1024).toFixed(1)}KB -> ${(tChars / 1024).toFixed(1)}KB (${pct >= 0 ? "+" : ""}${pct}%)`;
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
    scripts: ctx.scripts,
    improvementOk,
    contractOk: contractStatus === "PASS",
  });
  const verdictLabel =
    verdict === "SAFE_TO_REPLACE"
      ? "교체 가능"
      : verdict === "PARTIAL"
        ? "확인 후 교체 가능 (계약 승인 또는 예산 확인 필요)"
        : "교체 보류";

  lines.push(`  판정       : ${verdictLabel}`);
  if (safetyParts.length > 0) lines.push(`  안전 점검  : ${safetyParts.join(" · ")}`);
  for (const il of issueLines) lines.push(il);
  if (improvementLine) lines.push(improvementLine);
  lines.push("  검증 범위  : 기능 보존·스크립트 실행·평가 사례 검증 기준 (교체 시 원본 자동 백업)");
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
  if (replacement.scripts && !replacement.scripts.ok) {
    const sample = replacement.scripts.failures.map((f) => f.file).slice(0, 3).join(", ");
    return [false, `BLOCKED (script_error): ${replacement.scripts.failures.length} bundled script(s) failed check (${sample})`, ["script_error"]];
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

  const rationale = loadCandidateRationale(path.join(assetDir, "candidates"), candId);
  if (rationale.length > 0) {
    const labelMap: Record<string, string> = {
      dev_failure: "실패 보완",
      radar: "최신 기법",
      placement_rubric: "배치 기준",
      diet: "단순 정리",
    };
    console.log("\n  변경 근거:");
    for (const r of rationale) {
      const tag = labelMap[r.source] ?? r.source;
      const effStr = r.expected_effect ? ` → ${r.expected_effect}` : "";
      console.log(`    - [${tag}] ${r.change}${effStr}`);
    }
  }
  if (latestReport && Array.isArray(rep.details) && rep.details.length > 0) {
    const champByCase = new Map<string, number>();
    const candByCase = new Map<string, number>();
    for (const d of rep.details) {
      const cid = String(d.case_id ?? "");
      if (!cid) continue;
      if (d.candidate === "champion") champByCase.set(cid, Number(d.score ?? 0));
      else if (d.candidate === candId) candByCase.set(cid, Number(d.score ?? 0));
    }
    const deltaLines: string[] = [];
    for (const [cid, cScore] of champByCase.entries()) {
      const tScore = candByCase.get(cid);
      if (tScore === undefined || tScore === cScore) continue;
      const diff = tScore - cScore;
      deltaLines.push(`    - ${cid}: ${cScore} -> ${tScore} (${diff >= 0 ? "+" : ""}${diff})`);
    }
    if (deltaLines.length > 0) {
      console.log("\n  Holdout score deltas (케이스별 변화):");
      for (const dl of deltaLines) console.log(dl);
    }
  }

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
