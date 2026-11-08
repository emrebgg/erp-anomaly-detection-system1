# Cerno · Arayüz

React 19 + TypeScript + Vite + Tailwind CSS v4. Derleme çıktısı `web/dist` klasörüne yazılır ve yerel FastAPI sunucusu (`procurement_desktop/app.py`) tarafından sunulur.

## Geliştirme

```bash
cd web
npm install
npm run dev                      # http://127.0.0.1:5173, /api → http://127.0.0.1:8780
API_TARGET=http://127.0.0.1:8781 npm run dev   # farklı porttaki sunucu için
```

Sunucu, yazma isteklerinde `Origin` ile `Host` başlıklarının eşleşmesini ister; bu yüzden Vite proxy `changeOrigin: false` ile çalışır. CORS yoktur.

Yalnız geliştirme sunucusunda `/_ui` adresinde bileşen vitrini açılır.

## Komutlar

| Komut | Açıklama |
|---|---|
| `npm run build` | Tip denetimi + üretim derlemesi (`web/dist`) |
| `npm run typecheck` | TypeScript denetimi |
| `npm run lint` | ESLint |
| `npm test` | Birim testleri (Vitest) |
| `npm run e2e` | Çalışan uygulamaya karşı uçtan uca duman testi (`BASE` ile adres verilebilir) |
| `npm run licenses` | `licenses/web` lisanslarını ve `manifest.json` içindeki `web/`, `licenses/web/` özetlerini yeniler |

Yeni derlemeden sonra `index.html` değiştiği için uygulamanın `build_id` değeri de değişir: önce `Durdur.cmd`, sonra `Baslat.cmd`.

## Yapı

```
src/
  app/            yönlendirici, hata ekranı
  components/ui/  temel bileşenler (buton, kart, diyalog, menü…)
  components/shell/ kenar çubuğu, üst çubuk, komut paleti, tur
  features/       ekranlar (home, review, cases, evaluation, legislation, help, export)
  lib/            API istemcisi ve tipler, tablo şemaları, doğrulama, biçimlendirme, kısayollar
  stores/         zustand durumları (tercihler, çalışma alanı, eylemler)
  styles/         tasarım token'ları (Graphite & Brass), açık/koyu tema
```

- Tablo sütunları ve enum'lar `src/lib/schema.ts` içinde, sunucunun pydantic modelleriyle birebir tutulur.
- Statik dosyalar yalnız `/assets/` altından sunulur; kök dizine dosya koymayın.
- Fontlar ve kütüphaneler pakete gömülüdür; uygulama çevrimdışı çalışır, CDN kullanılmaz.
