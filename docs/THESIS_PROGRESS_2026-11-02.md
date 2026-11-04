# Tez geliştirme durumu - 2 Kasım 2026

## En son: kanıta bağlı açıklama, yeni deney ve canlı ekran

Son kaynak eki: [5018 m.33 denetimi](5018_SOURCE_AUDIT.md). TBMM ilk metni, resmî kurumda sunulan 5436 değişikliği ve mevcut HMB nüshası arasında seçili birinci fıkra bağlantısı yeniden hesaplanabilir biçimde kaydedildi. İlgili değişikliğin yürürlük istisnaları ayrı denetlendi. Dört ek kaynak testi geçti. Güncel konsolide kaynak bağlantısı kurulamadığından 2026 güncelliği doğrulanmış sayılmadı ve LLM kaynak politikası genişletilmedi. Uygulama/deney için geçen 93 teste ek bu dört test ayrı kayıtlıdır.

60 yeni sentetik girdi ve 10 ilişkili temel grupta 150 aktif vaka-kol fırsatı 126 benzersiz gerçek çağrıda değerlendirildi; 24 tekrar kullanım yeni gözlem sayılmadı. Aynı serbest metin görevi için mevcut paket 43/46, tipli paket 37/46 sözleşme geçişi verdi; olumsuz sonuç korundu. Yalnız atom ve sunum seçen farklı görev 34/34 tamamlandı. Aynı içerik model çağrılmadan da üretilebildiği için bu oran anlamsal/hukuki LLM başarısı olarak sunulmadı. [Tam sonuçlar](PROCUREMENT_GROUNDING_RESULTS.md), [ön plan](PROCUREMENT_GROUNDING_PLAN.md), [yeni kaynaklar](research/TYPED_EXPLANATION_NOTES_2026-11-02.md).

İnceleme ekranına kapalı başlayan “Kanıta bağlı açıklama” paneli eklendi. Varsayılan model çağırmaz. İsteğe bağlı model yalnız izinli sunumu seçer; ek serbest metin, başka olgu veya eski incelemeyle eşleşmeyen yanıt reddedilir. Proje özeti doğrulanmış deney sonuçlarını ve indirilen özetin yeni bölümünü gösterir. Yeni 75 açıklamanın 60'ı tanımlı tip/belge kapsamındadır; 15 kanıt eksikliği gözlemi tip tanımlanmadan aktarılır.

93 ilgili Python testi, yeni gerçek Edge akışı ve iki mevcut tarayıcı akışı geçti. Yeni akış 11 istemci sözleşmesi kontrolünü, gerçek dosya içe alımını, sıfır otomatik üretimi, ayrı bir açık yerel model çağrısını, indirmeyi, eski/bozuk cevap reddini ve 390 piksel mobil taşma denetimini kapsar. Web derlemesi geçti; lint yalnız önceki üç ortak bileşen uyarısını verdi. Eski inceleme tarayıcı testinde veri yüklenmesini bekleyen adım eklendi; mevcut girdi sayısı beklentisi korunarak akış tekrar geçti.

Kayıtlar: `output/tests/procurement-grounding-all.xml`, `output/playwright/procurement-grounding/result.json`, `output/playwright/procurement-project/result.json`, `output/playwright/procurement-v4/result.json`. Eski deneylerin kaynak/kod dosyaları değiştirilmedi. Yeni API yayın manifestini sabit özetle kontrol eder; ham veri ve rapor yeniden hesaplanarak doğrulanır.

Güncel [üç sayfalık PDF](../output/pdf/tez-kanita-bagli-aciklama-2026-11-02.pdf) ve [tek toplantı paketi](../output/meeting/tez-kanita-bagli-aciklama-2026-11-02.zip) hazırlandı. Paket içindeki 12 JSON örneği gerçek HTTP işleyicilerinde içe alma, inceleme ve kanıta bağlı açıklamadan geçti; model çağrısı yapılmadı. Kayıt: `output/tests/procurement-grounding-imports.json`. ZIP içindeki bütün dosyalar içerik özetleriyle doğrulandı.

## Son güncelleme: erişim kararı ve eşleşmiş açıklama deneyi

Kullanıcı uzman ve gerçek kurum verisine erişemediğini doğruladı. Geliştirme bu erişime bağlanmadan sentetik deney, kaynak politikası ve açıklama sözleşmesi kapsamında devam ediyor. [Güncel yöntem sınırı](THESIS_NO_EXPERT_ROUTE.md), [yeni toplantı PDF'si](../output/pdf/tez-uzmansiz-deneyler-2026-11-02.pdf).

48 farklı sentetik girdi / 32 ilişkili grup / 34 farklı olgu paketi için şablon, JSON ve şema kolları karşılaştırıldı. Toplam 72 gerçek yerel çağrı; kolların her birinde 36 aktif ve 12 çağrısız vaka var. Ham cevaplar puanlamadan önce kilitlendi. JSON 28/36, şema 34/36 sözleşme geçişi; tam kimlik atfı 29/36 ve 36/36. Reddedilen cevaplar ve 8/2 şablona geri dönüş saklandı. Geçen metinlerde miktar/tutar ve mevcut araştırma belgesini eksik anlatma sorunu görüldü. Sözcük bayrakları hata veya anlam doğruluğu puanı yapılmadı. [Plan](PROCUREMENT_LLM_PLAN.md), [sonuçlar](PROCUREMENT_LLM_RESULTS.md).

42 ilgili Python testi geçti. 144 ham kol/vaka kaydı, kod/kaynak özetleri ve raporun yeniden hesabı doğrulandı. Yeni çalışma `procurement_llm_study` içinde izole edildi; eski satın alma çekirdeği ve model deneyi değişmedi. Mevcut tespit raporu ile 720 vakalık önceki deneyin bütünlük denetimleri de geçti. Yeni deney arayüz veya HTTP davranışını değiştirmedi; mevcut canlı sayfanın yanında güncel açıklama sonuçları dosya paketinden sunulur.

## Bu tur tamamlanan deney

Mükerrer fatura tespiti için altı yeni ikili model gerçekten eğitildi. Aynı satırlar ve 264 sayısal girdi kullanıldı; dokuz korunan model aynı kalibrasyon eşiği kuralıyla karşılaştırıldı. Bütün eşikler dondurulduktan sonra beş yeni sentetik ağdaki 250.000 farklı kayıt değerlendirildi. Model, kaynak, eşik, tahmin ve rapor bütünlükleri doğrulandı. Teknik kesinti, yalnız eski referansın sınıf kayıt biçimine yapılan uyumluluk düzeltmesi ve taşınan değişmemiş dosyalar kayda alındı.

Birincil CatBoost AP farkı −0,70 puan, %95 eşleşmiş aralık yaklaşık [−1,10; −0,30]. İkincil HGB farkı +2,98 puan, aralık [+0,95; +5,42]. Aralıklar beş sentetik ağa koşulludur; ikincil karşılaştırmalarda çoklu sınama düzeltmesi yoktur. Hiçbir ikili model tüm kalibrasyon ağlarında istenen precision ve doğru aday sayısını birlikte sağlayamadı. Kabul koşulları korunarak yeni model üretime alınmadı.

Sıralamanın insan incelemesinde farklı bir kullanımı var: çok sınıflı CatBoost en yüksek skorlu %1 kapasitede tekrarların %99,73'ünü kapsıyor; bu kuyrukta precision %29,92. İnceleme payı önceden tanımlıydı; ek precision hesabı, kilitli sonuçlardan sonra yapılan betimsel iş yükü dökümüdür. Otomatik yüksek kesinlikli karar veya gerçek uzman verimi değildir.

## Kanıt ve açık işler

| Alan | Durum | Dosya / çıktı |
|---|---|---|
| Göreve odaklanan ML karşılaştırması | Tamamlandı; birincil kabul başarısız ve korundu | [Sonuçlar](REPEAT_SPECIALIST_RESULTS.md), [önceden yazılan plan](REPEAT_SPECIALIST_PLAN.md) |
| Mevcut verinin tekilleştirilmesi ve karmaşık koşullar | Tamamlandı; 1.016 farklı girdi / 1.152 kontrol sorusu | [Veri V2](PROCUREMENT_DATA_V2.md) |
| Resmî kaynak ve tarih/kapsam politikası | 17 dosya / 26 seçili parça; mekanik doğrulama hazır | [Mevzuat V4](PROCUREMENT_LEGAL_V4.md) |
| Gerçek yerel LLM davranış kaydı | Tamamlandı; mekanik geçen metinlerde de anlam sorunu görüldü | [LLM koşusu ve sınırlar](PROCUREMENT_STUDY_2026-11-02.md) |
| Tez soruları, yöntem ve geçerlilik tehditleri | Yazıldı; danışman kapsam kararı gerekir | [Yöntem çerçevesi](THESIS_METHOD_AND_EVALUATION.md) |
| Kaynakça | Dört birincil çalışma künyesi doğrulandı | [BibTeX](research/thesis_core_sources_2026-11-02.bib) |
| Gerçek hastane, bağımsız etiket ve hukuki gerekçe başarısı | Henüz ölçülmedi | Yöntem belgesindeki bağımsız iki incelemeci protokolü |
| 5018 m.33 güncel değişiklik zinciri | Açık | Arşiv nüshası doğrulanmış güncel dayanak diye kullanılmıyor |

## Uygulama ve doğrulama

[Proje özeti](http://127.0.0.1:8775/proje-ozeti) yeni model deneyini, olumsuz kabul sonucunu, karar noktası bulunamayan koşuları ve inceleme yükünü gösteriyor. Kaynakları veya kodu değişen rapor gösterilmiyor. Rapor indirme yalnız doğrulanmış araştırma sonucunu okur; model eğitimi/tahmin veya LLM çağrısı başlatmaz. Uzman incelemesine ayrılmış modda araştırmacı uç noktası erişime kapalıdır.

39 ilgili Python testi ve dört gerçek Edge tarayıcı akışı geçti. Yeni akış 11 istemci sözleşmesi kontrolünü; masaüstü, 390 piksel mobil, gerçek JSON/özet indirmesi, sahte doğrulama/terfi iddiasının reddi ve sayfa açılışında model çağrılmamasını kapsar. Web derlemesi geçti; lint yalnız önceki üç ortak bileşen uyarısını bildirdi. Önceki proje karşılaştırmaları, kaynaklı satın alma incelemesi ve 720 vakalık deney gösterimi de tekrar geçti.

Kayıtlar: `output/tests/repeat-specialist.xml`; `output/playwright/repeat-specialist/result.json`, `procurement-project/result.json`, `procurement-v4/result.json`, `procurement-study/result.json`. Yeni model doğrulaması: `.venv/Scripts/python.exe -m repeat_specialist.pipeline verify`.

## Devam için araştırma kararları

1. Danışmanla başlık ve katkı mevcut sentetik deney/kaynak politikası/açıklama sözleşmesi kapsamında netleştirilir. Uzman ve kurum erişimi geleceğe bırakılır.
2. Kilitli raporlardan üç ayrı sonuç bölümü yazılır; veri birimleri ve başarı yüzdeleri birleştirilmez.
3. Yeni açıklama iyileştirmesi için ölçü türü ve belge durumu aktarımı araştırılır. Sonuçlar görülmüş bu sürüm değiştirilmez; yeni plan ve ayrı değerlendirme gerekir.
4. Yeni model hipotezi gerekirse yeni plan, yeni kalibrasyon ve yeni değerlendirme verisiyle sınanır. Buradaki görülmüş sonuçlarla aynı sürümün eşikleri değiştirilmez.

Tezin mevcut kanıtı tekrar üretilebilir sentetik model ve kontrol deneyleridir. Gerçek/hukuki başarı iddiası kurulacaksa yukarıdaki bağımsız doğrulama ayrıca tamamlanmalıdır. Bu belge tezin tamamlandığını veya akademik kabulün garanti edildiğini söylemez.
