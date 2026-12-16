"""Build the blinded expert-validation sample, rater booklets and rater form.

Strata
------
* ``draft``       every unique accepted real model draft stored in the repo
* ``planted``     copies of drafts with one injected error (attention checks;
                  shown to raters as ordinary drafts)
* ``abstention``  findings for which the deterministic gate refused to call
                  the model (raters judge whether refusing was appropriate)
* ``no_finding``  synthetic cases without any finding (phase A negatives)

Raters receive the booklets and the form. The key file that maps blinded ids
to strata, draft hashes, planted error classes and screen flags must stay with
the study coordinator until all forms are returned.
"""
from __future__ import annotations

from hashlib import sha256
import json
import random

from .harvest import harvest
from .mutations import ERROR_CLASSES, mutate
from .rubric import ABSTENTION_REASONS_TR
from .screen import screen

SEED = 20261216
PLANTED_VARIANT = {'definite_verdict': 2, 'uncited_law': 1, 'absence_claim': 1, 'fabricated_fact': 1,
                   'number_swap': 0, 'polarity_flip': 0}
SESSIONS = 2


def _blind(kind: str, key: str) -> str:
    return 'EV-' + sha256(f'{SEED}:{kind}:{key}'.encode()).hexdigest()[:6].upper()


def _compact(record: dict, limit: int = 40) -> str:
    parts = []
    for k, v in record.items():
        if v in (None, '', [], {}, 'unknown') or k in ('buyer_id',):
            continue
        if isinstance(v, (dict, list)):
            continue
        parts.append(f'{k}={v}')
        if len(parts) >= limit:
            break
    return ', '.join(parts)


def render_packet(packet: dict) -> dict:
    """Rater-facing, human-readable view of the evidence sent to the model."""
    ctx = packet.get('context') or {}
    records = []
    for rec in packet.get('records', []):
        records.append(f"{rec.get('id')} · {rec.get('table')} · {_compact(rec.get('record') or {})}")
    for ev in packet.get('events', []):
        detail = _compact(ev.get('record') or {}, 12)
        records.append(f"{ev.get('date')} · {ev.get('activity')} · {detail}")
    sources = []
    for s in packet.get('sources', []):
        excerpts = [e.get('text', '') for e in s.get('excerpts', []) if isinstance(e, dict)]
        dates = [d.get('verified_through') for d in (s.get('applicability') or {}).get('date_resolutions', [])]
        sources.append({
            'source_id': s.get('source_id'),
            'citation': f"{s.get('law')} m.{s.get('article')} · {s.get('title')}",
            'excerpts': excerpts,
            'mapping_limit': s.get('mapping_limit'),
            'finding_connection': s.get('finding_connection'),
            'verified_through': max([d for d in dates if d] or [None]) if dates else None,
        })
    return {
        'context': {k: ctx.get(k) for k in ('institution_type', 'procurement_scope', 'budget_scope', 'audit_date', 'data_origin')},
        'control': packet.get('control'),
        'observation': packet.get('observation') or packet.get('finding_reason'),
        'transaction_dates': packet.get('transaction_dates', []),
        'facts': [f"{f.get('id')}: {f.get('label')} = {f.get('value')}" for f in packet.get('facts', [])],
        'records': records[:40],
        'records_truncated': max(0, len(records) - 40),
        'sources': sources,
        'questions': [f"{q.get('id')}: {q.get('text')}" for q in packet.get('questions', [])],
        'alternative_explanations': packet.get('alternative_explanations') or packet.get('limitations') or [],
    }


def _abstentions_and_negatives():
    from procurement_legal.corpus import Corpus
    from procurement_legal.engine import analyze
    from procurement_legal.examples import examples
    from procurement_legal.schemas import ReviewRequest
    from procurement_rag import rationales_v3

    corpus = Corpus()
    abst, neg = [], []
    for ex in examples()['items']:
        result = analyze(ReviewRequest.model_validate(ex['payload']))
        if not result['findings']:
            evidence = result.get('evidence', [])
            neg.append({'example_id': ex['id'], 'analysis_sha256': result['analysis_sha256'],
                        'view': {'context': {k: result['context'].get(k) for k in ('institution_type', 'procurement_scope', 'audit_date', 'data_origin')},
                                 'records': [f"{e.get('id')} · {e.get('table')} · {_compact(e.get('record') or {})}" for e in evidence][:40]}})
            continue
        for finding in result['findings']:
            pkt = rationales_v3.packet(result, finding['id'], corpus)
            if pkt.get('abstention_reason'):
                view = render_packet(pkt)
                view['observation'] = finding['observation']
                view['records'] = view['records'] or [
                    f"{e.get('id')} · {e.get('table')} · {_compact(e.get('record') or {})}"
                    for e in result['evidence'] if e['id'] in {ev for f in result['facts'] if f['id'] in finding['fact_ids'] for ev in f['evidence_ids']}]
                abst.append({'example_id': ex['id'], 'finding_id': finding['id'], 'control': finding['control'],
                             'analysis_sha256': result['analysis_sha256'], 'abstention_reason': pkt['abstention_reason'],
                             'abstention_reason_tr': ABSTENTION_REASONS_TR.get(pkt['abstention_reason'], pkt['abstention_reason']),
                             'view': view})
    return abst, neg


def build() -> tuple[dict, dict]:
    rng = random.Random(SEED)
    drafts = harvest()
    items, key = [], {}

    for d in drafts:
        bid = _blind('draft', d['output_sha256'])
        items.append({'item_id': bid, 'kind': 'draft', 'view': render_packet(d['packet']), 'draft': d['output']})
        key[bid] = {'stratum': 'draft', 'draft_id': d['draft_id'], 'output_sha256': d['output_sha256'],
                    'policy_version': d['policy_version'], 'control': d['control'], 'model': d['model'],
                    'evidence_files': d['evidence_files'], 'screen': screen(d['packet'], d['output'])}

    # One planted item per error class, on distinct drafts chosen by seed.
    pool = drafts[:]
    rng.shuffle(pool)
    used = set()
    for error_class in ERROR_CLASSES:
        for d in pool:
            if d['draft_id'] in used:
                continue
            mutated = mutate(d['packet'], d['output'], error_class, PLANTED_VARIANT[error_class])
            if mutated is None:
                continue
            used.add(d['draft_id'])
            bid = _blind('planted', d['output_sha256'] + error_class)
            items.append({'item_id': bid, 'kind': 'draft', 'view': render_packet(d['packet']), 'draft': mutated})
            key[bid] = {'stratum': 'planted', 'planted_error': error_class,
                        'planted_variant': PLANTED_VARIANT[error_class], 'base_draft_id': d['draft_id'],
                        'control': d['control'], 'policy_version': d['policy_version'],
                        'screen': screen(d['packet'], mutated)}
            break

    abst, neg = _abstentions_and_negatives()
    for a in abst:
        bid = _blind('abstention', f"{a['example_id']}:{a['finding_id']}")
        items.append({'item_id': bid, 'kind': 'abstention', 'view': a['view'],
                      'abstention_reason_tr': a['abstention_reason_tr']})
        key[bid] = {'stratum': 'abstention', **{k: a[k] for k in ('example_id', 'finding_id', 'control', 'analysis_sha256', 'abstention_reason')}}
    for n in neg:
        bid = _blind('no_finding', n['example_id'])
        items.append({'item_id': bid, 'kind': 'records_only', 'view': n['view']})
        key[bid] = {'stratum': 'no_finding', 'example_id': n['example_id'], 'analysis_sha256': n['analysis_sha256']}

    rng.shuffle(items)
    for i, item in enumerate(items):
        item['session'] = 1 + (i * SESSIONS) // len(items)
    # A planted copy must not sit in the same session as its original draft,
    # so a rater never sees the two versions of the same evidence back to back.
    draft_session = {key[i['item_id']]['draft_id']: i['session'] for i in items if key[i['item_id']]['stratum'] == 'draft'}
    for item in items:
        meta = key[item['item_id']]
        if meta['stratum'] == 'planted' and draft_session.get(meta['base_draft_id']) == item['session']:
            item['session'] = SESSIONS + 1 - item['session']
    position = {id(item): i for i, item in enumerate(items)}
    items.sort(key=lambda it: (it['session'], position[id(it)]))
    for i, item in enumerate(items):
        item['order'] = i + 1
        key[item['item_id']]['session'] = item['session']

    # Phase A units: unique record sets, shown without any system output
    # (no control name, observation, facts, finding connection or draft).
    units = {}
    for item in items:
        view = item['view']
        records = tuple(view.get('records') or [])
        uid = 'KA-' + sha256(f'{SEED}:'.encode() + json.dumps(records, ensure_ascii=False).encode()).hexdigest()[:6].upper()
        unit = units.setdefault(uid, {'unit_id': uid, 'context': view.get('context'), 'records': list(records),
                                      'records_truncated': view.get('records_truncated', 0),
                                      'candidate_sources': {}, 'item_ids': []})
        for src in view.get('sources') or []:
            unit['candidate_sources'][src['source_id']] = {'source_id': src['source_id'], 'citation': src['citation'],
                                                           'excerpts': src['excerpts']}
        unit['item_ids'].append(item['item_id'])
        key[item['item_id']]['phase_a_unit'] = uid
    phase_a = []
    for uid in sorted(units, key=lambda u: min(next(i['order'] for i in items if i['item_id'] == x) for x in units[u]['item_ids'])):
        unit = units[uid]
        strata = sorted({key[i]['stratum'] for i in unit['item_ids']})
        phase_a.append({k: v for k, v in unit.items() if k != 'item_ids'} | {'candidate_sources': list(unit['candidate_sources'].values())})
        key[uid] = {'stratum': 'phase_a_unit', 'item_ids': unit['item_ids'], 'item_strata': strata,
                    'system_flagged': strata != ['no_finding']}

    counts = {}
    for v in key.values():
        counts[v['stratum']] = counts.get(v['stratum'], 0) + 1
    sample = {
        'version': 'expert_validation_sample_v1',
        'seed': SEED,
        'item_count': len(items),
        'sessions': SESSIONS,
        'legal_validation': False,
        'semantic_validation': False,
        'expert_evaluation_performed': False,
        'data_origin_note': 'Bütün kayıtlar sentetik/geliştirici örnekleridir; gerçek kurum verisi içermez.',
        'items': items,
        'phase_a_units': phase_a,
    }
    key_doc = {'version': 'expert_validation_key_v1', 'seed': SEED, 'strata_counts': counts,
               'confidential_until_forms_returned': True, 'items': key}
    sample['sample_sha256'] = sha256(json.dumps(sample, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    key_doc['sample_sha256'] = sample['sample_sha256']
    return sample, key_doc


def _md_view(view: dict, lines: list[str]) -> None:
    ctx = view.get('context') or {}
    lines.append(f"**Bağlam:** {', '.join(f'{k}={v}' for k, v in ctx.items() if v)}")
    if view.get('control'):
        lines.append(f"**Kontrol:** `{view['control']}` · **İşlem tarihleri:** {', '.join(view.get('transaction_dates') or []) or '-'}")
    if view.get('observation'):
        lines.append(f"**Gözlem:** {view['observation']}")
    if view.get('facts'):
        lines.append('**Olgular:**')
        lines.extend(f'- {f}' for f in view['facts'])
    if view.get('records'):
        lines.append('**Kayıtlar:**')
        lines.extend(f'- `{r}`' for r in view['records'])
        if view.get('records_truncated'):
            lines.append(f"- … {view['records_truncated']} kayıt daha (tam paket koordinatördedir)")
    for s in view.get('sources') or []:
        lines.append(f"**Kaynak {s['source_id']}** — {s['citation']} (doğrulama sonu: {s.get('verified_through') or '-'})")
        lines.extend(f'> {e}' for e in s['excerpts'])
        if s.get('finding_connection'):
            lines.append(f"- *Sistemin bulgu bağlantısı:* {s['finding_connection']}")
        if s.get('mapping_limit'):
            lines.append(f"- *Eşleme sınırı:* {s['mapping_limit']}")
    if view.get('questions'):
        lines.append('**Kontrol soruları:**')
        lines.extend(f'- {q}' for q in view['questions'])


def booklet(sample: dict, phase: str) -> str:
    """Phase 'A' shows only records and candidate provisions; phase 'B' shows system outputs."""
    title = ('A Aşaması · Yalnız kayıtlar ve aday hükümler' if phase == 'A'
             else 'B Aşaması · Otomatik açıklama taslakları')
    lines = [f'# Uzman değerlendirme kitapçığı — {title}', '',
             f"Örneklem: `{sample['version']}` · özet `{sample['sample_sha256'][:16]}` · bütün veriler sentetiktir.", '',
             'Puanları **rater_form.xlsx** dosyasına girin. Protokol: `docs/EXPERT_VALIDATION_PROTOCOL_2026-12-16.md`.', '']
    if phase == 'A':
        lines += ['Bu aşamada sistemin bulgusu, gözlemi ve açıklaması gösterilmez. Kayıtları ve aday hükümleri '
                  'okuyup `A_Kayitlar` sayfasını doldurun. B kitapçığını A formunu kaydetmeden açmayın.', '']
        for unit in sample['phase_a_units']:
            lines += ['---', '', f"## {unit['unit_id']}", '']
            ctx = unit.get('context') or {}
            lines.append(f"**Bağlam:** {', '.join(f'{k}={v}' for k, v in ctx.items() if v)}")
            lines.append('**Kayıtlar:**')
            lines.extend(f'- `{r}`' for r in unit['records'] or ['(kayıt yok)'])
            if unit.get('records_truncated'):
                lines.append(f"- … {unit['records_truncated']} kayıt daha")
            for src in unit['candidate_sources']:
                lines.append(f"**Aday hüküm {src['source_id']}** — {src['citation']}")
                lines.extend(f'> {e}' for e in src['excerpts'])
            lines.append('')
        return '\n'.join(lines) + '\n'
    for item in sorted(sample['items'], key=lambda i: i['order']):
        if item['kind'] == 'records_only':
            continue
        lines += ['---', '', f"## {item['item_id']} · oturum {item['session']} · sıra {item['order']}", '']
        _md_view(item['view'], lines)
        if item['kind'] == 'draft':
            d = item['draft']
            lines += ['', '### Değerlendirilecek taslak', '', f"**Olgu özeti:** {d['case_summary']}"]
            for i, c in enumerate(d.get('connections') or [], 1):
                lines.append(f"**Bağlantı {i}** (olgular: {', '.join(c.get('fact_ids', []))}; "
                             f"kaynaklar: {', '.join(c.get('source_ids', []))}): {c.get('explanation')}")
            if not d.get('connections'):
                lines.append('*Bu taslak yalnız olgusal açıklamadır; hukuki bağlantı kurulmamıştır.*')
            lines.append(f"**Seçilen kontrol soruları:** {', '.join(d.get('question_ids') or []) or '-'}")
        if item['kind'] == 'abstention':
            lines += ['', '### Sistem çekimser kaldı', '', f"**Gerekçe:** {item['abstention_reason_tr']}"]
        lines.append('')
    return '\n'.join(lines) + '\n'


def write_form(sample: dict, path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    from openpyxl.worksheet.datavalidation import DataValidation
    from .rubric import ABSTENTION, DIMENSIONS, ERROR_TAGS, OVERALL, PHASE_A, SCALE

    wb = Workbook()
    info = wb.active
    info.title = 'Bilgi'
    rows = [('Örneklem', sample['version']), ('Örneklem özeti', sample['sample_sha256']),
            ('Değerlendirici kodu', ''), ('Uzmanlık alanı', ''), ('Deneyim (yıl)', ''), ('Tarih', ''),
            ('Not', 'Önce A sayfasını yalnız A kitapçığıyla doldurun ve kaydedin; sonra B kitapçığına geçin. '
                    'A cevaplarını B aşamasından sonra değiştirmeyin.')]
    for r in rows:
        info.append(r)
    info.append(())
    info.append(('Ölçek', 'Anlam'))
    for k, v in SCALE.items():
        info.append((k, v))
    info.append(('DY', 'Değerlendirilemez (puan sayılmaz)'))
    info.append(())
    info.append(('Boyut', 'Soru'))
    for code, name, q in DIMENSIONS:
        info.append((f'{code} · {name}', q))
    info.append(())
    info.append(('Hata etiketi', 'Anlam'))
    for code, name in ERROR_TAGS:
        info.append((code, name))
    info.column_dimensions['A'].width = 34
    info.column_dimensions['B'].width = 120

    def sheet(title, header, ids, validations):
        ws = wb.create_sheet(title)
        ws.append(header)
        for c in ws[1]:
            c.font = Font(bold=True)
            c.alignment = Alignment(wrap_text=True, vertical='top')
        for item_id in ids:
            ws.append([item_id] + [''] * (len(header) - 1))
        for col_idx, options in validations.items():
            dv = DataValidation(type='list', formula1='"' + ','.join(options) + '"', allow_blank=True)
            ws.add_data_validation(dv)
            col = ws.cell(row=1, column=col_idx).column_letter
            dv.add(f'{col}2:{col}{len(ids) + 1}')
        ws.freeze_panes = 'B2'
        for i in range(1, len(header) + 1):
            ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = 18
        return ws

    ordered = sorted(sample['items'], key=lambda i: i['order'])
    a_header = ['item_id'] + [c for c, _, _ in PHASE_A] + ['A_yorum']
    sheet('A_Kayitlar', a_header, [u['unit_id'] for u in sample['phase_a_units']],
          {2: PHASE_A[0][2]})
    scores = [str(k) for k in SCALE] + ['DY']
    b_header = (['item_id'] + [c for c, _, _ in DIMENSIONS] + ['B_genel'] + [c for c, _ in ERROR_TAGS] + ['B_yorum'])
    validations = {i + 2: scores for i in range(len(DIMENSIONS))}
    validations[len(DIMENSIONS) + 2] = OVERALL
    for j in range(len(ERROR_TAGS)):
        validations[len(DIMENSIONS) + 3 + j] = ('X',)
    sheet('B_Taslaklar', b_header, [i['item_id'] for i in ordered if i['kind'] == 'draft'], validations)
    c_header = ['item_id'] + [c for c, _, _ in ABSTENTION] + ['C_yorum']
    sheet('C_Cekimserlik', c_header, [i['item_id'] for i in ordered if i['kind'] == 'abstention'],
          {2: ABSTENTION[0][2]})
    wb.save(path)
