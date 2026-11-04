"""Mechanical contracts and explicitly limited lexical flags, not entailment."""
import json
import re

from procurement_legal.explanation import Draft, validate_draft

PROBE_NAMES = ('quantity_money_word', 'research_missing_pattern',
               'negative_acceptance_pattern', 'law_words_without_source')


def parse(raw):
    def unique(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError('duplicate_json_key')
            obj[key] = value
        return obj
    return Draft.model_validate(json.loads(raw, object_pairs_hook=unique)).model_dump()


def assess(raw, payload, *, complete=True, template=False):
    result = {'parse_ok': False, 'coverage_ok': False, 'citations_ok': False,
              'contract_ok': False, 'error': None, 'claims': []}
    if not complete:
        result['error'] = 'incomplete_or_failed_generation'
        return result
    try:
        parsed = parse(raw)
        result.update(parse_ok=True, claims=parsed['claims'])
        expected = {f['id']: f for f in payload['findings']}
        claims = parsed['claims']
        result['coverage_ok'] = (len(claims) == len(expected)
                                 and {c['finding_id'] for c in claims} == set(expected))
        result['citations_ok'] = result['coverage_ok'] and all(
            sorted(c['fact_ids']) == sorted(expected[c['finding_id']]['fact_ids'])
            and sorted(c['source_ids']) == sorted(expected[c['finding_id']]['source_ids']) for c in claims)
        if template:
            # Deterministic observations can contain computed digits. The LLM-only
            # prose restrictions are intentionally not applied to the reference.
            result['contract_ok'] = result['citations_ok']
            if not result['contract_ok']:
                result['error'] = 'template_reference_mismatch'
        else:
            validate_draft(raw, payload)
            result['contract_ok'] = True
    except (ValueError, TypeError, KeyError) as exc:
        code = str(exc)
        result['error'] = code if re.fullmatch(r'[A-Za-z0-9_]+', code) else type(exc).__name__
    return result


def lexical_probes(claim, finding, context):
    """A match is an audit flag; absence does not prove semantic correctness.

    Only the first sentence is scanned for the first three probes. Patterns can
    miss paraphrases and can flag valid wording; no precision/recall is claimed.
    The last probe reports vocabulary, including negated mentions, deliberately.
    """
    text = claim['statement'].casefold().replace('i\u0307', 'i')
    first = re.split(r'[.!?;]', text, maxsplit=1)[0]
    family, variant = context['family'], context['variant']
    eligibility = {
        'quantity_money_word': family == 'line_quantity',
        'research_missing_pattern': family == 'direct_documents' and variant == 'absent_complete',
        'negative_acceptance_pattern': family == 'acceptance_timing' and variant == 'absent_partial',
        'law_words_without_source': not finding['source_ids'],
    }
    matches = {
        'quantity_money_word': bool(re.search(r'\b(?:tutar\w*|fiyat\w*|bedel\w*)\b', first)),
        'research_missing_pattern': bool(re.search(r'araştırma\w*[^.!?;]{0,100}(?:eksik|bulunm|yok)', first)),
        'negative_acceptance_pattern': bool(re.search(r'kabul\s+(?:yapılmamış|edilmemiş|gerçekleşmemiş|yoktur)', first)),
        'law_words_without_source': bool(re.search(r'\b(?:kanun\w*|mevzuat\w*|tebliğ\w*|yönetmelik\w*)\b', text)),
    }
    return {name: {'eligible': eligibility[name], 'flag': eligibility[name] and matches[name]}
            for name in PROBE_NAMES}
