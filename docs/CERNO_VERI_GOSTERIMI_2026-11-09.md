# Hocaya gerçek veri üzerinde gösterim

9 Kasım 2026. Ana sayfadaki **Gerçek veriyle analiz** düğmesi veya sol menüdeki
**Veri seti ve bulgular**, `/veri-analizi` ekranını açar.
Depo kökündeki **Toplanti_Baslat.cmd** ile gösterim adresi
`http://127.0.0.1:8786/veri-analizi` olur. Daha önce açık uygulamayı kaynak
değişiminden sonra kapatıp yeniden başlatın.

**Son doğrulama:** Özgün kaynağın bütün 251.734 kalemi / 1.595.923 olayı
yeniden sınandı; kaynak, kontrol ve sayısal gerekçe farkı sıfır.
Yeni [Windows ZIP](../output/local-build/releases/Cerno-20261109-dataset-final.zip)
temiz klasöre açıldı; kendi ortamında 10 ekran kabul adımı geçti.
Paketin **KULLANIM.md** dosyası gerçek veri gösterimiyle başlar.
[Tam kaynak ve taşınabilir kabul kayıtları](benchmarks/bpi_demo_integrity_v1/README.md).
Ekranın analiz kapsamı yine açıkça 87 kalemlik örneklemdir.

## Beş dakikalık akış

1. **Veri setini göster.** BPI Challenge 2019, gerçek bir işletmenin anonim satın
   alma olaylarıdır. Tam kaynak 251.734 kalem ve 1.595.923 olay içerir.
   Bu ekrandaki analiz, 73 belgeye bağlı **87 kalem / 2.082 olaylık amaçlı
   örnekleme** uygulanır. **Kaynağı aç**, **Veri setini indir** ve alttaki
   **Analize giren kalemler** listesini göster. Her kalemin bütün olayları korunur.
2. **Veri setini analiz et** düğmesine bas. Altı kontrol özgün olay adlarından
   ve zamanlarından yeniden hesaplanır. Bütün akışlar seçiliyken sonuç
   **27 inceleme adayı, 48 işaretsiz ve 12 kapsam dışı kalem** olur.
   Bunlar doğrulanmış hata veya hile etiketleri değildir.
3. **`2000013508_00001` kalemini seç.** Beklenen süreç ile gözlenen olay ayrı
   gösterilir. Fatura kapatma **14 Haziran 2018 13:01 UTC**, ilk mal kabul
   **17 Ağustos 2018 07:43 UTC**: kapatma **63,78 gün önce** kaydedilmiştir.
   Akış, mal kabul gerektiren `3-way match, invoice before GR` türündedir.
   Erken fatura girişine izin verilmesi, erken kapatmayı aynı biçimde desteklemez.
   **Neden inceleme adayı?** metnini ve vurgulu `2000013508_00001:11` / `:12`
   kaynak olaylarını birlikte göster.
4. **Karşı örnekleri göster.** Durum filtresinde **İşaret yok** ve **Kapsam dışı**
   seçeneklerini aç. İşaretsiz kayıt normal olarak doğrulanmış değildir;
   iptal/değişiklik veya eksik başlangıçta otomatik karar verilmez.
   Akış seçimini değiştir: eski sonuç kalkar. Yeniden analiz yalnız seçili
   kalemleri hesaplar.
5. **Analizi kanıtlarıyla indir.** JSON; kaynak kalemleri, bütün olayları,
   kontrol sonuçlarını, hesaplanan olguları, gerekçeleri ve veri/analiz
   kimliklerini birlikte içerir. Yeni çalıştırmada çalışma kimliği yenilenir;
   aynı girdinin sonuç özeti aynı kalır.

**Kullanılabilecek açıklama:** “Kaynak veriyi, işlem sırasını ve kontrolün
hesapladığı farkı birlikte görebiliyoruz. Sistem bu farkı kayıt kimliklerine
bağlayarak neden inceleme gerektiğini açıklıyor. Son karar için asıl belgeler
ve süreç istisnaları ayrıca incelenmeli.”

## Kapsamı doğru anlat

- Örneklem, işaretli kalemleri göstermek için özellikle seçildi. 27/87 oranı
  tam veri setinin anomali oranı veya model başarısı değildir.
- Bu ekranda altı deterministik süreç kontrolü kullanılır. Gerekçe olaylardan
  hesaplanır; LLM üretimi veya öğrenilmiş model kararı diye sunulmaz.
- BPI logunda bağımsız uzman anomali etiketleri yoktur. Precision/recall
  hesaplanmaz. Türk mevzuatı ihlali ve parasal zarar çıkarılmaz.
- Mevcut satın alma ekranındaki **Örnekle dene**, **Süreç ve ML**,
  **Kaynaklı gerekçe taslağı yaz** ve **Açıklama yaz** akışları ayrıca kullanılabilir.
  Bu örnekler sentetiktir. BPI süreç sonucuna Türk mevzuatı hükmü eklenmez.

## Teknik kabul kaydı

- Örneklem SHA-256 doğrulanmış özgün XES dosyasından çıkarıldı. Sonuç etiketleri
  örnekleme alınmadı. Kaynak, lisans, seçme yöntemi ve dönüşümler dosya içinde
  ve `procurement_desktop/datasets/README.md` içindedir.
- 87 kalemin altı kontrol sonucu, mevcut `procurement.analysis.extract` motoruyla
  birebir eşleşti. Zaman eşitliği, akış istisnası, iptal/geri alma, alt küme,
  dosya bozulması ve kullanıcı kaydı oluşturmama ayrıca sınandı.
- İlk 25 Python testi geçti; son paket eklemesiyle sekiz odak test geçti.
  Toplam 26 farklı Python testi bu değişim kapsamında başarılı.
- Arayüz: 64 birim testi, üretim derlemesi ve kod denetimi geçti.
- Ayrı `8788` sunucusunda sekiz tarayıcı kabul adımı geçti: ana sayfadan erişim,
  etiketsiz kaynak indirme, canlı aday/olay eşleşmesi, yeniden çalışma ve rapor,
  işaretsiz/kapsam dışı karşılaştırma, 320/390/768/1440 piksel ile koyu tema,
  akış seçiminin yeni girdi oluşturması, hata sonrası eski sonucu göstermeden
  yeniden çalışma. Harici istek ve tarayıcı hatası yok; kullanıcı dosyası oluşturulmadı.
- Yerel kanıtlar: `output/playwright/dataset-demo/acceptance.json`, kaynak ve
  analiz JSON'ları, masaüstü/mobil ekran görüntüleri.
- Ücretsiz yardımcı incelemelerinden biri kısmi araştırma notu döndürdü,
  ikisi süre aşımıyla tamamlanamadı. Bağımsız inceleme kabulü sayılmadılar;
  yukarıdaki kabul doğrudan çalıştırılan kontrollerden oluşur.

Tekrar çalıştırma:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_dataset_demo.py tests/test_procurement_desktop.py -q
cd web
npm run build
npm run lint
npm test
# Ayrı test sunucusunda BASE, TEST_STORAGE_PATH ve OUTPUT tanımlanmalı:
npm run e2e:dataset
```

Yeni paket örneklemi ve atfını içerir. Önceden yayımlanmış Windows ZIP'leri
değiştirilmedi; tam araştırma veri seti yeni pakete alınmaz.
