"""Generate thesis tables and scientific figures from the locked experiment."""
import json
import argparse
from pathlib import Path
import zipfile

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from repeat_specialist import core
from repeat_specialist.pipeline import verify
from repeat_specialist.presentation import budget_views

ROOT=Path(__file__).resolve().parents[1]
NAMES={'binary_catboost':'İkili CatBoost','multiclass_catboost':'Çok sınıflı CatBoost',
       'binary_hgb':'İkili HGB','multiclass_hgb':'Çok sınıflı HGB','reference_v1_hgb':'V1 HGB referansı'}


def percent(value): return 'Tanımsız / karar yok' if value is None else f'%{value*100:.2f}'.replace('.',',')
def points(value): return f'{value*100:+.2f}'.replace('.',',')


def main(refresh_derived=False):
    verify(ROOT)
    directory=ROOT/'docs/benchmarks'/core.VERSION
    report=json.loads((directory/'report.json').read_text(encoding='utf-8'))
    budgets=budget_views(report)
    plots=ROOT/'docs/figures'/core.VERSION; plots.mkdir(parents=True,exist_ok=True)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,
                         'svg.fonttype':'none','savefig.facecolor':'white'})
    colors=['#087e7d','#5b7b91','#cc7333','#87775b','#8c9399']
    labels=[NAMES[k] for k in core.PROFILES]
    rng=np.random.default_rng(20261102)
    fig,axes=plt.subplots(1,2,figsize=(12,4.8))
    for ax,metric,title in zip(axes,('average_precision','recall'),('Mükerrerlik AP','Kalibrasyon kuralı altında yakalama')):
        means=[]; lows=[]; highs=[]
        for profile in core.PROFILES:
            world_values=np.array([np.mean([w['methods'][f'{profile}_{s}'][metric] for s in core.SEEDS]) for w in report['worlds']])
            boot=rng.choice(world_values,(10000,len(world_values)),replace=True).mean(axis=1)
            low,high=np.quantile(boot,[.025,.975]); means.append(world_values.mean()*100); lows.append(low*100); highs.append(high*100)
        ax.barh(np.arange(5),means,color=colors,height=.64)
        ax.errorbar(means,np.arange(5),xerr=[np.array(means)-lows,np.array(highs)-means],fmt='none',color='#152d3b',capsize=3)
        ax.set_yticks(np.arange(5),labels if ax is axes[0] else ['']*5); ax.invert_yaxis(); ax.set_xlim(0,100)
        ax.set_xlabel('Yüzde'); ax.set_title(title); ax.grid(axis='x',alpha=.18); ax.set_axisbelow(True)
    fig.suptitle('Aynı girdilerle ikili görev ve çok sınıflı görev karşılaştırması',fontweight='bold')
    fig.text(.5,.025,'250.000 farklı sentetik kayıt · 5 ağ · 3 eğitim tohumu ağ içinde ortalandı · aralıklar üreticiye koşullu',ha='center',fontsize=8)
    fig.text(.5,.005,'Uygun eşik bulunamayan koşulda alarm üretilmedi; yakalama sıfır olarak paydada korundu.',ha='center',fontsize=8)
    fig.tight_layout(rect=(0,.07,1,.93))
    for extension in ('png','svg'): fig.savefig(plots/f'objective_comparison.{extension}',dpi=300,bbox_inches='tight')
    plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(10,3.7))
    for ax,metric,title in zip(axes,('average_precision','recall'),('Eşleşmiş AP farkı','Eşleşmiş recall farkı')):
        for i,learner in enumerate(('catboost','hgb')):
            c=report['contrasts'][learner][metric]
            ax.errorbar(c['mean']*100,i,xerr=[[(c['mean']-c['low'])*100],[(c['high']-c['mean'])*100]],fmt='o',color=colors[i*2],capsize=5)
        ax.axvline(0,color='#999999',linestyle='--',linewidth=1); ax.set_yticks([0,1],['CatBoost','HGB']); ax.set_title(title)
        ax.set_ylim(-.6,1.6); ax.set_xlabel('İkili eksi çok sınıflı, yüzde puan'); ax.grid(axis='x',alpha=.2)
    fig.text(.5,.01,'Eşleşmiş beş ağda %95 bootstrap aralığı; ikincil ölçülerde çoklu sınama düzeltmesi yok.',ha='center',fontsize=8)
    fig.tight_layout(rect=(0,.05,1,1))
    for extension in ('png','svg'): fig.savefig(plots/f'paired_differences.{extension}',dpi=300,bbox_inches='tight')
    plt.close(fig)
    rows=['| Yöntem | Mükerrerlik precision | Recall | AP | 1.000 normalde yanlış alarm |','|---|---:|---:|---:|---:|']
    for profile in core.PROFILES:
        m=report['profiles'][profile]
        rows.append(f"| {NAMES[profile]} | {percent(m['precision'])} | {percent(m['recall'])} | {percent(m['average_precision'])} | {m['normal_alarms_per_1000']:.3f} |")
    contrasts=['| Eşleşmiş karşılaştırma | AP farkı ve %95 aralık (puan) | Recall farkı ve %95 aralık (puan) |','|---|---:|---:|']
    for learner in ('catboost','hgb'):
        a=report['contrasts'][learner]['average_precision']; r=report['contrasts'][learner]['recall']
        contrasts.append(f"| {learner} ikili - çok sınıflı | {points(a['mean'])} [{points(a['low'])}; {points(a['high'])}] | {points(r['mean'])} [{points(r['low'])}; {points(r['high'])}] |")
    capacity=['| Yöntem | %1 kapasitede yakalama | %1 kapasitede precision | %5 kapasitede yakalama | %5 kapasitede precision |','|---|---:|---:|---:|---:|']
    for profile in core.PROFILES:
        m=report['profiles'][profile]
        b=budgets[profile]
        capacity.append(f"| {NAMES[profile]} | {percent(b[0]['recall'])} | {percent(b[0]['precision'])} | {percent(b[1]['recall'])} | {percent(b[1]['precision'])} |")
    acceptance='karşılandı' if report['acceptance']['met'] else 'birlikte karşılanmadı'
    unique_records=f"{report['unique_test_rows']:,}".replace(',','.')
    text=f'''# Mükerrer fatura uzman modeli - gerçek eğitim ve yeni değerlendirme sonucu

2 Kasım 2026. Deney: `{core.VERSION}`. Önceden belirlenen kabul koşulları **{acceptance}**. Üretime otomatik terfi yapılmadı. Karşılaştırma yalnız mükerrerlik/hedef dışı görevidir; genel satın alma anomali veya hukuki doğruluk ölçümü değildir.

Altı yeni model, önceki V3'ün aynen korunmuş 360.000 satırı ve 264 sayısal girdisiyle gerçekten eğitildi. Dokuz eski model yeniden kullanıldı. Üç yeni kalibrasyon ağından sonra model/eşikler donduruldu. Beş yeni değerlendirme ağındaki **{unique_records} farklı kayıt ve {report['unique_repeat_cases']} mükerrerlik hedefi** puanlandı. Bütün 75 skor vektörü etiketler değerlendirmeye açılmadan kilitlendi. Üç eğitim tohumu kayıt sayısını üçe katlamaz.

## Aynı yeni ağlarda ölçümler

{chr(10).join(rows)}

Değerler beş ağ ve üç eğitim tohumu ortalamasıdır. Diğer anomali aileleri ve kapsam dışı örnekler mükerrerlik precision paydasında negatif kalır. Precision tanımsız olduğunda sıfır veya başarılı sonuç diye yazılmaz. Karar noktası bulunmayan koşular atılmaz. Çok sınıflı modellerin tekrar olasılığı aynı ikili eşik kuralıyla değerlendirilir; önceki raporun çok sınıflı tür kararıyla aynı ölçüm değildir.

## Eşleşmiş görev farkı

{chr(10).join(contrasts)}

Önce her ağda üç eğitim tohumu ortalanır; sonra beş ağın eşleşmiş farkları 10.000 bootstrap örneklemiyle değerlendirilir. Bu aralıklar aynı sentetik üreticiye koşulludur; gerçek şirket, bağımsız hastane veya yeni üretici belirsizliği değildir. Birincil karşılaştırma CatBoost AP farkıdır; HGB ve diğer ölçüler ikincildir, çoklu karşılaştırma düzeltmesi yapılmadı.

![Aynı girdili görev karşılaştırması](figures/{core.VERSION}/objective_comparison.png)

![Eşleşmiş görev farkları](figures/{core.VERSION}/paired_differences.png)

## Sınırlı inceleme kapasitesi

{chr(10).join(capacity)}

İnceleme payları ve yakalama ölçüsü planlandı; bu tabloya eklenen precision dökümü kilitli sonuçlardan sonradan türetilen betimsel iş yüküdür, yeni bir doğrulayıcı hipotez testi değildir. Her 50.000 satırlık ağda %1 kapasite 500, %5 kapasite 2.500 kayıt seçer. Hedef oranı %0,3 olduğu için çok yüksek kapsama, otomatik karar için yüksek precision anlamına gelmez. Bu işlem gerçek uzman verimi değildir; eşik başarılarıyla aynı çalışma noktası gibi sunulmaz.

## Kabul ve yorum sınırı

Birincil CatBoost karşılaştırması görev ayrıştırması hipotezini desteklemedi: AP farkı {points(report['contrasts']['catboost']['average_precision']['mean'])} puandır. HGB'de fark {points(report['contrasts']['hgb']['average_precision']['mean'])} puandır; bu ikincil bulgu, yöntemin öğreniciden bağımsız genel bir kazanç sağladığını göstermez. Hiçbir ikili model kalibrasyon ağlarının tamamında gerekli precision ve doğru aday sayısını birlikte sağlayamadı. Bu nedenle sıralama ölçüsü AP hesaplanmaya devam etse de otomatik karar eşiğinde alarm üretilmedi.

Bu ayrım uygulama açısından önemlidir: sıralama, sınırlı insan inceleme kapasitesinde aday bulmak için yararlı olabilir; aynı skorla yüksek kesinlikli otomatik karar verilebildiği sonucu çıkmaz. Modelin veya LLM'nin hukuki değerlendirmeyi üstlenmesi de bu deneyle desteklenmez. Sonuçlar tek sentetik üreticiye ve burada sabitlenmiş bütçeye koşulludur; farklı bir model aramasının sonucu önceden bilinmez.

```json
{json.dumps(report['acceptance'],ensure_ascii=False,indent=2)}
```

İkili hedef fonksiyonu, çok sınıflı hedefle aynı ağaç/iterasyon bütçesinde karşılaştırıldı; kayıp fonksiyonlarının hesap yükü ve kapasitesi eşit varsayılmadı. V1 HGB farklı girdiler/eğitim kapsamıyla güçlü bir referanstır, saf amaç karşılaştırmasının kolu değildir. Sonuçlara göre eşik, model veya kabul koşulu değiştirilmedi.

Yeni ağlar 50.000 satırlıdır; eski V3 ağları 100.000 satırlıydı. Önceki raporlardaki yüzdelerle doğrudan sürüm sıralaması yapılmaz. Ham kurum kimlikleri ve değerlendirme cevapları model girdisi değildir; üretici aynı olduğu için gerçek kurum aktarımı iddia edilmez. Yeni satın alma kontrol V2 seti bu ML eğitimine karıştırılmadı.

Kalibrasyon sırasında eski V1 referans kaydında sınıf listesi bulunmaması teknik kesinti oluşturdu. İlk deneme ve kaynak kopyası korundu. Yalnız referansın yerel altı sınıf sırası açıkça doğrulandı; modeller, ham kalibrasyon kayıtları ve matrisler değişmeden taşındı. İlk kalibrasyon sonuçlarının bu uyumluluk düzeltmesinden önce görülmüş olduğu kayıtta açıkça belirtilir. Parametre/eşik kuralı değiştirilmedi; değerlendirme verisi henüz üretilmemişti. Ayrıntı önceden yazılan plana eklenen uygulama kaydındadır.

Mevcut mevzuat ve LLM zinciri korunur. Bu deney, bir model alarmının hukuka aykırılık olduğunu veya LLM gerekçesinin doğru olduğunu göstermez. Resmî metin, işlem tarihi, kurum kapsamı ve bağımsız uzman değerlendirmesi ayrı gerekliliklerdir.

## Tekrarlama ve kanıt

Önceden yazılan plan: [deney planı](REPEAT_SPECIALIST_PLAN.md). Dosyalar: `docs/benchmarks/{core.VERSION}/`. Kod, kaynak veri, model, eşik ve tahmin özetleri ayrı ayrı saklandı. `python -m repeat_specialist.pipeline verify` hem yayın hem yerel model/veri dosyalarını doğrular. Grafikler PNG ve SVG biçimindedir. Model dosyaları ve ham yeni değerlendirme kayıtları `outputs/{core.VERSION}/` altında korunur.

Yöntem dayanakları: [CatBoost amaç fonksiyonları](https://catboost.ai/docs/en/concepts/loss-functions-classification), [ayrı veride eşik seçimi](https://scikit-learn.org/1.9/modules/classification_threshold.html). Hazır öğreniciler kullanılmıştır; katkı iddiası yeni bir boosting algoritması değildir.
'''
    target=ROOT/'docs/REPEAT_SPECIALIST_RESULTS.md'
    if target.exists() and not refresh_derived: raise FileExistsError('use_refresh_derived_for_figures_and_notes_only')
    target.write_text(text,encoding='utf-8',newline='\n')
    archive=ROOT/'output/meeting/tez-model-deneyi-2026-11-02.zip'; archive.parent.mkdir(parents=True,exist_ok=True)
    if archive.exists() and not refresh_derived: raise FileExistsError('preserve_existing_model_delivery')
    files=[target,ROOT/'docs/REPEAT_SPECIALIST_PLAN.md',ROOT/'docs/THESIS_METHOD_AND_EVALUATION.md',ROOT/'docs/THESIS_PROGRESS_2026-11-02.md',
           ROOT/'docs/research/thesis_core_sources_2026-11-02.bib',*directory.iterdir(),*plots.iterdir(),ROOT/'output/tests/repeat-specialist.xml',
           ROOT/'tests/test_repeat_specialist.py',ROOT/'tests/test_repeat_specialist_service.py',ROOT/'research_tools/repair_repeat_specialist_reference.py',ROOT/'research_tools/report_repeat_specialist.py',
           ROOT/'outputs/repeat_specialist_v1_attempt1/failure.json',*[(ROOT/name) for name in ('repeat_specialist/__init__.py','repeat_specialist/core.py','repeat_specialist/metrics.py','repeat_specialist/pipeline.py','repeat_specialist/presentation.py','repeat_specialist/service.py')]]
    files.extend(ROOT/f'output/playwright/{name}/result.json' for name in ('repeat-specialist','procurement-project','procurement-v4','procurement-study'))
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for path in files:
            if path.is_file(): z.write(path,path.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None: raise ValueError('delivery_archive_crc_failed')
    print(json.dumps({'report':str(target),'archive':str(archive),'acceptance':report['acceptance'],'figures':4},ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--refresh-derived',action='store_true')
    main(parser.parse_args().refresh_derived)
