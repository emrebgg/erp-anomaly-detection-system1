# Mevzuat tarih zinciri için alternatif erişim sınaması

7 Kasım 2026. Bu çalışma tarih kapsamını genişletmedi. Başlangıç korpusu v7, SHA-256 `a5877c318713fdb1ebff7fd938ea55ff5c0f8bfea551489d37283ebf292f3ea9`. En erken 1 Kasım sınırından sonraki 2–7 Kasım ana ve varsa mükerrer yayınların bütünlüğü henüz doğrulanmış değildir. Özellikle 3–6 Kasım ana dizinlerine erişim boşluğu sürer.

Gazete'nin farklı resmî host/yol biçimleri, gerçek tarayıcı ve TLS 1.2/HTTP 1.1 kullanan yerel istemciyle sınandı. Bağlantılar sıfırlandı. TLS doğrulaması kapatılmadı. Yerel kayıttaki `000` HTTP kodu veya tek başına sıfır SSL hata alanı başarılı gözlem değildir; süreç 35 koduyla hata vermiştir. Önceden alınmış tek günlük ana dizin bütün ara yayınların kanıtı sayılmaz.

Adalet Bakanlığı'nın resmî arayüzü ve yayımlanmış istemcisi üzerinden alternatif katalog incelendi. İlk yüz kayıt isteği HTTP 200 döndürse de uygulama metadata'sı ERROR idi; sunucu en fazla yirmi kayıt istediğini bildirdi. Düzeltilen yerel istek bağlantı hatası verdi. Bunlar boş veya başarılı mevzuat sonucu olarak sayılmadı.

Sonraki gerçek arayüz sorgusu, 33420 sayısı için HTTP 200 / SUCCESS ve sıfır kayıt döndürdü. Ancak [4 Kasım'ın resmî yayını](https://www.resmigazete.gov.tr/eskiler/2026/11/20261104-1.htm) bir üniversite yönetmeliği içeriyor. Bu bir olumlu varlık kontrolüdür; satın alma için yeni hukuki dayanak değildir. Kontrol yayını web aracının metin görünümünde gözlendi; ham HTTP baytları elimizdeymiş gibi gösterilmez. Sorgudaki boşluk, mevzuat değişikliği veya yayın bulunmadığını ispatlamaz. Nedenin katalog kapsamı, güncelleme veya sorgu eşlemesi olması arasında kesin karar verilmez.

5018'in doğrudan madde ağacı da resmî hizmetten alındı: 106 düğüm döndü. Seçili 33 ve 71 düğümlerinde `guncellemeTarihi` var; sürüm geçmişi veya açık hukuki yürürlük aralığı yok. Dönen tek güncelleme damgası, hükmün yürürlük tarihi veya sonradan değişmediğinin kanıtı olarak yorumlanmadı. Bu, hizmetin başka hiçbir yerde tarihçe sunmadığı iddiası değildir; elde edilen yanıtın sınırıdır.

Sunucunun bir dakika bekleme uyarısı gözetildi. Gereksiz açılış isteklerini azaltmak için tür seçenekleri daha önce alınmış gerçek yanıttan beslendi; ilgisiz içtihat seçenekleri taklit edildi. **Mevzuat araması ve madde ağacı yanıtları taklit edilmedi**; gerçek HTTPS yanıtları, istekleri, sertifika bilgileri ve özetleri saklandı. Bu hazırlık meta verisi mevzuat güncelliği kanıtı sayılmaz. Büyük istemci JavaScript paketi burada yeniden dağıtılmaz.

Sonuç: `source_history_complete`, `temporal_extension_authorized`, `runtime_corpus_modified` ve `legal_validation` false kaldı. Yeni korpus hazırlanmadı ve mevcut hüküm tarihleri genişletilmedi. Veri/uzman görüşü uydurulmadı. Bu kayıt erişim/kanıt yeterliliğini inceler; model veya hukuk doğruluğu ölçmez.

Çevrimdışı denetim: `.venv/Scripts/python.exe -m research_tools.verify_source_continuity_probe docs/benchmarks/procurement_source_continuity_probe_v1`. Bütünlükleri, gerçek boş sorguyu, olumlu kontrolü ve dönen ağaç alanlarını denetler; yeniden ağ/model çağrısı yapmaz ve yetersiz kanıtı tarih onayına dönüştürmez.
