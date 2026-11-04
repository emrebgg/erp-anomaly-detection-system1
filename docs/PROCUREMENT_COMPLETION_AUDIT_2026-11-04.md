# Satın alma hedefi · tamamlanma denetimi

4 Kasım 2026. Çalışan 1.9.0 uygulaması ve önceki kanıt dosyaları yeniden incelendi. Teknik kanıtlar tutarlı; başlığın gerçek kullanımda anomali tespiti ve doğru mevzuat gerekçelendirmesi iddiası bütünüyle kanıtlanmış değildir. Hedef tamamlandı olarak işaretlenemez.

Bu denetim yeni özellik, model sonucu, yapay uzman görüşü veya yeni başarı yüzdesi üretmedi. Genel Excel/JSON tercihi korunur; belirli ERP/HBYS canlı bağlantısı yeni bir zorunluluk olarak eklenmedi.

## Gereksinim ve mevcut kanıt

| Gereksinim | Denetim sonucu | Kanıtın sınırı |
|---|---|---|
| Satın alma kayıtlarını genel Excel/JSON ile alma | Denenen akışlarda doğrulandı | Gerçek kuruma ait dışa aktarımın alan eşleştirmesi ve tamlığı kabul edilmedi. |
| Anomali işaretlerini tespit etme | Kısmen kanıtlandı | Seçili kontroller, karşı örnekler ve dondurulmuş araştırma deneyleri var. Gerçek kurumda yanlış alarm ve kaçırma oranı bilinmiyor. Yerel ürün tanımlı kayıt kontrollerini kullanıyor; öğrenilmiş modeller araştırma uygulamasında ayrı. |
| LLM ile ilgili hüküm ve koşullu gerekçe | Teknik zincir doğrulandı; anlam/hukuk yeterliliği açık | Gerçek modelin izinli dayanak/belge seçimi, kayda ve rapora aktarımı mevcut. Seçimin yapısal kabulü, gerekçenin bağımsız hukuki doğruluğu değildir. Banka görevi yalnız belge önceliği. |
| Kaynak/tarih/kapsam ve kayıt izlenebilirliği | Seçili hükümler için doğrulandı | 30/30 dosya kontrolü bütün mevzuatın veya somut kurum statüsünün doğrulandığı anlamına gelmez. |
| Kaydetme, not, rapor, yedek ve kullanıcı akışı | Denenen yerel kullanımda doğrulandı | Tek bilgisayar ve denenen akışlar; bağımsız kurum personeliyle görev gözlemi yapılmadı. |
| Gerçek kullanım ve bağımsız gerekçe doğrulaması | Gerekli dış kanıt eksik | Kullanıcı gerçek veri ve uzman erişiminin olmadığını doğruladı. Bağımsız etiket/görüş veya yeterli gerçek işlem nüfusu yok. |

Bir toplam kapsam yüzdesi veya yüzde yüz başarı üretilmedi. Uygulamanın otomatik denetlemediği alanlar mevcut kapsam uç noktasından alındı; ihtiyaç/yaklaşık maliyet, teknik şartname, teklif değerlendirmesi ve desteklenmeyen yaptırımlar açık sınırlar olarak kalır.

## Yeniden denetlenen somut çıktılar

- 1.9.0 kanıt dizinindeki **90 dosyanın** boyutu ve SHA-256 özeti eşleşti. ZIP'in güncel özeti, temiz klasöre yapılan **4.791 dosyalık** doğrulama kaydıyla eşleşti.
- Yeni paket protokolündeki **106 kontrol**, eski uzman paketinin **61 kontrolü**, ilgili **61 Python testi**, son Edge akışı ve yeni gerçek modelin **2/2 tarih kesiti** sonucu kendi dosyalarından kontrol edildi. Bunlar bağımsız anomali/hukuk başarısı sayılmadı.
- 1.8.0'daki **835 test** önceki sonuçtur. 1.9.0'da hesaplama Python dosyaları ve kaynaklar değişmediği için sürüm sürekliliği kanıtı olarak ele alındı; yeni bir 835 test koşusu yapılmış gibi yazılmadı.
- Ana uygulama **1.9.0**, aynı son kurulum özeti ve kaynaklar **30/30** durumunda. Mevcut bir kaydın sonuç, not, geçmiş ve revision=1 dahil bütün saklanan alanları önceki durumla eşleşti.
- 8780 ve 11434 açık; 8792 ve 8793 test hizmetleri kapalı. Bu denetim kullanıcı verisine yazmadı veya yeni model çağrısı yapmadı.

Makine tarafından yeniden çalıştırılabilir kontrol: `python -m research_tools.audit_procurement_completion`. Çıktı `output/goal-completion-audit/completion-audit.json`. Bu araç kayıt ve kanıt bütünlüğünü inceler; kendi başına hukuki doğruluk ölçmez.

## Kamuya açık kayıtların kullanılabilirliği

[Sayıştay 8. Daire, 27.04.2021, 213 sayılı karar](https://www.sayistay.gov.tr/KararlarDaire/Detay/33512/) doğrudan temin malzemeleri ve yerinde inceleme bulguları içerir. Ürün miktarları ve bazı birim fiyatlar görünür; ödeme/fatura tarih ve kimlikleri ile tutarlar gizlenmiştir. Yerinde kullanılan veya kalan miktar ERP teslim/kabul miktarıyla aynı alan değildir. Bu metinden eksiksiz fatura–banka–kabul tabloları türetilmedi; eksik alanlar doldurulmadı.

Kırıkkale, Çukurova ve MTA resmî rapor bağlantıları arama adayları olarak incelendi. Doğrudan PDF erişimi web aracında ve yerel indirme denemelerinde başarısız oldu; Edge de bağlantı sıfırlaması döndürdü. Arama özeti, tam belge incelemesi yerine geçirilmedi. Sertifika doğrulaması kapatılmadı. Bu üç adayın tam içeriği veya veri yeterliliği hakkında kesin sonuç yazılmadı.

Hastane sözcüğüyle eşleşen SGK gelir tahakkuku ve personel ek ödemesi bulguları, satın alma anomali etiketi yapılmadı. Arama sınırlıdır; dünyada uygun açık veri bulunmadığı iddia edilmez. Bu incelemede **eksiksiz gerçek ERP test vakası oluşturulmadı**, hukuki başarı oranı hesaplanmadı. Aday ve erişim kayıtları `output/goal-completion-audit/external-candidate-admissibility.json` içindedir.

## Engel denetimi ve devam koşulu

Aynı dış kanıt eksikliği 1.8.0 turunda, 1.9.0 turunda ve bu tamamlanma denetiminde sürmüştür. 1.9.0 turunda kullanıcı bunu açıkça tekrar doğrulamıştır: “Henüz gerçek veri veya uzman yok.” Önceki iki tur teknik ilerleme sağladı; bu ilerleme eksik gerçek kullanım/gerekçe kanıtını üretmedi.

Mevcut durumda yeni özellik eklemek, aynı sentetik vakaları tekrar çalıştırmak veya başka bir LLM'den onay istemek bu tamamlanma açığını kapatmaz. Erişilebilen kanıtlarla hedefin son koşulunu doğrulamak için bir sonraki anlamlı adım, bağımsız değerlendirmeye uygun gerçek kayıtlar/sonuç dayanakları ve gerekçe değerlendirmesi sağlamaktır. Bu dış koşul değişmeden tam başarı ilan edilemez. Hedef durumu için öneri **blocked — dış doğrulama kanıtı eksik**; tamamlandı değildir.

Yeni veri veya bağımsız değerlendirme olanağı sağlanırsa, önce kapsam ve tamlık denetlenir; alarm veren ve vermeyen kayıtlar birlikte değerlendirilir; insanın işlem ve hukuk görüşü ayrı tutulur; ilk bağımsız görüşler otomatik sonuca göre değiştirilmez. Yalnız yeni bir teknik açık bulunması da o açık için yeniden çalışma gerekçesidir. Kullanıcı erişim durumunu tekrar tekrar sormak veya başka bir proje kapsamıyla başarı ilan etmek gerekmez.

Buradaki üç turluk engel geçmişi bu denetime aittir; aracı tekrar çalıştırmak yeni hedef turu sayılmaz. Kullanıcı engellenmiş hedefi yeniden başlatırsa engel sayımı yeniden yapılır. Bu rapor veya araç kendi başına hedef durumunu değiştirme yetkisi vermez.

[Çalışan uygulama](http://127.0.0.1:8780) · [1.9.0 kapsam ve kanıt raporu](PROCUREMENT_LOCAL_REVIEW_V1.md) · [Gereksinim matrisi](PROCUREMENT_GOAL_REQUIREMENTS_2026-11-03.md).
