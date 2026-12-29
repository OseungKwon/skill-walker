/**
 * Explicit, hash-bound skill bundles. Never discover evals by walking a directory.
 */
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { isFile, isRelativeTo, isSymlink } from "./workspace.js";

export const MANIFEST = "walker-package.json";

export function safeName(name: string): string {
  if (typeof name !== "string" || !name || name.includes("\\")) {
    throw new Error("Invalid package path");
  }
  const normalized = path.posix.normalize(name);
  const parts = normalized.split("/");
  if (path.posix.isAbsolute(name) || parts.includes("..") || normalized !== name) {
    throw new Error(`Invalid package path: ${name}`);
  }
  if (name !== "SKILL.md" && ((parts[0] !== "scripts" && parts[0] !== "references") || parts.length < 2)) {
    throw new Error(`Only SKILL.md, scripts/ and references/ are package inputs: ${name}`);
  }
  return name;
}

export function bundleFiles(entry: string): Record<string, Buffer> {
  const dir = path.dirname(entry);
  const entryName = path.basename(entry);
  const manifestPath = path.join(dir, MANIFEST);
  if (!isFile(manifestPath)) {
    return { [entryName]: fs.readFileSync(entry) };
  }
  if (isSymlink(manifestPath)) {
    throw new Error("Package manifest must not be a symlink");
  }
  const data = JSON.parse(fs.readFileSync(manifestPath, "utf-8"));
  const names = data && typeof data === "object" ? data.files : null;
  if (
    !data ||
    typeof data !== "object" ||
    data.schema_version !== 1 ||
    !Array.isArray(names) ||
    names.length === 0 ||
    !names.every((n) => typeof n === "string") ||
    new Set(names).size !== names.length
  ) {
    throw new Error("Invalid package manifest");
  }
  if (entryName !== "SKILL.md" || !names.includes("SKILL.md")) {
    throw new Error("Package entry must be SKILL.md");
  }
  const resolvedDir = fs.existsSync(dir) ? fs.realpathSync(dir) : dir;
  const result: Record<string, Buffer> = {};
  for (const name of names) {
    safeName(name);
    const full = path.join(dir, name);
    if (isSymlink(full) || !isRelativeTo(fs.existsSync(full) ? fs.realpathSync(full) : full, resolvedDir) || !isFile(full)) {
      throw new Error(`Invalid package file: ${name}`);
    }
    result[name] = fs.readFileSync(full);
  }
  result[MANIFEST] = fs.readFileSync(manifestPath);
  return result;
}

export function bundleHashes(entry: string): Record<string, string> {
  const files = bundleFiles(entry);
  const out: Record<string, string> = {};
  for (const [name, content] of Object.entries(files)) {
    out[name] = crypto.createHash("sha256").update(content).digest("hex");
  }
  return out;
}

export function writeGeneratedBundle(raw: string, destination: string): string {
  const data = JSON.parse(raw);
  const files = data && typeof data === "object" ? data.files : null;
  if (
    !data ||
    typeof data !== "object" ||
    data.schema_version !== 1 ||
    !files ||
    typeof files !== "object" ||
    Array.isArray(files) ||
    !("SKILL.md" in files)
  ) {
    throw new Error("Expected package JSON with schema_version=1 and files including SKILL.md");
  }
  const entries = Object.entries(files);
  if (entries.length > 64) {
    throw new Error("Package has too many files");
  }
  let totalBytes = 0;
  for (const [name, content] of entries) {
    safeName(name);
    if (typeof content !== "string" || !content.trim()) {
      throw new Error("Package files must have nonempty text contents");
    }
    totalBytes += Buffer.byteLength(content, "utf-8");
  }
  if (totalBytes > 1_000_000) {
    throw new Error("Package exceeds 1 MB");
  }
  if (fs.existsSync(destination)) {
    throw new Error(`Destination already exists: ${destination}`);
  }
  fs.mkdirSync(destination, { recursive: true });
  for (const [name, content] of entries) {
    const target = path.join(destination, name);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.writeFileSync(target, content as string, "utf-8");
  }
  fs.writeFileSync(
    path.join(destination, MANIFEST),
    JSON.stringify({ schema_version: 1, files: Object.keys(files).sort() }, null, 2) + "\n",
    "utf-8",
  );
  return path.join(destination, "SKILL.md");
}

export interface RationaleEntry {
  source: "dev_failure" | "radar" | "placement_rubric" | "diet";
  ref?: string;
  change: string;
  expected_effect: string;
}

const VALID_RATIONALE_SOURCES = new Set(["dev_failure", "radar", "placement_rubric", "diet"]);

export function saveCandidateRationale(raw: string, candidatesDir: string, candId: string): string | null {
  try {
    const data = JSON.parse(raw);
    const plan = data && typeof data === "object" ? data.change_plan : null;
    if (!Array.isArray(plan) || plan.length === 0) return null;
    const entries: RationaleEntry[] = [];
    for (const row of plan) {
      if (!row || typeof row !== "object") continue;
      const source = String(row.source ?? "").trim();
      const change = String(row.change ?? "").trim();
      const expected = String(row.expected_effect ?? "").trim();
      if (!VALID_RATIONALE_SOURCES.has(source) || !change) continue;
      entries.push({
        source: source as RationaleEntry["source"],
        ref: typeof row.ref === "string" && row.ref.trim() ? row.ref.trim() : undefined,
        change,
        expected_effect: expected,
      });
    }
    if (entries.length === 0) return null;
    fs.mkdirSync(candidatesDir, { recursive: true });
    const outPath = path.join(candidatesDir, `${candId}.rationale.json`);
    fs.writeFileSync(
      outPath,
      JSON.stringify({ schema_version: 1, candidate: candId, saved_at: new Date().toISOString(), change_plan: entries }, null, 2) + "\n",
      "utf-8",
    );
    return outPath;
  } catch {
    return null;
  }
}

export function loadCandidateRationale(candidatesDir: string, candId: string): RationaleEntry[] {
  const file = path.join(candidatesDir, `${candId}.rationale.json`);
  if (!isFile(file)) return [];
  try {
    const data = JSON.parse(fs.readFileSync(file, "utf-8"));
    return Array.isArray(data?.change_plan) ? (data.change_plan as RationaleEntry[]) : [];
  } catch {
    return [];
  }
}

export function installBundle(entry: string, target: string, backup: string): void {
  if (path.basename(target) !== "SKILL.md") {
    throw new Error("Package promotion requires a SKILL.md Champion entry");
  }
  const files = bundleFiles(entry);
  const previous = bundleFiles(target);
  const targetDir = path.dirname(target);
  const names = Array.from(new Set([...Object.keys(files), ...Object.keys(previous)]));
  const before: Record<string, Buffer | null> = {};

  for (const name of names) {
    const dst = path.join(targetDir, name);
    if (isSymlink(dst) || !isRelativeTo(dst, targetDir)) {
      throw new Error("Package destination escapes Champion directory");
    }
    if (fs.existsSync(dst) && !isFile(dst)) {
      throw new Error("Package destination is not a file");
    }
    before[name] = fs.existsSync(dst) ? fs.readFileSync(dst) : null;
  }

  if (fs.existsSync(backup)) {
    throw new Error(`Backup path already exists: ${backup}`);
  }
  fs.mkdirSync(backup, { recursive: true });
  for (const [name, content] of Object.entries(before)) {
    if (content !== null) {
      const dst = path.join(backup, name);
      fs.mkdirSync(path.dirname(dst), { recursive: true });
      fs.writeFileSync(dst, content);
    }
  }
  fs.writeFileSync(
    path.join(backup, "restore.json"),
    JSON.stringify(
      {
        remove_on_restore: Object.entries(before)
          .filter(([, v]) => v === null)
          .map(([k]) => k),
      },
      null,
      2,
    ),
    "utf-8",
  );

  try {
    const ordered = [...names].sort((a, b) => (a === MANIFEST ? 1 : b === MANIFEST ? -1 : a.localeCompare(b)));
    for (const name of ordered) {
      const dst = path.join(targetDir, name);
      if (!(name in files)) {
        if (fs.existsSync(dst)) fs.unlinkSync(dst);
        continue;
      }
      fs.mkdirSync(path.dirname(dst), { recursive: true });
      const staged = `${dst}.${process.pid}.${Date.now()}.tmp`;
      try {
        fs.writeFileSync(staged, files[name]);
        fs.renameSync(staged, dst);
      } finally {
        if (fs.existsSync(staged)) fs.unlinkSync(staged);
      }
    }
  } catch (err) {
    for (const [name, content] of Object.entries(before)) {
      const dst = path.join(targetDir, name);
      if (content === null) {
        if (fs.existsSync(dst)) fs.unlinkSync(dst);
      } else {
        fs.mkdirSync(path.dirname(dst), { recursive: true });
        fs.writeFileSync(dst, content);
      }
    }
    throw err;
  }
}
