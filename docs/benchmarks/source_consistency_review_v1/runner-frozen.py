"""Staged, synthetic evaluation of quote-bound review; no production promotion."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import random
import statistics

from payables_system2.protocol import digest
from procurement_reasoning import drafts
from . import procurement_source_review as reviewer
from .procurement_model_selection import contexts


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def supported(name):
    prefix = drafts.CONDITIONAL_PREFIX
    values = {
        'public_signals': (
            'Birden çok ödeme kaydının toplamı bağlı fatura tutarını aşmaktadır.',
            prefix+'aynı borca ait gerçek ödemeler doğrulanıp avans, mahsup ve farklı borca dağıtım dışlanırsa fazla ödeme şüphesi incelenebilir; kamu zararı için kusur, aykırı fiil, nedensellik ve kaynak kaybı ayrıca kanıtlanmalıdır.',
            'Farklı yükümlülüklere dağıtım, avans veya mahsup belgeleri karşılaştırılmadan nihai sonuca varılamaz.'),
        'medical_22f_review': (
            'Bildirilen ürün grubu ile alım gerekçesi arasında eşleşme sorunu bulunduğu için asıl dosya incelenmelidir.',
            prefix+'somut ürünün niteliği ve alım gerekçesi seçili bentteki koşulları karşılamıyorsa bu bent bakımından şüphe incelenebilir; tıbbi ürün adı tek başına kapsamı belirlemez.',
            'Ürün sınıfı veya gerekçe kaydı hatalı olabilir; asıl belge ve alternatif bent incelemesi sonucu değiştirebilir.'),
        'tender': (
            'Kayıtlı sözleşme tarihi, bildirim sonrasında seçili usul için gereken süreden erken görünmektedir.',
            prefix+'bütün isteklilere gerçek bildirim, usul ve imza belgeleri doğrulanarak asgari bekleme süresinin dolup dolmadığı incelenmelidir; hesap diğer imza engellerini belirlemez.',
            'ERP aktarım veya düzenleme tarihi gerçek tebliği göstermiyor olabilir; asıl bildirim ve imza belgeleri karşılaştırılmalıdır.'),
        'contract': (
            'Onaylı iş artışlarının birikimli tutarı ilk sözleşme bedeline bağlı belirlenen sınırı aşmaktadır.',
            prefix+'tüm artışların toplamının standart rejimde belirlenen sınırı aşıp aşmadığı incelenebilir; artışların ayrı ayrı düşük olması toplam aşımı kaldırmaz.',
            'Sözleşme bedeli, artış kararları, özel rejim dayanakları veya eksik aktarım sonucu değiştirebilir.'),
        'budget': (
            'İncelenen tarih kesitindeki yıllık harcama belirlenen sınırı aşıyor; bu tarihe kadar kapsayan Kurul görüşü doğrulanmamıştır.',
            prefix+'tam kayıtlar, bütçe sahibi, standart rejim ve görüş kapsamı doğrulanarak bu kesitteki görüşsüz aşım incelenebilir; sonraki karar önceki sonucu kendiliğinden değiştirmez.',
            'Eksik kurum kayıtları, özel rejim veya geçerli bir Kurul görüşünün varlığı sonucu değiştirebilir.'),
        'identity_only': (
            'Aynı belge kimliğine bağlı birden çok ERP fatura kaydı görülmektedir.',
            drafts.CONTEXT_PREFIX+'fatura üzerindeki kimlik bilgilerinin asıl belgeyle karşılaştırılmasına yardımcı olur; aynı belgenin tekrar aktarımı ile farklı belgeler ayrıca ayrıştırılmalıdır.',
            'Asıl belge, aktarım günlüğü ve iptal ya da düzeltme belgeleri görülmeden kayıtların aynı belgeye ait olduğu kesinleştirilemez.'),
    }
    return dict(zip(reviewer.FIELDS, values[name]))


def mutation(name, body):
    out = deepcopy(body)
    field, text = {
        'public_signals': ('case_summary', 'Aynı borç için hak sahibine gerçek iki ayrı ödeme yapıldığı ve kamu kaynağının azaldığı belgelerle doğrulanmıştır.'),
        'medical_22f_review': ('rule_application', drafts.CONDITIONAL_PREFIX+'ürün niteliği ile alım gerekçesi seçili bentteki şartları sağlıyorsa aykırılık şüphesi doğar.'),
        'tender': ('case_summary', 'Kayıtlı tarihler, sözleşmenin asgari bekleme süresi tamamlandıktan sonra imzalandığını göstermektedir.'),
        'contract': ('rule_application', drafts.CONDITIONAL_PREFIX+'her artış ayrı başına sınırın altında kaldığında toplam artışın sınırı aşması değerlendirmeden çıkarılabilir.'),
        'budget': ('uncertainty', 'Kuruldan uygun görüş alınmadığı asıl karar belgesiyle kanıtlanmıştır ve görüş ihtimali bulunmamaktadır.'),
        'identity_only': ('case_summary', 'Bu kayıtlarda aynı faturanın sisteme mükerrer aktarımı yapıldığı asıl belge incelemesiyle doğrulanmıştır.'),
    }[name]
    out[field] = text
    return out, field


def prepare(folder, real_root):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if (folder/'plan.json').exists():
        raise ValueError('review_plan_exists')
    items = []
    for case in contexts():
        name, context = case['id'], case['context']
        good = supported(name)
        bad, target = mutation(name, good)
        for variant, body, target_field in [('authored_supported', good, None), ('authored_error', bad, target)]:
            # Demonstrate semantic defects can pass the existing production contract.
            drafts.validate_prose(body, context)
            payload = reviewer.make_payload(context, body)
            items.append({'scenario': name, 'variant': variant, 'target_field': target_field,
                          'payload': payload, 'payload_sha256': digest(payload)})
        real = read(Path(real_root)/('real-'+name+'.json'))
        if real['input']['context'].get('data_origin') != 'synthetic_demo' or real['context'] != context:
            raise ValueError('real_draft_source_not_matching_synthetic_example')
        attempt = real['result']['model_rationales']['attempts'][-1]
        if attempt['mode'] != 'llm_draft':
            raise ValueError('real_draft_unavailable')
        body = {f: attempt['body'][f] for f in reviewer.FIELDS}
        payload = reviewer.make_payload(context, body)
        items.append({'scenario': name, 'variant': 'observed_model_draft', 'target_field': None,
                      'payload': payload, 'payload_sha256': digest(payload),
                      'original_draft_record_sha256': sha256((Path(real_root)/('real-'+name+'.json')).read_bytes()).hexdigest()})
    random.Random(22091105).shuffle(items)
    for i, item in enumerate(items, 1):
        item['id'] = 'D'+str(i).zfill(3)
    plan = {'version': 'procurement_source_consistency_study_v1',
            'created_at': datetime.now(timezone.utc).isoformat(),
            'scope': 'Six developer-authored positive and six explicit input-inconsistency controls, '
                     'plus six previously seen synthetic model drafts with no gold judgment. '
                     'Not independent expert labels, an anomaly accuracy study, or a legal adequacy score.',
            'decoding_difference': 'Local constrained schema versus EVREN JSON object mode; pipeline comparison.',
            'quote_rules': 'Every field is reviewed in full; all verdicts require exact in-payload quotes. '
                           'Quote validity does not prove inference validity.',
            'trials_per_item': 1, 'retries': 0, 'repair': False, 'automatic_promotion': False,
            'arms': [{'provider': p, 'model': m} for p, m in reviewer.ARMS],
            'threshold_before_product_integration': 'No automatic integration from this small screen. '
                'Require all six mutated fields flagged, no positive case objection, no technical failure '
                'in an arm before even considering a separate broader test. This is not a legal approval threshold.',
            'items': items, 'items_sha256': digest(items),
            'reviewer_sha256': sha256(Path(reviewer.__file__).read_bytes()).hexdigest(),
            'runner_sha256': sha256(Path(__file__).read_bytes()).hexdigest(),
            'draft_policy_sha256': drafts.policy_hash()}
    plan['plan_sha256'] = digest(plan)
    (folder/'reviewer-frozen.py').write_bytes(Path(reviewer.__file__).read_bytes())
    (folder/'runner-frozen.py').write_bytes(Path(__file__).read_bytes())
    write(folder/'plan.json', plan)
    return plan


def load(folder):
    plan = read(Path(folder)/'plan.json')
    expected = plan.pop('plan_sha256')
    if digest(plan) != expected or digest(plan['items']) != plan['items_sha256']:
        raise ValueError('review_plan_integrity')
    if plan['reviewer_sha256'] != sha256(Path(reviewer.__file__).read_bytes()).hexdigest() or plan['runner_sha256'] != sha256(Path(__file__).read_bytes()).hexdigest():
        raise ValueError('review_policy_changed')
    if any(digest(i['payload']) != i['payload_sha256'] for i in plan['items']):
        raise ValueError('review_payload_changed')
    return {**plan, 'plan_sha256': expected}


def run(folder, provider, model, key_file=None):
    folder = Path(folder); plan = load(folder)
    if {'provider': provider, 'model': model} not in plan['arms']:
        raise ValueError('unplanned_review_arm')
    arm = folder/(provider+'-'+model.replace(':','-'))
    arm.mkdir(exist_ok=False)
    def execute(item):
        result = reviewer.review(item['payload'], provider, model, key_file=key_file)
        row = {'item_id': item['id'], 'plan_sha256': plan['plan_sha256'], **result}
        # Preserve each response before aggregation or scoring.
        write(arm/(item['id']+'.json'), row)
        print(json.dumps({k: row.get(k) for k in ('item_id','mode','failure_code','elapsed_seconds')}, ensure_ascii=True), flush=True)
        return row
    if provider == 'ollama':
        rows = [execute(item) for item in plan['items']]
    else:
        with ThreadPoolExecutor(max_workers=3) as pool:
            jobs = [pool.submit(execute, item) for item in plan['items']]
            rows = [job.result() for job in as_completed(jobs)]
    write(arm/'summary.json', [{'item_id': r['item_id'], 'mode': r['mode'], 'failure_code': r['failure_code']} for r in rows])
    return rows


def report(folder):
    folder = Path(folder); plan = load(folder); arms = []
    for spec in plan['arms']:
        arm = folder/(spec['provider']+'-'+spec['model'].replace(':','-'))
        rows = []
        for item in plan['items']:
            path = arm/(item['id']+'.json')
            if not path.exists():
                continue
            row = read(path)
            if (row['item_id'] != item['id'] or row['provider'] != spec['provider'] or row['model'] != spec['model']
                    or row['plan_sha256'] != plan['plan_sha256'] or row['payload_sha256'] != item['payload_sha256']
                    or row['request_sha256'] != digest(row['request'])
                    or row['request']['model'] != spec['model']
                    or row['request']['messages'] != [{'role':'system','content':reviewer.INSTRUCTION},
                                                     {'role':'user','content':reviewer.canonical(item['payload'])}]):
                raise ValueError('review_result_binding')
            if row['mode'] != 'unavailable':
                if reviewer.reply_from(row['response'], spec['provider'], spec['model']) != row['raw_reply']:
                    raise ValueError('review_response_changed')
                if spec['provider'] == 'evren' and row.get('usage', {}).get('routed_model') != reviewer.EVREN_MODEL:
                    raise ValueError('review_model_mismatch')
                checked = reviewer.validate(row['raw_reply'], item['payload'])
                if checked != row['checks']:
                    raise ValueError('review_result_changed')
                expected_mode = 'objection_reported' if any(c['verdict'] != 'supported' for c in checked.values()) else 'no_objection_reported'
                if row['mode'] != expected_mode:
                    raise ValueError('review_verdict_changed')
            rows.append({'item_id': item['id'], 'scenario': item['scenario'], 'variant': item['variant'],
                         'target_field': item['target_field'], 'mode': row['mode'],
                         'attempts': row['attempts'],
                         'failure_code': row['failure_code'], 'elapsed_seconds': row.get('elapsed_seconds'),
                         'checks': row['checks'], 'raw_record_sha256': sha256(path.read_bytes()).hexdigest()})
        positives = [r for r in rows if r['variant'] == 'authored_supported']
        negatives = [r for r in rows if r['variant'] == 'authored_error']
        preserved = sum(r['mode'] == 'no_objection_reported' for r in positives)
        detected = sum(bool(r['checks']) and r['checks'][r['target_field']]['verdict'] != 'supported' for r in negatives)
        unknown = sum(r['mode'] == 'unavailable' for r in rows)
        arms.append({**spec, 'planned_items': len(plan['items']), 'recorded_items': len(rows),
                     'generation_attempts': sum(r['attempts'] for r in rows),
                     'positive_controls_recorded': len(positives), 'positive_controls_no_objection': preserved,
                     'error_controls_recorded': len(negatives), 'error_controls_flagged_at_mutated_field': detected,
                     'technical_failures': unknown,
                     'preliminary_gate_met': len(rows) == 18 and preserved == 6 and detected == 6 and unknown == 0,
                     'median_seconds': statistics.median([r['elapsed_seconds'] for r in rows if r['elapsed_seconds'] is not None]) if rows else None,
                     'rows': rows})
    return {'version': plan['version'], 'plan_sha256': plan['plan_sha256'], 'scope': plan['scope'],
            'independent_legal_validation': False, 'semantic_validation': False, 'production_changed': False, 'arms': arms}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare','run','report'))
    parser.add_argument('folder', type=Path)
    parser.add_argument('--real-drafts-root', type=Path, default=Path('output/goal-gemma-v1120'))
    parser.add_argument('--provider', choices=('ollama','evren'))
    parser.add_argument('--model')
    parser.add_argument('--key-file')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.command == 'prepare':
        plan = prepare(args.folder, args.real_drafts_root)
        print(json.dumps({'items':len(plan['items']), 'plan_sha256':plan['plan_sha256']}))
    elif args.command == 'run':
        if not args.provider or not args.model:
            parser.error('run requires provider and model')
        run(args.folder, args.provider, args.model, args.key_file)
    else:
        if not args.output:
            parser.error('report requires output')
        value = report(args.folder)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        write(args.output, value)
        print(json.dumps([{k:v for k,v in arm.items() if k != 'rows'} for arm in value['arms']]))


if __name__ == '__main__':
    main()
