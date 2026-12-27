/**
 * Host-agent native delegation adapter (zero terminal CLI, zero API key).
 * Writes isolated prompt jobs to ~/.skill-walker/jobs/<job-id>.json so an
 * active desktop agent (Codex App, Cursor, Antigravity, Claude Desktop) can
 * execute items via subagents/isolated turns and submit outputs back.
 */
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { isFile, loadJsonState, paths, writeJsonAtomically } from "../core/workspace.js";
import { estimateUsageFromChars } from "./cli-adapter.js";

export type HostJobKind = "arena" | "evolve" | "critic" | "radar" | "verify";

export interface HostJobItem {
  item_id: string;
  candidate: string;
  case_id: string;
  prompt: string;
  status: "pending" | "completed" | "error";
  output?: string;
  score?: number;
  pass?: boolean;
  reason?: string;
  elapsed_sec?: number;
  usage?: Record<string, any>;
  error?: string;
}

export interface HostJobManifest {
  schema_version: 1;
  kind: HostJobKind;
  job_id: string;
  asset: string;
  split: string;
  host_agent: string;
  created_at: string;
  status: "pending" | "completed";
  items: HostJobItem[];
}

export function createHostJob(params: {
  kind?: HostJobKind;
  asset: string;
  split: string;
  hostAgent: string;
  items: Array<{ item_id: string; candidate: string; case_id: string; prompt: string }>;
}): HostJobManifest {
  const kind = params.kind ?? "arena";
  const jobId = `${params.asset || kind}-${Date.now()}-${crypto.randomBytes(3).toString("hex")}`;
  const manifest: HostJobManifest = {
    schema_version: 1,
    kind,
    job_id: jobId,
    asset: params.asset,
    split: params.split,
    host_agent: params.hostAgent,
    created_at: new Date().toISOString(),
    status: "pending",
    items: params.items.map((item) => ({
      ...item,
      status: "pending",
    })),
  };
  const jobPath = path.join(paths.jobsDir, `${jobId}.json`);
  writeJsonAtomically(jobPath, manifest);
  return manifest;
}

export function loadHostJob(jobId: string): HostJobManifest | null {
  const jobPath = path.join(paths.jobsDir, `${jobId}.json`);
  if (!isFile(jobPath)) return null;
  const data = loadJsonState(jobPath);
  if (!data || data.schema_version !== 1 || !Array.isArray(data.items)) return null;
  return { kind: "arena", ...data } as HostJobManifest;
}

export interface HostJobSubmission {
  item_id: string;
  output?: string;
  elapsed_sec?: number;
  input_tokens?: number;
  output_tokens?: number;
  score?: number;
  pass?: boolean;
  reason?: string;
  error?: string;
}

function applySubmission(job: HostJobManifest, entry: HostJobSubmission): void {
  const item = job.items.find((i) => i.item_id === entry.item_id);
  if (!item) throw new Error(`Item '${entry.item_id}' not found in job '${job.job_id}'`);

  if (entry.error) {
    item.status = "error";
    item.error = entry.error;
    return;
  }

  const output = String(entry.output ?? "");
  item.status = "completed";
  item.output = output;
  item.elapsed_sec = entry.elapsed_sec ?? 1.0;
  if (typeof entry.score === "number" && Number.isFinite(entry.score)) {
    item.score = Math.max(0, Math.min(100, entry.score));
  }
  if (typeof entry.pass === "boolean") {
    item.pass = entry.pass;
  } else if (typeof item.score === "number") {
    item.pass = item.score >= 70;
  }
  if (entry.reason) {
    item.reason = entry.reason;
  }
  item.usage =
    typeof entry.input_tokens === "number" && typeof entry.output_tokens === "number"
      ? {
          input_tokens: entry.input_tokens,
          cached_tokens: 0,
          output_tokens: entry.output_tokens,
          cost_usd: 0,
          estimated: false,
          model: job.host_agent,
          tool_calls: 0,
          model_calls: 1,
        }
      : estimateUsageFromChars(item.prompt, output);
}

export function submitHostJobItem(
  jobId: string,
  itemId: string,
  output: string,
  options: {
    elapsedSec?: number;
    inputTokens?: number;
    outputTokens?: number;
    score?: number;
    pass?: boolean;
    reason?: string;
    error?: string;
  } = {},
): HostJobManifest {
  const job = loadHostJob(jobId);
  if (!job) throw new Error(`Host job not found: ${jobId}`);
  applySubmission(job, {
    item_id: itemId,
    output,
    elapsed_sec: options.elapsedSec,
    input_tokens: options.inputTokens,
    output_tokens: options.outputTokens,
    score: options.score,
    pass: options.pass,
    reason: options.reason,
    error: options.error,
  });
  if (job.items.every((i) => i.status !== "pending")) {
    job.status = "completed";
  }
  const jobPath = path.join(paths.jobsDir, `${jobId}.json`);
  writeJsonAtomically(jobPath, job);
  return job;
}

export function submitHostJobBatch(jobId: string, entries: HostJobSubmission[]): HostJobManifest {
  const job = loadHostJob(jobId);
  if (!job) throw new Error(`Host job not found: ${jobId}`);
  for (const entry of entries) {
    applySubmission(job, entry);
  }
  if (job.items.every((i) => i.status !== "pending")) {
    job.status = "completed";
  }
  const jobPath = path.join(paths.jobsDir, `${jobId}.json`);
  writeJsonAtomically(jobPath, job);
  return job;
}

export function listHostJobs(): HostJobManifest[] {
  if (!fs.existsSync(paths.jobsDir)) return [];
  const out: HostJobManifest[] = [];
  for (const name of fs.readdirSync(paths.jobsDir).sort()) {
    if (!name.endsWith(".json")) continue;
    const job = loadHostJob(name.slice(0, -5));
    if (job) out.push(job);
  }
  return out;
}
