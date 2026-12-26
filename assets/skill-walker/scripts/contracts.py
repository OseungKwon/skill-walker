"""Required behavior contracts and fail-closed promotion gates (stdlib only).

Declaration checks detect omissions; matching text never proves rendered behavior.
A trusted review record, bound to current inputs and evidence files, is required.
This is a local review workflow, not authentication against a malicious local user.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path
from typing import Any
from packages import MANIFEST, bundle_hashes


class ContractError(ValueError):
    pass


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _local_file(root: Path, value: str) -> Path:
    if not isinstance(value, str) or not value or Path(value).is_absolute():
        raise ContractError('Expected a relative contract/evidence path')
    path = (root / value).resolve()
    if not path.is_relative_to(root.resolve()) or 'evals' in path.parts or path.name == 'holdout.yaml':
        raise ContractError(f'Forbidden contract/evidence path: {value}')
    if not path.is_file():
        raise ContractError(f'Missing contract/evidence file: {value}')
    return path


def load_contract(asset: Path) -> tuple[dict[str, Any], str]:
    path = asset / 'requirements.json'
    try:
        contract = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(contract, dict) or contract.get('schema_version') != 1:
            raise ContractError('Unsupported contract schema')
        if contract.get('approved') is not True or not isinstance(contract.get('approved_by'), str) or not contract['approved_by'].strip():
            raise ContractError('Contract needs human confirmation: approved=true and approved_by')
        requirements = contract.get('requirements')
        if not isinstance(requirements, list) or not requirements:
            raise ContractError('Contract must contain required behaviors')
        ids = set()
        for req in requirements:
            if not isinstance(req, dict) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]*', str(req.get('id', ''))):
                raise ContractError('Invalid requirement id')
            if req['id'] in ids or not isinstance(req.get('must'), str) or not req['must'].strip():
                raise ContractError('Duplicate id or empty requirement')
            ids.add(req['id'])
            patterns = req.get('declaration_patterns', [])
            if not isinstance(patterns, list) or not all(isinstance(p, str) and p for p in patterns):
                raise ContractError('declaration_patterns must be a list of regular expressions')
            for pattern in patterns:
                re.compile(pattern)
        references = contract.get('references', [])
        if not isinstance(references, list):
            raise ContractError('references must be a list')
        chunks = [path.read_text(encoding='utf-8')]
        for ref in references:
            file = _local_file(asset, ref)
            if (file.suffix != '.md' or not file.is_relative_to((asset / 'references').resolve())
                    or Path(ref).parts[0] != 'references'):
                raise ContractError('Generation references must be standalone Markdown specifications under references/')
            chunks.append(f'## Reference: {ref}\n{file.read_text(encoding="utf-8")}')
        return contract, '\n\n'.join(chunks)
    except (OSError, UnicodeError, json.JSONDecodeError, re.error, TypeError, KeyError) as exc:
        raise ContractError(f'Invalid or missing requirements.json: {exc}') from exc


def snapshot(asset: Path, candidate: Path, champion: Path) -> dict[str, Any]:
    contract, _ = load_contract(asset)
    return {
        'candidate_sha256': sha256(candidate),
        'candidate_bundle_sha256': bundle_hashes(candidate),
        'champion_bundle_sha256': bundle_hashes(champion),
        'champion_sha256': sha256(champion),
        'meta_sha256': sha256(asset / 'meta.yaml'),
        'dev_sha256': sha256(asset / 'evals/dev.yaml') if (asset / 'evals/dev.yaml').is_file() else '',
        'contract_sha256': sha256(asset / 'requirements.json'),
        'reference_sha256': {ref: sha256(_local_file(asset, ref)) for ref in contract.get('references', [])},
    }


def check_contract(asset: Path, candidate: Path, champion: Path) -> dict[str, Any]:
    result: dict[str, Any] = {'status': 'UNVERIFIED', 'requirements': [], 'snapshot': {}, 'review_sha256': '', 'reasons': []}
    try:
        contract, _ = load_contract(asset)
        result['snapshot'] = snapshot(asset, candidate, champion)
        text = candidate.read_text(encoding='utf-8')
        review = None
        review_path = asset / 'verification' / f'{candidate.parent.name if (candidate.parent / MANIFEST).is_file() else candidate.stem}.json'
        try:
            raw = json.loads(review_path.read_text(encoding='utf-8'))
            if not isinstance(raw, dict) or raw.get('snapshot') != result['snapshot']:
                raise ContractError('Verification record is stale or has no matching input snapshot')
            if raw.get('schema_version') != 1 or not isinstance(raw.get('reviewed_by'), str) or not raw['reviewed_by'].strip():
                raise ContractError('Verification record needs reviewer provenance')
            entries = raw.get('requirements')
            expected = {r['id'] for r in contract['requirements']}
            if not isinstance(entries, dict) or set(entries) != expected:
                raise ContractError('Verification record must cover every requirement exactly')
            review = raw
            result['review_sha256'] = sha256(review_path)
        except (OSError, json.JSONDecodeError, ContractError) as exc:
            result['reasons'].append(str(exc))
        for req in contract['requirements']:
            row = {'id': req['id'], 'must': req['must'], 'status': 'UNVERIFIED', 'reason': 'Actual behavior / artifacts have not been verified'}
            missing = [p for p in req.get('declaration_patterns', []) if not re.search(p, text, re.I | re.M)]
            if missing:
                row.update(status='FAIL', reason='Required declaration missing (coverage check, not a semantic proof)', missing_patterns=missing)
            elif review:
                entry = review['requirements'][req['id']]
                try:
                    if not isinstance(entry, dict) or entry.get('status') not in ('PASS', 'FAIL', 'UNVERIFIED'):
                        raise ContractError('Invalid verification result')
                    if not isinstance(entry.get('reason'), str) or not entry['reason'].strip():
                        raise ContractError('Verification needs a reason')
                    evidence = entry.get('evidence')
                    if not isinstance(evidence, dict) or not evidence:
                        raise ContractError('Verification needs hashed evidence files')
                    for file, digest in evidence.items():
                        if not isinstance(digest, str) or sha256(_local_file(asset, file)) != digest:
                            raise ContractError(f'Evidence changed: {file}')
                    row.update(status=entry['status'], reason=entry['reason'], evidence=evidence)
                except (OSError, ContractError) as exc:
                    row['reason'] = str(exc)
            result['requirements'].append(row)
        statuses = {r['status'] for r in result['requirements']}
        result['status'] = 'FAIL' if 'FAIL' in statuses else 'UNVERIFIED' if 'UNVERIFIED' in statuses else 'PASS'
    except (ValueError, OSError, UnicodeError) as exc:
        result['reasons'].append(str(exc))
    return result


def promotion_gate(contract_check: dict[str, Any], summary: dict[str, Any] | None,
                   champion: dict[str, Any] | None, split: str) -> dict[str, Any]:
    gate = {**contract_check, 'eligible': False, 'reasons': list(contract_check['reasons'])}
    if contract_check['status'] != 'PASS':
        gate['reasons'].append(f"Contract {contract_check['status']}: all required behaviors need verified PASS evidence")
    if not summary or summary.get('budget_verified') is not True:
        gate['reasons'].append('Measured token/tool/model-call budgets must be verified')
    if champion and champion.get('budget_verified') is not True:
        gate['reasons'].append('Champion budget accounting must also be verified')
    if summary and champion and summary.get('budget_limits') != champion.get('budget_limits'):
        gate['reasons'].append('Champion and candidate budget limits differ')
    if split != 'holdout':
        gate['reasons'].append('Fresh holdout Arena is required for promotion')
    if not summary or summary.get('total', 0) <= 0 or summary.get('passed') != summary.get('total') or summary.get('errors', 0):
        gate['reasons'].append('Every Arena case must pass with no execution errors')
    if not champion or not summary:
        gate['reasons'].append('Missing Champion/candidate scorecard')
    else:
        qualified = summary['avg_score'] > champion['avg_score'] or (
            summary['avg_score'] >= champion['avg_score'] - 2
            and champion['prompt_chars'] > 0
            and summary['prompt_chars'] < champion['prompt_chars'] * .70)
        if not qualified:
            gate['reasons'].append('No qualifying quality/compression improvement')
        if champion['avg_latency'] > 0 and summary['avg_latency'] > champion['avg_latency'] * 1.35:
            gate['reasons'].append('Latency regression exceeds 35%')
    gate['eligible'] = not gate['reasons']
    failed_cases = summary and (summary.get('passed') != summary.get('total') or summary.get('errors', 0))
    gate['status'] = 'PASS' if gate['eligible'] else 'FAIL' if contract_check['status'] == 'FAIL' or failed_cases else 'UNVERIFIED'
    return gate


def gates_markdown(gates: dict[str, dict[str, Any]]) -> str:
    lines = ['## Required behavior / promotion gates', '', '| Candidate | Gate | Eligible | Reason |', '| --- | --- | --- | --- |']
    for cid, gate in gates.items():
        reason = '; '.join(gate['reasons']).replace('|', '\\|').replace('\n', ' ')
        lines.append(f"| {cid} | {gate['status']} | {gate['eligible']} | {reason} |")
        for row in gate['requirements']:
            msg = row['reason'].replace('|', '\\|').replace('\n', ' ')
            lines.append(f"| ↳ {row['id']} | {row['status']} | — | {msg} |")
    return '\n'.join(lines) + '\n'


def _slugify_req_id(raw: str, fallback: str) -> str:
    slug = re.sub(r'[^a-z0-9_-]+', '-', raw.lower()).strip('-_')
    if not slug or not re.match(r'^[a-z0-9]', slug):
        slug = fallback
    return slug[:48]


def draft_contract(asset: Path, meta: dict[str, Any], dev_cases: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Generate an unapproved requirements.json draft from meta.yaml, references/, and dev.yaml.

    Never reads evals/holdout.yaml. The output always has approved=False for human review.
    """
    refs: list[str] = []
    ref_dir = asset / 'references'
    if ref_dir.is_dir():
        ref_root = ref_dir.resolve()
        for md in sorted(ref_dir.rglob('*.md')):
            resolved = md.resolve()
            if resolved.is_file() and resolved.is_relative_to(ref_root) and 'evals' not in resolved.parts:
                rel = md.relative_to(asset).as_posix()
                if rel.startswith('references/'):
                    refs.append(rel)

    requirements: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    def _add(req_id: str, must: str) -> None:
        text = ' '.join(str(must).split()).strip()
        if not text:
            return
        base = _slugify_req_id(req_id, f'req-{len(requirements) + 1}')
        uid = base
        idx = 2
        while uid in seen_ids:
            uid = f'{base[:44]}-{idx}'
            idx += 1
        seen_ids.add(uid)
        requirements.append({'id': uid, 'must': text, 'declaration_patterns': []})

    north_star = str(meta.get('north_star', '')).strip()
    if north_star:
        _add('core-north-star', f'Preserve core goal: {north_star}')

    non_goals = meta.get('non_goals', [])
    if isinstance(non_goals, list):
        for i, ng in enumerate(non_goals, 1):
            ng_text = str(ng).strip()
            if ng_text:
                _add(f'non-goal-{i}', f'Respect boundary: {ng_text}')

    for i, case in enumerate(dev_cases or [], 1):
        if len(requirements) >= 8:
            break
        expected = str(case.get('expected', '')).strip()
        case_id = str(case.get('id', f'dev-{i}')).strip()
        if expected:
            _add(f'behavior-{case_id}', expected)

    if not requirements:
        desc = str(meta.get('description', '')).strip() or f'Fulfill observable behavior for {asset.name}'
        _add('core-behavior', desc)

    return {
        'schema_version': 1,
        'approved': False,
        'approved_by': '',
        'references': refs,
        'requirements': requirements,
    }


def stage_evidence_files(asset: Path, candidate_id: str, sources: list[Path]) -> dict[str, str]:
    """Copy external evidence files under <asset>/evidence/<candidate_id>/ and return relative->sha256 map."""
    asset_root = asset.resolve()
    evidence_dir = asset / 'evidence' / candidate_id
    staged: dict[str, str] = {}
    used_names: set[str] = set()
    for src in sources:
        resolved = src.resolve()
        if not resolved.is_file():
            raise ContractError(f'Evidence file not found: {src}')
        if 'evals' in resolved.parts or resolved.name == 'holdout.yaml':
            raise ContractError(f'Forbidden evidence path: {src}')
        if resolved.is_relative_to(asset_root):
            rel = resolved.relative_to(asset_root).as_posix()
            if rel.startswith('evals/'):
                raise ContractError(f'Forbidden evidence path: {rel}')
            staged[rel] = sha256(resolved)
        else:
            evidence_dir.mkdir(parents=True, exist_ok=True)
            name = resolved.name
            if name in used_names:
                stem, suffix = resolved.stem, resolved.suffix
                idx = 2
                while f'{stem}-{idx}{suffix}' in used_names:
                    idx += 1
                name = f'{stem}-{idx}{suffix}'
            used_names.add(name)
            dst = evidence_dir / name
            shutil.copy2(resolved, dst)
            rel = dst.resolve().relative_to(asset_root).as_posix()
            staged[rel] = sha256(dst)
    return staged


def parse_reviewer_json(raw: str, requirement_ids: list[str]) -> dict[str, dict[str, str]]:
    """Strictly parse independent reviewer JSON output."""
    text = raw.strip()
    if text.startswith('```'):
        raise ContractError('Reviewer output must be raw JSON without markdown fences')
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ContractError(f'Invalid reviewer JSON: {exc}') from exc
    if not isinstance(data, dict):
        raise ContractError('Reviewer JSON must be an object')
    reqs = data.get('requirements', data)
    if not isinstance(reqs, dict) or set(reqs.keys()) != set(requirement_ids):
        raise ContractError('Reviewer JSON must cover every requirement ID exactly')
    parsed: dict[str, dict[str, str]] = {}
    for rid in requirement_ids:
        entry = reqs[rid]
        if not isinstance(entry, dict):
            raise ContractError(f'Invalid reviewer entry for {rid}')
        status = entry.get('status')
        reason = entry.get('reason')
        if status not in ('PASS', 'FAIL', 'UNVERIFIED'):
            raise ContractError(f'Invalid status for {rid}: {status}')
        if not isinstance(reason, str) or not reason.strip():
            raise ContractError(f'Empty reason for {rid}')
        parsed[rid] = {'status': status, 'reason': reason.strip()}
    return parsed


def build_verification_record(
    asset: Path,
    candidate: Path,
    champion: Path,
    reviewed_by: str,
    evidence: dict[str, str],
    requirement_results: dict[str, dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Build a schema-valid verification record bound to current snapshot and evidence hashes."""
    if not isinstance(reviewed_by, str) or not reviewed_by.strip():
        raise ContractError('reviewed_by must be non-empty')
    contract, _ = load_contract(asset)
    snap = snapshot(asset, candidate, champion)
    req_map: dict[str, Any] = {}
    for req in contract['requirements']:
        rid = req['id']
        if requirement_results and rid in requirement_results:
            res = requirement_results[rid]
            status = res.get('status', 'UNVERIFIED')
            reason = str(res.get('reason', '')).strip()
        else:
            status = 'UNVERIFIED'
            reason = 'TODO: inspect candidate artifacts and replace with PASS/FAIL + concrete reason'
        if status not in ('PASS', 'FAIL', 'UNVERIFIED') or not reason:
            raise ContractError(f'Invalid requirement result for {rid}')
        req_map[rid] = {
            'status': status,
            'reason': reason,
            'evidence': dict(evidence),
        }
    return {
        'schema_version': 1,
        'reviewed_by': reviewed_by.strip(),
        'snapshot': snap,
        'requirements': req_map,
    }
