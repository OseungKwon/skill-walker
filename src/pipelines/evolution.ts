/**
 * Evolution tracks (Track A: incremental diet, Track B: scripts/ redesign, Track C: critic) & Radar.
 * Strictly isolates evals/holdout.yaml — never reads holdout during evolution.
 */
import fs from "node:fs";
import path from "node:path";
import { loadContract } from "../core/contracts.js";
import {
  checkPreservation,
  extractInventory,
  loadApprovedDrops,
  loadInventory,
  type Inventory,
} from "../core/inventory.js";
import { saveCandidateRationale, writeGeneratedBundle } from "../core/packages.js";
import {
  isDir,
  isFile,
  loadJsonState,
  parseEvalCasesYaml,
  parseYamlMapping,
  paths,
  resolveChampionPath,
} from "../core/workspace.js";
import { resolveBackend, resolveDefaultCli } from "../adapters/detect.js";
import { createHostJob } from "../adapters/host-adapter.js";
import { runModelPrompt } from "../adapters/runner.js";
import { cmdArena } from "./arena.js";

export function latestRadarPattern(): [string | null, string] {
  if (!isDir(paths.radarPatternsDir)) return [null, ""];
  const files = fs
    .readdirSync(paths.radarPatternsDir)
    .filter((f) => f.endsWith(".md"))
    .sort();
  if (files.length === 0) return [null, ""];
  const latest = path.join(paths.radarPatternsDir, files[files.length - 1]);
  return [latest, fs.readFileSync(latest, "utf-8")];
}

export function findLatestDevReport(assetName: string): string | null {
  if (!isDir(paths.reportsDir)) return null;
  const prefix = `${assetName}-dev-`;
  const suffix = "-result.json";
  const matches = fs
    .readdirSync(paths.reportsDir)
    .filter((f) => f.startsWith(prefix) && f.endsWith(suffix))
    .map((f) => path.join(paths.reportsDir, f))
    .sort((a, b) => fs.statSync(b).mtimeMs - fs.statSync(a).mtimeMs);
  return matches[0] ?? null;
}

export function loadDevFailureDiagnostics(assetName: string): string {
  const repPath = findLatestDevReport(assetName);
  if (!repPath || !isFile(repPath)) return "";
  const rep = loadJsonState(repPath);
  if (rep.split !== "dev") return "";
  const details: Array<Record<string, any>> = Array.isArray(rep.details) ? rep.details : [];
  const champRows = details.filter((d) => d.candidate === "champion");
  if (champRows.length === 0) return "";

  const weak = champRows.filter((d) => d.pass === false || Number(d.score ?? 100) < 85);
  const summaries: Array<Record<string, any>> = Array.isArray(rep.summaries) ? rep.summaries : [];
  const champSum = summaries.find((s) => s.id === "champion");
  const lines: string[] = [];
  if (champSum) {
    lines.push(
      `Current Champion dev baseline: avg=${Number(champSum.avg_score ?? 0).toFixed(1)}, passed=${champSum.passed ?? 0}/${champSum.total ?? champRows.length}.`,
    );
  }
  if (weak.length === 0) {
    lines.push("All dev cases currently pass (>= 85). Focus on sharpening clarity, edge-case robustness, and lossless size reduction.");
  } else {
    lines.push("Fix these failing or weak dev cases first (without breaking passing cases):");
    for (const r of weak.slice(0, 8)) {
      const reason = String(r.reason ?? "").replace(/\s+/g, " ").trim().slice(0, 180);
      lines.push(`- [${r.case_id}] score=${r.score ?? 0} pass=${Boolean(r.pass)} — ${reason || "Needs improvement"}`);
    }
  }
  return lines.join("\n");
}

function formatInventoryRequirements(inventory: Inventory | null, approvedDrops: string[]): string {
  if (!inventory || inventory.items.length === 0) return "";
  const dropSet = new Set(approvedDrops);
  const required = inventory.items.filter((i) => !dropSet.has(i.id));
  const lines = [
    `Preserve 100% of these ${required.length} capabilities (zero unjustified drops):`,
    ...required.slice(0, 40).map((i) => `- [${i.id}] (${i.kind}) ${i.title} — source: ${i.source_file}`),
  ];
  if (required.length > 40) {
    lines.push(`- ... (+${required.length - 40} more in inventory.json)`);
  }
  lines.push(
    "",
    "Lossless preservation rules (enforced by promotion gate):",
    "1. Keep core triggers, high-frequency rules, and failure fixes in SKILL.md.",
    "2. Move bulky reference details into references/<name>.md ONLY IF SKILL.md includes an explicit pointer naming the exact path and when to read it.",
    "3. Move deterministic checks/scripts into scripts/<name> ONLY IF SKILL.md explains how/when to run it.",
    "4. Do NOT drop existing references/ or scripts/ files unless explicitly listed in approved_drops.",
  );
  return lines.join("\n");
}

export async function cmdEvolve(args: {
  name: string;
  tracks?: string;
  cli?: string;
  backend?: string;
  model?: string;
  effort?: string;
  runArena?: boolean;
  archiveExisting?: boolean;
  dryRun?: boolean;
}): Promise<number> {
  const assetDir = path.join(paths.assetsDir, args.name);
  if (!isDir(assetDir)) {
    console.error(`Error: asset '${args.name}' not found (${paths.assetsDir})`);
    return 1;
  }
  const meta = parseYamlMapping(path.join(assetDir, "meta.yaml"));
  const championPath = resolveChampionPath(assetDir, meta);
  if (!championPath) {
    console.error(`Error: Champion not found for '${args.name}'`);
    return 1;
  }
  const cfg = parseYamlMapping(paths.configPath);
  const resolved = resolveBackend(cfg, args.backend ?? "", args.cli ?? "");
  const cliName = resolved.cli ?? resolveDefaultCli(cfg, args.cli ?? "");
  const model = (args.model || String(cfg.default_model ?? "")).trim();
  const effort = (args.effort || String(cfg.default_effort ?? "")).trim();
  const tracks = (args.tracks || "a,b")
    .split(",")
    .map((t) => t.trim().toLowerCase())
    .filter((t) => t === "a" || t === "b");

  console.log(`Evolve [${args.name}] tracks=${tracks.join(",")} backend=${resolved.mode} (${cliName})`);
  if (args.dryRun) {
    console.log("[dry-run] Would generate candidates from Champion + dev.yaml (holdout strictly excluded).");
    return 0;
  }

  const championText = fs.readFileSync(championPath, "utf-8");
  const devCases = parseEvalCasesYaml(path.join(assetDir, "evals", "dev.yaml"));
  let contractCtx = "";
  try {
    const [, ctx] = loadContract(assetDir);
    contractCtx = ctx;
  } catch {
    // optional during draft evolution
  }

  const candDir = path.join(assetDir, "candidates");
  fs.mkdirSync(candDir, { recursive: true });
  const devSnippet = JSON.stringify(devCases.slice(0, 10), null, 2);
  const inventory = loadInventory(assetDir) ?? extractInventory(championPath);
  const approvedDrops = loadApprovedDrops(assetDir);
  const inventoryBlock = formatInventoryRequirements(inventory, approvedDrops);
  const devDiagnostics = loadDevFailureDiagnostics(args.name);
  const [radarPath, radarText] = latestRadarPattern();
  const radarBlock =
    radarPath && radarText.trim()
      ? `Source: ${path.basename(radarPath)}\n${radarText.trim().slice(0, 2200)}`
      : "";

  const placementRubric = [
    "Explicit placement rubric (follow strictly so single-turn quality does not drop):",
    "- KEEP in SKILL.md: 1-2 line commands, exact API/property spellings, hard bans, failure traps, and decision rules that affect answers on every turn (e.g. exact config keys like `build.target: 'esnext'`, short extraction commands like `node -e ...`, security warnings).",
    "- MOVE to references/<name>.md (Track A focus): long copy-paste templates, full comparison tables, extended background guides, and rare edge-case walkthroughs — always with an explicit path + 'when to read' pointer in SKILL.md.",
    "- MOVE to scripts/<name> (Track B focus): deterministic parsing, validation, extraction, formatting, or threshold checks where identical inputs must produce identical outputs — always with exact invocation syntax in SKILL.md.",
    "- DROP only via approved_drops: boilerplate explanations that modern models already handle reliably per Radar / Bare baseline.",
  ].join("\n");

  const buildTrackPrompt = (track: string) => {
    const goal =
      track === "a"
        ? "Track A (Quality Improvement + Lossless references/ Split): fix dev failures first, keep short high-signal commands/spellings/warnings inside SKILL.md, move only bulky templates/tables/long explanations into references/ with explicit pointers, and trim redundant prose."
        : "Track B (Code-First Redesign + Lossless Bundle): fix dev failures by moving deterministic parsing/validation/extraction/formatting logic into executable scripts/, keep short high-signal rules in SKILL.md with exact script commands, and move bulky reference material to references/ with explicit pointers.";
    return (
      `You are improving an AI agent skill so it can safely replace the current Champion (higher quality, zero regressions, 100% capability preservation, and lower always-loaded bloat).\n` +
      `Goal: ${goal}\n` +
      `Respond with RAW JSON ONLY matching:\n` +
      `{"schema_version": 1, "files": {"SKILL.md": "...", "references/guide.md": "... (optional)", "scripts/helper.mjs": "... (optional)"}, "change_plan": [{"source": "dev_failure|radar|placement_rubric|diet", "ref": "optional id", "change": "자연스러운 한국어 해요체 한 줄 요약", "expected_effect": "기대 효과 한 줄(해요체)"}]}\n\n` +
      `## Placement Rubric\n${placementRubric}\n\n` +
      (radarBlock ? `## Latest AI Pattern Card (Radar — apply only where relevant without dropping required capabilities)\n${radarBlock}\n\n` : "") +
      `## Current Champion\n${championText}\n\n` +
      (devDiagnostics ? `## Dev Benchmark Failure Diagnostics (fix these first)\n${devDiagnostics}\n\n` : "") +
      (inventoryBlock ? `## Required Capability Inventory (Lossless Replacement)\n${inventoryBlock}\n\n` : "") +
      `## Dev Examples (holdout is strictly excluded)\n${devSnippet}\n\n` +
      (contractCtx ? `## Behavior Contract\n${contractCtx}\n` : "")
    );
  };

  if (resolved.mode === "host") {
    const manifest = createHostJob({
      kind: "evolve",
      asset: args.name,
      split: "dev",
      hostAgent: resolved.hostAgent ?? "host-agent",
      items: tracks.map((track) => {
        const candId = track === "a" ? "challenger_a" : "challenger_b";
        return { item_id: candId, candidate: candId, case_id: `track_${track}`, prompt: buildTrackPrompt(track) };
      }),
    });
    console.log(`\n[host-mode] Created host-agent evolve job: ${manifest.job_id}`);
    console.log(`  Manifest : ${path.join(paths.jobsDir, `${manifest.job_id}.json`)}`);
    console.log(`  Next     : Submit each candidate with 'walker job submit ${manifest.job_id} --item <challenger_a|challenger_b> --output-file <path>' then 'walker job finalize ${manifest.job_id}'`);
    return 0;
  }

  await Promise.all(
    tracks.map(async (track) => {
      const candId = track === "a" ? "challenger_a" : "challenger_b";
      if (args.archiveExisting) {
        const prevDir = path.join(candDir, candId);
        if (fs.existsSync(prevDir)) {
          const archive = path.join(candDir, "_archive", `${candId}-${Date.now()}`);
          fs.mkdirSync(path.dirname(archive), { recursive: true });
          fs.renameSync(prevDir, archive);
        }
      }

      const prompt = buildTrackPrompt(track);
      console.log(`  Generating ${candId} (${track.toUpperCase()})...`);
      const { result } = await runModelPrompt(cfg, {
        backend: args.backend,
        cli: args.cli,
        resolved,
        prompt,
        timeoutSec: 180,
        isolated: true,
        model,
        effort,
        allowTools: false,
      });

      let raw = result.text.trim();
      if (raw.startsWith("```")) {
        raw = raw.replace(/^```[a-zA-Z0-9_-]*\s*|\s*```$/g, "").trim();
      }
      const targetDir = path.join(candDir, candId);
      if (fs.existsSync(targetDir)) fs.rmSync(targetDir, { recursive: true, force: true });
      try {
        const written = writeGeneratedBundle(raw, targetDir);
        console.log(`  Wrote bundle: ${written}`);
        const ratPath = saveCandidateRationale(raw, candDir, candId);
        if (ratPath) console.log(`  Saved rationale: ${ratPath}`);
        const pres = checkPreservation(inventory, written, approvedDrops);
        console.log(
          `  Preservation (${candId}): ${pres.preserved}/${pres.total} preserved` +
            (pres.ok ? " (OK)" : ` (BLOCKED: ${pres.dropped} missing — ${pres.unjustified_drops.slice(0, 4).map((i) => i.id).join(", ")})`),
        );
      } catch {
        const mdOut = path.join(candDir, `${candId}.md`);
        fs.writeFileSync(mdOut, raw + "\n", "utf-8");
        console.log(`  Wrote candidate markdown: ${mdOut}`);
        const pres = checkPreservation(inventory, mdOut, approvedDrops);
        console.log(
          `  Preservation (${candId}): ${pres.preserved}/${pres.total} preserved` +
            (pres.ok ? " (OK)" : ` (BLOCKED: ${pres.dropped} missing — ${pres.unjustified_drops.slice(0, 4).map((i) => i.id).join(", ")})`),
        );
      }
    }),
  );

  if (args.runArena) {
    return await cmdArena({
      name: args.name,
      split: "holdout",
      cli: args.cli,
      backend: args.backend,
      model,
      effort,
    });
  }
  return 0;
}

export async function cmdCritic(args: {
  name: string;
  cli?: string;
  backend?: string;
  model?: string;
  effort?: string;
  dryRun?: boolean;
}): Promise<number> {
  const assetDir = path.join(paths.assetsDir, args.name);
  if (!isDir(assetDir)) {
    console.error(`Error: asset '${args.name}' not found`);
    return 1;
  }
  const meta = parseYamlMapping(path.join(assetDir, "meta.yaml"));
  const championPath = resolveChampionPath(assetDir, meta);
  if (!championPath) {
    console.error(`Error: Champion not found for '${args.name}'`);
    return 1;
  }
  const cfg = parseYamlMapping(paths.configPath);
  const resolved = resolveBackend(cfg, args.backend ?? "", args.cli ?? "");

  console.log(`Track C Design Critique [${args.name}] backend=${resolved.mode}`);
  if (args.dryRun) {
    console.log("[dry-run] Would critique Champion design (holdout excluded).");
    return 0;
  }

  const championText = fs.readFileSync(championPath, "utf-8");
  const prompt =
    "You are a ruthless AI harness critic applying the Great Sleep principle.\n" +
    "Critique this skill: what parts are obsolete on modern frontier models, what should be deleted, and what deterministic logic should move to scripts/?\n\n" +
    `## Skill (${args.name})\n${championText}\n`;

  if (resolved.mode === "host") {
    const manifest = createHostJob({
      kind: "critic",
      asset: args.name,
      split: "dev",
      hostAgent: resolved.hostAgent ?? "host-agent",
      items: [{ item_id: "critic", candidate: "champion", case_id: "critic", prompt }],
    });
    console.log(`[host-mode] Created host-agent critic job: ${manifest.job_id}`);
    return 0;
  }

  const { result } = await runModelPrompt(cfg, {
    backend: args.backend,
    cli: args.cli,
    prompt,
    timeoutSec: 120,
    isolated: true,
    model: (args.model || String(cfg.default_model ?? "")).trim(),
    effort: (args.effort || String(cfg.default_effort ?? "")).trim(),
    allowTools: false,
  });

  fs.mkdirSync(paths.reportsDir, { recursive: true });
  const outPath = path.join(paths.reportsDir, `${args.name}-critic-${new Date().toISOString().slice(0, 10)}.md`);
  fs.writeFileSync(outPath, result.text + "\n", "utf-8");
  console.log(`Saved design critique: ${outPath}`);
  return 0;
}

export async function cmdRadar(args: {
  cli?: string;
  backend?: string;
  model?: string;
  effort?: string;
  topic?: string;
  dryRun?: boolean;
}): Promise<number> {
  const cfg = parseYamlMapping(paths.configPath);
  const resolved = resolveBackend(cfg, args.backend ?? "", args.cli ?? "");
  const topic = (args.topic || "agent harness simplification and skill pruning").trim();
  console.log(`Radar [${topic}] backend=${resolved.mode}`);
  if (args.dryRun) {
    console.log("[dry-run] Would update radar pattern card.");
    return 0;
  }

  const prompt =
    `Summarize concise, actionable 2026 best practices for: ${topic}.\n` +
    "Focus on what prompt patterns modern models no longer need, and what deterministic guardrails still matter.\n";

  if (resolved.mode === "host") {
    const manifest = createHostJob({
      kind: "radar",
      asset: "radar",
      split: "radar",
      hostAgent: resolved.hostAgent ?? "host-agent",
      items: [{ item_id: "radar", candidate: "radar", case_id: "radar", prompt }],
    });
    console.log(`[host-mode] Created host-agent radar job: ${manifest.job_id}`);
    return 0;
  }

  const { result } = await runModelPrompt(cfg, {
    backend: args.backend,
    cli: args.cli,
    prompt,
    timeoutSec: 120,
    isolated: true,
    model: (args.model || String(cfg.default_model ?? "")).trim(),
    effort: (args.effort || String(cfg.default_effort ?? "")).trim(),
    allowTools: false,
  });

  fs.mkdirSync(paths.radarPatternsDir, { recursive: true });
  const cardPath = path.join(paths.radarPatternsDir, `${new Date().toISOString().slice(0, 10)}.md`);
  fs.writeFileSync(cardPath, `# Radar Pattern Card (${new Date().toISOString().slice(0, 10)})\n\nTopic: ${topic}\n\n${result.text}\n`, "utf-8");
  console.log(`Saved radar card: ${cardPath}`);
  return 0;
}
