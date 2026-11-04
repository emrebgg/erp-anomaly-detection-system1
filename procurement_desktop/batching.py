"""Bound model work by payload size; preserve and validate each batch separately.

Frozen domain assemblers still own every fact, provision and conditional text.
Legacy single-call snapshots keep using their original validators unchanged.
"""
from copy import deepcopy
from hashlib import sha256
from importlib import import_module
from pathlib import Path
import re
from time import monotonic
from payables_system2.protocol import canonical, digest

MAX_ENTRIES = 12
MAX_BYTES = 16 * 1024
MAX_POSTS = 64
MAX_SECONDS = 180
FORMAT = 'bounded_batches_v1'
DOMAINS = {'main': 'procurement_reasoning.core', 'tender': 'procurement_tender.core',
           'contract': 'procurement_contract.core', 'payment': 'procurement_payment.core'}


def policy_hash(): return sha256(Path(__file__).read_bytes()).hexdigest()


def adapter(kind, target, base_hash=None, source=None):
    core = import_module(DOMAINS[kind])
    if kind == 'main':
        payload = core.packet(core.floor(target))
        assemble = lambda selection: core.assemble(target, selection=selection)
    else:
        payload = core.packet(core.compute(target, base_hash, source)['entries'])
        assemble = lambda selection: core.assemble(target, base_hash, source, selection=selection)
    return core, payload, assemble


def compact_for(kind):
    if kind == 'payment':
        from procurement_payment.runtime import compact_payload
        return compact_payload
    from .reasoning import compact
    return compact


def plan(payload, compact):
    batches = []; current = []
    for entry in payload['entries']:
        proposed = {**payload, 'entries': [*current, entry]}
        if current and (len(proposed['entries']) > MAX_ENTRIES or len(canonical(compact(proposed)).encode()) > MAX_BYTES):
            batches.append({**payload, 'entries': current}); current = []
        current.append(entry)
    if current: batches.append({**payload, 'entries': current})
    return batches


def needed(payload, compact):
    return len(payload['entries']) > MAX_ENTRIES or len(canonical(compact(payload)).encode()) > MAX_BYTES


def generate(kind, target, base_hash, source, request_one, *, clock=monotonic):
    core, payload, assemble = adapter(kind, target, base_hash, source)
    compact = compact_for(kind); batches = plan(payload, compact)
    selected = {s['finding_id']: s for s in core.default_selection(payload)['selections']}
    rows = []; started = clock(); posts = 0; stopped = None; model_digest = None
    for index, batch in enumerate(batches, 1):
        remaining = MAX_SECONDS - (clock() - started)
        if stopped is None and posts >= MAX_POSTS: stopped = 'request_limit'
        if stopped is None and remaining < 1: stopped = 'time_limit'
        row = {'batch_id': index, 'finding_ids': [e['finding_id'] for e in batch['entries']],
               'status': 'skipped', 'attempts': 0, 'failure_code': stopped, 'telemetry': None}
        if stopped:
            rows.append(row); continue
        if len(canonical(compact(batch)).encode()) > MAX_BYTES:
            row.update(status='fallback', failure_code='entry_payload_limit')
            rows.append(row); continue
        answer = request_one(batch, min(120., remaining))
        row.update(status='selected' if answer['mode'] == 'llm_selection' else 'fallback',
                   attempts=answer['attempts'], failure_code=answer.get('failure_code'), telemetry=answer.get('telemetry'))
        posts += row['attempts']
        if row['status'] == 'selected':
            core.validate_selection(answer['selection'], batch)
            identity = (row['telemetry'] or {}).get('model_digest')
            if model_digest is not None and identity != model_digest:
                row.update(status='fallback', failure_code='model_changed'); stopped = 'model_changed'
            else:
                model_digest = identity
                selected.update({s['finding_id']: s for s in answer['selection']['selections']})
        elif row['attempts'] == 0:
            stopped = 'time_limit' if row['failure_code'] == 'review_time_limit' else 'provider_unavailable'
        rows.append(row)
    choices = {'selections': [selected[e['finding_id']] for e in payload['entries']]}
    result = wrap(assemble(choices), kind, payload, rows)
    validate(kind, result, target, base_hash, source=source)
    return result


def wrap(base, kind, payload, rows):
    value = deepcopy(base)
    key = 'rationale_sha256' if kind == 'main' else 'review_sha256'
    value.pop(key)
    selected = {fid for row in rows if row['status'] == 'selected' for fid in row['finding_ids']}
    eligible = {e['finding_id'] for e in payload['entries']}
    for entry in value['entries']:
        entry['selection_origin'] = 'llm' if entry['finding_id'] in selected else 'template' if entry['finding_id'] in eligible else 'not_eligible'
    mode = 'llm_selection' if len(selected) == len(eligible) else 'llm_partial' if selected else 'fallback'
    posts = sum(row['attempts'] for row in rows)
    digests = {(r['telemetry'] or {}).get('model_digest') for r in rows if r['status'] == 'selected'}
    telemetry = {'transport': FORMAT, 'model_digest': next(iter(digests)) if digests else None,
                 'input_tokens': token_total(rows, 'input_tokens'), 'output_tokens': token_total(rows, 'output_tokens')}
    value.update(mode=mode, attempts=posts, telemetry=telemetry,
                 failure_code=None if mode == 'llm_selection' else 'partial_model_selection' if selected else 'no_accepted_batch',
                 generation={'version': FORMAT, 'policy_sha256': policy_hash(), 'batches': deepcopy(rows),
                             'eligible_findings': len(eligible), 'model_findings': len(selected),
                             'template_findings': len(eligible)-len(selected), 'post_attempts': posts,
                             'max_posts': MAX_POSTS, 'max_seconds': MAX_SECONDS})
    return {**value, key: digest(value)}


def token_total(rows, field):
    values = [(row['telemetry'] or {}).get(field) for row in rows if row['attempts']]
    return sum(values) if values and all(type(n) is int and n >= 0 for n in values) else None


def validate(kind, value, target, base_hash=None, context=None, source=None):
    core, payload, assemble = adapter(kind, target, base_hash, source)
    if 'generation' not in value:
        return core.validate_dossier(value, target) if kind == 'main' else core.validate_review(value, base_hash, context)
    if kind != 'main' and context is not None:
        base_context = assemble(None)['input']['context']
        if canonical(base_context) != canonical(context): raise ValueError('batch_context_changed')
    meta = value['generation']
    if type(meta) is not dict or meta.get('version') != FORMAT or meta.get('policy_sha256') != policy_hash():
        raise ValueError('batch_policy')
    rows = meta.get('batches'); batches = plan(payload, compact_for(kind))
    if type(rows) is not list or len(rows) != len(batches) or not batches:
        raise ValueError('batch_coverage')
    choices = {'selections': [e['selection'] for e in value['entries'] if e['selection'] is not None]}
    core.validate_selection(choices, payload)
    by_id = {s['finding_id']: s for s in choices['selections']}
    defaults = {s['finding_id']: s for s in core.default_selection(payload)['selections']}
    posts = 0; identities = set()
    for i, (row, batch) in enumerate(zip(rows, batches, strict=True), 1):
        if (type(row) is not dict or set(row) != {'batch_id','finding_ids','status','attempts','failure_code','telemetry'}
                or type(row['batch_id']) is not int or row['batch_id'] != i
                or row['finding_ids'] != [e['finding_id'] for e in batch['entries']]
                or type(row['attempts']) is not int or row['attempts'] not in (0, 1)
                or row['status'] not in ('selected', 'fallback', 'skipped')):
            raise ValueError('batch_shape')
        if row['telemetry'] is not None and type(row['telemetry']) is not dict:
            raise ValueError('batch_telemetry_shape')
        if len(canonical(compact_for(kind)(batch)).encode()) > MAX_BYTES and (row['status'] != 'fallback' or row['attempts'] or row['failure_code'] != 'entry_payload_limit'):
            raise ValueError('batch_payload_bound')
        posts += row['attempts']
        code = row['failure_code']
        if code is not None and (type(code) is not str or not re.fullmatch('[A-Za-z0-9_]{1,100}', code)):
            raise ValueError('batch_failure_code')
        if row['status'] == 'selected':
            telemetry = row['telemetry']
            if row['attempts'] != 1 or code is not None or type(telemetry) is not dict:
                raise ValueError('batch_model_metadata')
            identity = telemetry.get('model_digest')
            if type(identity) is not str or not re.fullmatch('[a-f0-9]{64}', identity):
                raise ValueError('batch_model_identity')
            identities.add(identity)
        else:
            if not code or row['status'] == 'skipped' and (row['attempts'] or code not in ('request_limit','time_limit','provider_unavailable','model_changed')):
                raise ValueError('batch_fallback_metadata')
            if any(canonical(by_id[e['finding_id']]) != canonical(defaults[e['finding_id']]) for e in batch['entries']):
                raise ValueError('batch_fallback_changed')
    if posts > MAX_POSTS or len(identities) > 1: raise ValueError('batch_execution_bounds')
    expected = wrap(assemble(choices), kind, payload, rows)
    if canonical(value) != canonical(expected): raise ValueError('batch_result_changed')
    return value


def validate_dossier(value, result): return validate('main', value, result)


def validate_review(kind, value, base_hash, context=None):
    return validate(kind, value, value['input'], base_hash, context)

