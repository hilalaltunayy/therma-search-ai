/** Executed by tests/run_api_web_integration.py ONLY against an explicitly fake local model. */
import { describe, expect, it } from "vitest";
import { createHttpAnalysisService } from "./http-client";
import { assertPreviewDimensions } from "./inference-wire";
import { boxToPercent } from "@/lib/detections/utils";

const base = process.env.INFERENCE_TEST_URL;
const suite = base ? describe : describe.skip;
suite("FastAPI + SYNTHETIC model → actual TS HTTP client integration", () => {
  const service = createHttpAnalysisService({ baseUrl: base ?? "" });
  const file = (exif = false) => new File([Buffer.from(process.env[exif ? "INFERENCE_TEST_EXIF" : "INFERENCE_TEST_PNG"] ?? "", "base64")], "synthetic.png", { type: "image/png" });
  it("health/capabilities are parsed, real byte hash metadata is retained", async () => {
    expect((await service.getHealth()).modelLoaded).toBe(true);
    const caps = await service.getCapabilities();expect(caps.model?.sha256).toMatch(/^[a-f0-9]{64}$/);
    expect(caps.limits.maxImageBytes).toBe(10 * 1024 * 1024);expect(caps.limits.videoMimeTypes).toEqual([]);
  });
  it("multipart upload yields exact synthetic geometry, timing, and local completed record", async () => {
    const job = await service.createAnalysis({ file: file() });const result = await service.getResult(job.id);
    expect(result.frames[0]!.detections[0]!.box).toEqual({ x: 10, y: 12, width: 40, height: 36 });
    expect(boxToPercent(result.frames[0]!.detections[0]!.box, result.media)).toEqual({ left: 10, top: 20, width: 40, height: 60 });
    expect(result.timing.measured).toBe(true);expect(result.timing.processingMs).toBeGreaterThan(0);
    expect(result.model.version).toBe(`sha256:${result.model.sha256}`);
  });
  it("EXIF transposed dimensions agree with oriented preview", async () => {
    const job = await service.createAnalysis({ file: file(true) });const result = await service.getResult(job.id);
    expect(result.media).toEqual({ kind: "image", width: 60, height: 100 });
    expect(() => assertPreviewDimensions(result, { width: 60, height: 100 })).not.toThrow();
  });
  it("empty detections succeed; decode errors preserve server envelope", async () => {
    const job = await service.createAnalysis({ file: file(), options: { minConfidence: .95 } });
    expect((await service.getResult(job.id)).frames[0]!.detections).toEqual([]);
    await expect(service.createAnalysis({ file: new File(["bad"], "bad.png", { type: "image/png" }) })).rejects.toMatchObject({ status: 422, error: { code: "media_decode_failed" } });
  });
  it("CORS preflight permits the configured frontend origin", async () => {
    const response = await fetch(`${base}/api/v1/detections`, { method: "OPTIONS", headers: { origin: "http://localhost:3000", "access-control-request-method": "POST" } });
    expect(response.status).toBe(200);expect(response.headers.get("access-control-allow-origin")).toBe("http://localhost:3000");
  });
});
