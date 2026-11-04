"""Dated annual 21/f + 22/d reviews, including the Tebliğ's low-budget exceptions."""
from collections import Counter
from copy import deepcopy
from datetime import date
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

from payables_system2.protocol import digest
from procurement_reasoning.core import packet, default_selection, validate_selection
from . import VERSION
from .schemas import BudgetRequest
from .sources import verify, limit_at

TITLE = 'Yıllık 21/f ve 22/d harcamaları · ödenek ve uygun görüş'
LIMITATIONS = [
    'Yalnız 4734 m.62/ı ve 1.1.2021 başlangıçlı Tebliğin seçili hükümleri. Kayıt yokluğu hukuki uygunluk kararı değildir.',
    'Mal, hizmet ve yapım ödenekleri ayrı tutulur. Bağımsız döner sermaye bütçeleri birleştirilmez; gerçek bütçe sahibi ve konsolidasyon dayanağı belgeyle doğrulanmalıdır.',
    'Kontrol, KDV hariç olduğu açıkça bildirilen harcamalar ve alım türüne ait onaylı toplam ödenek üzerinden yapılır. KDV, kur, iade veya mahsup dönüşümü yapılmaz.',
    'Aynı gün değişen ödenekler için mümkün tutarlar birlikte değerlendirilir. İşlem sırası sonucu değiştiriyorsa çekimser kalınır.',
    'Kurul görüşünün gerçekliği doğrulanmaz; yıl, idare, alım türü, belgeyle karşılaştırıldığı bildirilen kapsam ve yıllık toplamı karşılayan izin tutarı gerekir.',
    'Genel temsil/ağırlama etiketi istisna değildir. Yalnız bu faaliyetler kapsamındaki belgeli konaklama, seyahat ve iaşe giderleri 22/d yıllık toplamından çıkarılır; diğer türler parasal hesaba yönelir, belirsiz tür/dayanakta çekimser kalınır. Aynı istisna 21/f giderlerine uygulanmaz.',
    'Önceki aşım, sonraki ödenek artışı veya geç tarihli karar ile silinmez. Sadece verilen kayıtların tarihleri ve yıl sonu/denetim kesiti incelenir.',
]


def rules_id():
    root = Path(__file__).parent
    return digest({p.name: sha256(p.read_bytes()).hexdigest() for p in sorted([*root.glob('*.py'), root/'source_registry.json'])})


def approval_threshold(appropriation, category, limits):
    """No opinion requirement in 4/5; otherwise include 4/6 before comparing."""
    allowance = limits['direct_22d'] + (limits['negotiated_21f'] if category != 'works' else Decimal(0))
    percentage = appropriation * Decimal('0.10')
    if appropriation <= allowance:
        return {'requires_opinion_above': None, 'percentage_amount': percentage,
                'low_budget_allowance': allowance, 'basis': '62i-4-5'}
    return {'requires_opinion_above': max(percentage, allowance), 'percentage_amount': percentage,
            'low_budget_allowance': allowance, 'basis': '62i-4-6' if percentage <= allowance else '62i-4-2'}


def appropriation_candidates(scope, day):
    known = [r for r in scope.appropriations if r.effective_date <= day]
    if not known: return [None], []
    latest = max(r.effective_date for r in known)
    rows = [r for r in known if r.effective_date == latest]
    candidates = [r.amount for r in rows]
    if latest == day and not all(r.start_of_day_confirmed for r in rows):
        earlier = [r for r in known if r.effective_date < day]
        if earlier:
            previous = max(r.effective_date for r in earlier)
            old = [r for r in earlier if r.effective_date == previous]
            candidates.extend(r.amount for r in old); rows += old
        else: candidates.append(None)
    return list(dict.fromkeys(candidates)), rows


def opinion_resolution(scope, day, total):
    possible = False; links = []; missing = []
    for opinion in scope.opinions:
        if (opinion.decision_date > day or opinion.year != scope.year or opinion.decision_date.year != scope.year
                or opinion.budget_owner_id != scope.budget_owner_id or opinion.category not in (scope.category, 'unknown')):
            continue
        links.append(opinion.id)
        if opinion.status in ('pending', 'denied') or opinion.authority == 'other' or opinion.scope_matches == 'no':
            continue
        if (opinion.status != 'granted' or opinion.authority != 'public_procurement_board' or opinion.category == 'unknown'
                or opinion.scope_matches != 'yes' or not opinion.reference or not opinion.scope_reference
                or opinion.approved_annual_total is None):
            possible = True; missing.append('Kurul görüşünün karar, kapsam, idare/alım türü ve karşılaştırılabilir yıllık izin tutarı'); continue
        if opinion.approved_annual_total < total: continue
        if opinion.decision_date == day and not (opinion.before_same_day_spending_confirmed and opinion.timing_reference):
            possible = True; missing.append('Aynı gün verilen Kurul kararı ile harcamaların belgeyle doğrulanan sırası'); continue
        return 'covered', links, []
    if possible or not scope.opinions_complete:
        if not scope.opinions_complete: missing.append('İlgili yıl, bütçe sahibi ve alım türüne ait bütün Kurul görüşlerinin tamlığı')
        return 'unknown', links, list(dict.fromkeys(missing))
    return 'not_covered', links, []


def compute(request, base_hash, source=None):
    body = BudgetRequest.model_validate(request)
    source = deepcopy(source or verify())
    excerpts = {e['id']: e for e in source['excerpts']}
    checks, entries, evidence = [], [], []
    context = body.context
    excluded_scope = (context.country == 'foreign' or context.institution_type in ('private_hospital', 'private_company')
                      or context.procurement_scope == 'exempt')
    for index, scope in enumerate(body.scopes, 1):
        prefix = f'B{index}'
        evidence.append({'id': prefix, 'table': 'budgets', 'record': scope.model_dump(mode='json', exclude={'appropriations', 'spending', 'opinions'})})
        for table in ('appropriations', 'spending', 'opinions'):
            for row in getattr(scope, table):
                evidence.append({'id': prefix+':'+table+':'+row.id, 'table': table, 'record': row.model_dump(mode='json', exclude_none=True)})
        scoped = [r for r in scope.spending if r.budget_owner_id == scope.budget_owner_id
                  and r.category in (scope.category, 'unknown') and r.spending_date.year == scope.year]
        ignored = len(scope.spending)-len(scoped)
        checkpoints = {r.spending_date for r in scoped} | {r.effective_date for r in scope.appropriations}
        checkpoints |= {r.decision_date for r in scope.opinions if r.decision_date.year == scope.year
                        and r.year == scope.year and r.budget_owner_id == scope.budget_owner_id
                        and r.category in (scope.category, 'unknown')}
        end = min(context.audit_date, date(scope.year, 12, 31)); checkpoints.add(end)
        for day in sorted(d for d in checkpoints if d <= end):
            cid = prefix+':'+day.isoformat()
            missing = []
            if context.country != 'TR' or context.institution_type not in ('public_hospital', 'public_entity') or context.procurement_scope != 'included' or not context.scope_reference:
                missing.append('Türkiye kamu ihale kapsamı ve kurum statüsü dayanağı')
            if scope.budget_holder_confirmed != 'yes' or scope.budget_kind == 'unknown' or not scope.scope_reference:
                missing.append('Gerçek bütçe sahibi, alım türü ve bağımsız/konsolide bütçe sınırının belge dayanağı')
            if scope.standard_regime != 'yes': missing.append('Standart limit/ödenek rejimi; özel düzenleme bulunmadığının belgeyle değerlendirilmesi')
            if not scope.location_reference: missing.append('22/d limitine esas büyükşehir/diğer idare konumu dayanağı')
            if not scope.calculation_basis_reference: missing.append('KDV hariç harcama ve onaylı toplam ödenek hesaplama esası')
            if not scope.appropriations_complete: missing.append('İlgili alım türünün başlangıç ve değişiklik ödeneklerinin tamlığı')
            if not scope.spending_complete: missing.append('Bütçe sahibinin yılbaşından bu tarihe bütün ilgili birim harcamalarının tamlığı')
            limits = limit_at(source, day, scope.limit_location)
            if limits is None: missing.append('Bu tarihte doğrulanmış 21/f ve 22/d standart limitleri ve idare konumu')
            amounts, allocations = appropriation_candidates(scope, day)
            if None in amounts: missing.append('Harcama tarihinden önce geçerli toplam ödenek ve aynı gün işlem sırası')
            if any(not r.reference for r in allocations): missing.append('Her ilgili ödenek kaydının asıl belge referansı')
            through = [r for r in scoped if r.spending_date <= day]
            active = []; noncomparable = False
            representation_counts = {'other': 0, 'excluded': 0, 'uncertain': 0}
            keys = Counter(r.transaction_key for r in through if r.status == 'completed' and r.transaction_key)
            for row in through:
                if row.status in ('cancelled', 'pending') or row.procedure == 'other': continue
                if row.status in ('unknown', 'reversal') or row.procedure == 'unknown' or row.category == 'unknown':
                    missing.append('Bilinmeyen sınıflama ve iade/ters kayıtların yıllık harcama mutabakatı'); noncomparable = True; continue
                if not row.transaction_key or keys[row.transaction_key] != 1:
                    missing.append('Her harcama için tekil gerçek ERP gider hareketi anahtarı; yinelenen aktarım mutabakatı')
                if not row.reference: missing.append('Her harcamanın belge ve aktarım referansı')
                if row.procedure == 'direct_22d' and row.purpose == 'representation':
                    if row.representation_kind in ('accommodation', 'travel', 'subsistence') and row.representation_reference:
                        representation_counts['excluded'] += 1
                        continue
                    if row.representation_kind != 'other':
                        representation_counts['uncertain'] += 1
                        missing.append('Temsil/ağırlama giderinin konaklama, seyahat veya iaşe türü ve istisna kapsamını destekleyen belge dayanağı')
                        noncomparable = True
                    else:
                        representation_counts['other'] += 1
                if row.procedure == 'negotiated_21f' and scope.category == 'works':
                    missing.append('Yapım olarak bildirilen kaydın 21/f alım türü sınıflamasının doğrulanması'); noncomparable = True; continue
                if row.procedure == 'direct_22d' and row.purpose == 'unknown':
                    missing.append('22/d kaydının parasal alım mı, belgeli temsil/ağırlama konaklama-seyahat-iaşe istisnası mı olduğunun doğrulanması'); noncomparable = True
                row_limit = limit_at(source, row.spending_date, scope.limit_location)
                if row_limit is None:
                    missing.append('Her harcamanın kendi tarihinde doğrulanmış standart yöntem limiti')
                elif row.amount > row_limit['negotiated_21f' if row.procedure == 'negotiated_21f' else 'direct_22d']:
                    missing.append('Bildirilen yöntemin tek alım parasal limitini aşan kaydın yöntem/özel rejim dayanağı')
                if row.currency != 'TRY' or row.vat_basis != 'excluding_vat':
                    missing.append('TRY ve KDV hariç olduğu doğrulanan harcama tutarları; dönüşüm yapılmaz'); noncomparable = True
                active.append(row)
            total = None if noncomparable else sum((r.amount for r in active), Decimal(0))
            if total is not None and total > 0 and amounts == [Decimal(0)]:
                missing.append('Sıfır ödeneğe karşı pozitif harcamanın bütçe ve kayıt dayanağı; başka bütçe ihlalleri bu dar kontrolün dışında')
            thresholds = [approval_threshold(a, scope.category, limits) for a in amounts if a is not None] if limits else []
            decisions = {total > t['requires_opinion_above'] if t['requires_opinion_above'] is not None else False for t in thresholds} if total is not None else set()
            if len(decisions) > 1: missing.append('Aynı gün ödenek değişikliği ve harcama sırası sonucu değiştiriyor')
            needs_opinion = decisions == {True}
            resolution, opinion_ids, opinion_missing = opinion_resolution(scope, day, total) if needs_opinion and total is not None else ('not_evaluated' if not decisions else 'not_required', [], [])
            if resolution == 'unknown': missing += opinion_missing
            missing = list(dict.fromkeys(missing))
            status = 'excluded' if excluded_scope else 'insufficient_evidence' if missing else 'review_candidate' if needs_opinion and resolution == 'not_covered' else 'no_signal'
            observation = ('Yıllık harcama, düşük ödenek istisnaları da uygulandıktan sonra uygun görüş gerektiren sınırı aşıyor; bu tarihe kadar kapsayan Kurul görüşü doğrulanmadı.' if status == 'review_candidate' else
                           'Ödenek, harcama, tarih veya Kurul görüşü zinciri tamamlanamadı.' if status == 'insufficient_evidence' else
                           'Bu tarih kesitinde 62/ı yönünden görüşsüz aşım işareti oluşmadı; hukuki uygunluk kararı değildir.' if status == 'no_signal' else 'Bildirilen kurum veya ülke bu kamu ihale kontrolünün dışında.')
            links = [prefix]+[prefix+':spending:'+r.id for r in through]+[prefix+':appropriations:'+r.id for r in allocations]+[prefix+':opinions:'+i for i in opinion_ids]
            category_label = {'goods': 'Mal', 'services': 'Hizmet', 'works': 'Yapım'}[scope.category]
            values = [('İncelenen tarih kesiti', day.isoformat()), ('Bütçe sahibi / yıl / alım türü', f'{scope.budget_owner_id} / {scope.year} / {category_label}'),
                      ('Bu tarihe kadar karşılaştırılabilir 21/f ve 22/d harcaması', f'{total:.2f} TRY' if total is not None else 'Hesaplanmadı'),
                      ('Bu tarihte mümkün onaylı toplam ödenekler', ' · '.join('Bilinmiyor' if a is None else f'{a:.2f} TRY' for a in amounts)),
                      ('Ödeneğin yüzde 10 karşılıkları', ' · '.join(f"{t['percentage_amount']:.2f} TRY" for t in thresholds) or 'Hesaplanmadı'),
                      ('Tebliğ 4/5–4/6 standart limit karşılığı', f"{thresholds[0]['low_budget_allowance']:.2f} TRY" if thresholds else 'Hesaplanmadı')]
            if any(representation_counts.values()):
                values.append(('22/d temsil/ağırlama kayıtlarının sınıflaması',
                    f"Diğer tür beyanı: {representation_counts['other']}; belgeli konaklama/seyahat/iaşe istisnası: {representation_counts['excluded']}; tür veya dayanak belirsiz: {representation_counts['uncertain']}."))
            facts = [{'id': cid+f':F{i}', 'label': label, 'value': value, 'evidence_ids': links} for i, (label, value) in enumerate(values, 1)]
            check = {'id': cid, 'budget_id': scope.id, 'control': 'annual_budget_cap', 'title': TITLE, 'date': day.isoformat(),
                     'status': status, 'observation': observation, 'missing_information': missing, 'facts': facts,
                     'opinion_resolution': resolution, 'threshold_bases': sorted({t['basis'] for t in thresholds}),
                     'ignored_other_scope_records': ignored}
            checks.append(check)
            if status in ('no_signal', 'excluded'): continue
            state = 'conditional_concern' if status == 'review_candidate' else 'insufficient_basis'
            application = ('Bütçe sahibi, tam yıllık kayıtlar, standart rejim ve görüş kapsamı asıl belgelerle doğrulanırsa bu tarih kesitindeki harcamanın görüşsüz aşımı m.62/ı ve Tebliğ m.4 koşulları yönünden incelenebilir. Sonraki ödenek veya karar geçmiş sonucu kendiliğinden değiştirmez.'
                           if state == 'conditional_concern' else 'Kapsam, tarih veya hesaplama dayanağı eksik olduğundan bu hükümden aykırılık sonucu çıkarılmadı.')
            args = []
            for suffix, law, article, ids, summary in [
                ('law', source['law'], '62/1-(ı)', ['4734-62i'], 'Parasal limitli alımların yıllık toplamı, uygun Kurul görüşü bulunmadıkça ilgili ödenek oranı bakımından sınırlıdır.'),
                ('teblig', source['teblig'], '4/2–6, 5/3 ve 7–8, 6/4', ['62i-4-2', '62i-4-3', '62i-4-4', '62i-4-5', '62i-4-6', '62i-5-3', '62i-5-7', '62i-5-8', '62i-6-4'],
                 'Mal/hizmet/yapım ve bütçe sahipleri ayrılır; düşük ödenek istisnaları ve tarihli standart limitler dikkate alınır. Kurul görüşü yalnız ilgili takvim yılı ve kapsamı için değerlendirilir.')]:
                args.append({'id': cid+':'+suffix, 'source_id': 'TR-4734-62I' if suffix == 'law' else 'TR-62I-TEBLIG',
                             'role': 'normative_condition', 'state': state, 'law': law, 'article': article,
                             'norm_paraphrase': summary, 'rule_connection': observation, 'conditional_application': application,
                             'source_excerpts': [{**excerpts[i], 'verified': True} for i in ids]})
            questions = list(dict.fromkeys([*missing, 'Bütçe sahibi, alım türü ve bütün bağlı birimlerin tam yıllık harcama/ödenek kayıtları',
                                            'Asıl Kurul kararı, karar zamanı, ilgili yıl ve harcamaları karşılayan konu/tutar kapsamı',
                                            'İade, mahsup, özel limit ve kurum bütçe rejimi dayanakları']))
            entries.append({'finding_id': cid, 'budget_id': scope.id, 'control': 'annual_budget_cap', 'title': TITLE,
                            'status': status, 'state': state, 'observation': observation, 'facts': facts, 'evidence_ids': links,
                            'arguments': args, 'questions': [{'id': cid+f':Q{i}', 'text': q} for i,q in enumerate(questions, 1)],
                            'counterpoints': [{'id': cid+':C1', 'text': 'Eksik/yanlış kurum veya alım türü, özel rejim, belgeli geçerli Kurul görüşü, ödenek zamanı veya harcama düzeltmesi sonucu değiştirebilir.'}],
                            'legal_verdict': 'not_determined'})
    normalized = body.model_dump(mode='json', exclude_none=True)
    return {'version': VERSION, 'base_analysis_sha256': base_hash, 'input': normalized, 'input_sha256': digest(normalized),
            'rules_sha256': rules_id(), 'source': source, 'checks': checks, 'entries': entries, 'evidence': evidence,
            'limitations': LIMITATIONS, 'legal_validation': False, 'semantic_validation': False, 'confirmed_violation_count': None}


def assemble(request, base_hash, source=None, selection=None):
    value = compute(request, base_hash, source)
    payload = packet(value['entries'])
    selected = validate_selection(selection or default_selection(payload), payload)
    by_id = {s['finding_id']: s for s in selected['selections']}
    for entry in value['entries']: entry['selection'] = by_id.get(entry['finding_id'])
    value.update(mode='template', attempts=0, failure_code=None, telemetry=None)
    return {**value, 'review_sha256': digest(value)}
