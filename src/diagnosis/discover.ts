/**
 * Auto-discovery and portfolio-level diagnostics for skill-walker.
 * Scans local/project skill directories for unregistered/missing skills,
 * cross-path duplicate drift, EN/KO trigger collisions, bloat, and usage.
 */
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { expandHome, isDir, isFile, paths, writeJsonAtomically } from "../core/workspace.js";

export const DEFAULT_USAGE_DAYS = 30;
export const DEFAULT_USAGE_SOURCES: ReadonlyArray<[string, string, "antigravity" | "rglob_jsonl"]> = [
  ["Antigravity", "~/.gemini/antigravity/brain", "antigravity"],
  ["Claude", "~/.claude/projects", "rglob_jsonl"],
  ["Codex", "~/.codex/sessions", "rglob_jsonl"],
];

const SKILL_PATH_USAGE_RE = /\/skills\/([a-z0-9][a-z0-9_-]*)\/SKILL\.md/g;
const SKILL_TOOL_USAGE_RE = /"skill"\s*:\s*"([a-z0-9][a-z0-9_-]*)"/g;
const MAX_SKILLS_PER_LINE = 3;

export const DEFAULT_DISCOVER_DIRS = [
  "~/.agents/skills",
  "~/.claude/skills",
  "~/.codex/skills",
  "~/.gemini/skills",
  "~/.cursor/rules",
] as const;

export const PROJECT_DISCOVER_DIRS = [
  ".agents/skills",
  ".claude/skills",
  ".codex/skills",
  ".cursor/rules",
] as const;

export const BLOAT_BODY_LINES = 250;
export const BLOAT_BODY_TOKENS = 2500;
export const BLOAT_DESC_CHARS = 350;
export const COLLISION_HIGH_THRESHOLD = 0.36;
export const COLLISION_MEDIUM_THRESHOLD = 0.22;

const CONCEPT_NORMALIZE: Record<string, string> = {
  skills: "skill", "스킬": "skill", "에이전트": "agent", agents: "agent",
  "하네스": "harness", "프롬프트": "prompt", prompts: "prompt", "규칙": "rule", "룰": "rule", rules: "rule",
  improving: "improve", improved: "improve", improvement: "improve", "개선": "improve", "개선안": "improve", "점진": "improve",
  evals: "eval", eval: "eval", evaluate: "eval", evaluation: "eval", benchmark: "eval", benchmarks: "eval", "평가": "eval", "평가셋": "eval",
  "검증": "verify", "반영": "verify",
  optimize: "optimize", optimizing: "optimize", optimization: "optimize", "최적화": "optimize",
  "리팩토링": "refactor", "재설계": "redesign", redesigning: "redesign",
  modify: "edit", modifying: "edit", "수정": "edit",
  "점검": "audit", "진단": "audit", auditing: "audit", critique: "audit",
  "은퇴": "retire", "노후화": "stale", "압축": "compress", "다이어트": "compress",
  interfaces: "ui", interface: "ui", frontend: "frontend", "front-end": "frontend", "프론트엔드": "frontend",
  "디자인": "design", designing: "design", designed: "design", aesthetic: "design", aesthetics: "design",
  visual: "visual", "시각": "visual", components: "component", component: "component", "컴포넌트": "component",
  typography: "typography", "타이포그래피": "typography", layout: "layout", "레이아웃": "layout",
  landing: "landing", dashboards: "dashboard", dashboard: "dashboard", websites: "web", website: "web",
  screens: "ui", screen: "ui", styling: "style", styles: "style", css: "css", html: "html", react: "react",
  diagrams: "diagram", diagram: "diagram", "다이어그램": "diagram",
  architecture: "architecture", "아키텍처": "architecture", infra: "infra", "인프라": "infra", topology: "topology", stack: "stack",
  commits: "commit", commit: "commit", "커밋": "commit", rebase: "git", amend: "git", git: "git",
  interview: "interview", "면접": "interview", "기술면접": "interview",
  coding: "coding", "코딩": "coding", "코테": "coding", "알고리즘": "algorithm", algorithm: "algorithm", "라이브코딩": "livecoding",
  "문서": "doc", docs: "doc", "글쓰기": "writing", writing: "writing", "번역": "translate",
  "테스트": "test", tests: "test", testing: "test", "디버깅": "debug", debugging: "debug",
};

const STOPWORDS = new Set([
  "a", "an", "the", "and", "or", "but", "for", "of", "to", "in", "on", "at", "by", "as",
  "with", "from", "into", "about", "over", "after", "before", "between", "through",
  "is", "are", "was", "were", "be", "been", "being", "have", "has", "had", "do", "does",
  "can", "could", "will", "would", "should", "may", "might", "must", "shall",
  "this", "that", "these", "those", "it", "its", "they", "them", "their", "you", "your",
  "user", "users", "when", "where", "what", "how", "why", "which", "who",
  "use", "used", "using", "uses", "want", "wants", "need", "needs", "help", "helps",
  "make", "making", "made", "create", "creating", "new", "existing", "other", "more",
  "all", "any", "each", "also", "only", "just", "not", "no", "dont", "don", "never",
  "based", "such", "like", "than", "then", "very", "well", "better", "best", "good",
  "run", "running", "work", "working", "tasks", "task", "tool", "tools", "file", "files",
  "code", "project", "system", "guide", "guidance", "build", "building", "scratch",
  "etc", "eg", "ie", "via", "per",
  "사용", "사용한다", "사용하지", "않는다", "한다", "하는", "하고", "하며", "하여",
  "위해", "위한", "대한", "통해", "기반", "경우", "때", "때만", "시", "및", "또는", "등",
  "수", "것", "있는", "없는", "직접", "호출", "요청", "일반", "단순", "작업", "도구",
  "메타", "제안", "만들", "만든", "작성", "생성", "처리", "수행", "관련", "전체", "기본",
  "사용자", "사용자가", "우선", "반드시", "먼저", "읽는다", "금지", "자동", "트리거",
]);

const NEGATIVE_BOUNDARY_RE =
  /(사용하지\s*않|트리거\s*금지|적용하지\s*않|대상\s*외|not\s+for|do\s+not\s+use|don't\s+use|don’t\s+use|avoid\s+using|never\s+use)/i;

export function parseSkillFrontmatter(text: string): [Record<string, string>, string] {
  const stripped = text.replace(/^\ufeff/, "");
  if (!stripped.startsWith("---")) return [{}, stripped];
  const lines = stripped.split(/\r?\n/);
  let endIdx = -1;
  for (let i = 1; i < lines.length; i++) {
    if (lines[i].trim() === "---") {
      endIdx = i;
      break;
    }
  }
  if (endIdx === -1) return [{}, stripped];
  const fmLines = lines.slice(1, endIdx);
  const body = lines.slice(endIdx + 1).join("\n").replace(/^\n+/, "");
  const data: Record<string, string> = {};
  let i = 0;
  while (i < fmLines.length) {
    const m = /^([A-Za-z0-9_-]+)\s*:\s*(.*)$/.exec(fmLines[i]);
    if (!m) {
      i++;
      continue;
    }
    const key = m[1].trim().toLowerCase();
    let val = m[2].trim();
    if (val === ">" || val === "|" || val === ">-" || val === "|-") {
      const block: string[] = [];
      i++;
      while (i < fmLines.length && (/^[ \t]/.test(fmLines[i]) || !fmLines[i].trim())) {
        if (fmLines[i].trim()) block.push(fmLines[i].trim());
        i++;
      }
      data[key] = block.join(" ").trim();
      continue;
    }
    if ((val.startsWith('"') && val.endsWith('"')) || (val.startsWith("'") && val.endsWith("'"))) {
      val = val.slice(1, -1);
    }
    data[key] = val.trim();
    i++;
  }
  return [data, body];
}

export function estimateTokens(text: string): number {
  if (!text) return 0;
  let koChars = 0;
  for (const ch of text) {
    const code = ch.charCodeAt(0);
    if ((code >= 0xac00 && code <= 0xd7a3) || (code >= 0x3130 && code <= 0x318f)) {
      koChars++;
    }
  }
  const otherChars = text.length - koChars;
  return Math.max(1, Math.ceil(koChars * 0.7 + otherChars * 0.25));
}

function slugify(name: string): string {
  let slug = name.trim().toLowerCase().replace(/[^a-z0-9_-]+/g, "-").replace(/^[-_]+|[-_]+$/g, "");
  if (!slug || !/^[a-z0-9]/.test(slug)) {
    slug = slug ? `skill-${slug}` : "skill";
  }
  return slug;
}

function resolvePathStr(raw: string): string {
  if (!raw) return "";
  const expanded = expandHome(raw);
  try {
    return fs.realpathSync(expanded);
  } catch {
    return path.resolve(expanded);
  }
}

function dirBundleStats(skillFile: string): [number, number] {
  const parent = path.dirname(skillFile);
  let count = 0;
  let totalBytes = 0;
  const walk = (dir: string) => {
    let entries: fs.Dirent[];
    try {
      entries = fs.readdirSync(dir, { withFileTypes: true });
    } catch {
      return;
    }
    for (const entry of entries) {
      if (entry.name === "__pycache__" || entry.name === ".git" || entry.name === "node_modules") continue;
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) {
        walk(full);
      } else if (entry.isFile()) {
        count++;
        try {
          totalBytes += fs.statSync(full).size;
        } catch {
          // ignore
        }
      }
    }
  };
  walk(parent);
  return [count, totalBytes];
}

const KO_CONCEPT_KEYS = Object.entries(CONCEPT_NORMALIZE).filter(([k]) => /^[가-힣]+$/.test(k));

function extractTerms(name: string, description: string): Set<string> {
  const raw = `${name.replace(/[-_]/g, " ")} ${description}`;
  let cleaned = raw.replace(
    /(?:not\s+for|do\s+not\s+use\s+for|don't\s+use\s+for|don’t\s+use\s+for)[^.\n]*/gi,
    " ",
  );
  cleaned = cleaned.replace(
    /[^.\n]*(?:사용하지\s*않는다|적용하지\s*않는다|트리거\s*금지|대상\s*외)[^.\n]*/g,
    " ",
  );
  const tokens = cleaned.match(/[A-Za-z][A-Za-z0-9+#-]{1,}|[가-힣]{2,}/g) ?? [];
  const concepts = new Set<string>();

  for (const tok of tokens) {
    const low = tok.toLowerCase().replace(/^-+|-+$/g, "");
    if (!low || STOPWORDS.has(low)) continue;
    if (/^[가-힣]+$/.test(low)) {
      let matchedKo = false;
      for (const [koKey, norm] of KO_CONCEPT_KEYS) {
        if (low === koKey || low.startsWith(koKey)) {
          concepts.add(norm);
          matchedKo = true;
        }
      }
      if (matchedKo) continue;
      const stem = low.replace(
        /(에서|으로|에게|부터|까지|처럼|보다|의|을|를|은|는|이|가|에|와|과|도|로|만)$/,
        "",
      );
      if (stem.length >= 2 && !STOPWORDS.has(stem)) {
        concepts.add(CONCEPT_NORMALIZE[stem] ?? stem);
      }
      continue;
    }
    const norm = CONCEPT_NORMALIZE[low] ?? low;
    if (!STOPWORDS.has(norm) && norm.length >= 2) {
      concepts.add(norm);
      if (low.includes("-")) {
        for (const sub of low.split("-")) {
          const subNorm = CONCEPT_NORMALIZE[sub] ?? sub;
          if (subNorm.length >= 2 && !STOPWORDS.has(subNorm)) {
            concepts.add(subNorm);
          }
        }
      }
    }
  }
  return concepts;
}

export function discoverSkills(
  searchDirs: string[] | null | undefined,
  registeredAssets: Array<Record<string, any>>,
): Record<string, any> {
  const dirsToScan = searchDirs && searchDirs.length > 0 ? [...searchDirs] : [...DEFAULT_DISCOVER_DIRS];
  const regByName = new Map<string, Record<string, any>>();
  const regByResolved = new Map<string, Record<string, any>>();
  for (const asset of registeredAssets) {
    const aname = String(asset.name ?? "").trim();
    const src = String(asset.source_path ?? "").trim();
    if (aname) regByName.set(aname, asset);
    if (src) regByResolved.set(resolvePathStr(src), asset);
  }

  const seenResolved = new Set<string>();
  const seenByName = new Map<string, Record<string, any>>();
  const scannedDirs: string[] = [];
  const skills: Array<Record<string, any>> = [];
  const duplicateCopies: Array<Record<string, any>> = [];
  const matchedRegNames = new Set<string>();
  const homeDir = os.homedir();

  for (const rawDir of dirsToScan) {
    const root = expandHome(rawDir);
    if (!isDir(root)) continue;
    let entries: fs.Dirent[];
    try {
      entries = fs.readdirSync(root, { withFileTypes: true }).sort((a, b) => a.name.toLowerCase().localeCompare(b.name.toLowerCase()));
    } catch {
      continue;
    }
    scannedDirs.push(root);
    for (const entry of entries) {
      if (entry.name.startsWith(".") || entry.name.startsWith("_")) continue;
      const entryPath = path.join(root, entry.name);
      let itemKind = "skill";
      let skillMd = path.join(entryPath, "SKILL.md");
      if (isFile(skillMd)) {
        // skill directory
      } else if (
        path.basename(root) === "rules" &&
        isFile(entryPath) &&
        [".mdc", ".md"].includes(path.extname(entry.name).toLowerCase())
      ) {
        skillMd = entryPath;
        itemKind = "rule";
      } else {
        continue;
      }

      const resolved = resolvePathStr(skillMd);
      if (seenResolved.has(resolved)) continue;
      seenResolved.add(resolved);

      let text: string;
      try {
        text = fs.readFileSync(skillMd, "utf-8");
      } catch {
        continue;
      }

      const [fm, body] = parseSkillFrontmatter(text);
      const fallbackName = itemKind === "rule" ? path.parse(entry.name).name : entry.name;
      const rawName = fm.name || fallbackName;
      const slug = slugify(rawName);
      let description = fm.description || "";
      if (!description) {
        for (const ln of body.split(/\r?\n/)) {
          const s = ln.trim();
          if (s && !s.startsWith("#")) {
            description = s.slice(0, 200);
            break;
          }
        }
      }

      const regMatch = regByResolved.get(resolved) ?? regByName.get(slug) ?? regByName.get(entry.name);
      const status = regMatch ? "registered" : "unregistered";
      const displayName = regMatch ? String(regMatch.name) : slug;
      if (regMatch) matchedRegNames.add(displayName);

      let portableSrc = skillMd;
      if (skillMd.startsWith(homeDir + path.sep)) {
        portableSrc = `~/${path.relative(homeDir, skillMd).split(path.sep).join("/")}`;
      }

      const contentSha = crypto.createHash("sha256").update(text, "utf-8").digest("hex").slice(0, 12);
      if (seenByName.has(displayName)) {
        const primary = seenByName.get(displayName)!;
        duplicateCopies.push({
          name: displayName,
          primary_path: primary.source_path,
          duplicate_path: portableSrc,
          content_differs: primary.content_sha !== contentSha,
          primary_tokens: primary.body_tokens,
          duplicate_tokens: estimateTokens(text),
        });
        continue;
      }

      const linesCount = text.split(/\r?\n/).length;
      const bodyTokens = estimateTokens(text);
      const descTokens = estimateTokens(`${displayName}: ${description}`);
      const [fileCount, bundleBytes] = dirBundleStats(skillMd);

      const rec = {
        name: displayName,
        slug,
        kind: itemKind,
        description,
        source_path: portableSrc,
        resolved_path: resolved,
        content_sha: contentSha,
        status,
        lines: linesCount,
        bytes: Buffer.byteLength(text, "utf-8"),
        body_tokens: bodyTokens,
        desc_tokens: descTokens,
        desc_chars: description.length,
        has_negative_boundary: NEGATIVE_BOUNDARY_RE.test(description),
        bundle_files: fileCount,
        bundle_bytes: bundleBytes,
      };
      seenByName.set(displayName, rec);
      skills.push(rec);
    }
  }

  const missingSources: Array<Record<string, any>> = [];
  const unreadableSources: Array<Record<string, any>> = [];
  for (const asset of registeredAssets) {
    const aname = String(asset.name ?? "").trim();
    if (!aname || matchedRegNames.has(aname)) continue;
    const src = String(asset.source_path ?? "").trim();
    const resolved = src ? resolvePathStr(src) : "";
    let exists = false;
    let unreadable = false;
    let text = "";
    let description = String(asset.description ?? "").trim();

    if (resolved) {
      try {
        exists = fs.statSync(resolved).isFile();
        if (exists) {
          text = fs.readFileSync(resolved, "utf-8");
          const [fm] = parseSkillFrontmatter(text);
          if (fm.description) description = fm.description;
        }
      } catch (err: any) {
        if (err?.code === "EACCES" || err?.code === "EPERM") {
          unreadable = true;
          exists = false;
        } else {
          exists = false;
        }
      }
    }

    const status = exists ? "registered" : unreadable ? "unreadable_source" : "missing_source";
    const [fileCount, bundleBytes] = exists && resolved ? dirBundleStats(resolved) : [0, 0];
    const rec = {
      name: aname,
      slug: slugify(aname),
      kind: String(asset.kind ?? "skill"),
      description,
      source_path: src,
      resolved_path: resolved,
      status,
      lines: text ? text.split(/\r?\n/).length : 0,
      bytes: text ? Buffer.byteLength(text, "utf-8") : 0,
      body_tokens: text ? estimateTokens(text) : 0,
      desc_tokens: estimateTokens(`${aname}: ${description}`),
      desc_chars: description.length,
      has_negative_boundary: NEGATIVE_BOUNDARY_RE.test(description),
      bundle_files: fileCount,
      bundle_bytes: bundleBytes,
    };
    skills.push(rec);
    if (status === "missing_source") missingSources.push(rec);
    else if (status === "unreadable_source") unreadableSources.push(rec);
  }

  skills.sort((a, b) => String(a.name).toLowerCase().localeCompare(String(b.name).toLowerCase()));
  const unregistered = skills.filter((s) => s.status === "unregistered");

  return {
    scanned_dirs: scannedDirs,
    skills,
    unregistered,
    missing_sources: missingSources,
    unreadable_sources: unreadableSources,
    duplicate_copies: duplicateCopies,
  };
}

export function analyzePortfolio(
  searchDirs: string[] | null | undefined,
  registeredAssets: Array<Record<string, any>>,
): Record<string, any> {
  const disc = discoverSkills(searchDirs, registeredAssets);
  const skills: Array<Record<string, any>> = disc.skills;

  const termMap = new Map<string, Set<string>>();
  const skillByName = new Map<string, Record<string, any>>();
  for (const s of skills) {
    skillByName.set(s.name, s);
    if (s.status !== "missing_source") {
      termMap.set(s.name, extractTerms(s.name, s.description));
    }
  }
  const activeNames = [...termMap.keys()].sort();
  const collisions: Array<Record<string, any>> = [];

  for (let i = 0; i < activeNames.length; i++) {
    for (let j = i + 1; j < activeNames.length; j++) {
      const a = activeNames[i];
      const b = activeNames[j];
      const ta = termMap.get(a)!;
      const tb = termMap.get(b)!;
      if (ta.size === 0 || tb.size === 0) continue;
      const shared = [...ta].filter((t) => tb.has(t)).sort();
      if (shared.length < 2) continue;
      const unionLen = new Set([...ta, ...tb]).size;
      const minLen = Math.min(ta.size, tb.size);
      const jaccard = unionLen ? shared.length / unionLen : 0;
      const overlap = minLen ? shared.length / minLen : 0;
      const score = Math.round((overlap * 0.55 + jaccard * 0.45) * 1000) / 1000;
      if (score < COLLISION_MEDIUM_THRESHOLD) continue;

      const severity = score >= COLLISION_HIGH_THRESHOLD ? "high" : "medium";
      const sa = skillByName.get(a)!;
      const sb = skillByName.get(b)!;
      const bothLack = !sa.has_negative_boundary && !sb.has_negative_boundary;
      const rec =
        severity === "high"
          ? "Strong role overlap. Merge them or add explicit non-trigger boundaries to both descriptions."
          : bothLack
            ? "Neither skill defines a non-trigger boundary. Add priority or exclusion rules to descriptions."
            : "Some keywords overlap. Verify description boundaries to prevent misrouting.";
      collisions.push({
        skill_a: a,
        skill_b: b,
        score,
        severity,
        shared_terms: shared.slice(0, 8),
        both_lack_boundary: bothLack,
        recommendation: rec,
      });
    }
  }
  collisions.sort((a, b) => b.score - a.score || a.skill_a.localeCompare(b.skill_a) || a.skill_b.localeCompare(b.skill_b));

  const bloated: Array<Record<string, any>> = [];
  for (const s of skills) {
    if (s.status === "missing_source") continue;
    const reasons: string[] = [];
    if (s.lines >= BLOAT_BODY_LINES) reasons.push(`body ${s.lines} lines`);
    if (s.body_tokens >= BLOAT_BODY_TOKENS) reasons.push(`body ~${s.body_tokens.toLocaleString()} tok`);
    if (s.desc_chars >= BLOAT_DESC_CHARS) {
      reasons.push(`desc ${s.desc_chars} chars (always-on ~${s.desc_tokens} tok)`);
    }
    if (reasons.length > 0) {
      bloated.push({
        name: s.name,
        status: s.status,
        lines: s.lines,
        body_tokens: s.body_tokens,
        desc_chars: s.desc_chars,
        desc_tokens: s.desc_tokens,
        reasons,
      });
    }
  }
  bloated.sort((a, b) => b.body_tokens - a.body_tokens || b.desc_tokens - a.desc_tokens || a.name.localeCompare(b.name));

  const activeSkills = skills.filter((s) => s.status === "registered" || s.status === "unregistered");
  const duplicateCopies: Array<Record<string, any>> = disc.duplicate_copies;
  const summary = {
    total_skills: skills.length,
    active_skills: activeSkills.length,
    registered_count: skills.filter((s) => s.status === "registered").length,
    unregistered_count: disc.unregistered.length,
    missing_source_count: disc.missing_sources.length,
    unreadable_source_count: disc.unreadable_sources.length,
    duplicate_copy_count: duplicateCopies.length,
    total_desc_tokens: activeSkills.reduce((acc, s) => acc + Number(s.desc_tokens || 0), 0),
    total_body_tokens: activeSkills.reduce((acc, s) => acc + Number(s.body_tokens || 0), 0),
    collision_count: collisions.length,
    high_collision_count: collisions.filter((c) => c.severity === "high").length,
    bloated_count: bloated.length,
  };

  return {
    scanned_dirs: disc.scanned_dirs,
    skills,
    unregistered: disc.unregistered,
    missing_sources: disc.missing_sources,
    unreadable_sources: disc.unreadable_sources,
    duplicate_copies: duplicateCopies,
    collisions,
    bloated,
    summary,
  };
}

interface LogFileInfo {
  path: string;
  mtimeMs: number;
  size: number;
}

function iterRecentLogFiles(
  root: string,
  mode: "antigravity" | "rglob_jsonl",
  cutoffMs: number,
): [LogFileInfo[], string] {
  try {
    const st = fs.statSync(root);
    if (!st.isDirectory()) return [[], "missing"];
  } catch (err: any) {
    if (err?.code === "EACCES" || err?.code === "EPERM") return [[], "permission_denied"];
    if (err?.code === "ENOENT") return [[], "missing"];
    return [[], "unreadable"];
  }

  const files: LogFileInfo[] = [];
  if (mode === "antigravity") {
    let entries: fs.Dirent[];
    try {
      entries = fs.readdirSync(root, { withFileTypes: true });
    } catch (err: any) {
      return [[], err?.code === "EACCES" || err?.code === "EPERM" ? "permission_denied" : "unreadable"];
    }
    for (const entry of entries) {
      if (!entry.isDirectory()) continue;
      const transcript = path.join(root, entry.name, ".system_generated", "logs", "transcript.jsonl");
      try {
        const st = fs.statSync(transcript);
        if (st.isFile() && st.mtimeMs >= cutoffMs) files.push({ path: transcript, mtimeMs: st.mtimeMs, size: st.size });
      } catch {
        // ignore
      }
    }
    return [files, "ok"];
  }

  const walk = (dir: string) => {
    let entries: fs.Dirent[];
    try {
      entries = fs.readdirSync(dir, { withFileTypes: true });
    } catch {
      return;
    }
    for (const entry of entries) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) {
        walk(full);
      } else if (entry.isFile() && entry.name.endsWith(".jsonl")) {
        try {
          const st = fs.statSync(full);
          if (st.mtimeMs >= cutoffMs) files.push({ path: full, mtimeMs: st.mtimeMs, size: st.size });
        } catch {
          // ignore
        }
      }
    }
  };
  walk(root);
  return [files, "ok"];
}

function scanLineForSkills(line: string, seenInSession: Set<string>): void {
  if (line.includes("/skills/")) {
    const matches = new Set<string>();
    for (const m of line.matchAll(SKILL_PATH_USAGE_RE)) matches.add(m[1]);
    if (matches.size > 0 && matches.size <= MAX_SKILLS_PER_LINE) {
      for (const x of matches) seenInSession.add(x);
    }
  }
  if (line.includes('"skill"')) {
    const matches = new Set<string>();
    for (const m of line.matchAll(SKILL_TOOL_USAGE_RE)) matches.add(m[1]);
    if (matches.size > 0 && matches.size <= MAX_SKILLS_PER_LINE) {
      for (const x of matches) seenInSession.add(x);
    }
  }
}

const STREAM_SCAN_THRESHOLD_BYTES = 4 * 1024 * 1024; // 4 MB

function scanLogFileForSkills(fpath: string, size: number): string[] {
  const seenInSession = new Set<string>();
  if (size <= STREAM_SCAN_THRESHOLD_BYTES) {
    const content = fs.readFileSync(fpath, "utf-8");
    for (const line of content.split(/\r?\n/)) {
      scanLineForSkills(line, seenInSession);
    }
    return [...seenInSession];
  }

  // Chunked synchronous scan for large JSONL transcripts to avoid memory spikes
  const fd = fs.openSync(fpath, "r");
  const buf = Buffer.allocUnsafe(256 * 1024);
  let leftover = "";
  try {
    let bytesRead = 0;
    while ((bytesRead = fs.readSync(fd, buf, 0, buf.length, null)) > 0) {
      const chunk = leftover + buf.toString("utf-8", 0, bytesRead);
      let start = 0;
      let nl = chunk.indexOf("\n", start);
      while (nl !== -1) {
        scanLineForSkills(chunk.slice(start, nl), seenInSession);
        start = nl + 1;
        nl = chunk.indexOf("\n", start);
      }
      leftover = chunk.slice(start);
    }
    if (leftover) scanLineForSkills(leftover, seenInSession);
  } finally {
    fs.closeSync(fd);
  }
  return [...seenInSession];
}

interface UsageIndexEntry {
  size: number;
  mtimeMs: number;
  skills: string[];
}

function loadUsageIndex(indexPath: string): Record<string, UsageIndexEntry> {
  try {
    if (!isFile(indexPath)) return {};
    const parsed = JSON.parse(fs.readFileSync(indexPath, "utf-8"));
    if (parsed && parsed.v === 1 && parsed.files && typeof parsed.files === "object") {
      return parsed.files as Record<string, UsageIndexEntry>;
    }
  } catch {
    // ignore corrupt index
  }
  return {};
}

export function scanSkillUsage(
  skillNames: string[] | null = null,
  options: { days?: number; sources?: ReadonlyArray<[string, string, "antigravity" | "rglob_jsonl"]> } = {},
): Record<string, any> {
  const windowDays = Math.max(1, Math.trunc(options.days ?? DEFAULT_USAGE_DAYS));
  const sources = options.sources ?? DEFAULT_USAGE_SOURCES;
  const cutoffMs = Date.now() - windowDays * 86400 * 1000;
  const counts: Record<string, number> = {};
  const lastUsedTs: Record<string, number> = {};
  const sourceRows: Array<Record<string, any>> = [];
  let totalSessions = 0;

  const indexPath = path.join(paths.homeDir, "cache", "usage-index.json");
  const cachedIndex = loadUsageIndex(indexPath);
  const nextIndex: Record<string, UsageIndexEntry> = {};
  let indexDirty = false;

  for (const [label, rawRoot, mode] of sources) {
    const root = expandHome(rawRoot);
    const [files, status] = iterRecentLogFiles(root, mode, cutoffMs);
    sourceRows.push({ name: label, status, sessions: files.length });
    if (status !== "ok") continue;
    totalSessions += files.length;

    for (const info of files) {
      let skills: string[];
      const prev = cachedIndex[info.path];
      if (prev && prev.size === info.size && prev.mtimeMs === info.mtimeMs && Array.isArray(prev.skills)) {
        skills = prev.skills;
      } else {
        try {
          skills = scanLogFileForSkills(info.path, info.size);
        } catch {
          continue;
        }
        indexDirty = true;
      }
      nextIndex[info.path] = { size: info.size, mtimeMs: info.mtimeMs, skills };
      for (const sname of skills) {
        counts[sname] = (counts[sname] ?? 0) + 1;
        if (info.mtimeMs > (lastUsedTs[sname] ?? 0)) lastUsedTs[sname] = info.mtimeMs;
      }
    }
  }

  if (indexDirty || Object.keys(cachedIndex).length !== Object.keys(nextIndex).length) {
    try {
      writeJsonAtomically(indexPath, { v: 1, files: nextIndex });
    } catch {
      // ignore cache write errors in read-only environments
    }
  }

  const lastUsed: Record<string, string> = {};
  for (const [sname, ts] of Object.entries(lastUsedTs)) {
    lastUsed[sname] = new Date(ts).toISOString().slice(0, 10);
  }
  const unusedSkills =
    skillNames && totalSessions > 0
      ? [...new Set(skillNames)].filter((s) => (counts[s] ?? 0) === 0).sort()
      : [];
  const partial = sourceRows.some((r) => r.status === "permission_denied" || r.status === "unreadable");

  return {
    days: windowDays,
    counts,
    last_used: lastUsed,
    sources: sourceRows,
    total_sessions: totalSessions,
    unused_skills: unusedSkills,
    partial,
  };
}
