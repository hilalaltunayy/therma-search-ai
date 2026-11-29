import { describe, expect, it } from "vitest";
import { assertInference, assertPreviewDimensions, toAnalysisResult } from "./inference-wire";
import { syntheticInference } from "./synthetic-fixture";
import { boxToPercent } from "@/lib/detections/utils";

describe("kanonik inference wire ve gösterim dönüşümü", () => {
  it("xyxy → yerel xywh ve oranı korunmuş kare içinde yüzdeye dönüşür", () => {
    const wire = assertInference(syntheticInference());const result = toAnalysisResult(wire);
    const box = boxToPercent(result.frames[0]!.detections[0]!.box, result.media);
    expect(box).toEqual({ left: 10, top: 20, width: 40, height: 60 });
    // 500x500 outer area contains a 500x300 image frame, centered with 100px padding.
    // Overlay is INSIDE that image frame; the outer letterbox is not scaled as image pixels.
    expect(box.left / 100 * 500).toBe(50);
    expect(100 + box.top / 100 * 300).toBe(160);
    expect(result.timing).toEqual({ measured: true, processingMs: 2.5 });
    expect(result.model.version).toBe(wire.metadata.model.version);
  });
  it("EXIF 6/8 için yönlendirilmiş boyut eşleşmesi; yanlış önizlemede kutu çizilmez", () => {
    const wire = syntheticInference();wire.image = { width: 60, height: 100 };wire.metadata.exif_orientation_applied = 6;
    const result = toAnalysisResult(assertInference(wire));
    expect(() => assertPreviewDimensions(result, { width: 60, height: 100 })).not.toThrow();
    expect(() => assertPreviewDimensions(result, { width: 100, height: 60 })).toThrow();
  });
  it.each([NaN, Infinity, -0.1, 1.1])("geçersiz skor reddedilir: %s", score => {
    const wire = syntheticInference();wire.detections[0]!.confidence = score;expect(() => assertInference(wire)).toThrow();
  });
  it("sınıf, geometri, SHA, metadata ve measured alanı yanlışsa durur", () => {
    for (const edit of [
      (v: ReturnType<typeof syntheticInference>) => { v.detections[0]!.bbox_xyxy[2] = 101; },
      (v: ReturnType<typeof syntheticInference>) => { v.metadata.model.sha256 = "wrong"; },
      (v: ReturnType<typeof syntheticInference>) => { v.detections[0]!.class_name = "Car" as "Person"; },
      (v: ReturnType<typeof syntheticInference>) => { v.metadata.timing.processing_ms = NaN; },
      (v: ReturnType<typeof syntheticInference>) => { v.metadata.timing.measured = false as true; },
      (v: ReturnType<typeof syntheticInference>) => { v.image.width = Infinity; },
    ]) { const wire = syntheticInference();edit(wire);expect(() => assertInference(wire)).toThrow(); }
  });
});

// Render the actual overlay component as markup, without a browser/GPU or a new test dependency.
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { DetectionOverlay } from "@/components/workspace/detection-overlay";

describe("gerçek overlay bileşeni (statik render)", () => {
  const props = { showLabels: false, selectedId: null, hoveredId: null, onSelect: () => {}, onHover: () => {}, interactive: true };
  it("wire kutusunu aynı oranlı görüntü frame'i içinde yüzde konumla çizer", () => {
    const result = toAnalysisResult(assertInference(syntheticInference()));
    const markup = renderToStaticMarkup(createElement(DetectionOverlay, { ...props, media: result.media, items: result.frames[0]!.detections.map((d, i) => ({ detection: d, rank: i + 1 })) }));
    expect(markup).toContain("left:10%;top:20%;width:40%;height:60%");
    expect(markup).toContain("Person");expect(markup).toContain("<button");
  });
  it("boş tespitte kutu veya uydurma skor çizmez", () => {
    const markup = renderToStaticMarkup(createElement(DetectionOverlay, { ...props, media: { width: 100, height: 60 }, items: [] }));
    expect(markup).not.toContain("<button");
  });
});
