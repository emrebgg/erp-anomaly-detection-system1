"""Extra checks on an accepted V3 rationale, for erp_audit only.

The V3 validator (unchanged) guards citations, numbers, verdicts and the
conditional prefix. It does not know which party is which, so a draft can call
the supplier "the buyer". These checks add warnings; they never edit or reject a
draft, and passing them is not legal validation.

    python -m erp_audit.prose_lint    # retroactive report on llm_rationales.json
"""
import json
import re
from pathlib import Path

BUYER_WORDS = ('alıcı', 'idare', 'kurum', 'hastane', 'muhasebe birimi')
SUPPLIER_WORDS = ('tedarikçi', 'satıcı', 'yüklenici', 'firma')
SEVERE = ('ihlal edilmiş', 'ihlal etmiş', 'ihlal edildiği açık', 'kamu zararı oluşmuş', 'kamu zararı doğmuş',
          'kamu zararına yol açmış', 'usulsüz', 'yolsuzluk', 'suç', 'hukuka aykırıdır', 'kesinlikle')
HEDGES = ('olup olmadığı', 'tek başına', 'doğrulan', 'incelen', 'değerlendiril', 'olabilir', 'ancak', 'işaret',
          'gerekebilir', 'gerektirebilir', 'şüphe', 'olasılı', 'kanıtlamaz', 'yeterli değil')
RECORD_ID = re.compile(r'\b[IOPR]\d{3}-\d{6}\b')
_STEMS = '|'.join(sorted((re.escape(w) for w in BUYER_WORDS + SUPPLIER_WORDS), key=len, reverse=True))
# The id's own head noun right after it: "TED-1 tedarikçisine", "HASTANE-9 idaresi", "TED-1 tedarikçili".
_AFTER = re.compile(r"^\)?\s*(?:'\w+\s+)?(" + _STEMS + r")(?:s[ıiuü]|l[ıiuü])\w*")
# A bare or possessive role noun right before it: "aynı alıcı (TED-1", "Tedarikçi TED-1", "tedarikçisi TED-1".
# Genitive or case-marked words ("kurumun TED-1'e ödemesi") state a relation, not the id's role.
_BEFORE = re.compile(r"(?:^|[^\w])(" + _STEMS + r")(?:s[ıiuü])?\s*[(:]?\s*$")


def _texts(output):
    yield 'case_summary', output.get('case_summary', '')
    for n, c in enumerate(output.get('connections', []), 1):
        yield f'connections[{n}]', c.get('explanation', '')


def _sentences(text):
    return [s for s in re.split(r'(?<=[.!?])\s+', text) if s]


def _role(after, before):
    """The role word that names an id: its head noun after it, else a role noun right before it."""
    m = _AFTER.match(after) or _BEFORE.search(before)
    return m.group(1) if m else None


def lint(output, suppliers, buyers, records=None):
    """Warnings for one draft.

    ``suppliers``/``buyers`` are the party ids of the alert's records;
    ``records`` (optional) are the record ids the draft may mention.
    """
    if not isinstance(output, dict):
        return []
    warnings = []
    for where, text in _texts(output):
        low = text.casefold()
        for ids, wrong, code, label in ((suppliers, BUYER_WORDS, 'supplier_called_buyer', 'tedarikçi'),
                                        (buyers, SUPPLIER_WORDS, 'buyer_called_supplier', 'alıcı idare')):
            for pid in ids:
                for m in re.finditer(re.escape(pid.casefold()), low):
                    hit = _role(low[m.end():m.end() + 40], low[max(0, m.start() - 40):m.start()])
                    if hit in wrong:
                        warnings.append({'code': code, 'where': where, 'id': pid, 'word': hit,
                                         'message': f'{pid} kayıtlarda {label}; metinde “{hit}” olarak anılmış.'})
        for sentence in _sentences(low):
            hit = next((w for w in SEVERE if w in sentence), None)
            if hit and not any(h in sentence for h in HEDGES):
                warnings.append({'code': 'unhedged_severe_claim', 'where': where, 'word': hit,
                                 'message': f'“{hit}” ifadesi aynı cümlede çekince olmadan kullanılmış.'})
        if records is not None:
            for rid in sorted(set(RECORD_ID.findall(text)) - set(records)):
                warnings.append({'code': 'unknown_record', 'where': where, 'id': rid,
                                 'message': f'{rid} bu uyarının kayıtları arasında yok.'})
    return warnings


def parties(result):
    """Supplier/buyer ids and record ids of an engine result's evidence."""
    suppliers, buyers, records = set(), set(), set()
    for e in result.get('evidence', []):
        rec = e.get('record', {})
        records.add(rec.get('id'))
        if rec.get('supplier_id'):
            suppliers.add(rec['supplier_id'])
        if rec.get('buyer_id'):
            buyers.add(rec['buyer_id'])
    return suppliers, buyers, records - {None}


def retro_report(path=None):
    from .synth import generate
    path = Path(path or Path(__file__).resolve().parents[1] / 'docs/benchmarks/erp_audit_v1/llm_rationales.json')
    data = json.loads(path.read_text(encoding='utf-8'))
    ledgers, rows = {}, []
    for r in data['rows']:
        if r['status'] != 'llm_draft':
            continue
        if r['seed'] not in ledgers:
            led = generate(r['seed'])
            ledgers[r['seed']] = ({x['supplier_id'] for t in ('orders', 'invoices') for x in led[t]},
                                  {x['buyer_id'] for t in ('orders', 'invoices') for x in led[t]})
        suppliers, buyers = ledgers[r['seed']]
        found = lint(r['output'], suppliers, buyers)
        rows.append({'seed': r['seed'], 'alert': r['alert'], 'group': r['group'], 'warnings': found})
    codes = {}
    for row in rows:
        for w in row['warnings']:
            codes[w['code']] = codes.get(w['code'], 0) + 1
    return {'drafts': len(rows), 'drafts_with_warnings': sum(bool(r['warnings']) for r in rows), 'codes': codes,
            'note': 'Retroactive; record-id check skipped (alert records not stored in the batch file).',
            'rows': [r for r in rows if r['warnings']]}


if __name__ == '__main__':
    print(json.dumps(retro_report(), ensure_ascii=False, indent=2))
