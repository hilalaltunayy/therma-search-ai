# Gerçek tek görüntü inference servisini yerelde çalıştırma

Kanonik [HTTP sözleşmesi](inference_api_contract.md). Model/veri indirme, eğitim, Docker ve ONNX dönüşümü bu uygulamada yoktur. API/istemci testleri fake modelle yapılır; gerçek checkpoint bu geliştirme ortamında bulunmadığından gerçek YOLO11s uçtan uca başarı iddiası yapılmaz.

## Checkpoint ve Python kurulumu

Python 3.10+ kullanın. Güvendiğiniz gerçek HIT-UAV **tek Person YOLO11s** checkpoint'ini Drive'daki `run_yolo11s_20261120T151540Z_78fb2af9/best.pt` konumundan kendi bilgisayarınıza, örneğin `weights/best.pt` yoluna önceden kopyalayın. Dosyayı Git'e eklemeyin. Backend otomatik ağırlık indirmez; kullanıcı upload'undan checkpoint veya sunucu yolu almaz.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-inference.txt
export THERMA_CHECKPOINT="$PWD/weights/best.pt"
export THERMA_DEVICE=cpu
export THERMA_CORS_ORIGINS=http://localhost:3000
uvicorn src.api.app:create_app --factory --host 127.0.0.1 --port 8000 --workers 1
```

Windows PowerShell: `.venv\Scripts\Activate.ps1`; değişkenler `$env:THERMA_CHECKPOINT="C:\trusted\best.pt"`, `$env:THERMA_DEVICE="cpu"`, `$env:THERMA_CORS_ORIGINS="http://localhost:3000"`; aynı uvicorn komutunu proje kökünde çalıştırın.

CPU varsayılandır. CUDA kullanmak için önce makinenizle uyumlu PyTorch/torchvision CUDA kurulumunu yapıp `THERMA_DEVICE=0` seçin. Model her süreçte ayrı yüklenir; başlangıç için **tek worker** kullanın. Modelin kendisi kilitle seri çalışır; yükleme her istekte tekrarlanmaz. Yerel prototip kimlik doğrulaması içermez; CORS kimlik doğrulaması değildir.

Model bir kez yüklenirken checkpoint hash'i, Person sözlüğü ve YOLO11 küçük model mimarisi kontrol edilir. Eksik/uygunsuz dosyada sunucu tanılama için açılabilir; `/health` 503, `/capabilities` model:null ve inference 503 olur. Gerçek model olmadan fake sonuç dönmez. Diskte checkpoint değiştirildiğinde süreç yeniden başlatılmalıdır; yüklenmiş model kimliği başlangıçta yakalanan SHA'dır.

Swagger: **http://localhost:8000/docs** · OpenAPI: http://localhost:8000/openapi.json

```bash
curl http://localhost:8000/api/v1/health
curl http://localhost:8000/api/v1/capabilities
curl --fail-with-body http://localhost:8000/api/v1/detections \
  -F 'image=@/absolute/path/thermal.png;type=image/png' \
  -F 'confidence=0.25'
```

PowerShell'de `curl` alias'ı yerine `curl.exe` kullanın. Gönderilen görüntü JPEG/PNG, en fazla 10 MiB/25M piksel olmalıdır. `detections=[]` geçerli başarıdır; doğrulanmış insan yokluğu anlamına gelmez. HTTP zarfında yerel dosya yolu değil SHA/model kimliği bulunur.

## Frontend

Ayrı terminalde:

```bash
cd web
npm ci
cp .env.example .env.local
```

`web/.env.local`:

```dotenv
NEXT_PUBLIC_THERMA_API_MODE=http
NEXT_PUBLIC_THERMA_API_URL=http://localhost:8000
```

Ardından `npm run dev`; **http://localhost:3000** açın. NEXT_PUBLIC değişkenleri değişince Next.js'i yeniden başlatın (production build için yeniden build gerekir). `127.0.0.1:3000` gibi başka origin kullanıyorsanız bunu `THERMA_CORS_ORIGINS` içine virgülle ekleyin ve backend'i yeniden başlatın. Wildcard origin kullanılmaz.

Görüntüyü seçin, analizi başlatın. Gerçek kutu ve skorlar mevcut tasarımda görünür; ayrıntılar SHA256 ve ölçülmüş süreyi korur. Tarayıcı ağ panelinde health/capabilities ve **tek POST /detections** görmelisiniz; server jobs/polling/video yoktur. DEMO moduna dönmek için `NEXT_PUBLIC_THERMA_API_MODE=mock` seçip Next'i yeniden başlatın; dosya sunucuya gönderilmez, yapay sonuçlar DEMO etiketi taşır.

## Kendi gerçek checkpoint'inizle uçtan uca kontrol

1. Health'teki SHA'yı yerel dosya ile karşılaştırın: `python -c "from src.data.audit import file_digest; from pathlib import Path; print(file_digest(Path('weights/best.pt')))"`.
2. Yukarıdaki curl ile küçük bir termal görüntü gönderin. Dönen image boyutları EXIF uygulanmış orijinal boyutla aynı olmalı; kutular xyxy piksel sınırlarında olmalı.
3. Aynı görüntüyü web'de analiz edin. Görünüm genişliğini değiştirip kutuların görüntüyle ölçeklendiğini ve boşluklara kaymadığını kontrol edin. EXIF 6/8 yönlü JPEG/PNG'de boyutlar yer değiştirir; uyuşmayan tarayıcı önizlemesinde kutu çizimi durur.
4. Eşiği .95 gibi yüksek bir değere curl ile göndermek boş tespit üretebilir; bu deterministik bir başarı beklentisi değildir. Boş liste arayüzde hata sayılmamalıdır.
5. Büyük, bozuk, video/WebP ve geçersiz confidence girdilerinde tutarlı hata zarfını kontrol edin. Ağırlığı geçici farklı bir konuma taşıyıp servisi yeniden başlatmak readiness 503 vermelidir; eski dosyayı değiştirmeyin.

Bu kontrollerin gerçek sonuçlarını yerelde siz çalıştırınca değerlendirebilirsiniz; burada gerçek model performansı ölçülmedi.

## CI / fake model doğrulaması

```bash
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -q
python -m compileall -q src tests
cd web
npm ci
npm run lint
npm run typecheck
npm test
npm run build
cd ..
python tests/run_api_web_integration.py
```

Son komut loopback üzerinde ayrı bir Uvicorn/FastAPI süreci ve **yalnız test fixture'ındaki fake model** ile gerçek TypeScript HTTP istemcisini çalıştırır; test bitince süreci kapatır. Gerçek checkpoint/torch indirmez. `tests/serve_fake_inference.py` üretim için kullanılmaz. Normal `npm test` bu beş live senaryoyu, sunucu URL'si yoksa açıkça skip eder; runner ile ayrıca çalıştırılır. Backend API testleri EXIF1–8, gerçek byte/piksel sınırları, MIME/içerik, boş tespit, tek yükleme, eşzamanlı model kilidi, CORS ve hata şemalarını denetler. [Çalıştırılmış kontroller](validation_inference_service.md).

Sonraki ayrı çalışmalar: Docker paketleme, ONNX dönüşümü/doğruluğu/latency kıyası, deployment/auth/rate-limit politikası. Bu PR bunları uygulamaz ve mevcut araştırma protokolünü/checkpoint'leri değiştirmez.
