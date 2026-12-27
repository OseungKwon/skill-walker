/**
 * Accounting for Claude-compatible and Antigravity (agy) JSONL CLI transcripts.
 */
function decodeAgyStream(events: Array<Record<string, any>>): [Record<string, any>, Record<string, number>] | null {
  const finals = events
    .filter((e) => e.event === "result" && e.result && typeof e.result === "object")
    .map((e) => e.result as Record<string, any>);
  if (finals.length === 0) return null;
  let result = finals[finals.length - 1];
  const status = String(result.status ?? "").toUpperCase();
  if (status && status !== "SUCCESS" && status !== "OK") {
    result = { ...result, is_error: true };
  }
  const initialized = events.some((e) => e.event === "init");
  const steps = events
    .filter((e) => e.event === "step_update" && e.step_update && typeof e.step_update === "object")
    .map((e) => e.step_update as Record<string, any>);
  const knownNonTool = new Set(["user_input", "agent_response"]);
  const traceValid =
    initialized &&
    steps.length > 0 &&
    steps.every((step) => knownNonTool.has(String(step.step_type ?? "")));
  const counters: Record<string, number> = {};
  if (traceValid && result.usage && typeof result.usage === "object") {
    counters.tool_calls = 0;
    counters.model_calls = finals.length;
  }
  return [result, counters];
}

export function decodeStream(raw: string): [Record<string, any>, Record<string, number>] | null {
  const events: Array<Record<string, any>> = [];
  for (const line of raw.split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed.startsWith("{")) continue;
    try {
      const obj = JSON.parse(trimmed);
      if (obj && typeof obj === "object" && !Array.isArray(obj)) {
        events.push(obj);
      }
    } catch {
      // ignore non-json lines
    }
  }
  const finals = events.filter((e) => e.type === "result");
  if (finals.length === 0) {
    return decodeAgyStream(events);
  }
  const result = finals[finals.length - 1];
  const usage = result.usage;
  const initialized = events.some((e) => e.type === "system" && e.subtype === "init");
  const assistants = events.filter(
    (e) => e.type === "assistant" && e.message && typeof e.message === "object",
  );
  const tools = new Set<string>();
  let traceValid = initialized && assistants.length > 0;
  for (const event of assistants) {
    const content = event.message.content;
    if (!Array.isArray(content)) {
      traceValid = false;
      continue;
    }
    for (const item of content) {
      if (!item || typeof item !== "object") {
        traceValid = false;
        continue;
      }
      if (item.type === "tool_use" || item.type === "server_tool_use") {
        if (typeof item.id !== "string") {
          traceValid = false;
        } else {
          tools.add(item.id);
        }
      }
    }
  }
  const counters: Record<string, number> = {};
  if (traceValid && usage && typeof usage === "object") {
    counters.tool_calls = tools.size;
    counters.model_calls = finals.length;
  }
  return [result, counters];
}

export function toInt(val: unknown): number {
  const n = Number(val);
  if (!Number.isFinite(n)) return 0;
  return Math.max(0, Math.trunc(n));
}

export function toFloat(val: unknown): number {
  const n = Number(val);
  return Number.isFinite(n) ? n : 0;
}

export function computeCostUsd(
  usage: Record<string, any>,
  modelName: string,
  pricing: Record<string, any>,
): number {
  const directCost = toFloat(usage.cost_usd ?? 0);
  if (directCost > 0) return directCost;

  const target = (modelName || String(usage.model ?? "")).trim().toLowerCase();
  let entry: Record<string, any> | null = null;
  if (target) {
    for (const [key, val] of Object.entries(pricing)) {
      if (!val || typeof val !== "object") continue;
      if (key.toLowerCase() === target) {
        entry = val;
        break;
      }
    }
    if (!entry) {
      for (const [key, val] of Object.entries(pricing)) {
        if (!val || typeof val !== "object" || key === "default") continue;
        const k = key.toLowerCase();
        if (target.includes(k) || k.includes(target)) {
          entry = val;
          break;
        }
      }
    }
  }
  if (!entry) {
    entry = pricing.default && typeof pricing.default === "object" ? pricing.default : {};
  }

  const resolved = entry ?? {};
  const inRate = toFloat(resolved.input_per_1m ?? 2.0);
  const cachedRate = toFloat(resolved.cached_input_per_1m ?? 0.5);
  const outRate = toFloat(resolved.output_per_1m ?? 8.0);
  return (
    (toInt(usage.input_tokens) * inRate +
      toInt(usage.cached_tokens) * cachedRate +
      toInt(usage.output_tokens) * outRate) /
    1_000_000
  );
}
