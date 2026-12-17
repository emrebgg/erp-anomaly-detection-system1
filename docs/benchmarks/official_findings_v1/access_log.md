# Resmî kaynak erişim kaydı · official_findings_v1

Her erişim denemesinin sonucu (başarılı/başarısız) burada. Erişilemeyen kaynak varsayımla doldurulmadı.

| Zaman (UTC) | Kaynak | Yol | Sonuç |
|---|---|---|---|
| 2026-12-17 (koşu başı, saat kaydedilmedi) | sayistay.gov.tr, kik.gov.tr, ekap.kik.gov.tr, mevzuat.gov.tr, resmigazete.gov.tr, gib.gov.tr | Bulut konteyneri (curl) | **Başarısız**: ajan vekil sunucusu `connect_rejected`, HTTP 403 (ağ izin listesinde değil) |
| 2026-12-17 15:19:09–15:19:10 | Aynı 6 ana bilgisayar | Bulut konteyneri (curl, tekrar) | **Başarısız**: aynı 403 `connect_rejected` |
| 2026-12-17 (saat kaydedilmedi) | sayistay.gov.tr/KararlarDaire | Kullanıcının masaüstü uygulamasındaki tarayıcı paneli (site izni verildi) | **Başarılı**: liste `POST /KararlarDaire/DataTablesList` (DataTables formu + CSRF belirteci, İçerik alanı `KararlarDaireAra.WEBKARARMETNI`, en çok 1000 satır) |
| 2026-12-17 (eleme okumaları; dahil edilen 44 kararın kayıtlı alınma zamanları 15:02:12–15:12:03) | sayistay.gov.tr/KararlarDaire/Detay/&lt;Id&gt;/ | Masaüstü tarayıcı paneli | **Başarılı**: 244 karar metni okundu (`div#metin`). Yoğun istek sonrası birkaç dakika `Failed to fetch` / durum 0 / gezinme reddi görüldü (muhtemel hız sınırı); bekleyip 1,5 sn aralıkla devam edildi. Eksik kalan karar yok. |
| — | KİK Kurul kararları (ekap.kik.gov.tr) | Masaüstü tarayıcı paneli | **Denenmedi**. Bulutta engelli. Protokol gereği KİK kararları ihale itirazıdır, ERP kayıt olaylarıyla örtüşmesi beklenmez; örneklem tamamen Sayıştay'dandır. Sonraki sürümde masaüstünden denenmeli. |
| — | mevzuat.gov.tr / resmigazete.gov.tr | — | Bu iş için yeni hüküm metni alınmadı (korpusa ekleme yok). Altın kümedeki kanun/yönetmelik adları kararların kendi metninden okundu; madde metinleri ayrıca doğrulanmadı. |

Her kararın `text_sha256` değeri (boşlukları tek boşluğa indirilmiş `div#metin` metni, UTF-8) ve alınma zamanı
`findings.json` içinde.
