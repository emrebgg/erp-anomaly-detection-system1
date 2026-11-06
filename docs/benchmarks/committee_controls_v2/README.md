# Komisyon kontrolü kanıtları V2

Güncel dağıtım sonucu `release.json`, test kapsamı `test-reconciliation.json` içindedir. `validation-snapshot.json`, geniş koşu henüz sürerken oluşturulmuş önceki anlık kayıttır; değiştirilmedi.

İlk adayın 1.379 testlik koşusunda 1.378 test geçti; süreç başında yüklenmiş eski 13-örnek beklentisi başarısız oldu. Güncel 14-örnek testi ayrıca geçti. Düzeltilmiş üretim kodunda 89 odak test geçti; nihai kodda tek temiz geniş koşu iddiası yoktur.

Son adaya ait iki API ve bir ekran üretimi gerçektir. Önceki adayın iki yanıtı V1 dizininde korunur. Atıf/biçim geçişi, bağımsız anlam veya hukuk doğruluğu değildir.

Manifestteki dosyalar değişmeden korunur; yeni kabul ve dağıtım kayıtları eklenmiştir. Kullanıcı verisinin kendisi bu dizinde yoktur; yalnız yükseltme eşitliği sonucu vardır. Genel proje hedefi aktiftir.
