"""Two narrow m.41 checks. Calendar lower bounds are not legal deadline advice."""
from hashlib import sha256
from pathlib import Path
from copy import deepcopy
from payables_system2.protocol import digest
from procurement_reasoning.core import packet, default_selection, validate_selection
from . import VERSION
from .schemas import TenderRequest
from .sources import definition, at_dates

TITLES={'notification_order':'İhale sonucu bildiriminin onayla sırası','standstill':'Bildirim–sözleşme asgari aralığı'}
LIMIT='Yalnız m.41/1 tarih sırası ve m.41/3 takvim günü alt sınırı. Tam yasal imza günü, tatil, tebliğ saati, davet, ön mali kontrol ve şikâyet süreleri hesaplanmaz. İşaret yokluğu hukuki uygunluk değildir.'


def rules_id():
    root=Path(__file__).parent
    return digest({n:sha256((root/n).read_bytes()).hexdigest() for n in ['core.py','schemas.py','sources.py','source_registry.json']})


def compute(request,base_hash,source=None):
    request=TenderRequest.model_validate(request); source=deepcopy(source or definition())
    entries=[]; checks=[]
    context=request.context
    scoped=(context.country=='TR' and context.institution_type in ('public_hospital','public_entity')
            and context.procurement_scope=='included' and bool(context.scope_reference))
    explicitly_out=(context.country=='foreign' or context.procurement_scope=='exempt' or context.institution_type in ('private_hospital','private_company'))
    for ti,t in enumerate(request.tenders,1):
        excluded=explicitly_out or t.procedure in ('direct_22d','direct_22f') or t.special_regime=='present'
        common=[]
        if not scoped: common.append('Türkiye kamu ihalesi kapsamı ve kapsam dayanağı')
        if t.procedure=='unknown': common.append('İhale usulünün ve ilgili bendin doğrulanması')
        if t.special_regime=='unknown': common.append('Özel rejim veya istisna bulunmadığının doğrulanması')
        complete=t.notifications_complete and len(t.notices)==t.participant_count and all(n.notice_date and n.reference for n in t.notices)
        if not complete: common.append('Bütün isteklilerin bildirim tarihleri, referansları ve aktarımın tamlığı')
        notice_dates=[n.notice_date for n in t.notices if n.notice_date]
        dates=[d for d in [t.approval_date,t.contract_date,*notice_dates] if d]
        temporal=at_dates(source,dates)
        if not temporal: common.append('İşlem tarihlerinde doğrulanmış hüküm sürümü; kaynak aralığı '+source['effective_from']+'–'+source['verified_through'])
        for control in TITLES:
            cid=f'T{ti}:{control}'; missing=list(common); facts=[]
            def fact(label,value):
                facts.append({'id':cid+f':F{len(facts)+1}','label':label,'value':str(value),'evidence_ids':[t.id]})
            if excluded:
                checks.append({'id':cid,'tender_id':t.id,'control':control,'title':TITLES[control],
                    'status':'excluded','reason':'Bu kamu ihale kontrolünün kapsamı dışında veya desteklenmeyen özel rejim/doğrudan temin.'})
                continue
            if control=='notification_order':
                if not t.approval_date or not t.approval_reference: missing.append('Asıl ihale yetkilisi onay tarihi ve referansı')
                if t.approval_date: fact('Bildirilen onay tarihi',t.approval_date)
                if notice_dates: fact('İlk bildirilen tebliğ tarihi',min(notice_dates))
                signal=bool(t.approval_date and notice_dates and min(notice_dates)<t.approval_date)
                observation='Bildirilen ihale sonucu tebliği onay tarihinden önce görünüyor.' if signal else 'Bildirilen tarihlerde onaydan önce tebliğ işareti oluşmadı.'
                application='Asıl ihale yetkilisi onayı ve gerçek tebliğ tarihleri doğrulanırsa, sonucun onaydan sonra bildirilmesi koşuluyla tarih çelişkisi incelenebilir. Kayıt tarihi gerçek tebliğ tarihi olmayabilir.'
                excerpt_id='4734-41p1'
            else:
                minimum=5 if t.procedure in ('negotiated_21b','negotiated_21c') else 10
                if not t.contract_date or not t.contract_reference: missing.append('İmzalı sözleşme tarihi ve belge referansı')
                last=max(notice_dates) if notice_dates else None
                elapsed=(t.contract_date-last).days if t.contract_date and last else None
                if last: fact('Son bildirilen tebliğ tarihi',last)
                if t.contract_date: fact('Bildirilen sözleşme tarihi',t.contract_date)
                if t.procedure!='unknown': fact('Seçili usul için takvim günü alt sınırı',minimum)
                if elapsed is not None: fact('Tarih farkı · takvim günü',elapsed)
                signal=elapsed is not None and elapsed<minimum
                if elapsed==minimum: missing.append('Sınır günde tam günlerin bitişi, tebliğ ve imza zamanı; bu modül son yasal günü belirlemez')
                if t.approval_date and any(d<t.approval_date for d in notice_dates): missing.append('Onay–bildirim tarih çelişkisinin giderilmesi')
                if t.complaint_status=='pending' and not signal: missing.append('Bildirilen başvuru sürecinin sözleşmeye etkisi bu modülün dışında ayrıca değerlendirilmeli')
                observation='Bildirilen sözleşme tarihi, seçili usulün bildirim sonrası takvim günü alt sınırından erken görünüyor.' if signal else 'Takvim günü alt sınırı için erken imza işareti oluşmadı; diğer imza şartları değerlendirilmedi.'
                application='Bütün isteklilere gerçek tebliğ, ihale usulü ve imza kaydı asıl belgelerle doğrulanırsa, bildirilen aralığın beş/on günlük asgari koşulu karşılamaması yönünden aykırılık şüphesi incelenebilir. Tam yasal son gün ve diğer imza engelleri bu hesapla belirlenmez.'
                excerpt_id='4734-41p3'
            status='insufficient_evidence' if missing else 'review_candidate' if signal else 'no_signal'
            checks.append({'id':cid,'tender_id':t.id,'control':control,'title':TITLES[control],'status':status,'reason':observation})
            if status=='no_signal': continue
            state='conditional_concern' if status=='review_candidate' else 'insufficient_basis'
            if not facts: fact('Bildirilen muhatap kayıt sayısı',len(t.notices))
            questions=list(dict.fromkeys([*missing,'Asıl onay, bütün isteklilere tebliğ ve imzalı sözleşme dosyaları',
                'Başvuru/şikâyet, özel rejim, tebliğ yöntemi ve zaman ayrıntıları']))
            argument={'id':cid+':TR-4734-41','source_id':'TR-4734-41','role':'normative_condition','state':state,
                'law':source['law'],'article':'41/1' if control=='notification_order' else '41/3',
                'norm_paraphrase':'İhale sonucu onaydan sonra bütün isteklilere bildirilir.' if control=='notification_order' else '21(b)/(c) ihalelerinde beş, diğer desteklenen ihale usullerinde on günlük asgari bildirim aralığı incelenir.',
                'rule_connection':observation,'conditional_application':application if state=='conditional_concern' else 'Tarih, kapsam veya belge dayanağı tamamlanmadı; bu hükümden aykırılık sonucu çıkarılmadı.',
                'source_excerpts':[{**e,'verified':True} for e in source['excerpts'] if e['id']==excerpt_id]}
            entries.append({'finding_id':cid,'tender_id':t.id,'control':control,'title':TITLES[control],'status':status,
                'state':state,'observation':observation,'mechanical_signal':signal,'facts':facts,'evidence_ids':[t.id],
                'arguments':[argument],'questions':[{'id':cid+f':Q{i+1}','text':q} for i,q in enumerate(questions)],
                'counterpoints':[{'id':cid+':C1','text':'ERP tarihi aktarım veya düzenleme tarihi olabilir; gerçek tebliğ/imza belgesi sonucu değiştirebilir.'}],
                'legal_verdict':'not_determined'})
    return {'version':VERSION,'base_analysis_sha256':base_hash,'input':request.model_dump(mode='json',exclude_none=True),
        'input_sha256':digest(request.model_dump(mode='json',exclude_none=True)),'rules_sha256':rules_id(),'source':source,
        'checks':checks,'entries':entries,'limitations':[LIMIT],
        'legal_validation':False,'semantic_validation':False,'confirmed_violation_count':None}


def assemble(request,base_hash,source=None,selection=None,mode='template',attempts=0,failure_code=None,telemetry=None):
    if mode not in ('template','llm_selection','fallback','no_eligible_basis') or type(attempts) is not int or attempts not in (0,1): raise ValueError('tender_generation_metadata')
    if mode=='llm_selection' and attempts!=1: raise ValueError('tender_model_attempt')
    result=compute(request,base_hash,source); payload=packet(result['entries'])
    selected=validate_selection(selection or default_selection(payload),payload)
    choices={r['finding_id']:r for r in selected['selections']}
    for entry in result['entries']: entry['selection']=choices.get(entry['finding_id'])
    result.update(mode=mode,attempts=attempts,failure_code=failure_code,telemetry=telemetry)
    return {**result,'review_sha256':digest(result)}


def validate_review(value,base_hash,context=None):
    if context is not None and TenderRequest.model_validate(value['input']).context.model_dump(mode='json')!=context: raise ValueError('tender_context_changed')
    expected=assemble(value['input'],base_hash,selection={'selections':[e['selection'] for e in value['entries'] if e['selection'] is not None]},
        mode=value['mode'],attempts=value['attempts'],failure_code=value['failure_code'],telemetry=value['telemetry'])
    if value!=expected: raise ValueError('tender_review_changed')
    return value
