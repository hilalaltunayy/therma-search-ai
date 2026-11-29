# Frontend ↔ backend sözleşmesi

Tek kanonik HTTP kaynak: **[inference_api_contract.md](inference_api_contract.md)**. Eski asenkron job/video taslağı yürürlükten kaldırıldı; camelCase/xywh HTTP şeması uygulanmaz.

İlk gerçek sürüm senkron `POST /api/v1/detections` (`image`, opsiyonel `confidence=.25`), `GET /api/v1/health` ve `GET /api/v1/capabilities` uçlarından oluşur. JPEG/PNG, 10 MiB, 25 milyon piksel; Person=0; EXIF yönlendirilmiş orijinal piksel `bbox_xyxy`; model SHA256 ve ölçülmüş süre metadata'sı kullanılır. Ayrıntılı şemalar, hata kodları, EXIF ve CORS kararları yalnız kanonik belgede tutulur.

`web/src/lib/api/contract.ts` wire tiplerini ve açıkça ayrılmış yerel UI view modellerini içerir. `inference-wire.ts` wire'ı doğrular ve mevcut tasarımı koruyan yerel xywh/camelCase gösterime çevirir. Yerel `Job` adı sunucuda job servisi bulunduğu anlamına gelmez; HTTP modunda polling/video/job çağrısı yoktur.

DEMO / MOCK servis gerçek HTTP'den ayrı kalır; yapay kutular, video ve job simülasyonu gerçek model yeteneği olarak sunulmaz. HTTP bağlantı hatası mock fallback başlatmaz. [Yerel kurulum](inference_service.md) · [Tasarım sistemi](frontend-design-system.md).
