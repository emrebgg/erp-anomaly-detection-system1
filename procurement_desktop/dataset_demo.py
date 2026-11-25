"""Live, conservative controls over an attributed original BPI event sample.

No research artifacts, predictions, labels, or LLM service are needed at runtime.
The six controls follow procurement.analysis.extract; parity is checked separately.
"""
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

SAMPLE_PATH = Path(__file__).parent / 'datasets/bpi2019_sample.json'
SAMPLE_SHA256 = '1b803eebd5f81c31482bf8b8488cb75824b40418ba8505e89a15a429bac05d0c'
PO, GR, IR, CI = ('Create Purchase Order Item', 'Record Goods Receipt', 'Record Invoice Receipt', 'Clear Invoice')
AFTER, BEFORE, TWO, CONSIGNMENT = ('3-way match, invoice after GR', '3-way match, invoice before GR', '2-way match', 'Consignment')
REWORK = {'Change Price', 'Change Quantity', 'Cancel Goods Receipt', 'Cancel Invoice Receipt',
          'Record Subsequent Invoice', 'Cancel Subsequent Invoice', 'Delete Purchase Order Item',
          'Reactivate Purchase Order Item', 'Change Currency'}
RULES = {
    'clear_without_receipt': ('Mal kabul kaydı olmadan fatura kapatma', 'Mal kabul gereken akışta, kapatma öncesinde mal kabul kaydı beklenir.'),
    'clear_before_receipt': ('Mal kabulden önce fatura kapatma', 'İlk mal kabul zamanı, ilk fatura kapatma zamanından sonra olmamalı.'),
    'clear_without_invoice': ('Fatura giriş kaydı olmadan kapatma', 'Konsinye dışındaki akışta fatura kapatma için fatura giriş kaydı beklenir.'),
    'clear_before_invoice': ('Fatura girişinden önce kapatma', 'İlk fatura giriş zamanı, ilk kapatma zamanından sonra olmamalı.'),
    'invoice_before_receipt': ('GR tabanlı akışta erken fatura girişi', 'Yalnız invoice-after-GR akışında ilk mal kabul, ilk fatura girişinden sonra olmamalı.'),
    'consignment_invoice': ('Konsinye kaleminde fatura olayı', 'Konsinye kaleminde sipariş düzeyinde fatura giriş veya kapatma olayı beklenmez.'),
}


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def load_sample():
    raw = SAMPLE_PATH.read_bytes()
    if sha256(raw).hexdigest() != SAMPLE_SHA256:
        raise ValueError('dataset_integrity_failed')
    return json.loads(raw)


def catalog():
    data = load_sample()
    return {**data, 'input_sha256': SAMPLE_SHA256,
            'counts': {'cases': len(data['cases']), 'events': sum(len(c['events']) for c in data['cases']),
                       'purchase_documents': len({c['purchase_document'] for c in data['cases']})},
            'controls': [{'id': k, 'title': v[0], 'expected': v[1]} for k, v in RULES.items()]}


def analyze_case(case):
    events = sorted(case['events'], key=lambda e: (datetime.fromisoformat(e['timestamp']), e['source_order']))
    counts = Counter(e['activity'] for e in events)
    first = {}
    for e in events:
        first.setdefault(e['activity'], e)
    rework = sum(counts[a] for a in REWORK)
    exclusions = []
    if PO not in first:
        exclusions.append('Sipariş oluşturma olayı yok; başlangıç geçmişi doğrulanamıyor.')
    if rework:
        exclusions.append(f'{rework} iptal, geri alma veya değişiklik olayı var; belge düzeyinde eşleştirme gerekli.')
    eligible = not exclusions
    category = case['item_category']
    requires_gr = case['goods_receipt_required'] and category in (AFTER, BEFORE)
    normal = category in (AFTER, BEFORE, TWO)
    def earlier(a, b):
        return a in first and b in first and datetime.fromisoformat(first[a]['timestamp']) < datetime.fromisoformat(first[b]['timestamp'])
    conditions = {
        'clear_without_receipt': requires_gr and CI in first and GR not in first,
        'clear_before_receipt': requires_gr and earlier(CI, GR),
        'clear_without_invoice': normal and CI in first and IR not in first,
        'clear_before_invoice': normal and earlier(CI, IR),
        'invoice_before_receipt': category == AFTER and earlier(IR, GR),
        'consignment_invoice': category == CONSIGNMENT and (IR in first or CI in first),
    }
    applicability = {
        'clear_without_receipt': requires_gr and CI in first,
        'clear_before_receipt': requires_gr and CI in first and GR in first,
        'clear_without_invoice': normal and CI in first,
        'clear_before_invoice': normal and CI in first and IR in first,
        'invoice_before_receipt': category == AFTER and IR in first and GR in first,
        'consignment_invoice': category == CONSIGNMENT,
    }
    pairs = {'clear_before_receipt': (CI, GR), 'clear_before_invoice': (CI, IR), 'invoice_before_receipt': (IR, GR)}
    findings = []
    for code, hit in conditions.items():
        if not eligible or not hit:
            continue
        title, expected = RULES[code]
        if code in pairs:
            a, b = (first[x] for x in pairs[code])
            days = (datetime.fromisoformat(b['timestamp']) - datetime.fromisoformat(a['timestamp'])).total_seconds() / 86400
            seconds = days * 86400
            gap = f'{days:.2f} gün' if days >= 1 else f'{seconds:.3f} saniye'
            observation = f"{a['activity']} ({a['timestamp']}), {b['activity']} ({b['timestamp']}) olayından {gap} önce kaydedilmiş."
            facts = [{'label': 'Erken gerçekleşen olay', 'value': a['timestamp']},
                     {'label': 'Beklenen önceki olay', 'value': b['timestamp']},
                     {'label': 'Zaman farkı (gün)' if days >= 1 else 'Zaman farkı (saniye)',
                      'value': round(days, 4) if days >= 1 else round(seconds, 6)}]
            evidence_ids = [a['event_id'], b['event_id']]
            focus_event_ids = evidence_ids
        else:
            missing = GR if code == 'clear_without_receipt' else IR
            if code == 'consignment_invoice':
                observation = f"Konsinye kaleminde {counts[IR]} fatura giriş ve {counts[CI]} kapatma olayı var."
                facts = [{'label': 'Fatura giriş sayısı', 'value': counts[IR]}, {'label': 'Kapatma sayısı', 'value': counts[CI]}]
                evidence_ids = [e['event_id'] for e in events if e['activity'] in (IR, CI)]
                focus_event_ids = evidence_ids
            else:
                observation = f"{counts[CI]} kapatma olayı var; kalemin bütün {len(events)} olayında {missing} kaydı bulunmuyor."
                facts = [{'label': 'Kapatma sayısı', 'value': counts[CI]}, {'label': 'Aranan olay sayısı', 'value': 0},
                         {'label': 'Taranan olay sayısı', 'value': len(events)}]
                evidence_ids = [e['event_id'] for e in events]
                focus_event_ids = [e['event_id'] for e in events if e['activity'] == CI]
        findings.append({'id': f"{case['case_id']}:{code}", 'control': code, 'title': title,
            'expected': expected, 'observation': observation, 'facts': facts, 'evidence_ids': evidence_ids,
            'focus_event_ids': focus_event_ids,
            'explanation': f'{observation} Akış türü: {category}. {expected} Bu nedenle belge incelemesi adayıdır.',
            'alternative': 'Eksik dış sistem kaydı, toplu/gecikmeli kayıt veya geçerli süreç istisnası bu farkı açıklayabilir. Asıl belgeler kontrol edilmelidir.'})
    return {'case_id': case['case_id'], 'status': 'excluded' if exclusions else 'review_candidate' if findings else 'no_signal',
            'exclusions': exclusions, 'findings': findings,
            'evaluated_controls': [code for code, applies in applicability.items() if eligible and applies]}


def analyze_sample(case_ids=None):
    data = load_sample()
    available = {c['case_id'] for c in data['cases']}
    if case_ids is not None and (not case_ids or len(case_ids) != len(set(case_ids)) or not set(case_ids) <= available):
        raise ValueError('unknown_or_duplicate_case')
    selected = [c for c in data['cases'] if case_ids is None or c['case_id'] in set(case_ids)]
    rows = [analyze_case(c) for c in selected]
    counts = Counter(r['status'] for r in rows)
    result = {'run_id': str(uuid4()), 'executed_at': datetime.now(timezone.utc).isoformat(),
        'input_sha256': SAMPLE_SHA256, 'selection_sha256': digest(selected), 'case_ids': [c['case_id'] for c in selected],
        'method': 'Altı deterministik süreç kontrolü; bu çalıştırmada kaynak olaylardan yeniden hesaplandı.',
        'counts': {'cases': len(rows), 'events': sum(len(c['events']) for c in selected),
                   'candidates': counts['review_candidate'], 'no_signal': counts['no_signal'], 'excluded': counts['excluded'],
                   'findings': sum(len(r['findings']) for r in rows)},
        'controls': [{'id': code, 'title': title, 'expected': expected,
                      'evaluated': sum(code in r['evaluated_controls'] for r in rows),
                      'flagged': sum(any(f['control'] == code for f in r['findings']) for r in rows)}
                     for code, (title, expected) in RULES.items()],
        'rows': rows, 'provenance': data['provenance'],
        'limitations': ['Amaçlı örneklemdeki oranlar veri setinin geneline yayılmaz.',
            'Uzman anomali etiketi yok; precision ve recall hesaplanmaz. İşaretsiz kayıt normal olarak doğrulanmış değildir.',
            'Hollanda kaynaklı logdan Türk mevzuatı ihlali veya gerçek parasal zarar çıkarılmaz.',
            'Gerekçe, hesaplanan olay ve kurallardan hazırlanır; bu ekranda LLM veya öğrenilmiş model kullanılmaz.'],
        'legal_violation_confirmed': False, 'fraud_confirmed': False}
    result['analysis_sha256'] = digest({k: v for k, v in result.items() if k not in ('run_id', 'executed_at')})
    return result


class Selection(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    case_ids: list[str] | None = Field(default=None, max_length=200)


router = APIRouter(prefix='/api/operator/dataset-demo')


@router.get('')
def dataset():
    try:
        return catalog()
    except (OSError, ValueError):
        raise HTTPException(503, 'Veri seti dosyası doğrulanamadı. Uygulama dosyalarını kontrol edin.') from None


@router.post('/analyze')
def run(body: Selection):
    try:
        return analyze_sample(body.case_ids)
    except (OSError, ValueError):
        raise HTTPException(422, 'Veri seti veya seçilen kalemler doğrulanamadı. Veriyi yeniden yükleyin.') from None
