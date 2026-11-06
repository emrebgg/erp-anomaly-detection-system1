"""Predeclared development labels for textual pairs, not legal expert gold."""
from copy import deepcopy

from payables_system2.protocol import digest
from . import procurement_pair_relations as relations
from .procurement_condition_cases import cases as old_cases

# Each premise is judged alone. Missing entries are undetermined. Attributed
# claims do not entail that the claimed circumstance actually holds. Direct
# claim/fact twins below test app provenance without changing the model input.
LABELS = {
    'annual_report': {'F1': ('A1', 'A4')},
    'medical_neither': {'F1': ('M0 M1', ''), 'F2': ('', 'M2 M3')},
    'annual_future_intention': {'F1': ('A1', ''), 'F2': ('A2', 'A3'), 'F3': ('', 'A4')},
    'split_different_suppliers': {'F1': ('S1 S2', ''), 'F2': ('S3', '')},
    'annual_with_opinion': {'F1': ('A1', ''), 'F2': ('A2', 'A3'), 'F3': ('A4', '')},
    'unrelated_cash_difficulty': {},
    'split_purpose': {'F2': ('S1 S2 S3', '')},
    'split_separate_needs': {'F2': ('', 'S1 S2 S3')},
    'medical_other_branch': {'F1': ('M0', 'M1')},
    'medical_conflict': {'F1': ('M0 M1', ''), 'F2': ('M3', 'M2'), 'F3': ('', 'M3')},
    'annual_opinion_claim_only': {'F1': ('A1', ''), 'F2': ('A2', 'A3')},
    'medical_emergency': {'F1': ('M0 M1', ''), 'F2': ('M3', 'M2')},
    'medical_report': {'F1': ('M0 M1', '')},
    'split_report': {},
    'medical_nonstockable': {'F1': ('M0 M1', ''), 'F2': ('M2', 'M3')},
    'annual_below': {'F1': ('', 'A1'), 'F2': ('A2', 'A4')},
    'medical_claim_only': {'F1': ('M0 M1', ''), 'F2': ('', 'M2')},
    'split_purpose_claim_only': {'F1': ('S1 S2', '')},
    'medical_direct_claim': {'F1': ('M0 M1', ''), 'F2': ('', 'M2'), 'C1': ('M3', '')},
    'medical_direct_fact': {'F1': ('M0 M1', ''), 'F2': ('', 'M2'), 'F3': ('M3', '')},
}


def cases():
    result = []
    old = old_cases()
    for case in old:
        family = next(iter(case['reference']['selected_rules']), None)
        atoms = relations.FAMILIES[family] if family else tuple(relations.HYPOTHESES)
        values = {a: case['reference']['values'][a] for a in atoms}
        if 'A3' in values:
            values['A3'] = {'true': 'false', 'false': 'true', 'unknown': 'unknown', 'conflict': 'conflict'}[values['A3']]
        result.append({'id': case['id'], 'name': case['name'], 'origin': case['origin'],
                       'given_family': family, 'premises': {k: deepcopy(case['payload']['case'][k]) for k in ('facts', 'party_claims')},
                       'reference_values': values,
                       'reference_state': next(iter(case['reference']['states'].values()), None)})
    first = 'Alım 22/f bendine dayandırılmıştır; ürün hükümde sayılan ilaç grubundadır.'
    stocking = 'Ürünün stoklanmasının ekonomik olduğu bu görevin açık öncülüdür.'
    emergency = 'Alım konusu ürünün acil durumda kullanım gereği vardır.'
    for number, kind in enumerate(('party_claims', 'facts'), 19):
        premises = {'facts': [{'id': 'F1', 'text': first}, {'id': 'F2', 'text': stocking}], 'party_claims': []}
        premises[kind].append({'id': 'C1' if kind == 'party_claims' else 'F3', 'text': emergency})
        result.append({'id': 'G' + str(number), 'name': 'medical_direct_claim' if kind == 'party_claims' else 'medical_direct_fact',
                       'origin': 'new_synthetic_provenance_twin', 'given_family': 'medical_medicines', 'premises': premises,
                       'reference_values': {'M0': 'true', 'M1': 'true', 'M2': 'false', 'M3': 'unknown' if kind == 'party_claims' else 'true'},
                       'reference_state': 'insufficient_basis' if kind == 'party_claims' else 'no_concern_in_given_scope'})
    if set(LABELS) != {x['name'] for x in result}:
        raise ValueError('pair_case_labels')
    return result


def items():
    result = []
    for case in cases():
        atoms = relations.FAMILIES[case['given_family']] if case['given_family'] else tuple(relations.HYPOTHESES)
        for kind in ('facts', 'party_claims'):
            for premise in case['premises'][kind]:
                yes, no = LABELS[case['name']].get(premise['id'], ('', ''))
                yes, no = set(yes.split()), set(no.split())
                if yes & no or not (yes | no) <= set(atoms):
                    raise ValueError('pair_reference_overlap')
                for atom in atoms:
                    payload = relations.context(premise['text'], atom)
                    result.append({'id': case['id'] + '-' + premise['id'] + '-' + atom, 'case_id': case['id'],
                                   'premise_id': premise['id'], 'kind': kind, 'atom': atom, 'payload': payload,
                                   'pair_sha256': digest(payload), 'source_id': relations.SOURCES[atom],
                                   'reference_relation': 'entails' if atom in yes else 'contradicts' if atom in no else 'undetermined'})
    # Identical text pairs must have identical textual labels even across fact
    # and claim provenance. Provenance is enforced only by deterministic merge.
    labels = {}
    for item in result:
        old = labels.setdefault(item['pair_sha256'], item['reference_relation'])
        if old != item['reference_relation']:
            raise ValueError('pair_duplicate_label_conflict')
    return result
