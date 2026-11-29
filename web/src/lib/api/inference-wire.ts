import { ApiRequestError, type AnalysisResult, type InferenceResponse, type WireModel, type WireCapabilities, type WireHealth } from "./contract";

const record = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);
const finite = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
const unit = (v: unknown): v is number => finite(v) && v >= 0 && v <= 1;
function invalid(): never { throw new ApiRequestError({ code: "invalid_response", message: "Sunucu yanıtı inference v1 sözleşmesine uymuyor.", retryable: false }); }
function model(v: unknown): v is WireModel {
  return record(v) && v.name === "yolo11s" && typeof v.sha256 === "string" && /^[a-f0-9]{64}$/.test(v.sha256) && v.version === `sha256:${v.sha256}`;
}

export function assertInference(v: unknown): InferenceResponse {
  if (!record(v) || v.schema_version !== "1.0" || !record(v.image) || !Array.isArray(v.detections) || !record(v.metadata)) invalid();
  const { width, height } = v.image;
  if (!finite(width) || !finite(height) || !Number.isInteger(width) || !Number.isInteger(height) || width <= 0 || height <= 0 || width * height > 25_000_000) invalid();
  const m = v.metadata;
  if (!model(m.model) || m.provenance !== "model" || typeof m.request_id !== "string" || !m.request_id || !unit(m.confidence_threshold) ||
      m.imgsz !== 640 || m.nms_iou !== 0.7 || m.max_det !== 300 || m.coordinate_space !== "exif_oriented_original_pixels" ||
      !finite(m.exif_orientation_applied) || !Number.isInteger(m.exif_orientation_applied) || m.exif_orientation_applied < 1 || m.exif_orientation_applied > 8 ||
      !record(m.timing) || m.timing.measured !== true || !finite(m.timing.processing_ms) || m.timing.processing_ms < 0 || v.detections.length > 300) invalid();
  for (const d of v.detections) {
    if (!record(d) || d.class_id !== 0 || d.class_name !== "Person" || !unit(d.confidence) || d.confidence < m.confidence_threshold || !Array.isArray(d.bbox_xyxy) || d.bbox_xyxy.length !== 4 || !d.bbox_xyxy.every(finite)) invalid();
    const [x1, y1, x2, y2] = d.bbox_xyxy as [number, number, number, number];
    if (!(x1 >= 0 && y1 >= 0 && x1 < x2 && y1 < y2 && x2 <= width && y2 <= height)) invalid();
  }
  return v as unknown as InferenceResponse;
}

export function assertCapabilities(v: unknown): WireCapabilities {
  if (!record(v) || v.schema_version !== "1.0" || v.api_version !== "v1" || v.provenance !== "model" || (v.model !== null && !model(v.model)) ||
      !record(v.classes) || v.classes["0"] !== "Person" || Object.keys(v.classes).length !== 1 || !record(v.limits) || !record(v.inference)) invalid();
  const l = v.limits, i = v.inference;
  if (l.max_image_bytes !== 10 * 1024 * 1024 || l.max_image_pixels !== 25_000_000 || l.video_supported !== false ||
      !Array.isArray(l.image_mime_types) || l.image_mime_types.length !== 2 || !["image/jpeg", "image/png"].every(t => (l.image_mime_types as unknown[]).includes(t)) ||
      i.confidence_default !== 0.25 || i.imgsz !== 640 || i.nms_iou !== 0.7 || i.max_det !== 300 || i.synchronous !== true || i.coordinate_space !== "exif_oriented_original_pixels") invalid();
  return v as unknown as WireCapabilities;
}
export function assertHealth(v: unknown): WireHealth {
  if (!record(v) || v.schema_version !== "1.0" || v.status !== "ok" || v.model_loaded !== true || !model(v.model)) invalid();
  return v as unknown as WireHealth;
}

/** Only display conversion: preserve original oriented pixels, confidence, SHA and measured time. */
export function toAnalysisResult(v: InferenceResponse): AnalysisResult {
  return {
    jobId: v.metadata.request_id, provenance: "model", model: { ...v.metadata.model, classes: [{ id: 0, name: "Person" }] },
    media: { kind: "image", ...v.image },
    frames: [{ frameIndex: 0, timestampMs: 0, detections: v.detections.map((d, i) => ({
      id: `${v.metadata.request_id}:${i}`, classId: d.class_id, className: d.class_name, confidence: d.confidence,
      box: { x: d.bbox_xyxy[0], y: d.bbox_xyxy[1], width: d.bbox_xyxy[2] - d.bbox_xyxy[0], height: d.bbox_xyxy[3] - d.bbox_xyxy[1] },
    })) }],
    minConfidenceApplied: v.metadata.confidence_threshold, frameStride: 1,
    timing: { processingMs: v.metadata.timing.processing_ms, measured: true }, createdAt: new Date().toISOString(),
  };
}

/** A browser with different EXIF decoding must not paint apparently valid but displaced boxes. */
export function assertPreviewDimensions(result: AnalysisResult, preview: { width: number; height: number }): void {
  if (result.media.width !== preview.width || result.media.height !== preview.height) {
    throw new ApiRequestError({ code: "invalid_response", message: "Önizleme ile API görüntü boyutu uyuşmuyor (EXIF/yön bilgisi). Kutular gösterilmedi.", retryable: false });
  }
}
