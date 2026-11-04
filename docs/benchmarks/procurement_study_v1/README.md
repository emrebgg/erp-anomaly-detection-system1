# Geliştirici sentetik satın alma stres deneyi

720 vaka, 200 ilişkili grup, 10 kontrol ailesi. Bağımsız, uzman etiketli veya gerçek hastane testi değildir. Ayrıntılı yöntem ve açık anlamsal sorunlar: [2 Kasım deney notu](../../PROCUREMENT_STUDY_2026-11-02.md).

- `inputs.json`: metadata ve `items[].input` içinde inceleme isteği. Yalnız `input` alana gönderilir.
- `answers.json`: ayrı geliştirici cevapları; motora veya LLM'ye verilmez.
- `controls.json`: odak kontrol, izinli kaynak listesi, sıra/talimat sınırı sonuçları; tüm başarısızlıklar saklanır.
- `llm.json`: 12 seçili örnek, 11 gerçek çağrı, 10 mekanik kabul, 1 kaynak özetine dönüş, 1 çağrısız bulgusuz sonuç. İnsan puanları boştur. Mekanik kabul hukuki/anlamsal doğruluk değildir.
- `release.json`: kod, kaynak, veri ve rapor içerik özetleri. Uygulamanın güvenilen özetiyle de karşılaştırılır.
- `llm-checkpoint.json`: kesinti kurtarma kaydıdır, tamamlanmış/yayınlanmış deney değildir; yayın doğrulamasında kullanılmaz.

`python -m research_tools.procurement_study --directory output/separate-study --prepare --run --llm` yeni bir koşu oluşturur. Aynı veriden ilişkili sürümleri ayrı bağımsız vakalar gibi saymayın. Eski model test sonuçlarıyla birleştirmeyin.
