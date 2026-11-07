# Geniş RAG v2 regresyonu

94 satın alma test dosyasındaki 1.559 test, 42 dakika 50 saniyede geçti. İlk koşu, artık v7 olan kapsam bilgisini v6 bekleyen eski testte durdu: 159 geçti, 1 başarısız oldu. Beklenti a0b6ae1 commitinde düzeltildi; asıl kapsam veya kaynakları gevşeten ürün değişikliği yapılmadı. Sonraki tam koşu burada korunur.

Koşu, 1.20.0 taban hesaplama/RAG uygulamasıyla başladı. Koşu sürerken d6c5ade bağımsız kaynak araması makbuzunu ve açılış kontrolünü güçlendirdi. Hesaplama motoru, RAG politikaları ve arama algoritması dosyaları değişmedi; motor kimliği aynı kaldı. Bu son yamanın 53 ilgili testi ve ek üç açılış/kimlik testi ayrı kaydedildi; bu sayılar örtüşür. Dolayısıyla bu kayıt, bütün son dosyalarla baştan başlatılmış tek nihai tam koşu iddiası değildir. Yamanın yeni paket ve gerçek tarayıcı kanıtı ayrı `procurement_rag_normalizer_receipt_v1` klasöründedir.

İki araştırma/tekrar araç grubunun ayrıca geçen dokuz testi bu geniş dosya seçiminin dışındadır. Gerçek model yanıtları bu birim testlerinden değil, `procurement_rag_v2_acceptance_v1` altındaki yedi gerçek Ollama makbuzundan gelir. Test sayıları hukuki doğruluk, gerçek kurum başarımı veya uzman onayı değildir.
