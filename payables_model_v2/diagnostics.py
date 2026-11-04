"""Descriptive error strata after locked evaluation; never adjusts a model/cut."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from finrca_benchmark.core import read,write_once,sha
from payables_model import metrics as decisions
from . import core,pipeline


def generate(root):
    root=Path(root).resolve();r=pipeline.verify(root);out=root/'outputs'/core.VERSION
    lock=read(out/'prediction_lock.json');pipeline.v1.check_files(out,lock['artifacts'])
    frozen=read(out/'freeze.json');old=read(root/'outputs/payables_model_v1/freeze.json');frames=[]
    selected=r['selected_profile'];cut=frozen['fits'][core.fit_name(selected,11,'synb2b')]['operating_points']['synb2b']['threshold']
    for kind,seed in core.cohorts('test'):
        if kind!='synb2b':continue
        folder=out/'worlds'/f'{kind}_{seed}';p=pd.read_parquet(folder/'predictions.parquet')
        y,_=pipeline.v1.target_labels(folder,p.index,kind)
        x=pd.read_parquet(out/'matrices'/f'{kind}_{seed}'/'features.parquet')
        values=p[[f'{selected}_11__'+c for c in pipeline.CLASSES]].to_numpy(float)
        d=decisions.decode(values,np.repeat(kind,len(y)),cut)
        ref_values=p[['v1_context_catboost_11__'+c for c in pipeline.CLASSES]].to_numpy(float)
        ref=decisions.decode(ref_values,np.repeat(kind,len(y)),old['fits']['context_catboost_11']['threshold'])
        f=pd.DataFrame({'actual':y,'decision':d['decision'],'alarm':d['alarm'],'previous_decision':ref['decision']})
        f['near_known']=x.context__pair_same_context_7d_known.to_numpy()>0
        f['age_days']=x.context__pair_same_context_7d_age_days.to_numpy()
        f['gap']=x.context__pair_same_context_7d_relative_gap.to_numpy()
        f['history']=x.context__edge_history_count.to_numpy()
        frames.append(f)
    frame=pd.concat(frames,ignore_index=True)
    strata={
        'same_context_age': [('Önceki benzer bağlam kaydı yok',~frame.near_known),('0–1 gün',frame.near_known&frame.age_days.le(1)),
            ('1–3 gün',frame.near_known&frame.age_days.gt(1)&frame.age_days.le(3)),('3–7 gün',frame.near_known&frame.age_days.gt(3))],
        'same_context_amount_gap':[('Önceki benzer bağlam kaydı yok',~frame.near_known),('Fark ≤%0,5',frame.near_known&frame.gap.le(.005)),
            ('Fark %0,5–2',frame.near_known&frame.gap.gt(.005)&frame.gap.le(.02)),('Fark >%2',frame.near_known&frame.gap.gt(.02))],
        'edge_history':[('Geçmiş yok',frame.history.eq(0)),('1–3 kayıt',frame.history.gt(0)&frame.history.le(3)),('4+ kayıt',frame.history.gt(3))]}
    result={'version':core.VERSION,'analysis':'descriptive_post_evaluation_error_strata','display_seed':11,
        'prediction_lock_sha256':r['prediction_lock_sha256'],'records':len(frame),'strata':{}}
    lines=['# System 1 V2 · kalan fatura tekrarı hataları','',
        'Bu açıklayıcı tablo dondurulmuş yeni test tahminlerinden, gösterimde kullanılan eğitim tohumu 11 için hesaplandı. Beş SynB2B test ağındaki 500.000 işlem ve 1.500 fatura tekrarı hedefini içerir. Üç eğitim tohumu ortalaması değildir. Aralıklar veri görülmeden analiz kodunda yazıldı; tablolar model/eşik seçimine geri beslenmez. Nedensel açıklama veya bağımsız istatistiksel hipotez testi olarak sunulmaz.','',
        'Bağlam adayı aynı alıcı–satıcı, banka ve vadede geçmiş yedi gün içinde bulunan tutarca en yakın kayıttır. Benzerlik gerçek mükerrerliği veya hileyi tek başına doğrulamaz. “Geçmiş yok” ilgili kayıt ilişkisinin gözlenmediğini belirtir.']
    for key,groups in strata.items():
        rows=[];covered=np.zeros(len(frame),int)
        lines+=['',f'## {key}','','| Grup | Fatura tekrarı hedefi | Doğru tür V2 | Başka hedef türü | Kaçırılan | Doğru tür V1 | Normalde tekrar alarmı | Kapsam dışında tekrar alarmı |',
            '|---|---:|---:|---:|---:|---:|---:|---:|']
        for name,mask in groups:
            covered+=mask.to_numpy(int);f=frame.loc[mask];repeat=f.actual.eq(1)
            row={'group':name,'records':len(f),'repeat_positives':int(repeat.sum()),'correct_repeat':int((repeat&f.decision.eq(1)).sum()),
                'wrong_target_family':int((repeat&f.alarm&f.decision.ne(1)).sum()),'missed':int((repeat&~f.alarm).sum()),
                'previous_correct_repeat':int((repeat&f.previous_decision.eq(1)).sum()),
                'normal_repeat_alarms':int((f.actual.eq(0)&f.decision.eq(1)).sum()),'outside_repeat_alarms':int((f.actual.eq(5)&f.decision.eq(1)).sum())}
            assert row['correct_repeat']+row['wrong_target_family']+row['missed']==row['repeat_positives']
            rows.append(row)
            lines.append('| '+name+' | '+' | '.join(str(row[k]) for k in ['repeat_positives','correct_repeat','wrong_target_family','missed','previous_correct_repeat','normal_repeat_alarms','outside_repeat_alarms'])+' |')
        if not np.all(covered==1):raise ValueError('Strata must partition all records exactly once')
        result['strata'][key]=rows
    destination=root/'docs/benchmarks/payables_model_v2_error_strata.json'
    write_once(destination,result)
    (root/'docs/PAYABLES_MODEL_V2_ERRORS.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    print('Wrote descriptive error strata',sha(destination))


if __name__=='__main__':generate(Path.cwd())
