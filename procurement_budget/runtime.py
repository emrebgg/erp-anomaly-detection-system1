"""Bound annual-cap model selection; each failed batch retains its exact template."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from time import monotonic
import re

from payables_system2.client import Client
from payables_system2.protocol import canonical, digest
from procurement_desktop.batching import plan
from procurement_desktop.reasoning import compact, choose
from procurement_reasoning.core import packet, default_selection, validate_selection
from .core import assemble, compute
from .sources import verify

FORMAT = 'annual_budget_batches_v1'
MAX_POSTS = 64
MAX_SECONDS = 180


def policy_hash(): return sha256(Path(__file__).read_bytes()).hexdigest()


def wrap(base, payload, batches):
    result = deepcopy(base); result.pop('review_sha256')
    selected = {fid for row in batches if row['status'] == 'selected' for fid in row['finding_ids']}
    eligible = {e['finding_id'] for e in payload['entries']}
    for entry in result['entries']:
        entry['selection_origin'] = 'llm' if entry['finding_id'] in selected else 'template' if entry['finding_id'] in eligible else 'not_eligible'
    mode = 'llm_selection' if len(selected) == len(eligible) else 'llm_partial' if selected else 'fallback'
    attempts = sum(row['attempts'] for row in batches)
    errors = [row['failure_code'] for row in batches if row['failure_code']]
    result.update(mode=mode, attempts=attempts, failure_code=errors[0] if errors else None, telemetry=None,
                  generation={'version': FORMAT, 'policy_sha256': policy_hash(), 'batches': batches,
                              'eligible_findings': len(eligible), 'model_findings': len(selected),
                              'template_findings': len(eligible-selected), 'post_attempts': attempts,
                              'max_posts': MAX_POSTS, 'max_seconds': MAX_SECONDS})
    return {**result, 'review_sha256': digest(result)}


def review(request, base_hash, source=None, client_factory=Client, *, request_one=None, clock=monotonic):
    source = source or verify()
    base = assemble(request, base_hash, source)
    if base['input']['provider'] == 'template': return base
    payload = packet(base['entries'])
    if not payload['entries']:
        base.pop('review_sha256'); base.update(mode='no_eligible_basis', failure_code='no_eligible_basis')
        return {**base, 'review_sha256': digest(base)}
    one = request_one or (lambda batch, timeout: choose(batch, client_factory, timeout=timeout))
    defaults = default_selection(payload)
    choices = {s['finding_id']: s for s in defaults['selections']}
    batches = []; start = clock(); attempts = 0; stopped = None; model = None
    for i, batch in enumerate(plan(payload, compact), 1):
        remaining = MAX_SECONDS-(clock()-start)
        if stopped is None and attempts >= MAX_POSTS: stopped = 'request_limit'
        if stopped is None and remaining < 1: stopped = 'time_limit'
        row = {'batch_id': i, 'finding_ids': [e['finding_id'] for e in batch['entries']], 'status': 'skipped',
               'attempts': 0, 'failure_code': stopped, 'telemetry': None}
        if stopped: batches.append(row); continue
        if len(canonical(compact(batch)).encode()) > 16*1024:
            row.update(status='fallback', failure_code='entry_payload_limit'); batches.append(row); continue
        answer = one(batch, min(120., remaining))
        row.update(status='selected' if answer['mode'] == 'llm_selection' else 'fallback', attempts=answer['attempts'],
                   failure_code=answer.get('failure_code'), telemetry=answer.get('telemetry'))
        attempts += row['attempts']
        if row['status'] == 'selected':
            validate_selection(answer['selection'], batch)
            identity = (row['telemetry'] or {}).get('model_digest')
            if model is not None and identity != model:
                row.update(status='fallback', failure_code='model_changed'); stopped = 'model_changed'
            else:
                model = identity
                choices.update({s['finding_id']: s for s in answer['selection']['selections']})
        elif row['attempts'] == 0:
            stopped = 'time_limit' if row['failure_code'] == 'review_time_limit' else 'provider_unavailable'
        batches.append(row)
    base = assemble(request, base_hash, source, selection={'selections': [choices[e['finding_id']] for e in payload['entries']]})
    result = wrap(base, payload, batches)
    validate_review(result, base_hash, source=source)
    return result


def validate_review(value, base_hash, context=None, *, source=None):
    source = source or verify()
    if type(value) is not dict: raise ValueError('annual_budget_review_shape')
    if context is not None and value['input']['context'] != context: raise ValueError('annual_budget_context_changed')
    if not value.get('generation'):
        expected = assemble(value['input'], base_hash, source)
        if value['mode'] == 'no_eligible_basis':
            if expected['input']['provider'] != 'ollama' or packet(expected['entries'])['entries']:
                raise ValueError('annual_budget_ineligible_mode')
            expected.pop('review_sha256'); expected.update(mode='no_eligible_basis', failure_code='no_eligible_basis')
            expected['review_sha256'] = digest(expected)
        elif expected['input']['provider'] != 'template':
            raise ValueError('annual_budget_missing_generation')
        if value != expected: raise ValueError('annual_budget_review_changed')
        return value
    meta = value['generation']
    if type(meta) is not dict or meta.get('version') != FORMAT or meta.get('policy_sha256') != policy_hash():
        raise ValueError('annual_budget_policy')
    computed = compute(value['input'], base_hash, source)
    if computed['input']['provider'] != 'ollama': raise ValueError('annual_budget_provider')
    payload = packet(computed['entries']); planned = plan(payload, compact)
    batches = meta.get('batches')
    if not planned or type(batches) is not list or len(batches) != len(planned): raise ValueError('annual_budget_batch_coverage')
    selection = {'selections': [e['selection'] for e in value['entries'] if e['selection'] is not None]}
    validate_selection(selection, payload)
    actual = {s['finding_id']: s for s in selection['selections']}
    defaults = {s['finding_id']: s for s in default_selection(payload)['selections']}
    attempts = 0; identities = set()
    for i, (row, batch) in enumerate(zip(batches, planned, strict=True), 1):
        if (type(row) is not dict or set(row) != {'batch_id', 'finding_ids', 'status', 'attempts', 'failure_code', 'telemetry'}
                or type(row['batch_id']) is not int or row['batch_id'] != i
                or row['finding_ids'] != [e['finding_id'] for e in batch['entries']]
                or type(row['attempts']) is not int or row['attempts'] not in (0, 1)
                or row['status'] not in ('selected', 'fallback', 'skipped')):
            raise ValueError('annual_budget_batch_shape')
        code = row['failure_code']
        if code is not None and (type(code) is not str or not re.fullmatch('[A-Za-z0-9_]{1,100}', code)):
            raise ValueError('annual_budget_failure_code')
        telemetry = row['telemetry']
        if telemetry is not None:
            if (type(telemetry) is not dict or set(telemetry) != {'model_digest', 'input_tokens', 'output_tokens', 'transport'}
                    or type(telemetry['model_digest']) is not str or not re.fullmatch('[a-f0-9]{64}', telemetry['model_digest'])
                    or telemetry['transport'] != 'bounded_named_indices_v2'
                    or any(v is not None and (type(v) is not int or v < 0) for v in (telemetry['input_tokens'], telemetry['output_tokens']))):
                raise ValueError('annual_budget_telemetry')
        oversized = len(canonical(compact(batch)).encode()) > 16*1024
        if oversized and (row['status'] != 'fallback' or row['attempts'] or code != 'entry_payload_limit'):
            raise ValueError('annual_budget_payload_bound')
        attempts += row['attempts']
        if row['status'] == 'selected':
            telemetry = row['telemetry']
            if (row['attempts'] != 1 or code is not None or type(telemetry) is not dict
                    or type(telemetry.get('model_digest')) is not str
                    or not re.fullmatch('[a-f0-9]{64}', telemetry['model_digest'])
                    or telemetry.get('transport') != 'bounded_named_indices_v2'):
                raise ValueError('annual_budget_selected_metadata')
            identities.add(telemetry['model_digest'])
        else:
            if not code or row['status'] == 'skipped' and row['attempts'] != 0:
                raise ValueError('annual_budget_failed_metadata')
            if telemetry is not None and code != 'model_changed': raise ValueError('annual_budget_failure_telemetry')
            if any(actual[fid] != defaults[fid] for fid in row['finding_ids']):
                raise ValueError('annual_budget_fallback_changed')
    if attempts > MAX_POSTS or len(identities) > 1: raise ValueError('annual_budget_work_bound')
    expected = wrap(assemble(value['input'], base_hash, source, selection=selection), payload, batches)
    if value != expected: raise ValueError('annual_budget_review_changed')
    return value
