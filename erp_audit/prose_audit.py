"""Supplementary checks on local-LLM rationales that the frozen V3 validator does not make.

The V3 validator (``procurement_rag.rationales_v3`` + ``prose_checks``) is hash-pinned by sealed studies and
stays unchanged. This module runs *after* it, on drafts it already accepted, and only adds warnings; a draft
is never deleted or rewritten. Three gaps found by reading real drafts:

* **role**: a party identifier named in the wrong role, e.g. the supplier ``TED-0036`` called "alıcı"
  (901/E00054).
* **verdict**: a definite legal conclusion phrased in a way the V3 pattern list does not cover, e.g.
  "mevzuata aykırı olduğu açıktır", or a risk term ("ihlal", "kamu zararı", "usulsüz", "aykırı") used
  without any hedge.
* **citation**: a law or article named in the prose that the connection's cited ``source_ids`` do not cover,
  e.g. "5018 sayılı Kanunun 33. maddesi" in a connection that cites only ``TR-5018-71``. V3 checks that the
  ids exist in the packet, not that the prose names the same provision.
* **number**: a Turkish thousands-separated figure that the packet does not contain, typically a day count
  printed as "20.000 gün". V3 normalises ``20.000`` as the decimal 20 and accepts it, but a Turkish reader
  reads twenty thousand.

These are surface heuristics: no warning does not mean the draft is legally or semantically correct.

    python -m erp_audit.prose_audit            # retro report on docs/benchmarks/erp_audit_v1/llm_rationales.json
"""
import argparse
import json
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

VERSION = 'erp-prose-audit-v1'
ROOT = Path(__file__).resolve().parents[1]
RATIONALES = ROOT / 'docs/benchmarks/erp_audit_v1/llm_rationales.json'
RETRO = ROOT / 'docs/benchmarks/erp_audit_v1/prose_audit_retro.json'

MESSAGES = {
    'role': 'Taraf kimliği yanlış rolle anılmış olabilir (tedarikçi "alıcı/idare" ya da alıcı "tedarikçi" diye).',
    'verdict': 'Kesin hukuki sonuç gibi okunan ifade; taslak hüküm veremez, yalnız inceleme adayıdır.',
    'unhedged': 'Risk terimi ("ihlal", "aykırı", "kamu zararı", "usulsüz") çekincesiz kullanılmış.',
    'citation': 'Metinde anılan kanun veya madde, bu bağlantının kaynak listesinde yok; dayanak uydurulmuş olabilir.',
    'number': 'Binlik ayraçlı sayı pakette yok; Türkçe okunuşu farklı bir değer (ör. "20.000 gün" = yirmi bin gün).',
}

# Mandatory V3 opener; it is a hedge for the whole connection only by contract, so it is ignored here and
# each sentence must carry its own hedge.
OPENER = re.compile(r'^\s*Hükmün bütün koşulları asıl belgelerle doğrulanırsa,\s*', re.I)
_W = r'[a-zçğıöşüâîû]*'
RISK = re.compile(r'\b(?:ihlal' + _W + r'|aykırı' + _W + r'|kamu\s+zarar' + _W + r'|usulsüz' + _W
                  + r'|suç' + r'(?:tur|tır|dur|dır|u|un|a)?\b|yolsuzluk' + _W + r')', re.I)
CERTAIN = re.compile(
    r'\b(?:açıktır|açıkça|açık\s+bir\s+şekilde|kesin' + _W + r'|şüphesiz' + _W + r'|tartışmasız' + _W
    + r'|sabittir|ortadadır|kanıtlanmıştır|ispatlanmıştır|tespit\s+edilmiştir|saptanmıştır|belirlenmiştir'
    + r'|görülmektedir|anlaşılmaktadır|oluşmuştur|doğmuştur|gerçekleşmiştir|teşkil\s+(?:eder|etmektedir|etmiştir)'
    + r'|oluşturur|oluşturmaktadır|niteliğindedir|edilmiştir|etmiştir|etmektedir|mevcuttur|vardır|bulunmaktadır'
    + r'|söz\s+konusudur|aykırıdır|aykırılıktır|ihlaldir|usulsüzdür|suçtur)\b', re.I)
HEDGE = re.compile(
    r'(?:olup\s+olmadığ|olmadığı|değerlendirilemez|söylenemez|sonucuna\s+varılamaz|tek\s+başına|doğrulan'
    + r'|doğrulanması|teyit\s+edil|incelen|araştırıl|kontrol\s+edil|belgelerle|belge\s+ile|iddia|şüphe|ihtimal'
    + r'|olası|muhtemel|olabil|abilir|ebilir|hâlinde|halinde|takdirde|durumunda|eğer|ise\b|şayet|gerekir'
    + r'|gerekmektedir|gerektir|aranmalı|kanıtlanmalı|netleştiril|riskini|riski|ihtimali|değil)', re.I)
SENTENCE = re.compile(r'(?<=[.!?])\s+')
ROLE_BUYER = r'(?:alıcı|idare|kurum|müşteri|satın\s+alan)'
ROLE_SUPPLIER = r'(?:tedarikçi|satıcı|yüklenici|firma|düzenleyen)'
GROUPED = re.compile(r'(?<![\d.,])(\d{1,3}(?:\.\d{3})+)(?!\d|[.,]\d)')
UNIT = re.compile(r'\s*(?:gün|hafta|ay\b|aylık|yıl|saat|dakika|adet|kez|defa|kalem)', re.I)
NUMBER = re.compile(r'-?\d+(?:\.\d+)?')


# Law references in prose. Law names map to their numbers ("doğrudan temin yöntemi" is a procedure, not a
# citation); "DT" is the Doğrudan Temin implementing
# regulation, issued under 4734, so naming 4734 next to it is context rather than a new citation.
LAW_NAMES = [(re.compile(r'\bVUK\b|Vergi\s+Usul', re.I), '213'),
             (re.compile(r'Kamu\s+Mali\s+Yönetim', re.I), '5018'),
             (re.compile(r'Kamu\s+İhale\s+Kanun', re.I), '4734'),
             (re.compile(r'Kamu\s+İhale\s+Sözleşmeleri', re.I), '4735'),
             (re.compile(r'Doğrudan\s+Temin\s+(?:Uygulama|Yönetmeli|Kılavuz)', re.I), 'DT')]
LAW_NUMBER = re.compile(r'\b(\d{3,4})\s+sayılı', re.I)
ARTICLE = re.compile(r'\b(?:madde(?:si|sinin|sine|sinde)?|m\.)\s*(\d{1,3})\b'
                     r'|\b(\d{1,3})\s*(?:\.|\'?\s*(?:inci|ıncı|üncü|uncu|nci|ncı|ncü|ncu))\s*madde', re.I)
LAW_PARENTS = {'DT': {'4734'}, 'LIMIT': {'4734'}}
SOURCE_ID = re.compile(r'^TR-([A-Z0-9]+)-([0-9]+)', re.I)


def _provisions(source_ids):
    """(laws, articles) a list of source ids covers; None when an id has an unknown shape."""
    laws, articles = set(), set()
    for sid in source_ids or []:
        m = SOURCE_ID.match(str(sid))
        if not m:
            return None
        law = m.group(1).upper()
        laws |= {law} | LAW_PARENTS.get(law, set())
        articles.add(str(int(m.group(2))))
        if law == 'LIMIT':  # TR-LIMIT-22D: the 4734 m.22/d monetary limit
            laws.add('4734')
    return laws, articles


def _citations(text, covered):
    if covered is None:
        return []
    laws, articles = covered
    hits = []
    for m in LAW_NUMBER.finditer(text):
        if m.group(1) not in laws:
            hits.append(text[max(0, m.start() - 10):m.end() + 20].strip())
    for pattern, law in LAW_NAMES:
        for m in pattern.finditer(text):
            if law not in laws:
                hits.append(text[max(0, m.start() - 10):m.end() + 20].strip())
    for m in ARTICLE.finditer(text):
        if (m.group(1) or m.group(2)) not in articles:
            hits.append(text[max(0, m.start() - 20):m.end() + 10].strip())
    return hits


def known_numbers(*objects):
    """Every number written anywhere in the evidence (JSON numbers and digits inside strings)."""
    out = set()
    for token in NUMBER.findall(json.dumps(objects, ensure_ascii=False, default=str)):
        try:
            out.add(Decimal(token).normalize())
        except InvalidOperation:
            pass
    return out


def _texts(output):
    yield 'case_summary', output.get('case_summary') or ''
    for i, c in enumerate(output.get('connections') or []):
        yield f'connections[{i}]', (c or {}).get('explanation') or ''


def _role(text, suppliers, buyers):
    hits = []
    for pid, wrong in [*((s, ROLE_BUYER) for s in suppliers), *((b, ROLE_SUPPLIER) for b in buyers)]:
        if not pid:
            continue
        p = re.escape(pid)
        # "alıcı (X)", "alıcı X", "X kodlu alıcı"; a possessive role word ("tedarikçisi X") names the party
        # before it, so only the bare role word counts in front of an id.
        pattern = (rf'\b{wrong}(?:\s*\(\s*|\s*:\s*|\s+olan\s+|\s+olarak\s+|\s+)(?:kodlu\s+|numaralı\s+)?{p}\b'
                   rf'|\b{p}\)?\s+(?:kodlu\s+|numaralı\s+|kimlikli\s+|adlı\s+)?{wrong}\w*\b')
        hits += [m.group(0) for m in re.finditer(pattern, text, re.I)]
    return hits


def _numbers(text, known):
    hits = []
    for m in GROUPED.finditer(text):
        token = m.group(1)
        as_turkish = Decimal(token.replace('.', ''))
        if as_turkish in known:
            continue
        as_decimal = Decimal(token).normalize()
        unit = UNIT.match(text, m.end())
        if unit or as_decimal in known:
            hits.append(text[max(0, m.start() - 20):unit.end() if unit else m.end()].strip())
    return hits


def audit(output, *, supplier_ids=(), buyer_ids=(), known=()):
    """Warnings for one accepted draft: list of {code, field, excerpt, message}. Never raises on odd input."""
    if not isinstance(output, dict):
        return []
    known = set(known)
    warnings = []

    def add(code, field, excerpt):
        warnings.append({'code': code, 'field': field, 'excerpt': excerpt[:240], 'message': MESSAGES[code]})

    cited_by = [list((c.get('source_ids') or []) if isinstance(c, dict) else [])
                for c in output.get('connections') or []]
    for field, text in _texts(output):
        if not isinstance(text, str):
            continue
        cited = [s for ids in cited_by for s in ids] if field == 'case_summary' else cited_by[int(field[12:-1])]
        for hit in _citations(text, _provisions(cited)):
            add('citation', field, hit)
        for hit in _role(text, set(supplier_ids) - set(buyer_ids), set(buyer_ids) - set(supplier_ids)):
            add('role', field, hit)
        for hit in _numbers(text, known):
            add('number', field, hit)
        for sentence in SENTENCE.split(OPENER.sub('', text)):
            if not RISK.search(sentence) or HEDGE.search(sentence):
                continue
            add('verdict' if CERTAIN.search(sentence) else 'unhedged', field, sentence.strip())
    return warnings


def summary(warnings):
    counts = {}
    for w in warnings:
        counts[w['code']] = counts.get(w['code'], 0) + 1
    return counts


def _identifiers(ledger, alert):
    """Record ids/numbers and amounts of an alert, as they could appear in a draft."""
    rows = {t: {r['id']: r for r in ledger.get(t, [])} for t in ('invoices', 'orders', 'payments')}
    ids, amounts = {alert.get('supplier_id')}, {alert.get('risk_amount')}
    picked = [('invoices', i) for i in alert.get('invoices') or []] + [('orders', o) for o in alert.get('orders') or []]
    picked += [('payments', alert['payment'])] if alert.get('payment') else []
    for table, rid in picked:
        row = rows[table].get(rid, {})
        ids |= {rid, row.get('invoice_no'), row.get('need_id'), row.get('bank_reference')}
        amounts.add(row.get('amount'))
    return {i for i in ids if i}, {Decimal(str(a)).normalize() for a in amounts if a is not None}


def text_numbers(text):
    """Numbers in prose under both Turkish (1.234,56) and plain (1234.56) writing."""
    out = set()
    for token in re.findall(r'\d[\d.,]*\d|\d', text):
        for candidate in (token.replace('.', '').replace(',', '.'), token.replace(',', '')):
            try:
                out.add(Decimal(candidate).normalize())
            except InvalidOperation:
                pass
    return out


def match_alert(ledger, alerts, group, output):
    """The current alert a stored draft speaks about, by the record identifiers its text names.

    Stored drafts may come from an earlier pipeline version whose alert ids differ, so ids are not trusted.
    """
    text = ' '.join(t for _, t in _texts(output))
    numbers = text_numbers(text)
    kind = group.split(':')[0]
    best, score = None, 0
    for a in alerts:
        if a['type'] != kind:
            continue
        ids, amounts = _identifiers(ledger, a)
        n = sum(i in text for i in ids) + len(amounts & numbers)
        if n > score:
            best, score = a, n
    return best


def retro(path=RATIONALES):
    """Re-read stored accepted drafts; each is matched to its alert in a fresh scan of the same ledger."""
    from .service import Manager, sample
    import time
    report = json.loads(Path(path).read_text(encoding='utf-8'))
    manager = Manager()
    # The stored drafts were written on matcher v1; re-scan with the v2 gate off so alerts match.
    matcher, _ = manager.resources()
    matcher.gate = False
    matcher.cross_year = False
    runs = {}
    rows = []
    for row in report['rows']:
        if row['status'] != 'llm_draft':
            continue
        if row['seed'] not in runs:
            run = manager.start(sample(row['seed']), {'kind': 'sample', 'seed': row['seed']})
            while run.snapshot()['state'] == 'running':
                time.sleep(0.1)
            runs[row['seed']] = run
        run = runs[row['seed']]
        alert = match_alert(run.ledger, run.snapshot()['result']['alerts'], row['group'], row['output'])
        kwargs = evidence(run.ledger, alert, manager) if alert else {
            'supplier_ids': {r['supplier_id'] for r in run.ledger['invoices']},
            'buyer_ids': {r['buyer_id'] for r in run.ledger['invoices']}}
        warnings = audit(row['output'], **kwargs)
        rows.append({'seed': row['seed'], 'stored_alert': row['alert'], 'matched_alert': alert and alert['id'],
                     'group': row['group'], 'warnings': warnings})
    flagged = [r for r in rows if r['warnings']]
    return {'version': VERSION, 'source': str(Path(path).relative_to(ROOT)).replace('\\', '/'),
            'drafts_checked': len(rows), 'drafts_flagged': len(flagged),
            'by_code': summary([w for r in rows for w in r['warnings']]),
            'matching': 'Kayıtlı taslaklar önceki boru hattı sürümünden; uyarı kimlikleri değişmiş olabilir. Her taslak, '
                        'metninde geçen kayıt kimlikleri ve tutarlarıyla güncel taramadaki aynı türden uyarıya eşlendi.',
            'note': 'Yüzey sezgisi; uyarı olmaması hukuki veya anlamsal doğruluk anlamına gelmez. '
                    'Taslaklar silinmez, yalnız işaretlenir.',
            'legal_validation': False, 'semantic_validation': False, 'rows': rows}


def evidence(ledger, alert, manager=None, result=None):
    """Keyword arguments for :func:`audit` from an alert and its confirmed sub-case."""
    from .detect import confirm
    if result is None:
        _, corpus = manager.resources()
        _, result, _ = confirm(ledger, alert, corpus)
    buyers = {r.get('buyer_id') for t in ('invoices', 'orders') for r in ledger.get(t, []) if r.get('buyer_id')}
    return {'supplier_ids': {alert.get('supplier_id')} - {None}, 'buyer_ids': buyers, 'known': known_numbers(alert, result)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--write', action='store_true', help=f'write {RETRO.relative_to(ROOT)}')
    args = parser.parse_args()
    out = retro()
    print(json.dumps({k: out[k] for k in ('drafts_checked', 'drafts_flagged', 'by_code')}, ensure_ascii=False))
    for r in out['rows']:
        for w in r['warnings']:
            print(r['seed'], r['stored_alert'], r['matched_alert'], w['code'], '|', w['excerpt'])
    if args.write:
        RETRO.write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
