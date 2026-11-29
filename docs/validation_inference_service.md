# Senkron inference servisi — çalıştırılmış doğrulamalar

29 Kasım 2026: gerçek checkpoint veya veri seti bu ortamda mevcut değildi. Gerçek YOLO11s çıkarımı, CUDA uygunluğu, model accuracy/FPS veya gerçek kullanıcı görüntüsünde başarı ölçülmedi. Araştırma notebook'ları, veri setleri, checkpoint'ler, splitler ve önceki deney raporları değiştirilmedi. Docker/ONNX uygulanmadı.

## Önce bulunan mimari çelişkiler

Eski frontend taslağı `/analyses/image|video` + `/jobs` asenkron yüzeyi, `file/options`, camelCase ve piksel xywh bekliyordu; Python adaptörü snake_case `image/detections` ve piksel xyxy üretiyordu. Frontend limitleri 20 MiB/WebP/video iken gerçek sürüm 10 MiB/JPEG/PNG ve tek senkron görüntüdür. `docs/inference_api_contract.md` tek kanonik kaynak yapıldı, eski belge yönlendirme notuna çevrildi. Yerel UI view modeli korunup HTTP sınırında açık dönüşüm yapıldı; HTTP modunda server job/video çağrısı yoktur.

## Gerçekten çalıştırılan kontroller

| Komut | Sonuç |
|---|---|
| `.venv/bin/python -m unittest discover -s tests -q` | **158 geçti**; yeni API sınıfı 14 test; mevcut 144 test korundu |
| `.venv/bin/python -m compileall -q src tests` | Geçti |
| `npm ci` (`web/`) | Geçti; lockfile değişmedi |
| `npm run lint` | Geçti |
| `npm run typecheck` | Geçti |
| `npm test` | **54 geçti**; ayrı sunucu isteyen 5 live senaryo normal çağrıda açıkça skip |
| `npm run build` | Production build geçti |
| `.venv/bin/python tests/run_api_web_integration.py` | **5 live HTTP testi geçti**; çalışan Uvicorn/FastAPI + fake model → gerçek TS HTTP istemcisi |
| `git diff --check` | Geçti |

Backend testleri `create_app(..., model_loader=FakeDetector)` kullanır. Model dosyası gerçek `.pt` değildir; küçük, açıkça sentetik byte fixture'ıdır. SHA256 ve işlem süresi servis koduyla ölçülür, fakat bu **gerçek model performansı değildir**. Fake loader yalnız test tarafından enjekte edilir; production factory'de otomatik fake fallback/env modu yoktur. Uygulamanın gerçek loader yolu mevcut `load_person_detector` ve `predict_person` işlevlerini kullanır.

Kapsanan davranışlar: süreç başına tek yükleme ve sabit byte hash'i, eksik/yanlış model readiness 503, doğru/boş/bozuk model çıktıları, confidence ve sınıf doğrulaması, xyxy sınırları, 10 MiB sınırı ve chunked/zarf limiti, 25M piksel sınırı (sınır dahil), MIME/içerik/uzantı, bozuk/truncated dosya, duplicate/ekstra alanlar, `.pt` ve sunucu yolu reddi, EXIF1–8 (ayna/rotasyon), alpha-siyah/RGB dönüşümü, thread-safe tek predictor, sağlık/yetenek/OpenAPI yüzeyi ve CORS.

Frontend testleri: gerçek wire doğrulaması, xyxy→yerel xywh→görüntü-frame yüzdeleri, dış letterbox boşluğunun ayrı tutulması, gerçek overlay bileşeninin statik render'ında konum/skor/boş kutu davranışı, EXIF önizleme boyut uyumsuzluğunda durma, hash/timing koruma, geçersiz yanıt reddi, timeout/önceden abort, HTTP'de video reddi ve mock ayrımı. Live testler ayrı loopback soketinde gerçek multipart/JSON alışverişini, EXIF6 boyutlarını, boş sonucu, hata zarfını ve CORS'u doğrular; Uvicorn süreci sonunda kapatılır. Tarayıcıda görsel/piksel incelemesi yapılmadı; gerçek checkpoint + tarayıcı kontrol adımları çalıştırma belgesindedir.

Ortam: Python3.12; FastAPI0.165.0, Starlette1.10.0, Pydantic2.14.4, Uvicorn0.55.0, python-multipart0.0.34, httpx0.29.0, Pillow12.3.0; Node24.22.1, Next16.4.6, Vitest5.1.1. Vitest mevcut CommonJS/ESM config yükleyicisi için gelecek sürüme yönelik uyarı verdi; testler geçti. Beklenen red senaryolarındaki sunucu log traceback'leri test başarısızlığı değildir.

`.github/workflows/inference-tests.yml`, aynı Python/web/live-fake kontrollerini PR/main için çalıştırır; gerçek checkpoint/torch veya veri indirmez. Buradaki başarı kayıtları yerel yürütmelerdir; GitHub Actions sonucunun yerine geçmez.

## Değişiklik kapsamı

- `src/api/{app,images,schemas}.py` ve paket başlangıcı; mevcut araştırma inference adaptörü yeniden kullanılır.
- `web/src/lib/api/`: kanonik wire tipleri/guards, senkron HTTP adaptörü, ayrı mock yetenekleri ve test fixture'ları; state/preview/overlay kullanımında iptal ve boyut korumaları.
- Mevcut workspace bileşenlerinde tasarım teması/CSS değişmeden limit/status metni, EXIF görüntüleme ve kısaltılmış SHA tooltip'i; gerçek skorlar mevcut overlay ile çizilir.
- Kanonik/yönlendirme belgeleri, README güncel durum/kurulum, AGENTS kanonik bağlantısı ve test kurulum komutu; ayrı API/inference/test requirements dosyaları.
- API sözleşme testleri, live runner/fake server ve CI workflow.

[Gerçek checkpoint ile yerel çalıştırma](inference_service.md) · [Kanonik sözleşme](inference_api_contract.md).
