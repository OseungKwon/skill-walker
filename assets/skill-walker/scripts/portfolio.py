"""Auto-discovery and portfolio-level diagnostics for skill-walker.

Standard library only. Scans local skill directories to find unregistered or
missing-source skills, detects cross-skill trigger collisions (EN/KO aware),
and measures always-on metadata / body context budgets.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import math
import os
import re
import time
from pathlib import Path
from typing import Any

DEFAULT_USAGE_DAYS = 30
DEFAULT_USAGE_SOURCES: tuple[tuple[str, str, str], ...] = (
    ("Antigravity", "~/.gemini/antigravity/brain", "antigravity"),
    ("Claude", "~/.claude/projects", "rglob_jsonl"),
    ("Codex", "~/.codex/sessions", "rglob_jsonl"),
)
_SKILL_PATH_USAGE_RE = re.compile(r"/skills/([a-z0-9][a-z0-9_-]*)/SKILL\.md")
_SKILL_TOOL_USAGE_RE = re.compile(r'"skill"\s*:\s*"([a-z0-9][a-z0-9_-]*)"')
_MAX_SKILLS_PER_LINE = 3  # Skip system-prompt catalog lines listing many skills at once

DEFAULT_DISCOVER_DIRS: tuple[str, ...] = (
    "~/.agents/skills",
    "~/.claude/skills",
    "~/.codex/skills",
    "~/.gemini/skills",
    "~/.cursor/rules",
)
PROJECT_DISCOVER_DIRS: tuple[str, ...] = (
    ".agents/skills",
    ".claude/skills",
    ".codex/skills",
    ".cursor/rules",
)

# Thresholds for context budget & bloat warnings
BLOAT_BODY_LINES = 250
BLOAT_BODY_TOKENS = 2500
BLOAT_DESC_CHARS = 350
COLLISION_HIGH_THRESHOLD = 0.36
COLLISION_MEDIUM_THRESHOLD = 0.22

# Minimal EN/KO concept normalization so cross-lingual pairs (e.g. EN skill-creator vs KO skill-walker) match accurately
_CONCEPT_NORMALIZE: dict[str, str] = {
    # Skills / meta
    "skills": "skill",
    "스킬": "skill",
    "에이전트": "agent",
    "agents": "agent",
    "하네스": "harness",
    "프롬프트": "prompt",
    "prompts": "prompt",
    "규칙": "rule",
    "룰": "rule",
    "rules": "rule",
    # Lifecycle / eval / improve
    "improving": "improve",
    "improved": "improve",
    "improvement": "improve",
    "개선": "improve",
    "개선안": "improve",
    "점진": "improve",
    "evals": "eval",
    "eval": "eval",
    "evaluate": "eval",
    "evaluation": "eval",
    "benchmark": "eval",
    "benchmarks": "eval",
    "평가": "eval",
    "평가셋": "eval",
    "검증": "verify",
    "반영": "verify",
    "optimize": "optimize",
    "optimizing": "optimize",
    "optimization": "optimize",
    "최적화": "optimize",
    "리팩토링": "refactor",
    "재설계": "redesign",
    "redesigning": "redesign",
    "modify": "edit",
    "modifying": "edit",
    "수정": "edit",
    "점검": "audit",
    "진단": "audit",
    "auditing": "audit",
    "critique": "audit",
    "은퇴": "retire",
    "노후화": "stale",
    "압축": "compress",
    "다이어트": "compress",
    # UI / frontend / design
    "interfaces": "ui",
    "interface": "ui",
    "frontend": "frontend",
    "front-end": "frontend",
    "프론트엔드": "frontend",
    "디자인": "design",
    "designing": "design",
    "designed": "design",
    "aesthetic": "design",
    "aesthetics": "design",
    "visual": "visual",
    "시각": "visual",
    "components": "component",
    "component": "component",
    "컴포넌트": "component",
    "typography": "typography",
    "타이포그래피": "typography",
    "layout": "layout",
    "레이아웃": "layout",
    "landing": "landing",
    "dashboards": "dashboard",
    "dashboard": "dashboard",
    "websites": "web",
    "website": "web",
    "screens": "ui",
    "screen": "ui",
    "styling": "style",
    "styles": "style",
    "css": "css",
    "html": "html",
    "react": "react",
    # Diagrams / architecture
    "diagrams": "diagram",
    "diagram": "diagram",
    "다이어그램": "diagram",
    "architecture": "architecture",
    "아키텍처": "architecture",
    "infra": "infra",
    "인프라": "infra",
    "topology": "topology",
    "stack": "stack",
    # Git / commit
    "commits": "commit",
    "commit": "commit",
    "커밋": "commit",
    "rebase": "git",
    "amend": "git",
    "git": "git",
    # Coding / interview / writing
    "interview": "interview",
    "면접": "interview",
    "기술면접": "interview",
    "coding": "coding",
    "코딩": "coding",
    "코테": "coding",
    "알고리즘": "algorithm",
    "algorithm": "algorithm",
    "라이브코딩": "livecoding",
    "문서": "doc",
    "docs": "doc",
    "글쓰기": "writing",
    "writing": "writing",
    "번역": "translate",
    "테스트": "test",
    "tests": "test",
    "testing": "test",
    "디버깅": "debug",
    "debugging": "debug",
}

_STOPWORDS: set[str] = {
    # English generic words
    "a", "an", "the", "and", "or", "but", "for", "of", "to", "in", "on", "at", "by", "as",
    "with", "from", "into", "about", "over", "after", "before", "between", "through",
    "is", "are", "was", "were", "be", "been", "being", "have", "has", "had", "do", "does",
    "can", "could", "will", "would", "should", "may", "might", "must", "shall",
    "this", "that", "these", "those", "it", "its", "they", "them", "their", "you", "your",
    "user", "users", "when", "where", "what", "how", "why", "which", "who",
    "use", "used", "using", "uses", "want", "wants", "need", "needs", "help", "helps",
    "make", "making", "made", "create", "creating", "new", "existing", "other", "more",
    "all", "any", "each", "also", "only", "just", "not", "no", "dont", "don", "never",
    "based", "such", "like", "than", "then", "very", "well", "better", "best", "good",
    "run", "running", "work", "working", "tasks", "task", "tool", "tools", "file", "files",
    "code", "project", "system", "guide", "guidance", "build", "building", "from", "scratch",
    "etc", "eg", "ie", "via", "per",
    # Korean generic words / particles
    "사용", "사용한다", "사용하지", "않는다", "한다", "하는", "하고", "하며", "하여", "한다",
    "위해", "위한", "대한", "통해", "기반", "경우", "때", "때만", "시", "및", "또는", "등",
    "수", "것", "있는", "없는", "직접", "호출", "요청", "일반", "단순", "작업", "도구",
    "메타", "제안", "만들", "만든", "작성", "생성", "처리", "수행", "관련", "전체", "기본",
    "사용자", "사용자가", "우선", "반드시", "먼저", "읽는다", "금지", "자동", "트리거",
}

_NEGATIVE_BOUNDARY_RE = re.compile(
    r"(사용하지\s*않|트리거\s*금지|적용하지\s*않|대상\s*외|not\s+for|do\s+not\s+use|don't\s+use|don’t\s+use|avoid\s+using|never\s+use)",
    re.IGNORECASE,
)


def parse_skill_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Parse simple YAML frontmatter (name, description, etc.) from a SKILL.md string."""
    stripped = text.lstrip("\ufeff")
    if not stripped.startswith("---"):
        return {}, stripped

    lines = stripped.splitlines()
    end_idx = -1
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx == -1:
        return {}, stripped

    fm_lines = lines[1:end_idx]
    body = "\n".join(lines[end_idx + 1 :]).lstrip("\n")
    data: dict[str, str] = {}

    i = 0
    while i < len(fm_lines):
        line = fm_lines[i]
        m = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", line)
        if not m:
            i += 1
            continue
        key = m.group(1).strip().lower()
        val = m.group(2).strip()
        if val in (">", "|", ">-", "|-"):
            block: list[str] = []
            i += 1
            while i < len(fm_lines) and (fm_lines[i].startswith((" ", "\t")) or not fm_lines[i].strip()):
                block.append(fm_lines[i].strip())
                i += 1
            data[key] = " ".join(part for part in block if part).strip()
            continue
        if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
            val = val[1:-1]
        data[key] = val.strip()
        i += 1

    return data, body


def estimate_tokens(text: str) -> int:
    """Estimate token count for mixed Korean/English markdown without external deps."""
    if not text:
        return 0
    ko_chars = sum(1 for ch in text if "\uac00" <= ch <= "\ud7a3" or "\u3130" <= ch <= "\u318f")
    other_chars = len(text) - ko_chars
    # Korean syllables average ~0.65-0.8 tokens in modern BPE tokenizers; English/code ~0.25 tokens/char
    return max(1, int(math.ceil(ko_chars * 0.7 + other_chars * 0.25)))


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9_-]+", "-", name.strip().lower()).strip("-_")
    if not slug or not re.match(r"^[a-z0-9]", slug):
        slug = f"skill-{slug}" if slug else "skill"
    return slug


def _resolve_path_str(raw: str) -> str:
    if not raw:
        return ""
    try:
        return str(Path(raw).expanduser().resolve())
    except OSError:
        return str(Path(raw).expanduser())


def _dir_bundle_stats(skill_file: Path) -> tuple[int, int]:
    """Return (file_count, total_bytes) for the skill directory."""
    parent = skill_file.parent
    count = 0
    total_bytes = 0
    try:
        for p in parent.rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts and ".git" not in p.parts:
                count += 1
                try:
                    total_bytes += p.stat().st_size
                except OSError:
                    pass
    except OSError:
        pass
    return count, total_bytes


def _extract_terms(name: str, description: str) -> set[str]:
    """Extract normalized domain concepts from skill name + description."""
    raw = f"{name.replace('-', ' ').replace('_', ' ')} {description}"
    # Remove negative boundary clauses so "do not use for X" or "X에는 사용하지 않는다" don't create false collisions
    cleaned = re.sub(
        r"(?:not\s+for|do\s+not\s+use\s+for|don't\s+use\s+for|don’t\s+use\s+for)[^.\n]*",
        " ",
        raw,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        r"[^.\n]*(?:사용하지\s*않는다|적용하지\s*않는다|트리거\s*금지|대상\s*외)[^.\n]*",
        " ",
        cleaned,
    )
    tokens = re.findall(r"[A-Za-z][A-Za-z0-9+#-]{1,}|[가-힣]{2,}", cleaned)
    concepts: set[str] = set()
    for tok in tokens:
        low = tok.lower().strip("-")
        if not low or low in _STOPWORDS:
            continue
        # Handle Korean particles attached to stems (e.g. "스킬의" -> "스킬", "프롬프트를" -> "프롬프트")
        if re.match(r"^[가-힣]+$", low):
            matched_ko = False
            for ko_key, norm in _CONCEPT_NORMALIZE.items():
                if re.match(r"^[가-힣]+$", ko_key) and (low == ko_key or low.startswith(ko_key)):
                    concepts.add(norm)
                    matched_ko = True
            if matched_ko:
                continue
            # Strip common trailing Korean particles
            stem = re.sub(r"(에서|으로|에게|부터|까지|처럼|보다|의|을|를|은|는|이|가|에|와|과|도|로|만)$", "", low)
            if len(stem) >= 2 and stem not in _STOPWORDS:
                concepts.add(_CONCEPT_NORMALIZE.get(stem, stem))
            continue

        norm = _CONCEPT_NORMALIZE.get(low, low)
        if norm not in _STOPWORDS and len(norm) >= 2:
            concepts.add(norm)
            # Also split hyphenated English words (e.g., "front-end", "cloud-architecture")
            if "-" in low:
                for sub in low.split("-"):
                    sub_norm = _CONCEPT_NORMALIZE.get(sub, sub)
                    if len(sub_norm) >= 2 and sub_norm not in _STOPWORDS:
                        concepts.add(sub_norm)
    return concepts


def discover_skills(
    search_dirs: list[str] | tuple[str, ...] | None,
    registered_assets: list[dict[str, Any]],
) -> dict[str, Any]:
    """Scan local skill directories and reconcile them with registered assets."""
    dirs_to_scan = list(search_dirs) if search_dirs else list(DEFAULT_DISCOVER_DIRS)

    reg_by_name: dict[str, dict[str, Any]] = {}
    reg_by_resolved: dict[str, dict[str, Any]] = {}
    for asset in registered_assets:
        aname = str(asset.get("name") or "").strip()
        src = str(asset.get("source_path") or "").strip()
        if aname:
            reg_by_name[aname] = asset
        if src:
            reg_by_resolved[_resolve_path_str(src)] = asset

    seen_resolved: set[str] = set()
    seen_by_name: dict[str, dict[str, Any]] = {}
    scanned_dirs: list[str] = []
    skills: list[dict[str, Any]] = []
    duplicate_copies: list[dict[str, Any]] = []
    matched_reg_names: set[str] = set()

    for raw_dir in dirs_to_scan:
        root = Path(raw_dir).expanduser()
        try:
            if not root.is_dir():
                continue
            entries = sorted(root.iterdir(), key=lambda p: p.name.lower())
        except OSError:
            continue
        scanned_dirs.append(str(root))
        for entry in entries:
            if entry.name.startswith((".", "_")):
                continue
            item_kind = "skill"
            skill_md = entry / "SKILL.md"
            try:
                if skill_md.is_file():
                    pass
                elif (
                    root.name == "rules"
                    and entry.is_file()
                    and entry.suffix.lower() in (".mdc", ".md")
                ):
                    skill_md = entry
                    item_kind = "rule"
                else:
                    continue
            except OSError:
                continue
            resolved = _resolve_path_str(str(skill_md))
            if resolved in seen_resolved:
                continue
            seen_resolved.add(resolved)

            try:
                text = skill_md.read_text(encoding="utf-8")
            except OSError:
                continue

            fm, body = parse_skill_frontmatter(text)
            fallback_name = entry.stem if item_kind == "rule" else entry.name
            raw_name = fm.get("name") or fallback_name
            slug = _slugify(raw_name)
            description = fm.get("description") or ""
            if not description:
                # Fallback to first non-heading non-empty line
                for ln in body.splitlines():
                    s = ln.strip()
                    if s and not s.startswith("#"):
                        description = s[:200]
                        break

            reg_match = reg_by_resolved.get(resolved) or reg_by_name.get(slug) or reg_by_name.get(entry.name)
            status = "registered" if reg_match else "unregistered"
            display_name = str(reg_match["name"]) if reg_match else slug
            if reg_match:
                matched_reg_names.add(display_name)

            # Prefer portable ~/... path when inside user's home directory
            try:
                rel_home = skill_md.relative_to(Path.home())
                portable_src = f"~/{rel_home.as_posix()}"
            except ValueError:
                portable_src = str(skill_md)

            content_sha = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
            if display_name in seen_by_name:
                primary = seen_by_name[display_name]
                duplicate_copies.append(
                    {
                        "name": display_name,
                        "primary_path": primary["source_path"],
                        "duplicate_path": portable_src,
                        "content_differs": primary.get("content_sha") != content_sha,
                        "primary_tokens": primary["body_tokens"],
                        "duplicate_tokens": estimate_tokens(text),
                    }
                )
                continue

            lines_count = len(text.splitlines())
            body_tokens = estimate_tokens(text)
            desc_tokens = estimate_tokens(f"{display_name}: {description}")
            file_count, bundle_bytes = _dir_bundle_stats(skill_md)

            rec = {
                "name": display_name,
                "slug": slug,
                "kind": item_kind,
                "description": description,
                "source_path": portable_src,
                "resolved_path": resolved,
                "content_sha": content_sha,
                "status": status,
                "lines": lines_count,
                "bytes": len(text.encode("utf-8")),
                "body_tokens": body_tokens,
                "desc_tokens": desc_tokens,
                "desc_chars": len(description),
                "has_negative_boundary": bool(_NEGATIVE_BOUNDARY_RE.search(description)),
                "bundle_files": file_count,
                "bundle_bytes": bundle_bytes,
            }
            seen_by_name[display_name] = rec
            skills.append(rec)

    # Include registered assets located outside scanned dirs (or whose source file disappeared)
    missing_sources: list[dict[str, Any]] = []
    unreadable_sources: list[dict[str, Any]] = []
    for asset in registered_assets:
        aname = str(asset.get("name") or "").strip()
        if not aname or aname in matched_reg_names:
            continue
        src = str(asset.get("source_path") or "").strip()
        resolved = _resolve_path_str(src) if src else ""
        src_path = Path(resolved) if resolved else None
        exists = False
        unreadable = False
        if src_path:
            try:
                exists = src_path.is_file()
            except PermissionError:
                unreadable = True
            except OSError:
                exists = False

        text = ""
        description = str(asset.get("description") or "").strip()
        if exists and src_path:
            try:
                text = src_path.read_text(encoding="utf-8")
                fm, _ = parse_skill_frontmatter(text)
                if fm.get("description"):
                    description = fm["description"]
            except PermissionError:
                unreadable = True
                exists = False
            except OSError:
                exists = False

        status = "registered" if exists else ("unreadable_source" if unreadable else "missing_source")
        lines_count = len(text.splitlines()) if text else 0
        body_tokens = estimate_tokens(text) if text else 0
        desc_tokens = estimate_tokens(f"{aname}: {description}")
        file_count, bundle_bytes = _dir_bundle_stats(src_path) if (exists and src_path) else (0, 0)

        rec = {
            "name": aname,
            "slug": _slugify(aname),
            "kind": str(asset.get("kind") or "skill"),
            "description": description,
            "source_path": src,
            "resolved_path": resolved,
            "status": status,
            "lines": lines_count,
            "bytes": len(text.encode("utf-8")) if text else 0,
            "body_tokens": body_tokens,
            "desc_tokens": desc_tokens,
            "desc_chars": len(description),
            "has_negative_boundary": bool(_NEGATIVE_BOUNDARY_RE.search(description)),
            "bundle_files": file_count,
            "bundle_bytes": bundle_bytes,
        }
        skills.append(rec)
        if status == "missing_source":
            missing_sources.append(rec)
        elif status == "unreadable_source":
            unreadable_sources.append(rec)

    skills.sort(key=lambda s: str(s["name"]).lower())
    unregistered = [s for s in skills if s["status"] == "unregistered"]

    return {
        "scanned_dirs": scanned_dirs,
        "skills": skills,
        "unregistered": unregistered,
        "missing_sources": missing_sources,
        "unreadable_sources": unreadable_sources,
        "duplicate_copies": duplicate_copies,
    }


def analyze_portfolio(
    search_dirs: list[str] | tuple[str, ...] | None,
    registered_assets: list[dict[str, Any]],
) -> dict[str, Any]:
    """Run full portfolio-level diagnostics: discovery, trigger collisions, and context budget."""
    disc = discover_skills(search_dirs, registered_assets)
    skills: list[dict[str, Any]] = disc["skills"]

    # 1. Cross-skill trigger collision detection
    term_map: dict[str, set[str]] = {
        s["name"]: _extract_terms(s["name"], s["description"])
        for s in skills
        if s["status"] != "missing_source"
    }
    skill_by_name = {s["name"]: s for s in skills}
    active_names = sorted(term_map.keys())
    collisions: list[dict[str, Any]] = []

    for i in range(len(active_names)):
        for j in range(i + 1, len(active_names)):
            a, b = active_names[i], active_names[j]
            ta, tb = term_map[a], term_map[b]
            if not ta or not tb:
                continue
            shared = sorted(ta & tb)
            if len(shared) < 2:
                continue
            union_len = len(ta | tb)
            min_len = min(len(ta), len(tb))
            jaccard = len(shared) / union_len if union_len else 0.0
            overlap = len(shared) / min_len if min_len else 0.0
            score = round(overlap * 0.55 + jaccard * 0.45, 3)

            if score < COLLISION_MEDIUM_THRESHOLD:
                continue

            severity = "high" if score >= COLLISION_HIGH_THRESHOLD else "medium"
            sa, sb = skill_by_name[a], skill_by_name[b]
            both_lack_boundary = not sa["has_negative_boundary"] and not sb["has_negative_boundary"]

            if severity == "high":
                rec = "Strong role overlap. Merge them or add explicit non-trigger boundaries to both descriptions."
            elif both_lack_boundary:
                rec = "Neither skill defines a non-trigger boundary. Add priority or exclusion rules to descriptions."
            else:
                rec = "Some keywords overlap. Verify description boundaries to prevent misrouting."

            collisions.append(
                {
                    "skill_a": a,
                    "skill_b": b,
                    "score": score,
                    "severity": severity,
                    "shared_terms": shared[:8],
                    "both_lack_boundary": both_lack_boundary,
                    "recommendation": rec,
                }
            )

    collisions.sort(key=lambda c: (-c["score"], c["skill_a"], c["skill_b"]))

    # 2. Context budget & bloat detection
    bloated: list[dict[str, Any]] = []
    for s in skills:
        if s["status"] == "missing_source":
            continue
        reasons: list[str] = []
        if s["lines"] >= BLOAT_BODY_LINES:
            reasons.append(f"body {s['lines']} lines")
        if s["body_tokens"] >= BLOAT_BODY_TOKENS:
            reasons.append(f"body ~{s['body_tokens']:,} tok")
        if s["desc_chars"] >= BLOAT_DESC_CHARS:
            reasons.append(f"desc {s['desc_chars']} chars (always-on ~{s['desc_tokens']} tok)")
        if reasons:
            bloated.append(
                {
                    "name": s["name"],
                    "status": s["status"],
                    "lines": s["lines"],
                    "body_tokens": s["body_tokens"],
                    "desc_chars": s["desc_chars"],
                    "desc_tokens": s["desc_tokens"],
                    "reasons": reasons,
                }
            )

    bloated.sort(key=lambda b: (-b["body_tokens"], -b["desc_tokens"], b["name"]))

    active_skills = [s for s in skills if s["status"] in ("registered", "unregistered")]
    duplicate_copies = disc["duplicate_copies"]
    summary = {
        "total_skills": len(skills),
        "active_skills": len(active_skills),
        "registered_count": sum(1 for s in skills if s["status"] == "registered"),
        "unregistered_count": len(disc["unregistered"]),
        "missing_source_count": len(disc["missing_sources"]),
        "unreadable_source_count": len(disc["unreadable_sources"]),
        "duplicate_copy_count": len(duplicate_copies),
        "total_desc_tokens": sum(int(s["desc_tokens"]) for s in active_skills),
        "total_body_tokens": sum(int(s["body_tokens"]) for s in active_skills),
        "collision_count": len(collisions),
        "high_collision_count": sum(1 for c in collisions if c["severity"] == "high"),
        "bloated_count": len(bloated),
    }

    return {
        "scanned_dirs": disc["scanned_dirs"],
        "skills": skills,
        "unregistered": disc["unregistered"],
        "missing_sources": disc["missing_sources"],
        "unreadable_sources": disc["unreadable_sources"],
        "duplicate_copies": duplicate_copies,
        "collisions": collisions,
        "bloated": bloated,
        "summary": summary,
    }


def _iter_recent_log_files(root: Path, mode: str, cutoff: float) -> tuple[list[tuple[Path, float]], str]:
    """Safely collect recent session JSONL files without raising on permission errors."""
    try:
        if not root.exists():
            return [], "missing"
        if not root.is_dir():
            return [], "missing"
    except PermissionError:
        return [], "permission_denied"
    except OSError:
        return [], "unreadable"

    files: list[tuple[Path, float]] = []
    if mode == "antigravity":
        try:
            entries = list(root.iterdir())
        except PermissionError:
            return [], "permission_denied"
        except OSError:
            return [], "unreadable"
        for entry in entries:
            try:
                if not entry.is_dir():
                    continue
                transcript = entry / ".system_generated" / "logs" / "transcript.jsonl"
                if transcript.is_file():
                    mtime = transcript.stat().st_mtime
                    if mtime >= cutoff:
                        files.append((transcript, mtime))
            except OSError:
                continue
        return files, "ok"

    # rglob_jsonl via os.walk so a single unreadable subdirectory never aborts the scan
    try:
        with os.scandir(root) as it:
            next(it, None)
    except PermissionError:
        return [], "permission_denied"
    except OSError:
        return [], "unreadable"

    for dirpath, _dirnames, filenames in os.walk(root, onerror=lambda _err: None):
        for fname in filenames:
            if not fname.endswith(".jsonl"):
                continue
            fpath = Path(dirpath) / fname
            try:
                mtime = fpath.stat().st_mtime
                if mtime >= cutoff:
                    files.append((fpath, mtime))
            except OSError:
                continue
    return files, "ok"


def scan_skill_usage(
    skill_names: list[str] | None = None,
    *,
    days: int = DEFAULT_USAGE_DAYS,
    sources: tuple[tuple[str, str, str], ...] = DEFAULT_USAGE_SOURCES,
) -> dict[str, Any]:
    """Read-only scan of recent local CLI session logs to count per-skill sessions.

    Never raises on missing directories, permission errors (e.g. sandboxed paths),
    or malformed lines. Skips lines listing 4+ skills at once to avoid counting
    system-prompt skill catalogs.
    """
    window_days = max(1, int(days or DEFAULT_USAGE_DAYS))
    cutoff = time.time() - window_days * 86400
    counts: dict[str, int] = {}
    last_used_ts: dict[str, float] = {}
    source_rows: list[dict[str, Any]] = []
    total_sessions = 0

    for label, raw_root, mode in sources:
        root = Path(raw_root).expanduser()
        files, status = _iter_recent_log_files(root, mode, cutoff)
        source_rows.append({"name": label, "status": status, "sessions": len(files)})
        if status != "ok":
            continue
        total_sessions += len(files)
        for fpath, mtime in files:
            seen_in_session: set[str] = set()
            try:
                with fpath.open("r", encoding="utf-8", errors="ignore") as fh:
                    for line in fh:
                        if "/skills/" in line:
                            matches = set(_SKILL_PATH_USAGE_RE.findall(line))
                            if 0 < len(matches) <= _MAX_SKILLS_PER_LINE:
                                seen_in_session.update(matches)
                        if '"skill"' in line:
                            tool_matches = set(_SKILL_TOOL_USAGE_RE.findall(line))
                            if 0 < len(tool_matches) <= _MAX_SKILLS_PER_LINE:
                                seen_in_session.update(tool_matches)
            except OSError:
                continue
            for sname in seen_in_session:
                counts[sname] = counts.get(sname, 0) + 1
                if mtime > last_used_ts.get(sname, 0.0):
                    last_used_ts[sname] = mtime

    last_used = {
        sname: dt.date.fromtimestamp(ts).isoformat()
        for sname, ts in last_used_ts.items()
    }
    unused_skills: list[str] = []
    if skill_names and total_sessions > 0:
        unused_skills = sorted(s for s in set(skill_names) if counts.get(s, 0) == 0)

    partial = any(row["status"] in ("permission_denied", "unreadable") for row in source_rows)
    return {
        "days": window_days,
        "counts": counts,
        "last_used": last_used,
        "sources": source_rows,
        "total_sessions": total_sessions,
        "unused_skills": unused_skills,
        "partial": partial,
    }
