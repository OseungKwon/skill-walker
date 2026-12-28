/**
 * skill-walker CLI entry point (Node 22+ LTS, zero runtime dependencies).
 */
import { parseArgs } from "node:util";
import { configureHome, resolveHomeDir } from "./core/workspace.js";
import { cmdArena } from "./pipelines/arena.js";
import { cmdDiscover, cmdDoctor, cmdInit, cmdList, cmdSetup, cmdStatus } from "./pipelines/assets.js";
import { cmdCritic, cmdEvolve, cmdRadar } from "./pipelines/evolution.js";
import { cmdInstall, cmdUninstall } from "./pipelines/install.js";
import { cmdPromote } from "./pipelines/promotion.js";
import { cmdCapture, cmdContract, cmdJob, cmdVerify } from "./pipelines/review.js";
import { cmdAuto, cmdPrep, cmdWalk } from "./pipelines/workflows.js";
import { cmdImprove, cmdView, generateBriefingMarkdown } from "./reports/briefing.js";

declare const __WALKER_VERSION__: string | undefined;
const VERSION = typeof __WALKER_VERSION__ === "string" ? __WALKER_VERSION__ : "0.0.0-dev";

const HELP_CORE = `skill-walker v${VERSION} — don't sleep. use skill-walker.
Find which AI skills to delete, and turn the keepers into lean scripts.

Quick start (zero setup, 0 LLM calls):
  skill-walker                                Scan local skills (unused, bloated, duplicates, collisions)
  skill-walker auto <name>                    Benchmark vs no-skill (Bare), diet or refactor to scripts/
  skill-walker promote <name> <cand> --apply  Review diff, back up, and apply

Core commands:
  discover    Scan local/project skills for unused, bloated, duplicate & colliding skills (default)
  auto        Benchmark vs no-skill (Bare), generate diet/script candidates, and verify (<name>)
  promote     Preview diff or apply candidate with backup (<name> <candidate> [--apply])
  view        Refresh & print BRIEFING.md and per-asset reports (--print, --open)
  install     Register skill-walker in Antigravity, Claude Code & Codex (--clean-duplicates)
  doctor      Check Node LTS, local CLIs/.app bundles, host session, APIs & logs

Options:
  --home <dir>      Override data home (default: ~/.skill-walker)
  -v, --version     Show version
  -h, --help        Show this help
  --help --all      Show all 22 commands (arena, evolve, contract, verify, walk, job, ...)
`;

const HELP_ALL = `${HELP_CORE}
Advanced / pipeline commands:
  uninstall   Remove installed skill-walker plugin/skills (--target)
  setup       Initialize ~/.skill-walker data home (--force)
  walk        Auto-discover and walk stale/changed assets (--all, --dry-run)
  list        List registered assets
  status      Summarize engine, data home, pattern cards, and reports
  init        Register a new asset from template (<name> --kind <skill|harness|rule|agent>)
  prep        Pre-eval cleanup: sync stub content & remove template placeholders (<name>)
  capture     Add an eval case manually or via --from-trace (<name>)
  contract    Inspect or scaffold requirements.json (<name> [--init] [--force])
  verify      Scaffold or run independent contract verification (<name> <candidate>)
  arena       Benchmark Champion vs Bare vs Challengers (<name> [--split holdout|dev] [--backend auto|cli|host|api])
  evolve      Generate Track A (diet) / Track B (scripts/ redesign) candidates (<name>)
  critic      Run Track C design critique (<name>)
  radar       Update latest harness simplification pattern card (--topic)
  improve     Generate case-by-case improvement summary (<name> [candidate])
  job         Manage host-agent delegation jobs (list | show <id> | submit | submit-batch <id> --file <json> [--finalize] | finalize <id>)
`;

function extractGlobalHome(argv: string[]): { home: string; rest: string[] } {
  let home = "";
  const rest: string[] = [];
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === "--home" && i + 1 < argv.length) {
      home = argv[++i];
    } else if (argv[i].startsWith("--home=")) {
      home = argv[i].slice("--home=".length);
    } else {
      rest.push(argv[i]);
    }
  }
  return { home, rest };
}

export async function main(argv: string[] = process.argv.slice(2)): Promise<number> {
  const { home, rest } = extractGlobalHome(argv);
  if (rest[0] === "-h" || rest[0] === "--help" || rest[0] === "help") {
    const showAll = rest.includes("--all") || rest.includes("-a");
    console.log(showAll ? HELP_ALL : HELP_CORE);
    return 0;
  }
  if (rest[0] === "-v" || rest[0] === "--version") {
    console.log(VERSION);
    return 0;
  }

  configureHome(resolveHomeDir(home));

  // Default action: running `skill-walker` with no command runs an instant 0-LLM-call scan
  if (rest.length === 0) {
    return cmdDiscover({
      onRefresh: () => generateBriefingMarkdown(),
    });
  }

  const [command, ...cmdArgs] = rest;

  const parse = <T extends Record<string, any>>(options: T) =>
    parseArgs({ args: cmdArgs, options, allowPositionals: true, strict: false });

  try {
    switch (command) {
      case "install": {
        const { values } = parse({
          target: { type: "string" },
          link: { type: "boolean" },
          "dry-run": { type: "boolean" },
          "clean-duplicates": { type: "boolean" },
        });
        return cmdInstall({
          target: String(values.target ?? "auto"),
          link: Boolean(values.link),
          dryRun: Boolean(values["dry-run"]),
          cleanDuplicates: Boolean(values["clean-duplicates"]),
        });
      }

      case "uninstall": {
        const { values } = parse({
          target: { type: "string" },
          "dry-run": { type: "boolean" },
        });
        return cmdUninstall({
          target: String(values.target ?? "auto"),
          dryRun: Boolean(values["dry-run"]),
        });
      }

      case "discover": {
        const { values } = parse({
          register: { type: "boolean" },
          path: { type: "string", multiple: true },
          project: { type: "boolean" },
          ci: { type: "boolean" },
          "fail-on-bloat": { type: "boolean" },
          "max-desc-tokens": { type: "string" },
          json: { type: "boolean" },
          "dry-run": { type: "boolean" },
        });
        return cmdDiscover({
          register: Boolean(values.register),
          paths: (values.path as string[] | undefined) ?? [],
          includeProject: Boolean(values.project),
          ci: Boolean(values.ci),
          failOnBloat: Boolean(values["fail-on-bloat"]),
          maxDescTokens: Number(values["max-desc-tokens"] ?? 0),
          jsonOut: Boolean(values.json),
          dryRun: Boolean(values["dry-run"]),
          onRefresh: () => generateBriefingMarkdown(),
        });
      }

      case "doctor": {
        const { values } = parse({ json: { type: "boolean" } });
        return cmdDoctor({ jsonOut: Boolean(values.json) });
      }

      case "list":
        return cmdList();

      case "status":
        return cmdStatus();

      case "setup": {
        const { values } = parse({ force: { type: "boolean" } });
        return cmdSetup({ home, force: Boolean(values.force) });
      }

      case "init": {
        const { values, positionals } = parse({
          kind: { type: "string" },
          source: { type: "string" },
          description: { type: "string" },
        });
        if (!positionals[0] || !values.kind) {
          console.error("Usage: skill-walker init <name> --kind <skill|harness|rule|agent>");
          return 1;
        }
        return cmdInit({
          name: positionals[0],
          kind: String(values.kind),
          source: String(values.source ?? ""),
          description: String(values.description ?? ""),
        });
      }

      case "view": {
        const { values, positionals } = parse({
          print: { type: "boolean" },
          open: { type: "boolean" },
          output: { type: "string" },
        });
        return cmdView({
          name: positionals[0] ?? "",
          printMd: Boolean(values.print),
          open: Boolean(values.open),
          output: String(values.output ?? ""),
        });
      }

      case "prep": {
        const { positionals } = parse({});
        if (!positionals[0]) {
          console.error("Usage: skill-walker prep <name>");
          return 1;
        }
        return cmdPrep({ name: positionals[0] });
      }

      case "capture": {
        const { values, positionals } = parse({
          input: { type: "string" },
          expected: { type: "string" },
          "from-trace": { type: "string" },
          cli: { type: "string" },
          backend: { type: "string" },
          model: { type: "string" },
          split: { type: "string" },
          rubric: { type: "string" },
          reason: { type: "string" },
          "dry-run": { type: "boolean" },
        });
        if (!positionals[0]) {
          console.error("Usage: skill-walker capture <name> --input ... --expected ...");
          return 1;
        }
        return await cmdCapture({
          name: positionals[0],
          input: String(values.input ?? ""),
          expected: String(values.expected ?? ""),
          fromTrace: String(values["from-trace"] ?? ""),
          cli: String(values.cli ?? ""),
          backend: String(values.backend ?? ""),
          model: String(values.model ?? ""),
          split: String(values.split ?? "dev"),
          rubric: String(values.rubric ?? ""),
          reason: String(values.reason ?? ""),
          dryRun: Boolean(values["dry-run"]),
        });
      }

      case "contract": {
        const { values, positionals } = parse({
          candidate: { type: "string" },
          output: { type: "string" },
          init: { type: "boolean" },
          force: { type: "boolean" },
        });
        if (!positionals[0]) {
          console.error("Usage: skill-walker contract <name> [--init] [--force]");
          return 1;
        }
        return cmdContract({
          name: positionals[0],
          candidate: String(values.candidate ?? ""),
          output: String(values.output ?? ""),
          init: Boolean(values.init),
          force: Boolean(values.force),
        });
      }

      case "verify": {
        const { values, positionals } = parse({
          evidence: { type: "string", multiple: true },
          "from-arena": { type: "boolean" },
          reviewer: { type: "string" },
          cli: { type: "string" },
          backend: { type: "string" },
          model: { type: "string" },
          effort: { type: "string" },
          "dry-run": { type: "boolean" },
        });
        if (!positionals[0] || !positionals[1]) {
          console.error("Usage: skill-walker verify <name> <candidate>");
          return 1;
        }
        return await cmdVerify({
          name: positionals[0],
          candidate: positionals[1],
          evidence: (values.evidence as string[] | undefined) ?? [],
          fromArena: Boolean(values["from-arena"]),
          reviewer: String(values.reviewer ?? ""),
          cli: String(values.cli ?? ""),
          backend: String(values.backend ?? ""),
          model: String(values.model ?? ""),
          effort: String(values.effort ?? ""),
          dryRun: Boolean(values["dry-run"]),
          onRefresh: () => generateBriefingMarkdown(),
        });
      }

      case "arena": {
        const { values, positionals } = parse({
          split: { type: "string" },
          engine: { type: "string" },
          cli: { type: "string" },
          backend: { type: "string" },
          model: { type: "string" },
          effort: { type: "string" },
          models: { type: "string" },
          candidates: { type: "string" },
          provider: { type: "string" },
          jobs: { type: "string", short: "j" },
          "no-cache": { type: "boolean" },
          "dry-run": { type: "boolean" },
        });
        if (!positionals[0]) {
          console.error("Usage: skill-walker arena <name> [--split holdout|dev]");
          return 1;
        }
        return await cmdArena({
          name: positionals[0],
          split: String(values.split ?? "holdout"),
          engine: String(values.engine ?? ""),
          cli: String(values.cli ?? ""),
          backend: String(values.backend ?? ""),
          model: String(values.model ?? ""),
          effort: String(values.effort ?? ""),
          models: String(values.models ?? ""),
          candidates: String(values.candidates ?? ""),
          provider: String(values.provider ?? ""),
          jobs: Number(values.jobs ?? 0),
          noCache: Boolean(values["no-cache"]),
          dryRun: Boolean(values["dry-run"]),
        });
      }

      case "evolve": {
        const { values, positionals } = parse({
          tracks: { type: "string" },
          cli: { type: "string" },
          backend: { type: "string" },
          model: { type: "string" },
          effort: { type: "string" },
          "run-arena": { type: "boolean" },
          "archive-existing": { type: "boolean" },
          "dry-run": { type: "boolean" },
        });
        if (!positionals[0]) {
          console.error("Usage: skill-walker evolve <name>");
          return 1;
        }
        return await cmdEvolve({
          name: positionals[0],
          tracks: String(values.tracks ?? "a,b"),
          cli: String(values.cli ?? ""),
          backend: String(values.backend ?? ""),
          model: String(values.model ?? ""),
          effort: String(values.effort ?? ""),
          runArena: Boolean(values["run-arena"]),
          archiveExisting: Boolean(values["archive-existing"]),
          dryRun: Boolean(values["dry-run"]),
        });
      }

      case "critic": {
        const { values, positionals } = parse({
          cli: { type: "string" },
          backend: { type: "string" },
          model: { type: "string" },
          effort: { type: "string" },
          "dry-run": { type: "boolean" },
        });
        if (!positionals[0]) {
          console.error("Usage: skill-walker critic <name>");
          return 1;
        }
        return await cmdCritic({
          name: positionals[0],
          cli: String(values.cli ?? ""),
          backend: String(values.backend ?? ""),
          model: String(values.model ?? ""),
          effort: String(values.effort ?? ""),
          dryRun: Boolean(values["dry-run"]),
        });
      }

      case "radar": {
        const { values } = parse({
          cli: { type: "string" },
          backend: { type: "string" },
          model: { type: "string" },
          effort: { type: "string" },
          topic: { type: "string" },
          "dry-run": { type: "boolean" },
        });
        return await cmdRadar({
          cli: String(values.cli ?? ""),
          backend: String(values.backend ?? ""),
          model: String(values.model ?? ""),
          effort: String(values.effort ?? ""),
          topic: String(values.topic ?? ""),
          dryRun: Boolean(values["dry-run"]),
        });
      }

      case "improve": {
        const { values, positionals } = parse({
          split: { type: "string" },
          cli: { type: "string" },
        });
        if (!positionals[0]) {
          console.error("Usage: skill-walker improve <name> [candidate]");
          return 1;
        }
        return cmdImprove({
          name: positionals[0],
          candidate: positionals[1] ?? "",
          split: String(values.split ?? "holdout"),
          cli: String(values.cli ?? ""),
        });
      }

      case "promote": {
        const { values, positionals } = parse({
          mode: { type: "string" },
          apply: { type: "boolean" },
          "full-diff": { type: "boolean" },
        });
        if (!positionals[0] || !positionals[1]) {
          console.error("Usage: skill-walker promote <name> <candidate> [--apply]");
          return 1;
        }
        return cmdPromote({
          name: positionals[0],
          candidate: positionals[1],
          mode: String(values.mode ?? ""),
          apply: Boolean(values.apply),
          fullDiff: Boolean(values["full-diff"]),
          onRefresh: () => generateBriefingMarkdown(),
        });
      }

      case "auto": {
        const { values, positionals } = parse({
          mode: { type: "string" },
          tracks: { type: "string" },
          cli: { type: "string" },
          backend: { type: "string" },
          model: { type: "string" },
          effort: { type: "string" },
          "skip-evolve": { type: "boolean" },
          "skip-verify": { type: "boolean" },
          "dry-run": { type: "boolean" },
        });
        if (!positionals[0]) {
          console.error("Usage: skill-walker auto <name>");
          return 1;
        }
        return await cmdAuto({
          name: positionals[0],
          mode: String(values.mode ?? ""),
          tracks: String(values.tracks ?? "a,b"),
          cli: String(values.cli ?? ""),
          backend: String(values.backend ?? ""),
          model: String(values.model ?? ""),
          effort: String(values.effort ?? ""),
          skipEvolve: Boolean(values["skip-evolve"]),
          skipVerify: Boolean(values["skip-verify"]),
          dryRun: Boolean(values["dry-run"]),
        });
      }

      case "walk": {
        const { values } = parse({
          all: { type: "boolean" },
          "no-discover": { type: "boolean" },
          "skip-radar": { type: "boolean" },
          "arena-only": { type: "boolean" },
          tracks: { type: "string" },
          cli: { type: "string" },
          backend: { type: "string" },
          model: { type: "string" },
          effort: { type: "string" },
          "stale-days": { type: "string" },
          "dry-run": { type: "boolean" },
        });
        return await cmdWalk({
          all: Boolean(values.all),
          noDiscover: Boolean(values["no-discover"]),
          skipRadar: Boolean(values["skip-radar"]),
          arenaOnly: Boolean(values["arena-only"]),
          tracks: String(values.tracks ?? "a,b"),
          cli: String(values.cli ?? ""),
          backend: String(values.backend ?? ""),
          model: String(values.model ?? ""),
          effort: String(values.effort ?? ""),
          staleDays: Number(values["stale-days"] ?? 0),
          dryRun: Boolean(values["dry-run"]),
        });
      }

      case "job": {
        const { values, positionals } = parse({
          item: { type: "string" },
          output: { type: "string" },
          "output-file": { type: "string" },
          file: { type: "string" },
          json: { type: "string" },
          finalize: { type: "boolean" },
          score: { type: "string" },
          pass: { type: "string" },
          reason: { type: "string" },
        });
        return cmdJob({
          action: positionals[0] ?? "list",
          jobId: positionals[1] ?? "",
          item: String(values.item ?? ""),
          output: String(values.output ?? ""),
          outputFile: String(values["output-file"] ?? ""),
          file: String(values.file ?? ""),
          jsonInput: String(values.json ?? ""),
          finalize: Boolean(values.finalize),
          score: values.score !== undefined ? Number(values.score) : undefined,
          pass: values.pass !== undefined ? String(values.pass) : undefined,
          reason: String(values.reason ?? ""),
          onRefresh: () => generateBriefingMarkdown(),
        });
      }

      default:
        console.error(`Unknown command: ${command}\n`);
        console.log(HELP_CORE);
        return 1;
    }
  } catch (err: any) {
    console.error(`Error: ${err?.message ?? err}`);
    return 1;
  }
}

process.exitCode = await main();
