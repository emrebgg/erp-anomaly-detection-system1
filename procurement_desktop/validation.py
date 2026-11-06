"""Recompute saved calculations from input; a rehashed envelope is not proof."""
from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest
from procurement_grounding.core import build_packet, render
from payables_system2.protocol import canonical, digest


def validate_snapshot(snapshot, corpus=None):
    if type(snapshot) is not dict or type(snapshot.get('result')) is not dict:
        raise ValueError('snapshot_shape')
    from .history import is_historical, run_historical
    if is_historical(snapshot['result']):
        run_historical('validate', snapshot)
        return snapshot
    request = ReviewRequest.model_validate(snapshot['input'])
    if request.model_case is not None: raise ValueError('local_snapshot_model_case')
    result = snapshot['result']
    expected = analyze(request, corpus=corpus or Corpus())
    allowed = set(expected) | {'explanation', 'legal_reasoning', 'tender_review', 'contract_review', 'payment_review', 'budget_review', 'model_rationales', 'rag_rationales', 'process_review', 'process_rag_rationales'}
    if set(result) - allowed:
        raise ValueError('snapshot_unknown_result_field')
    # Compare every deterministic field, including input/analysis identities,
    # raw evidence, computed facts, source contents and applicability decisions.
    for key, value in expected.items():
        if key not in result or canonical(result[key]) != canonical(value):
            raise ValueError('snapshot_calculation_mismatch_' + key)

    explanation = result.get('explanation')
    if type(explanation) is not dict or explanation.get('generation_method') != 'bounded_evidence':
        raise ValueError('snapshot_explanation_method')
    if explanation.get('legal_validation') is not False or explanation.get('semantic_validation') is not False:
        raise ValueError('snapshot_explanation_promotion')
    if explanation.get('mode') not in ('template_only', 'template_fallback', 'llm_draft'):
        raise ValueError('snapshot_explanation_mode')
    claims = explanation.get('claims')
    packet = build_packet(expected)
    if type(claims) is not list or len(claims) != len(packet['entries']):
        raise ValueError('snapshot_claim_coverage')
    entries = {e['finding_id']: e for e in packet['entries']}
    seen = set()
    for claim in claims:
        if type(claim) is not dict or not isinstance(claim.get('finding_id'), str):
            raise ValueError('snapshot_claim_shape')
        fid = claim['finding_id']
        if fid not in entries or fid in seen: raise ValueError('snapshot_claim_identity')
        seen.add(fid); entry = entries[fid]
        single = {**packet, 'entries': [entry]}
        # The packet hash depends on its entry collection. render validates it.
        single['packet_sha256'] = digest({k: v for k, v in single.items() if k != 'packet_sha256'})
        allowed = [render({'selections': [{'finding_id': fid, 'atom_ids': entry['atom_ids'],
                                          'style': style, 'follow_up_id': follow}]}, single)[0]
                   for style in ('direct', 'review') for follow in entry['follow_up_ids']]
        if not any(canonical(claim) == canonical(candidate) for candidate in allowed):
            raise ValueError('snapshot_claim_not_grounded')
    if 'legal_reasoning' in result:
        from .batching import validate_dossier
        validate_dossier(result['legal_reasoning'], result)
    for field, module in (('tender_review', 'procurement_tender.core'),
                          ('contract_review', 'procurement_contract.core'),
                          ('payment_review', 'procurement_payment.core')):
        if field in result:
            from .batching import validate_review
            validate_review(field.removesuffix('_review'), result[field], result['analysis_sha256'], result['context'])
    if 'budget_review' in result:
        from procurement_budget.runtime import validate_review as validate_budget
        validate_budget(result['budget_review'], result['analysis_sha256'], result['context'])
    if 'model_rationales' in result:
        from procurement_reasoning.drafts import validate_bundle
        validate_bundle(result['model_rationales'], result)
    if 'rag_rationales' in result:
        from procurement_rag.rationales import validate_bundle as validate_rag
        validate_rag(result['rag_rationales'], result, corpus)
    if 'process_review' in result:
        from procurement_process.core import validate_review as validate_process
        validate_process(result['process_review'], snapshot['input'], result['analysis_sha256'])
    if 'process_rag_rationales' in result:
        from procurement_rag.process_rationales import validate_bundle as validate_process_rag
        validate_process_rag(result['process_rag_rationales'],result,corpus)
    return snapshot
