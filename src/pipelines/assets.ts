/**
 * Portfolio discovery, sleep diagnosis, environment doctor, list, status, init, and setup commands.
 */
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import {
  BUNDLED_TEMPLATES_DIR,
  ROOT_DIR,
  WALKER_CMD,
  expandHome,
  isDir,
  isFile,
  iterAssets,
  loadJsonState,
  parseEvalCasesYaml,
  parseYamlMapping,
  paths,
  printTable,
} from "../core/workspace.js";
import {
  detectAllInstalledClis,
  detectApiProviders,
  detectHostAgentSession,
  resolveBackend,
  resolveDefaultCli,
} from "../adapters/detect.js";
import {
  DEFAULT_DISCOVER_DIRS,
  DEFAULT_USAGE_DAYS,
  PROJECT_DISCOVER_DIRS,
  analyzePortfolio,
  scanSkillUsage,
} from "../diagnosis/discover.js";
import { classifyPortfolioSleep } from "../diagnosis/sleep-model.js";
import { printSleepDiagnosisCard } from "../reports/terminal.js";
import { findLatestHoldoutReport } from "./promotion.js";

export function discoverDirsFromConfig(
  cfg: Record<string, any>,
  cliPaths?: string[],
  includeProject = false,
): string[] {
  let base: string[];
  if (cliPaths && cliPaths.length > 0) {
    base = cliPaths.map((p) => String(p).trim()).filter(Boolean);
  } else if (Array.isArray(cfg.discover?.paths) && cfg.discover.paths.length > 0) {
    base = cfg.discover.paths.map((p: unknown) => String(p).trim()).filter(Boolean);
  } else if (Array.isArray(cfg.discover_paths) && cfg.discover_paths.length > 0) {
    base = cfg.discover_paths.map((p: unknown) => String(p).trim()).filter(Boolean);
  } else {
    base = [...DEFAULT_DISCOVER_DIRS];
  }
  if (includeProject) {
    const cwd = process.cwd();
    for (const rel of PROJECT_DISCOVER_DIRS) {
      const cand = path.join(cwd, rel);
      if (isDir(cand) && !base.includes(cand)) {
        base.push(cand);
      }
    }
  }
  return base;
}

export function registeredAssetMetas(): Array<Record<string, any>> {
  return iterAssets().map((assetDir) => {
    const meta = parseYamlMapping(path.join(assetDir, "meta.yaml"));
    return {
      name: path.basename(assetDir),
      kind: String(meta.kind ?? "skill"),
      description: String(meta.description ?? ""),
      source_path: String(meta.source_path ?? ""),
    };
  });
}

export function loadBareDeltasForRegistered(): Record<string, number | null> {
  const deltas: Record<string, number | null> = {};
  for (const assetDir of iterAssets()) {
    const name = path.basename(assetDir);
    const latest = findLatestHoldoutReport(name);
    if (!latest) continue;
    const rep = loadJsonState(latest);
    const summaries: any[] = Array.isArray(rep.summaries) ? rep.summaries : [];
    const champ = summaries.find((s: any) => s.id === "champion");
    const bare = summaries.find((s: any) => s.id === "bare");
    // Skip invalid/overfit reports: stub champion (<400 chars) or tiny holdout (<3 cases)
    if (champ) {
      const cChars = Number(champ.prompt_chars ?? 0);
      const total = Number(champ.total ?? 0);
      if ((cChars > 0 && cChars < 400) || (total > 0 && total < 3)) {
        continue;
      }
    }
    if (typeof rep.bare_delta === "number") {
      deltas[name] = rep.bare_delta;
    } else if (champ && bare && typeof champ.avg_score === "number" && typeof bare.avg_score === "number") {
      deltas[name] = Math.round((champ.avg_score - bare.avg_score) * 10) / 10;
    }
  }
  return deltas;
}

export function registerDiscoveredSkills(
  unregistered: Array<Record<string, any>>,
  dryRun = false,
): string[] {
  const registered: string[] = [];
  if (unregistered.length === 0) return registered;
  if (!isDir(paths.templateDir)) {
    console.error(`Error: template directory not found (${paths.templateDir})`);
    return registered;
  }

  for (const item of unregistered) {
    const slug = String(item.slug || item.name || "").trim();
    if (!slug || !/^[a-z0-9][a-z0-9_-]*$/.test(slug)) continue;
    const target = path.join(paths.assetsDir, slug);
    if (fs.existsSync(target)) continue;
    registered.push(slug);
    if (dryRun) continue;

    fs.cpSync(paths.templateDir, target, { recursive: true });
    const metaPath = path.join(target, "meta.yaml");
    let metaText = fs.readFileSync(metaPath, "utf-8");
    const sourcePath = String(item.source_path || `assets/${slug}/SKILL.md`);
    let description = String(item.description || `${slug} skill`).replace(/\n/g, " ").trim();
    if (description.length > 220) description = `${description.slice(0, 217).trimEnd()}...`;
    metaText = metaText
      .replaceAll("__NAME__", slug)
      .replaceAll("__KIND__", String(item.kind || "skill"))
      .replaceAll("__DESCRIPTION__", description.replace(/"/g, '\\"'))
      .replaceAll("__SOURCE_PATH__", sourcePath.replace(/"/g, '\\"'));
    fs.writeFileSync(metaPath, metaText, "utf-8");
    const placeholder = path.join(target, "SKILL.md");
    if (!fs.existsSync(placeholder)) {
      fs.writeFileSync(placeholder, `# ${slug}\n\n${description}\n`, "utf-8");
    }
  }
  return registered;
}

export function evaluateDiscoverCi(
  portfolio: Record<string, any>,
  opts: { failOnBloat?: boolean; maxDescTokens?: number } = {},
): string[] {
  const violations: string[] = [];
  const highCollisions = (portfolio.collisions ?? []).filter((c: any) => c.severity === "high");
  if (highCollisions.length > 0) {
    const pairs = highCollisions
      .slice(0, 5)
      .map((c: any) => `${c.skill_a} <-> ${c.skill_b} (${Number(c.score).toFixed(2)})`)
      .join(", ");
    violations.push(`High-severity trigger collisions (${highCollisions.length}): ${pairs}`);
  }
  const divergedDups = (portfolio.duplicate_copies ?? []).filter((d: any) => d.content_differs);
  if (divergedDups.length > 0) {
    violations.push(`Diverged duplicate copies (${divergedDups.length}): ${divergedDups.slice(0, 5).map((d: any) => d.name).join(", ")}`);
  }
  const missing = portfolio.missing_sources ?? [];
  if (missing.length > 0) {
    violations.push(`Missing source files (${missing.length}): ${missing.slice(0, 5).map((m: any) => m.name).join(", ")}`);
  }
  if (opts.failOnBloat) {
    const bloated = portfolio.bloated ?? [];
    if (bloated.length > 0) {
      violations.push(`Bloated skills (${bloated.length}): ${bloated.slice(0, 5).map((b: any) => b.name).join(", ")}`);
    }
  }
  if (opts.maxDescTokens && opts.maxDescTokens > 0) {
    const totalDesc = Number(portfolio.summary?.total_desc_tokens ?? 0);
    if (totalDesc > opts.maxDescTokens) {
      violations.push(`Always-on description tokens exceeded: ~${totalDesc.toLocaleString()} > limit ${opts.maxDescTokens.toLocaleString()}`);
    }
  }
  return violations;
}

export function holdoutHealth(assetDir: string, staleDays = 30): Record<string, any> {
  const holdoutPath = path.join(assetDir, "evals", "holdout.yaml");
  if (!isFile(holdoutPath)) {
    return { exists: false, count: 0, mtime_date: "", age_days: null, status: "missing", summary: "none [missing]" };
  }
  const mtimeMs = fs.statSync(holdoutPath).mtimeMs;
  const mtimeDate = new Date(mtimeMs).toISOString().slice(0, 10);
  const ageDays = Math.max(0, Math.floor((Date.now() - mtimeMs) / 86400000));
  const raw = fs.readFileSync(holdoutPath, "utf-8");
  const count = raw.split(/\r?\n/).filter((ln) => /^\s*-\s+id\s*:/.test(ln)).length;
  let status = "ok";
  let summary = `${count} cases (${ageDays}d)`;
  if (count === 0) {
    status = "empty";
    summary = "0 cases [empty]";
  } else if (count < 3) {
    status = "thin";
    summary = `${count} cases [thin] (${ageDays > staleDays ? `${ageDays}d [stale]` : `${ageDays}d`})`;
  } else if (ageDays > staleDays) {
    status = "stale";
    summary = `${count} cases (${ageDays}d [stale])`;
  }
  return { exists: true, count, mtime_date: mtimeDate, age_days: ageDays, status, summary };
}

export function cmdDiscover(args: {
  register?: boolean;
  paths?: string[];
  includeProject?: boolean;
  ci?: boolean;
  failOnBloat?: boolean;
  maxDescTokens?: number;
  jsonOut?: boolean;
  dryRun?: boolean;
  onRefresh?: () => void;
}): number {
  const cfg = isFile(paths.configPath) ? parseYamlMapping(paths.configPath) : {};
  const searchDirs = discoverDirsFromConfig(cfg, args.paths, Boolean(args.includeProject));
  const portfolio = analyzePortfolio(searchDirs, registeredAssetMetas());
  const usageDays = Math.max(1, Number(cfg.usage_days ?? DEFAULT_USAGE_DAYS) || DEFAULT_USAGE_DAYS);
  const activeNames = (portfolio.skills ?? [])
    .filter((s: any) => s.status === "registered" || s.status === "unregistered")
    .map((s: any) => String(s.name));

  if (!args.ci) {
    portfolio.usage = scanSkillUsage(activeNames, { days: usageDays });
  }

  const sleep = classifyPortfolioSleep(portfolio, loadBareDeltasForRegistered());
  portfolio.sleep_diagnosis = sleep;

  let ciViolations: string[] = [];
  if (args.ci) {
    ciViolations = evaluateDiscoverCi(portfolio, {
      failOnBloat: Boolean(args.failOnBloat),
      maxDescTokens: Number(args.maxDescTokens ?? 0),
    });
    portfolio.ci = { passed: ciViolations.length === 0, violations: ciViolations };
  }

  if (args.jsonOut) {
    console.log(JSON.stringify(portfolio, null, 2));
    return args.ci && ciViolations.length > 0 ? 2 : 0;
  }

  printSleepDiagnosisCard(portfolio, sleep);

  if (args.ci) {
    if (ciViolations.length > 0) {
      console.log("\n[CI FAIL] Portfolio gate violations:");
      for (const v of ciViolations) console.log(`  - ${v}`);
      return 2;
    }
    console.log("\n[CI PASS] No high-severity collisions, diverged duplicates, or missing sources.");
    return 0;
  }

  const unreg = portfolio.unregistered ?? [];
  if (args.register) {
    const added = registerDiscoveredSkills(unreg, Boolean(args.dryRun));
    if (added.length === 0) {
      console.log("\nNo new unregistered skills to register.");
    } else if (args.dryRun) {
      console.log(`\n[dry-run] Would register (${added.length}): ${added.join(", ")}`);
    } else {
      console.log(`\nRegistered ${added.length} skills: ${added.join(", ")}`);
      args.onRefresh?.();
    }
  } else {
    const topTarget = sleep.priorities[0]?.name;
    const tips: string[] = [];
    if (topTarget) {
      tips.push(
        `Benchmark vs no-skill (Bare) & refactor to scripts/: ${WALKER_CMD} auto ${topTarget}`,
      );
    }
    if (unreg.length > 0) {
      const hasCfg = isFile(path.join(paths.homeDir, "walker.yaml"));
      tips.push(
        hasCfg
          ? `Track ${unreg.length} unregistered skill(s): ${WALKER_CMD} discover --register`
          : `Track ${unreg.length} unregistered skill(s): ${WALKER_CMD} setup && ${WALKER_CMD} discover --register`,
      );
    }
    tips.push(`All commands: ${WALKER_CMD} --help`);
    console.log(`\nNext:\n${tips.map((t) => `  • ${t}`).join("\n")}`);
  }
  return 0;
}

export function cmdDoctor(args: { jsonOut?: boolean }): number {
  const nodeVer = process.versions.node;
  const major = Number(nodeVer.split(".")[0] ?? 0);
  const nodeOk = major >= 22;

  const installed = detectAllInstalledClis();
  const apis = detectApiProviders();
  const hostSession = detectHostAgentSession();
  const cfgPath = path.join(paths.homeDir, "walker.yaml");
  const cfgExists = isFile(cfgPath);
  const cfg = cfgExists ? parseYamlMapping(cfgPath) : {};
  const resolved = resolveBackend(cfg);
  const searchDirs = discoverDirsFromConfig(cfg, undefined, true);
  const existingDirs = searchDirs.map((d) => expandHome(d)).filter((d) => isDir(d));
  const usage = scanSkillUsage(null, { days: DEFAULT_USAGE_DAYS });

  const canRunEvals = resolved.mode !== "none";
  const report = {
    node: { version: nodeVer, ok: nodeOk, min_required: "22.0.0" },
    backend: resolved,
    clis: {
      installed,
      host_detected: hostSession || null,
      configured_default: String(cfg.default_cli ?? "auto"),
      resolved: resolveDefaultCli(cfg),
    },
    api_providers: apis.map((a) => a.provider),
    home: {
      path: paths.homeDir,
      config_exists: cfgExists,
      assets_count: iterAssets().length,
    },
    discover_dirs: { existing: existingDirs, total_checked: searchDirs.length },
    usage_logs: usage.sources,
    healthy: nodeOk && canRunEvals,
  };

  if (args.jsonOut) {
    console.log(JSON.stringify(report, null, 2));
    return report.healthy ? 0 : 1;
  }

  console.log("skill-walker doctor — environment check\n");
  console.log(`  [${nodeOk ? "OK" : "FAIL"}] Node.js       : v${nodeVer} (Node 22+ LTS required)`);
  const cliList = Object.entries(installed)
    .map(([k, v]) => `${k}(${v.source})`)
    .join(", ");
  console.log(
    `  [${canRunEvals ? "OK" : "WARN"}] Model adapter : ${resolved.mode} — ${resolved.reason}` +
      (cliList ? ` · CLIs: [${cliList}]` : ""),
  );
  if (apis.length > 0) {
    console.log(`  [OK] Direct APIs   : ${apis.map((a) => a.provider).join(", ")}`);
  }
  console.log(
    `  [${cfgExists ? "OK" : "INFO"}] Data home     : ${paths.homeDir} (${cfgExists ? `${report.home.assets_count} assets` : `not initialized (run '${WALKER_CMD} setup')`})`,
  );
  console.log(
    `  [${existingDirs.length > 0 ? "OK" : "INFO"}] Skill folders : ${existingDirs.length} found` +
      (existingDirs.length > 0 ? ` (${existingDirs.slice(0, 4).join(", ")})` : ""),
  );
  const logBits = (usage.sources as Array<Record<string, any>>).map((r) =>
    r.status === "ok" ? `${r.name} ${r.sessions} sessions` : `${r.name} ${r.status}`,
  );
  console.log(`  [INFO] Session logs  : ${logBits.join(" · ")}`);

  if (!canRunEvals) {
    console.log("\nNote: install claude/codex/agy CLI, run inside an agent desktop app, or set an API key to run evals.");
    console.log("      (Portfolio sleep diagnosis via `discover` works without any model backend.)");
    return 1;
  }
  console.log("\nReady to run.");
  return 0;
}

export function cmdList(): number {
  const assets = iterAssets();
  if (assets.length === 0) {
    console.log(`No registered assets (${paths.assetsDir}).`);
    return 0;
  }
  const rows = assets.map((assetDir) => {
    const meta = parseYamlMapping(path.join(assetDir, "meta.yaml"));
    const devCount = parseEvalCasesYaml(path.join(assetDir, "evals", "dev.yaml")).length;
    const holdoutCount = parseEvalCasesYaml(path.join(assetDir, "evals", "holdout.yaml")).length;
    return [
      String(meta.name ?? path.basename(assetDir)),
      String(meta.kind ?? "unknown"),
      String(devCount),
      String(holdoutCount),
      String(meta.source_path ?? "-"),
    ];
  });
  printTable(["Name", "Kind", "dev", "holdout", "Source"], rows);
  return 0;
}

export function cmdStatus(): number {
  const assets = iterAssets();
  const patterns = isDir(paths.radarPatternsDir)
    ? fs.readdirSync(paths.radarPatternsDir).filter((f) => f.endsWith(".md")).sort()
    : [];
  const reports = isDir(paths.reportsDir)
    ? fs.readdirSync(paths.reportsDir).filter((f) => isFile(path.join(paths.reportsDir, f)) && f !== ".gitkeep").sort()
    : [];
  const cfg = parseYamlMapping(paths.configPath);
  const holdoutStale = Number(cfg.holdout_stale_days ?? 30) || 30;
  const resolved = resolveBackend(cfg);

  console.log("skill-walker status — don't sleep. use skill-walker.");
  console.log(`  Engine repo    : ${ROOT_DIR}`);
  console.log(`  Data home      : ${paths.homeDir}`);
  console.log(`  Model adapter  : ${resolved.mode} (${resolved.reason})`);
  console.log(`  Assets         : ${assets.length}`);
  for (const assetDir of assets) {
    const meta = parseYamlMapping(path.join(assetDir, "meta.yaml"));
    const hh = holdoutHealth(assetDir, holdoutStale);
    console.log(`    - ${path.basename(assetDir)} (${meta.kind ?? "unknown"}) — holdout: ${hh.summary}`);
  }
  console.log(`  Pattern cards  : ${patterns.length}`);
  for (const p of patterns) console.log(`    - ${p}`);
  console.log(`  Reports        : ${reports.length} (latest 5)`);
  for (const r of reports.slice(-5)) console.log(`    - ${r}`);
  return 0;
}

export function cmdInit(args: { name: string; kind: string; source?: string; description?: string }): number {
  const name = args.name.trim();
  if (!/^[a-z0-9][a-z0-9_-]*$/.test(name)) {
    console.error(`Error: invalid asset name '${name}'. Use lowercase letters, digits, '-', or '_'.`);
    return 1;
  }
  const target = path.join(paths.assetsDir, name);
  if (fs.existsSync(target)) {
    console.error(`Error: asset '${name}' already exists (${target})`);
    return 1;
  }
  if (!isDir(paths.templateDir)) {
    console.error(`Error: template directory not found (${paths.templateDir})`);
    return 1;
  }
  fs.cpSync(paths.templateDir, target, { recursive: true });
  const metaPath = path.join(target, "meta.yaml");
  const source = args.source || `assets/${name}/SKILL.md`;
  const description = args.description || `${name} ${args.kind}`;
  const metaText = fs
    .readFileSync(metaPath, "utf-8")
    .replaceAll("__NAME__", name)
    .replaceAll("__KIND__", args.kind)
    .replaceAll("__DESCRIPTION__", description.replace(/"/g, '\\"'))
    .replaceAll("__SOURCE_PATH__", source.replace(/"/g, '\\"'));
  fs.writeFileSync(metaPath, metaText, "utf-8");
  const placeholder = path.join(target, "SKILL.md");
  if (!fs.existsSync(placeholder)) {
    fs.writeFileSync(placeholder, `# ${name}\n\n${description}\n`, "utf-8");
  }
  console.log(`Registered asset '${name}' (${args.kind}): ${target}`);
  return 0;
}

export function cmdSetup(args: { home?: string; force?: boolean }): number {
  let targetHome = paths.homeDir;
  if (!args.home && !(process.env.SKILL_WALKER_HOME ?? "").trim()) {
    targetHome = path.resolve(path.join(os.homedir(), ".skill-walker"));
  }
  const detected = resolveBackend({ default_cli: "auto" });
  for (const sub of ["assets", "radar/patterns", "reports", "backups", "jobs"]) {
    fs.mkdirSync(path.join(targetHome, sub), { recursive: true });
  }
  const copies: Array<[string, string]> = [
    ["walker.yaml", path.join(targetHome, "walker.yaml")],
    ["pricing.yaml", path.join(targetHome, "pricing.yaml")],
    ["queries.yaml", path.join(targetHome, "radar", "queries.yaml")],
    ["inbox.md", path.join(targetHome, "radar", "inbox.md")],
    ["2026-12-26.md", path.join(targetHome, "radar", "patterns", "2026-12-26.md")],
  ];
  const created: string[] = [];
  const skipped: string[] = [];
  for (const [srcName, dst] of copies) {
    const src = path.join(BUNDLED_TEMPLATES_DIR, srcName);
    if (!isFile(src)) continue;
    if (fs.existsSync(dst) && !args.force) {
      skipped.push(dst);
      continue;
    }
    fs.mkdirSync(path.dirname(dst), { recursive: true });
    let content = fs.readFileSync(src, "utf-8");
    if (srcName === "walker.yaml") {
      content = content.replace(
        /^default_cli:.*$/m,
        "default_cli: auto  # auto (detect host/bundle/API) | claude | codex | antigravity",
      );
    }
    fs.writeFileSync(dst, content, "utf-8");
    created.push(dst);
  }
  console.log(`Initialized skill-walker home: ${targetHome}`);
  console.log(`  Adapter : ${detected.mode} (${detected.reason})`);
  console.log(`  Created : ${created.length} files`);
  for (const f of created) console.log(`    + ${f}`);
  if (skipped.length > 0) {
    console.log(`  Skipped : ${skipped.length} existing files (use --force to overwrite)`);
  }
  console.log("\nNext steps:");
  console.log(`  1. ${WALKER_CMD} discover --register`);
  console.log(`  2. ${WALKER_CMD} view --print`);
  console.log(`  3. ${WALKER_CMD} walk --dry-run`);
  return 0;
}
