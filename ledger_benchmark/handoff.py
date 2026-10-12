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
    earlier=[(root/'outputs'/folder,label) for folder,label in [('ledger2026_controls','İlişki CatBoost + referans kontrolü'),
                                                                ('ledger2026_counterparts_controls','Karşı fiş CatBoost + iki kontrol')]
             if folder!=output.name and (root/'outputs'/folder/'benchmark.json').exists()]
    for folder,label in earlier:
        rows.append(row('Önceki · '+label,read(folder/'benchmark.json')['operating_modes']['balanced']['test']))
    for value in report['operating_modes'].values():
        rows.append(row('Yeni · '+value['name'],value['test']))
    types='\n'.join(f"| M{t['marking']} · {t['name']} | {t['support']} | {t['detected']} | %{t['recall']*100:.1f} |" for t in report['per_type'])
    def replications(folder):
        found=[read(path) for path in sorted(folder.glob('replication*.json')) if 'freeze' not in path.name]
        return {replica['seed']:replica for replica in found}
    replication_sections=[]
    released=replications(output)
    if earlier:
        versions=[(label,replications(folder)) for folder,label in earlier]+[('Yayınlanan sürüm',released)]
        lines=[]
        for seed in sorted(released):
            for label,found in versions:
                if seed in found:
                    value=found[seed]['operating_modes']['balanced']['test']
                    lines.append(f"| {seed} | {label} | %{value['precision']*100:.1f} | %{value['recall']*100:.1f} | {value['true_positive']} / {value['false_positive']} / {value['false_negative']} |")
        if lines:
            replication_sections.append('### Aynı yeni koşularda sürümlerin karşılaştırması (dengeli mod)\n\n| Seed | Sürüm | Precision | Recall | TP / FP / FN |\n|---:|---|---:|---:|---:|\n'+'\n'.join(lines)+'\n')
    listed=[('Öğrenilen ilişki modeli',replica) for replica in replications(root/'outputs/ledger2026_relations').values()] if output.name!='ledger2026_relations' else []
    listed+=[('Yayınlanan sürüm',replica) for _,replica in sorted(released.items())]
    for label,replica in listed:
        label=f"{label} · yeni seed {replica['seed']}"
        value=replica['operating_modes']['balanced']['test']
        replication_sections.append(f"### {label}\n\nSeed {replica['seed']}; {replica['documents']:,} fiş, {replica['rows']:,} satır, {replica['positives']} üretilmiş anomali. Sabit model ve eşik kullanıldı; etiket değerleri puanlama bittikten sonra okundu.\n\n| Precision | Recall | TP | FP | FN |\n|---:|---:|---:|---:|---:|\n| %{value['precision']*100:.1f} | %{value['recall']*100:.1f} | {value['true_positive']} | {value['false_positive']} | {value['false_negative']} |\n")
        detail=replica['operating_modes']['balanced']
        interval=detail['confidence_95']
        replication_sections.append(f"%95 fiş bootstrap aralığı: precision %{interval['precision'][0]*100:.1f}–%{interval['precision'][1]*100:.1f}; recall %{interval['recall'][0]*100:.1f}–%{interval['recall'][1]*100:.1f}.\n\n| Tür | Yakalanan / destek | Recall |\n|---|---:|---:|\n"+'\n'.join(f"| M{item['marking']} · {item['name']} | {item['detected']} / {item['support']} | %{item['recall']*100:.1f} |" for item in detail['per_type'])+'\n')
    stress_sections=[]
    for path in sorted((output/'profile_stress').glob('*_report.json')):
        stress=read(path)
        result=stress['renamed_profile_metrics']['balanced']
        shift=stress['work_time_shift']
        stress_sections.append(
            f"Seed {stress['seed']}: bütün hesap/kullanıcı kimlikleri bire bir yeniden adlandırıldığında "
            f"precision %{result['precision']*100:.2f}, recall %{result['recall']*100:.2f} "
            f"({result['true_positive']} TP / {result['false_positive']} FP / {result['false_negative']} FN). "
            f"Yeni kimlikli kayıtların giriş zamanı ayrıca +8 saat kaydırılınca alarm sayısı "
            f"{shift['flag_count']} → {shift['flag_count_after_shift']}; {shift['changed_flags']} fişin alarm kararı değişti. "
            "Zaman müdahalesinde eski etiketlerle precision/recall hesaplanmadı. Model ve eşikler değiştirilmedi. "
            f"Deney izi: `outputs/{output.name}/profile_stress/{path.name}`.")
    real_sections=[]
    sales_path=root/'outputs/salt_audit/v2/report.json'
    if sales_path.exists():
        from salt_audit.integrity import verify_run as verify_sales
        _,sales=verify_sales(root)
        real_sections.append(f"### Gerçek SAP satış siparişleri\n\n{sales['population']['orders']:,} sipariş / {sales['population']['items']:,} kalem, {sales['candidate_count']:,} inceleme adayı. Gerçek anomali etiketi yok; precision/recall bilinmiyor. Muhasebe modeli bu veriye taşınmadı.\n\n2018 oluşturulma grubu eğitim, 2019 eşik bütçesi, 2020 ayrı iş yükü değerlendirmesidir. Kalem tarihleri başlıktan kopyalanır; v2 modelinde süre değişkenleri kullanılmaz. Veri olay logu değildir; fatura/vergi/onay/ödeme kontrolü yapılmadı. Kaynak ve kapsam `REAL_SALES_VALIDATION.md` içindedir.\n\nWeb: http://127.0.0.1:8000/gercek-satis. 180 siparişlik ağırlıklı örneklem ve yalnız kaynak satırlarını gösteren kör paketler hazırdır; uzman değerlendirmesi tamamlanmadı.\n")
    sequence_path=root/'outputs/bpi2019_sequence_v2/report.json'
    if sequence_path.exists():
        from procurement.sequence import verify_experiment
        _,sequence=verify_experiment(root,sequence_path.parent)
        comparison=sequence['baseline_queue_comparison']
        real_sections.append(f"### BPI satın alma logunda ek süreç dedektörleri\n\n{sequence['total_cases']:,} kalemin tamamı ayrıca olay geçişi/benzer grup normlarıyla puanlandı. Ek kuyruk {comparison['new_sequence_cohort_union_cases']:,} aday; önceki {comparison['baseline_review_queue_cases']:,} adayla {comparison['overlap_cases']:,} ortak, {comparison['new_candidates_not_in_baseline_queue']:,} yeni-only aday. Bunlar kapsam/iş yükü sayılarıdır; doğrulanmış hile veya recall artışı değildir. Kaynak olay izi webde ayrı panelden açılır.\n")
    recognition_sections=[]
    if (root/'outputs/salt_recognition_v1/manifest.json').exists():
        from salt_audit.recognition_benchmark import verify_benchmark as verify_recognition
        sales_recognition=verify_recognition(root)
        metric=sales_recognition['controlled_metrics']
        recognition_sections.append(
            f"### Satışta kayıt tutarlılığı türleri\n\nTam gerçek kaynak 500.908 sipariş / 2.319.540 kalemde anahtar ve FK kısıtları tarandı; bu kısıtlarda 0 kaynak bulgusu. "
            f"Ayrı kontrollü deneyde {metric['records']:,} tam paket, {metric['tp']:,} eklenmiş kısıt hatası ve {metric['tn']:,} kontrol: "
            f"FP={metric['fp']}, FN={metric['fn']}; tür eşleşmesi {metric['exact_type_matches']}/{metric['records']}. "
            "Bu doğrudan kısıt kontrollerinin spesifikasyon testidir; gerçek hile precision/recall sonucu değildir. "
            "Kontrollü örnek ve herhangi bir kaynak siparişin türlendirilmiş sorgusu /gercek-satis ekranında açılır.\n")
    if (root/'outputs/bpi_recognition_v3/manifest.json').exists():
        from procurement.recognition_benchmark_v3 import verify_benchmark as verify_process_recognition
        process_recognition=verify_process_recognition(root)
        audit=process_recognition['source_audit']
        metric=process_recognition['controlled_metrics']
        recognition_sections.append(
            f"### Satın almada türlendirilmiş süreç sapmaları\n\nGerçek logdaki {audit['records']:,} kalem incelendi: "
            f"{audit['records_with_observed_deviation']:,} kalemde gözlenen süreç sırası sapması, "
            f"{audit['records_with_review_signal']:,} kalemde belirsizlik/inceleme sinyali. Kümeler örtüşebilir. "
            "Eksik fatura/mal kabul, gerçek ERP geçmişinin tamlığı bilinmediğinde yalnız inceleme sinyalidir; "
            "tekrarlar, iptaller ve aynı zaman damgaları kesin sıra ihlali sayılmaz. "
            f"Ayrı {metric['records']} kayıtlık kontrollü değerlendirmede TP={metric['tp']}, FP={metric['fp']}, FN={metric['fn']}, TN={metric['tn']}. "
            "Gerçek doğruluk ölçülmedi; örnek türü ve kanıt kimlikleri /gercek-veri sayfasında gösterilir.\n")
    test_paths=list((root/'outputs').glob('test_results*.txt'))
    tests=max(test_paths,key=lambda path:path.stat().st_mtime) if test_paths else root/'outputs/test_results.txt'
    verification=tests.read_text(encoding='utf-8-sig') if tests.exists() else 'Kayıtlı test çıktısı yok'
    found=re.search(r'\d+ passed[^\r\n]*',verification)
    verification=found.group(0) if found else verification.strip()[-200:]
    recognition_test_paths=list((root/'outputs').glob('recognition_test_results*.txt'))
    recognition_test_note=''
    if recognition_test_paths:
        recognition_tests=max(recognition_test_paths,key=lambda path:path.stat().st_mtime)
        recognition_test_text=recognition_tests.read_text(encoding='utf-8-sig')
        recognition_result=re.search(r'\d+ passed[^\r\n]*',recognition_test_text)
        if recognition_result:
            recognition_test_note=f"\n\nTürlendirilmiş kontroller ve ilgili API/kaynak regresyonları: `{recognition_result.group(0)}`. Bu hedef paket, önceki tam paket sayısına eklenmez; son arayüz/API düzeltmeleri ayrıca kontrol edilir."
    val=plan['validation_metrics'][plan['selected_model']]
    measured=report['metrics'][report['selected_model']]
    support=plan.get('control_support_h1')
    control_note=f"Açık referans kontrolünün H1 desteği yalnız {support['flags']} alarm / {support['true']} doğru tespittir. Bu küçük örnekle başka işletmeler için yüksek kontrol precision'ı iddia edilmez." if support else ''
    hours=plan.get('hours_control_support') if plan.get('hours_control_accepted') else None
    if hours:
        control_note+=f"\n\nAçık mesai örüntüsü kontrolü, bağlantı-tutarlı eğitim fişlerinde neredeyse hiç mesai dışı girişi olmayan bir kullanıcının mesai dışı girişini işaretler. Eğitimde {hours['train']['flags']} alarm / {hours['train']['true']} doğru, H1'de {hours['h1']['flags']} alarm / {hours['h1']['true']} doğru tespit verdi. Kontrol eğitimdeki kullanıcı kadrosuna ve alışkanlıklarına bağlıdır; yeni kullanıcı veya değişen vardiya düzeninde yeniden öğrenilmelidir."
    design_note=('Karşı fiş özellikleri ve mesai örüntüsü kontrolünün tasarımında yayıncının üretici tanımları ve ayrı bir geliştirme tohumu (20261020) üzerindeki hata analizi kullanıldı. Model, eşik ve kontrol kabulü yine yalnız TRAIN/H1 ile yapıldı; 20261011, 20261012 ve 20261013 tohumları seçimde kullanılmadı. Ayrıntı: `README.md`.') if plan.get('counterparts') else ''
    if plan.get('ensemble'):
        design_note+=' Öğrenilen skor, önceden belirlenmiş beş yapılandırmanın log-odds ortalamasıdır; tek yapılandırma seçilmez. Yayınlanan aday TRAIN/H1 karar kuralıyla seçilir; seçimin gerekçesi `ledger_release.json` içinde kayıtlıdır.'
    integrity_path=output/'evaluation_integrity.json'
    integrity_note=''
    if integrity_path.exists():
        integrity=read(integrity_path)
        if not integrity.get('bundle_bytes_identical', False):
            integrity_note='\nİlk cents_v1 değerlendirmesinde eşikler değişmeden model dosyası gereksiz yere yeniden serileştirildi; dosya SHA değeri değişti. Bu çalışmada dosya baytlarının değişmezliği sağlanmadı. Öncesi/sonrası özetler ve doğrulanan kapsam `evaluation_integrity.json` içinde saklanır. Yeni sürüm aynı eşikler için dosyayı yeniden yazmaz.\n'
    columns=plan['feature_columns']
    counts={prefix:sum(c.startswith(prefix) for c in columns) for prefix in ['context_','peer_','relation_','counterpart_']}
    feature_note=f"{len(columns)} öğrenilen özellik: {len(columns)-sum(counts.values())} temel fiş, {counts['context_']} bağlam, {counts['peer_']} benzer işlem, {counts['relation_']} yönlü fiş ilişkisi"
    feature_note+=(f" ve {counts['counterpart_']} karşı fiş (bağlantılı fişin kullanıcısı, giriş zamanı, gecikmesi) özelliği." if counts['counterpart_'] else ' özelliği.')
    text=f'''# Hocaya sunulacak prototip: muhasebe fişlerinde anomali tespiti

Çalışan web uygulaması: http://127.0.0.1:8000/ · gerçek veri: http://127.0.0.1:8000/gercek-veri

İlk aşama, işletmenin **muhasebe bölümündeki fiş kayıtlarıyla** sınırlıdır. Analiz birimi bütün borç/alacak satırlarıyla birlikte tek fiştir. Tutar, hesap, kullanıcı, tarih ve bağlantılı fiş örüntüleri incelenir. System 1 çalışır; System 2/LLM ve mevzuat gerekçelendirme sonraki aşamadır. Kapsam: `KAPSAM.md`.

Gerçek satın alma logu ve gerçek satış siparişi tabloları, kendi modelleriyle ayrı deneylerdir. Başarı paydaları birleştirilmez; bütün ERP için doğrulanmış başarı iddiası yoktur.

## Daha büyük gerçek veri üzerinde çalışan analizler

{chr(10).join(real_sections) if real_sections else 'Gerçek veri koşuları bu klasörde henüz hazırlanmadı.'}

## Türlendirilmiş bulgular ve kontrollü doğrulama

{chr(10).join(recognition_sections) if recognition_sections else 'Türlendirilmiş deney çıktıları bu klasörde henüz hazırlanmadı.'}

## Aynı muhasebe dönemindeki karşılaştırma

27.939 fiş / 229 etiketli anomali; normal kayıtlar paydadan çıkarılmadı. **H2 daha önce geliştirmede görüldü; yeni kör test değildir.**

| Sürüm / inceleme yaklaşımı | Precision | Recall | Doğru tespit | Yanlış alarm | Kaçırılan |
|---|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

Dengeli mod F1={measured['f1']:.3f}. %95 stratifiye fiş bootstrap aralığı: precision %{report['confidence_95']['precision'][0]*100:.1f}–%{report['confidence_95']['precision'][1]*100:.1f}; recall %{report['confidence_95']['recall'][0]*100:.1f}–%{report['confidence_95']['recall'][1]*100:.1f}. Bunlar farklı şirketlere aktarım veya model seçimi belirsizliğini kapsamaz.

## Yeni rastgele koşularda dayanıklılık

{chr(10).join(replication_sections) if replication_sections else 'Yeni koşunun değerlendirmesi henüz tamamlanmadı.'}

Bu koşular aynı yayıncı veri üreticisinin farklı rastgele gerçekleşmeleridir. İşletme profili, hesap planı ve kullanıcı rolleri aynı kalır. Yeni kayıtlar olmaları **yeni şirket veya gerçek hile doğrulaması** anlamına gelmez. İki yıllık yeni koşu ile altı aylık H2 sonuçlarının paydaları ayrıdır; toplam bir metrik hesaplanmaz.

Seed sonuçları önceki sürümlerde görüldüğünden bu sürüm için bütünüyle kör değildir. Eşikler bu sonuçlarla ayarlanmadı.

## Şirket profiline duyarlılık

{chr(10).join(stress_sections) if stress_sections else 'Profil müdahalesinin ölçümü henüz tamamlanmadı; yeni şirkete aktarım iddiası yoktur.'}

Bu, aynı sentetik veri üzerindeki profil müdahalesidir; bağımsız şirket değerlendirmesi değildir. Yeni şirketin hesap planı, kullanıcı kadrosu ve vardiya düzeni için uygun geçmiş verisi ve ayrı uzman doğrulaması gerekir. CSV yüklemesinde eğitimde görülmemiş hesap/kullanıcı oranı yüksekse arayüz uyarı verir.

## Deney ve seçim

- Kaynak: DIB General Ledger 2026, DOI `10.5281/zenodo.22014653`, CC BY 4.0; yayıncı CSV MD5'i doğrulandı.
- Eğitim: 2023, 50.728 fiş / 405 anomali. Doğrulama: 2024 H1, 23.762 fiş / 216 anomali.
- Seçilen model: `{plan['selected_model']}`; H1 precision %{val['precision']*100:.1f}, recall %{val['recall']*100:.1f}.
- {feature_note} Ham fiş/referans kimlikleri, etiketler, üretici bayrakları ve açıklama kelimeleri modele kodlanmaz.
- Normlar yalnız eğitim kayıtlarından öğrenilir. Denetim tarihinde mevcut H1 geçmişi son dönem için ilişki aramasına eklenir; model/normlar yeniden eğitilmez.
- Model ve üç inceleme politikası doğrulama skorlarıyla sabitlenir. Yeni koşuda tahminler kaydedildikten sonra ayrı etiket değerleri okunur; yeni koşu metrikleriyle eşik/model ayarlanmaz.
- İnceleme bütçeleri 100, 250 ve 500 fiş olarak önceden tanımlıdır; tür kapsamı, tür başına recall ve ilk yakalama sırası raporlanır.

{control_note}

{design_note}
{integrity_note}

Bu, tamamlanmış logların **geriye dönük denetimidir**. Hedef fiş kaynak işlemden sonra girilmiş olabilir; ancak açık denetim zamanında mevcut olmalıdır. Eksik/belirsiz referans tek başına hile değildir. SHAP modelin skorunu açıklar; açık kontrollerde koşullar doğrudan gösterilir. Skorlar kalibre edilmiş hile olasılığı veya hukuki hüküm değildir.

## Dengeli modda tür kırılımı

| Yayıncı senaryosu | H2 örneği | Yakalanan | Recall |
|---|---:|---:|---:|
{types}

Nadir türlerde paydalar küçüktür; birkaç doğru tespit genel başarı garantisi değildir. Sentetik tanımların tarih/kullanıcı örüntüleriyle örtüşmesi, gerçek şirket aktarımında ayrıca sınanmalıdır.

## Hocaya gösterilecek akış

1. Muhasebe fişleri ekranındaki değerlendirme sekmesinde dönem, payda ve yeni rastgele koşu sonuçlarını gösterin.
2. Bir alarmın ham satırlarını, fiş ilişkisini ve model katkılarını/açık kontrol koşullarını açın.
3. Hazır etiketsiz örnek CSV'yi yükleyin; örneğin daha önce değerlendirilmiş H1'den geldiğini açıklayın. Yeni kör doğruluk testi değildir.
4. Kaçırılan kayıtlar ve yanlış alarmları gösterin.
5. Gerçek Veri sayfasında BPI Challenge 2019 kaynağını, süreç türünü ve bir adayın olay dizisini açın. Bu gerçek şirket logudur, ancak hile etiketleri yoktur; ana muhasebe precision/recall ölçümüne dahil edilmez.
6. Yüklenen analizin şirket, kesim zamanı ve model SHA bilgilerini, denetçi karar geçmişini ve sunucu yeniden başladıktan sonra korunduğunu gösterin.
7. Gerçek Veri sayfasındaki ayrı uzman örnekleminden bir kanıt paketi açın. 240 kayıt, alarm ve alarm olmayan gruplardan dört süreç türü boyunca seçildi (120 + 120). Bu pakette model skoru/alarm gerekçesi saklıdır; protokol ve boş karar alanları olan CSV indirilebilir. Örneklem dosyası araştırmacı içindir; uzmanlara yalnız kör kanıt paketi verilir. Ekranlar rol/erişim yalıtımı sağlamaz.
8. Gerçek satış sayfasını açın; SAP kaynağı, kalem/sipariş sayısı, adayın kaynak başlık/kalem satırları ve kör uzman paketi üzerinden daha büyük gerçek veri demosunu gösterin.

## Testler ve tekrar üretim

Önceki tam paketin kayıtlı sonucu: `{verification}`. Etiket/metadata sızıntısı, fiş bütünlüğü, gelecekteki referansların dışlanması, ham H1 kayıtlarının yeniden puanlanması, üç inceleme noktası, model/kontrol açıklaması ve kesintide model dosyasının korunması kontrol edilir.{recognition_test_note}

Komutlar ve ayrıntılı deney düzeni `README.md` içindedir. Aktif artefakt: `outputs/{output.name}/`; yayınlama seçimi `outputs/ledger_release.json`, yeni koşu kayıtları `replication_freeze.json` ve `replication.json` içindedir.

Aşama 2 öncesinde gerçek/uzman tarafından incelenmiş kayıtlarla doğrulama ve alarm kanıt paketinin uzman değerlendirmesi gerekir. Mevzuat ihlali kararı bu sürümle doğrulanmadı.
'''
    target=root/'outputs/HOCA_PROTOTIP_RAPORU.md'
    target.write_text(text,encoding='utf-8')
    print(target)
    return target
