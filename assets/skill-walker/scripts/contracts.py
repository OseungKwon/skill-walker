"""Required behavior contracts and fail-closed promotion gates (stdlib only).

Declaration checks detect omissions; matching text never proves rendered behavior.
A trusted review record, bound to current inputs and evidence files, is required.
This is a local review workflow, not authentication against a malicious local user.
"""
from __future__ import annotations

import hashlib
import json
import re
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
