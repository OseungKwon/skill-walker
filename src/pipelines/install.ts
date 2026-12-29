/**
 * Cross-agent one-command installer/uninstaller for Antigravity, Claude Code, Codex, and shared ~/.agents/skills.
 */
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { isDir, isFile, isSymlink } from "../core/workspace.js";

export type InstallTarget = "antigravity" | "claude" | "codex" | "shared";

const TARGET_ALIASES: Record<string, InstallTarget> = {
  agy: "antigravity",
  antigravity: "antigravity",
  claude: "claude",
  "claude-code": "claude",
  codex: "codex",
  shared: "shared",
  agents: "shared",
  cursor: "shared",
};

function findPackageSources(): {
  skillDir: string;
  walkerBundle: string;
  pluginDir: string | null;
  pluginManifest: string | null;
} {
  const thisFile = fileURLToPath(import.meta.url);
  const thisDir = path.dirname(thisFile);
  const candidates = [
    path.resolve(thisDir, ".."),
    path.resolve(thisDir, "../.."),
    process.cwd(),
  ];

  for (const root of candidates) {
    const assetSkill = path.join(root, "assets", "skill-walker");
    const distWalker = path.join(root, "dist", "walker.mjs");
    const pluginDir = path.join(root, "plugins", "antigravity");
    const pluginJson = path.join(pluginDir, "plugin.json");
    if (isFile(path.join(assetSkill, "SKILL.md"))) {
      const walker = isFile(distWalker)
        ? distWalker
        : path.join(assetSkill, "scripts", "walker.mjs");
      return {
        skillDir: assetSkill,
        walkerBundle: walker,
        pluginDir: isDir(pluginDir) ? pluginDir : null,
        pluginManifest: isFile(pluginJson) ? pluginJson : null,
      };
    }
    // Running directly from assets/skill-walker/scripts/walker.mjs or plugin
    if (isFile(path.join(root, "SKILL.md"))) {
      const walker = path.join(root, "scripts", "walker.mjs");
      return {
        skillDir: root,
        walkerBundle: isFile(walker) ? walker : thisFile,
        pluginDir: null,
        pluginManifest: null,
      };
    }
  }
  throw new Error("Could not locate bundled skill-walker assets. Run from npm package (npx skill-walker) or repo.");
}

function detectTargets(home: string): InstallTarget[] {
  const found: InstallTarget[] = [];
  if (isDir(path.join(home, ".gemini", "antigravity")) || isDir(path.join(home, ".gemini", "config", "plugins"))) {
    found.push("antigravity");
  }
  if (isDir(path.join(home, ".claude"))) {
    found.push("claude");
  }
  if (isDir(path.join(home, ".codex"))) {
    found.push("codex");
  }
  if (found.length === 0) {
    found.push("shared");
  }
  return found;
}

function resolveTargets(raw: string, home: string): InstallTarget[] {
  const trimmed = raw.trim().toLowerCase();
  if (!trimmed || trimmed === "auto") return detectTargets(home);
  if (trimmed === "all") return ["antigravity", "claude", "codex"];
  const out: InstallTarget[] = [];
  for (const token of trimmed.split(",").map((s) => s.trim()).filter(Boolean)) {
    const mapped = TARGET_ALIASES[token];
    if (!mapped) {
      throw new Error(`Unknown install target '${token}' (expected: auto, all, agy, claude, codex, shared)`);
    }
    if (!out.includes(mapped)) out.push(mapped);
  }
  return out;
}

function targetDestination(target: InstallTarget, home: string): string {
  if (target === "antigravity") return path.join(home, ".gemini", "config", "plugins", "skill-walker");
  if (target === "claude") return path.join(home, ".claude", "skills", "skill-walker");
  if (target === "codex") return path.join(home, ".codex", "skills", "skill-walker");
  return path.join(home, ".agents", "skills", "skill-walker");
}

function copySkillPayload(skillDir: string, walkerBundle: string, destSkillDir: string): void {
  fs.mkdirSync(path.join(destSkillDir, "scripts"), { recursive: true });
  fs.copyFileSync(path.join(skillDir, "SKILL.md"), path.join(destSkillDir, "SKILL.md"));
  if (isFile(walkerBundle)) {
    const outWalker = path.join(destSkillDir, "scripts", "walker.mjs");
    fs.copyFileSync(walkerBundle, outWalker);
    try {
      fs.chmodSync(outWalker, 0o755);
    } catch {
      // ignore on platforms without chmod
    }
  }
  const refsDir = path.join(skillDir, "references");
  if (isDir(refsDir)) {
    fs.cpSync(refsDir, path.join(destSkillDir, "references"), { recursive: true, force: true });
  }
  const templatesDir = path.join(skillDir, "templates");
  if (isDir(templatesDir)) {
    fs.cpSync(templatesDir, path.join(destSkillDir, "templates"), { recursive: true, force: true });
  }
}

function removePathIfExists(targetPath: string): boolean {
  if (!fs.existsSync(targetPath) && !isSymlink(targetPath)) return false;
  fs.rmSync(targetPath, { recursive: true, force: true });
  return true;
}

export function cmdInstall(args: {
  target?: string;
  link?: boolean;
  dryRun?: boolean;
  cleanDuplicates?: boolean;
}): number {
  const home = os.homedir();
  const targets = resolveTargets(args.target ?? "auto", home);
  const sources = findPackageSources();
  const modeLabel = args.link ? "symlink" : "copy";

  console.log(`Installing skill-walker (${modeLabel}) for: ${targets.join(", ")}${args.dryRun ? " (dry-run)" : ""}`);

  for (const target of targets) {
    const dest = targetDestination(target, home);
    const linkSrc = target === "antigravity" ? sources.pluginDir : sources.skillDir;

    if (args.dryRun) {
      console.log(`  [dry-run] ${target} -> ${dest}${args.link && linkSrc ? ` (symlink -> ${linkSrc})` : ""}`);
      continue;
    }

    removePathIfExists(dest);
    if (args.link && linkSrc) {
      fs.mkdirSync(path.dirname(dest), { recursive: true });
      fs.symlinkSync(linkSrc, dest, "dir");
      console.log(`  [linked] ${target} -> ${dest} -> ${linkSrc}`);
      continue;
    }

    if (target === "antigravity") {
      fs.mkdirSync(dest, { recursive: true });
      const pluginJsonDest = path.join(dest, "plugin.json");
      if (sources.pluginManifest && isFile(sources.pluginManifest)) {
        fs.copyFileSync(sources.pluginManifest, pluginJsonDest);
      } else {
        fs.writeFileSync(
          pluginJsonDest,
          JSON.stringify(
            {
              name: "skill-walker",
              description: "Portfolio health check, no-skill baseline audit, and safe pruning for agent skills and rules.",
            },
            null,
            2,
          ) + "\n",
          "utf-8",
        );
      }
      copySkillPayload(sources.skillDir, sources.walkerBundle, path.join(dest, "skills", "skill-walker"));
    } else {
      copySkillPayload(sources.skillDir, sources.walkerBundle, dest);
    }
    console.log(`  [installed] ${target} -> ${dest}`);
  }

  // Warn or clean up shared ~/.agents/skills/skill-walker when Antigravity plugin is installed to avoid duplicate loading
  const sharedPath = targetDestination("shared", home);
  if (
    targets.includes("antigravity") &&
    !targets.includes("shared") &&
    (fs.existsSync(sharedPath) || isSymlink(sharedPath))
  ) {
    if (args.cleanDuplicates) {
      if (args.dryRun) {
        console.log(`  [dry-run] Would remove duplicate shared skill: ${sharedPath}`);
      } else {
        removePathIfExists(sharedPath);
        console.log(`  [cleaned] Removed duplicate shared skill: ${sharedPath}`);
      }
    } else {
      console.log(
        `\nNote: ${sharedPath} also exists and may cause Antigravity to load skill-walker twice.\n` +
          `      Re-run with --clean-duplicates to remove it automatically.`,
      );
    }
  }

  return 0;
}

export function cmdUninstall(args: { target?: string; dryRun?: boolean }): number {
  const home = os.homedir();
  const raw = (args.target ?? "").trim().toLowerCase();
  const targets: InstallTarget[] =
    !raw || raw === "auto" || raw === "all"
      ? ["antigravity", "claude", "codex", "shared"]
      : resolveTargets(raw, home);

  let removed = 0;
  for (const target of targets) {
    const dest = targetDestination(target, home);
    if (!fs.existsSync(dest) && !isSymlink(dest)) continue;
    removed++;
    if (args.dryRun) {
      console.log(`  [dry-run] Would remove ${target}: ${dest}`);
    } else {
      removePathIfExists(dest);
      console.log(`  [removed] ${target}: ${dest}`);
    }
  }

  if (removed === 0) {
    console.log("Nothing to uninstall.");
  }
  return 0;
}
