# PR #13 — PR #14 sonrasında main eşitlemesi

29 Kasım 2026. Mevcut `feature/synchronous-inference-api` branch'i, PR #14'ü içeren `main` (`0c1799b4205365154cfc35f9b5756eebe26e2483`) ile birleştirildi. PR #13'ün önceki başı `8232a82e6959837d731f95290b8362dc50be57d6` idi. Çatışma yalnız `README.md` içindeydi; PR #14'ün yeniden tasarlanmış README'si temel alınarak çözüldü. Yeni PR açılmadı ve PR #13 main'e merge edilmedi.

## Koruma denetimi

- Main'deki **14 README varlığının** tamamı (8 SVG ve 6 WebP ekran görüntüsü) byte düzeyinde değişmeden korundu: `git diff origin/main -- assets/readme` boş.
- Türkçe/İngilizce README'lerdeki mevcut Markdown/HTML bağlantılarının tamamının korunduğu, link hedeflerinin çoklu küme karşılaştırmasıyla doğrulandı. Görsel etiketleri aynı sıra ve içerikle korundu.
- Dosya ağacı dışındaki bütün `<details>` blokları main ile byte düzeyinde aynı: notebook fazları, araştırma açıklamaları ve tarihsel sınırlar korundu. Kopyalanabilir dosya ağacına yeni API/requirements/CI yolları eklendi.
- PR #13'ün uygulama, sözleşme, test ve CI içeriği korunmuştur. Eski PR başına karşı `src/`, `web/`, `tests/`, `.github/`, `AGENTS.md`, requirements ve mevcut API dokümanları değiştirilmedi.
- İki dilde aynı görsel düzen içinde backend/API bölümü, uvicorn/Swagger/curl, frontend ortam ayarları, kanonik sözleşme ve test bağlantıları eklendi. Varsayılan DEMO kapsamı ve konsept görsellerin gerçek model sonucu olmadığı bilgisi korundu. Değiştirilmeyen yol haritası görselinin tarihsel PR #14 durumunu yansıttığı açıklandı.

## Yeniden çalıştırılan kontroller

| Komut | Sonuç |
|---|---|
| `.venv/bin/python -m unittest discover -s tests -q` | **158 geçti**, 58.089 saniye |
| `.venv/bin/python -m compileall -q src tests` | Geçti |
| `npm run lint` (`web/`) | Geçti |
| `npm run typecheck` (`web/`) | Geçti |
| `npm test` (`web/`) | **54 geçti**, ayrı sunucu gerektiren 5 live senaryo normal çağrıda skip |
| `NEXT_TELEMETRY_DISABLED=1 npm run build` (`web/`) | Production build geçti |
| `.venv/bin/python tests/run_api_web_integration.py` | Ayrı fake-model FastAPI sunucusuyla **5 canlı HTTP testi geçti** |
| `git diff --check`, `git diff --cached --check` | Geçti |

Mevcut Vitest config yükleyicisinin gelecekteki ESM davranışı için uyarısı başarısızlık değildir. Bu kayıt yerel yürütmelere aittir; GitHub Actions sonucu ayrıca kontrol edilir.

**Gerçek `best.pt` checkpoint'i ile uçtan uca test henüz yapılmadı.** Otomatik API/HTTP doğrulamaları fake model kullanır; gerçek model accuracy/latency/FPS ölçümü değildir. Ağırlık/veri/deney raporu değiştirilmedi, eğitim başlatılmadı. [Gerçek checkpoint ile yerel kontrol](inference_service.md) ve [kanonik sözleşme](inference_api_contract.md) korunmuştur.
