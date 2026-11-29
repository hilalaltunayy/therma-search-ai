import { describe, expect, it, vi } from "vitest";
import { ApiRequestError } from "./contract";
import { assertAnalysisResult } from "./guards";
import { createHttpAnalysisService } from "./http-client";
import { createMockAnalysisService, generateMockFrames, hashSeed } from "./mock-service";
import { syntheticInference, syntheticCapabilities } from "./synthetic-fixture";
import { resolveApiMode } from "./index";

const probe = async (_f: File, kind: "image" | "video") =>
  kind === "image" ? { kind, width: 640, height: 512 } : { kind, width: 640, height: 512, durationMs: 3000 };

describe("mock servis", () => {
  const imageFile = new File([new Uint8Array(10)], "scene.png", { type: "image/png" });

  it("aynı tohum aynı sonucu üretir ve kutular sınırların içindedir", () => {
    const media = { kind: "video" as const, width: 640, height: 512, durationMs: 4000 };
    const a = generateMockFrames(hashSeed("x"), media);
    const b = generateMockFrames(hashSeed("x"), media);
    expect(a).toEqual(b);
    for (const f of a.frames) for (const d of f.detections) {
      expect(d.box.x).toBeGreaterThanOrEqual(0);
      expect(d.box.x + d.box.width).toBeLessThanOrEqual(640.01);
      expect(d.box.y + d.box.height).toBeLessThanOrEqual(512.01);
      expect(d.confidence).toBeGreaterThanOrEqual(0);
      expect(d.confidence).toBeLessThanOrEqual(1);
    }
  });

  it("sonuç MOCK olarak işaretlenir ve simüle süre ölçülmüş sayılmaz", async () => {
    let t = 0;
    const svc = createMockAnalysisService({ probe, now: () => t, imageJobMs: 1000 });
    const job = await svc.createAnalysis({ file: imageFile });
    expect(job.provenance).toBe("mock");
    expect(job.status).toBe("queued");
    t = 200;
    expect((await svc.getJob(job.id)).status).toBe("queued");
    t = 800;
    const running = await svc.getJob(job.id);
    expect(running.status).toBe("running");
    expect(running.progress.ratio).toBeGreaterThan(0);
    await expect(svc.getResult(job.id)).rejects.toMatchObject({ error: { code: "job_not_ready" } });
    t = 5000;
    expect((await svc.getJob(job.id)).status).toBe("succeeded");
    const result = await svc.getResult(job.id);
    expect(result.provenance).toBe("mock");
    expect(result.timing.measured).toBe(false);
    expect(result.model.version).toBeNull();
    expect(() => assertAnalysisResult(result)).not.toThrow();
  });

  it("hata senaryosu failed durumu ve tekrar denenebilir hata üretir", async () => {
    let t = 0;
    const svc = createMockAnalysisService({ probe, now: () => t, imageJobMs: 100 });
    svc.demo!.setScenario("failure");
    const job = await svc.createAnalysis({ file: imageFile });
    t = 10_000;
    const done = await svc.getJob(job.id);
    expect(done.status).toBe("failed");
    expect(done.error).toMatchObject({ code: "inference_failed", retryable: true });
    expect(done.resultAvailable).toBe(false);
  });

  it("iptal edilen iş canceled olur; bilinmeyen iş 404 benzeri hata verir", async () => {
    const t = 0;
    const svc = createMockAnalysisService({ probe, now: () => t });
    const job = await svc.createAnalysis({ file: imageFile });
    expect((await svc.cancelJob(job.id)).status).toBe("canceled");
    await expect(svc.getJob("yok")).rejects.toMatchObject({ error: { code: "job_not_found" } });
  });

  it("çözülemeyen medya media_decode_failed verir", async () => {
    const svc = createMockAnalysisService({ probe: async () => { throw new Error("bozuk"); } });
    await expect(svc.createAnalysis({ file: imageFile })).rejects.toMatchObject({ error: { code: "media_decode_failed" } });
  });
});

describe("assertAnalysisResult", () => {
  const base = (box: Record<string, number>, confidence = 0.9): unknown => ({
    jobId: "j", provenance: "model", model: { name: "m", version: "1", classes: [] }, media: { kind: "image", width: 100, height: 100 },
    frames: [{ frameIndex: 0, timestampMs: 0, detections: [{ id: "a", classId: 0, className: "person", confidence, box }] }],
    minConfidenceApplied: 0.1, frameStride: 1, timing: { processingMs: 1, measured: true }, createdAt: "x",
  } satisfies Record<string, unknown>);

  it("geçerli sonucu kabul eder", () => {
    expect(() => assertAnalysisResult(base({ x: 1, y: 1, width: 10, height: 10 }))).not.toThrow();
  });
  it("sınır dışı kutuyu reddeder", () => {
    expect(() => assertAnalysisResult(base({ x: 95, y: 1, width: 10, height: 10 }))).toThrow(ApiRequestError);
  });
  it("normalize (0–1) kutuyu yanlışlıkla piksel sanmaz: genişlik<=0 veya sınır ihlali yakalanır", () => {
    expect(() => assertAnalysisResult(base({ x: 0.1, y: 0.1, width: 0, height: 0.2 }))).toThrow();
  });
  it("0–1 dışındaki skoru reddeder", () => {
    expect(() => assertAnalysisResult(base({ x: 1, y: 1, width: 10, height: 10 }, 1.2))).toThrow();
  });
});

describe("senkron HTTP istemcisi (sahte fetch; gerçek performans değil)", () => {
  const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
  const file = new File([new Uint8Array(3)], "a.png", { type: "image/png" });
  it("image/confidence ile detections'a POST; local UI kaydı sunucu job çağrısı yapmaz", async () => {
    const fetchImpl = vi.fn(async () => json(200, syntheticInference()));
    const svc = createHttpAnalysisService({ baseUrl: "http://x/", fetchImpl: fetchImpl as typeof fetch });
    const job = await svc.createAnalysis({ file });
    expect(job.status).toBe("succeeded");
    const [url, init] = fetchImpl.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("http://x/api/v1/detections");expect(init.method).toBe("POST");
    const form = init.body as FormData;expect(form.get("image")).toBeInstanceOf(File);
    expect(form.get("confidence")).toBe("0.25");expect(form.has("file")).toBe(false);
    expect((await svc.getResult(job.id)).frames[0]!.detections[0]!.box).toEqual({ x: 10, y: 12, width: 40, height: 36 });
    expect((await svc.getJob(job.id)).status).toBe("succeeded");expect(fetchImpl).toHaveBeenCalledTimes(1);
    expect((await svc.getResult(job.id)).model.sha256).toBe("f".repeat(64));
  });
  it("video/WebP göndermez, mock'a düşmez", async () => {
    const fetchImpl = vi.fn();const svc = createHttpAnalysisService({ baseUrl: "http://x", fetchImpl });
    for (const type of ["video/mp4", "image/webp"]) await expect(svc.createAnalysis({ file: new File([new Uint8Array(1)], "bad", { type }) })).rejects.toMatchObject({ error: { code: "unsupported_media_type" } });
    expect(fetchImpl).not.toHaveBeenCalled();
  });
  it("hata zarfını korur, model bulunamazsa bağlı fakat degraded", async () => {
    const env = { error: { code: "model_unavailable", message: "unavailable", retryable: true, details: {} } };
    const svc = createHttpAnalysisService({ baseUrl: "http://x", fetchImpl: async () => json(503, env) });
    await expect(svc.createAnalysis({ file })).rejects.toMatchObject({ status: 503, error: { code: "model_unavailable" } });
    expect(await svc.getHealth()).toMatchObject({ status: "degraded", backendConnected: true, modelLoaded: false });
  });
  it("network_error, bozuk JSON ve bozuk schema uydurma kutu üretmez", async () => {
    const svc = createHttpAnalysisService({ baseUrl: "http://x", fetchImpl: async () => { throw new TypeError("fail"); } });
    await expect(svc.createAnalysis({ file })).rejects.toMatchObject({ error: { code: "network_error" } });
    expect(await svc.getHealth()).toMatchObject({ status: "unreachable" });
    const broken = createHttpAnalysisService({ baseUrl: "http://x", fetchImpl: async () => new Response("not json") });
    await expect(broken.createAnalysis({ file })).rejects.toMatchObject({ error: { code: "invalid_response" } });
  });
  it("yetenekleri strict okur; eski taslak yanıtını reddeder", async () => {
    const svc = createHttpAnalysisService({ baseUrl: "http://x", fetchImpl: async () => json(200, syntheticCapabilities()) });
    expect((await svc.getCapabilities()).limits.videoMimeTypes).toEqual([]);
    const bad = createHttpAnalysisService({ baseUrl: "http://x", fetchImpl: async () => json(200, { apiVersion: "v1" }) });
    await expect(bad.getCapabilities()).rejects.toMatchObject({ error: { code: "invalid_response" } });
  });
  it("önceden iptal edilmiş istek gönderilmez", async () => {
    const fetchImpl = vi.fn();const controller = new AbortController();controller.abort();
    const svc = createHttpAnalysisService({ baseUrl: "http://x", fetchImpl });
    await expect(svc.createAnalysis({ file }, { signal: controller.signal })).rejects.toMatchObject({ error: { code: "aborted" } });
    expect(fetchImpl).not.toHaveBeenCalled();
  });
  it("senkron çıkarım zaman aşımı abort edilir", async () => {
    vi.useFakeTimers();
    try {
      const fetchImpl: typeof fetch = async (_url, init) => new Promise((_resolve, reject) => init?.signal?.addEventListener("abort", () => reject(new DOMException("Abort", "AbortError"))));
      const svc = createHttpAnalysisService({ baseUrl: "http://x", timeoutMs: 50, fetchImpl });
      const outcome = svc.createAnalysis({ file }).catch(e => e);
      await vi.advanceTimersByTimeAsync(51);
      expect(await outcome).toMatchObject({ error: { code: "timeout" } });
    } finally { vi.useRealTimers(); }
  });
  it("boş tespit başarıdır ve confidence tabanı korunur", async () => {
    const response = syntheticInference();response.detections = [];response.metadata.confidence_threshold = 0.5;
    const svc = createHttpAnalysisService({ baseUrl: "http://x", fetchImpl: async () => json(200, response) });
    const job = await svc.createAnalysis({ file, options: { minConfidence: 0.5 } });
    const result = await svc.getResult(job.id);expect(result.frames[0]!.detections).toEqual([]);expect(result.minConfidenceApplied).toBe(0.5);
  });
});

describe("servis seçimi", () => {
  it("varsayılan mock; yalnızca 'http' gerçek istemciyi seçer", () => {
    expect(resolveApiMode(undefined)).toBe("mock");
    expect(resolveApiMode("whatever")).toBe("mock");
    expect(resolveApiMode("http")).toBe("http");
  });
});

