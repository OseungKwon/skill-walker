/**
 * Required behavior contracts and fail-closed promotion gates.
 */
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import {
  type CaseRegression,
  type CoverageResult,
  type PreservationResult,
  evaluateReplacementVerdict,
} from "./inventory.js";
import { MANIFEST, bundleHashes } from "./packages.js";
import { isDir, isFile, isRelativeTo } from "./workspace.js";

export class ContractError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "ContractError";
  }
}

export function sha256File(filePath: string): string {
  return crypto.createHash("sha256").update(fs.readFileSync(filePath)).digest("hex");
}

function localFile(root: string, value: string): string {
  if (typeof value !== "string" || !value || path.isAbsolute(value)) {
    throw new ContractError("Expected a relative contract/evidence path");
  }
  const resolvedRoot = fs.existsSync(root) ? fs.realpathSync(root) : path.resolve(root);
  const full = path.resolve(resolvedRoot, value);
  const resolved = fs.existsSync(full) ? fs.realpathSync(full) : full;
  const parts = path.relative(resolvedRoot, resolved).split(path.sep);
  if (
    !isRelativeTo(resolved, resolvedRoot) ||
    parts.includes("evals") ||
    path.basename(resolved) === "holdout.yaml"
  ) {
    throw new ContractError(`Forbidden contract/evidence path: ${value}`);
  }
  if (!isFile(resolved)) {
    throw new ContractError(`Missing contract/evidence file: ${value}`);
  }
  return resolved;
}

export function loadContract(assetDir: string): [Record<string, any>, string] {
  const reqPath = path.join(assetDir, "requirements.json");
  try {
    const rawText = fs.readFileSync(reqPath, "utf-8");
    const contract = JSON.parse(rawText);
    if (!contract || typeof contract !== "object" || contract.schema_version !== 1) {
      throw new ContractError("Unsupported contract schema");
    }
    if (
      contract.approved !== true ||
      typeof contract.approved_by !== "string" ||
      !contract.approved_by.trim()
    ) {
      throw new ContractError("Contract needs human confirmation: approved=true and approved_by");
    }
    const requirements = contract.requirements;
    if (!Array.isArray(requirements) || requirements.length === 0) {
      throw new ContractError("Contract must contain required behaviors");
    }
    const ids = new Set<string>();
    for (const req of requirements) {
      if (!req || typeof req !== "object" || !/^[a-z0-9][a-z0-9_-]*$/.test(String(req.id ?? ""))) {
        throw new ContractError("Invalid requirement id");
      }
      if (ids.has(req.id) || typeof req.must !== "string" || !req.must.trim()) {
        throw new ContractError("Duplicate id or empty requirement");
      }
      ids.add(req.id);
      const patterns = req.declaration_patterns ?? [];
      if (!Array.isArray(patterns) || !patterns.every((p) => typeof p === "string" && p.length > 0)) {
        throw new ContractError("declaration_patterns must be a list of regular expressions");
      }
      for (const pattern of patterns) {
        new RegExp(pattern);
      }
    }
    const references = contract.references ?? [];
    if (!Array.isArray(references)) {
      throw new ContractError("references must be a list");
    }
    const chunks = [rawText];
    const refDir = path.resolve(assetDir, "references");
    for (const ref of references) {
      const file = localFile(assetDir, ref);
      const firstPart = String(ref).split(/[\\/]/)[0];
      if (path.extname(file) !== ".md" || !isRelativeTo(file, refDir) || firstPart !== "references") {
        throw new ContractError("Generation references must be standalone Markdown specifications under references/");
      }
      chunks.push(`## Reference: ${ref}\n${fs.readFileSync(file, "utf-8")}`);
    }
    return [contract, chunks.join("\n\n")];
  } catch (err: any) {
    if (err instanceof ContractError) throw err;
    throw new ContractError(`Invalid or missing requirements.json: ${err?.message ?? err}`);
  }
}

export function snapshot(assetDir: string, candidate: string, champion: string): Record<string, any> {
  const [contract] = loadContract(assetDir);
  const devPath = path.join(assetDir, "evals", "dev.yaml");
  const refSha: Record<string, string> = {};
  for (const ref of contract.references ?? []) {
    refSha[ref] = sha256File(localFile(assetDir, ref));
  }
  return {
    candidate_sha256: sha256File(candidate),
    candidate_bundle_sha256: bundleHashes(candidate),
    champion_bundle_sha256: bundleHashes(champion),
    champion_sha256: sha256File(champion),
    meta_sha256: sha256File(path.join(assetDir, "meta.yaml")),
    dev_sha256: isFile(devPath) ? sha256File(devPath) : "",
    contract_sha256: sha256File(path.join(assetDir, "requirements.json")),
    reference_sha256: refSha,
  };
}

function deepEqual(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (typeof a !== typeof b || a === null || b === null) return false;
  if (Array.isArray(a) || Array.isArray(b)) {
    if (!Array.isArray(a) || !Array.isArray(b) || a.length !== b.length) return false;
    return a.every((v, i) => deepEqual(v, b[i]));
  }
  if (typeof a === "object" && typeof b === "object") {
    const ka = Object.keys(a as Record<string, unknown>);
    const kb = Object.keys(b as Record<string, unknown>);
    if (ka.length !== kb.length) return false;
    return ka.every((k) => Object.prototype.hasOwnProperty.call(b, k) && deepEqual((a as any)[k], (b as any)[k]));
  }
  return false;
}

export function checkContract(assetDir: string, candidate: string, champion: string): Record<string, any> {
  const result: Record<string, any> = {
    status: "UNVERIFIED",
    requirements: [],
    snapshot: {},
    review_sha256: "",
    reasons: [],
  };
  try {
    const [contract] = loadContract(assetDir);
    result.snapshot = snapshot(assetDir, candidate, champion);
    const text = fs.readFileSync(candidate, "utf-8");
    let review: Record<string, any> | null = null;
    const candKey = isFile(path.join(path.dirname(candidate), MANIFEST))
      ? path.basename(path.dirname(candidate))
      : path.parse(candidate).name;
    const reviewPath = path.join(assetDir, "verification", `${candKey}.json`);
    try {
      const raw = JSON.parse(fs.readFileSync(reviewPath, "utf-8"));
      if (!raw || typeof raw !== "object" || !deepEqual(raw.snapshot, result.snapshot)) {
        throw new ContractError("Verification record is stale or has no matching input snapshot");
      }
      if (raw.schema_version !== 1 || typeof raw.reviewed_by !== "string" || !raw.reviewed_by.trim()) {
        throw new ContractError("Verification record needs reviewer provenance");
      }
      const entries = raw.requirements;
      const expected = new Set<string>(contract.requirements.map((r: any) => r.id));
      const actualKeys = entries && typeof entries === "object" ? new Set<string>(Object.keys(entries)) : new Set<string>();
      if (
        !entries ||
        typeof entries !== "object" ||
        actualKeys.size !== expected.size ||
        ![...expected].every((id) => actualKeys.has(id))
      ) {
        throw new ContractError("Verification record must cover every requirement exactly");
      }
      review = raw;
      result.review_sha256 = sha256File(reviewPath);
    } catch (err: any) {
      result.reasons.push(err?.message ?? String(err));
    }

    for (const req of contract.requirements) {
      const row: Record<string, any> = {
        id: req.id,
        must: req.must,
        status: "UNVERIFIED",
        reason: "Actual behavior / artifacts have not been verified",
      };
      const missing = (req.declaration_patterns ?? []).filter(
        (p: string) => !new RegExp(p, "im").test(text),
      );
      if (missing.length > 0) {
        row.status = "FAIL";
        row.reason = "Required declaration missing (coverage check, not a semantic proof)";
        row.missing_patterns = missing;
      } else if (review) {
        const entry = review.requirements[req.id];
        try {
          if (!entry || typeof entry !== "object" || !["PASS", "FAIL", "UNVERIFIED"].includes(entry.status)) {
            throw new ContractError("Invalid verification result");
          }
          if (typeof entry.reason !== "string" || !entry.reason.trim()) {
            throw new ContractError("Verification needs a reason");
          }
          const evidence = entry.evidence;
          if (!evidence || typeof evidence !== "object" || Object.keys(evidence).length === 0) {
            throw new ContractError("Verification needs hashed evidence files");
          }
          for (const [file, digest] of Object.entries(evidence)) {
            if (typeof digest !== "string" || sha256File(localFile(assetDir, file)) !== digest) {
              throw new ContractError(`Evidence changed: ${file}`);
            }
          }
          row.status = entry.status;
          row.reason = entry.reason;
          row.evidence = evidence;
        } catch (err: any) {
          row.reason = err?.message ?? String(err);
        }
      }
      result.requirements.push(row);
    }

    const statuses = new Set<string>(result.requirements.map((r: any) => r.status));
    result.status = statuses.has("FAIL") ? "FAIL" : statuses.has("UNVERIFIED") ? "UNVERIFIED" : "PASS";
  } catch (err: any) {
    result.reasons.push(err?.message ?? String(err));
  }
  return result;
}

export interface ReplacementGateContext {
  preservation?: PreservationResult | null;
  coverage?: CoverageResult | null;
  regressions?: CaseRegression[];
}

export function promotionGate(
  contractCheck: Record<string, any>,
  summary: Record<string, any> | null,
  champion: Record<string, any> | null,
  split: string,
  replacement?: ReplacementGateContext,
): Record<string, any> {
  const regressions = replacement?.regressions ?? [];
  const preservation = replacement?.preservation ?? null;
  const coverage = replacement?.coverage ?? null;
  const gate: Record<string, any> = {
    ...contractCheck,
    eligible: false,
    reasons: [...(contractCheck.reasons ?? [])],
    preservation,
    coverage,
    regressions,
  };
  if (contractCheck.status !== "PASS") {
    gate.reasons.push(`Contract ${contractCheck.status}: all required behaviors need verified PASS evidence`);
  }
  if (preservation && !preservation.ok) {
    const sample = preservation.unjustified_drops
      .slice(0, 5)
      .map((i) => (i.reason.startsWith("Missing SKILL.md pointer") ? `${i.id} (missing pointer)` : i.id))
      .join(", ");
    gate.reasons.push(
      `Preservation failed: ${preservation.dropped} unjustified drop(s) (${sample}${preservation.dropped > 5 ? ", ..." : ""})`,
    );
  }
  if (coverage && !coverage.ok) {
    const sample = coverage.uncovered_ids.slice(0, 5).join(", ");
    gate.reasons.push(
      `Coverage incomplete: ${coverage.uncovered} uncovered capability(ies) (${sample}${coverage.uncovered > 5 ? ", ..." : ""})`,
    );
  }
  if (regressions.length > 0) {
    const sample = regressions.map((r) => r.case_id).slice(0, 5).join(", ");
    gate.reasons.push(`Regression on case ${sample}`);
  }
  if (!summary || summary.budget_verified !== true) {
    gate.reasons.push("Measured token/tool/model-call budgets must be verified");
  }
  if (champion && champion.budget_verified !== true) {
    gate.reasons.push("Champion budget accounting must also be verified");
  }
  if (summary && champion && !deepEqual(summary.budget_limits, champion.budget_limits)) {
    gate.reasons.push("Champion and candidate budget limits differ");
  }
  if (split !== "holdout") {
    gate.reasons.push("Fresh holdout Arena is required for promotion");
  }
  if (!summary || (summary.total ?? 0) <= 0 || summary.passed !== summary.total || (summary.errors ?? 0) > 0) {
    gate.reasons.push("Every Arena case must pass with no execution errors");
  }
  let improvementOk = false;
  if (!champion || !summary) {
    gate.reasons.push("Missing Champion/candidate scorecard");
  } else {
    const qualityGain =
      Number(summary.passed ?? 0) > Number(champion.passed ?? 0) ||
      Number(summary.avg_score ?? 0) >= Number(champion.avg_score ?? 0) + 2 ||
      Number(summary.avg_score ?? 0) > Number(champion.avg_score ?? 0);
    const dietGain = replacement
      ? Number(summary.passed ?? 0) >= Number(champion.passed ?? 0) &&
        Number(champion.prompt_chars ?? 0) > 0 &&
        Number(summary.prompt_chars ?? 0) <= Number(champion.prompt_chars ?? 0) * 0.7 &&
        !(Number(champion.avg_latency ?? 0) > 0 && Number(summary.avg_latency ?? 0) > Number(champion.avg_latency ?? 0) * 1.05)
      : Number(summary.avg_score ?? 0) >= Number(champion.avg_score ?? 0) - 2 &&
        Number(champion.prompt_chars ?? 0) > 0 &&
        Number(summary.prompt_chars ?? 0) < Number(champion.prompt_chars ?? 0) * 0.7;
    improvementOk = qualityGain || dietGain;
    if (!improvementOk) {
      gate.reasons.push("No qualifying quality/compression improvement");
    }
    if (champion.avg_latency > 0 && summary.avg_latency > champion.avg_latency * 1.35) {
      gate.reasons.push("Latency regression exceeds 35%");
    }
  }
  gate.verdict = evaluateReplacementVerdict({
    preservation,
    coverage,
    regressions,
    improvementOk,
    contractOk: contractCheck.status === "PASS",
  });
  gate.eligible = gate.reasons.length === 0;
  const failedCases = Boolean(summary && (summary.passed !== summary.total || (summary.errors ?? 0) > 0));
  gate.status = gate.eligible
    ? "PASS"
    : contractCheck.status === "FAIL" || failedCases || (preservation && !preservation.ok) || regressions.length > 0
      ? "FAIL"
      : "UNVERIFIED";
  return gate;
}

export function gatesMarkdown(gates: Record<string, Record<string, any>>): string {
  const lines = [
    "## Required behavior / promotion gates",
    "",
    "| Candidate | Gate | Eligible | Reason |",
    "| --- | --- | --- | --- |",
  ];
  for (const [cid, gate] of Object.entries(gates)) {
    const reason = (gate.reasons ?? []).join("; ").replace(/\|/g, "\\|").replace(/\n/g, " ");
    lines.push(`| ${cid} | ${gate.status} | ${gate.eligible} | ${reason} |`);
    for (const row of gate.requirements ?? []) {
      const msg = String(row.reason ?? "").replace(/\|/g, "\\|").replace(/\n/g, " ");
      lines.push(`| ↳ ${row.id} | ${row.status} | — | ${msg} |`);
    }
  }
  return lines.join("\n") + "\n";
}

function slugifyReqId(raw: string, fallback: string): string {
  let slug = raw.toLowerCase().replace(/[^a-z0-9_-]+/g, "-").replace(/^[-_]+|[-_]+$/g, "");
  if (!slug || !/^[a-z0-9]/.test(slug)) slug = fallback;
  return slug.slice(0, 48);
}

export function draftContract(
  assetDir: string,
  meta: Record<string, any>,
  devCases: Array<Record<string, any>> = [],
): Record<string, any> {
  const refs: string[] = [];
  const refDir = path.join(assetDir, "references");
  if (isDir(refDir)) {
    const refRoot = fs.realpathSync(refDir);
    const walk = (dir: string) => {
      for (const entry of fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
        const full = path.join(dir, entry.name);
        if (entry.isDirectory()) {
          walk(full);
        } else if (entry.isFile() && entry.name.endsWith(".md")) {
          const resolved = fs.realpathSync(full);
          const rel = path.relative(assetDir, full).split(path.sep).join("/");
          if (isRelativeTo(resolved, refRoot) && !rel.split("/").includes("evals") && rel.startsWith("references/")) {
            refs.push(rel);
          }
        }
      }
    };
    walk(refDir);
  }

  const requirements: Array<Record<string, any>> = [];
  const seenIds = new Set<string>();
  const add = (reqId: string, must: string) => {
    const text = String(must).split(/\s+/).join(" ").trim();
    if (!text) return;
    const base = slugifyReqId(reqId, `req-${requirements.length + 1}`);
    let uid = base;
    let idx = 2;
    while (seenIds.has(uid)) {
      uid = `${base.slice(0, 44)}-${idx}`;
      idx++;
    }
    seenIds.add(uid);
    requirements.push({ id: uid, must: text, declaration_patterns: [] });
  };

  const northStar = String(meta.north_star ?? "").trim();
  if (northStar) add("core-north-star", `Preserve core goal: ${northStar}`);

  if (Array.isArray(meta.non_goals)) {
    meta.non_goals.forEach((ng: unknown, i: number) => {
      const ngText = String(ng ?? "").trim();
      if (ngText) add(`non-goal-${i + 1}`, `Respect boundary: ${ngText}`);
    });
  }

  devCases.forEach((c, i) => {
    if (requirements.length >= 8) return;
    const expected = String(c.expected ?? "").trim();
    const caseId = String(c.id ?? `dev-${i + 1}`).trim();
    if (expected) add(`behavior-${caseId}`, expected);
  });

  if (requirements.length === 0) {
    const desc = String(meta.description ?? "").trim() || `Fulfill observable behavior for ${path.basename(assetDir)}`;
    add("core-behavior", desc);
  }

  return {
    schema_version: 1,
    approved: false,
    approved_by: "",
    references: refs,
    requirements,
  };
}

export function stageEvidenceFiles(
  assetDir: string,
  candidateId: string,
  sources: string[],
): Record<string, string> {
  const assetRoot = fs.realpathSync(assetDir);
  const evidenceDir = path.join(assetDir, "evidence", candidateId);
  const staged: Record<string, string> = {};
  const usedNames = new Set<string>();

  for (const src of sources) {
    if (!isFile(src)) throw new ContractError(`Evidence file not found: ${src}`);
    const resolved = fs.realpathSync(src);
    if (resolved.split(path.sep).includes("evals") || path.basename(resolved) === "holdout.yaml") {
      throw new ContractError(`Forbidden evidence path: ${src}`);
    }
    if (isRelativeTo(resolved, assetRoot)) {
      const rel = path.relative(assetRoot, resolved).split(path.sep).join("/");
      if (rel.startsWith("evals/")) throw new ContractError(`Forbidden evidence path: ${rel}`);
      staged[rel] = sha256File(resolved);
    } else {
      fs.mkdirSync(evidenceDir, { recursive: true });
      let name = path.basename(resolved);
      if (usedNames.has(name)) {
        const parsed = path.parse(name);
        let idx = 2;
        while (usedNames.has(`${parsed.name}-${idx}${parsed.ext}`)) idx++;
        name = `${parsed.name}-${idx}${parsed.ext}`;
      }
      usedNames.add(name);
      const dst = path.join(evidenceDir, name);
      fs.copyFileSync(resolved, dst);
      const rel = path.relative(assetRoot, fs.realpathSync(dst)).split(path.sep).join("/");
      staged[rel] = sha256File(dst);
    }
  }
  return staged;
}

export function parseReviewerJson(
  raw: string,
  requirementIds: string[],
): Record<string, { status: string; reason: string }> {
  const text = raw.trim();
  if (text.startsWith("```")) {
    throw new ContractError("Reviewer output must be raw JSON without markdown fences");
  }
  let data: any;
  try {
    data = JSON.parse(text);
  } catch (err: any) {
    throw new ContractError(`Invalid reviewer JSON: ${err?.message ?? err}`);
  }
  if (!data || typeof data !== "object" || Array.isArray(data)) {
    throw new ContractError("Reviewer JSON must be an object");
  }
  const reqs = data.requirements ?? data;
  const expectedSet = new Set(requirementIds);
  const actualKeys = reqs && typeof reqs === "object" ? Object.keys(reqs) : [];
  if (!reqs || typeof reqs !== "object" || actualKeys.length !== expectedSet.size || !actualKeys.every((k) => expectedSet.has(k))) {
    throw new ContractError("Reviewer JSON must cover every requirement ID exactly");
  }
  const parsed: Record<string, { status: string; reason: string }> = {};
  for (const rid of requirementIds) {
    const entry = reqs[rid];
    if (!entry || typeof entry !== "object") {
      throw new ContractError(`Invalid reviewer entry for ${rid}`);
    }
    if (!["PASS", "FAIL", "UNVERIFIED"].includes(entry.status)) {
      throw new ContractError(`Invalid status for ${rid}: ${entry.status}`);
    }
    if (typeof entry.reason !== "string" || !entry.reason.trim()) {
      throw new ContractError(`Empty reason for ${rid}`);
    }
    parsed[rid] = { status: entry.status, reason: entry.reason.trim() };
  }
  return parsed;
}

export function buildVerificationRecord(
  assetDir: string,
  candidate: string,
  champion: string,
  reviewedBy: string,
  evidence: Record<string, string>,
  requirementResults?: Record<string, { status: string; reason: string }>,
): Record<string, any> {
  if (typeof reviewedBy !== "string" || !reviewedBy.trim()) {
    throw new ContractError("reviewed_by must be non-empty");
  }
  const [contract] = loadContract(assetDir);
  const snap = snapshot(assetDir, candidate, champion);
  const reqMap: Record<string, any> = {};
  for (const req of contract.requirements) {
    const rid = req.id;
    let status = "UNVERIFIED";
    let reason = "TODO: inspect candidate artifacts and replace with PASS/FAIL + concrete reason";
    if (requirementResults && rid in requirementResults) {
      status = requirementResults[rid].status ?? "UNVERIFIED";
      reason = String(requirementResults[rid].reason ?? "").trim();
    }
    if (!["PASS", "FAIL", "UNVERIFIED"].includes(status) || !reason) {
      throw new ContractError(`Invalid requirement result for ${rid}`);
    }
    reqMap[rid] = { status, reason, evidence: { ...evidence } };
  }
  return {
    schema_version: 1,
    reviewed_by: reviewedBy.trim(),
    snapshot: snap,
    requirements: reqMap,
  };
}
