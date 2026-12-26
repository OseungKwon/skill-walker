"""Accounting for Claude-compatible and Antigravity (agy) JSONL CLI transcripts.

Unknown/missing transcript structure never implies zero tools. Tool-use IDs are
unique across repeated assistant messages. A result completes one CLI request;
its num_turns (internal agent loop count) is not comparable to a Codex CLI turn.
"""
from __future__ import annotations
import json


def _decode_agy_stream(events: list[dict]):
    finals = [
        event["result"]
        for event in events
        if event.get("event") == "result" and isinstance(event.get("result"), dict)
    ]
    if not finals:
        return None
    result = finals[-1]
    status = str(result.get("status", "")).upper()
    if status and status not in ("SUCCESS", "OK"):
        result = dict(result, is_error=True)
    initialized = any(event.get("event") == "init" for event in events)
    steps = [
        event["step_update"]
        for event in events
        if event.get("event") == "step_update" and isinstance(event.get("step_update"), dict)
    ]
    known_non_tool = {"user_input", "agent_response"}
    trace_valid = initialized and bool(steps) and all(
        step.get("step_type") in known_non_tool for step in steps
    )
    usage = result.get("usage")
    counters = {}
    if trace_valid and isinstance(usage, dict):
        counters = {"tool_calls": 0, "model_calls": len(finals)}
    return result, counters


def decode_stream(raw: str):
    events = []
    for line in raw.splitlines():
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict):
            events.append(obj)
    finals = [event for event in events if event.get('type') == 'result']
    if not finals:
        return _decode_agy_stream(events)
    result = finals[-1]
    usage = result.get('usage')
    # Fail closed if any of the normal init / message / final boundaries are absent.
    initialized = any(e.get('type') == 'system' and e.get('subtype') == 'init' for e in events)
    assistants = [e for e in events if e.get('type') == 'assistant' and isinstance(e.get('message'), dict)]
    tools = set()
    trace_valid = initialized and bool(assistants)
    for event in assistants:
        content = event['message'].get('content')
        if not isinstance(content, list):
            trace_valid = False
            continue
        for item in content:
            if not isinstance(item, dict):
                trace_valid = False
                continue
            if item.get('type') in ('tool_use', 'server_tool_use'):
                if not isinstance(item.get('id'), str):
                    trace_valid = False
                else:
                    tools.add(item['id'])
    counters = {}
    if trace_valid and isinstance(usage, dict):
        counters = {'tool_calls':len(tools), 'model_calls':len(finals)}
    return result, counters
