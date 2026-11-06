# Komisyon kontrolünde açıkça bildirilen ihale usulleri

6 Kasım 2026. Kullanıcı sürümü **1.15.0**. Açık ihale yanında **belli istekliler arasında ihale** ve **pazarlık usulü** için seçili mal muayene/kabul komisyonu kontrolleri çalışır. Diğer/bilinmeyen yöntem otomatik sınıflandırılmaz. Yöntem seçiminin hukuka uygunluğu bu modülde değerlendirilmez; pazarlık seçimi tek başına 21/f beyanı değildir.

## Dayanak ve davranış

Mal Alımları Denetim Muayene ve Kabul İşlemlerine Dair Yönetmelik m.2, 4734 kapsamında yapılan ihaleler sonucunda teslim edilen malları kapsar. Önceki açık-ihale eşlemesi uygulamanın dar sınırıydı. Yeni iki yöntem aynı kurum, mal alımı, kaynak tarihi ve belge dayanağı kapılarından geçer. Kuruluş için m.6, tek muayenedeki fiilî katılım için m.7(b) kullanılmaya devam eder. [KİK resmî mevzuat dizini](https://www.kik.gov.tr/mevzuat.aspx), [kaynak ve yürürlük zinciri](PROCUREMENT_COMMITTEE_CONTROLS_2026-11-06.md).

Yeni hukuk hükmü eklenmedi. Kaynak külliyatı V7 ve özeti aynı: `a5877c318713fdb1ebff7fd938ea55ff5c0f8bfea551489d37283ebf292f3ea9`. Seçili komisyon metinlerinin son gözlem sınırı **01.11.2026**; bu çalışma tarihi ileri taşımadı. Mevcut tam 4734 metnindeki m.18 adlandırmaları kontrol edildi; ayrı tarih doğrulamalı m.18 normu oluşturulmadı.

Ekranda alım yöntemi açıkça seçilir. Seçim değişince önceki belge alanları korunur; yalnız ilgili kontroller kullanır. Excel ve JSON iki yeni kodu kabul eder; Excel açılır listesi Türkçe adları gösterir. Önceki şablonların bütün hücre değerleri, tıbbi koşul ve komisyon sütunları korunmuştur. Kapsam ekranı desteklenen seçili kontrolleri ve yöntem seçiminin hukuk denetimi dışındaki sınırı belirtir.

## Denetimler

- Nihai tek koşuda **156/156 ilgili Python testi**, ayrıca arayüz derlemesi geçti. Bu bütün depo testleri değildir. İlk koşudaki dört hata test beklentisindeydi: üç işaretsiz sonuçta gösterilmeyen olguyu arama, bir yeniden kaydetmede oluşan yeni kimliği kullanmama. Üretim motoru değiştirilmeden testler düzeltildi; iki koşunun ham kayıtları korunur.
- Üç usulün uygun/eksik/aday durumları; kurum, kapsam, tarih sınırları; iptal, diğer/bilinmeyen yöntemler; eski tıbbi alanların yeni yöntemde doğrudan temin kontrolünü tetiklememesi sınandı.
- Paket ortamında **18 karma inceleme ve 18 rapor** açıldı. Yedekten geri dönüşte sonuç, not ve durumlar aynıdır. Temiz ZIP kopyası ayrıca üç seçili inceleme/raporla ve üç tarayıcı mevzuat sekmesiyle sınandı. Bu alt kümeler ayrı ek inceleme sayıları değildir.
- Ekranda iki yeni yöntem seçildi. Diğer/bilinmeyen yöntemler kanıt eksikliği verdi. Tıbbi yöntemi değiştirip geri dönmek alanları korudu; pazarlığa geçince 22/f kontrolü çalışmadı. Kaynak arayüzünün 390 piksel görünümünde taşma görülmedi.
- Önceki **1.14.0**, yayımlanmış doğrulanmış paketindeki 191 dosyayla sabitlendi: arşiv özeti `9d7040f09e3e4bfa17050059182d943047015013f25d1a3d8ba3aac7fb2b98db`. Eski motor `d38d2ffd24ad53cda9d3b0d90378dfd2c54b66e8ad1ab32dd4936c532471e675` ve V7 kimliğiyle doğrulanır.

## Gerçek yerel model ve sınırlar

Gemma 4 12B Q4 ile son iki tutarlı sentetik yöntemde **dört gerçek taslak** üretildi; istek, ham yanıt, kaynak kimliği ve süreler saklandı. Son süreler sırasıyla 22,283 / 3,687 saniye ve 4,683 / 3,757 saniyedir. Her iki inceleme ayrı depoya kaydedilip geri yüklendi. Atıf/biçim kabulü bağımsız hukuki veya anlamsal doğruluk değildir.

Önceki iki yöntem denemesi ve ekran üretimiyle bu çalışma evresinde toplam **dokuz** gerçek çağrı vardır. Dokuzu da atıf/biçim denetiminde kabul aldı; bu hukuki doğruluk puanı değildir. Çağrı kayıtları korunur. Geliştirme girdilerinin yöntem alanı değişirken eski “açık ihale” yazılı sentetik referans etiketi korunmuştu. Bu etiket belge içeriği doğrulaması sayılmaz ve modele gönderilmez. Araç son denemelerde etiketini bildirilen yönteme göre kuracak şekilde düzeltildi; ilk girdiler ve çağrılar değiştirilmeden korunur. Paket kayıt koruma testi bu ilk girdilerin de aynen korunmasını sınar.

Ücretsiz DeepSeek işçisi dört dosyalık aktarım incelemesini tamamladı. Son kod incelemesi süre aşımına uğradı; başarılı bağımsız inceleme sayılmadı. Alanları silme önerisi kabul edilmedi; koruma davranışı ana ajan ve tarayıcıyla doğrulandı. Bu işçiler bağımsız hukuk uzmanı değildir.

Gerçek kurum verisinde anomali doğruluğu ve bağımsız hukuk yeterliliği ölçülmedi. Hizmet/yapım komisyonları, ihale usulünün seçilme şartları ve belgedeki gerçek kişi/yetki/katılım doğrulaması kapsam dışında kalır. Proje hedefi aktiftir; seçili uygulama kontrolleri bütün satın alma mevzuatının doğrulanması sayılmaz.

## Dağıtım ve kanıt

Motor: `b360390fb4bcec7c421df5c5c7f4be942f198b3c0d80528a63498b0b567cd44e`. Paket yapı kimliği: `ab7bb0a66d23c7ca8ebe9d55f6a38c25224e6f07de395faba69768fe5ceb5150`. Kaynak kod commit'i: `d443594256df6692f0ea6b23da4788ca71e8e531`.

[Windows 1.15.0 ZIP](../output/releases/2026-11-06/methods/satinalma-inceleme-windows-x64-1.15.0.zip): 4.836 dosya, 330.099.624 bayt; SHA-256 `7eb60d3346a7dc751e09288bbb07556e58b29ac843c72235d4705b9ef958a8d9`. Bütün üyeler yeni klasöre çıkarılarak doğrulandı; kullanıcı veritabanı pakete alınmadı. Kullanıcının mevcut inceleme, not, olay geçmişi ve yedek içeriği sürüm geçişinde değişmedi; kullanıcı deposuna sentetik inceleme yazılmadı.

[Dondurulmuş kanıt dizini](benchmarks/committee_methods_v1/README.md), [etkin uygulama](http://127.0.0.1:8780).
