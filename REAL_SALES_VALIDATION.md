# Gerçek satış ERP verisi — 12 Ekim 2026

SALT, SAP müşterisinin anonimleştirilmiş gerçek satış ERP tablolarıdır; olay günlüğü veya doğrulanmış hile veri seti değildir. [SAP SALT yayını](https://github.com/SAP-samples/salt) RelBench entegrasyonunu duyurur. Bu prototip, resmi RelBench yükleyicisinin SHA-256 ile sabitlediği halka açık işlenmiş arşivi kullanır; Hugging Face erişim kapısını veya iletişim paylaşımını otomatik onaylamaz.

## Doğrulanmış kaynak ve alanlar

| Tablo | Satır |
|---|---:|
| Satış siparişi başlıkları | 500.908 |
| Satış siparişi kalemleri | 2.319.540 |
| Müşteri/iş ortakları | 139.607 |
| Adresler | 1.788.887 |
| Dört farklı tablonun toplamı | 4.748.942 |

Son satır satış işlemi/olay sayısı değildir. Kaynak ZIP 35.303.376 byte, SHA-256 `fca91ab7d9e37646dcf1cb0007cc4229e9b23ef3c85f3c9e578d0f3fcb167001`. Anahtarlar benzersiz; altı FK ilişkisinde 0 kopuk satır gözlendi. Bu, işlenmiş yayımlanan görüntünün bütünlüğüdür; şirketin orijinal veri kalitesinin garantisi değildir.

[SAP makalesi](https://openreview.net/pdf?id=UZbELpkWIr) 2.319.944 kalem ve 139.611 iş ortağı bildirir. Kullanılan RelBench sürümü 404 kalem ve 4 müşteri daha az içerir. Yükleyicide başlık üyeliği ve müşteri temizliği filtreleri vardır; erişim kısıtlı orijinal SAP tabloları alınmadığından her silinen satırın nedeni bağımsız doğrulanmadı.

Kalem `CREATIONTIMESTAMP` alanı başlık tarihinden birleştirilerek üretilir; bağımsız işlem zamanı değildir. [Yayınlanmış RelBench yükleyicisi](https://github.com/stanford-star/relbench/blob/6cee3c8de0757f096b21d10bd277ec484994e5cc/relbench/datasets/salt.py) bu dönüşümü içerir. 500.908 siparişin tamamında kalem süresi ve başlık-kalem farkı 0'dır. V2 modelinde bu iki değişken kullanılmaz. Fatura miktarı/tutarı, vergi, iskonto, onay, tahsilat veya ödeme olayları yoktur. SAYISAL kod 0, belge sözlüğü olmadan eksik veri sayılmaz.

Veri kartı CC BY-NC-SA 4.0; SAP örnek deposunun SPDX/lisans metninde CC BY-NC 4.0 bulunur. Proje daha kısıtlı veri kartı koşullarını esas alarak akademik/ticari olmayan kapsamda çalışır. Kaynak lisans/readme kopyaları manifestte hash ile kaydedilir; veri ve şirket kayıtları GitHub'a yüklenmez.

## Sabit model ve ölçülen iş yükü

Aktif sürüm `salt_sales_profiles_v2`; muhasebe sınıflandırıcısı taşınmadı. Altı sayısal sipariş yapısı özelliği, TRAIN'den öğrenilmiş grup uzaklığı ve alan birlikteliği skoru kullanılır. Kimlikler sayısal büyüklük olarak kodlanmaz. İzolasyon modeli en fazla 100.000 eğitim siparişinde fit edilir; profiller eğitim grubunun tamamından öğrenilir. Puanlama bütün siparişlerde 25.000'lik bloklarla yapılır.

| Oluşturulma yılı grubu | Sipariş | IF adayı | Benzer grup | İlişki | Birleşim |
|---|---:|---:|---:|---:|---:|
| 2018 TRAIN | 162.157 | 1.021 | 809 | 460 | 1.907 |
| 2019 doğrulama | 163.309 | 814 | 789 | 706 | 1.913 |
| 2020 değerlendirme | 175.442 | 1.493 | 969 | 4.478 | 5.735 |
| Tam yayımlanmış sipariş görüntüsü | 500.908 | — | — | — | **9.555** |

Bir sipariş birden fazla kanala girer; kanal sayıları toplanmaz. Her dedektörün eşiği 2019 grubundaki en fazla %0,5 bütçeden seçildi; eşit skorlar bütçeyi şişirmemesi için eşik karşılaştırması `>` kullanır. 2020 grubunun birleşik aday oranı yaklaşık %3,27; doğrulamada %1,17. Bu fark iş yükü/dağılım değişimidir, recall artışı değildir.

Gruplar başlık oluşturulma yılına dayanır. Yayımlanan tablolar tamamlanmış sipariş görüntüsüdür; gerçek tarihsel ana veri/sonradan değiştirilmiş alan sürümleri yoktur. Bu deney işlem anı veya gelecekteki olayları önceden tahmin başarısını kanıtlamaz. V1 iş yükü görüldü; v2 yeni kör test olarak sunulmaz. V2 değişikliği kaynak semantiğine dayanır, etiket veya değerlendirme başarısına göre seçilmedi.

İlk v1'in model, rapor ve kaynak kod özetleri `outputs/salt_audit/v1/` içinde korunur. İki ölü süre özelliği çıkarılarak v2, sabit araştırma düzeniyle yeni klasöre üretildi. Aktif modelin bayt SHA'sı puanlama öncesi/sonrası aynıdır. Kaynak, kod, model, doğrulama skorları, eşikler ve sonuçların birbirine bağlanması servis açılışında doğrulanır; sonradan değişiklik kanıt sunmayı durdurur.

Özellik müdahalesi, 1.000 değerlendirme siparişinde model duyarlılığını ayrıca sınadı: başlangıçta 35 aday; yalnız kalem sayısı özelliği yükseltilince 735, görülmemiş kategori kodları eklenince 1.000 aday. Bunlar tamamlanmış ticari belge değişiklikleri veya gerçek hile etiketleri değildir. Precision/recall olarak raporlanmaz; eşik seçimine girmez.

## Uzman incelemesi ve ölçek

180 sipariş, oluşturulma yılı × aday/aday olmayan altı tabakadan 30'ar kayıtla seçildi. Araştırmacı CSV'sinde seçim olasılığı, ağırlık ve adaylık vardır; karar alanları boş. Ayrı kör paket yalnız kaynak başlık/kalem/müşteri/adres içerir; skor, kuyruk durumu ve örnekleme tabakası çıkarılır. Uygulama rol yalıtımı sağlamaz; araştırmacı CSV'si uzmanlara kör kanıt paketi yerine verilmemelidir.

Kuyruk SQLite indeksleriyle sayfalanır; ekran/JSON en fazla 200 kalemle birlikte gerçek toplamı bildirir. Önbellekteki doğrulanmış kaynakla eğitim, tam puanlama ve çıktı üretimi bu bilgisayarda **24,93 saniye** sürdü. Bu indirme dahil süre veya üretim yük testi değildir; bellek üst sınırı/çok kullanıcı SLA'sı ölçülmedi.

Gerçek precision/recall bilinmiyor. Uzmanlar aday ve aday olmayan siparişleri bağımsız incelemeli; kanıt yetersizliğini işaretlemeli, anlaşmazlıkları uzlaştırmalı ve tasarım ağırlıklarıyla nüfus tahmini yapılmalıdır. Adaylara `fraud_confirmed=false`/`legal_violation_confirmed=false` verilmesi aklanma kararı değil, doğrulama yapılmadığı anlamına gelir.

## Çalıştırma

```powershell
.\.venv\Scripts\python.exe salt_real.py
.\run_web.ps1 -Rebuild
# http://127.0.0.1:8000/gercek-satis
```

Kaynak manifesti `outputs/salt_audit/source_manifest.json`, aktif koşu `outputs/salt_audit/v2/`. Gerçek satış sayfası muhasebe modelini hazırlamadan açılabilir. Yeniden giriş mevcut artefaktları doğrular; tekrar fit etmez. Yeni eğitim yeni sürüm ve kaynak kod kaydı gerektirir.
