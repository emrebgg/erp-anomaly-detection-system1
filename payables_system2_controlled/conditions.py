import copy
from payables_model.evidence import assert_no_answers
from payables_system2_v2.knowledge import retrieve
from payables_system2_v2.experiment import inference_payload
from payables_system2_v2.protocol import INSTRUCTION as V2_INSTRUCTION,schema_for
from payables_system2_v3.protocol import INSTRUCTION as V3_INSTRUCTION
from payables_system2.protocol import canonical

ARMS={
    'v2_full':{'prompt':'v2','evidence':'linked','label':'V2 istemi · ilişkili kanıt'},
    'v3_full':{'prompt':'v3','evidence':'linked','label':'V3 istemi · ilişkili kanıt'},
    'v3_primary':{'prompt':'v3','evidence':'primary','label':'V3 istemi · yalnız birincil kayıt'},
}
PROMPTS={'v2':V2_INSTRUCTION,'v3':V3_INSTRUCTION}


def payload_for(bundle,row,arm):
    condition=ARMS[arm]
    payload=copy.deepcopy(inference_payload(bundle,row,'assisted'))
    families=payload['source_task_contract']['supported_families']
    # Same source-specific cards in every arm; no candidate-signal leakage to the control.
    cards=retrieve(families,' '.join(sorted(families)),6)
    payload['policy_cards']=[p for p in cards if not (payload['source']=='synb2b' and p['id']=='P003')]
    if condition['evidence']=='primary':
        aliases=set(payload['primary_record']['evidence_aliases'])
        payload['records']=[r for r in payload['records'] if r['evidence_alias'] in aliases]
        # Even a zero-link count would reveal a search beyond the primary record.
        payload['computed_facts']=[]
        payload['search_coverage']={'scope':'primary_record_only','related_record_search_provided':False,
            'source_fields_structurally_unavailable':payload['source_task_contract'].get('structurally_unavailable',[])}
    assert_no_answers(payload)
    return payload


def messages_for(payload,arm):
    return [{'role':'system','content':PROMPTS[ARMS[arm]['prompt']]+'\nOUTPUT JSON SCHEMA:\n'+canonical(schema_for(payload))},
            {'role':'user','content':canonical(payload)}]


def bundle_for(bundle,payload,arm):
    aliases={r['evidence_alias'] for r in payload['records']}
    return {**bundle,'payload':payload,
        'canonical_records':[r for r in bundle['canonical_records'] if r['evidence_alias'] in aliases],
        'safe_downgrade_families':bundle['safe_downgrade_families'] if ARMS[arm]['evidence']=='linked' else []}
