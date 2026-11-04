"""Prepare a blinded local human review packet; never calls a model or reads gold labels."""
import argparse
import hashlib
import json
from pathlib import Path
import random


def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def create(folder):
    folder=Path(folder).resolve()
    lock=read(folder/'evaluation_lock.json')
    for name,value in lock['artifacts'].items():
        if sha(folder/name)!=value:raise ValueError('Evaluated artifact changed')
    private=[]
    for provider in ['ollama','evren']:
        for case in read(folder/provider/'cases.json'):
            if case['arm']=='v3_full':private.append({'provider':provider,'case':case})
    random.Random(22091028).shuffle(private)
    items=[];mapping=[]
    for i,entry in enumerate(private,1):
        case=entry['case'];blind=f'B{i:03d}'
        items.append({'id':blind,'source':case['sample']['source'],'verdict':case['verdict'],'evidence':case['evidence']})
        mapping.append({'blind_id':blind,'provider':entry['provider'],'sample_id':case['sample']['sample_id'],
            'source':case['sample']['source'],'arm':case['arm'],'mode':case['mode']})
    if not items:raise ValueError('No completed review cases')
    encoded=json.dumps(items,ensure_ascii=False,separators=(',',':'))
    packet_id=hashlib.sha256(encoded.encode()).hexdigest()
    data=encoded.replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    html=HTML.replace('__DATA__',data).replace('__PACKET__',packet_id)
    dest=folder/'human_review';dest.mkdir(exist_ok=True)
    outputs={dest/'kor_aciklama_degerlendirme.html':html,
        folder/'human_review_private_mapping.json':json.dumps({'packet_id':packet_id,'mapping':mapping},ensure_ascii=False,indent=2),
        dest/'protocol.json':json.dumps({'packet_id':packet_id,'records':len(items),'arm':'v3_full',
            'human_review_completed':False,'includes_template_fallback':True,'model_identity_hidden':True,
            'gold_labels_in_packet':False,'ratings_scale':'1 very poor to 5 strong; 0 ungraded',
            'dimensions':['factual_correctness','relevance','actionability','evidence_support'],
            'limitations':['Only current full-evidence condition; not a human prompt ablation.',
                'Evaluate displayed outputs; template fallback separated using private mapping.',
                'Mechanical checks are not human scores.','Independent reviewers need separate IDs/exports.']},ensure_ascii=False,indent=2)}
    for path,text in outputs.items():
        if path.exists():
            if path.read_text(encoding='utf-8')!=text:raise FileExistsError('Existing review packet differs; preserve reviewer work')
        else:
            with path.open('x',encoding='utf-8') as handle:handle.write(text)
    return dest/'kor_aciklama_degerlendirme.html'


HTML='''<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kör açıklama değerlendirmesi · kontrollü System 2</title>
<style>body{font:16px system-ui;margin:0;background:#f4f6f7;color:#15232d}main{max-width:1080px;margin:auto;padding:28px}header,article{background:white;border:1px solid #ccd7dc;border-radius:12px;padding:22px;margin-bottom:18px}h1{font-size:25px}h2{font-size:19px}p,li{line-height:1.6}button,select,input,textarea{font:inherit;padding:9px;border:1px solid #a4b4bc;border-radius:6px}button{cursor:pointer;background:#123f50;color:white}label{display:block;margin:12px 0}select{margin-left:10px}textarea{display:block;width:95%;min-height:64px}pre{font-size:12px;white-space:pre-wrap;overflow-wrap:anywhere;background:#f3f6f7;padding:12px}summary{cursor:pointer;padding:9px}small{color:#45606c}.controls{display:flex;gap:10px;flex-wrap:wrap;align-items:center}.score{border-top:1px solid #d6dfe2;padding-top:12px}.note{background:#eef4f6;padding:12px;border-radius:7px}</style>
<main><header><h1>Kör açıklama değerlendirmesi</h1><p>Her açıklamayı aşağıdaki kaynak ve hesaplanmış gözlemlerle karşılaştırın. Kaynak kimliğiyle eşleşmek, iddianın doğru olduğu anlamına gelmez. Neden veya mevzuat ihlali kanıtlanmış gibi sunuluyorsa bunu ayrıca belirtin.</p>
<p class="note">Bu pakette model kimliği ve gerçek değerlendirme etiketi gizlidir. Görüntülenen açıklamaların bazıları model yanıtı yerine kaynak şablonu olabilir. Henüz insan puanı bulunmaz. Aynı kayda farklı açıklamalar gelmesi mümkündür; her birini bağımsız puanlayın.</p>
<label>Değerlendirici rumuzu <input id="reviewer" value="degerlendirici-1" maxlength="60"></label>
<p><strong id="progress"></strong> · 1 çok zayıf, 5 güçlü; seçilmemiş alan puan değildir.</p>
<div class="controls"><button id="export">Puanları JSON olarak indir</button><small>Veriler bu tarayıcıda saklanır; bir sunucuya gönderilmez. Başka değerlendirici ayrı rumuz ve ayrı çıktı kullanmalı.</small></div><p id="storage" role="status"></p></header><div id="items"></div></main>
<script type="application/json" id="data">__DATA__</script><script>
const items=JSON.parse(document.getElementById('data').textContent),packet='__PACKET__';
const reviewer=document.getElementById('reviewer');let ratings={};
const dimensions={factual_correctness:'Olgusal doğruluk',relevance:'Anomali adayıyla ilgililik',actionability:'Sonraki kontrollerin uygulanabilirliği',evidence_support:'İddianın verilen kanıtlarla desteklenmesi'};
const key=()=>`system2-review:${packet}:${reviewer.value.trim()}`;
const node=(tag,text)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;return e};
function load(){try{ratings=JSON.parse(localStorage.getItem(key())||'{}');}catch{ratings={};}render();}
function complete(r){return Object.keys(dimensions).every(k=>Number(r[k])>=1)&&['yes','no','uncertain'].includes(r.unsupported_claim);}
function save(){try{localStorage.setItem(key(),JSON.stringify(ratings));document.getElementById('storage').textContent='Tarayıcıya kaydedildi.';}catch{document.getElementById('storage').textContent='Tarayıcı kaydı kullanılamıyor; JSON çıktısını indirin.';}progress();}
function progress(){document.getElementById('progress').textContent=`${items.filter(i=>complete(ratings[i.id]||{})).length}/${items.length} açıklama tamamlandı`;}
function field(parent,id,name,title,options){const label=node('label',title),select=node('select');select.setAttribute('aria-label',`${id} ${title}`);for(const [v,t]of options){const o=node('option',t);o.value=v;select.append(o);}select.value=String((ratings[id]||{})[name]||'');select.onchange=()=>{ratings[id]={...(ratings[id]||{}),[name]:select.value};save();};label.append(select);parent.append(label);}
function render(){const container=document.getElementById('items');container.replaceChildren();for(const item of items){const article=node('article');article.append(node('h2',`${item.id} · ${item.source==='finrca'?'Mutabakat vakası':'Fatura işlem geçmişi'}`));article.append(node('p',`Önerilen sınıf: ${item.verdict.classification}`),node('p',item.verdict.summary));for(const [name,list]of [['İddialar',item.verdict.claims],['Karşı kanıt',item.verdict.counterevidence]]){article.append(node('h3',name));const ul=node('ul');for(const claim of list){ul.append(node('li',claim.statement+' · Atıflar: '+[...claim.fact_ids,...claim.evidence_aliases,...claim.policy_ids].join(', ')));}article.append(ul);}for(const [name,list]of [['Eksik bilgi',item.verdict.missing_information],['Önerilen kontroller',item.verdict.recommended_actions]]){article.append(node('h3',name));const ul=node('ul');for(const text of list)ul.append(node('li',text));article.append(ul);}const details=node('details');details.append(node('summary','Kaynak kayıtları, hesaplanmış olgular ve yöntem kartları'),node('pre',JSON.stringify(item.evidence,null,2)));article.append(details);const scores=node('section');scores.className='score';for(const [name,title]of Object.entries(dimensions))field(scores,item.id,name,title,[['','Puan seçin'],...['1','2','3','4','5'].map(v=>[v,v])]);field(scores,item.id,'unsupported_claim','Desteklenmeyen somut iddia var mı?',[['','Seçin'],['yes','Evet'],['no','Hayır'],['uncertain','Belirsiz / ek bilgi gerekli']]);const label=node('label','Gerekçe / sorunlu iddia ve atfı'),note=node('textarea');note.value=(ratings[item.id]||{}).note||'';note.oninput=()=>{ratings[item.id]={...(ratings[item.id]||{}),note:note.value};save();};label.append(note);scores.append(label);article.append(scores);container.append(article);}progress();}
reviewer.onchange=load;document.getElementById('export').onclick=()=>{const out={packet_id:packet,reviewer:reviewer.value.trim(),exported_at:new Date().toISOString(),completed:items.filter(i=>complete(ratings[i.id]||{})).length,total:items.length,ratings};const url=URL.createObjectURL(new Blob([JSON.stringify(out,null,2)],{type:'application/json'}));const a=node('a');a.href=url;a.download=`system2-kor-puanlar-${reviewer.value.replace(/[^a-zA-Z0-9_-]/g,'_')}.json`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};load();
</script></html>'''


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('folder');args=p.parse_args();print(create(args.folder))
