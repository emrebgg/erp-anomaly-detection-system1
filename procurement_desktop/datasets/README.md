# BPI 2019 gösterim örneklemi

Kaynak: van Dongen, B.F. (2019). **BPI Challenge 2019**. 4TU.ResearchData.
DOI: https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1
Lisans: [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/).
Kaynak SHA-256: `af63bc687fc4152f2123b05c3af7772b37ef3fce2d3f67f812666c9e356baae7`.

`bpi2019_sample.json`, orijinal XES dosyasındaki 73 satın alma belgesine bağlı
87 kalemin bütün 2.082 olayını içerir. Alan adları sadeleştirilir; olay kimliği,
özgün iz kimliği ve olay sıra numarasından yerelde oluşturulur. Olay adı,
zamanı ve kaynağı değiştirilmez. Diğer XES alanları gösterimden çıkarılır.
Kaynak anonimdir; bu dosyada uydurma fatura veya hasta kaydı yoktur.

Seçim amaçlıdır: önceki araştırma taramasındaki altı kontrolün her birinden
kimlik sırasıyla en fazla sekiz işaretli kalem; 48 işaretsiz ve 12 kapsam dışı
kalem seçilir, ortak kimlikler birleştirilir. Sonuç etiketleri dosyaya alınmaz.
Her analizde altı süreç kontrolü olaylardan yeniden hesaplanır.
Oranlar bütün veri setine genellenmez; bağımsız anomali etiketleri yoktur.
Süreç sapması doğrulanmış hile, parasal zarar veya Türk mevzuatı ihlali değildir.

Yeniden hazırlama (büyük kaynak ve araştırma çıktısı yerelde gerekir):

```powershell
.\.venv\Scripts\python.exe -m research_tools.prepare_dataset_demo
```

Çıktı özeti `procurement_desktop/dataset_demo.py` içindeki sabit kimlikle
eşleşmelidir. Çalışan gösterim büyük XES, Parquet, model dosyası veya LLM istemez.
API: `GET /api/operator/dataset-demo`, `POST /api/operator/dataset-demo/analyze`.
İkinci istekte isteğe bağlı `case_ids` listesi yalnız seçili kalemleri hesaplar.

## Tam özgün kaynakla canlı tarama

10 Kasım 2026: `/tam-veri-analizi`, örneklem seçmeden bütün özgün kaynağı
yeniden hesaplar. Kaynak, geliştirme kurulumunda `data/bpi2019/raw/BPI_Challenge_2019.xes`,
tam veri içeren taşınabilir pakette `procurement_desktop/datasets/BPI_Challenge_2019.xes.gz`
konumundadır. Gzip kayıpsızdır: açılan özgün XES'in SHA-256 değeri yukarıdakiyle aynıdır.
Dosya kimliği ve 251.734 kalem / 1.595.923 olay / 76.349 belge doğrulanmadan sonuç verilmez.

Kaynak olay adları, zamanları ve sıraları değiştirilmez. Altı deterministik
kontrolün bütün 79 adayı, her adayın bütün geçmişi ve sayısal gerekçesi açılır.
210.125 işaretsiz ve 41.530 kapsam dışı kalemin tamamı sayılır; bu iki gruptan
ilk 12'şer kalem yalnız örnek olarak rapora alınır. Bunlar başarı etiketi değildir.

`GET /api/operator/dataset-full`, kaynak durumunu ve son çalışma kimliğini;
`POST /api/operator/dataset-full/analyze`, yeni veya süren taramayı;
`GET /api/operator/dataset-full/{job_id}`, ilerlemeyi ve tamamlanan raporu verir.
`POST /api/operator/dataset-full/{job_id}/cancel` kısmi sonuç kullanmadan durdurur.

`input_sha256`, sıkıştırma kabının değil **özgün, açılmış XES baytlarının** kimliğidir.
Paket manifesti gzip kabını ayrıca doğrular. `analysis_sha256`, sıralı anahtarlarla,
UTF-8, `ensure_ascii=False`, `separators=(',', ':')` JSON özetidir; rapordaki
`analysis_hash_excludes` yalnız kimlik alanının kendisini, çalışma kimliğini,
çalışma zamanını ve süreyi hariç tutar. Böylece aynı kaynak/motor aynı özeti verir.

Tam kaynaklı yeni paket üretimi:

```powershell
# Use a Python installation with pip and the local app dependencies installed.
python -m research_tools.build_local_release output/local-build/releases/Cerno-full --with-bpi-source
```

Tam kaynak depoya yeniden eklenmez; atıf/lisans ve gzip kimliği paketin
`provenance.json` dosyasında saklanır. Uygulama kaynak veya kullanıcı kayıtlarını değiştirmez.
