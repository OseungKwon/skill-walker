/**
 * Content-addressed cache for skill-walker generation and judge results.
 */
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { isFile, textSha256 } from "./workspace.js";

export function bundleDigest(files: Record<string, Buffer> | null | undefined): string {
  if (!files || Object.keys(files).length === 0) return "none";
  const h = crypto.createHash("sha256");
  for (const rel of Object.keys(files).sort()) {
    h.update(rel, "utf-8");
    h.update(Buffer.from([0]));
    h.update(crypto.createHash("sha256").update(files[rel]).digest());
    h.update(Buffer.from([0]));
  }
  return h.digest("hex");
}

export function artifactsDigest(artifacts: Record<string, any> | null | undefined): string {
  if (!artifacts || Object.keys(artifacts).length === 0) return "none";
  const h = crypto.createHash("sha256");
  for (const name of Object.keys(artifacts).sort()) {
    const rec = artifacts[name];
    h.update(name, "utf-8");
    h.update(Buffer.from([0]));
    h.update(String(rec?.sha256 ?? ""), "utf-8");
    h.update(Buffer.from([0]));
  }
  return h.digest("hex");
}

function stableStringify(obj: Record<string, unknown>): string {
  const sorted: Record<string, unknown> = {};
  for (const key of Object.keys(obj).sort()) {
    sorted[key] = obj[key];
  }
  return JSON.stringify(sorted);
}

export function makeGenKey(params: {
  cliName: string;
  model: string;
  effort: string;
  prompt: string;
  bundleFilesMap?: Record<string, Buffer> | null;
  caseId: string;
  caseInput: string;
}): string {
  return textSha256(
    stableStringify({
      v: 1,
      cli: params.cliName,
      model: params.model,
      effort: params.effort,
      prompt_sha256: textSha256(params.prompt),
      bundle_sha256: bundleDigest(params.bundleFilesMap),
      case_id: params.caseId,
      case_input_sha256: textSha256(params.caseInput),
    }),
  );
}

export function makeJudgeKey(params: {
  judgeCli: string;
  judgeModel: string;
  judgeEffort: string;
  output: string;
  expected: string;
  rubric: string;
  artifacts?: Record<string, any> | null;
}): string {
  return textSha256(
    stableStringify({
      v: 1,
      judge_cli: params.judgeCli,
      judge_model: params.judgeModel,
      judge_effort: params.judgeEffort,
      output_sha256: textSha256(params.output),
      expected_sha256: textSha256(params.expected),
      rubric_sha256: textSha256(params.rubric),
      artifacts_sha256: artifactsDigest(params.artifacts),
    }),
  );
}

export function artifactsValid(artifacts: Record<string, any> | null | undefined): boolean {
  if (!artifacts) return true;
  for (const rec of Object.values(artifacts)) {
    if (!rec || typeof rec !== "object") return false;
    const pathStr = rec.path;
    const expectedSha = rec.sha256;
    if (!pathStr || !expectedSha) return false;
    if (!isFile(pathStr)) return false;
    const actual = crypto.createHash("sha256").update(fs.readFileSync(pathStr)).digest("hex");
    if (actual !== expectedSha) return false;
  }
  return true;
}

export function loadCacheEntry(
  cacheDir: string,
  namespace: string,
  key: string,
  ttlDays = 14,
): Record<string, any> | null {
  const filePath = path.join(cacheDir, namespace, `${key}.json`);
  if (!isFile(filePath)) return null;
  if (ttlDays > 0) {
    const ageSec = (Date.now() - fs.statSync(filePath).mtimeMs) / 1000;
    if (ageSec > ttlDays * 86400) return null;
  }
  try {
    const data = JSON.parse(fs.readFileSync(filePath, "utf-8"));
    return data && typeof data === "object" && !Array.isArray(data) ? data : null;
  } catch {
    return null;
  }
}

export function saveCacheEntry(
  cacheDir: string,
  namespace: string,
  key: string,
  value: Record<string, any>,
): void {
  const target = path.join(cacheDir, namespace, `${key}.json`);
  fs.mkdirSync(path.dirname(target), { recursive: true });
  const tmp = `${target}.${process.hrtime.bigint()}.tmp`;
  fs.writeFileSync(tmp, JSON.stringify(value), "utf-8");
  fs.renameSync(tmp, target);
}
