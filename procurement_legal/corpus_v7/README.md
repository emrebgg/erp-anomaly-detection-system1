# V7 komisyon kaynakları

V6 kaynak dosyaları ve hükümleri aynen korunur. Yeni iki kart: m.6/1–2 kuruluş (22.07.2005; önce duyurulan işler için geçiş koşulu) ve m.7(b) fiilî katılım (01.01.2003). 2005 değişikliği, özgün 2002 nüshası ve arşiv dizini 06.11.2026 tarihinde alındı. Güncel konsolide seçili metnin son gözlemi 01.11.2026 olarak kalır. 25 belge / 51 seçili parça; bütün yönetmelik veya hukuk doğruluğu iddiası yok.

Aşağıdaki V6 notları önceki kartların tarihsel kapsamını açıklar; m.2/24 kartı yeni komisyon maddelerini içerecek biçimde genişletilmemiştir.

# Sabitlenmiş resmî mevzuat kanıtları

Kaynak kontrol tarihi hükme göre ayrıdır: mevcut hükümler **1 Kasım 2026**, yeni 5018 m.33/1 zinciri **3 Kasım 2026**. `registry.json` tam URL, indirilen dosyanın SHA-256 özeti, alıntı konumu, doğrulanan fıkra kapsamı ve tarih aralıklarını tutar. Sicilin özeti `../corpus.py` içinde ayrıca sabitlenmiştir. Git satır sonu dönüşümü bu klasör için kapatılmıştır.

`.gz` uzantılı JSON/HTML dosyaları disk için sıkıştırılmıştır; `document_sha256` sıkıştırma açıldıktan sonraki asıl HTTP yanıtının baytlarını tanımlar. DOCX/PDF/ZIP dosyaları indirilen biçimiyle saklanır. ZIP içindeki seçili DOCX'in özeti de ayrıca kontrol edilir. DOCX alıntıları paragraf konumunda birebir karşılaştırılır; GİB yanıtında kanun numarası, madde kimliği ve etkinlik alanı da denetlenir.

Bu özetler resmî elektronik imza veya hukuki uygunluk belgesi değildir. Sicilde listelenmeyen dönem/hüküm, kaynak doğrulama tarihinden sonraki işlem, çelişkili aralık veya değişmiş dosya doğrulanmış sayılmaz.

- `TR-4734-5`: yalnız m.5/3 ve m.69 başlangıç delili.
- `TR-DT-14`: Doğrudan Temin Tebliği m.14/3-5; m.22 başlangıç delili.
- `TR-DT-4`: aynı Tebliğin yalnız m.4/2 fıkrası.
- `TR-LIMIT-22D`: 2025/1 ve 2026/1 tebliğlerinin 22/d tutarları ile m.5 başlangıçları.
- GİB VUK 230: yalnız bent 1–3; TBMM 2365 m.34/99 ile 01.01.1981 başlangıcı. Sevk irsaliyesi bendi kapsam dışı.
- 5018 m.33/1: UYAP güncel metni, TBMM özgün metni ve 5436 m.10(a)/9 ile m.18(f) delilleri; 01.01.2006–03.11.2026. Önceki HMB kopyaları tarihsel destek olarak korunur. Bütün kanun doğrulanmış değildir.
- KİK mal kabul yönetmeliği: yalnız m.2/24/30; özgün ZIP ve eski Word dosyası, seçili UTF-16 metin parçaları. Doğrudan temine otomatik uygulanmaz.
- KİK Genel Tebliği güncel ZIP'i: m.22'nin 01.02.2024 tarihinde kaldırıldığına ilişkin delil.
- EKAP SSS: yalnız KDV hariç veri girişi için teknik açıklama. Bu sayfanın eski parasal tutarları kullanılmaz.

Çevrimdışı kontrol: `python -m research_tools.check_procurement_sources`.
Resmî URL'lerden yeniden indirme ve karşılaştırma: `python -m research_tools.check_procurement_sources --download`.
İkinci komut dosyaları yalnız `output/legal-research/recheck/` altına yazar; paketi veya tarih aralıklarını otomatik değiştirmez. Metin/yürürlük farkı incelendikten sonra derleme aracı ve sabit sicil özeti güncellenmelidir.

V3 toplamı 16 dosya/23 metin parçasıdır. PDF parçası özgün sayfada pypdf 6.10.0 ile; eski Word parçası özgün dosyanın UTF-16 akışında karşılaştırılır. Seçili eski Word hükümleri ayrıca Word ile açılarak gözden geçirildi. [V3 kapsamı](../../docs/PROCUREMENT_LEGAL_V3.md).

V5 toplamı 20 belge / 31 alıntıdır. Yeni seçili hüküm zinciri ve korunan arşivler için [V5 incelemesi](../../docs/PROCUREMENT_BUDGET_V5.md).

V6: 22 belge / 40 alıntı. Yalnız 5018 m.71/1 ve 71/2(a),(b), 5628 m.4/m.6 ve TBMM 04.05.2007/26512 yayım deliliyle eklendi. Tahsil, ceza ve diğer bentler desteklenmez. Eski V5 korpusu ve motor arşivi değişmeden korunur.
