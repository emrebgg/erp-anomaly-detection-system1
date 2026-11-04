# Hoca görüşmesi: canlı fatura kontrolü

**24 Ekim · V3 masaüstü gösterimi:** Ana ekranda iki kaynak ayrı seçilir. Mevcut ve 16 ek geçmiş göstergeli modeller aynı yeni kayıtlarda karşılaştırılır; orijinal eşikli V2 ve güçlü V1 HGB açıkça korunur. Genel kabul sağlanmadı. FinRCA seçildiğinde korunan V2 modeli görünür. Kayıt listesinde V2’ye göre yeni bulunan/kaybedilen ve türü düzeltilen/bozulan örnekler incelenir; kanıt paketi yayıncı cevapları olmadan indirilir. System 2 çalıştırılmaz. [V3 sonuçlar](PAYABLES_MODEL_V3.md), [tez deney omurgası](TEZ_DENEY_OMURGASI.md). Aşağıdaki eski adımlar kendi sürümlerine aittir.

**21 Ekim kapsam notu:** bu sayfa önceki fatura demosunun kaydıdır. Güncel ana kapsam muhasebe/finans bölümünde satıcı faturası ve ödeme kontrolüdür; [yeni toplantı akışı](../HOCA_TOPLANTI_REHBERI.md) ve [tez kapsam kararı](TEZ_KAPSAMI_2026-10-21.md) esas alınır. Aşağıdaki yüzdeler ilgili eski deneylere aittir.

**Yeni ana gösterim:** [Fatura ve ödeme kontrolü](http://127.0.0.1:8768/) → V2 kaynak sonuçları → V1'e göre kazanılan/kaybedilen ve türü düzeltilen/bozulanlar → bir yanlış alarm veya kaçırma → System 2 kanıt paketi. [V2 sonuç ve sınırları](PAYABLES_MODEL_V2.md), [güncel toplantı akışı](../HOCA_TOPLANTI_REHBERI.md). LLM ikinci aşamadadır; gerçek veri/uzman ilk sentetik deneyin önkoşulu değildir. Mobil çalışma yapılmadı.

**Önceki V3 demo akışı:** [Eski sonuçlar](http://127.0.0.1:8768/synb2b-sonuclar) → [İşlem inceleme](http://127.0.0.1:8768/synb2b-inceleme) → [Fatura denemesi](http://127.0.0.1:8768/fatura-denemesi). V3 sonuçları kendi 500.000 sentetik kaydında P=%90,37 / R=%93,48; T2 recall=%78,27. Aşağıdaki uzun akış eski ayrıntılı V1/V2 sayfasının kaydıdır.

**Süre:** 5–7 dakika · **Ekran:** [`/etiketli-faturalar`](http://127.0.0.1:8000/etiketli-faturalar)

**Ana çalışma kararı:** uzman etiketleyici bulunmadığı için ölçüm hazır etiketli sentetik SynB2B verisindedir. BPI 2019 yalnız ek süreç demosudur. Satıcı fatura/işlem alanları incelenir; bütün satın alma zinciri ölçülmez. Orijinal 100.000 etiket yayıncıdan, 500.000 ek kaydın etiketleri aynı yayıncının sabit üreticisinden gelir. [Kapsam, tek ana sonuç ve hocaya anlatım](ANA_CALISMA.md).

**Yeni model eki:** canlı formdan sonra [V2'yi açın](http://127.0.0.1:8000/etiketli-faturalar?version=v2#etiketli-sonuclar). Beş yeni sentetik ağın 500.000 işleminde **%93,00 precision / %87,71 recall**; V1'e göre **536 ek pozitif, 148 ek yanlış alarm**. Yakın tutarlı tekrarlar %28,27 → %60,87 recall. Bunlar aynı üreticinin yeni sentetik ağlarıdır; gerçek şirket ölçümü değildir. Önceki 20.000 kayıttaki %95,29 recall ise görülmüş dönem geliştirme karşılaştırmasıdır. T2 filtreli kaynak fatura ilişkisi ve kaçırmalar için [3 dakikalık gösterim ve tam protokol](INVOICE_PAIR_CONTEXT_V2.md#hocaya-3-dakikalık-ek-gösterim).

## 1. Canlı örnek (yaklaşık 3 dakika)

Önce sayfadaki **Fatura üzerinde canlı kural denemesi** bölümüne inin. Form öğretici bir taslakla açılır; ortak bir başlangıç için örnek listesinden **Tutarlı fatura**yı seçin. Kapsamın **Fatura aritmetiği ve geçmiş mükerrerlik** (`invoice_only`) olduğunu gösterin. Bu seçimde miktar 10, birim fiyat 100, satır tutarı ve ara toplam 1.000, vergi 200, genel toplam 1.200 TL'dir. **Kontrolleri çalıştır** düğmesine basın. Vergi tutarı toplama hesabında kullanılır; vergi oranının hukuken doğruluğu sınanmaz.

Beklenen anlatım: “Verdiğim alanların temel aritmetiği tutarlı; bu, hilesiz olduğu veya ödenebileceği anlamına gelmiyor. Sistem yalnız burada sağlanan alanları kontrol ediyor.”

Genel toplamı **1.800** yapıp kontrolleri yeniden çalıştırın. `TOTAL_MISMATCH` bulgusunu ve hangi tutarların karşılaştırıldığını gösterin. Toplamı **1.200**'e geri alın ve yeniden çalıştırın; bu bulgunun kalktığını belirtin. Sonra örnek listesinden **Tekrar gönderilen fatura**yı seçip çalıştırın. `DUPLICATE_INVOICE`, aynı fatura numarasının kullanıcı tarafından verilen önceki gönderim geçmişinde de bulunmasına dayanır; örnek kayıt saklanmaz.

İsterseniz **Kalem hesabı farkı** örneğini seçin: miktar 15 olurken satır tutarı 1.000 kalır. Çalıştırınca `LINE_AMOUNT_MISMATCH` gösterilir. Sonuçlar her düzenlemede geçersizleşir; yeni girdi için yeniden çalıştırmak gerekir.

**Sipariş fiyatı farkı** ve **Mal kabul miktarı farkı** örnekleri farklı bir **Satın alma eşleştirmesi** kapsamıdır. Bunlar sağlanan örnek satın alma siparişi ve mal kabul kayıtlarıyla kıyas yapar; satış siparişi, sevkiyat veya müşteri tahsilatı doğrulaması değildir. Zaman kalırsa bu farkı gösterin, temel satış faturası aritmetiğiyle karıştırmayın.

## 2. Kanıtı doğru çerçeveleyin (yaklaşık 1,5 dakika)

Canlı örnek, sabit `invoice_controls_v2` kuralları ve pozitif fatura uyarlaması üzerinde kullanıcı girdisiyle yapılan bir gösterimdir. `GET /api/invoice-controls/examples` yalnızca öğretici örnekleri verir; kullanıcı **Kontrolleri çalıştır** dediğinde `POST /api/invoice-controls/analyze` stateless analiz yapar. Bu yol eğitim veya kalıcı kayıt üretmez; precision/recall hesaplamaz (`precision` ve `recall` boştur). “Otomatik onay” ifadesi ödeme yetkisi değildir; arayüzde “bulgu yok” demek de yalnız bu kontrollerin verilen girdide tetiklenmediği anlamına gelir.

Benchmark bölümüne geçince iki ayrı deneyi ayırın:

- **Büyük model deneyi:** SynB2B'nin tamamen sentetik 100.000 işlemi; yayıncının senaryolarla enjekte ettiği 1.500 pozitif etiket. Zaman sıralı 60.000/20.000/20.000 eğitim-kalibrasyon-test ayrımında, kalibrasyonda seçilip dondurulan modelin test sonucu **698 TP, 10 FP, 67 FN, 19.225 TN**; precision **%98,59**, recall **%91,24**. Bu, bu üreticinin test dilimindeki etiketlere uyumdur; gerçek şirket faturalarında hile başarısı değildir. T2 fatura döngüleme senaryosunda yalnız **19/62** pozitif yakalanmış, **43** kaçırılmıştır (recall **%30,65**); ortalama metrik bu zayıflığı gizleyebilir.
- **50 faturalık kural deneyi:** V2, aynı sentetik örneklerin V1 sonuçları görüldükten sonra geliştirildi. V2 sonucu **19 TP, 0 FP, 1 FN** (P=%100, R=%95) olsa da bağımsız veya kör test değildir. Girdiler OCR'dan geçen faturalar değil, oracle yapılandırılmış JSON'dur. Metin katmanı olmayan taranmış PDF örneği OCR ile çözümlenmediği için kaçırılmıştır. Sayfadaki SynB2B işlem inceleyicide **FP** ve **FN** filtreleriyle örnek vakaları açıp tahmin, etiket ve mevcut kanıtı gösterin; sentetik özellikleri gerçek vakaya nedensel açıklama gibi sunmayın.

## 3. Kapanış ve beklenen sorular (yaklaşık 1,5 dakika)

**“Bunu ilk System 1 prototipi olarak sunmak yeterli mi?”** Evet: canlı, açıklanabilir alan kontrollerini ve kısıtlarını göstermek için yeterli. Gerçek şirket veya satış modelini doğrulamak, üretime hazır olduğunu söylemek için yeterli değil.

**“%98,59 / %91,24 gerçek fatura başarısı mı?”** Hayır. Bu değerler SynB2B sentetik üreticisinin ayrılmış test bölümündeki enjekte etiketler içindir; gerçek şirket performansı değildir.

**“50 örnekte %100 precision bağımsız doğrulama mı?”** Hayır. Aynı örnekler V2 geliştirilirken görülmüştü; örnekler sentetik ve JSON alanları hazırdı, OCR kapsam dışıydı.

**“Uzmanımız yok; sıradaki adım ne?”** Hazır yayıncı etiketli sentetik deneyde, özellikle yakın tutarlı tekrarların ayrımını geliştirmek. Adaylar eğitim/kalibrasyonda karşılaştırılır; model/eşik dondurulduktan sonra daha önce değerlendirilmemiş kayıtlarla ölçülür. Bu ilk prototip için kendi uzmanımızın etiket üretmesi gerekmez. Gerçek şirket başarısı iddiası ileride ayrıca yapılacaksa, o veriye ait bağımsız etiket veya doğrulama gerekir. OCR ve System 2 açıklaması ayrı değerlendirilir.

## Kaynaklar

- [Ayrıntılı benchmark raporu ve protokol](LABELED_INVOICE_BENCHMARK.md) · [Proje README](../README.md)
- [SynB2B veri kaydı (Zenodo)](https://zenodo.org/records/21668281) · [Invoice-agent sabit kaynak sürümü](https://github.com/superintelligenceco/invoice-agent/tree/a26a9e8faf88d026ee601208cda48e9062a4de25)
