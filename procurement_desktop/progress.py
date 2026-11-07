"""Coverage of main record/process steps; never a legal-compliance score."""
def summary(result):
    from procurement_rag.rationales import latest
    from procurement_rag.process_rationales import latest as latest_process
    process=result.get('process_review')
    rows=(latest(result['rag_rationales']) if result.get('rag_rationales') else [])
    rows+=(latest_process(result['process_rag_rationales']) if result.get('process_rag_rationales') else [])
    drafted={row['finding_id'] for row in rows if row['status']=='llm_draft'}
    prior={row['finding_id'] for row in result.get('model_rationales',{}).get('attempts',[])
           if row['section']=='main' and row['mode']=='llm_draft' and row['finding_id'] not in drafted}
    drafted|=prior
    total=len(result['findings'])+len(process['findings'] if process else [])
    fitted=sum(m['state']=='fitted' for m in process['learning']['models']) if process else 0
    scores=len(process['learning']['scores']) if process else 0
    state=('process_not_run' if not process else 'history_not_supplied' if process['learning']['status']=='not_requested' else
        'library_unavailable' if process['learning']['status']=='model_library_unavailable' else
        ('scored' if scores else 'no_eligible_current') if fitted else 'insufficient_reference')
    return {'total':total,'drafted':len(drafted),'sourceGrounded':sum(r['status']=='llm_draft' and bool(r['packet'].get('sources')) for r in rows)+len(prior),
        'factualOnly':sum(r['status']=='llm_draft' and r['packet'].get('reasoning_mode')=='evidence_only' for r in rows),
        'unsuccessful':sum(r['status']!='llm_draft' for r in rows),'notExplained':max(0,total-len(drafted)),
        'processRan':bool(process),'processCount':len(process['processes']) if process else 0,
        'unlinked':len(process['unlinked_record_ids']) if process else 0,'modelScores':scores,'fitted':fitted,'mlState':state,
        'incompleteControls':sum(c['excluded']>0 or c['status']=='insufficient_evidence' for c in result['controls'])}


def report_notice(result):
    from html import escape
    p=summary(result)
    texts={'process_not_run':'Süreç incelemesi henüz çalıştırılmadı.', 'history_not_supplied':'Geçmiş eklenmedi; ML çalıştırılmadı.',
        'library_unavailable':'Yerel ML bileşeni bulunamadı; model puanı üretilmedi.',
        'insufficient_reference':'Uygun geçmiş kıyası veya değişken özellikler yetersiz; model puanı üretilmedi.',
        'no_eligible_current':'Model hesaplandı; güncel süreçlerde kıyasa uygun kayıt bulunamadı.',
        'scored':f"{p['modelScores']} süreç için ML puanı hesaplandı."}
    text=(texts[p['mlState']]+f" {p['drafted']} / {p['total']} bulguda kabul edilmiş yazılı model taslağı var; "
          f"{p['notExplained']} bulguda henüz yok. {p['sourceGrounded']} kaynaklı, {p['factualOnly']} yalnız olgusal açıklama. "
          'Bu rapor yalnız çalıştırılmış adımları içerir; hukuki uygunluk/ihlal onayı değildir.')
    return '<p class="notice"><b>Çalışan adımların kapsamı.</b> '+escape(text)+'</p>'
