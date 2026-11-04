# Tam tarama için uzman incelemesi

İkinci tur, gerçek şirket faturalarında doğrulanmış hile etiketleri üretmez.
Hazır şablon yeni **sentetik FinRCA** test defterinin bütün operasyonel
ana kayıtlarından örneklenir. Üretimde kullanılacak gerçek defter için aynı
örnekleme tasarımı yeni gerçek kayıtlara ayrıca uygulanmalı, bağımsız uzman
incelemesi ve ayrı test grubu sağlanmalıdır.

## Şablon ve evren

Arayüz: `/karsilastirmalar` → İkinci geliştirme turu → Uzman inceleme şablonu.

Dosya: `outputs/research_phase2_v1/operations/review_template.csv`.
İncelenecek kaynaklar:
`outputs/research_phase2_v1/operations/worlds/finrca_2026102552/full/`.
Fatura, ödeme, banka hareketi ve muhasebe fişi ana kayıtları birbirinden farklı
inceleme birimleridir. `case_id`, tür ve kimliğin JSON kodlamasıdır; muhasebe
fişi tek journal_id altında birden çok satır içerebilir.

Yalnız 13 operasyonel CSV tablosu kanıt olarak kullanılmalıdır. `audit_log.csv`,
benchmark vakaları, `routes.json`, `labels.csv`, temiz kopya, cevap ve mutasyon
günlükleri incelemecilere verilmemelidir. İncelemeciler mümkünse model puanı,
alarm katmanı ve örnekleme ağırlıklarını da görmemelidir; bunlar analist için
dosyada korunur. Model skoruna bakarak etiket verilmez.

## Etiketin anlamı

Her seçilmiş ana kayıt için, önceden kararlaştırılmış kapsamda bağımsız kaynak
belgelerle doğrulanabilen en az bir muhasebe/işlem tutarsızlığı varsa
`annotation=1`; inceleme tamamlanmış ve bu kapsamda tutarsızlık bulunmamışsa
`annotation=0` girilir. İnceleme tamamlanmadıysa alan boş kalır; boş alan 0'a
çevrilmez. Tutarsızlık etiketi kasıt, hile veya hukuki ihlal kararı değildir.

Önce kayıt birimi, tutarsızlık kapsamı, referans belgeler ve tarih kesiti bir
inceleme kılavuzunda sabitlenmelidir. İki uzman bağımsız incelemeli; ayrılıklar
kaydedilmeli ve uzlaşma sonucu nihai etikete dönüştürülmelidir. Bu çalışma
uzmanların yerini almaz ve tamamlanmamış örneğe defter başarısı atfetmez.

Şablonun bir kopyasında yalnız `annotation` sütununu değiştirin. Satır/kimlik,
puan, katman ve örnekleme bilgilerini koruyun. Satır sırası değişebilir;
hiçbir seçilmiş satır veya katman çıkarılamaz.

## Ağırlıklı hesaplama

Her varlık türü × alarm durumu katmanından en çok 100 kayıt, sabit rastgele
tohumla ve yerine koymadan seçilir. Küçük katmanların tamamı alınır.
`N_h` katman büyüklüğü, `n_h` örnek büyüklüğü, dahil edilme olasılığı
`n_h/N_h`, ağırlık `N_h/n_h` olarak saklanır. Alarm durumu, etiket açılmadan
kalibrasyon defterinin bütün skor dağılımından seçilen %5 kesimine dayanır.
Bu, hile olasılığı kalibrasyonu değildir ve yeni defterde %5'i garanti etmez.

Tamamlanmış dosya için:

```powershell
.venv/Scripts/python.exe -m research_phase2.review etiketlenmis-kopya.csv outputs/uzman-tahminleri.json
```

Araç kilitli özgün şablonla kimlikleri ve bütün değişmez alanları karşılaştırır;
eksik, kısmi veya ikili olmayan etiketleri reddeder. Pozitif sayıları
Horvitz–Thompson ağırlıklarıyla, precision ve recall oran tahminleri olarak
hesaplanır. Bunlar nokta tahminidir; dar bir güven aralığı iddiası yoktur.
Alarm verilmemiş örneklerin çıkarılması recall tahminini geçersiz kılar.
Mevcut rapor, bu etiketler henüz bulunmadığından bütün-defter metriklerini
`null` tutar. Sentetik bilinen vakaların yakalanması ayrı değerlendirmedir.
