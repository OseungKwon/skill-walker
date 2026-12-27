/**
 * Shared per-case ceilings; unverifiable accounting cannot authorize promotion.
 */
export interface BudgetLimits {
  timeout_sec: number;
  max_input_tokens: number;
  max_output_tokens: number;
  max_tool_calls: number;
  max_model_calls: number;
  max_output_bytes: number;
}

export interface BudgetCheckResult {
  verified: boolean;
  limits: BudgetLimits;
  reasons: string[];
}

export const DEFAULT_BUDGET_LIMITS: BudgetLimits = {
  timeout_sec: 120,
  max_input_tokens: 32000,
  max_output_tokens: 4096,
  max_tool_calls: 8,
  max_model_calls: 1,
  max_output_bytes: 262144,
};

export class Budget {
  readonly timeout_sec: number;
  readonly max_input_tokens: number;
  readonly max_output_tokens: number;
  readonly max_tool_calls: number;
  readonly max_model_calls: number;
  readonly max_output_bytes: number;

  constructor(limits: Partial<BudgetLimits> = {}) {
    this.timeout_sec = limits.timeout_sec ?? DEFAULT_BUDGET_LIMITS.timeout_sec;
    this.max_input_tokens = limits.max_input_tokens ?? DEFAULT_BUDGET_LIMITS.max_input_tokens;
    this.max_output_tokens = limits.max_output_tokens ?? DEFAULT_BUDGET_LIMITS.max_output_tokens;
    this.max_tool_calls = limits.max_tool_calls ?? DEFAULT_BUDGET_LIMITS.max_tool_calls;
    this.max_model_calls = limits.max_model_calls ?? DEFAULT_BUDGET_LIMITS.max_model_calls;
    this.max_output_bytes = limits.max_output_bytes ?? DEFAULT_BUDGET_LIMITS.max_output_bytes;
  }

  static fromMeta(meta: Record<string, any>): Budget {
    const raw = meta.budget ?? {};
    if (typeof raw !== "object" || raw === null || Array.isArray(raw)) {
      throw new Error("budget must be a mapping");
    }
    const values: Partial<BudgetLimits> = {};
    for (const [key, defVal] of Object.entries(DEFAULT_BUDGET_LIMITS) as Array<
      [keyof BudgetLimits, number]
    >) {
      const original =
        key in raw
          ? raw[key]
          : key === "timeout_sec" && "timeout_sec" in meta
            ? meta.timeout_sec
            : defVal;
      if (typeof original === "boolean") {
        throw new Error(`Invalid budget ${key}`);
      }
      if (typeof original === "number" && !Number.isInteger(original)) {
        throw new Error(`Invalid budget ${key}`);
      }
      const parsed = typeof original === "string" ? Number(original) : original;
      if (!Number.isInteger(parsed)) {
        throw new Error(`Invalid budget ${key}`);
      }
      const minVal = key === "max_tool_calls" ? 0 : 1;
      if (parsed < minVal) {
        throw new Error(`Invalid budget ${key}`);
      }
      values[key] = parsed;
    }
    return new Budget(values);
  }

  toLimits(): BudgetLimits {
    return {
      timeout_sec: this.timeout_sec,
      max_input_tokens: this.max_input_tokens,
      max_output_tokens: this.max_output_tokens,
      max_tool_calls: this.max_tool_calls,
      max_model_calls: this.max_model_calls,
      max_output_bytes: this.max_output_bytes,
    };
  }

  check(usage: Record<string, any>, latency: number, output: string): BudgetCheckResult {
    const reasons: string[] = [];
    if (usage.estimated !== false) {
      reasons.push("Token usage is estimated");
    }
    const fields: Array<["input_tokens" | "output_tokens" | "tool_calls" | "model_calls", number]> = [
      ["input_tokens", this.max_input_tokens],
      ["output_tokens", this.max_output_tokens],
      ["tool_calls", this.max_tool_calls],
      ["model_calls", this.max_model_calls],
    ];
    for (const [field, cap] of fields) {
      const value = usage[field];
      if (typeof value !== "number" || !Number.isInteger(value) || value < 0) {
        reasons.push(`Unverified ${field}`);
      } else if (value > cap) {
        reasons.push(`${field} exceeds ${cap}`);
      }
    }
    if (latency > this.timeout_sec) {
      reasons.push("Time budget exceeded");
    }
    if (Buffer.byteLength(output, "utf-8") > this.max_output_bytes) {
      reasons.push("Output byte budget exceeded");
    }
    return {
      verified: reasons.length === 0,
      limits: this.toLimits(),
      reasons,
    };
  }
}
