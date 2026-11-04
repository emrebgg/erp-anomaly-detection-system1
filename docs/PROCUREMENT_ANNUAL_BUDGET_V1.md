# Yıllık alım sınırı, ödenek ve Kurul görüşü · 1.8.0

**1.9.1 düzeltmesi:** Genel temsil/ağırlama etiketiyle yapılan geniş dışlama kaldırıldı. Yalnız belgeli konaklama, seyahat ve iaşe türleri istisnadır; diğer türler hesaba girer, belirsiz tür/dayanak çekimserlik üretir. [Karşı örnek ve sürüm doğrulaması](PROCUREMENT_REPRESENTATION_SCOPE_2026-11-04.md).

4 Kasım 2026. Genel Excel/JSON akışına 4734 m.62/ı ve ilgili Tebliğ için ayrı bir kontrol eklendi. Çalışan uygulama 1.8.0'a geçirildi; mevcut kullanıcı kaydının bütün saklanan alanları korundu. Hedef aktiftir: gerçek kurum verisinde bağımsız anomali başarısı ve bağımsız hukuk doğruluğu henüz doğrulanmadı.

## Kullanıcı akışı

[Yıllık alım sınırı](http://127.0.0.1:8780/yillik-alim-siniri) ekranında boş/dolu Excel şablonu, Excel/JSON önizlemesi, isteğe bağlı yerel model, inceleme, açık kaydetme, rapor ve yeniden inceleme bulunur. Dosya yükleme model çağırmaz veya kayıt saklamaz. Hatalı yeni dosya önceki girdiyi temizler. Taslak sayfa geçişinde korunur; kayıtlı dosya yeniden incelenirken model tercihi sıfırlanır ve ayrıca başlatmak gerekir. Kaynaklar inceleme yapılmadan da Mevzuat kaynakları ekranında açılır.

Her sonuç bir **tarih kesitidir**. Aynı yıllık durum birden çok tarihte görülebilir; kesit sayısı bağımsız anomali sayısı değildir. Kesin aykırılık kararı üretilmez. Kullanım ve alan açıklamaları [KULLANIM.md](../KULLANIM.md) içindedir.

## Hesaplama ve çekimserlik

- Gerçek bütçe sahibi, yıl ve mal/hizmet/yapım ayrılır. Harcama biriminin hastane olması bağımsız bütçe sahipliğini kanıtlamaz. Bilinen başka bütçe sahibi/tür/yıl gideri aynı grubun karşılaştırmasını değiştirmez.
- Ödenek girdisi fark değil, ilgili tarihte onaylı **toplam** tutardır. Yılbaşından tam gider/ödenek geçmişi, belge referansları, standart rejim ve bütçe sınırı beyanı gerekir. Bağımsız döner sermaye bütçeleri birleştirilmez.
- Yüzde 10 yanında Tebliğ 4/5–6 uygulanır. Ödenek standart karşılığı aşmıyorsa 4/5 görüş şartı aranmaz. Diğer durumlarda eşik yüzde 10 ile standart karşılığın büyüğüdür. Mal/hizmet karşılığı 21/f + konuma uygun 22/d; yapımda yalnız 22/d'dir. Bu sonuç bütün bütçe mevzuatına uygunluk kararı değildir.
- Giderler TRY ve KDV hariç olmalı; gerçek ERP hareket anahtarı tekil olmalıdır. İade, kur, KDV veya mahsup tahmin edilmez. Her giderin kendi tarihindeki standart yöntem limiti kontrol edilir; limit aşan veya belirsiz kayıt yıllık hukuki çıkarımı çekimser bırakır.
- 22/d temsil/ağırlama istisnası 21/f giderlerine otomatik uygulanmaz. Bilinmeyen sınıflama, ters kayıt, eksik geçmiş, özel rejim ve doğrulanmamış tarih/konum çekimserlik üretir.
- Aynı gün mümkün ödenekler sonucu değiştiriyorsa sıra belirsiz kalır. Sonraki ödenek veya Kurul kararı önceki adayı silmez. Kurul görüşü için aynı bütçe sahibi/yıl/tür, gerçek Kurul makamı beyanı, kapsam ve karar referansları, karşılaştırılabilir yıllık izin tavanı gerekir. Görüş tutarı giderden düşülmez. Aynı gün karar önceliği belgeye dayanmalıdır. Belge gerçekliği otomatik doğrulanmaz.

2026 limitleri 1 Şubat'tan itibaren 21/f için 3.406.508 TRY; 22/d için büyükşehirde 1.021.827, diğer idarede 340.391 TRY'dir. Ocak 2026'da önceki dönem kullanılır. Bu modülün standart limit desteği **01.02.2025** başlangıçlıdır; önceki giderler için limit tahmin edilmez.

## Resmî kaynak zinciri

Kaynak paketi 6 belge / 18 seçili parçadır. [Güncel 4734](https://dosyalar.kik.gov.tr/genel/IhaleGovTr/Kanunlar/4734.docx) içindeki seçili 62/ı metni, [4964 m.38](https://cdn.tbmm.gov.tr/KKBSPublicFile/D22/Y1/T1/KanunMetni/64e77265-29e5-4987-af1b-3403c4302a41.html) ile karşılaştırıldı; m.50 ve resmî değişiklik tablosu 15.08.2003 başlangıcını destekler. TBMM HTML belgesinin ilan ettiği Windows-1254 kodlaması kullanıldı.

[Güncel Tebliğ](https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1223) seçili paragrafları [31.12.2020/31351 yayım PDF'si](https://dosyalar.kik.gov.tr/genel/IhaleGovTr/31351.pdf) ile eşleşti. Üç sayfa görsel olarak incelendi; m.7 ile 01.01.2021 yürürlük başlangıcı doğrulandı. [2025](https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1473) ve [2026](https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1541) standart limit belgeleri ayrı dönemlerdir.

4 Kasım'da dört güncel belge yeniden indirildi ve önceki baytlarla aynı bulundu. Yeni paketin seçili hükümleri 04.11.2026'ya kadar desteklenir; ana V6 korpusunun diğer tarihleri genişletilmedi. İlk araştırma denetimindeki 03.11.2026 kaydı ve sonraki byte eşliği yenilemesi ayrı delillerdir. Python TLS alım hataları saklandı; sertifika doğrulaması açık Windows curl ile alım tamamlandı.

Kaynak dizini SHA-256: `61fe82beff68ca866b4ee584b3bc81491715845d7e05c514b8f2b0b266c33079`. Bütün kanunun doğrulandığı iddia edilmez.

## Model ve kayıt bütünlüğü

Model yalnız uygun koşullu adayların izinli dayanak/belge/karşı açıklama kimliklerini seçer. `annual_budget_batches_v1` politikası 12 bulgu / 16 KiB grup, 64 POST / 180 saniye inceleme bütçesi kullanır. Başarısız gruplar kendi özgün kaynaklı gerekçelerine döner; başarılı seçimler korunur. Model sürümü değişirse devam eden gruplar durdurulur. Her kesitin model kökeni, kapsam özeti, rapor ve yedekte korunur.

Yeni politika SHA-256: `46c121eda106f18b447dbfd78ddbe8e3ed96581cbfea9b6d153bf4981e44dd9e`. Önceki dört modülün `procurement_desktop/batching.py` politikası değiştirilmedi: `914231163d05c78b1ddd46e9309af3142157623c067b5d9e0030fc9d530d5b15`.

Yeni motor kimliği alan hesaplama/kaynak/model taşıma dosyalarını da bağlar. 1.7.1 önceden sabit arşive alındı: `application-1.7.1.zip`, SHA-256 `6e1d0c62247c69f187c82fb019d80f90f32072b6f9e597c1f771e1ac63f5382e`. V4/V5/V6 ve 1.7.1 hesaplamaları kendi motorlarında doğrulanır; eski sonuçlar yeniden yazılmaz. Yeni yıllık inceleme yedekleri 1.8.0 veya destekleyen sonraki sürüm gerektirir.

## Doğrulananlar

| Denetim | Sonuç ve sınır |
|---|---|
| Geniş satın alma testleri | **835 geçti**, 675,44 saniye; `tests/test_procurement*.py`. Test sayısı bağımsız anomali veya hukuki vaka sayısı değildir. |
| Yeni kontrolün hedefli testleri | 71 hesaplama, model, aktarım/API/kayıt/rapor testi; geniş kümenin içindedir. Sınır, tarih, kurum, görüş, belirsizlik, bozuk dosya ve yeniden özetlenmiş sahte sonuçlar denetlendi. |
| Önceki 1.7.1 motoru | 6 hedefli test; özgün sonuç, grup bilgisi, sahte değişiklik reddi, rapor ve yedek. Geniş kümenin içindedir. |
| Son ekran | Derleme geçti. Yeni ekranda denetim uyarısı kalmadı; ortak üç UI dosyasındaki mevcut Fast Refresh uyarıları sürer. |
| Gerçek Edge / son paket | Excel, hatalı dosya sonrası temizlik, 7 karşı örnek, taslak, kaynak, kaydetme, rapor, yeniden inceleme, 390 px açık/koyu görünüm geçti; sayfa hatası yok. Koyu tema renkleri geçiş tamamlandıktan sonra ayrıca denetlendi. |
| Gerçek yerel model / son paket | Bir gerçek POST'ta **2/2 uygun tarih kesiti**, `TR-62I-TEBLIG` seçimi; kayıtlı ekran ve rapor kapsamı korudu. Sentetik örnektir; bağımsız hukuk başarısı değildir. |
| Eski kayıtlar | Dört eski motorun **14 test incelemesi**, özgün sonuç/notlar, beklenen geri yükleme olayı ve raporla açıldı. Son UI paketinde dört motor yolu yeniden denetlendi; Python baytları test edilmiş paketle aynıdır. |
| Paket | **4.788 dosya**, tamamı manifestle doğrulandı; 231 uygulama/kaynak/ekran dosyası çalışma alanıyla aynı. Kullanıcı veritabanı veya araştırma veri kümesi yok. |
| Ana kullanıcı kopyası | 8780'de 1.8.0, kaynaklar **30/30**. Bir mevcut kaydın sonuç, not, geçmiş ve sürüm dahil bütün saklanan alanları değişmedi. Kullanıcı deposuna test dosyası eklenmedi. |

Model `qwen3.5:9b-q8_0`, özet `441ec31e4d2aedceb97dd834b036db104d943fbe3dbc1e5c8ac95eeaa9141c77`. İlk API denemesi 22,764 saniyede aynı 2/2 kapsamı tamamladı; geliştirme ve son paket tarayıcı denemeleri ayrıca saklıdır. Önceki ortam/CUDA hatasının kalıcı çözüldüğü iddia edilmez.

İlk eski-kayıt testinde yanlış kimlik kullanımı, paket hazır olmadan başlatılan tarayıcı denemesi, rapor metninin yanlış biçimde karşılaştırılması ve araştırma aracının modül yerine doğrudan dosya yoluyla çalıştırılması başarısız izleriyle korundu; düzeltilen denemeler ayrıca kaydedildi. İlk paket adayının ardından yalnız ekranın gereksiz ek çizimi ve kullanım metni düzeltildi. Son paket yeni klasöre üretildi; test edilmiş Python baytları değişmedi.

Ücretsiz DeepSeek görevleri `f75a99dad01b45aaa1bb34458445dce8` ve `a4e0d2daabc847a5ad23ca729b3e1e7a` dosya okudu, ancak 150/180 saniyede değerlendirme çıktısı vermeden zaman aşımına uğradı. Süreçleri köprü durdurdu. Başarılı bağımsız inceleme sayılmadılar; ücretli modele geçilmedi.

## Dağıtım ve açık gereksinimler

[Son Windows 1.8.0 paketi](../output/releases/2026-11-04/final/satinalma-inceleme-windows-x64-1.8.0.zip), 108.695.885 bayt. ZIP SHA-256: `aaec008f81ce6866aa3cf08d2e6fc34c4c041cf0aff97ed8874d13214a6bfccd`.

Kurulum özeti `c1cb76460fd0352ce2380ecbdfd40cd24969050815a5856716ad30d290244b19`; motor `67c9521cba8478b8b5eb3f9f1b2e50eb2a0bfc24095e42e32571d59e8cd213f5`. Çalışan kopya `output/goal-budget-cap-audit/verified final 1.8.0/satinalma-inceleme-windows-x64-1.8.0`; kullanıcı deposu `C:/Users/EMRE/SatinalmaInceleme`. Önceki paket adayları son dağıtım değildir.

Kanıt dizini `output/goal-budget-cap-audit/evidence-index.json`; yeni dosyalar, kaynak alımları, model sonuçları, başarısız denemeler ve kullanıcı yedeği yerel denetim izidir. Dağıtım ZIP'ine eklenmez.

Kalan işler: gerçek kurum Excel/JSON dosyasıyla alan/tamlık kabulü, geliştiriciden bağımsız anomali etiketleri, bağımsız mevzuat/gerekçe değerlendirmesi ve kurum personeliyle kullanım gözlemi. Diğer ihale/teknik şartname/yaptırım alanları ve bütün bütçe mevzuatı bu kontrolün dışındadır. Geliştirici testleri bu açıkların yerine geçirilmez. [Hedef gereksinimleri](PROCUREMENT_GOAL_REQUIREMENTS_2026-11-03.md).
