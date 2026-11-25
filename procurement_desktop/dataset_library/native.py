"""Reuse the product's scoped statutory engines, not a second copy of its laws."""
from importlib import import_module

from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest
from .registry import digest

TYPES = {'tender': 'TenderRequest', 'contract': 'ContractRequest', 'payment': 'PaymentRequest', 'budget': 'BudgetRequest'}


def review(case, corpus=None):
    corpus = corpus or Corpus()
    payload, module = case['input'], case.get('module', 'procurement')
    if module == 'procurement':
        body = ReviewRequest.model_validate(payload)
        result = analyze(body, corpus=corpus)
        from procurement_process.core import analyze as process
        from procurement_process.schemas import ProcessOptions
        result['process_review'] = process(body, ProcessOptions.model_validate(case.get('process_options',{})), result['analysis_sha256'])
        return result
    package = 'procurement_' + module
    body = getattr(import_module(package + '.schemas'), TYPES[module]).model_validate(payload)
    base = analyze(ReviewRequest(context=body.context, provider='template'), corpus=corpus)
    source = corpus if module == 'payment' else import_module(package + '.sources').verify(corpus) if module == 'tender' else import_module(package + '.sources').verify()
    base[module + '_review'] = import_module(package + '.core').assemble(body, base['analysis_sha256'], source)
    return base


def finding_rows(value):
    """Keep rule, process and model origins separate, including abstentions."""
    rows = list(value.get('findings', []))
    rows.extend(value.get('process_review', {}).get('findings', []))
    for module in TYPES: rows.extend(value.get(module+'_review', {}).get('entries', []))
    return [r for r in rows if r.get('status') in ('review_candidate', 'insufficient_evidence')]


def packets(value):
    from procurement_rag.rationales import packet
    output = []
    for finding in value.get('findings', []):
        if finding['status'] != 'review_candidate': continue
        p = packet(value, finding['id'])
        output.append({'finding_id': finding['id'], 'sources': p.get('sources', []),
                       'abstention_reason': p.get('abstention_reason'), 'packet_sha256': digest(p)})
    return output
