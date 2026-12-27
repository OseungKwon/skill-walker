/**
 * Failure-trace extraction helpers for `walker capture --from-trace`.
 */
import fs from "node:fs";
import path from "node:path";
import { expandHome, isFile } from "./workspace.js";

export class TraceError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "TraceError";
  }
}

export function loadTraceText(filePath: string, maxChars = 16000): string {
  const expanded = expandHome(filePath);
  if (!isFile(expanded)) {
    throw new TraceError(`Trace file not found: ${filePath}`);
  }
  const resolved = fs.realpathSync(expanded);
  if (resolved.split(path.sep).includes("evals") || path.basename(resolved) === "holdout.yaml") {
    throw new TraceError(`Forbidden trace source: ${filePath}`);
  }
  const raw = fs.readFileSync(resolved, "utf-8").trim();
  if (!raw) {
    throw new TraceError(`Trace file is empty: ${filePath}`);
  }
  return raw.slice(0, maxChars);
}

function extractFromJsonl(raw: string): Record<string, string> | null {
  const lines = raw.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  if (lines.length === 0) return null;
  const events: Array<Record<string, any>> = [];
  for (const ln of lines.slice(0, 200)) {
    if (!ln.startsWith("{")) return null;
    try {
      const obj = JSON.parse(ln);
      if (obj && typeof obj === "object" && !Array.isArray(obj)) events.push(obj);
    } catch {
      return null;
    }
  }
  if (events.length === 0) return null;

  const userMsgs: string[] = [];
  const errors: string[] = [];
  for (const ev of events) {
    const role = String(ev.role ?? ev.type ?? "").toLowerCase();
    let content: any = ev.content ?? ev.text ?? ev.message ?? "";
    if (Array.isArray(content)) {
      content = content.map((part) => (part && typeof part === "object" ? String(part.text ?? "") : String(part))).join(" ");
    }
    const text = String(content).split(/\s+/).join(" ").trim();
    if (!text) continue;
    if (role === "user" || role === "human" || role === "input") {
      userMsgs.push(text);
    } else if (role.includes("error") || ev.is_error || text.toLowerCase().includes("fail")) {
      errors.push(text);
    }
  }
  if (userMsgs.length === 0 && errors.length === 0) return null;
  const inp = userMsgs.length > 0 ? userMsgs[userMsgs.length - 1].slice(0, 600) : "Reproduce failure from trace";
  const err = errors.length > 0 ? errors[errors.length - 1].slice(0, 400) : "Avoid the observed failure mode in the trace";
  return {
    input: inp,
    expected: `Handle the request cleanly without reproducing: ${err}`,
    rubric: "Succeeds on the user request without triggering the captured trace failure",
    reason: "Extracted from JSONL failure trace",
  };
}

export function extractCaseHeuristic(raw: string): Record<string, string> {
  const stripped = raw.trim();
  if (stripped.startsWith("{")) {
    try {
      const obj = JSON.parse(stripped);
      if (obj && typeof obj === "object" && !Array.isArray(obj) && (obj.input || obj.prompt)) {
        return {
          input: String(obj.input ?? obj.prompt).trim().slice(0, 1000),
          expected: String(
            obj.expected ?? obj.expected_behavior ?? "Handle the request accurately without the observed error",
          ).trim().slice(0, 1000),
          rubric: String(obj.rubric ?? "Matches expected behavior accurately and concisely").trim().slice(0, 500),
          reason: String(obj.reason ?? "Extracted from JSON trace").trim().slice(0, 300),
        };
      }
    } catch {
      const jsonl = extractFromJsonl(stripped);
      if (jsonl) return jsonl;
    }
  }

  const findField = (labels: string[]): string => {
    const pat = new RegExp(`^(?:${labels.join("|")})\\s*[:：]\\s*(.+)$`, "im");
    const m = pat.exec(stripped);
    return m ? m[1].trim() : "";
  };

  let inp = findField(["input", "prompt", "user", "request", "입력", "요청"]);
  let exp = findField(["expected", "want", "fix", "기대", "기대 결과"]);
  const err = findField(["error", "actual", "failure", "오류", "실패"]);
  const rubric = findField(["rubric", "기준", "채점 기준"]);
  const reason = findField(["reason", "cause", "원인", "이유"]);

  if (!inp) {
    inp = stripped.split(/\r?\n/).map((l) => l.trim()).filter(Boolean).slice(0, 3).join(" ").slice(0, 600);
  }
  if (!exp) {
    exp = err
      ? `Avoid failure (${err.slice(0, 300)}) and fulfill the request accurately`
      : "Fulfill the request accurately without reproducing the trace issue";
  }
  return {
    input: inp,
    expected: exp,
    rubric: rubric || "Matches expected behavior accurately and concisely",
    reason: reason || (err ? `Failure trace: ${err.slice(0, 200)}` : "Extracted from failure trace"),
  };
}

export function parseTraceExtractorJson(raw: string): Record<string, string> {
  let text = raw.trim();
  if (text.startsWith("```")) {
    text = text.replace(/^```[a-zA-Z0-9_-]*\s*|\s*```$/g, "").trim();
  }
  let data: any;
  try {
    data = JSON.parse(text);
  } catch (err: any) {
    throw new TraceError(`Invalid extractor JSON: ${err?.message ?? err}`);
  }
  if (!data || typeof data !== "object" || Array.isArray(data)) {
    throw new TraceError("Extractor JSON must be an object");
  }
  const inp = String(data.input ?? "").trim();
  const exp = String(data.expected ?? "").trim();
  if (!inp || !exp) {
    throw new TraceError("Extractor JSON must include non-empty 'input' and 'expected'");
  }
  return {
    input: inp,
    expected: exp,
    rubric: String(data.rubric ?? "").trim() || "Matches expected behavior accurately and concisely",
    reason: String(data.reason ?? "").trim() || "Extracted via CLI from failure trace",
  };
}
