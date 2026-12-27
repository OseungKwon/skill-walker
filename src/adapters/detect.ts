/**
 * Detect host coding-agent sessions, PATH CLIs, and desktop .app bundled binaries.
 */
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { VALID_CLIS, ValidCli } from "../core/workspace.js";

export interface DetectedCli {
  cli: ValidCli;
  binaryPath: string;
  source: "path" | "app-bundle" | "local-bin";
}

export interface ApiProviderInfo {
  provider: "openai" | "anthropic" | "gemini" | "openrouter" | "ollama";
  envKey: string;
  baseUrl: string;
  defaultModel: string;
}

const CLI_BINARIES: Array<{ binary: string; cli: ValidCli }> = [
  { binary: "claude", cli: "claude" },
  { binary: "codex", cli: "codex" },
  { binary: "agy", cli: "antigravity" },
];

function isExecutable(p: string): boolean {
  try {
    const st = fs.statSync(p);
    if (!st.isFile()) return false;
    if (process.platform === "win32") return true;
    fs.accessSync(p, fs.constants.X_OK);
    return true;
  } catch {
    return false;
  }
}

export function whichBinary(binary: string, env: NodeJS.ProcessEnv = process.env): string | null {
  const pathVar = env.PATH ?? "";
  const sep = process.platform === "win32" ? ";" : ":";
  const exts = process.platform === "win32" ? [".exe", ".cmd", ".bat", ""] : [""];
  for (const dir of pathVar.split(sep)) {
    if (!dir) continue;
    for (const ext of exts) {
      const full = path.join(dir, binary + ext);
      if (isExecutable(full)) return full;
    }
  }
  return null;
}

function appBundleCandidates(cli: ValidCli): Array<{ path: string; source: "app-bundle" | "local-bin" }> {
  const home = os.homedir();
  const localBins = [
    path.join(home, ".local", "bin"),
    path.join(home, ".npm-global", "bin"),
    path.join(home, ".volta", "bin"),
    path.join(home, ".bun", "bin"),
    "/opt/homebrew/bin",
    "/usr/local/bin",
  ];
  const out: Array<{ path: string; source: "app-bundle" | "local-bin" }> = [];
  const binName = cli === "antigravity" ? "agy" : cli;

  for (const dir of localBins) {
    out.push({ path: path.join(dir, binName), source: "local-bin" });
  }

  if (process.platform === "darwin") {
    if (cli === "codex") {
      out.push(
        { path: "/Applications/Codex.app/Contents/Resources/codex", source: "app-bundle" },
        { path: "/Applications/Codex.app/Contents/MacOS/codex", source: "app-bundle" },
        { path: "/Applications/Codex.app/Contents/Resources/bin/codex", source: "app-bundle" },
        { path: path.join(home, "Applications", "Codex.app", "Contents", "Resources", "codex"), source: "app-bundle" },
      );
    } else if (cli === "antigravity") {
      out.push(
        { path: "/Applications/Antigravity.app/Contents/Resources/app/bin/agy", source: "app-bundle" },
        { path: "/Applications/Antigravity.app/Contents/Resources/bin/agy", source: "app-bundle" },
        { path: "/Applications/Antigravity.app/Contents/MacOS/agy", source: "app-bundle" },
        { path: path.join(home, ".antigravity", "bin", "agy"), source: "local-bin" },
      );
    } else if (cli === "claude") {
      out.push(
        { path: path.join(home, ".claude", "local", "claude"), source: "local-bin" },
        { path: "/Applications/Claude.app/Contents/Resources/claude", source: "app-bundle" },
      );
    }
  }
  return out;
}

export function detectHostCli(env: NodeJS.ProcessEnv = process.env): ValidCli | "" {
  if (env.CLAUDECODE || env.CLAUDE_CODE_ENTRYPOINT || env.CLAUDE_CODE_SESSION_ID) {
    return "claude";
  }
  if (
    env.CODEX_THREAD_ID ||
    env.CODEX_SESSION_ID ||
    env.CODEX_SANDBOX ||
    env.CODEX_CI ||
    env.CODEX_MANAGED_BY_NPM ||
    env.CODEX_APP
  ) {
    return "codex";
  }
  if (
    env.ANTIGRAVITY_AGENT ||
    env.ANTIGRAVITY_CONVERSATION_ID ||
    env.ANTIGRAVITY_LS_ADDRESS ||
    env.AGY_REQUIRE_AUTHENTICATED_UI_BOOTSTRAP
  ) {
    return "antigravity";
  }
  return "";
}

export function detectHostAgentSession(env: NodeJS.ProcessEnv = process.env): string {
  const cli = detectHostCli(env);
  if (cli) return cli;
  if (env.CURSOR_TRACE_ID || env.CURSOR_AGENT || env.TERM_PROGRAM === "cursor") return "cursor";
  if (env.WINDSURF_SESSION) return "windsurf";
  return "";
}

const cliBinaryCache = new Map<string, DetectedCli | null>();

export function resolveCliBinary(cli: ValidCli, env: NodeJS.ProcessEnv = process.env): DetectedCli | null {
  const useCache = env === process.env;
  const cacheKey = useCache ? `${cli}:${env.PATH ?? ""}` : "";
  if (useCache && cliBinaryCache.has(cacheKey)) {
    return cliBinaryCache.get(cacheKey) ?? null;
  }

  const binName = cli === "antigravity" ? "agy" : cli;
  const fromPath = whichBinary(binName, env);
  if (fromPath) {
    const res: DetectedCli = { cli, binaryPath: fromPath, source: "path" };
    if (useCache) cliBinaryCache.set(cacheKey, res);
    return res;
  }
  for (const cand of appBundleCandidates(cli)) {
    if (isExecutable(cand.path)) {
      const res: DetectedCli = { cli, binaryPath: cand.path, source: cand.source };
      if (useCache) cliBinaryCache.set(cacheKey, res);
      return res;
    }
  }
  if (useCache) cliBinaryCache.set(cacheKey, null);
  return null;
}

export function detectAllInstalledClis(env: NodeJS.ProcessEnv = process.env): Record<string, DetectedCli> {
  const found: Record<string, DetectedCli> = {};
  for (const { cli } of CLI_BINARIES) {
    const det = resolveCliBinary(cli, env);
    if (det) found[cli] = det;
  }
  return found;
}

export function detectInstalledCli(env: NodeJS.ProcessEnv = process.env): ValidCli | "" {
  for (const { cli } of CLI_BINARIES) {
    if (resolveCliBinary(cli, env)) return cli;
  }
  return "";
}

export function detectApiProviders(env: NodeJS.ProcessEnv = process.env): ApiProviderInfo[] {
  const providers: ApiProviderInfo[] = [];
  if ((env.OPENROUTER_API_KEY ?? "").trim()) {
    providers.push({
      provider: "openrouter",
      envKey: "OPENROUTER_API_KEY",
      baseUrl: "https://openrouter.ai/api/v1",
      defaultModel: "openai/gpt-4.1-mini",
    });
  }
  if ((env.OPENAI_API_KEY ?? "").trim()) {
    providers.push({
      provider: "openai",
      envKey: "OPENAI_API_KEY",
      baseUrl: (env.OPENAI_BASE_URL ?? "https://api.openai.com/v1").replace(/\/$/, ""),
      defaultModel: "gpt-4.1-mini",
    });
  }
  if ((env.ANTHROPIC_API_KEY ?? "").trim()) {
    providers.push({
      provider: "anthropic",
      envKey: "ANTHROPIC_API_KEY",
      baseUrl: "https://api.anthropic.com/v1",
      defaultModel: "claude-sonnet-4-20250514",
    });
  }
  if ((env.GEMINI_API_KEY ?? "").trim()) {
    providers.push({
      provider: "gemini",
      envKey: "GEMINI_API_KEY",
      baseUrl: "https://generativelanguage.googleapis.com/v1beta",
      defaultModel: "gemini-2.5-flash",
    });
  }
  if ((env.OLLAMA_HOST ?? "").trim()) {
    providers.push({
      provider: "ollama",
      envKey: "OLLAMA_HOST",
      baseUrl: `${env.OLLAMA_HOST!.replace(/\/$/, "")}/v1`,
      defaultModel: env.OLLAMA_MODEL ?? "llama3.2",
    });
  }
  return providers;
}

export function resolveDefaultCli(
  cfg: Record<string, any> | null = null,
  explicitCli = "",
  env: NodeJS.ProcessEnv = process.env,
): ValidCli {
  const explicit = explicitCli.trim().toLowerCase();
  if ((VALID_CLIS as readonly string[]).includes(explicit)) return explicit as ValidCli;

  const envCli = String(env.SKILL_WALKER_CLI ?? "").trim().toLowerCase();
  if ((VALID_CLIS as readonly string[]).includes(envCli)) return envCli as ValidCli;

  const configured = String(cfg?.default_cli ?? "").trim().toLowerCase();
  if ((VALID_CLIS as readonly string[]).includes(configured)) return configured as ValidCli;

  const host = detectHostCli(env);
  if (host) return host;

  const fallback = String(cfg?.fallback_cli ?? "").trim().toLowerCase();
  if ((VALID_CLIS as readonly string[]).includes(fallback)) return fallback as ValidCli;

  return detectInstalledCli(env) || "claude";
}

export interface ResolvedBackend {
  mode: "cli" | "host" | "api" | "none";
  cli?: ValidCli;
  binaryPath?: string;
  binarySource?: "path" | "app-bundle" | "local-bin";
  hostAgent?: string;
  apiProvider?: ApiProviderInfo;
  reason: string;
}

export function resolveBackend(
  cfg: Record<string, any> | null = null,
  explicitBackend = "",
  explicitCli = "",
  env: NodeJS.ProcessEnv = process.env,
): ResolvedBackend {
  const wanted = (explicitBackend || String(cfg?.default_backend ?? "auto")).trim().toLowerCase();
  const preferredCli = resolveDefaultCli(cfg, explicitCli, env);
  const installed = detectAllInstalledClis(env);
  const hostSession = detectHostAgentSession(env);
  const apis = detectApiProviders(env);

  if (wanted === "cli") {
    const det = installed[preferredCli] ?? Object.values(installed)[0];
    if (det) {
      return {
        mode: "cli",
        cli: det.cli,
        binaryPath: det.binaryPath,
        binarySource: det.source,
        reason: `Explicit CLI adapter (${det.cli} via ${det.source})`,
      };
    }
    return { mode: "none", reason: `CLI '${preferredCli}' not found in PATH or .app bundles` };
  }

  if (wanted === "host") {
    return {
      mode: "host",
      hostAgent: hostSession || "host-agent",
      reason: `Host-agent delegation mode (${hostSession || "active session"})`,
    };
  }

  if (wanted === "api") {
    if (apis.length > 0) {
      return {
        mode: "api",
        apiProvider: apis[0],
        reason: `Direct API adapter (${apis[0].provider})`,
      };
    }
    return { mode: "none", reason: "No API key or OLLAMA_HOST found in environment" };
  }

  // auto: inside an active agent chat session, prefer host delegation to avoid nested sandbox auth/network failures;
  // outside chat (normal terminal), prefer installed CLI (PATH or .app bundle) -> direct API.
  if (hostSession) {
    return {
      mode: "host",
      hostAgent: hostSession,
      reason: `Active ${hostSession} chat session detected; using host-agent delegation (avoids nested sandbox auth errors)`,
    };
  }
  const det = installed[preferredCli] ?? Object.values(installed)[0];
  if (det) {
    return {
      mode: "cli",
      cli: det.cli,
      binaryPath: det.binaryPath,
      binarySource: det.source,
      reason: `Detected ${det.cli} CLI (${det.source})`,
    };
  }
  if (apis.length > 0) {
    return {
      mode: "api",
      apiProvider: apis[0],
      reason: `No terminal CLI found; using direct ${apis[0].provider} API`,
    };
  }
  return {
    mode: "none",
    reason: "No CLI, host agent session, or API key detected (static diagnosis still works)",
  };
}
