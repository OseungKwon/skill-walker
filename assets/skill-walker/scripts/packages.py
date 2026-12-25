"""Explicit, hash-bound skill bundles. Never discover evals by walking a directory."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath

MANIFEST = 'walker-package.json'


def safe_name(name: str) -> str:
    if not isinstance(name, str) or not name or '\\' in name:
        raise ValueError('Invalid package path')
    p = PurePosixPath(name)
    if p.is_absolute() or '..' in p.parts or str(p) != name:
        raise ValueError(f'Invalid package path: {name}')
    if name != 'SKILL.md' and (p.parts[0] not in ('scripts', 'references') or len(p.parts) < 2):
        raise ValueError(f'Only SKILL.md, scripts/ and references/ are package inputs: {name}')
    return name


def bundle_files(entry: Path) -> dict[str, bytes]:
    manifest = entry.parent / MANIFEST
    if not manifest.is_file():
        return {entry.name: entry.read_bytes()}
    if manifest.is_symlink():
        raise ValueError('Package manifest must not be a symlink')
    data = json.loads(manifest.read_text(encoding='utf-8'))
    names = data.get('files') if isinstance(data, dict) else None
    if not isinstance(data, dict) or data.get('schema_version') != 1 or not isinstance(names, list) or not names or not all(isinstance(n, str) for n in names) or len(names) != len(set(names)):
        raise ValueError('Invalid package manifest')
    if entry.name != 'SKILL.md' or 'SKILL.md' not in names:
        raise ValueError('Package entry must be SKILL.md')
    result = {}
    for name in names:
        safe_name(name)
        path = entry.parent / name
        if path.is_symlink() or not path.resolve().is_relative_to(entry.parent.resolve()) or not path.is_file():
            raise ValueError(f'Invalid package file: {name}')
        result[name] = path.read_bytes()
    result[MANIFEST] = manifest.read_bytes()
    return result


def bundle_hashes(entry: Path) -> dict[str, str]:
    return {name: hashlib.sha256(content).hexdigest() for name, content in bundle_files(entry).items()}


def write_generated_bundle(raw: str, destination: Path) -> Path:
    data = json.loads(raw)
    files = data.get('files') if isinstance(data, dict) else None
    if not isinstance(data, dict) or data.get('schema_version') != 1 or not isinstance(files, dict) or 'SKILL.md' not in files:
        raise ValueError('Expected package JSON with schema_version=1 and files including SKILL.md')
    if len(files) > 64:
        raise ValueError('Package has too many files')
    for name, content in files.items():
        safe_name(name)
        if not isinstance(content, str) or not content.strip():
            raise ValueError('Package files must have nonempty text contents')
    if sum(len(v.encode()) for v in files.values()) > 1_000_000:
        raise ValueError('Package exceeds 1 MB')
    # Validate before writing. Caller uses a fresh temporary directory, then renames it.
    destination.mkdir(parents=True, exist_ok=False)
    for name, content in files.items():
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')
    (destination / MANIFEST).write_text(json.dumps({'schema_version': 1, 'files': sorted(files)}, indent=2)+'\n')
    return destination / 'SKILL.md'


def install_bundle(entry: Path, target: Path, backup: Path) -> None:
    """Preflight all paths, back up overwritten files, install with rollback on error."""
    import os
    import tempfile
    if target.name != 'SKILL.md':
        raise ValueError('Package promotion requires a SKILL.md Champion entry')
    files = bundle_files(entry)
    previous = bundle_files(target)
    names = set(files) | set(previous)
    before = {}
    for name in names:
        path = target.parent / name
        if path.is_symlink() or not path.resolve().is_relative_to(target.parent.resolve()):
            raise ValueError('Package destination escapes Champion directory')
        if path.exists() and not path.is_file():
            raise ValueError('Package destination is not a file')
        before[name] = path.read_bytes() if path.exists() else None
    backup.mkdir(parents=True, exist_ok=False)
    for name, content in before.items():
        if content is not None:
            dst = backup / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(content)
    (backup / 'restore.json').write_text(json.dumps({'remove_on_restore': [n for n,v in before.items() if v is None]}, indent=2))
    try:
        # Manifest is the final commit marker; each file replacement is atomic.
        for name in sorted(names, key=lambda n: n == MANIFEST):
            dst = target.parent / name
            if name not in files:
                dst.unlink(missing_ok=True)
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=dst.parent, delete=False) as stream:
                staged = Path(stream.name)
                stream.write(files[name])
            try:
                os.replace(staged, dst)
            finally:
                staged.unlink(missing_ok=True)
    except BaseException:
        for name, content in before.items():
            dst = target.parent / name
            if content is None:
                dst.unlink(missing_ok=True)
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(content)
        raise
