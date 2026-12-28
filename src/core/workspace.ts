/**
 * Workspace configuration, asset paths, and common file operations.
 */
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import YAML from "yaml";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

function detectSkillDir(): string {
  // Works both from src/core/workspace.ts (dev) and dist/walker.mjs or assets/skill-walker/scripts/walker.mjs (bundled)
  const parent = path.resolve(__dirname, "..");
  if (fs.existsSync(path.join(parent, "SKILL.md"))) {
    return parent;
  }
  const repoSkill = path.resolve(parent, "assets", "skill-walker");
  if (fs.existsSync(path.join(repoSkill, "SKILL.md"))) {
    return repoSkill;
  }
  const grandParent = path.resolve(parent, "..");
  const grandSkill = path.resolve(grandParent, "assets", "skill-walker");
  if (fs.existsSync(path.join(grandSkill, "SKILL.md"))) {
    return grandSkill;
  }
  return parent;
}

export const SKILL_DIR = detectSkillDir();
export const BUNDLED_TEMPLATES_DIR = path.join(SKILL_DIR, "templates");

const _REPO_CANDIDATE = path.resolve(SKILL_DIR, "..", "..");
export const _IN_REPO =
  fs.existsSync(path.join(_REPO_CANDIDATE, "assets", "skill-walker")) &&
  fs.existsSync(path.join(_REPO_CANDIDATE, "walker.example.yaml"));

export const ROOT_DIR = _IN_REPO ? _REPO_CANDIDATE : SKILL_DIR;

export interface WorkspacePaths {
  homeDir: string;
  assetsDir: string;
  templateDir: string;
  radarDir: string;
  radarQueriesPath: string;
  radarInboxPath: string;
  radarStatePath: string;
  radarPatternsDir: string;
  reportsDir: string;
  backupsDir: string;
  jobsDir: string;
  configPath: string;
  pricingPath: string;
  walkStatePath: string;
}

function buildPaths(homeDir: string): WorkspacePaths {
  const assetsDir = path.join(homeDir, "assets");
  let templateDir: string;
  if (isDir(path.join(assetsDir, "_template"))) {
    templateDir = path.join(assetsDir, "_template");
  } else if (isDir(path.join(BUNDLED_TEMPLATES_DIR, "asset"))) {
    templateDir = path.join(BUNDLED_TEMPLATES_DIR, "asset");
  } else {
    templateDir = path.join(ROOT_DIR, "assets", "_template");
  }

  const radarDir = path.join(homeDir, "radar");
  let radarQueriesPath: string;
  if (isFile(path.join(radarDir, "queries.yaml"))) {
    radarQueriesPath = path.join(radarDir, "queries.yaml");
  } else if (isFile(path.join(BUNDLED_TEMPLATES_DIR, "queries.yaml"))) {
    radarQueriesPath = path.join(BUNDLED_TEMPLATES_DIR, "queries.yaml");
  } else {
    radarQueriesPath = path.join(ROOT_DIR, "radar", "queries.example.yaml");
  }

  let configPath: string;
  if (isFile(path.join(homeDir, "walker.yaml"))) {
    configPath = path.join(homeDir, "walker.yaml");
  } else if (isFile(path.join(BUNDLED_TEMPLATES_DIR, "walker.yaml"))) {
    configPath = path.join(BUNDLED_TEMPLATES_DIR, "walker.yaml");
  } else {
    configPath = path.join(ROOT_DIR, "walker.example.yaml");
  }

  let pricingPath: string;
  if (isFile(path.join(homeDir, "pricing.yaml"))) {
    pricingPath = path.join(homeDir, "pricing.yaml");
  } else if (isFile(path.join(BUNDLED_TEMPLATES_DIR, "pricing.yaml"))) {
    pricingPath = path.join(BUNDLED_TEMPLATES_DIR, "pricing.yaml");
  } else {
    pricingPath = path.join(ROOT_DIR, "pricing.example.yaml");
  }

  return {
    homeDir,
    assetsDir,
    templateDir,
    radarDir,
    radarQueriesPath,
    radarInboxPath: path.join(radarDir, "inbox.md"),
    radarStatePath: path.join(radarDir, "state.json"),
    radarPatternsDir: path.join(radarDir, "patterns"),
    reportsDir: path.join(homeDir, "reports"),
    backupsDir: path.join(homeDir, "backups"),
    jobsDir: path.join(homeDir, "jobs"),
    configPath,
    pricingPath,
    walkStatePath: path.join(homeDir, "state.json"),
  };
}

export let paths: WorkspacePaths = buildPaths(ROOT_DIR);

export const VALID_CLIS = ["claude", "codex", "antigravity"] as const;
export type ValidCli = (typeof VALID_CLIS)[number];

export const VALID_BACKENDS = ["auto", "cli", "host", "api"] as const;
export type ValidBackend = (typeof VALID_BACKENDS)[number];

export const VALID_KINDS = ["skill", "harness", "rule", "agent"] as const;
export type ValidKind = (typeof VALID_KINDS)[number];

export const VALID_SPLITS = ["dev", "holdout"] as const;
export type ValidSplit = (typeof VALID_SPLITS)[number];

export const VALID_ENGINES = ["cli", "promptfoo"] as const;

export const VALID_EFFORTS = ["none", "minimal", "low", "medium", "high", "xhigh", "max"] as const;
export type ValidEffort = (typeof VALID_EFFORTS)[number];

export function isDir(p: string): boolean {
  try {
    return fs.statSync(p).isDirectory();
  } catch {
    return false;
  }
}

export function isFile(p: string): boolean {
  try {
    return fs.statSync(p).isFile();
  } catch {
    return false;
  }
}

export function isSymlink(p: string): boolean {
  try {
    return fs.lstatSync(p).isSymbolicLink();
  } catch {
    return false;
  }
}

export function expandHome(p: string): string {
  if (p === "~") return os.homedir();
  if (p.startsWith("~/") || p.startsWith("~\\")) {
    return path.join(os.homedir(), p.slice(2));
  }
  return p;
}

export function isRelativeTo(child: string, parent: string): boolean {
  const rel = path.relative(path.resolve(parent), path.resolve(child));
  return rel === "" || (!rel.startsWith("..") && !path.isAbsolute(rel));
}

export function resolveHomeDir(cliHome = ""): string {
  if (cliHome.trim()) {
    return path.resolve(expandHome(cliHome.trim()));
  }
  const envHome = (process.env.SKILL_WALKER_HOME ?? "").trim();
  if (envHome) {
    return path.resolve(expandHome(envHome));
  }
  const defaultPersonal = path.join(os.homedir(), ".skill-walker");
  if (isDir(defaultPersonal)) {
    return path.resolve(defaultPersonal);
  }
  if (_IN_REPO) {
    return path.resolve(_REPO_CANDIDATE);
  }
  return path.resolve(defaultPersonal);
}

export function configureHome(homeDir: string): WorkspacePaths {
  paths = buildPaths(path.resolve(homeDir));
  return paths;
}

export function yamlQuote(value: string): string {
  const escaped = value.replace(/\\/g, "\\\\").replace(/"/g, '\\"').replace(/\n/g, "\\n");
  return `"${escaped}"`;
}

export function parseYamlMapping(filePath: string): Record<string, any> {
  if (!isFile(filePath)) return {};
  try {
    const raw = fs.readFileSync(filePath, "utf-8");
    const parsed = YAML.parse(raw);
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
      return parsed as Record<string, any>;
    }
    return {};
  } catch {
    return {};
  }
}

export function parseEvalCasesRaw(filePath: string): Array<Record<string, any>> {
  if (!isFile(filePath)) return [];
  try {
    const raw = fs.readFileSync(filePath, "utf-8");
    const parsed = YAML.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter((item) => item && typeof item === "object" && !Array.isArray(item));
  } catch {
    return [];
  }
}

export function parseEvalCasesYaml(filePath: string): Array<Record<string, string>> {
  if (!isFile(filePath)) return [];
  try {
    const raw = fs.readFileSync(filePath, "utf-8");
    const parsed = YAML.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed
      .filter((item) => item && typeof item === "object" && !Array.isArray(item))
      .map((item) => {
        const out: Record<string, string> = {};
        for (const [k, v] of Object.entries(item)) {
          out[String(k)] = v === null || v === undefined ? "" : String(v);
        }
        return out;
      });
  } catch {
    return [];
  }
}

export function parseYamlListField(filePath: string, fieldName: string): string[] {
  const data = parseYamlMapping(filePath);
  const val = data[fieldName];
  if (!Array.isArray(val)) return [];
  return val.map((x) => String(x ?? "").trim()).filter(Boolean);
}

export function iterAssets(): string[] {
  if (!isDir(paths.assetsDir)) return [];
  return fs
    .readdirSync(paths.assetsDir, { withFileTypes: true })
    .filter((d) => d.isDirectory() && !d.name.startsWith("_"))
    .map((d) => path.join(paths.assetsDir, d.name))
    .sort();
}

export function resolveChampionPath(assetDir: string, meta: Record<string, any>): string | null {
  const src = String(meta.source_path ?? "").trim();
  if (src) {
    let candidate = expandHome(src);
    if (!path.isAbsolute(candidate)) {
      candidate = path.resolve(ROOT_DIR, candidate);
    }
    if (isFile(candidate)) {
      try {
        return fs.realpathSync(candidate);
      } catch {
        return path.resolve(candidate);
      }
    }
  }
  const entryFile = String(meta.entry_file ?? "SKILL.md").trim() || "SKILL.md";
  const fallback = path.join(assetDir, entryFile);
  if (isFile(fallback)) {
    try {
      return fs.realpathSync(fallback);
    } catch {
      return path.resolve(fallback);
    }
  }
  return null;
}

export function displayWidth(text: string): number {
  let width = 0;
  for (const ch of text) {
    const cp = ch.codePointAt(0) ?? 0;
    // East Asian Wide / Fullwidth + common emoji blocks
    if (
      (cp >= 0x1100 && cp <= 0x115f) ||
      (cp >= 0x2e80 && cp <= 0xa4cf) ||
      (cp >= 0xac00 && cp <= 0xd7a3) ||
      (cp >= 0xf900 && cp <= 0xfaff) ||
      (cp >= 0xfe10 && cp <= 0xfe6f) ||
      (cp >= 0xff00 && cp <= 0xff60) ||
      (cp >= 0x1f300 && cp <= 0x1faff)
    ) {
      width += 2;
    } else {
      width += 1;
    }
  }
  return width;
}

export function padDisplay(text: string, width: number): string {
  return text + " ".repeat(Math.max(0, width - displayWidth(text)));
}

export function printTable(headers: string[], rows: string[][]): void {
  const widths = headers.map((h) => displayWidth(h));
  for (const row of rows) {
    for (let i = 0; i < row.length; i++) {
      widths[i] = Math.max(widths[i] ?? 0, displayWidth(row[i] ?? ""));
    }
  }
  const line = (cells: string[]) =>
    cells.map((c, i) => padDisplay(c ?? "", widths[i] ?? 0)).join("  ").trimEnd();
  console.log(line(headers));
  console.log(line(widths.map((w) => "-".repeat(w))));
  for (const row of rows) {
    console.log(line(row));
  }
}

export function historyId(): string {
  const now = new Date();
  const stamp = now.toISOString().replace(/[-:]/g, "").replace(/\.\d+Z$/, "");
  return `${stamp}-${crypto.randomUUID().replace(/-/g, "")}`;
}

export function dashboardReport(report: Record<string, any>): Record<string, any> {
  if (report.split !== "holdout") return report;
  const artifactCounts: Record<string, number> = { ...(report.artifact_counts ?? {}) };
  for (const row of report.details ?? []) {
    if (!row || typeof row !== "object" || !row.artifacts || typeof row.artifacts !== "object") continue;
    const key = String(row.candidate ?? "");
    artifactCounts[key] = (artifactCounts[key] ?? 0) + Object.keys(row.artifacts).length;
  }
  return { ...report, details: [], artifact_counts: artifactCounts };
}

export function loadJsonState(filePath: string): Record<string, any> {
  if (!isFile(filePath)) return {};
  try {
    const parsed = JSON.parse(fs.readFileSync(filePath, "utf-8"));
    return parsed && typeof parsed === "object" && !Array.isArray(parsed) ? parsed : {};
  } catch {
    return {};
  }
}

export function saveJsonState(filePath: string, data: unknown): void {
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
  fs.writeFileSync(filePath, JSON.stringify(data, null, 2) + "\n", "utf-8");
}

export function writeJsonAtomically(filePath: string, data: unknown): void {
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
  const tmp = `${filePath}.${process.pid}.${Date.now()}.tmp`;
  try {
    fs.writeFileSync(tmp, JSON.stringify(data, null, 2) + "\n", "utf-8");
    fs.renameSync(tmp, filePath);
  } finally {
    try {
      if (fs.existsSync(tmp)) fs.unlinkSync(tmp);
    } catch {
      // ignore
    }
  }
}

export function writeHistory(kind: string, runId: string, data: unknown): void {
  writeJsonAtomically(path.join(paths.reportsDir, "history", kind, `${runId}.json`), data);
}

export function fileSha256(filePath: string | null): string {
  if (!filePath || !isFile(filePath)) return "";
  return crypto.createHash("sha256").update(fs.readFileSync(filePath)).digest("hex");
}

export function textSha256(text: string): string {
  return crypto.createHash("sha256").update(text, "utf-8").digest("hex");
}

export const WALKER_CMD = `node ${path.join(SKILL_DIR, "scripts", "walker.mjs")}`;
