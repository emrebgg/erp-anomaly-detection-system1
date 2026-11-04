# 22/d temsil/ağırlama istisnasının daraltılması · 1.9.1

4 Kasım 2026. Kullanıcı hedefi yeniden sürdürdü. ERP/HBYS ürünü belirlenmedi; genel Excel/JSON kullanılıyor. Gerçek kurum kaydı ve bağımsız satın alma/mevzuat uzmanı henüz yok. Bu çalışma teknik bir kusuru giderir; bağımsız anomali başarısı veya hukuk doğruluğu ölçümü değildir.

Önceki yıllık bütçe hesabı, `purpose=representation` bulunan bütün 22/d giderlerini toplamdan çıkarıyordu. Oysa [KİK'in 62/ı Tebliği, m.4/2](https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1223) yalnız temsil ve ağırlama faaliyetleri kapsamında yapılacak **konaklama, seyahat ve iaşeye ilişkin** alımları dışarıda bırakıyor. Genel etiket bu koşulu kanıtlamaz. 4 Kasım'da resmî adresten sertifika doğrulamasıyla indirilen dosya, sabitlenen nüshayla aynı: `16ead87a07970adb18feab28f0e650bd9f9d4a326658d802ba577e3060a1ca21`. Mevzuat havuzu veya doğrulama tarihi genişletilmedi.

Sorunu gösteren geliştirici üretimi karşı örnek: 100 milyon TL mal alımı ödeneğine karşı 20 ayrı tarihte 600 bin TL 22/d gideri, toplam 12 milyon TL; yalnız genel temsil etiketi var. Önceki sonuç “işaret yok” idi. Yeni sonuç gider türü ve istisna dayanağı eksikliğinde “yetersiz kanıt”. Bu kayıtlar `other` olarak açıkça sınıflandığında, standart limitler ve kalan koşullar sağlanırsa “inceleme adayı” oluşuyor. Bu veri gerçek kurum kaydı veya uzman etiketi değildir.

`Harcamalar` sayfası ve JSON iki alan taşır:

| Alan | Değer / kullanım |
| --- | --- |
| `representation_kind` / Temsil gideri türü | `accommodation` (Konaklama), `travel` (Seyahat), `subsistence` (İaşe), `other` (Diğer), `unknown` (Bilinmiyor) |
| `representation_reference` / Temsil istisnası dayanağı | Gider türü ile temsil/ağırlama kapsamını destekleyen asıl belge referansı |

İlk üç tür, dolu kapsam dayanağıyla ve açık `representation` amacıyla yalnız 22/d yıllık toplamından çıkarılır. `other` olağan parasal hesaba girer. Eksik tür/dayanak çekimserlik üretir. Bu alanlar 21/f için istisna sağlamaz; bilinmeyen amacı kendiliğinden tamamlamaz. Belge referansının yazılmış olması belgenin gerçekliğinin sistem tarafından doğrulandığı anlamına gelmez.

Durumu veya alım türü bilinmeyen, ters kayıt niteliğindeki ya da belge/tekil ERP anahtarı eksik satır istisna yoluyla güvenilir kabul edilmez. Başka bütçe/yıl/alım türü aynı kapsamın olgularını değiştirmez. Sonraki belirsiz kayıt önceki tarih kesitindeki adayı silmez. İstisna sınıflamasının sayıları sonuç olgularında, raporda ve insan değerlendirme dosyasında korunur.

Önceki Excel/JSON dosyaları yeni sütunlar olmadan okunur; tür `unknown`, dayanak boş olur. Bu nedenle genel temsil etiketiyle yeniden çalıştırılan eski girdi artık çekimser kalabilir. Kaydedilmiş eski sonuçlar sessizce yeniden hesaplanmaz. 1.8.0/1.9.0 motoru, manifesti doğrulanmış son 1.9.0 paketinden ayrı arşive alındı. Arşiv SHA-256: `5642fd90ffa717105c64e9b2e4775330893c88a58608353f2ab96fa2f6880fe1`. Eski sonuç kendi motoruyla açılır; kullanıcı açıkça yeniden inceleme başlattığında güncel kurallar uygulanır.

Doğrulama kayıtları [kanıt klasöründe](../output/goal-representation-scope/) tutulur. Sürüm teslimi ve tamamlanan kontroller aynı klasörün `acceptance.json` dosyasında kaydedilir. Önceki tamamlama denetimi 1.9.0'a aittir; 1.9.1 için yapılmış bir doğrulama gibi kullanılamaz.

Ücretsiz DeepSeek dış çalışanı sınırlı inceleme görevinde 300 saniyede sonuç veremedi; tamamlanmış dış inceleme olarak sayılmadı. Doğrulama, çalıştırılan karşı örnekler ve uygulamanın kendi testleriyle yapılıyor. Gerçek kurum verisiyle bağımsız başarı ölçümü ile uzman değerlendirmesi açık kalıyor.

Paket içindeki tarayıcı kontrolü: sekiz karşı örnek, eski sonucu değiştirmeden açma, açık yeniden inceleme, kayıt/rapor, tam insan değerlendirme paketi ve mobil taşma kontrolü geçti. Önceki beş motordan 17 özgün test kaydı (iki gerçek model bütçe sonucu dahil) yeni pakette doğrulandı; model kökeni korundu. 106 güncel ve 61 önceki değerlendirme paketi kontrolü geçti. Yeni düzeltmeye yönelik 36 Python testi geçti. Bunlar geliştirici kontrolleridir.

Bu çalışmada iki gerçek yerel model isteği yapıldı. İlk geliştirme denemesi `ReadTimeout` ile kaynaklı yedeğe geçti. Son Windows paketiyle aynı girdideki ikinci istekte, önceden işlenmiş istem kısmından yararlanan model bir uygun tarih kesitinde bir dayanak seçti; girdi 2.413, çıktı 23 belirteç. Bu 1/1 kapsam göstergesidir, doğruluk oranı değildir. Soğuk başlangıcın her kaynak yükünde süre içinde tamamlandığı veya model hizmetinin kesintisiz güvenilirliği kanıtlanmış sayılmaz. Hesaplanan sonuç, yedek kökeni ve eksik bilgiler süre aşımında korunur.

Tam kontrol `tests -k procurement` seçimiyle **881 geçti, 1.743 seçilmedi** (1.106,82 saniye); yeni 36 test bu toplamın içindedir. Windows ZIP dosyasının 4.792 manifest girdisi doğrulandı; boyut 126.200.069 bayt, SHA-256 `35f1752d0c477c982eb075a4a7c12a426a65ade5879110f481392a82e48b9ed1`. Yeni motor `29125275750ee9010a97aa11accf4b9562c4d6930512fbcdf8badf124b91bdd8`; son paketin build kimliği `908208d36008e010b04f349efa4d659d73905f0c4d39fbdfe9ff8aa252f76075`. 79 üretim Python dosyası önceki paketle karşılaştırıldı: yalnız üç yıllık bütçe dosyası, sürüm ve tarihsel doğrulama yönlendiricisi değişti. Model taşıma/süre politikalarının baytları aynı kaldı.

Doğrulanmış paket `http://127.0.0.1:8780` üzerinde 1.9.1 olarak çalışıyor. Kaynaklar 30/30 hazır. Geçiş öncesi yedek alındı; kullanıcının bir kaydının bütün API alanları, notları, olay geçmişi, revizyonu ve snapshot özeti geçişten sonra birebir aynı. Test kayıtları kullanıcı deposuna eklenmedi; iki geçici test sunucusu kapatıldı. ZIP [buradan](../output/releases/2026-11-04/final/satinalma-inceleme-windows-x64-1.9.1.zip) açılabilir.

Hedef tamamlanmış sayılmadı. Gerçek kurum verisi ve bağımsız değerlendirme olmadan genellenebilir anomali başarısı, kanun/olay eşlemesinin bağımsız doğruluğu ve modelin her kaynak yükündeki süre güvenilirliği kanıtlanamaz. Önceki bloke değerlendirmesi kullanıcı hedefi yeniden sürdürdüğünde sıfırlandı; bu turda yeni teknik ilerleme sağlandı.
