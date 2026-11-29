import {
  ApiRequestError, DEFAULT_UPLOAD_LIMITS, type AnalysisResult, type AnalysisService, type ApiError,
  type Capabilities, type CreateAnalysisInput, type Job, type RequestOptions, type ServiceHealth,
} from "./contract";
import { isApiErrorEnvelope } from "./guards";
import { assertCapabilities, assertHealth, assertInference, toAnalysisResult } from "./inference-wire";
import { validateMediaFile } from "@/lib/media/validate";

export interface HttpClientConfig {
  baseUrl: string;
  fetchImpl?: typeof fetch;
  /** Includes upload + synchronous inference + JSON read. */
  timeoutMs?: number;
}

/** Three HTTP routes only. Job/result methods below are LOCAL UI compatibility, never network jobs. */
export function createHttpAnalysisService(config: HttpClientConfig): AnalysisService {
  const base = config.baseUrl.replace(/\/+$/, "");
  const doFetch = config.fetchImpl ?? ((...args: Parameters<typeof fetch>) => fetch(...args));
  const timeoutMs = config.timeoutMs ?? 120_000;
  const completed = new Map<string, { job: Job; result: AnalysisResult }>();
  function checkAbort(opts?: RequestOptions) {
    if (opts?.signal?.aborted) throw new ApiRequestError({ code: "aborted", message: "İstek iptal edildi.", retryable: false });
  }
  async function request<T>(path: string, init: RequestInit, parse: (json: unknown) => T, opts?: RequestOptions): Promise<T> {
    checkAbort(opts);
    const controller = new AbortController();
    let timedOut = false;
    const timer = setTimeout(() => { timedOut = true; controller.abort(); }, timeoutMs);
    const onAbort = () => controller.abort();
    opts?.signal?.addEventListener("abort", onAbort, { once: true });
    try {
      const res = await doFetch(`${base}${path}`, { ...init, signal: controller.signal });
      let body: unknown = null;
      try { body = await res.json(); } catch { /* Invalid JSON is explicitly rejected below. */ }
      checkAbort(opts);
      if (timedOut) throw new DOMException("Timeout", "AbortError");
      if (!res.ok) {
        if (isApiErrorEnvelope(body)) throw new ApiRequestError(body.error, res.status);
        throw new ApiRequestError({ code: "invalid_response", message: `Geçersiz hata yanıtı (HTTP ${res.status}).`, retryable: res.status >= 500 }, res.status);
      }
      return parse(body);
    } catch (e) {
      if (e instanceof ApiRequestError) throw e;
      const aborted = controller.signal.aborted || (e instanceof DOMException && e.name === "AbortError");
      const error: ApiError = aborted
        ? timedOut ? { code: "timeout", message: "Sunucu zamanında yanıt vermedi.", retryable: true }
          : { code: "aborted", message: "İstek iptal edildi.", retryable: false }
        : { code: "network_error", message: "Sunucuya ulaşılamadı.", retryable: true };
      throw new ApiRequestError(error);
    } finally {
      clearTimeout(timer);
      opts?.signal?.removeEventListener("abort", onAbort);
    }
  }
  function local(id: string, opts?: RequestOptions) {
    checkAbort(opts);
    const value = completed.get(id);
    if (!value) throw new ApiRequestError({ code: "not_found", message: "Yerel analiz kaydı bulunamadı.", retryable: false });
    return value;
  }
  return {
    mode: "http",
    async getCapabilities(opts): Promise<Capabilities> {
      const v = await request("/api/v1/capabilities", { method: "GET" }, assertCapabilities, opts);
      return { apiVersion: "v1", provenance: "model", model: v.model ? { ...v.model, classes: [{ id: 0, name: "Person" }] } : null,
        limits: { ...DEFAULT_UPLOAD_LIMITS, maxImageBytes: v.limits.max_image_bytes, maxImagePixels: v.limits.max_image_pixels, imageMimeTypes: v.limits.image_mime_types } };
    },
    async getHealth(opts): Promise<ServiceHealth> {
      try {
        await request("/api/v1/health", { method: "GET" }, assertHealth, opts);
        return { status: "ok", backendConnected: true, provenance: "model", modelLoaded: true, checkedAt: new Date().toISOString() };
      } catch (e) {
        if (e instanceof ApiRequestError && e.error.code === "aborted") throw e;
        const unavailable = e instanceof ApiRequestError && e.status === 503 && e.error.code === "model_unavailable";
        return { status: unavailable ? "degraded" : "unreachable", backendConnected: unavailable, provenance: "model", modelLoaded: unavailable ? false : null, checkedAt: new Date().toISOString() };
      }
    },
    async createAnalysis({ file, options }: CreateAnalysisInput, opts) {
      checkAbort(opts);
      const verdict = validateMediaFile(file, DEFAULT_UPLOAD_LIMITS);
      if (!verdict.ok) throw new ApiRequestError(verdict.error);
      const confidence = options?.minConfidence ?? 0.25;
      if (!Number.isFinite(confidence) || confidence < 0 || confidence > 1 || (options?.frameStride !== undefined && options.frameStride !== 1)) {
        throw new ApiRequestError({ code: "invalid_request", message: "Geçersiz confidence veya görüntü dışı seçenek.", retryable: false });
      }
      const form = new FormData();
      const upload = file.type ? file : new File([file], file.name, { type: verdict.mimeType });
      form.append("image", upload, file.name);
      form.append("confidence", String(confidence));
      const wire = await request("/api/v1/detections", { method: "POST", body: form }, assertInference, opts);
      if (wire.metadata.confidence_threshold !== confidence) throw new ApiRequestError({ code: "invalid_response", message: "Sunucu farklı confidence uyguladı.", retryable: false });
      const result = toAnalysisResult(wire), now = new Date().toISOString();
      const job: Job = { id: result.jobId, kind: "image", status: "succeeded", provenance: "model", progress: { processedFrames: 1, totalFrames: 1, ratio: 1 }, createdAt: now, startedAt: now, finishedAt: now, error: null, resultAvailable: true };
      completed.set(job.id, { job, result });
      if (completed.size > 8) completed.delete(completed.keys().next().value!);
      return job;
    },
    async getJob(id, opts) { return local(id, opts).job; },
    async getResult(id, opts) { return local(id, opts).result; },
    async cancelJob(id, opts) {
      const entry = local(id, opts);
      entry.job = { ...entry.job, status: "canceled", resultAvailable: false };
      return entry.job;
    },
  };
}
