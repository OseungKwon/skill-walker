/**
 * Capability inventory extraction, lossless preservation checks,
 * eval coverage calculation, and case-level regression detection.
 */
import { spawnSync } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { MANIFEST, bundleFiles } from "./packages.js";
import { isDir, isFile } from "./workspace.js";

export type CapabilityKind = "section" | "reference" | "script" | "trigger";

export interface CapabilityItem {
  id: string;
  kind: CapabilityKind;
  title: string;
  source_file: string;
  keywords: string[];
  size_bytes: number;
}

export interface Inventory {
  schema_version: 1;
  source_entry: string;
  source_sha256: string;
  generated_at: string;
  total_bytes: number;
  items: CapabilityItem[];
}

export type PreservationStatus =
  | "kept_in_skill"
  | "moved_to_reference"
  | "moved_to_script"
  | "approved_drop"
  | "dropped_unjustified";

export interface PreservationItem {
  id: string;
  kind: CapabilityKind;
  title: string;
  source_file: string;
  status: PreservationStatus;
  location: string;
  reason: string;
}

export interface PreservationResult {
  ok: boolean;
  total: number;
  preserved: number;
  dropped: number;
  counts: Record<PreservationStatus, number>;
  items: PreservationItem[];
  unjustified_drops: PreservationItem[];
  missing_pointers: PreservationItem[];
}

export interface CoverageItem {
  id: string;
  kind: CapabilityKind;
  title: string;
  covered: boolean;
  matched_cases: string[];
  match_type: "explicit" | "inferred" | "none";
}

export interface CoverageResult {
  ok: boolean;
  total: number;
  covered: number;
  uncovered: number;
  uncovered_ids: string[];
  uncovered_items: CoverageItem[];
  items: CoverageItem[];
}

export interface CaseRegression {
  case_id: string;
  champion_score: number;
  candidate_score: number;
  reason: string;
}

const STOP_WORDS = new Set([
  "the", "and", "for", "with", "that", "this", "from", "your", "when", "what",
  "how", "use", "using", "used", "into", "will", "should", "must", "need",
  "also", "more", "most", "only", "very", "such", "than", "then", "them",
  "they", "their", "there", "here", "have", "has", "been", "being", "about",
  "over", "under", "after", "before", "between", "through", "during", "each",
  "all", "any", "both", "some", "does", "done", "make", "made", "file", "files",
  "code", "guide", "overview", "summary", "example", "examples", "note", "notes",
  "section", "step", "steps", "common", "best", "practices", "pattern", "patterns",
  "quick", "start", "reference", "references", "script", "scripts", "skill",
  "build", "create", "check", "update", "setup", "install", "run", "read", "write",
  "항목", "기준", "규칙", "예시", "정리", "가이드", "설명", "주의", "방법", "사용", "작성", "확인",
]);

function slugify(raw: string, fallback: string): string {
  const s = raw
    .toLowerCase()
    .replace(/[^a-z0-9가-힣_-]+/g, "-")
    .replace(/^[-_]+|[-_]+$/g, "");
  if (!s) return fallback;
  return s.slice(0, 48);
}

function uniqueId(prefix: string, raw: string, seen: Set<string>): string {
  const base = `${prefix}-${slugify(raw, "item")}`;
  let id = base;
  let idx = 2;
  while (seen.has(id)) {
    id = `${base.slice(0, 44)}-${idx}`;
    idx++;
  }
  seen.add(id);
  return id;
}

function splitFrontmatter(text: string): { frontmatter: string; body: string } {
  const m = /^---\r?\n([\s\S]*?)\r?\n---\r?\n?/.exec(text);
  if (!m) return { frontmatter: "", body: text };
  return { frontmatter: m[1], body: text.slice(m[0].length) };
}

function extractDescription(frontmatter: string): string {
  const lines = frontmatter.split(/\r?\n/);
  const out: string[] = [];
  let inDesc = false;
  for (const ln of lines) {
    const m = /^description:\s*(.*)$/.exec(ln);
    if (m) {
      const val = m[1].trim();
      if (val && val !== "|" && val !== ">") {
        return val.replace(/^['"]|['"]$/g, "");
      }
      inDesc = true;
      continue;
    }
    if (inDesc) {
      if (/^\s+/.test(ln)) out.push(ln.trim());
      else break;
    }
  }
  return out.join(" ").trim();
}

export function extractKeywords(text: string, limit = 16): string[] {
  const scored = new Map<string, number>();
  const add = (tok: string, weight: number) => {
    const clean = tok.trim().toLowerCase().replace(/^['"`(]+|['"`),.:;!?]+$/g, "");
    if (!clean || clean.length < 3 || STOP_WORDS.has(clean)) return;
    if (/^\d+$/.test(clean)) return;
    scored.set(clean, (scored.get(clean) ?? 0) + weight);
  };

  // Backticked identifiers and API names are strongest signals
  for (const m of text.matchAll(/`([^`\n]{3,48})`/g)) {
    const inner = m[1].trim();
    if (!inner.includes(" ") && /[a-zA-Z_.]/.test(inner)) {
      add(inner, 6);
    }
    for (const part of inner.split(/[\s,/()]+/)) {
      if (part.length >= 3) add(part, 3);
    }
  }

  // Dotted API identifiers (e.g. chrome.sidePanel, declarativeNetRequest)
  for (const m of text.matchAll(/\b[a-zA-Z_][a-zA-Z0-9_]*\.[a-zA-Z_][a-zA-Z0-9_.]*\b/g)) {
    add(m[0], 5);
  }
  // camelCase / PascalCase technical terms
  for (const m of text.matchAll(/\b[a-z]+[A-Z][a-zA-Z0-9]*\b/g)) {
    add(m[0], 4);
  }

  // General EN/KO tokens
  for (const m of text.matchAll(/[a-zA-Z][a-zA-Z0-9_-]{2,}|[가-힣]{2,}/g)) {
    add(m[0], 1);
  }

  return [...scored.entries()]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .slice(0, limit)
    .map(([tok]) => tok);
}

function isStrongIdentifier(kw: string): boolean {
  return kw.includes(".") || kw.includes("_") || kw.includes("-") || /[a-z][A-Z]/.test(kw) || kw.length >= 10;
}

function walkSubdirFiles(rootDir: string, subName: "references" | "scripts"): string[] {
  const target = path.join(rootDir, subName);
  if (!isDir(target)) return [];
  const out: string[] = [];
  const walk = (dir: string) => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
      if (entry.name.startsWith(".")) continue;
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) {
        if (entry.name === "node_modules" || entry.name === "evals") continue;
        walk(full);
      } else if (entry.isFile()) {
        if (subName === "references" && !/\.(md|txt)$/i.test(entry.name)) continue;
        out.push(path.relative(rootDir, full).split(path.sep).join("/"));
      }
    }
  };
  walk(target);
  return out;
}

export function extractInventory(skillEntry: string): Inventory {
  const raw = fs.readFileSync(skillEntry, "utf-8");
  const baseDir = path.dirname(skillEntry);
  const { frontmatter, body } = splitFrontmatter(raw);
  const seen = new Set<string>();
  const items: CapabilityItem[] = [];
  let totalBytes = Buffer.byteLength(raw, "utf-8");

  // 1. Trigger description keywords
  const desc = extractDescription(frontmatter);
  if (desc) {
    const kws = extractKeywords(desc, 12);
    if (kws.length > 0) {
      items.push({
        id: uniqueId("trigger", "description", seen),
        kind: "trigger",
        title: desc.length > 96 ? `${desc.slice(0, 93).trimEnd()}...` : desc,
        source_file: path.basename(skillEntry),
        keywords: kws,
        size_bytes: Buffer.byteLength(desc, "utf-8"),
      });
    }
  }

  // 2. H2 / H3 sections (skip headings inside fenced code blocks)
  const lines = body.split(/\r?\n/);
  const sections: Array<{ title: string; content: string }> = [];
  let inFence = false;
  let current: { title: string; buf: string[] } | null = null;
  for (const ln of lines) {
    if (/^\s*```/.test(ln)) {
      inFence = !inFence;
      if (current) current.buf.push(ln);
      continue;
    }
    const hm = !inFence ? /^(#{2,3})\s+(.+?)\s*$/.exec(ln) : null;
    if (hm) {
      if (current) {
        sections.push({ title: current.title, content: current.buf.join("\n") });
      }
      current = { title: hm[2].replace(/#+\s*$/, "").trim(), buf: [] };
      continue;
    }
    if (current) current.buf.push(ln);
  }
  if (current) {
    sections.push({ title: current.title, content: current.buf.join("\n") });
  }

  for (const sec of sections) {
    const combined = `${sec.title}\n${sec.content}`;
    const kws = Array.from(new Set([...extractKeywords(sec.title, 6), ...extractKeywords(sec.content, 12)])).slice(0, 16);
    items.push({
      id: uniqueId("sec", sec.title, seen),
      kind: "section",
      title: sec.title,
      source_file: path.basename(skillEntry),
      keywords: kws,
      size_bytes: Buffer.byteLength(combined, "utf-8"),
    });
  }

  // 3. Reference files
  for (const rel of walkSubdirFiles(baseDir, "references")) {
    const full = path.join(baseDir, rel);
    const content = fs.readFileSync(full, "utf-8");
    const size = Buffer.byteLength(content, "utf-8");
    totalBytes += size;
    const stem = path.parse(rel).name;
    const kws = Array.from(new Set([...extractKeywords(stem.replace(/[-_]+/g, " "), 4), ...extractKeywords(content, 12)])).slice(0, 16);
    items.push({
      id: uniqueId("ref", stem, seen),
      kind: "reference",
      title: rel,
      source_file: rel,
      keywords: kws,
      size_bytes: size,
    });
  }

  // 4. Script files
  for (const rel of walkSubdirFiles(baseDir, "scripts")) {
    const full = path.join(baseDir, rel);
    const buf = fs.readFileSync(full);
    const text = buf.toString("utf-8");
    totalBytes += buf.length;
    const stem = path.parse(rel).name;
    const kws = Array.from(new Set([...extractKeywords(stem.replace(/[-_]+/g, " "), 4), ...extractKeywords(text.slice(0, 4000), 8)])).slice(0, 12);
    items.push({
      id: uniqueId("script", stem, seen),
      kind: "script",
      title: rel,
      source_file: rel,
      keywords: kws,
      size_bytes: buf.length,
    });
  }

  return {
    schema_version: 1,
    source_entry: skillEntry,
    source_sha256: crypto.createHash("sha256").update(raw).digest("hex"),
    generated_at: new Date().toISOString(),
    total_bytes: totalBytes,
    items,
  };
}

export function inventoryPath(assetDir: string): string {
  return path.join(assetDir, "inventory.json");
}

export function saveInventory(assetDir: string, inventory: Inventory): string {
  const dst = inventoryPath(assetDir);
  fs.writeFileSync(dst, JSON.stringify(inventory, null, 2) + "\n", "utf-8");
  return dst;
}

export function loadInventory(assetDir: string): Inventory | null {
  const file = inventoryPath(assetDir);
  if (!isFile(file)) return null;
  try {
    const data = JSON.parse(fs.readFileSync(file, "utf-8"));
    if (data && data.schema_version === 1 && Array.isArray(data.items)) {
      return data as Inventory;
    }
    return null;
  } catch {
    return null;
  }
}

function loadCandidateFiles(candidateEntry: string): { skillText: string; refs: Record<string, string>; scripts: Record<string, string> } {
  const dir = path.dirname(candidateEntry);
  const refs: Record<string, string> = {};
  const scripts: Record<string, string> = {};

  if (isFile(path.join(dir, MANIFEST))) {
    const bundle = bundleFiles(candidateEntry);
    const skillText = (bundle["SKILL.md"] ?? fs.readFileSync(candidateEntry)).toString("utf-8");
    for (const [name, buf] of Object.entries(bundle)) {
      if (name.startsWith("references/")) refs[name] = buf.toString("utf-8");
      else if (name.startsWith("scripts/")) scripts[name] = buf.toString("utf-8");
    }
    return { skillText, refs, scripts };
  }

  const skillText = fs.readFileSync(candidateEntry, "utf-8");
  if (path.basename(candidateEntry) === "SKILL.md") {
    for (const rel of walkSubdirFiles(dir, "references")) {
      refs[rel] = fs.readFileSync(path.join(dir, rel), "utf-8");
    }
    for (const rel of walkSubdirFiles(dir, "scripts")) {
      scripts[rel] = fs.readFileSync(path.join(dir, rel), "utf-8");
    }
  }
  return { skillText, refs, scripts };
}

function normalizeText(text: string): string {
  return text.toLowerCase().replace(/\s+/g, " ");
}

function matchesItem(item: CapabilityItem, textLower: string): { matched: boolean; hits: string[] } {
  if (item.kind === "section") {
    const cleanTitle = item.title.toLowerCase().replace(/^[0-9.]+\s*/, "").trim();
    if (cleanTitle.length >= 4 && textLower.includes(cleanTitle)) {
      return { matched: true, hits: [cleanTitle] };
    }
  }

  const hits = item.keywords.filter((kw) => kw && textLower.includes(kw.toLowerCase()));
  if (hits.length === 0) return { matched: false, hits };

  // Trigger descriptions need broad coverage (at least 50% capped at 3)
  if (item.kind === "trigger") {
    const needed = Math.min(3, Math.max(1, Math.ceil(item.keywords.length * 0.4)));
    return { matched: hits.length >= needed, hits };
  }

  // Reference / script files match if their stem appears or >= 2 keywords match
  const stem = path.parse(item.source_file).name.toLowerCase();
  if ((item.kind === "reference" || item.kind === "script") && stem.length >= 3 && textLower.includes(stem)) {
    return { matched: true, hits: [stem, ...hits] };
  }

  const needed = item.keywords.length <= 2 ? 1 : Math.min(2, item.keywords.length);
  if (hits.length >= needed) return { matched: true, hits };

  // A single distinctive API/identifier hit is enough for focused sections
  if (hits.some(isStrongIdentifier) && item.keywords.length <= 4) {
    return { matched: true, hits };
  }
  return { matched: false, hits };
}

function hasSkillPointer(skillTextLower: string, relPath: string): boolean {
  const norm = relPath.toLowerCase().replace(/\\/g, "/");
  const base = path.posix.basename(norm);
  return skillTextLower.includes(norm) || (base.length >= 5 && skillTextLower.includes(base));
}

export function checkPreservation(
  inventory: Inventory,
  candidateEntry: string,
  approvedDrops: string[] = [],
): PreservationResult {
  const { skillText, refs, scripts } = loadCandidateFiles(candidateEntry);
  const skillLower = normalizeText(skillText);
  const dropSet = new Set(approvedDrops.map((s) => String(s).trim()).filter(Boolean));
  const counts: Record<PreservationStatus, number> = {
    kept_in_skill: 0,
    moved_to_reference: 0,
    moved_to_script: 0,
    approved_drop: 0,
    dropped_unjustified: 0,
  };
  const items: PreservationItem[] = [];

  for (const item of inventory.items) {
    if (dropSet.has(item.id)) {
      counts.approved_drop++;
      items.push({
        id: item.id,
        kind: item.kind,
        title: item.title,
        source_file: item.source_file,
        status: "approved_drop",
        location: "approved_drops",
        reason: "Explicitly approved for removal in requirements.json",
      });
      continue;
    }

    // For reference / script items, require the actual file + SKILL.md pointer
    // (or explicit approval in approved_drops). Do not silently treat a couple of
    // generic keywords in SKILL.md as preserving a whole reference/script file.
    if (item.kind === "reference") {
      if (item.source_file in refs && hasSkillPointer(skillLower, item.source_file)) {
        counts.moved_to_reference++;
        items.push({
          id: item.id,
          kind: item.kind,
          title: item.title,
          source_file: item.source_file,
          status: "moved_to_reference",
          location: item.source_file,
          reason: `Preserved in ${item.source_file} with SKILL.md pointer`,
        });
      } else if (item.source_file in refs) {
        counts.dropped_unjustified++;
        items.push({
          id: item.id,
          kind: item.kind,
          title: item.title,
          source_file: item.source_file,
          status: "dropped_unjustified",
          location: item.source_file,
          reason: `Missing SKILL.md pointer to ${item.source_file}`,
        });
      } else {
        counts.dropped_unjustified++;
        items.push({
          id: item.id,
          kind: item.kind,
          title: item.title,
          source_file: item.source_file,
          status: "dropped_unjustified",
          location: "missing",
          reason: `Reference file missing from candidate: ${item.source_file}`,
        });
      }
      continue;
    }

    if (item.kind === "script") {
      if (item.source_file in scripts && hasSkillPointer(skillLower, item.source_file)) {
        counts.moved_to_script++;
        items.push({
          id: item.id,
          kind: item.kind,
          title: item.title,
          source_file: item.source_file,
          status: "moved_to_script",
          location: item.source_file,
          reason: `Preserved in ${item.source_file} with SKILL.md pointer`,
        });
      } else if (item.source_file in scripts) {
        counts.dropped_unjustified++;
        items.push({
          id: item.id,
          kind: item.kind,
          title: item.title,
          source_file: item.source_file,
          status: "dropped_unjustified",
          location: item.source_file,
          reason: `Missing SKILL.md pointer to ${item.source_file}`,
        });
      } else {
        counts.dropped_unjustified++;
        items.push({
          id: item.id,
          kind: item.kind,
          title: item.title,
          source_file: item.source_file,
          status: "dropped_unjustified",
          location: "missing",
          reason: `Script file missing from candidate: ${item.source_file}`,
        });
      }
      continue;
    }

    // 1. Kept in SKILL.md
    const skillMatch = matchesItem(item, skillLower);
    if (skillMatch.matched) {
      counts.kept_in_skill++;
      items.push({
        id: item.id,
        kind: item.kind,
        title: item.title,
        source_file: item.source_file,
        status: "kept_in_skill",
        location: "SKILL.md",
        reason: `Kept in SKILL.md (${skillMatch.hits.slice(0, 3).join(", ")})`,
      });
      continue;
    }

    // 2. Moved to references/
    let refUnpointed: string | null = null;
    let refMatched: { rel: string; hits: string[] } | null = null;
    for (const [rel, content] of Object.entries(refs)) {
      const m = matchesItem(item, normalizeText(`${rel}\n${content}`));
      if (!m.matched) continue;
      if (hasSkillPointer(skillLower, rel)) {
        refMatched = { rel, hits: m.hits };
        break;
      }
      if (!refUnpointed) refUnpointed = rel;
    }
    if (refMatched) {
      counts.moved_to_reference++;
      items.push({
        id: item.id,
        kind: item.kind,
        title: item.title,
        source_file: item.source_file,
        status: "moved_to_reference",
        location: refMatched.rel,
        reason: `Moved to ${refMatched.rel} with SKILL.md pointer`,
      });
      continue;
    }

    // 3. Moved to scripts/
    let scriptUnpointed: string | null = null;
    let scriptMatched: { rel: string; hits: string[] } | null = null;
    for (const [rel, content] of Object.entries(scripts)) {
      const m = matchesItem(item, normalizeText(`${rel}\n${content}`));
      if (!m.matched) continue;
      if (hasSkillPointer(skillLower, rel)) {
        scriptMatched = { rel, hits: m.hits };
        break;
      }
      if (!scriptUnpointed) scriptUnpointed = rel;
    }
    if (scriptMatched) {
      counts.moved_to_script++;
      items.push({
        id: item.id,
        kind: item.kind,
        title: item.title,
        source_file: item.source_file,
        status: "moved_to_script",
        location: scriptMatched.rel,
        reason: `Moved to ${scriptMatched.rel} with SKILL.md pointer`,
      });
      continue;
    }

    // 4. Content moved but SKILL.md pointer missing -> blocking!
    if (refUnpointed) {
      counts.dropped_unjustified++;
      items.push({
        id: item.id,
        kind: item.kind,
        title: item.title,
        source_file: item.source_file,
        status: "dropped_unjustified",
        location: refUnpointed,
        reason: `Missing SKILL.md pointer to ${refUnpointed}`,
      });
      continue;
    }
    if (scriptUnpointed) {
      counts.dropped_unjustified++;
      items.push({
        id: item.id,
        kind: item.kind,
        title: item.title,
        source_file: item.source_file,
        status: "dropped_unjustified",
        location: scriptUnpointed,
        reason: `Missing SKILL.md pointer to ${scriptUnpointed}`,
      });
      continue;
    }

    counts.dropped_unjustified++;
    items.push({
      id: item.id,
      kind: item.kind,
      title: item.title,
      source_file: item.source_file,
      status: "dropped_unjustified",
      location: "missing",
      reason: `Capability not found in candidate (${item.keywords.slice(0, 3).join(", ") || item.title})`,
    });
  }

  const dropped = counts.dropped_unjustified;
  const total = inventory.items.length;
  const preserved = total - dropped;
  const unjustified_drops = items.filter((i) => i.status === "dropped_unjustified");
  const missing_pointers = unjustified_drops.filter((i) => i.reason.startsWith("Missing SKILL.md pointer"));

  return {
    ok: dropped === 0,
    total,
    preserved,
    dropped,
    counts,
    items,
    unjustified_drops,
    missing_pointers,
  };
}

export function checkCoverage(
  inventory: Inventory,
  evalCases: Array<Record<string, any>>,
): CoverageResult {
  const items: CoverageItem[] = [];
  for (const cap of inventory.items) {
    const explicitMatches: string[] = [];
    const inferredMatches: string[] = [];

    for (const c of evalCases) {
      const cid = String(c.id ?? "").trim() || "unknown";
      const covers = Array.isArray(c.covers) ? c.covers.map((x: unknown) => String(x).trim()) : [];
      if (covers.includes(cap.id)) {
        explicitMatches.push(cid);
        continue;
      }
      const caseText = normalizeText(`${c.input ?? ""}\n${c.expected ?? ""}\n${c.rubric ?? ""}`);
      if (!caseText.trim()) continue;
      const m = matchesItem(cap, caseText);
      if (m.matched) {
        inferredMatches.push(cid);
      }
    }

    if (explicitMatches.length > 0) {
      items.push({
        id: cap.id,
        kind: cap.kind,
        title: cap.title,
        covered: true,
        matched_cases: explicitMatches,
        match_type: "explicit",
      });
    } else if (inferredMatches.length > 0) {
      items.push({
        id: cap.id,
        kind: cap.kind,
        title: cap.title,
        covered: true,
        matched_cases: inferredMatches,
        match_type: "inferred",
      });
    } else {
      items.push({
        id: cap.id,
        kind: cap.kind,
        title: cap.title,
        covered: false,
        matched_cases: [],
        match_type: "none",
      });
    }
  }

  const uncovered_items = items.filter((i) => !i.covered);
  return {
    ok: uncovered_items.length === 0,
    total: items.length,
    covered: items.length - uncovered_items.length,
    uncovered: uncovered_items.length,
    uncovered_ids: uncovered_items.map((i) => i.id),
    uncovered_items,
    items,
  };
}

export function findCaseRegressions(
  details: Array<Record<string, any>> | undefined,
  candidateId: string,
): CaseRegression[] {
  if (!Array.isArray(details) || details.length === 0) return [];
  const champByCase = new Map<string, Record<string, any>>();
  const candByCase = new Map<string, Record<string, any>>();
  for (const row of details) {
    const cid = String(row.candidate ?? "");
    const caseId = String(row.case_id ?? "");
    if (!caseId) continue;
    if (cid === "champion") champByCase.set(caseId, row);
    else if (cid === candidateId) candByCase.set(caseId, row);
  }
  const regressions: CaseRegression[] = [];
  for (const [caseId, champRow] of champByCase.entries()) {
    const candRow = candByCase.get(caseId);
    if (!candRow) continue;
    if (champRow.pass === true && candRow.pass === false) {
      regressions.push({
        case_id: caseId,
        champion_score: Number(champRow.score ?? 0),
        candidate_score: Number(candRow.score ?? 0),
        reason: String(candRow.reason ?? "").trim() || "Candidate failed previously passing case",
      });
    }
  }
  return regressions;
}

export function loadApprovedDrops(assetDir: string): string[] {
  const reqPath = path.join(assetDir, "requirements.json");
  if (!isFile(reqPath)) return [];
  try {
    const data = JSON.parse(fs.readFileSync(reqPath, "utf-8"));
    if (Array.isArray(data.approved_drops)) {
      return data.approved_drops.map((x: unknown) => String(x).trim()).filter(Boolean);
    }
    return [];
  } catch {
    return [];
  }
}

export interface ScriptCheckFailure {
  file: string;
  reason: string;
}

export interface ScriptCheckResult {
  ok: boolean;
  total: number;
  passed: number;
  failures: ScriptCheckFailure[];
}

export function verifyBundledScripts(candidateEntry: string): ScriptCheckResult {
  const dir = path.dirname(candidateEntry);
  const scriptPaths: string[] = [];
  if (isFile(path.join(dir, MANIFEST))) {
    const bundle = bundleFiles(candidateEntry);
    for (const name of Object.keys(bundle)) {
      if (name.startsWith("scripts/") && /\.(mjs|cjs|js)$/i.test(name)) {
        scriptPaths.push(name);
      }
    }
  } else if (path.basename(candidateEntry) === "SKILL.md") {
    for (const rel of walkSubdirFiles(dir, "scripts")) {
      if (/\.(mjs|cjs|js)$/i.test(rel)) scriptPaths.push(rel);
    }
  }

  const failures: ScriptCheckFailure[] = [];
  for (const rel of scriptPaths) {
    const full = path.join(dir, rel);
    if (!isFile(full)) {
      failures.push({ file: rel, reason: "스크립트 파일을 찾을 수 없어요." });
      continue;
    }
    const syntax = spawnSync(process.execPath, ["--check", full], { encoding: "utf-8", timeout: 5000 });
    if (syntax.status !== 0) {
      const msg = (syntax.stderr || syntax.stdout || "문법 오류").trim().split(/\r?\n/)[0].slice(0, 140);
      failures.push({ file: rel, reason: `문법 오류: ${msg}` });
      continue;
    }
    const smoke = spawnSync(process.execPath, [full, "--help"], { encoding: "utf-8", timeout: 5000 });
    const combinedErr = `${smoke.stderr || ""}\n${smoke.stdout || ""}`;
    if (smoke.error) {
      failures.push({ file: rel, reason: `실행 실패: ${smoke.error.message}` });
    } else if (/SyntaxError|ReferenceError|ERR_MODULE_NOT_FOUND|Cannot find module|TypeError:/i.test(combinedErr)) {
      const line = combinedErr.trim().split(/\r?\n/).find((l) => /Error/i.test(l)) ?? "런타임 오류";
      failures.push({ file: rel, reason: `실행 오류: ${line.slice(0, 140)}` });
    }
  }

  return {
    ok: failures.length === 0,
    total: scriptPaths.length,
    passed: scriptPaths.length - failures.length,
    failures,
  };
}

export function evaluateReplacementVerdict(opts: {
  preservation?: PreservationResult | null;
  coverage?: CoverageResult | null;
  regressions: CaseRegression[];
  scripts?: ScriptCheckResult | null;
  improvementOk: boolean;
  contractOk: boolean;
}): "SAFE_TO_REPLACE" | "PARTIAL" | "BLOCKED" {
  const preservationFailed = opts.preservation ? !opts.preservation.ok : false;
  const scriptFailed = opts.scripts ? !opts.scripts.ok : false;
  if (preservationFailed || scriptFailed || opts.regressions.length > 0) return "BLOCKED";
  const coverageFailed = opts.coverage ? !opts.coverage.ok : false;
  if (coverageFailed || !opts.improvementOk || !opts.contractOk) return "PARTIAL";
  return "SAFE_TO_REPLACE";
}
