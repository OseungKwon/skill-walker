"""Content-addressed cache for skill-walker generation and judge results."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def bundle_digest(files: dict[str, bytes] | None) -> str:
    if not files:
        return "none"
    h = hashlib.sha256()
    for rel in sorted(files):
        h.update(rel.encode("utf-8"))
        h.update(b"\0")
        h.update(hashlib.sha256(files[rel]).digest())
        h.update(b"\0")
    return h.hexdigest()


def artifacts_digest(artifacts: dict[str, Any] | None) -> str:
    if not artifacts:
        return "none"
    h = hashlib.sha256()
    for name in sorted(artifacts):
        rec = artifacts[name]
        h.update(name.encode("utf-8"))
        h.update(b"\0")
        h.update(str(rec.get("sha256", "")).encode("utf-8"))
        h.update(b"\0")
    return h.hexdigest()


def make_gen_key(
    *,
    cli_name: str,
    model: str,
    effort: str,
    prompt: str,
    bundle_files_map: dict[str, bytes] | None,
    case_id: str,
    case_input: str,
) -> str:
    payload = {
        "v": 1,
        "cli": cli_name,
        "model": model,
        "effort": effort,
        "prompt_sha256": sha256_text(prompt),
        "bundle_sha256": bundle_digest(bundle_files_map),
        "case_id": case_id,
        "case_input_sha256": sha256_text(case_input),
    }
    return sha256_text(json.dumps(payload, sort_keys=True, separators=(",", ":")))


def make_judge_key(
    *,
    judge_cli: str,
    judge_model: str,
    judge_effort: str,
    output: str,
    expected: str,
    rubric: str,
    artifacts: dict[str, Any] | None,
) -> str:
    payload = {
        "v": 1,
        "judge_cli": judge_cli,
        "judge_model": judge_model,
        "judge_effort": judge_effort,
        "output_sha256": sha256_text(output),
        "expected_sha256": sha256_text(expected),
        "rubric_sha256": sha256_text(rubric),
        "artifacts_sha256": artifacts_digest(artifacts),
    }
    return sha256_text(json.dumps(payload, sort_keys=True, separators=(",", ":")))


def artifacts_valid(artifacts: dict[str, Any] | None) -> bool:
    if not artifacts:
        return True
    for rec in artifacts.values():
        if not isinstance(rec, dict):
            return False
        path_str = rec.get("path")
        expected_sha = rec.get("sha256")
        if not path_str or not expected_sha:
            return False
        p = Path(path_str)
        if not p.is_file():
            return False
        if hashlib.sha256(p.read_bytes()).hexdigest() != expected_sha:
            return False
    return True


def load_entry(cache_dir: Path, namespace: str, key: str, ttl_days: int = 14) -> dict[str, Any] | None:
    path = cache_dir / namespace / f"{key}.json"
    if not path.is_file():
        return None
    if ttl_days > 0:
        age_sec = time.time() - path.stat().st_mtime
        if age_sec > ttl_days * 86400:
            return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def save_entry(cache_dir: Path, namespace: str, key: str, value: dict[str, Any]) -> None:
    target = cache_dir / namespace / f"{key}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(f".{time.monotonic_ns()}.tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    tmp.replace(target)
