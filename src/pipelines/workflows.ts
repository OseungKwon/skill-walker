/**
 * High-level orchestration workflows: prep, auto, and walk.
 */
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { ContractError, checkContract, loadContract, promotionGate } from "../core/contracts.js";
import { checkCoverage, checkPreservation, extractInventory, loadApprovedDrops, loadInventory, saveInventory } from "../core/inventory.js";
import {
  WALKER_CMD,
  expandHome,
  fileSha256,
  historyId,
  isDir,
  isFile,
  iterAssets,
  loadJsonState,
  parseEvalCasesRaw,
  parseYamlMapping,
  paths,
  printTable,
  resolveChampionPath,
  saveJsonState,
  writeHistory,
} from "../core/workspace.js";
import { resolveBackend, resolveDefaultCli } from "../adapters/detect.js";
import { DEFAULT_DISCOVER_DIRS, analyzePortfolio } from "../diagnosis/discover.js";
import { buildImprovementReport, generateBriefingMarkdown } from "../reports/briefing.js";
import { candidateEntries, cmdArena, promotionInputs } from "./arena.js";
import { bundleHashes } from "../core/packages.js";
import { findLatestHoldoutReport } from "./promotion.js";
import { discoverDirsFromConfig, holdoutHealth, registerDiscoveredSkills, registeredAssetMetas } from "./assets.js";
import { cmdEvolve, cmdRadar, findLatestDevReport, latestRadarPattern } from "./evolution.js";
import { evaluateFastGate, promotionDecision, resolveGateMode } from "./promotion.js";
import { cmdVerify } from "./review.js";

const PLACEHOLDER_MARK = "Replace with";

function findLiveSkillFile(name: string, sourcePath?: string): string | null {
  if (sourcePath) {
    const resolved = expandHome(sourcePath.trim());
    if (resolved && isFile(resolved)) return resolved;
  }
  for (const base of DEFAULT_DISCOVER_DIRS) {
    const cand = path.join(expandHome(base), name, "SKILL.md");
    if (isFile(cand)) return cand;
  }
  return null;
}

export function prepAsset(assetDir: string): string[] {
  const notes: string[] = [];
  const metaPath = path.join(assetDir, "meta.yaml");
  const meta = isFile(metaPath) ? parseYamlMapping(metaPath) : {};
  const entry = path.join(assetDir, String(meta.entry_file ?? "SKILL.md"));
  const live = findLiveSkillFile(
    String(meta.name ?? path.basename(assetDir)),
    typeof meta.source_path === "string" ? meta.source_path : "",
  );

  if (isFile(entry) && fs.statSync(entry).size < 400 && live && fs.statSync(live).size > fs.statSync(entry).size) {
    fs.writeFileSync(entry, fs.readFileSync(live, "utf-8"), "utf-8");
    notes.push(`synced stub asset body from live skill file (${live})`);
  }

  for (const split of ["dev", "holdout"]) {
    const evalPath = path.join(assetDir, "evals", `${split}.yaml`);
    if (!isFile(evalPath)) continue;
    const raw = fs.readFileSync(evalPath, "utf-8");
    const lines = raw.split(/(?<=\n)/);
    const header: string[] = [];
    const blocks: string[][] = [];
    for (const ln of lines) {
      if (ln.startsWith("- id:")) blocks.push([ln]);
      else if (blocks.length > 0) blocks[blocks.length - 1].push(ln);
      else header.push(ln);
    }
    const blockTexts = blocks.map((b) => b.join(""));
    const real = blockTexts.filter((b) => !b.includes(PLACEHOLDER_MARK));
    if (real.length > 0 && real.length < blockTexts.length) {
      fs.writeFileSync(evalPath, header.join("") + real.join(""), "utf-8");
      notes.push(`${split}: removed ${blockTexts.length - real.length} placeholder case(s) (${real.length} real kept)`);
    }
    if (real.length > 0 && real.length < 5) {
      notes.push(`${split}: small sample (${real.length} case(s); recommend >= 5 to reduce overfitting)`);
    }
  }

  const reqPath = path.join(assetDir, "requirements.json");
  if (isFile(reqPath)) {
    try {
      if (!JSON.parse(fs.readFileSync(reqPath, "utf-8")).approved) {
        notes.push("behavior contract unapproved: review and approve draft");
      }
    } catch {
      // ignore
    }
  }

  const invSource = live && isFile(live) ? live : isFile(entry) ? entry : null;
  if (invSource) {
    const inv = extractInventory(invSource);
    saveInventory(assetDir, inv);
    const evalCases = [
      ...parseEvalCasesRaw(path.join(assetDir, "evals", "dev.yaml")),
      ...parseEvalCasesRaw(path.join(assetDir, "evals", "holdout.yaml")),
    ];
    if (inv.items.length > 0) {
      const cov = checkCoverage(inv, evalCases);
      notes.push(`inventory: ${inv.items.length} capability(ies) indexed (${cov.covered}/${cov.total} covered by evals)`);
      if (cov.uncovered > 0) {
        const sample = cov.uncovered_ids.slice(0, 6).join(", ");
        notes.push(
          `coverage gap: prioritize evals for ${sample}${cov.uncovered > 6 ? `, ... (+${cov.uncovered - 6})` : ""}`,
        );
      }
    }
  }
  return notes;
}

export interface EvalCountOption {
  tier: "light" | "balanced" | "thorough";
  label: string;
  dev: number;
  holdout: number;
  recommended: boolean;
  reason: string;
  eta: string;
}

export function estimatePipelineEta(opts: {
  devCases: number;
  holdoutCases: number;
  tracksCount?: number;
  jobs?: number;
  effort?: string;
  hasDevBaseline?: boolean;
}): { totalCalls: number; minMin: number; maxMin: number; label: string } {
  const tracks = Math.max(1, opts.tracksCount ?? 2);
  const jobs = Math.max(1, opts.jobs ?? 4);
  const eff = (opts.effort ?? "low").trim().toLowerCase();
  const perEvalSec = eff === "high" ? 42 : eff === "medium" ? 28 : 18;
  const evolveSec = eff === "high" ? 50 : 32;
  const judgeSec = 12;

  const devCalls = opts.hasDevBaseline ? 0 : Math.max(0, opts.devCases);
  const evolveCalls = tracks;
  const holdoutGenCalls = Math.max(0, opts.holdoutCases) * (2 + tracks);
  const holdoutJudgeCalls = Math.max(0, opts.holdoutCases);
  const totalCalls = devCalls + evolveCalls + holdoutGenCalls + holdoutJudgeCalls;

  const rawSec =
    Math.ceil(devCalls / jobs) * perEvalSec +
    evolveSec +
    Math.ceil(holdoutGenCalls / jobs) * perEvalSec +
    Math.ceil(holdoutJudgeCalls / jobs) * judgeSec;

  const minMin = Math.max(0.5, Math.round((rawSec * 0.8) / 60 * 2) / 2);
  const maxMin = Math.max(minMin + 0.5, Math.round((rawSec * 1.25) / 60 * 2) / 2);
  const label = `약 ${minMin}~${maxMin}분 (총 ~${totalCalls}회 호출, 병렬 ${jobs}, 추론 ${eff || "low"})`;
  return { totalCalls, minMin, maxMin, label };
}

export interface EvalCountRecommendation {
  complexity: "simple" | "moderate" | "complex";
  lines: number;
  chars: number;
  sections: number;
  requirements: number;
  options: EvalCountOption[];
  recommended: EvalCountOption;
}

export function recommendEvalCounts(assetDir: string): EvalCountRecommendation {
  const metaPath = path.join(assetDir, "meta.yaml");
  const meta = isFile(metaPath) ? parseYamlMapping(metaPath) : {};
  const entry = path.join(assetDir, String(meta.entry_file ?? "SKILL.md"));
  const live = findLiveSkillFile(
    String(meta.name ?? path.basename(assetDir)),
    typeof meta.source_path === "string" ? meta.source_path : "",
  );
  const textFile =
    isFile(entry) && fs.statSync(entry).size >= 400 ? entry : live ?? (isFile(entry) ? entry : null);
  const text = textFile ? fs.readFileSync(textFile, "utf-8") : "";
  const lines = text ? text.split(/\r?\n/).length : 0;
  const chars = text.length;
  const sections = (text.match(/^#{2,3}\s+/gm) ?? []).length;

  let requirements = 0;
  const reqPath = path.join(assetDir, "requirements.json");
  if (isFile(reqPath)) {
    try {
      const data = JSON.parse(fs.readFileSync(reqPath, "utf-8"));
      if (Array.isArray(data.requirements)) requirements = data.requirements.length;
    } catch {
      // ignore invalid contract
    }
  }

  const qualitativeHint = /말투|어투|문체|블로그|리뷰|디자인|voice|style|tone|writing|blog|design/i.test(
    `${meta.name ?? ""} ${meta.description ?? ""}`,
  );

  let complexity: "simple" | "moderate" | "complex" = "simple";
  if (lines > 140 || chars > 8000 || requirements >= 7 || sections >= 10 || (qualitativeHint && lines > 80)) {
    complexity = "complex";
  } else if (lines > 60 || chars > 3000 || requirements >= 4 || sections >= 5 || qualitativeHint) {
    complexity = "moderate";
  }

  const rawOptions: Array<Omit<EvalCountOption, "eta">> =
    complexity === "simple"
      ? [
          {
            tier: "light",
            label: "가볍게",
            dev: 3,
            holdout: 3,
            recommended: true,
            reason: "규칙이 단순해서 기본 3개씩만 잡아도 과적합 위험이 낮아요.",
          },
          {
            tier: "balanced",
            label: "균형",
            dev: 5,
            holdout: 5,
            recommended: false,
            reason: "예외 상황까지 조금 더 여유 있게 확인하고 싶을 때 적합해요.",
          },
          {
            tier: "thorough",
            label: "꼼꼼히",
            dev: 8,
            holdout: 8,
            recommended: false,
            reason: "여러 프로젝트에서 자주 쓰는 핵심 스킬이라면 권장해요.",
          },
        ]
      : complexity === "moderate"
        ? [
            {
              tier: "light",
              label: "가볍게",
              dev: 3,
              holdout: 3,
              recommended: false,
              reason: "빠르게 확인하기 좋지만 경계 사례가 빠질 수 있어요.",
            },
            {
              tier: "balanced",
              label: "균형",
              dev: 5,
              holdout: 5,
              recommended: true,
              reason: "규칙과 분기가 여럿이라 5개씩 비교하면 과적합을 줄이기 좋아요.",
            },
            {
              tier: "thorough",
              label: "꼼꼼히",
              dev: 8,
              holdout: 8,
              recommended: false,
              reason: "실패 비용이 크거나 결과물 편차가 큰 스킬일 때 적합해요.",
            },
          ]
        : [
            {
              tier: "light",
              label: "가볍게",
              dev: 4,
              holdout: 4,
              recommended: false,
              reason: "빠른 스모크 확인용이에요. 말투·깊이 같은 미묘한 회귀를 놓칠 수 있어요.",
            },
            {
              tier: "balanced",
              label: "균형",
              dev: 6,
              holdout: 6,
              recommended: false,
              reason: "핵심 시나리오와 예외를 고르게 묶기 좋은 기본선이에요.",
            },
            {
              tier: "thorough",
              label: "꼼꼼히",
              dev: 8,
              holdout: 10,
              recommended: true,
              reason: "분량이 길거나 말투·품질 같은 정성 기준이 많아, 넉넉히 잡아야 과적합과 톤 변질을 막아요.",
            },
          ];

  const options: EvalCountOption[] = rawOptions.map((o) => ({
    ...o,
    eta: estimatePipelineEta({ devCases: o.dev, holdoutCases: o.holdout }).label,
  }));

  const recommended = options.find((o) => o.recommended) ?? options[1];
  return { complexity, lines, chars, sections, requirements, options, recommended };
}

export function cmdPrep(args: { name: string }): number {
  const assetDir = path.join(paths.assetsDir, args.name);
  if (!isDir(assetDir)) {
    console.error(`Error: asset '${args.name}' not found (${paths.assetsDir})`);
    return 1;
  }
  const notes = prepAsset(assetDir);
  const rec = recommendEvalCounts(assetDir);
  console.log(`Pre-eval prep: ${args.name}`);
  for (const n of notes.length > 0 ? notes : ["Nothing to clean up"]) console.log(`  - ${n}`);
  console.log(
    `Recommended eval case counts (complexity: ${rec.complexity}, ${rec.lines} lines, ${rec.sections} sections, ${rec.requirements} requirements):`,
  );
  for (const opt of rec.options) {
    const tag = opt.recommended ? " (recommended)" : "";
    console.log(`  - ${opt.label}${tag}: dev ${opt.dev} / holdout ${opt.holdout} · ${opt.eta} — ${opt.reason}`);
  }
  return 0;
}

export async function cmdAuto(args: {
  name: string;
  mode?: string;
  tracks?: string;
  cli?: string;
  backend?: string;
  model?: string;
  effort?: string;
  skipEvolve?: boolean;
  skipVerify?: boolean;
  dryRun?: boolean;
}): Promise<number> {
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
  const resolved = resolveBackend(cfg, args.backend ?? "", args.cli ?? "");
  const cliName = resolved.cli ?? resolveDefaultCli(cfg, args.cli ?? "");
  const model = (args.model || String(cfg.default_model ?? "")).trim();
  const effort = (args.effort || String(cfg.default_effort ?? "")).trim();
  const evalEffort = effort || "low";
  const mode = resolveGateMode(meta, args.mode ?? "", "fast");
  const tracks = args.tracks || "a,b";
  const trackList = tracks.split(",").map((t) => t.trim().toLowerCase()).filter((t) => t === "a" || t === "b");
  const devCount = parseEvalCasesRaw(path.join(assetDir, "evals", "dev.yaml")).length;
  const holdoutCount = parseEvalCasesRaw(path.join(assetDir, "evals", "holdout.yaml")).length;
  const eta = estimatePipelineEta({
    devCases: args.skipEvolve ? 0 : devCount,
    holdoutCases: holdoutCount,
    tracksCount: Math.max(1, trackList.length),
    jobs: Number(cfg.concurrency ?? 4) || 4,
    effort: evalEffort,
    hasDevBaseline: Boolean(findLatestDevReport(args.name)),
  });

  console.log(
    `Auto pipeline: ${args.name} (mode=${mode}, tracks=${tracks}, backend=${resolved.mode}, cli=${cliName}, eval_effort=${evalEffort})`,
  );
  console.log(`Estimated time: ${eta.label}`);
  if (args.dryRun) {
    console.log("\n[dry-run] Pipeline plan verified; no model calls made.");
    return 0;
  }

  for (const n of prepAsset(assetDir)) console.log(`  [prep] ${n}`);

  if (!args.skipEvolve) {
    const devSuite = path.join(assetDir, "evals", "dev.yaml");
    if (resolved.mode !== "host" && isFile(devSuite) && !findLatestDevReport(args.name)) {
      console.log("  [baseline] Running Champion dev benchmark to capture failure diagnostics before evolve...");
      await cmdArena({
        name: args.name,
        split: "dev",
        candidates: "champion",
        cli: args.cli,
        backend: args.backend,
        model,
        effort: evalEffort,
      });
    }
    const rc = await cmdEvolve({
      name: args.name,
      tracks,
      cli: args.cli,
      backend: args.backend,
      model,
      effort,
      archiveExisting: true,
    });
    if (rc !== 0) return rc;
  }

  // Early-skip challengers that already fail lossless preservation before spending holdout LLM calls
  let arenaCandidatesArg: string | undefined;
  const championForPrecheck = resolveChampionPath(assetDir, meta);
  const invForPrecheck = loadInventory(assetDir) ?? (championForPrecheck ? extractInventory(championForPrecheck) : null);
  if (invForPrecheck && invForPrecheck.items.length > 0) {
    const approvedDrops = loadApprovedDrops(assetDir);
    const allCands = candidateEntries(assetDir);
    const survivingChallengers: string[] = [];
    for (const [cid, cPath] of Object.entries(allCands)) {
      const pres = checkPreservation(invForPrecheck, cPath, approvedDrops);
      if (pres.ok) {
        survivingChallengers.push(cid);
      } else {
        console.log(
          `  [early-skip] ${cid}: ${pres.dropped} capability(ies) missing (${pres.unjustified_drops.slice(0, 3).map((i) => i.id).join(", ")}) — skipping holdout Arena`,
        );
      }
    }
    if (survivingChallengers.length < Object.keys(allCands).length) {
      arenaCandidatesArg = ["champion", "bare", ...survivingChallengers].join(",");
    }
  }

  const repTag = resolved.mode === "host" ? "host" : cliName;
  const repPath = findLatestHoldoutReport(args.name) ?? path.join(paths.reportsDir, `${args.name}-holdout-${repTag}-result.json`);

  let reused = false;
  if (args.skipEvolve && isFile(repPath)) {
    const existing = loadJsonState(repPath);
    const suite = path.join(assetDir, "evals", "holdout.yaml");
    const champion = resolveChampionPath(assetDir, meta);
    const ev = existing.evaluation ?? {};
    if (
      existing.asset === args.name &&
      existing.split === "holdout" &&
      !existing.run_meta?.error_count &&
      ev.promotion_inputs &&
      !ev.inputs_changed &&
      isFile(suite) &&
      champion &&
      JSON.stringify(ev.promotion_inputs) === JSON.stringify(promotionInputs(assetDir, suite))
    ) {
      const cands = candidateEntries(assetDir);
      const expectedBundles: Record<string, Record<string, string>> = { champion: bundleHashes(champion) };
      for (const [cid, p] of Object.entries(cands)) expectedBundles[cid] = bundleHashes(p);
      if (JSON.stringify(ev.bundles) === JSON.stringify(expectedBundles)) {
        reused = true;
        console.log("  Reusing latest holdout scores with current verification evidence.");
      }
    }
  }

  if (!reused) {
    const arenaRc = await cmdArena({
      name: args.name,
      split: "holdout",
      candidates: arenaCandidatesArg,
      cli: args.cli,
      backend: args.backend,
      model,
      effort: evalEffort,
    });
    if (arenaRc !== 0) return arenaRc;
  }

  const finalRepPath = findLatestHoldoutReport(args.name) ?? path.join(paths.reportsDir, `${args.name}-holdout-${repTag}-result.json`);
  if (!isFile(finalRepPath)) return 0;
  const rep = loadJsonState(finalRepPath);
  const summaries: Array<Record<string, any>> = rep.summaries ?? [];
  const champRow = summaries.find((s) => s.id === "champion") ?? null;
  const challengers = summaries.filter((s) => String(s.id ?? "").startsWith("challenger_"));
  if (challengers.length === 0) {
    generateBriefingMarkdown();
    return 0;
  }

  const best = challengers.sort((a, b) => Number(b.avg_score) - Number(a.avg_score) || Number(a.prompt_chars) - Number(b.prompt_chars))[0];
  const bestId = String(best.id);

  if (!args.skipVerify && isFile(path.join(assetDir, "requirements.json"))) {
    const gateOk =
      mode === "fast"
        ? evaluateFastGate(champRow, best)[0]
        : promotionGate({ status: "PASS", reasons: [] }, best, champRow, "holdout").eligible;
    if (gateOk) {
      const evidenceFiles: string[] = [];
      const devSuite = path.join(assetDir, "evals", "dev.yaml");
      if (isFile(devSuite)) {
        const devRc = await cmdArena({
          name: args.name,
          split: "dev",
          candidates: bestId,
          cli: args.cli,
          backend: args.backend,
          model,
          effort,
        });
        const devRepPath = path.join(paths.reportsDir, `${args.name}-dev-${cliName}-result.json`);
        if (devRc === 0 && isFile(devRepPath)) {
          const devRep = loadJsonState(devRepPath);
          const evLines = [`# ${bestId} dev Arena output evidence\n`];
          for (const r of devRep.details ?? []) {
            let out = String(r.output ?? "").trim();
            if (out.length > 450) out = `${out.slice(0, 450).trimEnd()}...`;
            evLines.push(`## ${r.case_id ?? ""} — ${r.score ?? ""} (pass=${r.pass ?? ""})\n${out}\n`);
          }
          const evPath = path.join(assetDir, "evidence", bestId, "dev-arena-outputs.md");
          fs.mkdirSync(path.dirname(evPath), { recursive: true });
          fs.writeFileSync(evPath, evLines.join("\n"), "utf-8");
          evidenceFiles.push(evPath);
        }
      }
      await cmdVerify({
        name: args.name,
        candidate: bestId,
        evidence: evidenceFiles,
        fromArena: evidenceFiles.length === 0,
        cli: resolved.mode === "cli" ? cliName : args.cli,
        backend: args.backend || resolved.mode,
        model,
        effort,
      });
    }
  }

  const champion = resolveChampionPath(assetDir, meta);
  const candPath = candidateEntries(assetDir)[bestId];
  const [ok, reason] =
    champion && candPath
      ? promotionDecision(rep, assetDir, champion, candPath, bestId, mode)
      : [false, "Missing Champion or candidate"];

  const imp = buildImprovementReport(args.name, rep, bestId);
  if (imp) {
    fs.writeFileSync(path.join(paths.reportsDir, `${args.name}-improvement.md`), imp, "utf-8");
    console.log(`\n${imp}`);
  }
  console.log(`Decision: ${reason}`);
  if (ok) console.log(`Apply cmd: ${WALKER_CMD} promote ${args.name} ${bestId} --mode ${mode} --apply`);
  generateBriefingMarkdown();
  return 0;
}

function contractFingerprint(assetDir: string): string {
  const reqPath = path.join(assetDir, "requirements.json");
  if (!isFile(reqPath)) return "";
  try {
    const [, ctx] = loadContract(assetDir);
    return crypto.createHash("sha256").update(ctx, "utf-8").digest("hex");
  } catch (err: any) {
    const msg = err instanceof ContractError ? err.message : String(err);
    return crypto.createHash("sha256").update(fs.readFileSync(reqPath, "utf-8") + msg, "utf-8").digest("hex");
  }
}

export async function cmdWalk(args: {
  all?: boolean;
  noDiscover?: boolean;
  skipRadar?: boolean;
  arenaOnly?: boolean;
  tracks?: string;
  cli?: string;
  backend?: string;
  model?: string;
  effort?: string;
  staleDays?: number;
  dryRun?: boolean;
}): Promise<number> {
  const cfg = parseYamlMapping(paths.configPath);
  const resolved = resolveBackend(cfg, args.backend ?? "", args.cli ?? "");
  const cliName = resolved.cli ?? resolveDefaultCli(cfg, args.cli ?? "");
  const model = (args.model || String(cfg.default_model ?? "")).trim();
  const effort = (args.effort || String(cfg.default_effort ?? "")).trim();
  const staleDays = args.staleDays || Number(cfg.stale_days ?? 14) || 14;
  const holdoutStaleDays = Number(cfg.holdout_stale_days ?? 30) || 30;

  if (!args.noDiscover) {
    const portfolio = analyzePortfolio(discoverDirsFromConfig(cfg), registeredAssetMetas());
    const unreg = portfolio.unregistered ?? [];
    if (unreg.length > 0) {
      const added = registerDiscoveredSkills(unreg, Boolean(args.dryRun));
      if (added.length > 0) {
        console.log(`${args.dryRun ? "[dry-run] Would auto-register" : "Auto-registered"} (${added.length}): ${added.join(", ")}`);
      }
    }
  }

  const assets = iterAssets();
  if (assets.length === 0) {
    console.log(`No registered assets (${paths.assetsDir}).`);
    return 0;
  }

  const walkState = loadJsonState(paths.walkStatePath);
  const assetStates: Record<string, any> = { ...(walkState.assets ?? {}) };
  const [latestRadarPath] = latestRadarPattern();
  const latestRadarMtime = latestRadarPath && isFile(latestRadarPath) ? fs.statSync(latestRadarPath).mtimeMs : 0;

  const plan: Array<{ dir: string; reasons: string[]; srcHash: string; devHash: string }> = [];
  const rows: string[][] = [];

  for (const assetDir of assets) {
    const name = path.basename(assetDir);
    const meta = parseYamlMapping(path.join(assetDir, "meta.yaml"));
    const prev = assetStates[name] ?? {};
    const champ = resolveChampionPath(assetDir, meta);
    const srcHash = fileSha256(champ);
    const devHash = fileSha256(path.join(assetDir, "evals", "dev.yaml"));
    const reasons: string[] = [];

    if (args.all) reasons.push("forced");
    const lastVerified = String(meta.last_verified ?? "").trim();
    if (!lastVerified) {
      reasons.push("never_verified");
    } else {
      const ts = Date.parse(lastVerified);
      if (Number.isNaN(ts)) reasons.push("invalid_last_verified");
      else {
        const ageDays = Math.floor((Date.now() - ts) / 86400000);
        if (ageDays > staleDays) reasons.push(`stale (${ageDays}d > ${staleDays}d)`);
      }
    }
    if (prev.source_sha256 && srcHash !== prev.source_sha256) reasons.push("source_changed");
    if (contractFingerprint(assetDir) !== (prev.contract_sha256 ?? "")) reasons.push("requirements_changed");
    if (prev.dev_sha256 && devHash !== prev.dev_sha256) reasons.push("dev_changed");
    if (prev.last_walk_at && latestRadarMtime > Date.parse(prev.last_walk_at)) reasons.push("new_radar");

    const hh = holdoutHealth(assetDir, holdoutStaleDays);
    plan.push({ dir: assetDir, reasons, srcHash, devHash });
    rows.push([name, String(meta.kind ?? "unknown"), reasons.length > 0 ? "yes" : "-", hh.summary, reasons.join(", ") || "unchanged"]);
  }

  const dirty = plan.filter((p) => p.reasons.length > 0);
  console.log(`Walk: home=${paths.homeDir} (backend=${resolved.mode}, stale_days=${staleDays}, mode=${args.all ? "all" : "dirty-only"})`);
  printTable(["Asset", "Kind", "Walk", "holdout", "Reason"], rows);
  console.log(`\nQueued: ${dirty.length} / ${plan.length}`);

  if (args.dryRun) {
    console.log("[dry-run] Walk plan verified; skipped execution.");
    return 0;
  }

  const runId = historyId();
  const nowIso = new Date().toISOString();
  let failed = false;

  const radarPromise = !args.skipRadar
    ? cmdRadar({ cli: args.cli, backend: args.backend, model, effort })
    : Promise.resolve(0);

  const walkConcurrency = resolved.mode === "host" ? 1 : Math.min(dirty.length, 2);
  let nextIdx = 0;
  const runWorker = async () => {
    while (nextIdx < dirty.length) {
      const item = dirty[nextIdx++];
      const name = path.basename(item.dir);
      let itemFailed = false;
      if (!args.arenaOnly) {
        const rc = await cmdEvolve({ name, tracks: args.tracks || "a,b", cli: args.cli, backend: args.backend, model, effort, archiveExisting: true });
        if (rc !== 0) itemFailed = true;
      }
      const arenaRc = await cmdArena({ name, split: "holdout", cli: args.cli, backend: args.backend, model, effort });
      if (arenaRc !== 0) itemFailed = true;
      if (!itemFailed) {
        assetStates[name] = {
          source_sha256: item.srcHash,
          dev_sha256: item.devHash,
          contract_sha256: contractFingerprint(item.dir),
          last_walk_at: nowIso,
        };
      } else {
        failed = true;
      }
    }
  };
  const [radarRc] = await Promise.all([
    radarPromise,
    ...Array.from({ length: Math.max(0, walkConcurrency) }, () => runWorker()),
  ]);
  if (radarRc !== 0) failed = true;

  writeHistory("walk", runId, { run_id: runId, started_at: nowIso, status: failed ? "failed" : "succeeded", queued: dirty.length });
  saveJsonState(paths.walkStatePath, { ...walkState, assets: assetStates, last_walk_at: nowIso });
  generateBriefingMarkdown();
  return failed ? 1 : 0;
}
