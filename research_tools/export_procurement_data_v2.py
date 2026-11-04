"""Export ten label-free review examples and the complete data handoff."""
import hashlib
import json
from pathlib import Path
import zipfile

from procurement_legal.schemas import ReviewRequest
from .procurement_challenge_data import generate
from .procurement_data_quality import ROOT, OUTPUT, verify, file_sha

SELECTION = {'instalments':'balanced','bank_history':'repeated_reference','partial_receipts':'short',
    'credit_chain':'corrected','aggregate_invoices':'excess','unit_tax_basis':'different_unit',
    'acceptance_returns':'before_payment','legal_scope':'foreign','coexisting_signals':'both',
    'cancelled_distractor':'cancelled'}


def main():
    checked=verify(OUTPUT)
    folder=ROOT/'output/procurement-data-v2/ornekler'
    if folder.exists(): raise FileExistsError('preserve_existing_examples')
    items,_=generate(1); folder.mkdir(parents=True)
    for item in items:
        if item['variant']!=SELECTION[item['family']]: continue
        body=ReviewRequest.model_validate(item['input']).model_dump(mode='json',exclude_none=True)
        body['provider']='template'
        (folder/(item['family']+'.json')).write_text(json.dumps(body,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
    examples=list(folder.glob('*.json'))
    if len(examples)!=10: raise ValueError('missing_review_example')
    files={'veri/'+p.name:p.read_bytes() for p in OUTPUT.iterdir() if p.is_file()}
    files.update({'ornekler/'+p.name:p.read_bytes() for p in examples})
    files['YONTEM.md']=(ROOT/'docs/PROCUREMENT_DATA_V2.md').read_bytes()
    files['test-sonucu.xml']=(ROOT/'output/tests/procurement-data-v2.xml').read_bytes()
    files['ornek-aktarim-kontrolu.json']=(ROOT/'output/tests/procurement-data-v2-imports.json').read_bytes()
    for name in ('procurement_data_quality.py','procurement_challenge_data.py','export_procurement_data_v2.py'):
        files['uretim-kodu/'+name]=(ROOT/'research_tools'/name).read_bytes()
    files['BASLANGIC.md']='''# Geliştirilmiş satın alma verisi V2

- `YONTEM.md`: veri kalitesi, sayımlar, bölümleme ve açık uyuşmazlıklar.
- `veri/inputs.json`: 1.016 farklı girdi; `veri/answers.json`: ayrı 1.152 kontrol sorusu.
- `veri/partitions.json`: 244 ilişkili grubun tek bölümde kalmasını sağlayan atamalar.
- `veri/evaluation.json`: 1.116 eşleşme ve değiştirilmeden korunan 36 çekimserlik uyuşmazlığı.
- `ornekler/`: uygulamaya doğrudan yüklenebilen on ayrı JSON örneği; cevap anahtarı içermez.

Örnek kullanımı: http://127.0.0.1:8775/satin-alma-inceleme adresinde Dosya yükle düğmesine basın; `ornekler` klasöründen bir JSON seçip önizleyin ve incelemeyi başlatın. Bütün `inputs.json` bir tek işlem isteği değildir. Girdilerin her biri `items[].input` alanındadır.

Veri sentetiktir ve geliştirmede görülmüştür. Bölüm adı bağımsız kör test anlamına gelmez. Uzman puanları ve hukuki başarı alanları boştur. Bu sürüm yeni model eğitimi veya mevcut model başarısında artış iddiası içermez.

Kontrol ve yeniden üretim mevcut tez projesinde çalışır; `uretim-kodu` klasörü bu paketi üreten kaynakların anlık kopyasını içerir. İçerik özetleri dosya tutarlılığı içindir, dijital imza değildir.
'''.encode('utf-8')
    inventory={name:{'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)} for name,raw in sorted(files.items())}
    files['ICERIK.json']=(json.dumps(inventory,ensure_ascii=False,indent=2)+'\n').encode('utf-8')
    archive=ROOT/'output/meeting/satinalma-veri-v2-kullanim-2026-11-02.zip'
    if archive.exists(): raise FileExistsError('preserve_existing_delivery')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for name,raw in files.items(): z.writestr(name,raw)
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None: raise ValueError('archive_integrity_failed')
        for name,entry in inventory.items():
            if hashlib.sha256(z.read(name)).hexdigest()!=entry['sha256']: raise ValueError('delivery_hash_mismatch')
    print(json.dumps({**checked,'import_examples':len(examples),'archive':str(archive),'files':len(files),
                      'bytes':archive.stat().st_size,'sha256':file_sha(archive)},ensure_ascii=False))


if __name__=='__main__': main()
