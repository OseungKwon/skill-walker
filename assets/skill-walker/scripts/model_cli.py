"""Run isolated model CLIs and decode their responses and usage."""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import time
from accounting import decode_stream, to_float as _to_float, to_int as _to_int
from arena_evaluation import VALID_EFFORTS
from budgets import Budget
from execution import BudgetExceeded, TOOL_TYPES, run_bounded
from pathlib import Path
from typing import Any


def _estimate_usage_from_chars(prompt: str, output: str) -> dict[str, Any]:
    return {
        "input_tokens": max(1, round(len(prompt) / 3.5)),
        "cached_tokens": 0,
        "output_tokens": max(1, round(len(output) / 3.5)),
        "cost_usd": 0.0,
        "estimated": True,
        "model": "",
    }


def _extract_usage_dict(obj: dict[str, Any], prompt: str, output: str) -> dict[str, Any]:
    usage_obj = obj.get("usage") or obj.get("tokenUsage") or obj.get("token_usage")
    model_name = str(obj.get("model", "") or obj.get("model_name", ""))
    direct_cost = _to_float(obj.get("total_cost_usd") or obj.get("cost_usd") or obj.get("cost") or 0.0)
    if isinstance(usage_obj, dict):
        in_tok = _to_int(usage_obj.get("input_tokens") or usage_obj.get("prompt_tokens") or usage_obj.get("inputTokens"))
        cached_tok = _to_int(
            usage_obj.get("cached_input_tokens")
            or usage_obj.get("cache_read_input_tokens")
            or usage_obj.get("cached_tokens")
            or usage_obj.get("cachedInputTokens")
        )
        out_tok = _to_int(usage_obj.get("output_tokens") or usage_obj.get("completion_tokens") or usage_obj.get("outputTokens"))
        if in_tok > 0 or out_tok > 0:
            return {
                "input_tokens": in_tok,
                "cached_tokens": cached_tok,
                "output_tokens": out_tok,
                "cost_usd": direct_cost,
                "estimated": False,
                "model": model_name,
            }
    est = _estimate_usage_from_chars(prompt, output)
    if direct_cost > 0:
        est["cost_usd"] = direct_cost
    if model_name:
        est["model"] = model_name
    return est


def _symlink_if_exists(src: Path, dst: Path) -> None:
    if src.exists() and not dst.exists() and not dst.is_symlink():
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.symlink_to(src)


def _build_isolated_env(real_home: Path, tmp_home: Path) -> dict[str, str]:
    """Create a temporary HOME with empty skill dirs while preserving CLI auth."""
    (tmp_home / ".agents" / "skills").mkdir(parents=True, exist_ok=True)
    (tmp_home / ".claude" / "skills").mkdir(parents=True, exist_ok=True)
    (tmp_home / ".codex").mkdir(parents=True, exist_ok=True)
    (tmp_home / ".gemini").mkdir(parents=True, exist_ok=True)

    # Codex: link auth files only (no config.toml, skills/, or AGENTS.md)
    for fname in ("auth.json", "credentials.json"):
        _symlink_if_exists(real_home / ".codex" / fname, tmp_home / ".codex" / fname)

    # Gemini-compatible auth only; never link Antigravity app state or settings
    for item in ("oauth_creds.json", "google_accounts.json"):
        _symlink_if_exists(real_home / ".gemini" / item, tmp_home / ".gemini" / item)

    # Claude: link credentials only (no skills/ or CLAUDE.md)
    for fname in (".credentials.json", "credentials.json"):
        _symlink_if_exists(real_home / ".claude" / fname, tmp_home / ".claude" / fname)

    env = dict(os.environ)
    env["HOME"] = str(tmp_home)
    env["CODEX_HOME"] = str(tmp_home / ".codex")
    return env


def _run_cli_prompt(
    cli_name: str,
    prompt: str,
    timeout: int = 120,
    isolated: bool = False,
    model: str = "",
    effort: str = "",
    workspace_files: dict[str, bytes] | None = None,
    artifact_dir: Path | None = None,
    evaluation: bool = False,
    allow_tools: bool = True,
    budget: Budget | None = None,
) -> tuple[str, float, dict[str, Any]]:
    """Run a single headless prompt via a local authenticated AI CLI and capture token usage."""
    effort = (effort or "").strip().lower()
    if effort and effort not in VALID_EFFORTS:
        raise ValueError(f"Unsupported reasoning effort: {effort!r} (expected one of {', '.join(VALID_EFFORTS)})")
    effective_prompt = (
        prompt
        if allow_tools
        else "Do NOT call any tools, shell commands, or file operations. Answer directly using only the prompt.\n\n" + prompt
    )
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as tmp_cwd, tempfile.TemporaryDirectory() as tmp_home:
        run_cwd = tmp_cwd if isolated else None
        # Antigravity (agy) uses official session flags (--disable-slash-commands,
        # --no-server, --sandbox, --settings) while keeping real HOME so it can
        # read its own login state without touching internal app credentials.
        run_env = _build_isolated_env(Path.home(), Path(tmp_home)) if (isolated and cli_name != "antigravity") else None
        for name, content in (workspace_files or {}).items():
            target = Path(tmp_cwd) / name
            if not target.resolve().is_relative_to(Path(tmp_cwd).resolve()):
                raise ValueError("Workspace path escapes temporary directory")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)

        def finish(text, elapsed, usage):
            artifacts = {}
            if artifact_dir is not None:
                for path in Path(tmp_cwd).rglob("*"):
                    if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(Path(tmp_cwd).resolve()):
                        continue
                    name = path.relative_to(tmp_cwd).as_posix()
                    if name in (workspace_files or {}):
                        continue
                    # Bound collected artifact size; large results are not silently accepted.
                    if path.stat().st_size > 10_000_000:
                        raise ValueError("Artifact exceeds 10 MB")
                    if len(artifacts) >= 128:
                        raise ValueError("More than 128 artifacts")
                    content = path.read_bytes()
                    if sum(v['size'] for v in artifacts.values()) + len(content) > 20_000_000:
                        raise ValueError("Artifacts exceed 20 MB")
                    dst = artifact_dir / name
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_bytes(content)
                    artifacts[name] = {"path": str(dst), "sha256": hashlib.sha256(content).hexdigest(), "size": len(content)}
            usage["artifacts"] = artifacts
            return text, elapsed, usage

        if cli_name == "claude":
            cmd = ["claude", "-p", "--output-format", "stream-json", "--verbose"]
            if isolated:
                cmd.extend(["--safe-mode", "--strict-mcp-config", "--setting-sources", "", "--no-session-persistence"])
                if not allow_tools:
                    cmd.extend(["--tools", "", "--permission-mode", "dontAsk"])
                elif not evaluation:
                    cmd.extend(["--tools", "Read,Glob,Grep", "--permission-mode", "dontAsk"])
            if model:
                cmd.extend(["--model", model])
            if effort:
                cmd.extend(["--effort", effort])
            proc = run_bounded(
                cmd,
                input=effective_prompt,
                text=True,
                capture_output=True,
                cwd=run_cwd,
                env=run_env,
                timeout=timeout,
                check=False,
                budget=budget,
            )
            elapsed = time.monotonic() - start
            if proc.returncode != 0:
                err = (proc.stderr or proc.stdout).strip()
                raise RuntimeError(f"claude failed (exit {proc.returncode}): {err}")
            raw_out = proc.stdout.strip()
            streamed = decode_stream(raw_out)
            parsed = streamed[0] if streamed else _extract_json_object(raw_out)
            if parsed is not None:
                if parsed.get("is_error") is True:
                    raise RuntimeError("CLI returned an error result")
                text = str(parsed.get("result") or parsed.get("text") or raw_out).strip()
                usage = _extract_usage_dict(parsed, prompt, text)
                if streamed:
                    usage.update(streamed[1])
                return finish(text, elapsed, usage)
            return finish(raw_out, elapsed, _estimate_usage_from_chars(prompt, raw_out))

        if cli_name == "codex":
            with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as tmp:
                out_path = Path(tmp.name)
            try:
                cmd = [
                    "codex",
                    "exec",
                    "--skip-git-repo-check",
                    "--ephemeral",
                    "--sandbox",
                    "workspace-write" if (evaluation and allow_tools) else "read-only",
                    "--json",
                ]
                if model:
                    cmd.extend(["-m", model])
                if effort:
                    cmd.extend(["-c", f"model_reasoning_effort={effort}"])
                if isolated:
                    cmd.extend(["--ignore-user-config", "--ignore-rules", "--no-subagents"])
                cmd.extend(["-o", str(out_path), "-"])
                proc = run_bounded(
                    cmd,
                    input=effective_prompt,
                    text=True,
                    capture_output=True,
                    cwd=run_cwd,
                    env=run_env,
                    timeout=timeout,
                    check=False,
                    budget=budget,
                )
                elapsed = time.monotonic() - start
                if proc.returncode != 0:
                    err = (proc.stderr or proc.stdout).strip()
                    raise RuntimeError(f"codex failed (exit {proc.returncode}): {err}")
                if out_path.exists() and out_path.stat().st_size > (budget.max_output_bytes if budget else 8_000_000):
                    raise BudgetExceeded("Final output exceeds byte budget")
                text = out_path.read_text(encoding="utf-8").strip() if out_path.exists() else ""
                if not text:
                    text = proc.stdout.strip()
                usage = _estimate_usage_from_chars(prompt, text)
                detected_model = model
                tool_ids = set()
                completed_turns = 0
                token_totals = {"input_tokens": 0, "cached_tokens": 0, "output_tokens": 0}
                for line in proc.stdout.splitlines():
                    line = line.strip()
                    if not line.startswith("{"):
                        continue
                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if not isinstance(event, dict):
                        continue
                    if not detected_model and isinstance(event.get("model"), str):
                        detected_model = event["model"]
                    item = event.get("item", {})
                    if event.get("type") == "item.completed" and isinstance(item, dict) and item.get("type") in TOOL_TYPES:
                        tool_ids.add(item.get("id", str(len(tool_ids))))
                    if event.get("type") == "turn.completed":
                        completed_turns += 1
                    ev_usage = event.get("usage")
                    if isinstance(ev_usage, dict):
                        in_tok = _to_int(ev_usage.get("input_tokens"))
                        cached_tok = _to_int(ev_usage.get("cached_input_tokens"))
                        out_tok = _to_int(ev_usage.get("output_tokens"))
                        if in_tok > 0 or out_tok > 0:
                            token_totals["input_tokens"] += in_tok
                            token_totals["cached_tokens"] += cached_tok
                            token_totals["output_tokens"] += out_tok
                            usage = {
                                "input_tokens": token_totals["input_tokens"],
                                "cached_tokens": token_totals["cached_tokens"],
                                "output_tokens": token_totals["output_tokens"],
                                "cost_usd": 0.0,
                                "estimated": False,
                                "model": detected_model,
                            }
                if completed_turns:
                    usage.update(tool_calls=len(tool_ids), model_calls=completed_turns)
                if detected_model and not usage.get("model"):
                    usage["model"] = detected_model
                return finish(text, elapsed, usage)
            finally:
                if out_path.exists():
                    out_path.unlink()

        if cli_name == "antigravity":
            cmd = [
                "agy",
                "--disable-slash-commands",
                "--output-format",
                "stream-json",
            ]
            if model:
                cmd.extend(["--model", model])
            if effort:
                cmd.extend(["--effort", effort])
            if isolated:
                cmd.extend(["--no-server", "--sandbox", "--settings", "{}"])
                if not evaluation or not allow_tools:
                    cmd.extend(["--mode", "plan"])
            cmd.append(f"-p={effective_prompt}")
            proc = run_bounded(
                cmd,
                text=True,
                capture_output=True,
                cwd=run_cwd,
                env=run_env,
                timeout=timeout,
                check=False,
                budget=budget,
            )
            elapsed = time.monotonic() - start
            if proc.returncode != 0:
                err = (proc.stderr or proc.stdout).strip()
                raise RuntimeError(f"antigravity (agy) failed (exit {proc.returncode}): {err}")
            raw_out = proc.stdout.strip()
            streamed = decode_stream(raw_out)
            parsed = streamed[0] if streamed else _extract_json_object(raw_out)
            if parsed is not None:
                if parsed.get("is_error") is True:
                    raise RuntimeError("CLI returned an error result")
                text = str(
                    parsed.get("result")
                    or parsed.get("response")
                    or parsed.get("text")
                    or parsed.get("output")
                    or parsed.get("content")
                    or raw_out
                ).strip()
                usage = _extract_usage_dict(parsed, prompt, text)
                if streamed:
                    usage.update(streamed[1])
                return finish(text, elapsed, usage)
            return finish(raw_out, elapsed, _estimate_usage_from_chars(prompt, raw_out))

    raise ValueError(f"Unsupported CLI backend: {cli_name}")


def _extract_json_object(text: str) -> dict[str, Any] | None:
    text = text.strip()
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if match:
        try:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            return None
    return None
