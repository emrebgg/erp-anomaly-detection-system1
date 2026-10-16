# Ana çalışma: hazır etiketli fatura/işlem anomalileri

**Karar:** uzman etiketleyici bulunmadığı için ana başarı ölçümü hazır etiketli veride yapılır. BPI 2019 satın alma adaylarını insan etiketlemesine bağlayıp ilerlemeyi bekletmeyiz. Yeni bir veri seti veya yeni bir model deneyi açılmadı; mevcut etiketli deney tek ana çalışma olarak seçildi.

**Araştırma sorusu:** satıcı fatura/işlem kayıtlarında tutar, vade, hesap ve önceki işlem ilişkileri kullanılarak yayıncının enjekte ettiği anomaliler, yanlış alarm yüküyle birlikte ne kadar iyi bulunabiliyor?

## Veri ve kapsam

[SynB2B-Fraud · yayıncı kaydı](https://zenodo.org/records/21668281), tamamen sentetik B2B ödeme ağıdır. Orijinal yayımlanan dosyada 100.000 işlem, 1.500 pozitif ve beş senaryo bulunur. `fraud_injected` normal/enjekte ayrımını, `fraud_topology` senaryo türünü verir. Kendi modelimizin alarmını doğru etiket kabul etmeyiz. Etiketler tahmin girdisi değildir.

İşlem tarihi, alıcı, satıcı, fatura kimliği, tutar, vade ve hesap alanları vardır. Değerlendirme birimi **işlem kaydıdır**; tam fatura belgesi veya bağımsız hile vakası değildir. Fatura kalemleri, PDF/OCR, sipariş, mal kabul, sevkiyat, Türk mevzuatı ve uçtan uca P2P kontrolü bu model deneyinde ölçülmez.

Ana senaryolar: yeni satıcı işlem patlaması, yakın tutarlı tekrar faturalar, vade değişikliği, ortak hesaplı satıcı ağı ve hesap yönlendirmesi. Bunlar üreticinin senaryo etiketleridir; gerçek hile/ihlal doğrulaması değildir.

## Tek ana sonuç

V1 hataları görüldükten sonra V2 geliştirildi. Model ve eşik yalnız eğitim/kalibrasyonda seçildi, yeni ağlar üretilmeden önce donduruldu. Yayıncının sabit üreticisiyle önceden belirlenmiş beş tohumda 100.000'er yeni kayıt ve etiket oluşturuldu. Bunlar ayrıca indirilmiş beş gerçek şirket veya beş farklı üretici değildir.

**500.000 yeni sentetik işlem / 7.500 pozitif**, bütün normal kayıtlar dahil ve her ağda boş geçmişten başlanarak:

- Precision **%93,00**, recall **%87,71**.
- **6.578 TP / 495 FP / 922 FN / 492.005 TN**.
- Aynı kayıtlarda V1'e göre **536 ek pozitif ve 148 ek yanlış alarm**.
- Yakın tutarlı tekrarlarda recall **%60,87**; 1.500 pozitifin 587'si kaçırıldı.

Birlikte %90 precision/recall hedefi henüz sağlanmadı. Önceden görülen son 20.000 kayıttaki %98,78 / %95,29 sonucu geliştirme karşılaştırmasıdır; bu yeni ağ ölçümünün yerine kullanılmaz. Beş ağ artık sonuçları görülmüş değerlendirmelerdir; sonraki ayarlar için yeni kör test diye yeniden kullanılamaz.

## Mevcut diğer ekranların yeri

- **BPI 2019 / Gerçek veri:** gerçek satın alma logunda kaynak olay ve süreç sapması gösterimi. Etiket yok; ana başarı ölçümü değil.
- **Etiketli SAP deneyi:** dış yayıncı etiketli SAP IDES satın alma simülasyonu. Alan yakınlığı için karşılaştırma; önceki ayrılmış testte muhasebe P/R %27,75/%41,41, değişiklik %46,24/%56,58. Yüksek başarı iddiası yok. [Kaynak ve etiket tanımı](https://github.com/JSch25/SAP-ERP-Fraud-Data/wiki/SAP-ERP-Data-Sets).
- **50 faturalık kural uygunluğu / canlı form:** temel aritmetik, mükerrerlik ve sağlanan sipariş/mal kabul alanlarında iş kuralı gösterimi. 50 örnek üzerinde geliştirilmiş sonuç bağımsız model testi değildir; canlı formdan P/R üretilmez.
- Önceki kart, ERPsim ve gerçek satış çalışmaları araştırma kaydıdır; ana fatura başarısına eklenmez.

## Hocaya tek gösterim

[Etiketli fatura deneyi V2](http://127.0.0.1:8000/etiketli-faturalar?version=v2#yeni-sentetik-aglar) açılır. Önce 500.000 kayıt sonucu, sonra T2 filtresinde yakalanan ve kaçırılan kayıtlar ile önceki benzer fatura gösterilir. İşlem inceleyicide açılan vakalar önceki görülmüş 20.000 kayıt dilimindendir; yeni ağların toplu sonuçlarıyla karıştırılmaz. Canlı toplam hatası ayrı öğretici örnek olarak denenebilir.

> “İlk aşamayı satıcı fatura/işlem kayıtlarındaki anomalilerle sınırlandırdık. Uzman etiketleyicimiz olmadığı için yayıncı etiketli sentetik veride çalışıyoruz. Model ve eşikleri dondurduktan sonra yayıncının üreticisiyle oluşturduğumuz 500 bin yeni sentetik kayıtta %93 precision ve %87,71 recall elde ettik. Kaynak kayıtları, yanlış alarmları ve kaçırmaları birlikte gösteriyoruz. Bu sonuç gerçek şirket başarısı veya bütün satın alma zincirinin doğrulanması değildir.”

## Sonraki geliştirme

Öncelik yeni ekran veya LLM eklemek değil, en zayıf tekrar senaryosunun doğru ayrımıdır. Eğitim/kalibrasyon içinde grup ve zaman ayrımlarını koruyarak aday geliştirilir; seçilen model/eşik dondurulduktan sonra önceki sonuçlarda kullanılmamış değerlendirme hazırlanır. Yüksek recall, precision ve yanlış alarm sayısı birlikte raporlanır. BPI adayları, model tahminleri veya LLM yanıtları doğruluk etiketi olarak kullanılmaz.

Tam protokol, kaynak/kod özetleri ve tekrar üretim komutları: [Fatura ilişkileri V2](INVOICE_PAIR_CONTEXT_V2.md). Toplantıda bu tek sayfa ve ana ekran yeterlidir; eski deneylerin tamamını anlatmak gerekmez.
