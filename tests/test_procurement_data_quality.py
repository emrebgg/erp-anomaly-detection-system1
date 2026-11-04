from copy import deepcopy
import json

import pytest

from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.explanation import payload_for
from procurement_legal.schemas import ReviewRequest
from procurement_legal.study import verified_bundle
from research_tools import procurement_data_quality as quality
from research_tools.procurement_challenge_data import generate, base


def source(origin, group, control='line_quantity', status='no_signal'):
    return origin,[{'id':origin+'-a','group_id':group,'family':'test','variant':'base','input':base(0)}],[
        {'id':origin+'-a','checks':[{'control':control,'expected':status,'permitted_sources':[]}]}]


def test_duplicate_input_retains_both_controls_and_merges_related_groups():
    a=source('one','A'); b=source('two','B','line_price')
    items,labels,assignments,audit=quality.merge([a,b])
    assert len(items)==1 and len(labels)==2
    assert len(items[0]['source_cases'])==2 and audit['original_related_groups']==2
    assert audit['connected_groups']==1 and audit['duplicate_input_rows']==1
    assert set(assignments)=={items[0]['id']}


def test_identical_control_annotations_are_preserved_without_double_weighting():
    items,labels,_,audit=quality.merge([source('a','G'),source('b','H')])
    assert len(items)==len(labels)==1
    assert len(labels[0]['source_annotations'])==2
    assert audit['source_annotations']==2 and audit['repeated_control_annotations']==1


def test_conflicting_expectations_are_rejected_instead_of_relabelled():
    with pytest.raises(ValueError,match='conflicting_annotations'):
        quality.merge([source('a','G'),source('b','H',status='review_candidate')])


def test_one_shared_case_keeps_all_counterfactual_siblings_together():
    a=source('a','A'); b=source('b','B','line_price')
    for origin,items,labels in (a,b):
        sibling=deepcopy(items[0]); sibling['id']+='-sibling'; sibling['input']['invoices'][0]['invoice_no']=origin
        items.append(sibling); labels.append({'id':sibling['id'],'checks':deepcopy(labels[0]['checks'])})
    items,_,assignments,audit=quality.merge([a,b])
    assert len(items)==3 and audit['connected_groups']==1
    assert len(set(assignments.values()))==len({r['group_id'] for r in items})==1


def test_array_order_and_explicit_defaults_do_not_create_duplicate_inputs():
    a=source('a','A'); b=source('b','B','line_price')
    b[1][0]['input']['receipt_lines'].reverse()
    b[1][0]['input']['provider']='template'
    items,_,_,_=quality.merge([a,b]); assert len(items)==1


def test_duplicate_source_identity_and_orphan_labels_are_rejected():
    a=source('a','A')
    with pytest.raises(ValueError,match='duplicate_source_id'): quality.merge([a,a])
    b=deepcopy(a); b[2][0]['id']='unrelated'
    with pytest.raises(ValueError,match='source_label_identity'): quality.merge([b])


def test_all_richer_cases_are_valid_and_repeatable_without_expert_labels():
    inputs,labels=generate()
    assert len(inputs)==len(labels)==372
    assert (inputs,labels)==generate()
    assert len({r['family'] for r in inputs})==10
    for item in inputs: ReviewRequest.model_validate(item['input'])
    for invalid in (True,0,51,'12'):
        with pytest.raises(ValueError): generate(invalid)


def test_new_conservative_policy_disagreements_remain_visible():
    inputs,labels=generate(1); corpus=Corpus(); differences=[]
    for item,label in zip(inputs,labels,strict=True):
        result=analyze(ReviewRequest.model_validate(item['input']),corpus=corpus)
        statuses={c['id']:c['status'] for c in result['controls']}
        for check in label['checks']:
            if check['expected']!=statuses.get(check['control']): differences.append((item['family'],item['variant'],check['expected'],statuses[check['control']]))
    assert set(differences)=={
        ('bank_history','pending','no_signal','insufficient_evidence'),
        ('cancelled_distractor','cancelled','no_signal','insufficient_evidence'),
        ('cancelled_distractor','credit','no_signal','insufficient_evidence')}


def test_legacy_artifacts_still_verify_and_audit_counts_distinct_inputs():
    verified_bundle()
    sources=quality.load_sources()
    _,_,_,audit=quality.merge(sources[:1])
    assert audit['source_cases']==720 and audit['unique_inputs']==680
    assert audit['duplicate_input_rows']==40 and audit['control_questions']==720
    assert audit['connected_groups']==160


def test_combined_dataset_is_unique_and_label_metadata_stays_outside_llm_payload():
    items,labels,_,audit=quality.merge(quality.load_sources())
    assert len(items)==1016 and len(labels)==1152 and audit['connected_groups']==244
    corpus=Corpus()
    for item in items[::100]:
        payload=payload_for(analyze(ReviewRequest.model_validate(item['input']),corpus=corpus))
        raw=json.dumps(payload)
        assert item['id'] not in raw
        assert all(key not in raw for key in ('source_annotations','expected','source_group','partition'))


def make_files(tmp_path):
    items,labels,assignments,_=quality.merge([source('a','G'),source('b','H','line_price')])
    quality.write(tmp_path/'inputs.json',{'items':items,'expert_validated':False,'independent_holdout':False})
    quality.write(tmp_path/'answers.json',{'items':labels})
    quality.write(tmp_path/'partitions.json',{'assignments':assignments})
    refresh_manifest(tmp_path)
    return items,assignments


def refresh_manifest(folder):
    quality.write(folder/'manifest.json',{'files':{name:quality.file_sha(folder/name) for name in ('inputs.json','answers.json','partitions.json')}})


def test_file_change_without_matching_inventory_is_rejected(tmp_path):
    make_files(tmp_path); p=tmp_path/'answers.json'; p.write_bytes(p.read_bytes()+b' ')
    with pytest.raises(ValueError,match='hash_mismatch'): quality.verify(tmp_path)


def test_unknown_partition_is_rejected_even_when_file_hash_is_recomputed(tmp_path):
    items,assignments=make_files(tmp_path)
    assignments[items[0]['id']]='unknown'; quality.write(tmp_path/'partitions.json',{'assignments':assignments}); refresh_manifest(tmp_path)
    with pytest.raises(ValueError,match='unknown_partition'): quality.verify(tmp_path)


def test_altered_input_is_rejected_even_when_file_hash_is_recomputed(tmp_path):
    make_files(tmp_path); p=tmp_path/'inputs.json'; data=json.loads(p.read_text(encoding='utf-8'))
    data['items'][0]['input']['invoices'][0]['amount']='99.00'; quality.write(p,data); refresh_manifest(tmp_path)
    with pytest.raises(ValueError,match='input_digest'): quality.verify(tmp_path)


def test_expert_validation_claim_cannot_be_added_to_the_dataset(tmp_path):
    make_files(tmp_path); p=tmp_path/'inputs.json'; data=json.loads(p.read_text(encoding='utf-8'))
    data['expert_validated']=True; quality.write(p,data); refresh_manifest(tmp_path)
    with pytest.raises(ValueError,match='false_validation_claim'): quality.verify(tmp_path)


@pytest.mark.parametrize('rename_group',[False,True])
def test_group_leakage_cannot_be_hidden_by_rehashing_or_renaming_a_group(tmp_path,rename_group):
    origin,items,labels=source('a','G')
    sibling=deepcopy(items[0]); sibling['id']='a-b'; sibling['input']['invoices'][0]['invoice_no']='SYN-OTHER'
    items.append(sibling); labels.append({'id':'a-b','checks':deepcopy(labels[0]['checks'])})
    merged,answers,assignments,_=quality.merge([(origin,items,labels)])
    assignments[merged[0]['id']]='development'; assignments[merged[1]['id']]='evaluation'
    if rename_group: merged[1]['group_id']='G-RENAMED'
    quality.write(tmp_path/'inputs.json',{'items':merged,'expert_validated':False,'independent_holdout':False})
    quality.write(tmp_path/'answers.json',{'items':answers}); quality.write(tmp_path/'partitions.json',{'assignments':assignments})
    refresh_manifest(tmp_path)
    with pytest.raises(ValueError,match='original_group_was_split' if rename_group else 'related_group_leakage'):
        quality.verify(tmp_path)
