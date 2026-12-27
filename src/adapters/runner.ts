/**
 * Unified local model runner routing across CLI, Host-Agent delegation, and Direct API.
 */
import { runApiPrompt } from "./api-adapter.js";
import { RunPromptOptions, RunPromptResult, runCliPrompt } from "./cli-adapter.js";
import { ResolvedBackend, resolveBackend } from "./detect.js";

export class HostDelegationRequiredError extends Error {
  readonly hostAgent: string;
  constructor(hostAgent: string) {
    super(
      `No terminal CLI found; active host session '${hostAgent}' detected. ` +
        `Use host-delegation job workflow (walker job list / submit / finalize).`,
    );
    this.name = "HostDelegationRequiredError";
    this.hostAgent = hostAgent;
  }
}

export async function runModelPrompt(
  cfg: Record<string, any> | null,
  opts: RunPromptOptions & { backend?: string; cli?: string; resolved?: ResolvedBackend },
): Promise<{ result: RunPromptResult; resolved: ResolvedBackend }> {
  const resolved = opts.resolved ?? resolveBackend(cfg, opts.backend ?? "", opts.cli ?? "");
  if (resolved.mode === "cli" && resolved.cli) {
    const result = await runCliPrompt(resolved.cli, opts);
    return { result, resolved };
  }
  if (resolved.mode === "api" && resolved.apiProvider) {
    const result = await runApiPrompt(resolved.apiProvider, opts);
    return { result, resolved };
  }
  if (resolved.mode === "host") {
    throw new HostDelegationRequiredError(resolved.hostAgent ?? "host-agent");
  }
  throw new Error(resolved.reason);
}
