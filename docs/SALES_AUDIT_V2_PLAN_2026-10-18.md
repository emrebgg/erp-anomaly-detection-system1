# Satış denetimi V2 · geliştirme planı

V1'in ilk test sonucu görüldü. V2 bu aynı 2.442 rapor üzerinde **geliştirme karşılaştırmasıdır**; yeni bağımsız kör test değildir. V1 kodu, kaynak temizliği, temsilci ayrımı, modelleri ve sonuçları değiştirilmez. Başarı artışı varsa bu sınırlamayla sunulur; artmazsa bütün sonuçlar korunur.

## Gerekçe ve sabit değişiklikler

V1 demo tohumunda 34 kaçırmanın15'inde ve36 yanlış alarmın15'inde en az20 kayıtlı ürün profili yok. Bu betimsel hata analizi V2 tasarımını bilgilendirir; test görülmemiş sayılmaz. Yeni ürün bağlamı en az5 kayıtlı ürünlerde destek sayısını açık özellik tutar. Ürün başına birim tutar ve miktar ampirik yüzdelikleri, birim tutar IQR/5–95 yüzdelik aralık farkları, en yakın ve10-komşu log birim tutar uzaklıkları eklenir. Miktarın eğitimdeki dört çeyrek grubunda en az10 kayıt varsa ayrı birim tutar medyanı/MAD kullanılır. Farklı ürünlerin tutarları küresel normal fiyat gibi birleştirilmez. Bilinmeyen denetim etiketleri negatif sayılmaz.

Beş sabit tek öğrenici: V1 ürün bağlamlı CatBoost, yeni dağılım bağlamlı aynı kapasiteli CatBoost, SqrtBalanced ağırlıklı aynı CatBoost, düzenlenmiş LightGBM ve ExtraTrees. Parametreler `plan.json` içinde eğitimden önce sabittir. [CatBoost sınıf ağırlıkları](https://catboost.ai/docs/en/references/training-parameters/common), [LightGBM kategorik özellikler ve düzenleme](https://lightgbm.readthedocs.io/en/latest/Parameters.html) resmî kaynakları kontrol edildi. Üç yeni boosting skorunun ortalaması ve dört yeni öğrenicinin ortalaması ikincil sabit karşılaştırmalardır; sonradan ana model yapılmaz.

## Seçim ve değerlendirme

Yeni bağlamın log miktar/birim değerleri yüzdelik ve komşuluk hesaplarında12 ondalığa yuvarlanır; matematiksel olarak eşit oranların kayan nokta farkından ayrı sıralar alması önlenir. V1 özellikleri ve eski model girdileri değiştirilmez.

- V1'in7.929 eğitim raporu içinde üç `StratifiedGroupKFold`; aynı temsilci hiçbir katın eğitim ve doğrulamasında ortak değildir. Her katın bütün ürün istatistikleri yalnız o katın eğitim temsilcilerinin ham kayıtlarından yeniden öğrenilir. Doğrulama/test temsilcileri ve kat doğrulama temsilcilerinin etiketsiz kayıtları da referansa girmez.
- Seçim tohumu11. Beş tek öğrenici arasından birleştirilmiş OOF AP'si en yüksek olan aile seçilir; tam eşitlikte önceden yazılı aday sırası kullanılır. OOF seçim skoru iyimser olabilen geliştirme istatistiğidir, nihai genelleme sonucu değildir. Aile seçimi2.877 eşik doğrulama veya2.442 test etiketlerini kullanmaz.
- Seçilen aile ortak kalır; final yeni öğreniciler11/22/33 tohumlarında eğitilir. V1 ham/ürün bağlamlı final CatBoost ağırlıkları aynen yeniden kullanılır. Üç tohumun test kayıtları aynıdır; sayılar toplanmaz. Bütçe15 OOF +12 yeni final fit, ayrıca6 eski ağırlığın yeniden kullanımı.
- Ana eşik yalnız doğrulamada en yüksek F1; eşitlikte en yüksek eşik. Sabit0,5, doğrulamada recall≥%90 için en yüksek eşik ve precision≥%90 için en düşük eşik ayrıca saklanır. Precision hedefi doğrulamada dahi mümkün değilse bütün skorların üstünde eşik ve sıfır alarm; testte garanti yoktur.
- Bütün aile seçimi, final modeller ve eşikler dondurulmadan V2 test skoru hesaplanmaz. Kod, veri, V1 karşılaştırma paketi, OOF modelleri/seçimi, eşikler ve sonuçlar SHA-256 ile bağlanır. Ayrı fit/evaluate komutları, eğitim öncesi kayıt commit'i.
- Ana mühendislik hedefi ortalama P≥%90 ve R≥%90. Hedef sağlanmazsa başarısız raporlanır. V1 ile aynı eşik politikasında eşleştirilmiş P/R/F1/AP farkları, yeni tespitler ve yeni kaçırmalar, ek/azalan yanlış alarmlar saklanır.1.000 ortak temsilci bootstrap aralığı sabit modellere ve denetlenmiş kohorta koşulludur; seçim/yeniden eğitim/ürün/denetim seçilimi/başka şirket belirsizliğini kapsamaz.
- Gösterim koşusu önceden sabit tohum11; bütün kaynak raporları ve karar değişimleri görülebilir. Testte en iyi koşu seçilmez.

## Sınır

DMwR2 kaynağının şirketi ve denetim yöntemi açıklanmıyor. Ölçüm yalnız denetlenmiş kanonik kohorta aittir; bütün401.146 kayıt veya başka şirkete taşınmaz. Tarih, para birimi, fatura, ödeme ve mevzuat alanı yok. Yeni bağımsız etiket/kaynak olmadan bu karşılaştırma üretime hazır olma veya kör genelleme kanıtı değildir.

Ücretsiz OpenCode işi `b54e353c4f3e42dbbdba4767d8893b31`, süresi dolmuş sağlayıcı API anahtarı nedeniyle çıktı üretmeden başarısız oldu; sonuç `get_subagent` ile toplandı. Ücretli yedek kullanılmadı. Çalışma ve doğrulama yerelde sürdürülür.
