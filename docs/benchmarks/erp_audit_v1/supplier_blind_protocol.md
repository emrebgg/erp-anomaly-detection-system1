# Ön kayıt · Tedarikçi düzeyi inceleme işaretleri taze kör testi (defterler 941–946)

Yazıldığı an: 16 Aralık 2026. Bu dosya koşudan **önce** commit edilip push edildi. Koşu, bu commit'in kimliğiyle
`python -m erp_audit.benchmark_supplier fresh <commit>` komutuyla bir kez yapılır; komut ikinci koşuyu reddeder.

## Neyi ölçer

Uyarı listesinden ayrı tutulan üç yeni inceleme işareti (`erp_audit/signals_supplier.py`), alıcı bazında:

| Tür | Kural |
|---|---|
| 22/d limitinin hemen altında tekrarlayan alım (`near_limit_cluster`) | Bir tedarikçinin 90 gün içinde, işlem tarihindeki 22/d limitinin %90–%100'ü arasında en az 2 aktif 22/d siparişi |
| Doğrudan teminde tek tedarikçiye yoğunlaşma (`supplier_concentration`) | Bir tedarikçi alıcının aktif 22/d harcamasının en az %10'unu, en az 10 siparişle alıyor |
| Hiç kabul kaydı olmadan ödeme alan tedarikçi (`ghost_supplier`) | Bir tedarikçinin en az 2 tamamlanmış ödemesi var ve hiçbir siparişinde kabul edilmiş muayene-kabul kaydı yok |

Hiçbiri korpustaki bir kuralı tek başına çiğnemez; bu yüzden uyarı değil, inceleme işaretidir ve LLM'e gönderilmez.
Kural motoru kontrolü olan türlerde motor sonucu olduğu gibi eklenir: limit yakınında `direct_22d_limit` (limit
aşılmadığı için bulgu beklenmez), hayalet tedarikçide `acceptance_before_payment`. Yoğunlaşma için motorda kontrol
yoktur; hüküm bağlanmaz.

Eşikler ERP denetim pratiği ve temiz üreteçten seçildi (eğitim defterlerinde en büyük 22/d tedarikçi payı
%2–%3,4; limit yakınında sipariş yok; kabulsüz ödeme alan tedarikçi yok). Eğitim ve geliştirme defterlerinde
(101–108, 501–502) ölçüldü (`supplier_dev.json`): 90 DP / 0 YP / 0 KÇ.

Geliştirmede bulunan ve düzeltilen bir enjeksiyon yan etkisi: yoğunlaşma için başka tedarikçilerin siparişleri
hedefe aktarılınca bazı faturalar hedefin kendi faturalarına benzer çift olup dondurulmuş mükerrer fatura
uyarısında 10 yanlış uyarı üretti. Enjeksiyon artık böyle bir çift oluşturacak siparişi geri verir; geliştirmede
dondurulmuş uyarıların YP/KÇ sayıları enjeksiyon öncesi ve sonrası aynıdır (kabulden önce ödeme DP'si, etiketlenen
hayalet zincir ödemeleri kadar artar).

`detect.py`, `synth.py`, `duplicates.py`, `legal_supplement.py`, `signals.py` değişmedi.

## Dondurulan sistem

| Dosya | SHA-256 |
|---|---|
| `erp_audit/signals_supplier.py` | `49da4875d37d9e79ec8dbf0da60f0fb874ad2a036aea99eb20a21e601972f98b` |
| `erp_audit/synth_supplier.py` | `a0b5050f7cfe166ec78f9afa103347af3a5dd860a8eeac01ae043d735c55178b` |
| `erp_audit/synth.py` | `a1252343fb20e429358908e5a535dfb0f3eac57caa3f313e7021fbbcdb9e1e51` |
| `erp_audit/detect.py` | `639dd440e069439df386d4d9e6de6484b3a9aa6dfb7fc3b963f7adbe8f487804` |
| `erp_audit/benchmark_supplier.py` | `01450f887e597f5c7fb6ca1e7aaabbf50fb184f9a27ccd9b58b97ff420b11d0c` |

## Test seti

- **Defterler:** tohum 941, 942, 943, 944, 945, 946. Daha önce hiç üretilmedi; kodda ve testlerde yalnız `FRESH`
  sabitinde geçiyor.
- **Etiketler:** `synth_supplier.inject`. Defter başına 4 limit yakını küme, 1 yoğunlaşma, 4 hayalet tedarikçi.
  Etiketsiz benzer-normaller: tek limit yakını sipariş (4), 120–200 gün arayla iki limit yakını sipariş (4), %80–%89'a
  çıkarılmış üçlü sipariş (4), yaklaşık %6 paylı tedarikçi (1), kabul kaydı olan yeni tedarikçi (4), tek ödemeli
  kabulsüz yeni tedarikçi (4). Geliştiricinin sentetik tanımıdır.
- **Ölçüler:** tür bazında DP/YP/KÇ, isabet, yakalama; motor durum dağılımı; enjeksiyonsuz defterde işaret sayısı;
  dondurulmuş uyarıların enjeksiyon öncesi ve sonrası skoru.

## Önceden yazılan beklentiler

Başarı iddiası değil; sonuçla karşılaştırılacak tahminler. Tutmazsa öyle raporlanır.

- Üç türde de isabet ve yakalama %100 (24 + 6 + 24 = 54 DP, 0 YP, 0 KÇ).
- Motor: limit yakını kümelerin hepsinde `no_engine_finding`, hayalet tedarikçilerin hepsinde `review_candidate`,
  yoğunlaşmada `no_engine_control`.
- Enjeksiyonsuz defterlerde 0 işaret.
- Dondurulmuş uyarılarda enjeksiyon öncesi/sonrası YP ve KÇ aynı; kabulden önce ödeme DP'si defter başına 16 artar.
  Yoğunlaşma aktarımı bir defterde yine de mükerrer fatura YP'si üretirse olduğu gibi raporlanır.

## Kurallar

1. Tek koşu. Sonuç belgeye, README'ye ve ekrana olduğu gibi yazılır.
2. Koşudan sonra 941–946'ya bakarak kural, eşik, enjeksiyon veya üreteç değiştirilmez.
3. Kural türlerinde yüksek isabet, kuralın kendi tanımına uygun kodlandığını ve benzer-normallerden ayrıldığını
   gösterir; gerçek kurum başarısı değildir. Gerçek defterde meşru büyük tedarikçiler yoğunlaşma işareti alabilir.
4. Bu işaretlerin hiçbiri hukuki karar değildir (`legal_validation: false`, `semantic_validation: false`).
