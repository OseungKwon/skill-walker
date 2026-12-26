"""Bound CLI lifetime/output and terminate its process group on budget failure."""
from __future__ import annotations

import json
import os
import selectors
import signal
import subprocess
import threading
import time


class BudgetExceeded(RuntimeError):
    pass


TOOL_TYPES = {'command_execution', 'mcp_tool_call', 'web_search', 'file_change',
              'image_generation', 'custom_tool_call', 'tool_call'}


def run_bounded(cmd, *, input=None, text=True, capture_output=True, cwd=None,
                env=None, timeout=120, check=False, budget=None):
    """Read both pipes incrementally. Token caps are checked when the CLI emits usage.

    No CLI can retract tokens already billed before a usage event. Missing counters
    remain unverified at the promotion gate rather than being guessed.
    """
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, cwd=cwd, env=env, start_new_session=True)
    def send_input():
        try:
            proc.stdin.write((input or '').encode('utf-8'))
            proc.stdin.close()
        except (BrokenPipeError, OSError):
            pass
    writer = threading.Thread(target=send_input, daemon=True)
    writer.start()
    sel = selectors.DefaultSelector()
    sel.register(proc.stdout, selectors.EVENT_READ, 'stdout')
    sel.register(proc.stderr, selectors.EVENT_READ, 'stderr')
    chunks = {'stdout': [], 'stderr': []}
    count = 0
    pending = b''
    tools = set()
    turns = 0
    totals = {'input_tokens': 0, 'output_tokens': 0}
    deadline = time.monotonic() + timeout
    try:
        while sel.get_map():
            if time.monotonic() >= deadline:
                raise subprocess.TimeoutExpired(cmd, timeout)
            for key, _ in sel.select(min(.1, max(0, deadline-time.monotonic()))):
                block = os.read(key.fileobj.fileno(), 65536)
                if not block:
                    sel.unregister(key.fileobj)
                    continue
                chunks[key.data].append(block)
                count += len(block)
                if count > 8_000_000:
                    raise BudgetExceeded('CLI transcript exceeds 8 MB')
                if key.data != 'stdout' or budget is None:
                    continue
                pending += block
                while b'\n' in pending:
                    line, pending = pending.split(b'\n', 1)
                    try:
                        event = json.loads(line)
                    except (ValueError, UnicodeError):
                        continue
                    if not isinstance(event, dict):
                        continue
                    if event.get('type') == 'assistant' and isinstance(event.get('message'), dict):
                        for content in event['message'].get('content', []):
                            if isinstance(content, dict) and content.get('type') in ('tool_use', 'server_tool_use') and isinstance(content.get('id'), str):
                                tools.add(content['id'])
                                if len(tools) > budget.max_tool_calls:
                                    raise BudgetExceeded('Tool-call budget exceeded')
                    item = event.get('item')
                    if isinstance(item, dict) and item.get('type') in TOOL_TYPES and event.get('type') in ('item.started', 'item.completed'):
                        tools.add(item.get('id', str(len(tools))))
                        if len(tools) > budget.max_tool_calls:
                            raise BudgetExceeded('Tool-call budget exceeded')
                    if event.get('type') in ('turn.completed', 'result'):
                        turns += 1
                        if turns > budget.max_model_calls:
                            raise BudgetExceeded('CLI-turn budget exceeded')
                    usage = event.get('usage')
                    if event.get('type') in ('turn.completed', 'result') and isinstance(usage, dict):
                        for field in totals:
                            value = usage.get(field)
                            if type(value) is int:
                                totals[field] += value
                                if totals[field] > getattr(budget, 'max_'+field):
                                    raise BudgetExceeded(f'{field} budget exceeded')
        remaining = deadline-time.monotonic()
        if remaining <= 0:
            raise subprocess.TimeoutExpired(cmd, timeout)
        proc.wait(timeout=remaining)
    except BaseException:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()
        raise
    finally:
        sel.close()
        proc.stdout.close()
        proc.stderr.close()
        writer.join(timeout=1)
    return subprocess.CompletedProcess(cmd, proc.returncode,
                                       b''.join(chunks['stdout']).decode('utf-8', 'replace'),
                                       b''.join(chunks['stderr']).decode('utf-8', 'replace'))
