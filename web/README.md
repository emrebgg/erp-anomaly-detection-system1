# Web arayüzü

Muhasebe fişi denetimi için React arayüzü. Veriyi depo kökündeki `ledger_api/` FastAPI katmanından alır.
Mimari, tasarım kararları ve açık işler: [../GELISTIRICI_NOTLARI.md](../GELISTIRICI_NOTLARI.md).

## Çalıştırma

Tek süreç (derlenmiş arayüz + API), depo kökünden:

```powershell
.\run_web.ps1            # http://127.0.0.1:8000/
.\run_web.ps1 -Rebuild   # arayüzü yeniden derler
```

Geliştirme (anında yenileme), iki terminal:

```powershell
# 1) depo kökünde API
.\.venv\Scripts\python.exe -m uvicorn ledger_api.main:app --reload --port 8000
# 2) web/ içinde arayüz; /api istekleri 8000'e yönlendirilir
npm install
npm run dev              # http://127.0.0.1:5173/
```

## Komutlar

| Komut | İş |
|---|---|
| `npm run dev` | Geliştirme sunucusu |
| `npm run build` | Tip denetimi (`tsc -b`) ve `dist/` derlemesi |
| `npm run lint` | oxlint |
| `npm run smoke` | Çalışan sunucuya karşı gerçek tarayıcıda (Microsoft Edge) tıklama denetimi |

## Yapı

| Yol | İçerik |
|---|---|
| `src/lib/api.ts` | API tipleri ve istek yardımcıları |
| `src/hooks/use-api.ts` | JSON okuma kancası; yenilenirken önceki veriyi tutar |
| `src/context/` | Seçili veri kümesi, denetçi adı, tema |
| `src/components/ui/` | shadcn/ui bileşenleri (CLI ile üretildi; elle düzenlemeyin, `npx shadcn add` kullanın) |
| `src/components/` | Rozetler, tablolar, grafikler, sayfa iskeleti |
| `src/pages/` | Beş sayfa ve fiş detayı |
| `src/index.css` | Tema ve grafik renk belirteçleri |
| `e2e/smoke.cjs` | Tıklama denetimi |
