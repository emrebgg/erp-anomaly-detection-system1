# Satın alma incelemesinde insan görüşü ve paket eşleştirme

**7 Kasım 2026:** Yerel uygulamanın 1.19.0 sürümünde [aynı kanıtlı iki görüşü karşılaştırma](PROCUREMENT_REVIEW_COMPARISON_2026-11-07.md) eklendi. Aşağıdaki belge eski araştırma ekranının tarihli akışıdır; yerel biçimin güncel sınırı 8 MiB'dir. Karşılaştırma otomatik uzlaşma veya uzman onayı değildir.

1 Kasım 2026. Bu geliştirme, boş uzman paketi hazırlama adımını insan görüşü yazma, indirme ve aynı inceleme üzerinde geri yükleme akışına tamamlar. Gerçek uzman etiketi toplanmış veya hukuki başarı ölçülmüş sayılmaz.

## Kullanım

1. [Satın alma incelemesini](http://127.0.0.1:8775/satin-alma-inceleme) çalıştırın.
2. **Uzman değerlendirmesi için paket hazırla** bölümünü açın. **Paket hazırla** seçeneği mevcut iki boş paket türünü sunar.
3. **İnsan görüşü yaz / yükle → İnsan değerlendirmesine başla** ile boş formu açın. Kişi, uzmanlık/görev ve tarih kendiliğinden doldurulmaz. Bu bilgiler incelemecinin beyanıdır; kimlik doğrulaması yapılmaz.
4. Vakanın genelini ve her otomatik bulguyu ayrı değerlendirin. İşlem/anomali işareti, mevzuat ile olayın ilişkisi ve varsa gerçek LLM taslağının doğruluğu ayrı alanlardır. Gerekçeyi kendi sözlerinizle yazın; kaynak kayıtlarını ve düzenlemeleri seçin. Ek belge ihtiyacını **Belge ihtiyacını ekle** düğmesiyle listeye ekleyin.
5. **Değerlendirmeli paketi indir** ile dosyayı saklayın. Eksik alanlar varsa taslak olarak indirilebilir. Aynı inceleme sonucunda **Doldurulan paketi yükle** ile geri açabilirsiniz.

Alarm veya otomatik bulgu bulunmayan bir vaka da genel vaka alanından değerlendirilebilir. Böylece insanın kaçırılmış bir işaret hakkındaki görüşü yalnız alarm listesiyle sınırlandırılmaz. Bununla birlikte kullanıcı tarafından vaka seçilmesi bağımsız örneklem oluşturmaz; gerçek recall/precision hesaplanmaz.

## Formun davranışı

- İnsan alanları, otomatik gözlemden kopyalanmaz. Bölüm değiştirirken notlar korunur. Paket hazırlama ve insan görüşü bölümleri arasında geçiş de taslağı silmez.
- Her seferinde tek bölüm düzenlenir. Kayıt seçimi arama ve onarlı sayfalama kullanır; düzenleme havuzundaki kaynaklar ayrı seçilir. İnsan, modelin ilişkilendirmediği bir kayıtla da kendi görüşünü gerekçelendirebilir.
- Paket hazırlama ekranında seçilen `records_only` dosyası geri yüklendiğinde yalnız genel vaka değerlendirmesi bulunur. Otomatik bulgular veya açıklama bu dosyaya sonradan eklenmez.
- Bu inceleme ekranı otomatik sonuçları da gösterebilir. Model çıktısını gizleyen dosyanın burada açılması bağımsız kör değerlendirme değildir.
- Hesaplanan şablon gözlemi LLM gerekçesi diye puanlanamaz. LLM taslağı yoksa doğru/kısmen doğru/yanlış seçenekleri kapatılır; gerçek taslak varsa “taslak yok” değerlendirmesi reddedilir.
- İlerleme sayısı yalnız form alanlarının tamamlanmasını anlatır. Kişi bilgileri, gerekli görüşler ve gerekçeler; desteklenen/desteklenmeyen görüşlerde kayıt dayanağı, desteklenen mevzuat ilişkisinde kaynak ve varsa LLM değerlendirmesi kontrol edilir. Konu ve ek belge ihtiyacı isteğe bağlıdır.
- Form tamamen dolu olsa da `expert_validated=false`, `reviewer_identity_verified=false`, `selection_is_independent=false`; hukuki doğruluk ve gerçek precision/recall alanları boş kalır.
- Yeni analiz açmak önceki görüşü kaldırır. Yeni boş değerlendirme veya dosya açmak da taslağı değiştirir; kullanıcıya önce indirmesi hatırlatılır. Geçersiz dosya mevcut taslağın üzerine yazmaz.
- Mobil görünümde bulgunun Değerlendirme/Kayıtlar/Mevzuat sekmeleri üç sütuna yerleştirildi; Mevzuat düğmesinin kart kenarında kesilmesi giderildi. Not alanının etiketi, bölüm değiştirip geri dönüldüğünde de erişilebilir kalır.

## Paketin hangi sonuçla eşleştiği

Dosyanın kendi içerik özetinin tutması yeterli değildir. Açık sonuçtan yeniden hazırlanan paketle de karşılaştırılır:

1. Vaka kimliği, analiz kimliği, kontrol kodu ve mevzuat paketi özeti aynı olmalı.
2. Kaynak kayıtları/bağlam ve isteğe bağlı açıklama görünümü hem kendi SHA-256 özetiyle hem açık incelemenin özetiyle eşleşmeli. Kaydı değiştirip özeti yeniden hesaplamak kabul edilmez.
3. Açıklama görünümü, aynı vaka/analiz kimliği altında farklı bir LLM yanıtıyla değiştirilmişse de reddedilir.
4. Paket sürümü, sabit sınır beyanları, değerlendirme seçenekleri ve kimlik doğrulama/başarı bayrakları değiştirilemez.
5. Yalnız `review` bölümündeki insan alanları düzenlenir. Kayıt ve kaynak kimlikleri pakette bulunmalı; bulgu kimlikleri doğru ve benzersiz olmalı. Kayıt atıfları özgün ERP kimliği yerine benzersiz paket kimliğini (`I1`, `P1`, `M1` vb.) kullanır; farklı tabloların aynı ERP kimliği çakışmaz.

Serileştirme sözleşmesi önceki paketle aynı kalır: **ECMAScript JSON.stringify UTF-8**. Korunan `evidence` ve `analysis` nesnelerinde alan sırası veya değerleri değiştirilirse içerik özeti de değişebilir. Uygulama üzerinden not düzenlemek korunan alanlara dokunmaz. Özetler sunucu imzası, dosyanın kaynağı veya uzman kimliğinin kanıtı değildir.

Bu ekran yalnız açık incelemeyle eşleşen paketleri alır. Farklı kod/mevzuat sürümünün görüşleri yeni analize otomatik taşınmaz. Özgün inceleme çıktısı ve doldurulan paket birlikte saklanmalıdır; eski sürüm için bağımsız arşiv görüntüleyici bu akışın parçası değildir.

## Dosya ve alan sınırları

- UTF-8 JSON, en fazla 2 MiB. Boyut okuma öncesinde kontrol edilir. İndirme boyutu girintili dosyanın gerçek UTF-8 uzunluğuyla da sınanır; uygulama yeniden okuyamayacağı büyüklükte dosya üretmez.
- Yinelenen, Unicode kaçışıyla farklı yazılmış olsa da aynı anlama gelen alan adları reddedilir. Geçersiz JSON, sonlu olmayan sayı, fazladan içerik, 48'i aşan iç içe yapı ve 100.000'i aşan değer sayısı kabul edilmez.
- Ad 120, uzmanlık/görev 400, konu 200, gerekçe 4.000 karakter; en fazla 20 ek belge açıklaması ve her biri 400 karakter. Değerlendirme günü geçerli takvim tarihi olmalı; İstanbul gününe göre gelecek tarih olamaz.
- Bilinmeyen alan veya puanlama değeri, yinelenen/bilinmeyen bulgu/kayıt/kaynak kimliği reddedilir. İkinci incelemeci uzlaşması uygulanmadığından `adjudication` alanı boş kalır.

Dosya okuma, görüş yazma ve indirme tarayıcıda gerçekleşir. Sunucuya kayıt, LLM çağrısı, otomatik model güncellemesi veya başarı puanı üretimi yoktur. Kalıcı tarayıcı depolaması kullanılmaz; indirmeden sayfadan ayrılınca notlar kaybolur. İnsan metinleri uygulama talimatı veya HTML olarak çalıştırılmaz.

## Doğrulama

- `npm run test:expert-packet -- http://127.0.0.1:8775`: **61 sözleşme kontrolü geçti.** Gerçek TypeScript kitaplığı ve yerel API'nin gerçek sentetik inceleme yanıtı kullanıldı. LLM varlığı kuralının bir testi açıkça simüle edildi; hukuki doğruluk testi değildir.
- `npm run smoke:procurement-expert-review -- http://127.0.0.1:8775`: gerçek Edge / gerçek API. Boş alanlar, bölüm geçişi, seçilen dayanaklar, indirme/geri yükleme, değişmeyen kaynak özetleri, bozuk ve yeniden özetlenmiş dosyaların reddi, mevcut taslağın korunması, kayıt paketinin içeriği, yeni vakada temizleme ve alarmsız vakaya görüş girişi sınandı. 390 pikselde yatay taşma veya tarayıcı hatası görülmedi.
- Mevcut `smoke:procurement-evidence` ve `smoke:procurement` akışları da çalıştırıldı. Üretim derlemesi ve lint geçti; üç önceki ortak UI bileşeni uyarısı kaldı.
- **43 ilgili Python regresyon testi geçti:** değerlendirme, gösterim ve açıklama API'si. Bu geliştirmede Python kontrol kodu, mevzuat deposu, sabit senaryo cevapları, model ağırlıkları veya eşikler değiştirilmedi. Önceki 374 testlik kayıt korunur; bu turda ilgili 43 test yeniden çalıştırıldı.

Kayıtlar: `output/tests/expert-packet-contract.json`, `output/tests/procurement-human-review-regression.xml`, `output/playwright/procurement-expert-review/result.json`. Tarayıcı denemesindeki kişi adları ve görüşler açıkça **yapay arayüz test girdileridir**; gerçek uzman etiketi veya araştırma verisi değildir.
