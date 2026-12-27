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

export interface HostJobItem {
  item_id: string;
  candidate: string;
  case_id: string;
  prompt: string;
  status: "pending" | "completed" | "error";
  output?: string;
  elapsed_sec?: number;
  usage?: Record<string, any>;
  error?: string;
}

export interface HostJobManifest {
  schema_version: 1;
  job_id: string;
  asset: string;
  split: string;
  host_agent: string;
  created_at: string;
  status: "pending" | "completed";
  items: HostJobItem[];
}

export function createHostJob(params: {
  asset: string;
  split: string;
  hostAgent: string;
  items: Array<{ item_id: string; candidate: string; case_id: string; prompt: string }>;
}): HostJobManifest {
  const jobId = `${params.asset}-${Date.now()}-${crypto.randomBytes(3).toString("hex")}`;
  const manifest: HostJobManifest = {
    schema_version: 1,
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
  return data as HostJobManifest;
}

export function submitHostJobItem(
  jobId: string,
  itemId: string,
  output: string,
  options: { elapsedSec?: number; inputTokens?: number; outputTokens?: number; error?: string } = {},
): HostJobManifest {
  const job = loadHostJob(jobId);
  if (!job) throw new Error(`Host job not found: ${jobId}`);
  const item = job.items.find((i) => i.item_id === itemId);
  if (!item) throw new Error(`Item '${itemId}' not found in job '${jobId}'`);

  if (options.error) {
    item.status = "error";
    item.error = options.error;
  } else {
    item.status = "completed";
    item.output = output;
    item.elapsed_sec = options.elapsedSec ?? 1.0;
    item.usage =
      typeof options.inputTokens === "number" && typeof options.outputTokens === "number"
        ? {
            input_tokens: options.inputTokens,
            cached_tokens: 0,
            output_tokens: options.outputTokens,
            cost_usd: 0,
            estimated: false,
            model: job.host_agent,
            tool_calls: 0,
            model_calls: 1,
          }
        : estimateUsageFromChars(item.prompt, output);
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
