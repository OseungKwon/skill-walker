/**
 * Direct HTTP API adapter using Node 22+ built-in fetch (zero external dependencies).
 * Supports OpenAI, OpenRouter, Ollama (OpenAI-compatible), Anthropic, and Gemini.
 */
import { ApiProviderInfo } from "./detect.js";
import { RunPromptOptions, RunPromptResult, estimateUsageFromChars } from "./cli-adapter.js";

export async function runApiPrompt(
  provider: ApiProviderInfo,
  opts: RunPromptOptions,
  env: NodeJS.ProcessEnv = process.env,
): Promise<RunPromptResult> {
  const model = (opts.model || provider.defaultModel).trim();
  const apiKey = (env[provider.envKey] ?? "").trim();
  const timeoutMs = (opts.timeoutSec ?? 120) * 1000;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  const start = performance.now();

  try {
    if (provider.provider === "anthropic") {
      const res = await fetch(`${provider.baseUrl}/messages`, {
        method: "POST",
        headers: {
          "content-type": "application/json",
          "x-api-key": apiKey,
          "anthropic-version": "2023-06-01",
        },
        body: JSON.stringify({
          model,
          max_tokens: opts.budget?.max_output_tokens ?? 4096,
          messages: [{ role: "user", content: opts.prompt }],
        }),
        signal: controller.signal,
      });
      if (!res.ok) throw new Error(`Anthropic API failed (${res.status}): ${await res.text()}`);
      const data: any = await res.json();
      const text = Array.isArray(data.content)
        ? data.content.map((c: any) => String(c.text ?? "")).join("").trim()
        : "";
      const elapsedSec = (performance.now() - start) / 1000;
      const usage = data.usage
        ? {
            input_tokens: Number(data.usage.input_tokens ?? 0),
            cached_tokens: Number(data.usage.cache_read_input_tokens ?? 0),
            output_tokens: Number(data.usage.output_tokens ?? 0),
            cost_usd: 0,
            estimated: false,
            model: String(data.model ?? model),
            tool_calls: 0,
            model_calls: 1,
            artifacts: {},
          }
        : { ...estimateUsageFromChars(opts.prompt, text), artifacts: {} };
      return { text, elapsedSec, usage };
    }

    if (provider.provider === "gemini") {
      const url = `${provider.baseUrl}/models/${encodeURIComponent(model)}:generateContent?key=${encodeURIComponent(apiKey)}`;
      const res = await fetch(url, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          contents: [{ role: "user", parts: [{ text: opts.prompt }] }],
        }),
        signal: controller.signal,
      });
      if (!res.ok) throw new Error(`Gemini API failed (${res.status}): ${await res.text()}`);
      const data: any = await res.json();
      const parts = data.candidates?.[0]?.content?.parts ?? [];
      const text = parts.map((p: any) => String(p.text ?? "")).join("").trim();
      const elapsedSec = (performance.now() - start) / 1000;
      const meta = data.usageMetadata;
      const usage = meta
        ? {
            input_tokens: Number(meta.promptTokenCount ?? 0),
            cached_tokens: Number(meta.cachedContentTokenCount ?? 0),
            output_tokens: Number(meta.candidatesTokenCount ?? 0),
            cost_usd: 0,
            estimated: false,
            model,
            tool_calls: 0,
            model_calls: 1,
            artifacts: {},
          }
        : { ...estimateUsageFromChars(opts.prompt, text), artifacts: {} };
      return { text, elapsedSec, usage };
    }

    // OpenAI / OpenRouter / Ollama (OpenAI-compatible /chat/completions)
    const headers: Record<string, string> = { "content-type": "application/json" };
    if (apiKey && provider.provider !== "ollama") {
      headers.authorization = `Bearer ${apiKey}`;
    }
    const res = await fetch(`${provider.baseUrl}/chat/completions`, {
      method: "POST",
      headers,
      body: JSON.stringify({
        model,
        messages: [{ role: "user", content: opts.prompt }],
      }),
      signal: controller.signal,
    });
    if (!res.ok) throw new Error(`${provider.provider} API failed (${res.status}): ${await res.text()}`);
    const data: any = await res.json();
    const text = String(data.choices?.[0]?.message?.content ?? "").trim();
    const elapsedSec = (performance.now() - start) / 1000;
    const u = data.usage;
    const usage = u
      ? {
          input_tokens: Number(u.prompt_tokens ?? 0),
          cached_tokens: Number(u.prompt_tokens_details?.cached_tokens ?? 0),
          output_tokens: Number(u.completion_tokens ?? 0),
          cost_usd: 0,
          estimated: false,
          model: String(data.model ?? model),
          tool_calls: 0,
          model_calls: 1,
          artifacts: {},
        }
      : { ...estimateUsageFromChars(opts.prompt, text), artifacts: {} };
    return { text, elapsedSec, usage };
  } finally {
    clearTimeout(timer);
  }
}
