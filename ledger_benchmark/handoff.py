"""Generate the accounting handoff from measured artifacts without fitting."""
import json
import re

from .artifacts import active_output


def build(root):
    def read(path):
        return json.loads(path.read_text(encoding='utf-8'))
    output=active_output(root)
    report=read(output/'benchmark.json')
    plan=read(output/'development.json')
    previous=read(root/'outputs/ledger2026/benchmark.json')
    old_context=read(root/'outputs/ledger2026_advanced/benchmark.json')
    rows=[]
    def row(label,metrics):
        return f"| {label} | %{metrics['precision']*100:.1f} | %{metrics['recall']*100:.1f} | {metrics['true_positive']} | {metrics['false_positive']} | {metrics['false_negative']} |"
    rows.append(row('Önceki LightGBM',previous['metrics'][previous['selected_model']]))
    rows.append(row('Önceki bağlamlı CatBoost',old_context['metrics'][old_context['selected_model']]))
    for value in report['operating_modes'].values():
        rows.append(row('Yeni · '+value['name'],value['test']))
    types='\n'.join(f"| M{t['marking']} · {t['name']} | {t['support']} | {t['detected']} | %{t['recall']*100:.1f} |" for t in report['per_type'])
    replication_sections=[]
    for folder,label in [('ledger2026_relations','Öğrenilen model · yeni seed 20261010'),
                         (output.name,'Yayınlanan sürüm · yeni rastgele koşu')]:
        path=root/'outputs'/folder/'replication.json'
        if not path.exists():
            continue
        replica=read(path)
        value=replica['operating_modes']['balanced']['test']
        replication_sections.append(f"### {label}\n\nSeed {replica['seed']}; {replica['documents']:,} fiş, {replica['rows']:,} satır, {replica['positives']} üretilmiş anomali. Sabit model ve eşik kullanıldı; etiket değerleri puanlama bittikten sonra okundu.\n\n| Precision | Recall | TP | FP | FN |\n|---:|---:|---:|---:|---:|\n| %{value['precision']*100:.1f} | %{value['recall']*100:.1f} | {value['true_positive']} | {value['false_positive']} | {value['false_negative']} |\n")
        detail=replica['operating_modes']['balanced']
        interval=detail['confidence_95']
        replication_sections.append(f"%95 fiş bootstrap aralığı: precision %{interval['precision'][0]*100:.1f}–%{interval['precision'][1]*100:.1f}; recall %{interval['recall'][0]*100:.1f}–%{interval['recall'][1]*100:.1f}.\n\n| Tür | Yakalanan / destek | Recall |\n|---|---:|---:|\n"+'\n'.join(f"| M{item['marking']} · {item['name']} | {item['detected']} / {item['support']} | %{item['recall']*100:.1f} |" for item in detail['per_type'])+'\n')
    tests=root/'outputs/test_results.txt'
    verification=tests.read_text(encoding='utf-8-sig') if tests.exists() else 'Kayıtlı test çıktısı yok'
    found=re.search(r'\d+ passed[^\r\n]*',verification)
    verification=found.group(0) if found else verification.strip()[-200:]
    val=plan['validation_metrics'][plan['selected_model']]
    measured=report['metrics'][report['selected_model']]
    support=plan.get('control_support_h1')
    control_note=f"Açık referans kontrolünün H1 desteği yalnız {support['flags']} alarm / {support['true']} doğru tespittir. Bu küçük örnekle başka işletmeler için yüksek kontrol precision'ı iddia edilmez." if support else ''
    text=f'''# Hocaya sunulacak prototip: muhasebe fişlerinde anomali tespiti

Çalışan uygulama: http://127.0.0.1:8501/

İlk aşama, işletmenin **muhasebe bölümündeki fiş kayıtlarıyla** sınırlıdır. Analiz birimi bütün borç/alacak satırlarıyla birlikte tek fiştir. Tutar, hesap, kullanıcı, tarih ve bağlantılı fiş örüntüleri incelenir. System 1 çalışır; System 2/LLM ve mevzuat gerekçelendirme sonraki aşamadır. Kapsam: `KAPSAM.md`.

## Aynı muhasebe dönemindeki karşılaştırma

27.939 fiş / 229 etiketli anomali; normal kayıtlar paydadan çıkarılmadı. **H2 daha önce geliştirmede görüldü; yeni kör test değildir.**

| Sürüm / inceleme yaklaşımı | Precision | Recall | Doğru tespit | Yanlış alarm | Kaçırılan |
|---|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

Dengeli mod F1={measured['f1']:.3f}. %95 stratifiye fiş bootstrap aralığı: precision %{report['confidence_95']['precision'][0]*100:.1f}–%{report['confidence_95']['precision'][1]*100:.1f}; recall %{report['confidence_95']['recall'][0]*100:.1f}–%{report['confidence_95']['recall'][1]*100:.1f}. Bunlar farklı şirketlere aktarım veya model seçimi belirsizliğini kapsamaz.

## Yeni rastgele koşularda dayanıklılık

{chr(10).join(replication_sections) if replication_sections else 'Yeni koşunun değerlendirmesi henüz tamamlanmadı.'}

Bu koşular aynı yayıncı veri üreticisinin farklı rastgele gerçekleşmeleridir. İşletme profili, hesap planı ve kullanıcı rolleri aynı kalır. Yeni kayıtlar olmaları **yeni şirket veya gerçek hile doğrulaması** anlamına gelmez. İki yıllık yeni koşu ile altı aylık H2 sonuçlarının paydaları ayrıdır; toplam bir metrik hesaplanmaz.

## Deney ve seçim

- Kaynak: DIB General Ledger 2026, DOI `10.5281/zenodo.22014653`, CC BY 4.0; yayıncı CSV MD5'i doğrulandı.
- Eğitim: 2023, 50.728 fiş / 405 anomali. Doğrulama: 2024 H1, 23.762 fiş / 216 anomali.
- Seçilen model: `{plan['selected_model']}`; H1 precision %{val['precision']*100:.1f}, recall %{val['recall']*100:.1f}.
- Önceki 106 özelliğe 33 eğitimden öğrenilen benzer işlem özelliği ve 22 yönlü fiş ilişkisi özelliği eklendi. Ham fiş/referans kimlikleri, etiketler, üretici bayrakları ve açıklama kelimeleri modele kodlanmaz.
- Normlar yalnız eğitim kayıtlarından öğrenilir. Denetim tarihinde mevcut H1 geçmişi son dönem için ilişki aramasına eklenir; model/normlar yeniden eğitilmez.
- Model ve üç inceleme politikası doğrulama skorlarıyla sabitlenir. Yeni koşuda tahminler kaydedildikten sonra ayrı etiket değerleri okunur; yeni koşu metrikleriyle eşik/model ayarlanmaz.
- İnceleme bütçeleri 100, 250 ve 500 fiş olarak önceden tanımlıdır; tür kapsamı, tür başına recall ve ilk yakalama sırası raporlanır.

{control_note}

Bu, tamamlanmış logların **geriye dönük denetimidir**. Hedef fiş kaynak işlemden sonra girilmiş olabilir; ancak açık denetim zamanında mevcut olmalıdır. Eksik/belirsiz referans tek başına hile değildir. SHAP modelin skorunu açıklar; açık tutarlılık kontrolünde koşullar doğrudan gösterilir. Skorlar kalibre edilmiş hile olasılığı veya hukuki hüküm değildir.

## Dengeli modda tür kırılımı

| Yayıncı senaryosu | H2 örneği | Yakalanan | Recall |
|---|---:|---:|---:|
{types}

Nadir türlerde paydalar küçüktür; birkaç doğru tespit genel başarı garantisi değildir. Sentetik tanımların tarih/kullanıcı örüntüleriyle örtüşmesi, gerçek şirket aktarımında ayrıca sınanmalıdır.

## Hocaya gösterilecek akış

1. Muhasebe fişleri ekranındaki değerlendirme sekmesinde dönem, payda ve yeni rastgele koşu sonuçlarını gösterin.
2. Bir alarmın ham satırlarını, fiş ilişkisini ve model katkılarını/açık kontrol koşullarını açın.
3. Hazır etiketsiz örnek CSV'yi yükleyin; örneğin daha önce değerlendirilmiş H1'den geldiğini açıklayın. Yeni kör doğruluk testi değildir.
4. Kaçırılan kayıtlar ve yanlış alarmları gösterin. Yardımcı BPI/ERPsim/satış deneyleri ana muhasebe başarısına dahil değildir.

## Testler ve tekrar üretim

Son tam test çıktısı: `{verification}`. Etiket/metadata sızıntısı, fiş bütünlüğü, gelecekteki referansların dışlanması, ham H1 kayıtlarının yeniden puanlanması, üç inceleme noktası, model/kontrol açıklaması ve kesintide model dosyasının korunması kontrol edilir.

Komutlar ve ayrıntılı deney düzeni `README.md` içindedir. Aktif artefakt: `outputs/{output.name}/`; yayınlama seçimi `outputs/ledger_release.json`, yeni koşu kayıtları `replication_freeze.json` ve `replication.json` içindedir.

Aşama 2 öncesinde gerçek/uzman tarafından incelenmiş kayıtlarla doğrulama ve alarm kanıt paketinin uzman değerlendirmesi gerekir. Mevzuat ihlali kararı bu sürümle doğrulanmadı.
'''
    target=root/'outputs/HOCA_PROTOTIP_RAPORU.md'
    target.write_text(text,encoding='utf-8')
    print(target)
    return target
