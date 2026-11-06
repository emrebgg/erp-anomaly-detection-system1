"""Frozen, synthetic model smoke comparison; never changes the desktop model.

Mechanical acceptance is not a semantic score or independent legal validation.
Successful provider bodies and prompts stay in the caller's local output folder.
"""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path
import platform
import re
import subprocess
from tempfile import TemporaryDirectory
import time

from fastapi.testclient import TestClient
from payables_system2.client import Client, Settings
from payables_system2.protocol import canonical, digest
from procurement_desktop.app import create_app
from procurement_legal.examples import examples
from procurement_legal.schemas import ReviewRequest
from procurement_reasoning import drafts


ARMS = (
    ('ollama', 'qwen3.5:9b-q8_0'),
    ('ollama', 'gemma4:12b-it-q4_K_M'),
    ('ollama', 'qwen3.8:27b-q4_K_M'),
    ('evren', 'deepseek-v4.1-flash'),
    ('evren', 'glm-5.3'),
    ('evren', 'qwen3.8-flash-next'),
)
LOCAL_URLS = ('http://127.0.0.1:11434', 'http://127.0.0.1:11436')
# Explicit routes observed during the preserved compatibility stage. Unknown
# model changes are rejected; no prefix-stripping or fuzzy matching is allowed.
EVREN_ROUTES = {
    'deepseek-v4.1-flash': 'deepseek/deepseek-v4.1-flash',
    'glm-5.3': 'zai/glm-5.3-fp8',
    'qwen3.8-flash-next': 'qwen/qwen3.8-flash-next',
}
SPECS = (
    ('public_signals', 'main', 'A2', 'A2:TR-5018-71'),
    ('medical_22f_review', 'main', 'A1', 'A1:TR-4734-22F'),
    ('tender', 'tender', 'T1:standstill', 'T1:standstill:TR-4734-41'),
    ('contract', 'contract', 'C1:increase_limit', 'C1:increase_limit:TR-4735-24'),
    ('budget', 'budget', 'B1:2026-10-04', 'B1:2026-10-04:law'),
    ('identity_only', 'main', 'A1', 'A1:TR-213-230'),
)


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def source_hash():
    return sha256(Path(__file__).read_bytes()).hexdigest()


def gpu():
    try:
        return subprocess.check_output(
            ['nvidia-smi', '--query-gpu=name,memory.total,memory.used,utilization.gpu,driver_version',
             '--format=csv,noheader'], text=True, timeout=10).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def contexts():
    """Use the real API, with templates and isolated disposable case storage."""
    result = []
    with TemporaryDirectory(prefix='model-selection-') as directory:
        with TestClient(create_app(folder=Path(directory))) as client:
            for name, section, finding, argument in SPECS:
                if section == 'main':
                    example = 'public_signals' if name == 'identity_only' else name
                    payload = ReviewRequest.model_validate(next(
                        e['payload'] for e in examples()['items'] if e['id'] == example
                    )).model_dump(mode='json')
                    endpoint = '/api/procurement-legal/review'
                else:
                    payload = import_module('procurement_' + section + '.examples').example()
                    endpoint = '/api/operator/' + {
                        'tender': 'tenders', 'contract': 'contracts', 'budget': 'budgets'
                    }[section] + '/review'
                payload['provider'] = 'template'
                response = client.post(endpoint, json=payload)
                response.raise_for_status()
                context = drafts.packet(response.json(), section, finding, argument)
                result.append({'id': name, 'input_sha256': digest(payload),
                               'context': context, 'context_sha256': digest(context)})
    return result


def prepare(folder, ollama_url=LOCAL_URLS[0]):
    if ollama_url not in LOCAL_URLS:
        raise ValueError('unsupported_local_url')
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / 'plan.json').exists():
        raise ValueError('plan_already_exists')
    cases = contexts()
    plan = {
        'version': 'procurement_model_selection_smoke_v2',
        'created_at': datetime.now(timezone.utc).isoformat(),
        'scope': 'Six previously seen developer-authored synthetic contexts; one trial per arm. '
                 'Inputs include a developer-written conditional application: this tests grounded '
                 'rewriting, not independent anomaly detection or reasoning from raw statutes. '
                 'No independent legal accuracy, real institution accuracy, or universal best-model claim.',
        'arms': [{'provider': p, 'model': m} for p, m in ARMS],
        'ollama_url': ollama_url, 'evren_routes': EVREN_ROUTES,
        'trials_per_case': 1, 'retries': 0, 'repair': False,
        'automatic_promotion': False,
        'timeouts': {'ollama': 180, 'evren': 120},
        'cases': cases, 'cases_sha256': digest(cases),
        'runner_sha256': source_hash(), 'draft_policy_sha256': drafts.policy_hash(),
        'instruction': drafts.INSTRUCTION,
        'semantic_screening': {
            'raters': 'Developer and model-assisted screens only; neither is an independent legal expert.',
            'blind_order_seed': 22091105,
            'dimensions': ['preserve condition polarity', 'no new factual assertion',
                           'no unsupported legal condition', 'preserve uncertainty and alternatives',
                           'context-only basis never becomes a violation basis'],
            'judgments': ['concern', 'no_observed_concern', 'unclear'],
            'evidence': 'Each concern must cite exact output and a conflicting context span. '
                        'Mechanical failure and developer screening are reported separately. '
                        'Missing judgments are unevaluated, never passed.',
        },
        'decoding_difference': 'Ollama uses the existing constrained JSON schema; '
                               'EVREN uses JSON object mode. Both use the same instruction, '
                               'context, seed, temperature and independent output validator. '
                               'This compares configured pipelines, not isolated model weights.',
        'timing': 'Single sequential local arm. First case includes cold loading when reported; '
                  'load_duration and token rate are separate. Cloud arms may run concurrently. '
                  'No warm-up or hidden extra generation.',
        'gpu_at_prepare': gpu(),
        'python_version': platform.python_version(), 'platform': platform.platform(),
    }
    plan['plan_sha256'] = digest(plan)
    (folder / 'runner-frozen.py').write_bytes(Path(__file__).read_bytes())
    (folder / 'drafts-frozen.py').write_bytes(Path(drafts.__file__).read_bytes())
    write(folder / 'plan.json', plan)
    return plan


def load_plan(folder):
    plan = json.loads((Path(folder) / 'plan.json').read_text(encoding='utf-8'))
    expected = plan.pop('plan_sha256')
    if digest(plan) != expected or digest(plan['cases']) != plan['cases_sha256']:
        raise ValueError('plan_integrity')
    if any(digest(c['context']) != c['context_sha256'] for c in plan['cases']):
        raise ValueError('context_integrity')
    if plan['runner_sha256'] != source_hash() or plan['draft_policy_sha256'] != drafts.policy_hash():
        raise ValueError('policy_changed')
    return {**plan, 'plan_sha256': expected}


def request_for(context, provider, model):
    body = drafts.request_body(context)
    body['model'] = model
    if provider == 'ollama':
        return '/api/chat', body
    if provider != 'evren':
        raise ValueError('unsupported_provider')
    return '/v1/chat/completions', {
        'model': model, 'messages': body['messages'], 'stream': False,
        'temperature': body['options']['temperature'], 'seed': body['options']['seed'],
        'max_tokens': body['options']['num_predict'], 'thinking': False,
        'response_format': {'type': 'json_object'},
    }


def check_reply(data, provider, model, context, *, validator=None):
    """Reject truncation and model mismatch before applying the shared validator."""
    returned = data.get('model')
    if provider == 'evren':
        if returned != EVREN_ROUTES.get(model) or (data.get('usage') or {}).get('evren', {}).get('routed_model') != returned:
            raise ValueError('returned_model_mismatch')
    elif returned != model:
        raise ValueError('returned_model_mismatch')
    if provider == 'ollama':
        if data.get('done') is not True or data.get('done_reason') != 'stop':
            raise ValueError('incomplete_generation')
        text = data['message']['content']
    else:
        choice = data['choices'][0]
        if choice.get('finish_reason') != 'stop':
            raise ValueError('incomplete_generation')
        text = choice['message']['content']
    if type(text) is not str or len(text) > drafts.MAX_REPLY_CHARS:
        raise ValueError('response_size_limit')
    return (validator or drafts.validate_prose)(text, context)


def safe_error(exc):
    code = str(exc)
    return code if re.fullmatch(r'[A-Za-z0-9_]{1,100}', code) else type(exc).__name__


def run(folder, provider, model, key_file=None):
    folder = Path(folder)
    plan = load_plan(folder)
    if {'provider': provider, 'model': model} not in plan['arms']:
        raise ValueError('unplanned_arm')
    arm = folder / (provider + '-' + model.replace(':', '-'))
    arm.mkdir(exist_ok=False)
    rows = []
    for case in plan['cases']:
        context = case['context']
        path, request = request_for(context, provider, model)
        row = {'case_id': case['id'], 'provider': provider, 'model': model,
               'plan_sha256': plan['plan_sha256'], 'context_sha256': case['context_sha256'],
               'request': request, 'request_sha256': digest(request), 'attempts': 0,
               'mechanical_pass': False, 'semantic_validation': False, 'legal_validation': False,
               'gpu_before': gpu() if provider == 'ollama' else None}
        client = None
        started = None
        try:
            client = Client(Settings(provider, model, key_file, 1200, plan['timeouts'][provider]))
            if provider == 'ollama':
                client.http.base_url = plan['ollama_url']
            row['verified_identity'] = client.verify_free()
            row['attempts'] = 1
            started = time.monotonic()
            data = client.request('POST', path, json=request)
            row['elapsed_seconds'] = round(time.monotonic() - started, 4)
            row['response'] = data
            row['body'] = check_reply(data, provider, model, context)
            row['mechanical_pass'] = True
        except Exception as exc:
            row['failure_code'] = safe_error(exc)
        finally:
            if started is not None and 'elapsed_seconds' not in row:
                row['elapsed_seconds'] = round(time.monotonic() - started, 4)
            if client is not None:
                if provider == 'ollama':
                    try:
                        row['runner_version'] = client.request('GET', '/api/version')
                        row['loaded_models'] = client.request('GET', '/api/ps')
                    except Exception as exc:
                        row['runtime_observation_error'] = safe_error(exc)
                client.close()
        if provider == 'ollama':
            row['gpu_after'] = gpu()
        write(arm / (case['id'] + '.json'), row)
        data = row.get('response', {})
        summary = {k: row.get(k) for k in (
            'case_id', 'provider', 'model', 'attempts', 'mechanical_pass',
            'elapsed_seconds', 'failure_code')}
        summary['output_tokens'] = data.get('eval_count') if provider == 'ollama' else (
            data.get('usage') or {}).get('completion_tokens')
        if provider == 'ollama':
            summary['load_seconds'] = round(data.get('load_duration', 0) / 1e9, 4)
            duration = data.get('eval_duration', 0)
            summary['output_tokens_per_second'] = round(data.get('eval_count', 0) * 1e9 / duration, 2) if duration else None
        rows.append(summary)
        write(arm / 'summary.json', rows)
        print(json.dumps(summary, ensure_ascii=True), flush=True)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'run'))
    parser.add_argument('folder', type=Path)
    parser.add_argument('--provider', choices=('ollama', 'evren'))
    parser.add_argument('--model')
    parser.add_argument('--key-file')
    parser.add_argument('--ollama-url', choices=LOCAL_URLS, default=LOCAL_URLS[0])
    args = parser.parse_args()
    if args.command == 'prepare':
        plan = prepare(args.folder, args.ollama_url)
        print(json.dumps({'plan_sha256': plan['plan_sha256'], 'cases': len(plan['cases'])}))
    else:
        if not args.provider or not args.model:
            parser.error('run requires --provider and --model')
        run(args.folder, args.provider, args.model, args.key_file)


if __name__ == '__main__':
    main()
