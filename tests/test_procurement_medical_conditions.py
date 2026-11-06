"""Independent reported22f conditions; no clinical fact or legal approval claim."""
from copy import deepcopy
from io import BytesIO
from itertools import product
import json

import pytest
from openpyxl import load_workbook
from pydantic import ValidationError

from procurement_legal.explanation import payload_for
from procurement_legal.imports import preview, HEADERS, checked_value
from procurement_legal.schemas import ReviewRequest
from tests.test_procurement_legal import run, controls, findings
from tests.test_procurement_medical import medical


def independent(stocking='unknown', emergency='unknown', **extra):
    value=medical('medicine','unknown');order=value['orders'][0]
    order.update(medical_reason_reference='',medical_conditions_recorded=True,
        medical_stocking_condition=stocking,medical_emergency_condition=emergency,
        medical_stocking_reference='PRIVATE-STOCK' if stocking!='unknown' else '',
        medical_emergency_reference='PRIVATE-URGENT' if emergency!='unknown' else '')
    order.update(extra);return value


@pytest.mark.parametrize('stocking,emergency',list(product(('yes','no','unknown'),repeat=2)))
def test_independent_conditions_preserve_inclusive_or_and_unknown(stocking,emergency):
    result=run(independent(stocking,emergency))
    expected=('review_candidate' if stocking==emergency=='no' else 'no_signal' if 'yes' in (stocking,emergency) else 'insufficient_evidence')
    assert controls(result)['medical_22f_basis']==expected
    assert result['legal_validation'] is False and result['confirmed_violation_count'] is None
    if expected=='review_candidate':
        f=findings(result,'medical_22f_basis')[0]
        assert f['legal_references'][0]['source_id']=='TR-4734-22F'
        assert f['legal_references'][0]['applicability']['temporal_status']=='verified'
        assert 'ikisinin de karşılanmadığı bildirilmiş' in f['observation']


@pytest.mark.parametrize('field',['medical_stocking_reference','medical_emergency_reference'])
def test_unsourced_definite_claim_is_evidence_gap_not_an_automatic_violation(field):
    value=independent('no','no');value['orders'][0][field]=''
    result=run(value);assert controls(result)['medical_22f_basis']=='insufficient_evidence'
    assert findings(result,'medical_22f_basis')[0]['missing_information']


def test_reference_presence_does_not_turn_unknown_into_true():
    value=independent(medical_stocking_reference='REFERENCE-ONLY',medical_emergency_reference='REFERENCE-ONLY')
    assert controls(run(value))['medical_22f_basis']=='insufficient_evidence'


@pytest.mark.parametrize('reason,stocking,emergency', [('emergency','yes','no'),('non_stockable','no','yes')])
def test_contradiction_with_invoked_single_reason_needs_reconciliation(reason,stocking,emergency):
    value=independent(stocking,emergency,medical_22f_reason=reason)
    result=run(value)
    assert controls(result)['medical_22f_basis']=='insufficient_evidence'
    assert 'çelişiyor' in findings(result,'medical_22f_basis')[0]['observation']


def test_two_explicit_negative_conditions_are_reviewed_even_if_emergency_was_invoked():
    result=run(independent('no','no',medical_22f_reason='emergency'))
    assert controls(result)['medical_22f_basis']=='review_candidate'


@pytest.mark.parametrize('category',['orthosis','prosthesis','test_consumable','device','non_medical','unknown','mixed'])
def test_first_group_conditions_do_not_decide_other22f_branches(category):
    result=run(independent('no','no',medical_category=category,medical_22f_reason='patient_specific'))
    assert controls(result)['medical_22f_basis']=='insufficient_evidence'


def test_single_legacy_reason_is_not_treated_as_an_exclusive_or():
    legacy=medical('medicine','emergency')
    assert controls(run(legacy))['medical_22f_basis']=='no_signal'
    explicit=independent(medical_22f_reason='emergency',medical_reason_reference='LEGACY')
    assert controls(run(explicit))['medical_22f_basis']=='insufficient_evidence'


@pytest.mark.parametrize('patch',[{'medical_stocking_condition':'yes'}, {'medical_emergency_condition':'no'},
                                {'medical_stocking_reference':'data'}, {'medical_emergency_reference':'data'}])
def test_disabled_condition_record_never_silently_drops_new_fields(patch):
    value=medical();value['orders'][0].update(patch)
    with pytest.raises(ValidationError,match='koşul kaydını etkinleştirin'):ReviewRequest.model_validate(value)


def test_condition_values_and_flag_are_explicit_and_bounded():
    for patch in ({'medical_conditions_recorded':'true'}, {'medical_stocking_condition':True},
                  {'medical_emergency_condition':'false'}, {'medical_stocking_reference':'x'*241}):
        value=independent();value['orders'][0].update(patch)
        with pytest.raises(ValidationError):ReviewRequest.model_validate(value)


@pytest.mark.parametrize('context', [{'country':'foreign'}, {'procurement_scope':'exempt'}, {'procurement_scope':'unknown'}])
def test_scope_gate_still_precedes_two_negative_assertions(context):
    value=independent('no','no');value['context'].update(context)
    assert controls(run(value))['medical_22f_basis']!='review_candidate'


def test_private_condition_references_remain_outside_model_payload():
    result=run(independent('no','no'));payload=json.dumps(payload_for(result),ensure_ascii=False)
    assert 'PRIVATE-STOCK' not in payload and 'PRIVATE-URGENT' not in payload
    assert 'Karşılanmadığı bildirilmiş' in payload


def test_json_import_preserves_two_conditions_without_calling_a_model():
    value=ReviewRequest.model_validate(independent('no','no')).model_dump(mode='json',exclude_none=True)
    value['provider']='ollama';result=preview(json.dumps(value).encode(),'conditions.json')
    assert result['input']['orders']==value['orders']
    assert result['input']['provider']=='template' and result['llm_called'] is False


def test_excel_import_uses_friendly_independent_headers_and_explicit_flag():
    from pathlib import Path
    from types import SimpleNamespace
    path=Path('procurement_legal/templates/satin-alma-sentetik-ornek.xlsx')
    workbook=load_workbook(path);sheet=workbook['Siparisler']
    for row in list(sheet.iter_rows(min_row=2,max_row=sheet.max_row)):
        for cell in row:cell.value=None
    order=ReviewRequest.model_validate(independent('no','no')).model_dump(mode='json',exclude_none=True)['orders'][0]
    fields=list(order)
    for i,name in enumerate(fields,1):
        sheet.cell(1,i,HEADERS.get(name,name));sheet.cell(2,i,order[name])
    stream=BytesIO();workbook.save(stream);workbook.close()
    parsed=preview(stream.getvalue(),'conditions.xlsx')['input']['orders'][0]
    assert parsed==order
    assert checked_value(SimpleNamespace(value='Evet',data_type='s'),'medical_conditions_recorded','Siparisler',2) is True
