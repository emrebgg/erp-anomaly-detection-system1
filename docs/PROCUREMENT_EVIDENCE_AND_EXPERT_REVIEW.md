# Kaynak kayıtları, çekimser model kararı ve uzman değerlendirme paketi

**Aynı gün eklenen yeni adım:** İnsan görüşü artık uygulamada yazılabilir ve doldurulan paket aynı inceleme üzerinde geri yüklenebilir. Kaynak/analiz eşleştirmesi ve alan denetimi yapılır; gerçek etiket/başarı puanı otomatik üretilmez. [Yeni akış ve sınırlar](PROCUREMENT_HUMAN_REVIEW.md). Aşağıdaki notlar ilk paket hazırlama aşamasını anlatır.

1 Kasım 2026. Bu geliştirme, satın alma incelemesindeki kaynak izlenebilirliğini ve insan değerlendirmesine hazırlığı tamamlar. Ana ekranın mevcut veri sayıları, V1/V2/V3 model sonuçları, model ağırlıkları ve eşikleri korunur. Gerçek hastane başarısı veya uzman hukuk doğruluğu ölçümü yapılmış sayılmaz.

## Giderilen sorunlar

1. **Çekimser kararın yanlış sunulması:** `predicted_class=insufficient_evidence` ve `target_alarm=false` kararı artık `no_signal` sayılmaz. Kontrol `insufficient_evidence`, değerlendirilen 0, değerlendirilemeyen 1 olur; gerekçesi ve eksik belgeleri gösterilir. Mevcut kilitli SynB2B/FinRCA test kümelerinde bu sınıfta kayıt sayısı sıfırdır. Bu uç durum birim testleri ve açıkça simüle edilen tarayıcı yanıtıyla sınandı; veri eklenmiş veya yerel modelde yakalanmış bir olay gibi sunulmadı.
2. **Alarm vermeyen kayıtta belgelere ulaşamama:** bulgu olsun veya olmasın, sonuç ekranında **Kaynak kayıtları** açılır. Tablo türü ve metinle filtreleme, onarlı sayfalama ve özgün alan değerleri vardır. Ana kayıtlar ile bağlantı/aday kayıtlar ayrı işaretlenir. Normal SynB2B kaydıyla gerçek API üzerinden kontrol edildi.
3. **Adayları doğrudan kanıt gibi ilişkilendirme:** model sınıfı/skoru/eşiği olguları yalnız ana kayda bağlanır. Bağlantılı geçmiş veya aday kayıtlar ayrı inceleme panelinde erişilebilir kalır; bulguyu doğruladıkları varsayılmaz. Ana kayıt yoksa adaylar onun yerine geçirilmez.
4. **Kısmi getirimin kaybolması:** modelin hangi tabloda kaç kayıttan kaçını getirdiği sonuca taşınır. Getirim sınırı, geçmişin tamlığının doğrulandığı anlamına gelmez. Tarayıcı, bildirilen getirilen sayısını gerçek kaynak satırlarıyla karşılaştırır; tutarsız sayıyı reddeder.
5. **Kaynak alan adlarıyla kimlik çakışması:** özgün `id`, `role`, `source_table` gibi alanlar kaynak kimliğini değiştiremez. Ayrı `source_record` bölümünde kimlik, tablo, getirim rolü ve özgün alanlar korunur; inceleme ve uzman paketi bunları kullanır. Eski düz alanlar uyumluluk için kalır.
6. **Tarih sonunu sessizce kesme:** model tarihleri yalnız geçerli gün veya ISO tarih/saat biçimindeyse kabul edilir. Geçersiz saat/ek, ilk on karakter alınarak geçerli tarih yapılmaz. SynB2B sayısal zaman sözleşmesi epoch saniye/UTC'dir. Tarih/saat metninin kaynakta bildirilen takvim günü korunur; bunun yasal işlem tarihi olduğu varsayılmaz. Vade tarihi gerçekleşmiş olay sayılmaz.
7. **Karar ve arayüz tutarlılığı:** bilinmeyen sınıf, alarm–sınıf–eşik uyuşmazlığı, yanlış kayıt sayısı, yinelenen kayıt/olgu kimliği veya başka bulgu/kaynağa ait açıklama atfı reddedilir. Eklenen tıbbi gerekçe ve alacak türü değerleri kayıt ayrıntısında Türkçe gösterilir; sayısal SynB2B zamanı özgün değer korunarak UTC biçiminde okunabilir.

## Analiz kimliği

`engine_sha256`, kontrol paketindeki Python kod dosyalarının içerik özetidir. `analysis_sha256` artık girdi, sürüm ve mevzuat paketinin yanı sıra bu özeti de kapsar. Aynı girdi farklı kod dosyalarıyla analiz edilirse vaka kimliği değişmez, analiz kimliği değişir. Model paketi ayrıca analiz kimliğine bağlanmaya devam eder. Bu içerik özetleri uzman kimliği veya hukuki doğruluk doğrulaması değildir.

67 sabit geliştirici senaryosunun girdileri/etiketleri değiştirilmedi. Yeni kodla yeniden üretilen değerlendirmede 136 kontrol ve 18 kaynak/tarih/kapsam beklentisi karşılandı; rapor özeti yeniden sabitlendi.

## Uzman paketi kullanımı

İncelemeyi çalıştırdıktan sonra **Uzman değerlendirmesi için paket hazırla** bölümünü açın. İki içerik seçeneği vardır:

- **Model çıktısını gizle:** kaynak kayıtları, kurum/kapsam beyanı, veri tamlığı beyanları ve mevzuat kaynak havuzu bulunur. Modelin sınıfı, skoru, eşiği, otomatik bulguları, hesaplanan olguları ve açıklaması eklenmez. İnsan önce kayıtlar ve kapsam hakkında kendi değerlendirmesini yapabilir.
- **Bulguları ve açıklama taslağını da ekle:** aynı kaynaklara kontrol sonuçları, bulgular, hesaplanan olgular, mevcut açıklama ve model kararı eklenir. Gerekçenin doğruluğu ve kaynak ilişkisinin değerlendirilmesi için kullanılır.

Her iki dosyada incelemeci adı/niteliği/tarihi, olgunun desteklenmesi, mevzuat ilişkisi, LLM gerekçesi, eksik belgeler ve notlar için **boş** alanlar vardır. Önerilen değerlendirme kodları `rubric` bölümündedir. Kodlar seçilmez veya önceden doğru cevap gibi doldurulmaz. Gerekçe paketinde bulgu kimlikleri eşleştirme için bulunur; yalnız kayıt paketinde bulgu değerlendirme listesi boştur.

Dosya JSON biçimindedir. İncelemeci `review` alanını doldurabilir. Kaynak kayıtları `evidence` altında, gerekçe görünümü varsa `analysis` altında kalır. Bu bölümlerin özetleri ayrı hesaplanır; `review` alanına not eklemek kaynak özetini değiştirmez. Kaynak veya açıklama değiştirilirse ilgili özet farklılaşır. Serileştirme sözleşmesi `ECMAScript JSON.stringify UTF-8`, algoritma SHA-256'dır; imzalı bir uzman kimliği veya sunucu onayı değildir.

Paket hazırlama mevcut tarayıcı sonucunu kullanır; yeni LLM çağrısı yapmaz ve sunucuda dosya saklamaz. Kullanıcının indirdiği dosya kaynak kayıtları içerebilir. Paylaşmadan önce gerçek kurum/banka/kişi alanları ve erişim yetkisi değerlendirilmelidir. Uygulama paketi herhangi bir kişiye otomatik göndermez.

## Değerlendirme sınırları

Model çıktısının gizlenmesi, vaka seçiminin bağımsız olduğu anlamına gelmez. Kullanıcı kaydı bir alarm listesinden seçmiş olabilir. Bu nedenle `selection_is_independent=false`, `expert_validated=false`, `reviewer_identity_verified=false`; hukuki doğruluk ve gerçek precision/recall alanları boş kalır. İncelemecinin doldurduğu dosya otomatik olarak kabul edilmiş gerçek etiket veya benchmark sonucu sayılmaz. Bu sürümde doldurulmuş paketleri içe alıp model puanlarını değiştiren bir yol yoktur.

Gerçek değerlendirme için geliştirmeden ayrı vaka seçimi, yetkin incelemeci, asıl belge referansları, ölçütlerin önceden belirlenmesi ve gerektiğinde ikinci incelemeci/uzlaşma aşaması gerekir. Bu hazırlık daha fazla sentetik satırı hukuki etiket saymanın yerine, gerçek insan değerlendirmesi toplamayı kolaylaştırır. 5018 m.33'ün 2026 güncel değişiklik zinciri ve LLM gerekçelerinin uzman tarafından anlamsal/hukuki doğrulanması açık kalır.

## Doğrulama

- **352 ilgili Python testi geçti.** Yeni 20 test; çekimser karar, normal/kapsam dışı karar, sınıf/alarm/eşik tutarlılığı, tarih biçimleri, ana/aday bağları, kısmi getirim, kaynak alan çakışması ve kod kimliğini kapsar. Kayıt: `output/tests/procurement-evidence.xml`.
- Üretim web derlemesi ve lint geçti; üç eski ortak bileşen uyarısı dışında yeni uyarı yok.
- Gerçek Edge / gerçek API: normal kaydın belgeye erişimi, kaynak araması, UTC gösterimi, iki uzman dosyasının indirilmesi ve içerik özetleri kontrol edildi. Not ekleme kaynak özetini korudu; kaynak değiştirme özeti bozdu. Dışa aktarma ek model isteği yapmadı.
- Çekimser karar ve kısmi getirim görünümü açıkça simüle edildi. Tutarsız durum, yanlış açıklama atfı ve getirilen satır sayısı reddedildi. Gerçek veriye veya ölçümlere bu simülasyonlar eklenmedi.
- Mevcut satın alma ve ana ekran tarayıcı kontrolleri de geçti. 390 pikselde kaynak kaydı görünümünde yatay taşma ve tarayıcı hatası yok.

Komutlar: `cd web`, `npm run build`, `npm run lint`, `npm run smoke:procurement-evidence -- http://127.0.0.1:8775`, `npm run smoke:procurement -- http://127.0.0.1:8775`, `npm run smoke:procurement-home -- http://127.0.0.1:8775`.

Ücretsiz OpenCode denetim çalışanı süre sınırına ulaştı; tamamlanmış denetim sayılmadı. Kısmi bulgular ana oturumda kod ve veri yapılarıyla doğrulandı; düzeltme, test ve entegrasyon ana oturumda yapıldı. Ücretli modele geçilmedi.
