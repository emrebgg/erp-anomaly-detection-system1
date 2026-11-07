from copy import deepcopy
from procurement_legal.corpus import Corpus
from procurement_rag.retrieval import RetrievalRequest,retrieve as original_retrieve
from research_tools.evaluate_retrieval_challenge import load_inputs,material_hash,requests_for,summarize
from research_tools.retrieval_normalization_candidate import normalized,retrieve,stem


def test_inputs_and_source_materials_match_the_preregistered_bytes():
    plan=load_inputs()
    assert material_hash(Corpus())==plan['source_materials_sha256']
    assert len(plan['items'])==24 and sum(i['partition']=='reserved' for i in plan['items'])==8
    assert plan['independent_legal_gold'] is plan['exhaustive_relevance_labels'] is False


def test_rank_arithmetic_keeps_target_hits_separate_from_gate_counts():
    def row(id,variant,actual,expected):return {'id':id,'variant':variant,'expected_source_ids':expected,'result':{'matches':[{'source_id':s} for s in actual]}}
    rows=[row('a','positive',['x','a'],['a']),row('b','positive',[],['b']),row('a','foreign_country',[],[]),row('b','foreign_country',['x'],[])]
    result=summarize(rows)
    assert result['positive_queries']==2 and result['target_hit_at_1']==0 and result['target_hit_at_3']==1
    assert result['target_mrr_at_3']==0.25 and result['missed_target_ids']==['b']
    assert result['gate_cases']==2 and result['gate_leak_count']==1
    assert result['legal_relevance_precision'] is result['legal_relevance_recall'] is None
    assert summarize([])['target_mrr_at_3'] is None


def test_expected_answers_do_not_enter_the_retriever_request():
    plan=load_inputs();item=plan['items'][0]
    for variant,body in requests_for(item,plan):
        assert 'expected_source_ids' not in body and 'why' not in body and 'partition' not in body
        assert RetrievalRequest.model_validate(body).query==item['query']
    assert [v for v,_ in requests_for(item,plan)]==['positive',*plan['gate_variants']]


def test_turkish_stem_and_limit_alias_are_deterministic_and_bounded():
    assert stem('limitleri')==stem('sınırı')=='limit'
    assert normalized('TUTARLARI')==normalized('tutarı')==['tutar']
    assert stem.cache_info().maxsize==8192


def test_development_miss_is_recovered_without_modifying_evidence_or_gate_results():
    plan=load_inputs();item=next(i for i in plan['items'] if i['id']=='rc-limit-22d-02')
    corpus=Corpus();original=deepcopy(corpus.data)
    for variant,body in requests_for(item,plan):
        request=RetrievalRequest.model_validate(body);before=original_retrieve(request,corpus);after=retrieve(request,corpus)
        assert after['excluded']==before['excluded']
        if variant=='positive':
            assert 'TR-LIMIT-22D' not in [m['source_id'] for m in before['matches']]
            assert 'TR-LIMIT-22D' in [m['source_id'] for m in after['matches']]
            for match in after['matches']:
                for excerpt in match['excerpts']:assert excerpt['text']==corpus.excerpts[excerpt['id']]['text']
        else:assert after['matches']==before['matches']==[]
    assert corpus.data==original
