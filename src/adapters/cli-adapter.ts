/**
 * Headless isolated CLI adapter (claude, codex, antigravity) with process-group budget enforcement.
 */
import { spawn } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { decodeStream, toFloat, toInt } from "../core/accounting.js";
import { Budget } from "../core/budgets.js";
import { VALID_EFFORTS, ValidCli, isFile, isRelativeTo, isSymlink } from "../core/workspace.js";
import { resolveCliBinary } from "./detect.js";

export class BudgetExceededError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "BudgetExceededError";
  }
}

export const TOOL_TYPES = new Set([
  "command_execution",
  "mcp_tool_call",
  "web_search",
  "file_change",
  "image_generation",
  "custom_tool_call",
  "tool_call",
]);

export interface RunPromptOptions {
  prompt: string;
  timeoutSec?: number;
  isolated?: boolean;
  model?: string;
  effort?: string;
  workspaceFiles?: Record<string, Buffer> | null;
  artifactDir?: string | null;
  evaluation?: boolean;
  allowTools?: boolean;
  budget?: Budget | null;
}

export interface RunPromptResult {
  text: string;
  elapsedSec: number;
  usage: Record<string, any>;
}

export function estimateUsageFromChars(prompt: string, output: string): Record<string, any> {
  return {
    input_tokens: Math.max(1, Math.round(prompt.length / 3.5)),
    cached_tokens: 0,
    output_tokens: Math.max(1, Math.round(output.length / 3.5)),
    cost_usd: 0,
    estimated: true,
    model: "",
  };
}

function extractUsageDict(obj: Record<string, any>, prompt: string, output: string): Record<string, any> {
  const usageObj = obj.usage ?? obj.tokenUsage ?? obj.token_usage;
  const modelName = String(obj.model ?? obj.model_name ?? "");
  const directCost = toFloat(obj.total_cost_usd ?? obj.cost_usd ?? obj.cost ?? 0);
  if (usageObj && typeof usageObj === "object") {
    const inTok = toInt(usageObj.input_tokens ?? usageObj.prompt_tokens ?? usageObj.inputTokens);
    const cachedTok = toInt(
      usageObj.cached_input_tokens ??
        usageObj.cache_read_input_tokens ??
        usageObj.cached_tokens ??
        usageObj.cachedInputTokens,
    );
    const outTok = toInt(usageObj.output_tokens ?? usageObj.completion_tokens ?? usageObj.outputTokens);
    if (inTok > 0 || outTok > 0) {
      return {
        input_tokens: inTok,
        cached_tokens: cachedTok,
        output_tokens: outTok,
        cost_usd: directCost,
        estimated: false,
        model: modelName,
      };
    }
  }
  const est = estimateUsageFromChars(prompt, output);
  if (directCost > 0) est.cost_usd = directCost;
  if (modelName) est.model = modelName;
  return est;
}

function extractJsonObject(text: string): Record<string, any> | null {
  const trimmed = text.trim();
  try {
    const parsed = JSON.parse(trimmed);
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) return parsed;
  } catch {
    // try substring
  }
  const match = /\{[\s\S]*\}/.exec(trimmed);
  if (match) {
    try {
      const parsed = JSON.parse(match[0]);
      if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) return parsed;
    } catch {
      return null;
    }
  }
  return null;
}

function symlinkIfExists(src: string, dst: string): void {
  if (fs.existsSync(src) && !fs.existsSync(dst) && !isSymlink(dst)) {
    fs.mkdirSync(path.dirname(dst), { recursive: true });
    try {
      fs.symlinkSync(src, dst);
    } catch {
      // ignore symlink failure
    }
  }
}

function buildIsolatedEnv(realHome: string, tmpHome: string): NodeJS.ProcessEnv {
  fs.mkdirSync(path.join(tmpHome, ".agents", "skills"), { recursive: true });
  fs.mkdirSync(path.join(tmpHome, ".claude", "skills"), { recursive: true });
  fs.mkdirSync(path.join(tmpHome, ".codex"), { recursive: true });
  fs.mkdirSync(path.join(tmpHome, ".gemini"), { recursive: true });

  for (const fname of ["auth.json", "credentials.json"]) {
    symlinkIfExists(path.join(realHome, ".codex", fname), path.join(tmpHome, ".codex", fname));
  }
  for (const fname of ["oauth_creds.json", "google_accounts.json"]) {
    symlinkIfExists(path.join(realHome, ".gemini", fname), path.join(tmpHome, ".gemini", fname));
  }
  for (const fname of [".credentials.json", "credentials.json"]) {
    symlinkIfExists(path.join(realHome, ".claude", fname), path.join(tmpHome, ".claude", fname));
  }

  return {
    ...process.env,
    HOME: tmpHome,
    CODEX_HOME: path.join(tmpHome, ".codex"),
  };
}

export function runBounded(
  cmd: string[],
  opts: {
    input?: string;
    cwd?: string;
    env?: NodeJS.ProcessEnv;
    timeoutSec?: number;
    budget?: Budget | null;
  } = {},
): Promise<{ status: number; stdout: string; stderr: string }> {
  return new Promise((resolve, reject) => {
    const [bin, ...args] = cmd;
    const child = spawn(bin, args, {
      cwd: opts.cwd,
      env: opts.env ?? process.env,
      detached: process.platform !== "win32",
      stdio: ["pipe", "pipe", "pipe"],
    });

    const stdoutChunks: Buffer[] = [];
    const stderrChunks: Buffer[] = [];
    let totalBytes = 0;
    let pending = "";
    const tools = new Set<string>();
    let turns = 0;
    const totals = { input_tokens: 0, output_tokens: 0 };
    let settled = false;

    const killGroup = () => {
      try {
        if (child.pid) {
          if (process.platform !== "win32") {
            process.kill(-child.pid, "SIGKILL");
          } else {
            child.kill("SIGKILL");
          }
        }
      } catch {
        // already exited
      }
    };

    const fail = (err: Error) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      killGroup();
      reject(err);
    };

    const timeoutMs = (opts.timeoutSec ?? 120) * 1000;
    const timer = setTimeout(() => {
      fail(new Error(`Command timed out after ${opts.timeoutSec ?? 120}s`));
    }, timeoutMs);

    child.on("error", (err) => fail(err));

    if (child.stdin) {
      if (opts.input !== undefined) {
        child.stdin.write(opts.input, "utf-8");
      }
      child.stdin.end();
    }

    child.stdout?.on("data", (chunk: Buffer) => {
      stdoutChunks.push(chunk);
      totalBytes += chunk.length;
      if (totalBytes > 8_000_000) {
        fail(new BudgetExceededError("CLI transcript exceeds 8 MB"));
        return;
      }
      if (!opts.budget) return;
      pending += chunk.toString("utf-8");
      let nl = pending.indexOf("\n");
      while (nl !== -1) {
        const line = pending.slice(0, nl).trim();
        pending = pending.slice(nl + 1);
        nl = pending.indexOf("\n");
        if (!line.startsWith("{")) continue;
        let event: any;
        try {
          event = JSON.parse(line);
        } catch {
          continue;
        }
        if (!event || typeof event !== "object") continue;
        if (event.type === "assistant" && event.message && Array.isArray(event.message.content)) {
          for (const item of event.message.content) {
            if (item && (item.type === "tool_use" || item.type === "server_tool_use") && typeof item.id === "string") {
              tools.add(item.id);
              if (tools.size > opts.budget.max_tool_calls) {
                fail(new BudgetExceededError("Tool-call budget exceeded"));
                return;
              }
            }
          }
        }
        if (event.item && TOOL_TYPES.has(event.item.type) && (event.type === "item.started" || event.type === "item.completed")) {
          tools.add(String(event.item.id ?? tools.size));
          if (tools.size > opts.budget.max_tool_calls) {
            fail(new BudgetExceededError("Tool-call budget exceeded"));
            return;
          }
        }
        if (event.type === "turn.completed" || event.type === "result") {
          turns++;
          if (turns > opts.budget.max_model_calls) {
            fail(new BudgetExceededError("CLI-turn budget exceeded"));
            return;
          }
          if (event.usage && typeof event.usage === "object") {
            for (const field of ["input_tokens", "output_tokens"] as const) {
              const v = event.usage[field];
              if (typeof v === "number" && Number.isInteger(v)) {
                totals[field] += v;
                const cap = field === "input_tokens" ? opts.budget.max_input_tokens : opts.budget.max_output_tokens;
                if (totals[field] > cap) {
                  fail(new BudgetExceededError(`${field} budget exceeded`));
                  return;
                }
              }
            }
          }
        }
      }
    });

    child.stderr?.on("data", (chunk: Buffer) => {
      stderrChunks.push(chunk);
      totalBytes += chunk.length;
      if (totalBytes > 8_000_000) {
        fail(new BudgetExceededError("CLI transcript exceeds 8 MB"));
      }
    });

    child.on("close", (code) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      resolve({
        status: code ?? 1,
        stdout: Buffer.concat(stdoutChunks).toString("utf-8"),
        stderr: Buffer.concat(stderrChunks).toString("utf-8"),
      });
    });
  });
}

function collectArtifacts(
  tmpCwd: string,
  workspaceFiles: Record<string, Buffer> | null | undefined,
  artifactDir: string | null | undefined,
): Record<string, any> {
  const artifacts: Record<string, any> = {};
  if (!artifactDir) return artifacts;
  const resolvedRoot = fs.realpathSync(tmpCwd);
  let totalSize = 0;

  const walk = (dir: string) => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (isSymlink(full)) continue;
      if (entry.isDirectory()) {
        walk(full);
      } else if (entry.isFile()) {
        const resolved = fs.realpathSync(full);
        if (!isRelativeTo(resolved, resolvedRoot)) continue;
        const name = path.relative(resolvedRoot, resolved).split(path.sep).join("/");
        if (workspaceFiles && name in workspaceFiles) continue;
        const size = fs.statSync(resolved).size;
        if (size > 10_000_000) throw new Error("Artifact exceeds 10 MB");
        if (Object.keys(artifacts).length >= 128) throw new Error("More than 128 artifacts");
        totalSize += size;
        if (totalSize > 20_000_000) throw new Error("Artifacts exceed 20 MB");
        const content = fs.readFileSync(resolved);
        const dst = path.join(artifactDir, name);
        fs.mkdirSync(path.dirname(dst), { recursive: true });
        fs.writeFileSync(dst, content);
        artifacts[name] = {
          path: dst,
          sha256: crypto.createHash("sha256").update(content).digest("hex"),
          size: content.length,
        };
      }
    }
  };
  walk(tmpCwd);
  return artifacts;
}

export async function runCliPrompt(cliName: ValidCli, opts: RunPromptOptions): Promise<RunPromptResult> {
  const effort = (opts.effort ?? "").trim().toLowerCase();
  if (effort && !(VALID_EFFORTS as readonly string[]).includes(effort)) {
    throw new Error(`Unsupported reasoning effort: ${effort}`);
  }
  const allowTools = opts.allowTools ?? true;
  const effectivePrompt = allowTools
    ? opts.prompt
    : `Do NOT call any tools, shell commands, or file operations. Answer directly using only the prompt.\n\n${opts.prompt}`;

  const detected = resolveCliBinary(cliName);
  const binPath = detected ? detected.binaryPath : cliName === "antigravity" ? "agy" : cliName;

  const tmpCwd = fs.mkdtempSync(path.join(os.tmpdir(), "sw-cwd-"));
  const tmpHome = fs.mkdtempSync(path.join(os.tmpdir(), "sw-home-"));
  const start = performance.now();

  try {
    const runCwd = opts.isolated ? tmpCwd : undefined;
    const runEnv = opts.isolated && cliName !== "antigravity" ? buildIsolatedEnv(os.homedir(), tmpHome) : undefined;

    if (opts.workspaceFiles) {
      const resolvedCwd = fs.realpathSync(tmpCwd);
      for (const [name, content] of Object.entries(opts.workspaceFiles)) {
        const target = path.resolve(resolvedCwd, name);
        if (!isRelativeTo(target, resolvedCwd)) {
          throw new Error("Workspace path escapes temporary directory");
        }
        fs.mkdirSync(path.dirname(target), { recursive: true });
        fs.writeFileSync(target, content);
      }
    }

    const finish = (text: string, usage: Record<string, any>): RunPromptResult => {
      const elapsedSec = (performance.now() - start) / 1000;
      usage.artifacts = collectArtifacts(tmpCwd, opts.workspaceFiles, opts.artifactDir);
      return { text, elapsedSec, usage };
    };

    if (cliName === "claude") {
      const cmd = [binPath, "-p", "--output-format", "stream-json", "--verbose"];
      if (opts.isolated) {
        cmd.push("--safe-mode", "--strict-mcp-config", "--setting-sources", "", "--no-session-persistence");
        if (!allowTools) cmd.push("--tools", "", "--permission-mode", "dontAsk");
        else if (!opts.evaluation) cmd.push("--tools", "Read,Glob,Grep", "--permission-mode", "dontAsk");
      }
      if (opts.model) cmd.push("--model", opts.model);
      if (effort) cmd.push("--effort", effort);

      const proc = await runBounded(cmd, {
        input: effectivePrompt,
        cwd: runCwd,
        env: runEnv,
        timeoutSec: opts.timeoutSec ?? 120,
        budget: opts.budget,
      });
      if (proc.status !== 0) {
        throw new Error(`claude failed (exit ${proc.status}): ${(proc.stderr || proc.stdout).trim()}`);
      }
      const rawOut = proc.stdout.trim();
      const streamed = decodeStream(rawOut);
      const parsed = streamed ? streamed[0] : extractJsonObject(rawOut);
      if (parsed) {
        if (parsed.is_error === true) throw new Error("CLI returned an error result");
        const text = String(parsed.result ?? parsed.text ?? rawOut).trim();
        const usage = extractUsageDict(parsed, opts.prompt, text);
        if (streamed) Object.assign(usage, streamed[1]);
        return finish(text, usage);
      }
      return finish(rawOut, estimateUsageFromChars(opts.prompt, rawOut));
    }

    if (cliName === "codex") {
      const outPath = path.join(tmpHome, "codex-out.txt");
      const cmd = [
        binPath,
        "exec",
        "--skip-git-repo-check",
        "--ephemeral",
        "--sandbox",
        opts.evaluation && allowTools ? "workspace-write" : "read-only",
        "--json",
      ];
      if (opts.model) cmd.push("-m", opts.model);
      if (effort) cmd.push("-c", `model_reasoning_effort=${effort}`);
      if (opts.isolated) cmd.push("--ignore-user-config", "--ignore-rules", "--no-subagents");
      cmd.push("-o", outPath, "-");

      const proc = await runBounded(cmd, {
        input: effectivePrompt,
        cwd: runCwd,
        env: runEnv,
        timeoutSec: opts.timeoutSec ?? 120,
        budget: opts.budget,
      });
      if (proc.status !== 0) {
        throw new Error(`codex failed (exit ${proc.status}): ${(proc.stderr || proc.stdout).trim()}`);
      }
      if (isFile(outPath) && fs.statSync(outPath).size > (opts.budget?.max_output_bytes ?? 8_000_000)) {
        throw new BudgetExceededError("Final output exceeds byte budget");
      }
      const text = isFile(outPath) ? fs.readFileSync(outPath, "utf-8").trim() : proc.stdout.trim();
      let usage = estimateUsageFromChars(opts.prompt, text);
      let detectedModel = opts.model ?? "";
      const toolIds = new Set<string>();
      let completedTurns = 0;
      const totals = { input_tokens: 0, cached_tokens: 0, output_tokens: 0 };

      for (const line of proc.stdout.split(/\r?\n/)) {
        const t = line.trim();
        if (!t.startsWith("{")) continue;
        let ev: any;
        try {
          ev = JSON.parse(t);
        } catch {
          continue;
        }
        if (!ev || typeof ev !== "object") continue;
        if (!detectedModel && typeof ev.model === "string") detectedModel = ev.model;
        if (ev.type === "item.completed" && ev.item && TOOL_TYPES.has(ev.item.type)) {
          toolIds.add(String(ev.item.id ?? toolIds.size));
        }
        if (ev.type === "turn.completed") completedTurns++;
        if (ev.usage && typeof ev.usage === "object") {
          const inTok = toInt(ev.usage.input_tokens);
          const cachedTok = toInt(ev.usage.cached_input_tokens);
          const outTok = toInt(ev.usage.output_tokens);
          if (inTok > 0 || outTok > 0) {
            totals.input_tokens += inTok;
            totals.cached_tokens += cachedTok;
            totals.output_tokens += outTok;
            usage = {
              ...totals,
              cost_usd: 0,
              estimated: false,
              model: detectedModel,
            };
          }
        }
      }
      if (completedTurns > 0) {
        usage.tool_calls = toolIds.size;
        usage.model_calls = completedTurns;
      }
      if (detectedModel && !usage.model) usage.model = detectedModel;
      return finish(text, usage);
    }

    if (cliName === "antigravity") {
      const cmd = [binPath, "--disable-slash-commands", "--output-format", "stream-json"];
      if (opts.model) cmd.push("--model", opts.model);
      if (effort) cmd.push("--effort", effort);
      if (opts.isolated) {
        cmd.push("--no-server", "--sandbox", "--settings", "{}");
        if (!opts.evaluation || !allowTools) cmd.push("--mode", "plan");
      }
      cmd.push(`-p=${effectivePrompt}`);

      const proc = await runBounded(cmd, {
        cwd: runCwd,
        env: runEnv,
        timeoutSec: opts.timeoutSec ?? 120,
        budget: opts.budget,
      });
      if (proc.status !== 0) {
        throw new Error(`antigravity (agy) failed (exit ${proc.status}): ${(proc.stderr || proc.stdout).trim()}`);
      }
      const rawOut = proc.stdout.trim();
      const streamed = decodeStream(rawOut);
      const parsed = streamed ? streamed[0] : extractJsonObject(rawOut);
      if (parsed) {
        if (parsed.is_error === true) throw new Error("CLI returned an error result");
        const text = String(parsed.result ?? parsed.response ?? parsed.text ?? parsed.output ?? parsed.content ?? rawOut).trim();
        const usage = extractUsageDict(parsed, opts.prompt, text);
        if (streamed) Object.assign(usage, streamed[1]);
        return finish(text, usage);
      }
      return finish(rawOut, estimateUsageFromChars(opts.prompt, rawOut));
    }

    throw new Error(`Unsupported CLI backend: ${cliName}`);
  } finally {
    fs.rmSync(tmpCwd, { recursive: true, force: true });
    fs.rmSync(tmpHome, { recursive: true, force: true });
  }
}
