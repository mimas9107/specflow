import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, getRuns, getSummary, toDisplayError } from "./api";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("toDisplayError", () => {
  it("後端 4xx/5xx 顯示固定文案，不外洩後端訊息", () => {
    const error = new ApiError("server", "internal parser exploded", 503, "SOURCE_UNAVAILABLE");
    expect(toDisplayError(error)).toBe("無法讀取測試結果來源");
  });

  it("逾時與斷網顯示「無法連線伺服器」", () => {
    expect(toDisplayError(new ApiError("timeout", "任何訊息"))).toBe("無法連線伺服器");
    expect(toDisplayError(new ApiError("network", "任何訊息"))).toBe("無法連線伺服器");
  });

  it("AbortError 靜默回傳 null", () => {
    expect(toDisplayError(new DOMException("Aborted", "AbortError"))).toBeNull();
  });
});

describe("api client", () => {
  it("getRuns 解析回應體", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ runs: [{ id: "r1", name: "n", version: "0.1.0", createdAt: "t" }] }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);
    await expect(getRuns()).resolves.toEqual([{ id: "r1", name: "n", version: "0.1.0", createdAt: "t" }]);
    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:8080/api/runs",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
  });

  it("後端錯誤 envelope 轉為 ApiError(server)", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({ error: { code: "NOT_FOUND", message: "指定的驗收場次不存在" } }),
          { status: 404, headers: { "Content-Type": "application/json" } },
        ),
      ),
    );
    await expect(getSummary("missing")).rejects.toMatchObject({
      kind: "server",
      status: 404,
      code: "NOT_FOUND",
    });
  });

  it("網路失敗轉為 ApiError(network)", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    await expect(getRuns()).rejects.toMatchObject({
      kind: "network",
      message: "無法連線伺服器",
    });
  });

  it("請求超過 10 秒視為逾時", async () => {
    vi.useFakeTimers();
    vi.stubGlobal(
      "fetch",
      vi.fn((_url: string, init: RequestInit) => {
        return new Promise((_resolve, reject) => {
          init.signal?.addEventListener("abort", () => {
            reject(new DOMException("Aborted", "AbortError"));
          });
        });
      }),
    );
    const promise = getSummary("run-1");
    const assertion = expect(promise).rejects.toMatchObject({
      kind: "timeout",
      message: "無法連線伺服器",
    });
    await vi.advanceTimersByTimeAsync(9_999);
    // 尚未逾時
    let settled = false;
    void promise.catch(() => {
      settled = true;
    });
    await Promise.resolve();
    expect(settled).toBe(false);
    await vi.advanceTimersByTimeAsync(1);
    await assertion;
  });
});
