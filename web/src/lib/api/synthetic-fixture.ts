/** Synthetic schema fixture only. These values are not real model detections/performance. */
import type { InferenceResponse, WireCapabilities } from "./contract";
export function syntheticInference(): InferenceResponse {
  return { schema_version: "1.0", image: { width: 100, height: 60 }, detections: [{ bbox_xyxy: [10, 12, 50, 48], confidence: 0.9, class_id: 0, class_name: "Person" }],
    metadata: { request_id: "synthetic-only", provenance: "model", model: { name: "yolo11s", sha256: "f".repeat(64), version: `sha256:${"f".repeat(64)}` },
      timing: { processing_ms: 2.5, measured: true }, confidence_threshold: 0.25, imgsz: 640, nms_iou: 0.7, max_det: 300,
      coordinate_space: "exif_oriented_original_pixels", exif_orientation_applied: 1 } };
}
export function syntheticCapabilities(): WireCapabilities {
  return { schema_version: "1.0", api_version: "v1", provenance: "model", model: syntheticInference().metadata.model, classes: { "0": "Person" },
    limits: { max_image_bytes: 10 * 1024 * 1024, max_image_pixels: 25_000_000, image_mime_types: ["image/jpeg", "image/png"], video_supported: false },
    inference: { confidence_default: 0.25, imgsz: 640, nms_iou: 0.7, max_det: 300, coordinate_space: "exif_oriented_original_pixels", synchronous: true } };
}
