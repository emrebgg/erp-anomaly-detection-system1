# Hoca sunumu · demo akışı (19.12.2026)

Slayt yok; her şey uygulamada gösterilir. Yaklaşık 15–20 dakika.

## Hazırlık (sunumdan 5 dk önce)

1. `Baslat.cmd` ile uygulamayı aç (API 8780 + arayüz). Açılış penceresinde **Başlayalım**, tur balonunda **Turu geç**.
2. Sol menüden **ERP denetimi** sayfasını aç.
3. İnternet gerekmez; veriler bu bilgisayarda.

## 1 · Problem (1 dk, sözlü)

Kamu satın almasında aynı fatura iki kez ödenebiliyor, ödenen tutar faturayı aşabiliyor, kabul yapılmadan ödeme
çıkabiliyor, alımlar 22/d limitinin altına bölünebiliyor. Denetçi bunu binlerce kayıtta elle arıyor. Sistem bütün
defteri tarar, her uyarıyı kayıtlarla ve işlem tarihinde geçerli mevzuat hükmüyle gösterir; hüküm vermez.

## 2 · Canlı tarama (4 dk)

- **Örnek hastane defteri → Hastane 1 · defter 901 → Defteri tara.** Yaklaşık 5 sn.
- Yeşil kutu: "95 gerçek anomali yakalandı, 0 yanlış uyarı". Üstteki sayılar: fatura, uyarı, isabet, yakalama.
- Tür kartları: yedi anomali türü, her birinde tutar ve isabet/yakalama.
- **Tutulan adaylar** satırı: kural adayı olup kural motorunun teyit etmediği kayıtlar uyarı olmaz. Sistem
  her şüpheliyi uyarıya çevirmiyor.
- **Tedarikçi bazlı risk** tablosu: uyarılar tedarikçide toplanıyor; satıra tıklayınca liste süzülür.
- Uyarı listesinden bir **Mükerrer fatura** ve bir **Kabulden önce ödeme** aç. Göster:
  - rozetler: "Kural motoru teyit etti" / "Model adayı", "Hukuki hüküm verilmedi";
  - ilgili kayıtlar (fatura, ödeme, kabul);
  - mevzuat bağlantısı ve geçerlilik tarihi;
  - alternatif açıklamalar ve eksik bilgi.
- İstenirse **Rapor / Excel** çıktısı ve denetçi kararı alanı.

## 3 · Ne kadar doğru? (6 dk) — sayfanın altı, "Ölçüm kayıtları"

**Özet: güncel sistem ne kadar doğru?** tablosu tek başına yeter. Satır satır:

| Tür | Söylenecek |
|---|---|
| Fazla ödeme, kabulden önce ödeme | Gerçek şirket SAP logu (BPI 2019, 228 bin fatura) üzerine 300'er anomali eklendi: 300/300, 0 yanlış uyarı. |
| Mükerrer fatura | Üç ABD belediyesinin gerçek ödeme defteri (Fulton, Montgomery, College Station; toplam ~900 bin fatura): eklenen mükerrerlerin %82–84'ü yakalanıyor. **Zayıf yan:** defterin kendi model uyarılarının çoğu gerçek mükerrer değil (okunan örnekte %8–22). |
| Bölünmüş alım, 22/d, belge türleri | Sentetik kör testte %100. Açık gerçek veride bu alanlar (alım yöntemi, 22/d belgesi) olmadığı için gerçek veride ölçülemedi. |

Yöntem vurgusu (hocanın en çok soracağı yer):
- Her ölçümün kuralı, tohumu ve başarı ölçütü **koşudan önce git'e yazıldı** (ön kayıt); sonuçtan sonra ayar yok.
- Tutmayan değişiklik varsayılan yapılmadı: eşleştirici v3 daha isabetliydi ama ön kayıtlı ölçütlerin çoğunu
  kaçırdı, sistem v2'de kaldı. Bunu açıkça göstermek bilimsel dürüstlüğün kanıtı.
- Gerçek uyarı örneklerini yazılı ölçütle Claude okudu; insan denetçi değil. Bu bir sınır.

Altındaki kartlar ayrıntı içindir: BPI kartı, eşleştirici v2 kartı (aşırı uyarı %96 azaldı), güncel kör test (v8).
**Geliştirme geçmişi** katlanır bölümü: önceki bütün koşular ve başarısız denemeler, yayımlandığı gibi.

## 4 · Sınırlar ve sonraki adım (2 dk)

- Mükerrer faturada gerçek veride isabet düşük: Türk e-fatura kimliği (ETTN) olan bir defterle çözülür.
- Kural türleri gerçek kurum verisinde ölçülemedi; açık Türk kurum defteri yok.
- Sistem hukuki hüküm vermez; inceleme adayı üretir.

## Olası sorular

- **"Neden sentetik veri?"** Etiketli gerçek denetim defteri kamuya açık değil. Bu yüzden iki katman var:
  sentetik kör test, kuralların doğru kodlandığını ölçer; gerçek arka plan üzerine eklenen anomaliler ise gerçek
  verinin gürültüsünde yakalamayı ölçer.
- **"%100 şüpheli değil mi?"** Kural türlerinde evet, beklenen: kural doğru kodlanmışsa tanımı gereği bulur.
  Zor olan mükerrer fatura, orada %100 yok ve bunu söylüyoruz.
- **"Yanlış uyarıyı nasıl önlüyorsunuz?"** Kural adayı, mevzuat motoru kendi kayıtları üzerinde teyit etmeden
  uyarı olmaz. Mükerrerde v2 numara kapısı aşırı uyarıyı %96 azalttı.
