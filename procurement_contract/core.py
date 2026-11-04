"""Contract execution signals with exact decimal arithmetic and scoped legal links."""
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

from payables_system2.protocol import digest
from procurement_reasoning.core import packet, default_selection, validate_selection
from . import VERSION
from .schemas import ContractRequest
from .sources import definition, at_dates

TITLES = {'increase_limit': 'Birikimli iş artışı sınırı', 'increase_conditions': 'İş artışının dayanak koşulları',
          'transfer_conditions': 'Sözleşme devrinin izin ve yeterlik koşulları'}
LIMIT = ('Yalnız standart 4735 kapsamındaki birim fiyatlı mal/hizmet alımlarında m.24 iş artışı ve m.16 devir koşulları. '
         'İş eksilişi ve fiyat farkı artıştan düşülmez; yapım, götürü/karma bedel ve özel/geçici rejimler değerlendirilmez. '
         'Üç yıllık devir geçmişi, fesih, yasaklama, tazminat ve teknik nitelik doğrulanmaz. İşaret yokluğu hukuki uygunluk değildir.')
CONDITIONS = {'unforeseen_necessity': 'Öngörülemeyen durum nedeniyle zorunluluk',
              'within_original_project': 'Sözleşmeye esas proje içinde kalma',
              'inseparable': 'İdareyi külfete sokmadan asıl işten teknik/ekonomik ayrılamama',
              'same_contractor': 'Aynı yükleniciye yaptırılma'}
TRANSFER = {'compulsory_reason': 'Zorunlu devir hali', 'initial_tender_qualifications': 'Devralanın ilk ihale şartlarını sağlaması'}


def rules_id():
    root = Path(__file__).parent
    return digest({n: sha256((root / n).read_bytes()).hexdigest()
                   for n in ('core.py', 'schemas.py', 'sources.py', 'source_registry.json')})


def compute(request, base_hash, source=None):
    request = ContractRequest.model_validate(request)
    source = deepcopy(source or definition())
    checks, entries, evidence = [], [], []
    context = request.context
    scoped = (context.country == 'TR' and context.institution_type in ('public_hospital', 'public_entity')
              and context.procurement_scope == 'included' and bool(context.scope_reference))
    out = (context.country == 'foreign' or context.procurement_scope == 'exempt'
           or context.institution_type in ('private_hospital', 'private_company'))
    for index, c in enumerate(request.contracts, 1):
        prefix = f'C{index}'
        evidence.append({'id': prefix, 'table': 'contracts', 'record': c.model_dump(mode='json')})
        excluded = (out or c.contract_scope == 'exempt' or c.procurement_method == 'direct'
                    or c.special_regime == 'present' or c.subject == 'construction'
                    or c.pricing in ('lump_sum', 'mixed'))
        common = []
        if not scoped: common.append('Türkiye kamu ihalesi kapsamı ve kurum dayanağı')
        if c.contract_scope != 'included' or not c.scope_reference: common.append('Sözleşmenin 4735 kapsamı ve belge dayanağı')
        if c.procurement_method != 'tender': common.append('İhale sonucu düzenlenmiş sözleşme olduğunun doğrulanması')
        if c.subject not in ('goods', 'services') or c.pricing != 'unit_price': common.append('Birim fiyatlı mal/hizmet sözleşme türü')
        if c.special_regime != 'none_declared': common.append('Özel/geçici rejim bulunmadığının doğrulanması')
        if not c.reference: common.append('İmzalı asıl sözleşmenin referansı')
        approved = sorted([r for r in c.increases if r.status == 'approved' and r.amount > 0], key=lambda r: r.id)
        transfers = sorted(c.transfers, key=lambda r: r.id)

        def emit(control, suffix, missing, signal, facts, observation, application, article, excerpt_ids, record_ids):
            cid = f'{prefix}:{control}{suffix}'
            status = 'excluded' if excluded else 'insufficient_evidence' if missing else 'review_candidate' if signal else 'no_signal'
            reason = 'Bu dar kontrolün dışında kalan kurum, sözleşme türü veya özel rejim.' if excluded else observation
            checks.append({'id': cid, 'contract_id': c.id, 'control': control, 'title': TITLES[control],
                           'status': status, 'reason': reason, 'missing_information': list(dict.fromkeys(missing))})
            if status in ('no_signal', 'excluded'): return
            state = 'conditional_concern' if status == 'review_candidate' else 'insufficient_basis'
            linked_facts = [{'id': cid + f':F{i}', 'label': label, 'value': str(value), 'evidence_ids': record_ids}
                            for i, (label, value) in enumerate(facts, 1)]
            questions = list(dict.fromkeys([*missing, 'Asıl sözleşme, ihale dokümanı, kapsam ve özel/geçici rejim dayanakları',
                                           'İş artışı/devir kararının aslı ve kayıtların eksiksiz aktarımı']))
            argument = {'id': cid + ':TR-4735-' + article, 'source_id': 'TR-4735-' + article,
                        'role': 'normative_condition', 'state': state, 'law': source['law'], 'article': article,
                        'norm_paraphrase': source['summaries'][article], 'rule_connection': observation,
                        'conditional_application': application if state == 'conditional_concern' else 'Kapsam, kaynak tarihi veya somut belge dayanağı eksik; bu hükümden aykırılık sonucu çıkarılmadı.',
                        'source_excerpts': [{**e, 'verified': True} for e in source['excerpts'] if e['id'] in excerpt_ids]}
            entries.append({'finding_id': cid, 'contract_id': c.id, 'control': control, 'title': TITLES[control],
                            'status': status, 'state': state, 'observation': observation, 'mechanical_signal': bool(signal),
                            'facts': linked_facts, 'evidence_ids': record_ids, 'arguments': [argument],
                            'questions': [{'id': cid + f':Q{i}', 'text': q} for i, q in enumerate(questions, 1)],
                            'counterpoints': [{'id': cid + ':A1', 'text': 'ERP tutarı, tarih veya koşul beyanı hatalı olabilir; özel/geçici rejim veya asıl belge sonucu değiştirebilir. Üst veri belgenin gerçekliğini kanıtlamaz.'}],
                            'legal_verdict': 'not_determined'})

        def temporal(missing, dates):
            if not at_dates(source, dates): missing.append('İşlem tarihinde doğrulanmış kaynak; desteklenen aralık ' + source['effective_from'] + '–' + source['verified_through'])

        ids = [prefix] + [prefix + ':I:' + r.id for r in approved]
        for r in approved:
            evidence.append({'id': prefix + ':I:' + r.id, 'table': 'increases', 'record': r.model_dump(mode='json')})
        total = sum((r.amount for r in approved), Decimal(0))
        cap = c.amount * Decimal('0.20')
        missing = list(common)
        temporal(missing, [c.contract_date, *[r.decision_date for r in approved]])
        if not c.increases_complete: missing.append('Bütün onaylı iş artışlarının eksiksiz aktarımı')
        if c.amount_basis != 'original_contract_prices_excluding_vat': missing.append('İlk sözleşme bedeli ve bütün artışların sözleşme fiyatlarıyla KDV/fiyat farkı hariç aynı tutar esası')
        if any(r.currency != c.currency for r in approved): missing.append('Sözleşmeyle aynı para birimi; kur dönüşümü bu modülde yapılmaz')
        if any(not r.reference for r in approved): missing.append('Her onaylı iş artışının belge referansı')
        facts = [('İlk sözleşme bedeli', f'{c.amount:.2f} {c.currency}'),
                 ('Onaylı iş artışı toplamı · iş eksilişi/fiyat farkı düşülmeden', f'{total:.2f} {c.currency}' if not any(r.currency != c.currency for r in approved) else 'Farklı para birimleri; toplam karşılaştırılmadı'),
                 ('İlk sözleşme bedelinin %20 sınırı', f'{cap:.4f} {c.currency}'), ('Toplama alınan onaylı artış sayısı', len(approved))]
        can_compare = c.amount_basis == 'original_contract_prices_excluding_vat' and all(r.currency == c.currency for r in approved)
        signal = can_compare and total > cap
        emit('increase_limit', '', missing, signal, facts,
             'Bildirilen birikimli artış %20 sınırını aşıyor.' if signal else 'Bu dar karşılaştırmada %20 aşımı işareti oluşmadı; diğer koşullar ayrıca incelenir.',
             'İlk sözleşme bedeli, bütün artışlar ve standart rejim asıl belgelerle doğrulanırsa birikimli tutarın m.24 sınırını aşması yönünden aykırılık şüphesi incelenebilir. Artışların tek tek sınır altında olması toplam aşımı ortadan kaldırmaz.',
             '24', ['4735-24-intro', '4735-24-a', '4735-24-b', '4735-24-cap'], ids)
        if not approved:
            missing = list(common)
            temporal(missing, [c.contract_date])
            if not c.increases_complete: missing.append('Onaylı iş artışı kayıtlarının tamlığı')
            emit('increase_conditions', '', missing, False, [('Bildirilen onaylı pozitif artış sayısı', 0)],
                 'Bildirilen kayıtlarda dayanak koşulları incelenecek onaylı pozitif artış yok.', '', '24', ['4735-24-intro'], [prefix])
        for r in approved:
            missing = list(common)
            temporal(missing, [c.contract_date, r.decision_date])
            if not r.reference or not r.conditions_reference: missing.append('Artış kararı ve koşulların belge dayanağı')
            for field, label in CONDITIONS.items():
                if getattr(r, field) == 'unknown': missing.append(label + ' koşulunun doğrulanması')
            unmet = [label for field, label in CONDITIONS.items() if getattr(r, field) == 'not_met']
            emit('increase_conditions', ':' + r.id, missing, bool(unmet),
                 [('Artış kayıt kimliği', r.id), ('Koşul beyanları', '; '.join(label + ': ' + {'met': 'sağlandığı bildirildi', 'not_met': 'sağlanmadığı bildirildi', 'unknown': 'bilinmiyor'}[getattr(r, field)] for field, label in CONDITIONS.items()))],
                 'Bildirilen koşullarda eksiklik: ' + ', '.join(unmet) if unmet else 'Bildirilen artış koşullarında açık çelişki işareti oluşmadı.',
                 'Somut teknik/ekonomik gerekçe, öngörülemeyen zorunluluk ve yüklenici belgeleri doğrulanırsa bildirilen karşılanmayan koşullar m.24 yönünden incelenebilir. %20 içinde kalmak tek başına artışı meşru kılmaz.',
                 '24', ['4735-24-intro', '4735-24-a', '4735-24-b', '4735-24-cap'], [prefix, prefix + ':I:' + r.id])
        if not transfers:
            missing = list(common)
            temporal(missing, [c.contract_date])
            if not c.transfer_documents_complete: missing.append('Devir belgelerinin eksiksiz aktarımı')
            emit('transfer_conditions', '', missing, False, [('Bildirilen devir sayısı', 0)],
                 'Bildirilen kayıtlarda devir yok; geçmişe dönük üç yıllık devir yasağı değerlendirilmedi.', '', '16', ['4735-16'], [prefix])
        for r in transfers:
            eid = prefix + ':T:' + r.id
            evidence.append({'id': eid, 'table': 'transfers', 'record': r.model_dump(mode='json')})
            missing = list(common)
            temporal(missing, [c.contract_date, r.transfer_date, *([r.permission_date] if r.permission_date else [])])
            if not c.transfer_documents_complete: missing.append('Devir ve izin belgelerinin eksiksiz aktarımı')
            if not r.reference or not r.conditions_reference: missing.append('Devir işlemi ve koşulların belge dayanağı')
            if r.written_permission == 'unknown': missing.append('İhale yetkilisinin yazılı izninin durumu')
            if r.written_permission == 'not_met' and (r.permission_date or r.permission_reference): missing.append('İzin yokluğu beyanı ile bildirilen izin belgesinin çelişkisinin giderilmesi')
            late = False
            if r.written_permission == 'met':
                if not r.permission_date or not r.permission_reference: missing.append('Yazılı izin tarihi ve asıl belge referansı')
                elif r.permission_date < c.contract_date: missing.append('Sözleşme tarihinden önce görünen izin kaydının tarih/bağlantı tutarlılığı')
                elif r.permission_date == r.transfer_date: missing.append('Aynı gün izin ve devir için saat/sıra bilgisi')
                else: late = r.permission_date > r.transfer_date
            for field, label in TRANSFER.items():
                if getattr(r, field) == 'unknown': missing.append(label + ' koşulunun doğrulanması')
            unmet = [label for field, label in TRANSFER.items() if getattr(r, field) == 'not_met']
            if r.written_permission == 'not_met': unmet.append('İhale yetkilisinin yazılı izni')
            if late: unmet.append('Yazılı izin devir tarihinden sonra görünüyor')
            emit('transfer_conditions', ':' + r.id, missing, bool(unmet),
                 [('Devir kayıt kimliği', r.id), ('Bildirilen devir tarihi', r.transfer_date),
                  ('Yazılı izin tarihi', r.permission_date or 'Eksik'), ('Bildirilen karşılanmayan koşullar', ', '.join(unmet) or 'Yok / bilinmiyor')],
                 'Devir koşullarında inceleme işareti: ' + ', '.join(unmet) if unmet else 'Bildirilen devir koşullarında açık çelişki işareti oluşmadı; üç yıllık geçmiş değerlendirilmedi.',
                 'Standart m.16 rejimi, zorunlu hal, gerçek devir tarihi, ihale yetkilisinin yazılı izni ve devralanın ilk ihale koşulları asıl belgelerle doğrulanırsa bildirilen eksiklik yönünden aykırılık şüphesi incelenebilir. Fesih veya yasaklama kararı verilmez.',
                 '16', ['4735-16'], [prefix, eid])
    body = request.model_dump(mode='json', exclude_none=True)
    return {'version': VERSION, 'base_analysis_sha256': base_hash, 'input': body, 'input_sha256': digest(body),
            'rules_sha256': rules_id(), 'source': source, 'checks': checks, 'entries': entries, 'evidence': evidence,
            'limitations': [LIMIT], 'legal_validation': False, 'semantic_validation': False, 'confirmed_violation_count': None}


def assemble(request, base_hash, source=None, selection=None, mode='template', attempts=0, failure_code=None, telemetry=None):
    if mode not in ('template', 'llm_selection', 'fallback', 'no_eligible_basis') or type(attempts) is not int or attempts not in (0, 1):
        raise ValueError('contract_generation_metadata')
    if mode == 'llm_selection' and attempts != 1: raise ValueError('contract_model_attempt')
    result = compute(request, base_hash, source)
    payload = packet(result['entries'])
    chosen = validate_selection(selection if selection is not None else default_selection(payload), payload)
    by_id = {s['finding_id']: s for s in chosen['selections']}
    for entry in result['entries']: entry['selection'] = by_id.get(entry['finding_id'])
    result.update(mode=mode, attempts=attempts, failure_code=failure_code, telemetry=telemetry)
    return {**result, 'review_sha256': digest(result)}


def validate_review(value, base_hash, context=None):
    if context is not None and ContractRequest.model_validate(value['input']).context.model_dump(mode='json') != context:
        raise ValueError('contract_context_changed')
    expected = assemble(value['input'], base_hash,
                        selection={'selections': [e['selection'] for e in value['entries'] if e['selection'] is not None]},
                        mode=value['mode'], attempts=value['attempts'], failure_code=value['failure_code'], telemetry=value['telemetry'])
    if value != expected: raise ValueError('contract_review_changed')
    return value
