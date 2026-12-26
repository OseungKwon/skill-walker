"""Failure-trace extraction helpers for `walker capture --from-trace` (stdlib only)."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


class TraceError(ValueError):
    pass


def load_trace_text(path: Path, max_chars: int = 16000) -> str:
    resolved = path.expanduser().resolve()
    if not resolved.is_file():
        raise TraceError(f"Trace file not found: {path}")
    if "evals" in resolved.parts or resolved.name == "holdout.yaml":
        raise TraceError(f"Forbidden trace source: {path}")
    raw = resolved.read_text(encoding="utf-8", errors="replace").strip()
    if not raw:
        raise TraceError(f"Trace file is empty: {path}")
    return raw[:max_chars]


def _extract_from_jsonl(raw: str) -> dict[str, str] | None:
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    if not lines:
        return None
    events: list[dict[str, Any]] = []
    for ln in lines[:200]:
        if not ln.startswith("{"):
            return None
        try:
            obj = json.loads(ln)
        except json.JSONDecodeError:
            return None
        if isinstance(obj, dict):
            events.append(obj)
    if not events:
        return None

    user_msgs: list[str] = []
    errors: list[str] = []
    for ev in events:
        role = str(ev.get("role", ev.get("type", ""))).lower()
        content = ev.get("content") or ev.get("text") or ev.get("message") or ""
        if isinstance(content, list):
            content = " ".join(
                str(part.get("text", "")) if isinstance(part, dict) else str(part)
                for part in content
            )
        text = " ".join(str(content).split()).strip()
        if not text:
            continue
        if role in ("user", "human", "input"):
            user_msgs.append(text)
        elif "error" in role or ev.get("is_error") or "fail" in text.lower():
            errors.append(text)

    if not user_msgs and not errors:
        return None
    inp = user_msgs[-1][:600] if user_msgs else "Reproduce failure from trace"
    err = errors[-1][:400] if errors else "Avoid the observed failure mode in the trace"
    return {
        "input": inp,
        "expected": f"Handle the request cleanly without reproducing: {err}",
        "rubric": "Succeeds on the user request without triggering the captured trace failure",
        "reason": "Extracted from JSONL failure trace",
    }


def extract_case_heuristic(raw: str) -> dict[str, str]:
    """Deterministically extract a dev eval case draft from JSON, JSONL, or plain-text trace."""
    stripped = raw.strip()
    if stripped.startswith("{"):
        try:
            obj = json.loads(stripped)
            if isinstance(obj, dict) and (obj.get("input") or obj.get("prompt")):
                return {
                    "input": str(obj.get("input") or obj.get("prompt")).strip()[:1000],
                    "expected": str(
                        obj.get("expected")
                        or obj.get("expected_behavior")
                        or "Handle the request accurately without the observed error"
                    ).strip()[:1000],
                    "rubric": str(
                        obj.get("rubric") or "Matches expected behavior accurately and concisely"
                    ).strip()[:500],
                    "reason": str(obj.get("reason") or "Extracted from JSON trace").strip()[:300],
                }
        except json.JSONDecodeError:
            jsonl_case = _extract_from_jsonl(stripped)
            if jsonl_case:
                return jsonl_case

    def _find_field(labels: tuple[str, ...]) -> str:
        pat = r"(?im)^(?:" + "|".join(labels) + r")\s*[:：]\s*(.+)$"
        m = re.search(pat, stripped)
        return m.group(1).strip() if m else ""

    inp = _find_field(("input", "prompt", "user", "request", "입력", "요청"))
    exp = _find_field(("expected", "want", "fix", "기대", "기대 결과"))
    err = _find_field(("error", "actual", "failure", "오류", "실패"))
    rubric = _find_field(("rubric", "기준", "채점 기준"))
    reason = _find_field(("reason", "cause", "원인", "이유"))

    if not inp:
        first_lines = [ln.strip() for ln in stripped.splitlines() if ln.strip()][:3]
        inp = " ".join(first_lines)[:600]
    if not exp:
        exp = (
            f"Avoid failure ({err[:300]}) and fulfill the request accurately"
            if err
            else "Fulfill the request accurately without reproducing the trace issue"
        )
    return {
        "input": inp,
        "expected": exp,
        "rubric": rubric or "Matches expected behavior accurately and concisely",
        "reason": reason or (f"Failure trace: {err[:200]}" if err else "Extracted from failure trace"),
    }


def parse_trace_extractor_json(raw: str) -> dict[str, str]:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z0-9_-]*\s*|\s*```$", "", text).strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise TraceError(f"Invalid extractor JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise TraceError("Extractor JSON must be an object")
    inp = str(data.get("input", "")).strip()
    exp = str(data.get("expected", "")).strip()
    if not inp or not exp:
        raise TraceError("Extractor JSON must include non-empty 'input' and 'expected'")
    return {
        "input": inp,
        "expected": exp,
        "rubric": str(data.get("rubric", "")).strip() or "Matches expected behavior accurately and concisely",
        "reason": str(data.get("reason", "")).strip() or "Extracted via CLI from failure trace",
    }
