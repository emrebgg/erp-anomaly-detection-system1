"""Write readable results from immutable published metrics; no refit or selection."""
from pathlib import Path
from . import core,pipeline

NAMES={'shared_catboost':'Ortak CatBoost (600 ağaç)','specialist_catboost':'Kaynak CatBoost (600 ağaç)',
    'specialist_balanced_catboost':'Sınıf ağırlıklı kaynak CatBoost','specialist_hgb':'Kaynak HGB (200 iterasyon)',
    'v1_context_catboost':'Sabit V1 CatBoost','v1_context_hgb':'Sabit V1 HGB'}
FAMILIES=['Fatura tekrarı','Ödeme geçerliliği / tekrarı','Fatura–ödeme bakiyesi','Satıcı hesabı / banka eşleşmesi']


def pct(value):return 'Ölçülmedi' if value is None else f'%{100*value:.2f}'.replace('.',',')
def points(value):return f'{100*value:+.2f}'.replace('.',',')


def generate(root):
    root=Path(root).resolve();r=pipeline.verify(root);selected=r['selected_profile'];current=r['profiles'][selected]
    lines=['# System 1 V2 · kaynak modelleri ve fatura tekrarı','',
        f"21 Ekim 2026. **Geliştirmede seçilen profil: {NAMES[selected]}.** 21 sabit model, üç eğitim tohumu, ayrı 306.750 kalibrasyon ve **511.250 farklı yeni test kaydı**. Kullanıcı isteğine göre mobil çalışma yapılmadı; kapsam muhasebe/finansta satıcı faturası ve ödeme mutabakatı olarak korundu.",'',
        '**Önceden tanımlanan V2 kabul koşulları '+('karşılandı.' if r['acceptance_met'] else 'birlikte karşılanmadı.')+'** Önceki sürüm ve güçlü kontroller aynı yeni kayıtlarda ölçüldü. Bütün kollar raporlanır. Gerçek şirket, uzman veya hukuki doğrulama iddiası kurulmaz. System 2/LLM sonraki aşamadır.','',
        '## Yöntem ve seçim','',
        'V1 ile aynı 366.750 eğitim kaydı ve 248 girdi kullanıldı. Ortak model, kaynak modelleri ve kaynak modelinde nadir sınıf ağırlığı ayrı kollar olarak karşılaştırıldı. CatBoost bütçesi 600 ağaç; kaynak HGB 200 iterasyon. Kaynak modellerinde her kaydın yalnız ilgili kaynağın modeliyle skorlanması bilinen adaptör bilgisine dayanır. Kimlikler, senaryo adları ve yayıncı cevapları model girdisi değildir. Normal ve kapsam dışı sınıflar ayrıdır.','',
        'Profil, V1\'in artık bilinen kalibrasyon ağlarında kaynaklar eşit ağırlıkla desteklenen aile AP\'si üzerinden seçildi. Bütün 21 fit tamamlanmadan seçim yapılmadı. Daha sonra kaynak başına üç başka kalibrasyon ağı oluşturuldu; her model/kaynak eşiği her üç ağda precision≥%92 ve en az 10 TP koşuluyla recall\'u en yükseğe çıkardı, mümkün değilse kayıtlı F1 yedeğini kullandı. Bu bir olasılık kalibrasyonu değildir.','',
        'Seçim, model ağırlıkları ve eşikler dondurulduktan sonra kaynak başına beş yeni test ağı oluşturuldu. Bütün V2 profilleri ve sabit V1 kontrollerinin test olasılıkları kilitlendikten sonra etiketler değerlendirildi. Eski testler yeni test diye sunulmadı. Üç eğitim tohumu aynı kayıtları kullanır; örnek sayısı üçle çarpılmaz. Bu dış kurum körlemesi değil, hash kayıtlarıyla yerel süreç disiplinidir.','',
        '[Önceden yazılmış plan ve onarım kaydı](PAYABLES_MODEL_V2_PLAN.md) · [makine planı](benchmarks/payables_model_v2/plan.json) · [geliştirmede seçim](benchmarks/payables_model_v2/selection.json) · [model/eşik dondurma](benchmarks/payables_model_v2/freeze.json) · [tahmin kilidi](benchmarks/payables_model_v2/prediction_lock.json) · [bütün sonuçlar](benchmarks/payables_model_v2/report.json).','',
        '## Kaynak bazında yeni testler','',
        'Her hücre beş test ağı × üç eğitim tohumu ortalamasıdır. Precision hem normal yanlış alarmları hem kapsam dışı hedef alarmlarını sayar. Tür macro F1, kaynakta bulunan normal ve kapsam dışı sınıfları da içerir: SynB2B\'de dört, FinRCA\'da altı sınıf.','',
        '| Kaynak | Profil | Hedef precision | Hedef recall | AP | Tür macro F1 |','|---|---|---:|---:|---:|---:|']
    for kind in core.KINDS:
        for profile in [*core.PROFILES,'v1_context_catboost','v1_context_hgb']:
            m=r['profiles'][profile][kind]
            lines.append('| '+kind+' | '+NAMES[profile]+(' **(seçilen)**' if profile==selected else '')+' | '+' | '.join(pct(m[k]) for k in ['target_precision','target_recall','average_precision','typed_macro_f1'])+' |')
    lines+=['','Büyük kapasiteye geçişin toplam etkisi V1/V2 farkıdır. Kaynaklara ayırmanın etkisi V2 içindeki aynı 600 ağaçlı CatBoost kollarından okunur; HGB ve CatBoost için eşit çalışma süresi veya model kapasitesi iddia edilmez.','',
        '## Doğru aileyle yakalama','',
        '| Kaynak | Aile | Sabit V1 tür recall | Seçilen tür recall | Seçilen tür precision | Seçilen aile AP |','|---|---|---:|---:|---:|---:|']
    for kind in core.KINDS:
        old=r['profiles']['v1_context_catboost'][kind]
        for i,family in enumerate(FAMILIES):
            m=current[kind]['families'][i]
            lines.append('| '+kind+' | '+family+' | '+' | '.join([pct(old['families'][i]['typed_recall']),pct(m['typed_recall']),pct(m['typed_precision']),pct(m['average_precision'])])+' |')
    lines+=['','SynB2B ödeme geçerliliği/bakiye ailelerini desteklemez. Desteklenmeyen bir sınıf ortak modelin en olası çıktısı olursa yetersiz kanıt verilir; normal yapılmaz. FinRCA\'daki etiketler yayıncının kurduğu sentetik hata ve meşru istisnalardır. Tam görünen aile sonuçları gerçek süreçlerde tam başarı anlamına gelmez.','',
        '## Eşleşmiş ağ farkları ve belirsizlik','',
        'Önce her test ağındaki üç eğitim tohumu ortalanır. Aynı beş ağdaki seçilen V2 − sabit V1 CatBoost farkı 10.000 bootstrap tekrarıyla özetlenir. Aşağıdaki aralıklar yalnız sabit sentetik üreticiye koşulludur ve beş ağla sınırlıdır; gerçek şirket güven aralığı değildir.','',
        '| Kaynak | Ölçüm | Ortalama fark (puan) | %95 bootstrap aralığı (puan) |','|---|---|---:|---|']
    for kind in core.KINDS:
        for key,label in [('target_precision','Hedef precision'),('target_recall','Hedef recall'),('average_precision','Hedef AP'),('repeat_typed_recall','Doğru fatura tekrarı recall')]:
            d=r['paired_deltas_vs_v1'][kind][key]
            lines.append(f"| {kind} | {label} | {points(d['mean'])} | [{points(d['low'])}; {points(d['high'])}] |")
    lines+=['','## Kabul hedefi ve alarm yükü','',
        'Kabul koşulları: kaynak başına ortalama hedef P/R≥%90; SynB2B doğru fatura tekrarı recall≥%80; iki kaynakta hedef AP\'nin V1 CatBoost\'tan düşük olmaması; SynB2B doğru fatura tekrarı artışının eşleşmiş ağ bootstrap alt sınırının sıfırdan büyük olması. Sonuç yukarıda açıklandı; test sonrasında seçim/eşik değiştirilmedi. Otomatik üretim terfisi yapılmadı.','',
        '| Kaynak | Ağ başına normal yanlış alarm | Ağ başına kapsam dışı hedef alarmı | %1 kapasitede hedef yakalama | %5 kapasitede hedef yakalama |','|---|---:|---:|---:|---:|']
    for kind in core.KINDS:
        m=current[kind]
        lines.append(f"| {kind} | {m['normal_false_alarms']:.2f} | {m['outside_target_alarms']:.2f} | {pct(m['capacities'][0]['target_recall'])} | {pct(m['capacities'][1]['target_recall'])} |")
    lines+=['','Kapasite bütün kayıtların skorla sıralanmasına dayanır; sabit alarm eşiğinden bağımsızdır. FinRCA ağ başına 2.250 vakada 700 hedef içerir: %1 kapasite 23, %5 kapasite 113 vakadır; en fazla %3,29 ve %16,14 hedef yakalanabilir. FinRCA başlangıç kaydı verilmiş geriye dönük vaka görevidir; bütün defterde keşif veya işletme iş yükü ölçümü değildir. SynB2B ağ başına 100.000 işlem, 600 hedef, 900 kapsam dışı ve 98.500 normal kayıt içerir.','',
        '## Masaüstü inceleme ve System 2 paketi','',
        'Ana ekranda model seçimi, kaynak sonuçları, aile metrikleri ve eşleşmiş farklar görünür. Kayıt kuyruğu gösterim için önceden belirlenmiş eğitim tohumu 11\'i kullanır. Yeni yakalanan/kaybedilen ve türü düzeltilen/bozulan kayıtlar ayrı filtrelenir. Önceki model tahmini ve yayıncı değerlendirme etiketi ayrı sütunlardadır. Mobil değişiklik veya mobil test yapılmadı.','',
        'Paket yalnız model hipotezi, skor/eşik, operasyonel kayıtlar, gözlenen göstergeler ve gerçek modelin sayısal katkılarını içerir. Yayıncı doğru cevabı, beklenen çözüm, neden grafı ve mutasyon günlüğü ayrıdır. CatBoost katkıları yerel TreeSHAP\'tir. HGB seçilirse eğitim medyanından sabit özellik sırasıyla yol katkısı kullanılır; bu yöntem sıraya bağlıdır ve SHAP değildir. Ham sınıf skoru farkı ve olasılıklar yerel modelle yeniden doğrulanır. Katkılar nedensel veya hukuki açıklama sayılmaz.','',
        'Sınırlı kayıt getirme gerekli bütün kanıtın tamam olduğunu garanti etmez; paket bunu açıkça işaretler. System 2/LLM anlamlandırması ve resmi mevzuat gerekçelendirmesi çalıştırılmadı. Gerçek veri/uzman erişimi bu sentetik çalışmanın önkoşulu değildir; başka bir LLM\'nin onayı uzman doğrulaması olarak adlandırılmaz. [Aktarım sözleşmesi](SYSTEM1_SYSTEM2_CONTRACT.md).','',
        '## Tez için şekiller ve doğrulama','',
        '[Tespit karşılaştırması · SVG](figures/payables_model_v2/detection_comparison.svg) · [PNG](figures/payables_model_v2/detection_comparison.png) · [Aile recall · SVG](figures/payables_model_v2/family_recall.svg) · [PNG](figures/payables_model_v2/family_recall.png). Şekiller aynı dondurulmuş rapordan üretilir.','',
        '[Doğrulama kaydı](benchmarks/payables_model_v2_20261021_validation.json) · [Tezin deney omurgası](TEZ_DENEY_OMURGASI.md).','',
        '```powershell',r'.\.venv\Scripts\python.exe -m payables_model_v2.pipeline verify',r'.\.venv\Scripts\python.exe -m payables_model_v2.figures',r'.\.venv\Scripts\python.exe -m payables_model_v2.reporting','cd web','npm run build','node e2e/smoke-payables-model-v2.cjs http://127.0.0.1:8768','```','',
        'Yeni boş çalışma için sıra `prepare → train (veya üç worker-seed, sonra select) → calibration → calibrate → test → predict → evaluate → verify` olur. Kayıtlı model ve sonuçların üzerine yazılmaz. İlk girişimde HGB\'nin tamamen boş sütunları ve ağırlık aktarımıyla ilgili onarım, arşivler ve değişmeden taşınan beş CatBoost\'un hash bağları deney planında kayıtlıdır.']
    (root/'docs/PAYABLES_MODEL_V2.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('Wrote docs/PAYABLES_MODEL_V2.md')


if __name__=='__main__':generate(Path.cwd())
