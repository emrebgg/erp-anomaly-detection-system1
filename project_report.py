"""Create the Turkish project handoff from measured artifacts, without rerunning models."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def build():
    def read(relative):
        return json.loads((ROOT / relative).read_text(encoding='utf-8'))
    erp_path = ROOT / 'outputs/erpsim_advanced/benchmark.json'
    erp = read('outputs/erpsim_advanced/benchmark.json') if erp_path.exists() else None
    ledger = read('outputs/ledger2026/benchmark.json')
    model = ledger['selected_model']
    m = ledger['metrics'][model]
    line = lambda label, x: f"| {label} | %{x['precision']*100:.1f} | %{x['recall']*100:.1f} | {x.get('tp', x.get('true_positive'))} | {x.get('fp', x.get('false_positive'))} | {x.get('fn', x.get('false_negative'))} |"
    rows = [line('Muhasebe fişi · önceki ' + model, m)]
    auxiliary_section = ''
    if erp:
        auxiliary_section = ('## Ek: yardımcı ERPsim deneyi\n\n'
                             'Ana muhasebe değerlendirmesine dahil değildir.\n\n'
                             '| Birim | Precision | Recall | Doğru tespit | Yanlış alarm | Kaçırılan |\n'
                             '|---|---:|---:|---:|---:|---:|\n'
                             + line('ERPsim · satır · CatBoost', erp['results']['row']) + '\n'
                             + line('ERPsim · belge · CatBoost', erp['results']['document']) + '\n\n')
    context_path = ROOT / 'outputs/ledger2026_advanced/benchmark.json'
    context = json.loads(context_path.read_text(encoding='utf-8')) if context_path.exists() else None
    context_section = ''
    if context:
        for mode in context.get('operating_modes', {}).values():
            rows.append(line('Bağlamlı CatBoost · ' + mode['name'], mode['test']))
        context_section = '''## Yeni işlem denetimi sürümü

Yeni ekran: http://127.0.0.1:8501/?view=context. Kayıtların tutar/kullanıcı/hesap bağlamı ve referans verdiği belgeyle uyuşması karşılaştırılır. Yalnız eğitimde öğrenilen ekonomik referanslar kullanılır. Ham kimlikler ve açıklama kelimeleri model girdisi değildir; açıklama yalnız bağlantılı belgeler arasındaki benzerlik göstergesine dönüşür.

Model ve dengeli eşik 2024 H1 doğrulamada seçildi: precision %88,8 / recall %84,7. Sonra H2 yeniden değerlendirildi. Geniş inceleme ve az yanlış alarm noktaları da yalnız H1 skorlarıyla seçildi; eklenirken H2 daha önce görülmüştü. Bu nedenle bütün sonuçlar geliştirme sonuçlarıdır.

Bu bir **geriye dönük, tamamlanmış log denetimidir**: ilişki hedefi denetim zamanında mevcut olmalıdır; işlemden sonra girilmiş olsa bile denetim tarihinde bilinen belge kullanılabilir. H2 için H1 geçmişi yalnız ilişki aramasına eklenir, model/normlar yeniden öğrenilmez. Geçmiş veya açıklama eksikse bağlantılı anomaliler kaçabilir.

Kapsamlı mod önceki modelin 56 kaçırdığı anomaliden 15 kaçırılana iner; yanlış alarm 39'dan 26'ya iner. Dengeli mod 196 doğru tespit ve yalnız 7 yanlış alarm üretir. M3 türü kapsamlı modda 27/32, M2 14/14 yakalanır; M8 1/5 ile hâlâ önemli bir kör noktadır. %90 precision ve %90 recall birlikte henüz sağlanmadı.

Çalışan yeni CSV aracı: `analyze_ledger.py kayıtlar.csv --mode coverage --as-of "2024-06-30 23:59:59"`. `text` isteğe bağlıdır; yalnız karşılaştırma için kullanılır. Hazır yükleme örneği `outputs/ledger2026_advanced/etiketsiz_ornek.csv`; önceden değerlendirilmiş sentetik veridendir, yeni doğruluk testi değildir. Arayüzde kayıtların ham satırları, ilişki göstergeleri ve SHAP katkıları birlikte açılır.

'''
    tests = ROOT / 'outputs/test_results.txt'
    verification = tests.read_text(encoding='utf-8-sig') if tests.exists() else 'Test çıktısı henüz kaydedilmedi.'
    match = re.search(r'\d+ passed[^\r\n]*', verification)
    verification = match.group(0) if match else verification.strip()[-300:]
    text = f'''# Hocaya sunulacak prototip: muhasebe fişlerinde anomali tespiti

Çalışan uygulama: http://127.0.0.1:8501/?view=context

Hocanın kapsam önerisi doğrultusunda ilk aşama **işletmenin muhasebe bölümündeki fiş kayıtlarıyla** sınırlandırıldı. Ana kaynak DIB General Ledger 2026; analiz birimi tüm borç/alacak satırlarıyla birlikte tek fiştir. Tutar, hesap, zaman, kullanıcı ve fiş referansları incelenir. Tamamlanmış kayıtların geriye dönük denetimidir. Araştırma sorusu, teslimatlar ve kapsam sınırları `KAPSAM.md` içindedir.

Bu sürüm System 1 içerir: makine öğrenmesi, muhasebe fişi inceleme kuyruğu ve etiketsiz CSV çıkarımı. System 2, LLM ve mevzuat gerekçelendirme henüz uygulanmadı. Satın alma, satış ve üretim sonraki kapsam genişlemeleridir; yardımcı deneylerin metrikleri ana başarıya eklenmez.

## Ölçülen sonuçlar

| Veri / değerlendirme birimi | Precision | Recall | Doğru tespit | Yanlış alarm | Kaçırılan |
|---|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

Normal kayıtlar testten çıkarılıp sınıf oranı değiştirilmedi. Satır ve belge sonuçları ayrı değerlendirme birimleridir; aynı belgenin satırları bağımsız hile vakası sayılmaz. Eşikler yalnız doğrulama/OOF geliştirme verisinden seçildi. Son koşular geliştirme sırasında daha önce görüldü; bunlar yeni kör test sonuçları değildir.

Genel muhasebe testinde **{ledger['protocol']['test']['entries']:,} belge ve {ledger['protocol']['test']['positives']} etiketli anomali** vardır. Önceki LightGBM modelinin %95 belge bootstrap aralığı: precision %{ledger['confidence_95']['precision'][0]*100:.1f}–%{ledger['confidence_95']['precision'][1]*100:.1f}; recall %{ledger['confidence_95']['recall'][0]*100:.1f}–%{ledger['confidence_95']['recall'][1]*100:.1f}. Yeni modelin çalışma noktalarına ait aralıklar kendi değerlendirme ekranında ve JSON raporunda bulunur. Bu aralıklar geliştirme sırasında model seçiminin veya farklı şirketlerin belirsizliğini kapsamaz.

%90 precision ve %90 recall birlikte {'bu muhasebe değerlendirmesinde gözlendi; kapsamı yalnız bu sentetik veridir' if m['precision'] >= .9 and m['recall'] >= .9 else 'henüz karşılanmadı; daha yüksek başarı iddia etmiyoruz'}.

{context_section}
## Ana veri ve yardımcı kaynakların kökeni

1. **BPI Challenge 2019:** gerçek, anonim satın alma logları. 251.734 kalem, 76.349 satın alma belgesi ve 1.595.923 olay. Gerçek anomali/hile etiketi olmadığı için gerçek log üzerinde precision/recall yoktur. Süreç türüne göre 79 kontrol sapması ve istatistiksel adaylar incelemeye alınır; adaylar doğrulanmış ihlal sayılmaz. Kontrollü enjeksiyon sonuçları ayrı gösterilir.
2. **ERPsim:** SAP ERP ortamındaki yayıncı etiketli hile simülasyonları. Geliştirme `normal_2 + fraud_1 + fraud_2`: 74 hileli satır, yalnız 18 hileli belge. Üç belge gruplu katla model/eşik seçildi. `fraud_3`: 37.407 satır, 86 hileli satır ve 14 pozitif belge. Aynı belgenin satırları katlar arasında bölünmez; etiketler ve kimlikler model girdisi değildir. Küçük örnek ve koşular arasındaki farklılık nedeniyle yüksek genel başarı kanıtlanmadı.
3. **[DIB General Ledger 2026](https://doi.org/10.5281/zenodo.22014653):** CC BY 4.0; 102.429 muhasebe belgesi, 256.232 posting satırı ve 850 üretilmiş anomali. Tam dosya yayıncı MD5 değeriyle doğrulandı. Bu gerçek şirket hile verisi değil, bir kurgusal şirketin iki mali yılıdır. İşaretleme/etiket alanları ve üretici bayrakları özelliklerden çıkarılır; gerçek tarihlerden türetilen gecikme/hafta sonu/saat özellikleri üretici anomali tanımlarını yansıtabilir. Bu, tanımlı sentetik senaryolarda algoritma testi olarak yorumlanır.

## Genel muhasebe deney düzeni

Bir belge ancak tüm posting satırları sisteme girildiğinde hazır kabul edilir. Bölümleme belgenin en geç `entered_date` değerine göre yapılır:

- Eğitim: 2023; {ledger['protocol']['train']['entries']:,} belge / {ledger['protocol']['train']['positives']} anomali.
- Doğrulama: 2024 ilk yarı; {ledger['protocol']['validation']['entries']:,} belge / {ledger['protocol']['validation']['positives']} anomali.
- Değerlendirme: 2024 ikinci yarı; {ledger['protocol']['test']['entries']:,} belge / {ledger['protocol']['test']['positives']} anomali.

Kaynak etiketler, üretici işaretlemeleri, ham belge/referans kimlikleri, hesap adları ve serbest metin model girdisi değildir. Hesap/kullanıcı frekansları, görülmeyen hesap göstergeleri ve hesap çiftleri yalnız eğitim referansıyla hesaplanır. Model ve eşik seçimi kaydedilir; tarih özellikleri düzeltilirken aynı değerlendirme dönemi yeniden kullanıldığı için sonuçlar keşif/geliştirme sonucudur.

### Önceki LightGBM modelinin tür bazında sonuçları

| Yayıncı işaretlemesi | Test örneği | Yakalanan | Recall |
|---|---:|---:|---:|
''' + '\n'.join(f"| M{x['marking']} | {x['support']} | {x['detected']} | %{x['recall']*100:.1f} |" for x in ledger['per_type']) + f'''

Toplam recall yüksek olsa bile bazı türlerde düşük başarı olabilir. Kör noktalar bu tabloda ve uygulamanın kaçırılan kayıt görünümünde açıktır.

M3 gecikme türünde kaçırma oranı yüksektir. Normal eğitim kayıtlarının gecikme sınırlarından türetilen son kural + model denemesi, yalnız doğrulamada precision %56,6 / recall %87,0 üretti; F1 ve precision kötüleştiği için reddedildi. Bu denemede son dönem açılmadı. Sonuç `outputs/ledger2026/temporal_control_diagnostic.json` içinde saklanır; başarısız denemeler gizlenmedi.

## Hocaya gösterilecek akış

1. **İşlem denetimi · Bağlam ve referanslar:** değerlendirme sekmesinden veri kökeni, test paydası, üç inceleme yaklaşımı ve tür kırılımı.
2. **Kayıt ve model kanıtı:** bir alarmı açıp ham satırlarını, referans ilişkisini ve SHAP katkılarını inceleyin. Bunlar model skorunu açıklar, hukuki gerekçe değildir.
3. **CSV ile analiz:** tam muhasebe belgelerinin satırlarını yükleyin. Etiket gerekmez. `outputs/ledger2026_advanced/etiketsiz_ornek.csv` 13 satır / altı tam belge içeren hazır örnektir; etiket veya üretici bayrağı içermez. Kayıtlı benchmark'tan alınmıştır, yeni kör doğruluk testi değildir. Sabit model skorları ve inceleme adayları CSV olarak indirilir. Başka ERP şemaları alan eşleştirmesi ve ayrı doğrulama gerektirir.
4. İsteğe bağlı **yardımcı araştırma deneyleri**: ERPsim ve BPI 2019 sonraki genişlemeler için saklanır. İlk aşamanın ana gösterimi muhasebe ekranlarıdır. BPI için gerçek hile etiketi yoktur.

{auxiliary_section}

## Doğrulama ve tekrar üretim

Son test çıktısı: `{verification}`. Testler etiket/metadata sızıntısı, belge bölünmemesi, CSV şeması, skorların değişmezliği, kayıtlı metriklerin kararlarla eşleşmesi ve arayüz akışlarını kapsar.

```powershell
.\\.venv\\Scripts\\python.exe -m pytest -q
.\\.venv\\Scripts\\python.exe ledger2026.py
.\\.venv\\Scripts\\python.exe ledger_advanced.py
.\\.venv\\Scripts\\python.exe -m erp_benchmark.advanced
.\\.venv\\Scripts\\python.exe -m streamlit run app.py --server.port 8501
```

Detaylar: `outputs/ledger2026_advanced/report.md`, `outputs/ledger2026/report.md`, `outputs/erpsim_advanced/GELISTIRILMIS_PROTOTIP_RAPORU.md`, `DATASET_RESEARCH.md`. Kaynak hash'leri, dondurulmuş seçimler, model dosyaları ve ham skorlar yerelde saklanır. Mevzuat uygunluğu, gerçek şirket başarısı ve bütün anomali ailelerinin yakalanması bu prototiple doğrulanmış değildir.
'''
    target = ROOT / 'outputs/HOCA_PROTOTIP_RAPORU.md'
    target.write_text(text, encoding='utf-8')
    print(target)


if __name__ == '__main__':
    build()
