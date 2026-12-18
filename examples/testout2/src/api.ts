import type { CaseItem, ErrorEnvelope, Run, Summary } from "./types";

export const DEFAULT_API_BASE = "http://localhost:8080";
export const REQUEST_TIMEOUT_MS = 10_000;

export type ApiErrorKind = "server" | "network" | "timeout";

/** 前端 API 失敗型別：server = 後端回 4xx/5xx envelope；network = 斷網；timeout = 逾時 10 秒。 */
export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status: number | null;
  readonly code: string | null;

  constructor(kind: ApiErrorKind, message: string, status: number | null = null, code: string | null = null) {
    super(message);
    this.name = "ApiError";
    this.kind = kind;
    this.status = status;
    this.code = code;
  }
}

export function getApiBase(): string {
  const configured = (import.meta as unknown as { env?: Record<string, unknown> }).env?.VITE_API_BASE;
  if (typeof configured === "string" && configured.trim() !== "") {
    return configured.trim().replace(/\/+$/, "");
  }
  return DEFAULT_API_BASE;
}

export function isAbortError(error: unknown): boolean {
  return (
    (typeof DOMException !== "undefined" && error instanceof DOMException && error.name === "AbortError") ||
    (typeof error === "object" && error !== null && (error as { name?: string }).name === "AbortError")
  );
}

/** 判斷是否為後端 404 NOT_FOUND envelope（跑測試、查無場次）。 */
export function isNotFoundError(error: unknown): boolean {
  return error instanceof ApiError && error.kind === "server" && error.status === 404;
}

interface RequestOptions {
  signal?: AbortSignal;
  timeoutMs?: number;
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { signal, timeoutMs = REQUEST_TIMEOUT_MS } = options;
  if (signal?.aborted) {
    throw new DOMException("Aborted", "AbortError");
  }

  const controller = new AbortController();
  let timedOut = false;
  const onExternalAbort = () => controller.abort();
  signal?.addEventListener("abort", onExternalAbort, { once: true });
  const timer = window.setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  try {
    let response: Response;
    try {
      response = await fetch(`${getApiBase()}${path}`, {
        signal: controller.signal,
        headers: { Accept: "application/json" },
      });
    } catch (error) {
      if (timedOut) {
        throw new ApiError("timeout", "無法連線伺服器");
      }
      if (signal?.aborted || isAbortError(error)) {
        throw new DOMException("Aborted", "AbortError");
      }
      throw new ApiError("network", "無法連線伺服器");
    }

    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      body = null;
    }

    if (!response.ok) {
      const envelope = body as Partial<ErrorEnvelope> | null;
      const code = typeof envelope?.error?.code === "string" ? envelope.error.code : null;
      const message =
        typeof envelope?.error?.message === "string" && envelope.error.message !== ""
          ? envelope.error.message
          : `HTTP ${response.status}`;
      throw new ApiError("server", message, response.status, code);
    }

    if (body === null) {
      throw new ApiError("network", "無法連線伺服器");
    }
    return body as T;
  } finally {
    window.clearTimeout(timer);
    signal?.removeEventListener("abort", onExternalAbort);
  }
}

export async function getRuns(signal?: AbortSignal): Promise<Run[]> {
  const data = await request<{ runs: Run[] }>("/api/runs", { signal });
  return data.runs;
}

export async function getSummary(runId: string, signal?: AbortSignal): Promise<Summary> {
  return request<Summary>(`/api/runs/${encodeURIComponent(runId)}/summary`, { signal });
}

export async function getCases(runId: string, signal?: AbortSignal): Promise<CaseItem[]> {
  const data = await request<{ cases: CaseItem[] }>(`/api/runs/${encodeURIComponent(runId)}/cases`, {
    signal,
  });
  return data.cases;
}

/**
 * 將 API 錯誤轉為畫面固定文案（不外洩後端內部字串）：
 * - 後端 4xx/5xx →「無法讀取測試結果來源」
 * - 逾時／斷網 →「無法連線伺服器」
 * - 被取消（AbortError）→ null（靜默忽略，SPEC Ch6 E6）
 */
export function toDisplayError(error: unknown): string | null {
  if (isAbortError(error)) {
    return null;
  }
  if (error instanceof ApiError && error.kind === "server") {
    return "無法讀取測試結果來源";
  }
  return "無法連線伺服器";
}
