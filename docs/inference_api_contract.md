# Therma Search AI — kanonik inference API v1

Bu belge frontend/backend için **tek kanonik HTTP sözleşmesidir**. Önceki job/video, camelCase ve HTTP xywh taslağının yerini alır. Uygulama: `src/api/`; adaptör: `src/evaluation/inference.py`; wire tipleri/doğrulama: `web/src/lib/api/contract.ts` ve `inference-wire.ts`. HTTP şeması `/openapi.json`, Swagger `/docs` adresindedir.

## Yüzey ve girdiler

| Yol | İstek | Başarılı yanıt |
|---|---|---|
| `POST /api/v1/detections` | `multipart/form-data`: tek `image`, isteğe bağlı `confidence` | `200` DetectionResponse |
| `GET /api/v1/health` | Gövdesiz | `200` yüklü model kimliği; model yoksa `503` hata zarfı |
| `GET /api/v1/capabilities` | Gövdesiz | `200` limitler, sabit inference ayarları, model kimliği veya null |

Yalnız senkron tek görüntü desteklenir. Video, asenkron işler, polling, iptal/job endpoint'leri ve kalıcı geçmiş yoktur. `/analyses/*` ve `/jobs/*` çalışmaz. JSON alanları **snake_case**'dir.

`image`: dosya uzantısı `.jpg/.jpeg/.png`, MIME `image/jpeg` veya `image/png`, içerikte eşleşen gerçek JPEG/PNG. En fazla **10 MiB = 10,485,760 bayt** ve **25,000,000 piksel** (sınır dahil). Tek kare; APNG/animasyon, WebP, video ve `.pt` kabul edilmez. Boş/bozuk/truncated görüntüler hata verir. Dosya adı sunucu yolu olarak kullanılmaz ve upload saklanmaz. Multipart zarfına 64 KiB ek pay ayrılmıştır; toplam request byte sınırı parser/spool işleminden önce, chunked isteklerde de uygulanır. Duplicate veya `image/confidence` dışı alanlar reddedilir; eski `file/options`, checkpoint yüklemesi, URL veya sunucu dosya yolu desteklenmez.

`confidence`: sonlu sayı, `[0,1]`, varsayılan **0.25**. Açık boş değer veya NaN/Infinity geçersizdir. Servis imgsz=640, NMS IoU=.70, max_det=300 ile mevcut `predict_person()` adaptörünü kullanır. Tek sınıf **Person**, ID **0**. Eşik seçimi bir araştırma benchmark'ı/kalibre olasılık iddiası değildir.

## Koordinatlar ve EXIF

`bbox_xyxy=[x1,y1,x2,y2]`, sol-üst orijin, x sağa/y aşağı; **EXIF uygulanmış, tam çözünürlüklü orijinal görüntü pikselleri**. Normalize/letterbox veya modelin 640×640 tensor koordinatı değildir. Sonlu değerler, `0≤x1<x2≤image.width`, `0≤y1<y2≤image.height` gerekir; kutular sessizce kırpılmaz. ID0/Person dışında çıktı sunulmaz.

Servis `ImageOps.exif_transpose` ile 1–8 yön/ayna bilgisini uygular, sonra RGB'ye dönüştürür. 5–8 yönlerinde en/boy yer değiştirir. `image.width/height` ve kutular bu **aynı yönlendirilmiş piksel düzlemine** aittir. EXIF uygulanmış önizlemeyi destekleyen güncel tarayıcı gerekir (`image-orientation:from-image`); frontend naturalWidth/Height ile API boyutunu karşılaştırır, uyuşmazsa kutu çizimini reddeder. Piksel limitini aşan görüntü tam çözülmeden durdurulur. PNG alpha siyah üzerine birleştirilir; sahne arka planı da siyahtır. L/CMYK gibi desteklenen statik JPEG/PNG modları RGB'ye çevrilir; sıcaklık/radyometrik kalibrasyon veya yeni termal renk haritası uygulanmaz.

Frontend `xyxy→xywh` dönüşümünü yalnız **iç gösterim modeli** için yapar. Mevcut görüntü oranlı frame, dış alanın boşluklarından ayrıdır; yüzde kutular frame'in içinde çizilir. Dış letterbox boşlukları görüntü piksellerine katılmaz; görüntü ve overlay birlikte ölçeklenir. Bu dönüşüm HTTP sözleşmesini değiştirmez.

## Tespit yanıtı

Aşağıdaki değerler **sentetik şema örneğidir; gerçek model sonucu veya ölçüm değildir**:

```json
{
  "schema_version": "1.0",
  "image": {"width": 100, "height": 60},
  "detections": [{"bbox_xyxy": [10.0, 12.0, 50.0, 48.0], "confidence": 0.9, "class_id": 0, "class_name": "Person"}],
  "metadata": {
    "request_id": "example-only",
    "provenance": "model",
    "model": {"name": "yolo11s", "version": "sha256:ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff", "sha256": "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff"},
    "timing": {"processing_ms": 2.5, "measured": true},
    "confidence_threshold": 0.25, "imgsz": 640, "nms_iou": 0.7, "max_det": 300,
    "coordinate_space": "exif_oriented_original_pixels", "exif_orientation_applied": 1
  }
}
```

Tespit yoksa `200`, `detections=[]`; bu hata veya kesin insan yokluğu değildir. Sonuç kutuları model **prediction**'ıdır, ground truth değildir. Confidence kalibre edilmiş insan varlığı olasılığı sayılmaz.

Model SHA256 süreç başlangıcında güvenilen checkpoint baytlarından hesaplanır; yükleme öncesi/sonrası hash eşitliği kontrol edilir. `version="sha256:<hash>"` içerik adresli gerçek sürüm kimliğidir; uydurulmuş run etiketi değildir. Model YOLO11 küçük mimari/Person sınıf sözlüğü açısından denetlenir. Model başlangıçta **süreç başına bir kez** yüklenir; yeniden deneme/otomatik indirme/fake fallback yoktur. Eksik/uygunsuz modelde health ve detection `503`, capabilities.model null kalır. Ayrıntılar sunucu log'undadır; istemciye yerel yol verilmez.

`processing_ms` monotonic saatle ölçülür: model kilidi alındıktan sonra decode/EXIF/RGB, tahmin ve tensor→CPU/sözlük dönüşümünü içerir. Upload, thread/kilit kuyruğu, HTTP JSON encoding ve ağ gecikmesini içermez. CUDA sonuçlarının CPU'ya alınması GPU işini bekler. İlk istek initialization maliyeti içerebilir; benchmark veya FPS garantisi değildir. `request_id` yalnız istek kimliğidir, tracking veya sunucuda kayıtlı job ID değildir.

## Health ve capabilities

Health hazır yanıtı: `schema_version="1.0"`, `status="ok"`, `model_loaded=true`, yukarıdaki `model` nesnesi.

Capabilities: `schema_version="1.0"`, `api_version="v1"`, `provenance="model"`, `model` (veya null), `classes={"0":"Person"}`; `limits={max_image_bytes:10485760,max_image_pixels:25000000,image_mime_types:["image/jpeg","image/png"],video_supported:false}`; `inference={confidence_default:0.25,imgsz:640,nms_iou:0.7,max_det:300,coordinate_space:"exif_oriented_original_pixels",synchronous:true}`.

## Tutarlı hatalar

Uygulamanın 4xx/5xx gövdesi (doğrulama, multipart, CORS retleri dahil):

```json
{"error":{"code":"media_decode_failed","message":"Image could not be decoded.","retryable":false,"details":{}}}
```

| Kod | HTTP | Anlam |
|---|---:|---|
| invalid_request | 400/422 | Parametre, multipart alanı veya CORS isteği geçersiz |
| unsupported_media_type | 415 | Tür/MIME/içerik, uzantı veya animasyon desteklenmiyor |
| file_too_large | 413 | Dosya/zarf byte sınırı aşıldı |
| pixel_limit_exceeded | 413 | Piksel sınırı aşıldı |
| media_decode_failed | 422 | Bozuk görüntü veya geçersiz EXIF |
| not_found / method_not_allowed | 404/405 | Yol/metot desteklenmiyor |
| model_unavailable | 503 | Süreç başlangıcında model yüklenemedi; retryable=true |
| inference_failed / internal_error | 500 | Çıkarım/beklenmeyen sunucu hatası; retryable=true |

Model/servis hataları boş tespit olarak gizlenmez. Request gövdesi, upload byte'ları, filesystem yolları ve exception ayrıntıları yanıta yansıtılmaz. İstemci ağ, timeout, abort ve sözleşme dışı yanıtları ayrı yerel hata kodlarıyla gösterir. Tarayıcı isteğini abort etmek, sunucuda başlamış GPU/CPU hesabını durdurma garantisi değildir.

## Frontend, mock ve bilimsel kapsam

`NEXT_PUBLIC_THERMA_API_MODE=http`, `NEXT_PUBLIC_THERMA_API_URL=http://localhost:8000` gerçek üç-rotalı istemciyi seçer. Varsayılan `mock` tarayıcı içi **DEMO / MOCK DATA** olarak etiketlenir; model yoktur, süre simülasyondur (`measured=false`), dosya gönderilmez. Mock video/WebP ve job simülasyonu yalnız yerel demodur; gerçek API yeteneği değildir. HTTP hatasında mock'a geçilmez.

Tasarımı korumak için `AnalysisResult/Job/BoundingBox` camelCase/xywh tipleri yalnız yerel UI view modelleridir. HTTP adaptörü tek POST yanıtından tamamlanmış yerel kayıt üretir; getJob/getResult/cancelJob ağ çağrısı yapmaz. En fazla sekiz yerel sonuç bellekte tutulur; tarayıcıda kalıcı saklama yoktur. Gerçek API threshold'undan düşük GUI filtresi uygulanmaz. SHA, gerçek skor ve ölçülmüş süre korunur; geçersiz wire yanıtı çizilmez.

HIT-UAV baseline bağımsız saha doğrulaması değildir; WiSARD zaten incelenmiş tanılama verisidir. Servis RGB/WiSARD başarısı, eşik optimizasyonu, konum/rota/sıcaklık veya kurtarma önceliği iddia etmez. Eğitim, Docker ve ONNX bu sürümün dışında kalır. [Yerel çalıştırma ve testler](inference_service.md).
