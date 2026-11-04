"""prepare -> run -> evaluate -> publish; no labels are opened during inference."""
import argparse
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

from . import VERSION
from .adapter import Population, sample_population
from .client import Client, Settings, ProviderError
from .metrics import paired_report, summary
from .protocol import INSTRUCTION, Verdict, canonical, digest, validate_verdict


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as handle:
        handle.write(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+'\n')


def code_hashes():
    return {p.name: sha(p) for p in sorted(Path(__file__).parent.glob('*.py'))}


def run_folder(root, run_id):
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}', run_id):
        raise ValueError('Invalid experiment name')
    return Path(root).resolve()/'outputs'/VERSION/run_id


def prepare(root, run_id, size=100, seed=2209):
    folder = run_folder(root, run_id)
    if folder.exists():
        raise FileExistsError('Choose a new run name; previous experiments are preserved')
    population = Population(root)
    rows, cells = sample_population(population.rows, size, seed)
    folder.mkdir(parents=True)
    write(folder/'sample.json', rows)
    with (folder/'inputs.jsonl').open('x', encoding='utf-8') as handle:
        for i, row in enumerate(rows, 1):
            payload = population.payload(row)
            handle.write(canonical({'sample_id': row['sample_id'], 'payload': payload})+'\n')
            if i % 10 == 0 or i == len(rows):
                print(f'Evidence prepared {i}/{len(rows)}', flush=True)
    plan = {'version': VERSION, 'run_id': run_id, 'created_at': datetime.now(timezone.utc).isoformat(),
        'kind': 'exploratory_pilot_on_previously_seen_synthetic_v3_tests',
        'synthetic': True, 'new_blind_test': False, 'population_exact_llm': False,
        'baseline_training_seed': 11, 'baseline_prediction_lock': population.baseline_lock,
        'sample_size': len(rows), 'sampling_seed': seed, 'sampling_cells': cells,
        'sampling': 'label_blind_stratified_SRS_without_replacement_by_source_cohort_model_band',
        'hybrid_policy': 'Use validated LLM decisions for ML alarms, unavailable ML decisions or score>=0.5*MLthreshold; otherwise ML. Abstention/errors preserve ML.',
        'llm_baseline': 'Same operational evidence, without ML scores, predictions, features or answers. Errors/abstentions remain in denominator as no target alarm.',
        'inference_calls_per_provider': len(rows), 'instruction_sha256': digest(INSTRUCTION),
        'schema_sha256': digest(Verdict.model_json_schema()), 'code_sha256': code_hashes(),
        'inputs_sha256': sha(folder/'inputs.jsonl'), 'sample_sha256': sha(folder/'sample.json'),
        'limits': ['Sample metrics describe the deliberately oversampled pilot, not population prevalence.',
                   'Population estimates use inverse inclusion probabilities, not full-population LLM inference.',
                   'Small pilot has no confirmatory statistical or real-company claim.',
                   'Citation IDs validate existence, not semantic support or legal correctness.']}
    write(folder/'plan.json', plan)
    return plan


def check_plan(folder):
    plan = read(folder/'plan.json')
    if plan['code_sha256'] != code_hashes() or plan['inputs_sha256'] != sha(folder/'inputs.jsonl') or plan['sample_sha256'] != sha(folder/'sample.json'):
        raise ValueError('Frozen protocol or input files changed; prepare a new experiment')
    if plan['instruction_sha256'] != digest(INSTRUCTION) or plan['schema_sha256'] != digest(Verdict.model_json_schema()):
        raise ValueError('Frozen inference contract changed')
    return plan


def provider_folder(folder, settings):
    return folder/(settings.provider+'-'+digest(settings.public())[:12])


@contextmanager
def exclusive(folder):
    lock = folder/'.running'
    with lock.open('x', encoding='ascii') as handle:
        handle.write('Single inference process; remove only after confirming process has stopped.\n')
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


def run(root, run_id, settings, client=None):
    folder = run_folder(root, run_id)
    plan = check_plan(folder)
    destination = provider_folder(folder, settings)
    destination.mkdir(exist_ok=True)
    if (destination/'inference_lock.json').exists():
        raise FileExistsError('Inference already locked; evaluate the existing result')
    owned = client is None
    client = client or Client(settings)
    try:
        verified = client.verify_free()
        config = {'settings': settings.public(), 'verified_provider': verified, 'plan_sha256': sha(folder/'plan.json')}
        if (destination/'provider.json').exists():
            if read(destination/'provider.json') != config:
                raise ValueError('Provider/model identity changed on resume')
        else:
            write(destination/'provider.json', config)
        inputs = [json.loads(line) for line in (folder/'inputs.jsonl').read_text(encoding='utf-8').splitlines()]
        if len(inputs) != plan['sample_size'] or len({i['sample_id'] for i in inputs}) != len(inputs):
            raise ValueError('Invalid input manifest')
        with exclusive(destination):
            path = destination/'responses.jsonl'
            existing = {}
            if path.exists():
                for line in path.read_text(encoding='utf-8').splitlines():
                    record = json.loads(line)
                    if record['sample_id'] in existing:
                        raise ValueError('Duplicate inference record')
                    existing[record['sample_id']] = record
            if not set(existing) <= {i['sample_id'] for i in inputs}:
                raise ValueError('Foreign inference record')
            def infer_one(item):
                result = {'sample_id': item['sample_id'], 'status': 'error', 'verdict': None}
                try:
                    if settings.provider == 'evren' and client.verify_free() != verified:
                        raise ProviderError('Provider pricing/model identity changed')
                    answer = client.infer(item['payload'])
                    result.update(answer)
                    result['verdict'] = validate_verdict(answer['text'], item['payload'])
                    result['status'] = 'ok'
                except (ProviderError, ValueError, KeyError, TypeError, IndexError) as exc:
                    # Exception names only: raw provider errors may disclose credentials.
                    result['error_type'] = type(exc).__name__
                    if isinstance(exc, ProviderError):
                        result['error_code'] = str(exc)
                return result
            pending = [item for item in inputs if item['sample_id'] not in existing]
            with path.open('a', encoding='utf-8') as handle, ThreadPoolExecutor(max_workers=settings.public()['parallel_requests']) as pool:
                futures = [pool.submit(infer_one, item) for item in pending]
                for future in as_completed(futures):
                    result = future.result()
                    handle.write(canonical(result)+'\n')
                    handle.flush()
                    existing[result['sample_id']] = result
                    valid = sum(r['status'] == 'ok' for r in existing.values())
                    print(f'{settings.provider}: {len(existing)}/{len(inputs)} completed; {valid} valid', flush=True)
            lock = {'responses_sha256': sha(path), 'provider_sha256': sha(destination/'provider.json'),
                    'plan_sha256': sha(folder/'plan.json'), 'records': len(existing),
                    'valid_answers': sum(r['status'] == 'ok' for r in existing.values())}
            write(destination/'inference_lock.json', lock)
        return destination
    finally:
        if owned:
            client.close()


def evaluate(root, run_id, settings):
    folder = run_folder(root, run_id)
    plan = check_plan(folder)
    destination = provider_folder(folder, settings)
    lock = read(destination/'inference_lock.json')
    for field, path in [('responses_sha256', destination/'responses.jsonl'),
                        ('provider_sha256', destination/'provider.json'), ('plan_sha256', folder/'plan.json')]:
        if sha(path) != lock[field]:
            raise ValueError('Inference artifacts differ from their lock')
    responses = {r['sample_id']: r for r in [json.loads(line) for line in (destination/'responses.jsonl').read_text(encoding='utf-8').splitlines()]}
    rows = read(folder/'sample.json')
    population = Population(root)
    if population.baseline_lock != plan['baseline_prediction_lock']:
        raise ValueError('ML baseline changed')
    labels = population.labels()  # First evaluator-label read in this workflow.
    sources = paired_report(rows, responses, labels)
    for source, data in sources.items():
        group = population.rows.loc[population.rows.source.eq(source)]
        truth = [labels[(r.cohort, r.identity)] for r in group.itertuples()]
        data['full_population_ml'] = summary(truth, group.baseline_class.tolist())
    provider = read(destination/'provider.json')
    report = {'version': VERSION, 'run_id': run_id, 'provider': provider['settings']['provider'],
        'model': provider['settings']['model'], 'model_identity': provider['verified_provider'],
        'system2_used': lock['valid_answers'] > 0, 'valid_answers': lock['valid_answers'],
        'status': 'completed' if lock['valid_answers'] == len(rows) else 'partial' if lock['valid_answers'] else 'failed',
        'sample_size': len(rows), 'synthetic': True, 'new_blind_test': False, 'population_exact_llm': False,
        'legal_validation': False, 'real_company_validated': False, 'sources': sources,
        'settings': provider['settings'], 'sampling_cells': plan['sampling_cells'],
        'returned_models': sorted({r['returned_model'] for r in responses.values() if r.get('returned_model')}),
        'gateway_routed_models': sorted({r['usage']['evren']['routed_model'] for r in responses.values()
            if (r.get('usage') or {}).get('evren', {}).get('routed_model')}),
        'plan_sha256': sha(folder/'plan.json'), 'inference_lock_sha256': sha(destination/'inference_lock.json'),
        'limits': plan['limits'], 'uncertainty_intervals': 'Not estimated in this exploratory pilot; no superiority claim.',
        'llm_abstention_policy': 'Count as no target alarm, retaining all positives in recall denominator.',
        'hybrid_abstention_policy': 'Keep frozen ML decision on abstention, invalid citation, invalid JSON or technical failure.',
        'usage': {'input_tokens': sum((r.get('usage') or {}).get('input_tokens', (r.get('usage') or {}).get('prompt_tokens', 0)) or 0 for r in responses.values()),
                  'output_tokens': sum((r.get('usage') or {}).get('output_tokens', (r.get('usage') or {}).get('completion_tokens', 0)) or 0 for r in responses.values()),
                  'elapsed_seconds': sum(r.get('elapsed_seconds', 0) for r in responses.values())}}
    write(destination/'report.json', report)
    write(destination/'evaluation_lock.json', {'report_sha256': sha(destination/'report.json'),
          'inference_lock_sha256': sha(destination/'inference_lock.json'), 'plan_sha256': sha(folder/'plan.json')})
    return report


def publish(root, run_id, settings):
    folder = run_folder(root, run_id)
    check_plan(folder)
    destination = provider_folder(folder, settings)
    report = read(destination/'report.json')
    evaluation_lock = read(destination/'evaluation_lock.json')
    if evaluation_lock['report_sha256'] != sha(destination/'report.json') or evaluation_lock['plan_sha256'] != sha(folder/'plan.json'):
        raise ValueError('Evaluated result changed')
    if report['inference_lock_sha256'] != sha(destination/'inference_lock.json') or evaluation_lock['inference_lock_sha256'] != sha(destination/'inference_lock.json'):
        raise ValueError('Result lock differs')
    public = Path(root).resolve()/'docs'/'benchmarks'/VERSION
    public.mkdir(parents=True, exist_ok=True)
    name = run_id+'-'+destination.name+'.json'
    write(public/name, report)
    index = public/'index.json'
    records = read(index)['reports'] if index.exists() else []
    records.append({'file': name, 'sha256': sha(public/name)})
    temporary = public/'index.tmp'
    temporary.write_text(canonical({'version': VERSION, 'reports': records})+'\n', encoding='utf-8')
    temporary.replace(index)
    return public/name


def main():
    parser = argparse.ArgumentParser(description='Free/local System2 paired pilot')
    parser.add_argument('phase', choices=['prepare', 'probe', 'run', 'evaluate', 'publish'])
    parser.add_argument('--root', default='.')
    parser.add_argument('--run-id', default='pilot-20261028')
    parser.add_argument('--size', type=int, default=100)
    parser.add_argument('--seed', type=int, default=2209)
    parser.add_argument('--provider', choices=['ollama', 'evren'], default='ollama')
    parser.add_argument('--model', default='qwen3.5:9b-q8_0')
    parser.add_argument('--key-file')
    args = parser.parse_args()
    settings = Settings(args.provider, args.model, args.key_file)
    if args.phase == 'prepare':
        result = prepare(args.root, args.run_id, args.size, args.seed)
        print(f'Frozen pilot: {result["sample_size"]} records', flush=True)
    elif args.phase == 'probe':
        client = Client(settings)
        try:
            print(canonical(client.verify_free()))
        finally:
            client.close()
    elif args.phase == 'run':
        print(run(args.root, args.run_id, settings))
    elif args.phase == 'evaluate':
        result = evaluate(args.root, args.run_id, settings)
        print(canonical({'status': result['status'], 'valid_answers': result['valid_answers'],
                         'sources': {k: v['sample'] for k,v in result['sources'].items()}}))
    else:
        print(publish(args.root, args.run_id, settings))


if __name__ == '__main__':
    main()
