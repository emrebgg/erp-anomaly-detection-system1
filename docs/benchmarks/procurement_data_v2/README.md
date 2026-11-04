# Satın alma veri seti V2

Eski kontrol vakalarının girdileri tekilleştirildi, tüm kontrol etiketleri ayrı dosyada korundu. Taksit, banka ters kaydı, kısmi kabul, iade, alacak zinciri, çoklu fatura, birim/KDV farkı ve birlikte görülen işaretler eklendi.

`inputs.json` içindeki yalnız `items[].input` inceleme API'sine gönderilir. Metadata, kaynak kimliği, grup ve `answers.json` modele gönderilmez. Eğitim girdisi olarak ham kimlik, senaryo adı ve cevap alanları kullanılmaz.

`partitions.json` ilişkili sürümleri ve aynı girdiyi paylaşan kaynak gruplarını aynı bölümde tutar. Bölümler geliştirme sırasında görüldü; bağımsız kör test veya gerçek kurum genellemesi değildir. Aynı fiziksel girdi birden fazla kontrol sorusu taşıyabilir.

`evaluation.json` beklenen davranış ile mevcut motoru karşılaştırır. Uyuşmayan sonuçlar değiştirilmedi veya çıkarılmadı. Bekleyen/iptal/alacak kayıtlarında katı kontrol özeti çekimser kalabilir; bu, otomatik hile alarmı anlamına gelmez. Uzman hukuki başarı puanı yoktur.

`expert_records_only.json` otomatik cevap veya model çıktısı içermez. İnsan alanları boştur. Bu dosyanın hazırlanması uzman doğrulaması veya bağımsız örneklem oluşturmaz.

Kontrol: `python -m research_tools.procurement_data_quality --verify`. Yeni sürüm için farklı `--output` kullanın. Kaynak V1 ve kilitli model deneyleri değiştirilmez.
