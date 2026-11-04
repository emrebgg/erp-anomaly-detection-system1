# V2 görev ve istem taslağı · altı geliştirme örneği

Bu belge ilk istem taslağının tarihsel sonucudur. Daha sonra uygulanan ilişkisel RAG, hesaplanmış olgular ve kaynaklı açıklama katmanı [güncel uygulama belgesinde](UYGULAMA_VE_DOGRULAMA.md) açıklanır; buradaki sonuçlar yeni uygulamanın ölçümü olarak kullanılmaz.

28 Ekim 2026. Aynı altı bilinen kayıt yerel Qwen3.5 ve ücretsiz EVREN DeepSeek ile çalıştırıldı: toplam 12 yeni çağrı. Örnekler önceki 100 kayıttan, bilinen hata ailelerini incelemek amacıyla seçildi. Rastgele veya bağımsız bir test değildir; bu tablodan genel precision/recall veya üstünlük oranı çıkarılmaz.

## Değiştirilenler

Kaynağa özel görev sözleşmesi, inceleme adayı/kanıtlanmış ihlal ayrımı, normal/çekimser ayrımı, aile anlamları, kısa kayıt atıf kodları ve çıktı şeması eklendi. Önceki operasyonel kayıtlar kullanıldı; yeni ilişkisel RAG henüz uygulanmadı. Global eksik-kanıt bayrağı yerine arama kapsamı açıklaması verildi. Çıktı sınırı 700'den 1.000 tokena çıkarıldı; düşünme iki modelde de kapalı kaldı. Birden fazla unsur değiştiğinden fark yalnız system prompt metnine nedensel olarak bağlanamaz.

## Kayıt bazında sonuç

| Kaynak / referans sınıf | Yerel V1 | Yerel yeni taslak | EVREN V1 | EVREN yeni taslak |
|---|---|---|---|---|
| SynB2B · fatura tekrarı | Çekimser | Normal | Normal | Fatura tekrarı |
| SynB2B · hesap eşleşmesi | Çekimser | Hesap eşleşmesi | Hesap eşleşmesi | Yanıt doğrulama hatası |
| SynB2B · normal | Çekimser | Normal | Normal | Fatura tekrarı |
| FinRCA · ödeme bakiyesi | Çekimser | Normal | Ödeme bakiyesi | Normal |
| FinRCA · hesap eşleşmesi | Çekimser | Hesap eşleşmesi | Hesap eşleşmesi | Hesap eşleşmesi |
| FinRCA · normal | Çekimser | Normal | Ödeme bakiyesi | Ödeme bakiyesi |

Yerel model altı örneğin tamamında çekimserlikten çıktı ve atıf/şema kontrolünü geçti. Buna karşılık yakın tekrarı ve bakiye hedefini normal sayması devam etti. Çekimserliğin azalması tek başına tespit başarısının artması değildir.

EVREN'de beş yanıt doğrulamayı geçti. Bir yanıtın `coverage_used` açıklaması şemanın 120 karakter sınırını aştı; bu kayıt başarısız olarak korunuyor. Bu altyapı erişim hatası veya geçersiz kaynak kimliği değil, çıktı sözleşmesine uyum sorunudur. Sonraki şemada bu alanın serbest açıklama yerine izinli kapsam anahtarlarıyla sınırlandırılması sınanabilir. Önceki yanıt sessizce düzeltilmedi veya başarılı sayılmadı.

EVREN bir bilinen tekrar hedefini buldu, fakat bir normal örneğe yeni tekrar alarmı verdi ve bir bakiye hedefini kaçırdı. Dolayısıyla bu küçük kontrol de birlikte precision/recall artışını göstermiyor.

## Sonraki geliştirme kararı

1. Yakın tekrar örneklerinde tutar farkı yüzdesi, zaman farkı ve işlem ritmi kodla hesaplanıp kaynak kayıtlarla birlikte verilsin. Bu sayılar gözlemdir; otomatik doğru etiket değildir. Sayısal toleranslar geliştirmede seçilip yeni testten önce sabitlensin.
2. Bakiye örneklerinde birincil faturanın bütün ilgili tahsisleri ve ödemeleri; doğru para birimi ve ilişkilerle odaklı bir pakete getirilsin. İlgisiz satıcı faturaları ve muhasebe satırlarının bağlamı doldurması önlensin.
3. Yeni getirme ile eski/yeni istem koşulları ortak şema ve kaydedilmiş bütçeyle karşılaştırılsın. Daha sonra ML hipotezini gösterme ve düşünme açık/kapalı gibi ek değişkenler ayrı sınansın.
4. Kimlik alanlarındaki `SUPERSEDED` gibi anlamlı üreteç ipuçlarının etkisi, eşitlik ve bağlantılar korunarak anlamı nötrleştirilmiş kimlikler üzerinde ayrıca incelensin. Kısa atıf kodu kullanmak, alanların içindeki bu ipuçlarını tek başına kaldırmaz.
5. Başarı, geliştirme dışındaki sabit örneklemde; yanlış alarmlar, kaçırmalar, çekimserlik ve teknik hatalar birlikte korunarak ölçülsün.

## Tekrar üretim kaydı

Yerel dizin: `outputs/system2_v2_dev_smoke_20261028/`. Seçilen girdiler ve dinamik atıf şemaları, ayrı değerlendirici sınıfları, manifest, koşucu, test edilen istem/sözleşme/şema kopyaları ve iki sağlayıcının ham yanıtları korunur. EVREN çağrılarında ücretsiz erişim doğrulandı. Bu dosya, önceki V1 pilot raporunun yerine geçmez; araştırma arayüzündeki sonuçlar değiştirilmedi.
