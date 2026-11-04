# Yıllık ödenek kontrolü · devam eden uygulama

**4 Kasım 2026 son durum:** Bu dosya ara çalışma notudur; aşağıdaki yapılacaklar listesi bu entegrasyonun başlangıç kaydı olarak korunmuştur. Ekran, dosya aktarımı, model, kayıt/rapor, eski motorlar ve son paket denetlendi; 835 test geçti ve kullanıcı kopyası 1.8.0'a geçirildi. Güncel kapsam, sonuçlar ve kalan bağımsız doğrulama gereksinimleri [son rapordadır](PROCUREMENT_ANNUAL_BUDGET_V1.md).

4 Kasım 2026. Hedef aktiftir. Bu özellik henüz kullanıcı paketinde yayımlanmadı; kullanıcı kopyası 1.7.1, çalışma alanı 1.8.0 hazırlığıdır. Ana kullanıcı kopyası 8780'de yeniden açıldı; mevcut depo korunur. Tamamlanmış sayılacak iş yalnız kaynak araştırması değildir: arayüz, dosya aktarımı, model seçimi, kayıt/rapor, eski sürüm koruması, son paket ve kullanıcı deposu doğrulanmalıdır.

## Hazır olanlar

- `procurement_budget`: 6 sabit resmî belge / 18 seçili parça, kaynak doğrulayıcı, tarihli standart 21/f ve 22/d limitleri, veri modelleri, tarih kesitli hesaplama, gruplu model seçimi, Excel/JSON aktarımı ve şablonları, API ve rapor parçaları.
- Kaynak zinciri: 4734 m.62/ı = 4964 m.38; 4964 m.50 + 4734 resmî değişiklik tablosuyla 15.08.2003. Tebliğ resmî 31.12.2020/31351 PDF'si ve KİK güncel DOCX seçili parçaları eşleşir; yürürlük 01.01.2021. Üç PDF sayfası görsel olarak incelendi. 4 Kasım'da 4734, Tebliğ ve 2025/2026 limit dosyaları yeniden alınıp önceki baytlarla aynı bulundu. Global V6 külliyatının tarihleri genişletilmedi.
- Kaynak dizini özeti: `61fe82beff68ca866b4ee584b3bc81491715845d7e05c514b8f2b0b266c33079`.
- `output/goal-budget-cap-audit/initial-core-tests.log`: 38 karşı örnek geçti. `runtime-core-tests.log`: toplam 50 test geçti. Kümeler örtüşür. Sonraki API/rapor dosyaları eklendi; yeni kapsam için testler devam etmelidir.
- Doldurulmuş Excel → önizleme → inceleme → açık kaydetme → rapor, geçici TestClient deposunda bir kez başarıyla çalıştı. Kullanıcı deposuna test kaydı eklenmedi.
- `procurement_desktop`: API, SaveCase bütçe kimliği, yeni sonuç alanı doğrulaması, rapor, kaynak bütünlüğü ve preflight bağlandı. `build_local_release.py` yeni paketi/kaynakları kopyalayacak şekilde güncellendi. Geniş test ve arayüz derlemesi henüz çalıştırılmadı.

## Hesaplama kararları

Alım türü ve gerçek bütçe sahibi ayrılır. Bilinen başka kurum/tür/yıl gideri karşılaştırmaya alınmaz. Onaylı toplam ödenek her tarih kesitinde o gün geçerli olası tutarlarla değerlendirilir; fark tutarı beklenmez. Aynı gün sırası sonuç değiştirmiyorsa hesap devam eder, değiştiriyorsa belirsizlik korunur. Sonraki ödenek veya Kurul kararı önceki adayı silmez.

Tebliğ 4/5: ödenek standart limit karşılığını aşmıyorsa uygun görüş şartı aranmaz. Diğer durumlarda 4/6 dahil eşik `max(%10 ödenek, standart karşılık)`tır. Mal/hizmet karşılığı 21/f + ilgili konumdaki 22/d; yapım için yalnız 22/d'dir. 22/d temsil/ağırlama hariçtir; 21/f için aynı istisna uygulanmaz. 2026: 21/f 3.406.508; 22/d büyükşehir 1.021.827, diğer 340.391. 31 Ocak 2026 hâlâ 2025 limitlerini kullanır.

Yılbaşından tam gider/ödenek geçmişi, tekil gerçek ERP gider anahtarları, KDV hariç/TRY gider esası, kurum kapsamı ve standart rejim dayanağı gerekir. Ters kayıt/kur/KDV dönüşümü tahmin edilmez. Her giderin kendi tarihindeki standart yöntem limiti de kontrol edilir; yöntem limitini aşan veya doğrulanamayan kayıtta yıllık hukuki yorum çekimserdir. Ödenek 0 / pozitif gider çelişkisi açık bırakılır; başka bütçe ihlali için yeni hüküm uydurulmaz.

Kurul görüşü: ilgili idare/yıl/alım türü, gerçek KİK Kurulu makamı, belge/kapsam referansı, kapsam eşleşmesi ve bildirilen yıllık toplamı karşılayan izin tavanı gerekir. Uygun görüş miktarı toplamdan düşülmez. Karar aynı günse öncelik beyanının belge referansı gerekir; aksi halde belirsizdir. Yanlış yıl/idare, başka makam, ret veya başvuru izin sayılmaz. Belirsiz potansiyel görüş çekimserlik üretir.

Model sadece tarih/kapsam açısından uygun, `conditional_concern` durumundaki izinli hüküm/belge/karşı açıklama kimliklerini seçer. `annual_budget_batches_v1`: 12 bulgu / 16 KiB, 64 POST / 180 saniye model çalışma bütçesi; başarısız gruplar özgün şablona döner. Mevcut `procurement_desktop/batching.py` değiştirilmedi. Bütçe modeli `procurement_budget/runtime.py` içinde ayrı ve özetli politikadır.

## Eski kayıt ve motor kimliği

Motor kimliği artık alan modüllerinin Python dosyalarını, kaynak dizinlerini ve model seçimi taşımasını da kapsar; araştırma hizmeti/study dosyaları hariçtir. Mevcut 1.7.1 için sabit arşiv önceden oluşturuldu: `procurement_desktop/history/application-1.7.1.zip`, SHA-256 `6e1d0c62247c69f187c82fb019d80f90f32072b6f9e597c1f771e1ac63f5382e`; 142 dosya / 17.882.542 açılmış bayt. Eski motor `71a22e43cd03488c4a4cc2f7fd61c02fd577a635916ab65b7dd926c320d2e1aa` + V6 külliyat çifti yeni history yönlendirmesine eklendi. Eski V4/V5/V6 arşivleri korunur. Kullanıcı sonuçları geçmişe dönük yeniden yazılmamalı.

## Devam edecek işler

1. Yeni dosya aktarımı ve API/saklama/rapor testlerini tamamla; bozuk XML, gizli satır/sütun, formül, dış ilişki, tekrar alan/durum ve rehashed belge/olgu saldırılarını denetle. Normalizasyon sağlayıcıyı template'e alır; dosya yükleme model çağırmaz.
2. Yeni Türkçe bütçe ekranı ve sonuç bileşenini ekle; tip koruyucuları, kayıtlı dosya/yeniden inceleme, ortak model kapsam özeti ve kaydetme kimliğini bağla. `GenerationValue` şu an yalnız `bounded_batches_v1` kabul eder; yeni bütçe biçimini kendi açık sürüm parametresiyle kabul edecek şekilde genişletilmeli. 1.7 eski biçimin denetimi korunmalı.
3. Menü/coverage/yardım ve kaynak erişimi; genel Excel/JSON dosya yolu. İndirilebilir şablonlar API'de hazır. Ham JSON editörü ürünün ana akışı olmamalı.
4. Arayüz derlemesi, gerçek tarayıcı/mobil, gerçek yerel model, eski 1.7.1 yedeği ve dört eski motor; uygun geniş test ve temiz son paket. Sürüm kullanıcıya ancak bu kontrollerden sonra geçirilmeli.

Ücretsiz DeepSeek işçisi `f75a99dad01b45aaa1bb34458445dce8`, 150 saniyede dosyaları okuyup sonuç üretmeden zaman aşımına uğradı. Köprü süreç ağacını durdurdu; çıktı tamamlanmış inceleme sayılmaz. Ücretli yedek modele geçilmedi. Önceki CUDA hizmet hatasının kalıcı çözümü doğrulanmış değildir; hizmet/driver ayarları rastgele değiştirilmemeli.
