import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("./api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./api")>();
  return {
    ...actual,
    getRuns: vi.fn(),
    getSummary: vi.fn(),
    getCases: vi.fn(),
  };
});

import App from "./App";
import { ApiError, getCases, getRuns, getSummary } from "./api";
import type { CaseItem, Run, Summary } from "./types";

const mockGetRuns = vi.mocked(getRuns);
const mockGetSummary = vi.mocked(getSummary);
const mockGetCases = vi.mocked(getCases);

const run2: Run = { id: "run-2", name: "v0.1.3 驗收", version: "0.1.3", createdAt: "2026-12-17T16:00:00Z" };
const run1: Run = { id: "run-1", name: "v0.1.2 驗收", version: "0.1.2", createdAt: "2026-12-10T10:00:00Z" };

const summary2: Summary = { runId: "run-2", total: 4, passed: 3, failed: 1, notRun: 0, passRate: 0.75 };
const summary1: Summary = { runId: "run-1", total: 2, passed: 1, failed: 1, notRun: 0, passRate: 0.5 };

const cases2: CaseItem[] = [
  { id: "TC-001", title: "登錄成功建立帳戶", status: "passed", failureReason: null, checkedAt: "2026-12-17T15:58:00Z" },
  {
    id: "TC-002",
    title: "重複註冊顯示錯誤",
    status: "failed",
    failureReason: "預期 E409，實際回 500",
    checkedAt: "2026-12-17T15:59:00Z",
  },
  { id: "TC-003", title: "Logout clears session", status: "passed", failureReason: null, checkedAt: "2026-12-17T15:57:00Z" },
  { id: "TC-004", title: "重設密碼寄送郵件", status: "passed", failureReason: null, checkedAt: "2026-12-17T15:56:00Z" },
];

const cases1: CaseItem[] = [
  { id: "TC-001", title: "登錄成功建立帳戶", status: "passed", failureReason: null, checkedAt: "2026-12-10T09:55:00Z" },
  {
    id: "TC-009",
    title: "舊版失敗案例",
    status: "failed",
    failureReason: "舊版錯誤",
    checkedAt: "2026-12-10T09:56:00Z",
  },
];

function notFound(): ApiError {
  return new ApiError("server", "指定的驗收場次不存在", 404, "NOT_FOUND");
}

function setupHappy(
  overrides: {
    runs?: Run[];
    summaries?: Record<string, Summary>;
    casesMap?: Record<string, CaseItem[]>;
  } = {},
) {
  const runs = overrides.runs ?? [run2, run1];
  const summaries = overrides.summaries ?? { "run-2": summary2, "run-1": summary1 };
  const casesMap = overrides.casesMap ?? { "run-2": cases2, "run-1": cases1 };
  mockGetRuns.mockResolvedValue(runs);
  mockGetSummary.mockImplementation(async (runId: string) => {
    const summary = summaries[runId];
    if (!summary) throw notFound();
    return summary;
  });
  mockGetCases.mockImplementation(async (runId: string) => {
    const item = casesMap[runId];
    if (!item) throw notFound();
    return item;
  });
}

function textOf(testId: string): string {
  return screen.getByTestId(testId).textContent ?? "";
}

async function flush() {
  await act(async () => {
    await Promise.resolve();
  });
}

beforeEach(() => {
  vi.resetAllMocks();
  window.history.replaceState(null, "", "/");
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  window.history.replaceState(null, "", "/");
});

describe("App 初始載入與統計", () => {
  it("A1 首次載入自動選第一個場次、同步 URL，C2 顯示後端統計值，A5 展開／收合測案", async () => {
    setupHappy({
      summaries: {
        "run-2": { runId: "run-2", total: 42, passed: 38, failed: 3, notRun: 1, passRate: 0.905 },
        "run-1": summary1,
      },
    });
    render(<App />);
    await screen.findByTestId("kpi-pass-rate");

    expect(mockGetRuns).toHaveBeenCalledTimes(1);
    expect(mockGetSummary).toHaveBeenCalledWith("run-2", expect.anything());
    expect(mockGetCases).toHaveBeenCalledWith("run-2", expect.anything());
    expect((screen.getByTestId("run-select") as HTMLSelectElement).value).toBe("run-2");
    expect(window.location.search).toBe("?runId=run-2");

    // C2：即使 total 與各狀態加總不一致，仍照後端回傳顯示，不自行重算通過率。
    expect(textOf("kpi-pass-rate")).toBe("90.5%");
    expect(textOf("kpi-total")).toBe("42");
    expect(textOf("kpi-passed")).toBe("38");
    expect(textOf("kpi-failed")).toBe("3");
    expect(textOf("kpi-not-run")).toBe("1");

    // A5：展開失敗測案顯示 failureReason 與驗證時間；再點同列收合。
    const row = screen.getByTestId("case-row-TC-002");
    const button = row.querySelector("button") as HTMLButtonElement;
    fireEvent.click(button);
    expect(screen.getByTestId("case-detail-TC-002").textContent).toContain("預期 E409，實際回 500");
    expect(screen.getByTestId("case-detail-TC-002").textContent).toContain("2026-12-17T15:59:00Z");
    fireEvent.click(button);
    expect(screen.queryByTestId("case-detail-TC-002")).toBeNull();
  });

  it("網路逾時／斷網的首次載入失敗顯示固定文案「無法連線伺服器」與重新載入鈕", async () => {
    mockGetRuns.mockRejectedValue(new ApiError("timeout", "內部細節"));
    render(<App />);
    await screen.findByTestId("initial-error");
    expect(textOf("initial-error")).toContain("無法連線伺服器");
    expect(screen.getByTestId("reload-button")).toBeTruthy();
  });
});

describe("App 操作規則（本地篩選、URL 狀態）", () => {
  it("B2 重複選同一場次不觸發任何新請求", async () => {
    setupHappy();
    render(<App />);
    await screen.findByTestId("kpi-pass-rate");
    const counts = {
      runs: mockGetRuns.mock.calls.length,
      summary: mockGetSummary.mock.calls.length,
      cases: mockGetCases.mock.calls.length,
    };
    fireEvent.change(screen.getByTestId("run-select"), { target: { value: "run-2" } });
    await flush();
    expect(mockGetRuns.mock.calls.length).toBe(counts.runs);
    expect(mockGetSummary.mock.calls.length).toBe(counts.summary);
    expect(mockGetCases.mock.calls.length).toBe(counts.cases);
  });

  it("A3 狀態篩選純本地過濾、同步 URL、不發網路請求", async () => {
    setupHappy();
    render(<App />);
    await screen.findByTestId("case-list");
    const summaryCalls = mockGetSummary.mock.calls.length;
    const casesCalls = mockGetCases.mock.calls.length;

    fireEvent.click(screen.getByTestId("filter-failed"));
    expect(screen.getByTestId("case-row-TC-002")).toBeTruthy();
    expect(screen.queryByTestId("case-row-TC-001")).toBeNull();
    expect(mockGetSummary.mock.calls.length).toBe(summaryCalls);
    expect(mockGetCases.mock.calls.length).toBe(casesCalls);
    expect(window.location.search).toContain("status=failed");
    expect(screen.getByTestId("filter-failed").getAttribute("aria-selected")).toBe("true");
  });

  it("A4 關鍵字 debounce 300ms、trim 與忽略大小寫，B1 無符合顯示空狀態", async () => {
    setupHappy();
    render(<App />);
    await screen.findByTestId("case-list");

    vi.useFakeTimers();
    const input = screen.getByTestId("keyword-input");

    fireEvent.change(input, { target: { value: "  tc-002 " } });
    act(() => {
      vi.advanceTimersByTime(299);
    });
    expect(screen.getByTestId("case-row-TC-001")).toBeTruthy();
    act(() => {
      vi.advanceTimersByTime(1);
    });
    expect(screen.getByTestId("case-row-TC-002")).toBeTruthy();
    expect(screen.queryByTestId("case-row-TC-001")).toBeNull();
    expect(window.location.search).toContain("q=");

    fireEvent.change(input, { target: { value: "不存在關鍵字" } });
    act(() => {
      vi.advanceTimersByTime(300);
    });
    expect(screen.queryByTestId("case-row-TC-002")).toBeNull();
    expect(textOf("case-empty")).toContain("查無符合測案");
  });

  it("A4 IME 選字期間不比對、不重繪清單；選字結束後才套用", async () => {
    setupHappy();
    render(<App />);
    await screen.findByTestId("case-list");

    vi.useFakeTimers();
    const input = screen.getByTestId("keyword-input");

    fireEvent.compositionStart(input);
    fireEvent.change(input, { target: { value: "TC-001" } });
    act(() => {
      vi.advanceTimersByTime(500);
    });
    // 選字期間尚未套用關鍵字：全部測案仍顯示。
    expect(screen.getByTestId("case-row-TC-002")).toBeTruthy();
    expect(screen.getByTestId("case-row-TC-001")).toBeTruthy();

    fireEvent.compositionEnd(input);
    act(() => {
      vi.advanceTimersByTime(300);
    });
    expect(screen.getByTestId("case-row-TC-001")).toBeTruthy();
    expect(screen.queryByTestId("case-row-TC-002")).toBeNull();
  });

  it("從 URL 還原初始篩選與關鍵字", async () => {
    window.history.replaceState(null, "", "/?runId=run-2&status=failed&q=TC-002");
    setupHappy();
    render(<App />);
    await screen.findByTestId("case-list");
    expect(screen.getByTestId("case-row-TC-002")).toBeTruthy();
    expect(screen.queryByTestId("case-row-TC-001")).toBeNull();
    expect((screen.getByTestId("keyword-input") as HTMLInputElement).value).toBe("TC-002");
  });
});

describe("App 例外處理（E1–E8）", () => {
  it("B4 / E5 場次清單為空：不發 summary/cases 請求，顯示空狀態並停用控制項", async () => {
    mockGetRuns.mockResolvedValue([]);
    render(<App />);
    await screen.findByTestId("empty-runs");
    expect(textOf("empty-runs")).toContain("尚無驗收場次");
    expect(mockGetSummary).not.toHaveBeenCalled();
    expect(mockGetCases).not.toHaveBeenCalled();
    expect((screen.getByTestId("run-select") as HTMLSelectElement).disabled).toBe(true);
    expect(screen.queryByTestId("refresh-button")).toBeNull();
  });

  it("D1 / E1 首次載入失敗顯示錯誤與重新載入鈕；按鈕可整批重抓三支 API", async () => {
    mockGetRuns
      .mockRejectedValueOnce(new ApiError("server", "boom", 503, "SOURCE_UNAVAILABLE"))
      .mockResolvedValueOnce([run2, run1]);
    mockGetSummary.mockResolvedValue(summary2);
    mockGetCases.mockResolvedValue(cases2);

    render(<App />);
    await screen.findByTestId("initial-error");
    expect(textOf("initial-error")).toContain("無法讀取測試結果來源");

    fireEvent.click(screen.getByTestId("reload-button"));
    await screen.findByTestId("kpi-pass-rate");
    expect(mockGetRuns).toHaveBeenCalledTimes(2);
    expect(mockGetSummary).toHaveBeenCalledTimes(1);
    expect(mockGetCases).toHaveBeenCalledTimes(1);
    expect(textOf("kpi-pass-rate")).toBe("75.0%");
  });

  it("D2 / E2 首次局部失敗顯示區塊錯誤與重試鈕；重試只重抓失敗的 API", async () => {
    mockGetRuns.mockResolvedValue([run2, run1]);
    mockGetSummary
      .mockRejectedValueOnce(new ApiError("server", "boom", 503, "SOURCE_UNAVAILABLE"))
      .mockResolvedValueOnce(summary2);
    mockGetCases.mockResolvedValue(cases2);

    render(<App />);
    await screen.findByTestId("summary-error");
    expect(textOf("summary-error")).toContain("無法讀取測試結果來源");
    expect(screen.getByTestId("case-row-TC-002")).toBeTruthy();
    expect(mockGetCases).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByTestId("retry-summary"));
    await screen.findByTestId("kpi-pass-rate");
    expect(mockGetSummary).toHaveBeenCalledTimes(2);
    expect(mockGetCases).toHaveBeenCalledTimes(1);
    expect(textOf("kpi-pass-rate")).toBe("75.0%");
    expect(screen.queryByTestId("summary-error")).toBeNull();
  });

  it("D3 / E3 更新失敗保留全部舊資料與篩選狀態，顯示舊資料更新時間提示", async () => {
    setupHappy();
    render(<App />);
    await screen.findByTestId("kpi-pass-rate");
    const updatedText = textOf("last-updated");
    const timeMatch = updatedText.match(/(\d{1,2}:\d{2})/);
    expect(timeMatch).not.toBeNull();
    const updatedHHmm = timeMatch ? timeMatch[1] : "";

    fireEvent.click(screen.getByTestId("filter-failed"));
    expect(screen.queryByTestId("case-row-TC-001")).toBeNull();

    mockGetRuns.mockRejectedValueOnce(new ApiError("server", "boom", 503, "SOURCE_UNAVAILABLE"));
    fireEvent.click(screen.getByTestId("refresh-button"));

    await screen.findByTestId("update-error");
    expect(textOf("update-error")).toContain("更新失敗，目前顯示舊資料");
    expect(textOf("update-error")).toContain(updatedHHmm);
    // 舊資料與篩選狀態保留
    expect(screen.getByTestId("case-row-TC-002")).toBeTruthy();
    expect(screen.queryByTestId("case-row-TC-001")).toBeNull();
    expect(screen.getByTestId("filter-failed").getAttribute("aria-selected")).toBe("true");
    expect(textOf("kpi-pass-rate")).toBe("75.0%");
    await flush();
    expect((screen.getByTestId("refresh-button") as HTMLButtonElement).disabled).toBe(false);
  });

  it("C1 / E4 URL 帶入不存在的 runId：GET 回 404 後回落第一個場次並保留其他 URL 狀態", async () => {
    window.history.replaceState(null, "", "/?runId=missing&status=failed&q=tc-00");
    mockGetRuns.mockResolvedValue([run2, run1]);
    mockGetSummary.mockImplementation(async (runId: string) => {
      if (runId === "run-2") return summary2;
      throw notFound();
    });
    mockGetCases.mockImplementation(async (runId: string) => {
      if (runId === "run-2") return cases2;
      throw notFound();
    });

    render(<App />);
    await screen.findByTestId("notice-banner");
    expect(textOf("notice-banner")).toContain("連結指定的場次不存在");
    expect((screen.getByTestId("run-select") as HTMLSelectElement).value).toBe("run-2");
    expect(window.location.search).toContain("runId=run-2");
    expect(window.location.search).toContain("status=failed");
    expect(window.location.search).toContain("q=tc-00");
    expect(screen.getByTestId("case-row-TC-002")).toBeTruthy();
    expect(screen.queryByTestId("case-row-TC-001")).toBeNull();
    expect(mockGetSummary).toHaveBeenCalledWith("missing", expect.anything());
  });

  it("D4 / E6 被取消的請求靜默忽略，不顯示錯誤，畫面顯示最後選擇的場次", async () => {
    window.history.replaceState(null, "", "/?runId=run-2");
    setupHappy();
    render(<App />);
    await screen.findByTestId("kpi-pass-rate");

    mockGetSummary.mockImplementation((runId: string, signal?: AbortSignal) => {
      if (runId === "run-1") {
        return new Promise<Summary>((_resolve, reject) => {
          signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")));
        });
      }
      return Promise.resolve(summary2);
    });
    mockGetCases.mockImplementation((runId: string, signal?: AbortSignal) => {
      if (runId === "run-1") {
        return new Promise<CaseItem[]>((_resolve, reject) => {
          signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")));
        });
      }
      return Promise.resolve(cases2);
    });

    // 切到 run-1（請求 pending），立刻切回 run-2（AbortController 取消 run-1 請求）。
    fireEvent.change(screen.getByTestId("run-select"), { target: { value: "run-1" } });
    await flush();
    fireEvent.change(screen.getByTestId("run-select"), { target: { value: "run-2" } });
    await flush();
    await flush();

    expect(screen.queryByTestId("summary-error")).toBeNull();
    expect(screen.queryByTestId("cases-error")).toBeNull();
    expect((screen.getByTestId("run-select") as HTMLSelectElement).value).toBe("run-2");
    expect(screen.getByTestId("case-row-TC-002")).toBeTruthy();
    expect(window.location.search).toContain("runId=run-2");
  });

  it("D6 / E8 更新後選取場次與展開項消失：自動回落第一個場次並收合展開項", async () => {
    window.history.replaceState(null, "", "/?runId=run-2");
    setupHappy();
    render(<App />);
    await screen.findByTestId("case-row-TC-002");

    const failedRowButton = screen.getByTestId("case-row-TC-002").querySelector("button") as HTMLButtonElement;
    fireEvent.click(failedRowButton);
    expect(screen.getByTestId("case-detail-TC-002")).toBeTruthy();

    // 更新後 run-2 被移除，只剩 run-1 且明細中沒有 TC-002。
    mockGetRuns.mockResolvedValueOnce([run1]);
    mockGetSummary.mockImplementation(async (runId: string) => {
      if (runId === "run-1") return summary1;
      throw notFound();
    });
    mockGetCases.mockImplementation(async (runId: string) => {
      if (runId === "run-1") return cases1;
      throw notFound();
    });

    fireEvent.click(screen.getByTestId("refresh-button"));
    await screen.findByTestId("notice-banner");
    expect(textOf("notice-banner")).toContain("原本選擇的場次已不存在，已切回最新場次");
    expect((screen.getByTestId("run-select") as HTMLSelectElement).value).toBe("run-1");
    expect(window.location.search).toContain("runId=run-1");
    expect(screen.queryByTestId("case-detail-TC-002")).toBeNull();
    expect(screen.getByTestId("case-row-TC-009")).toBeTruthy();
    expect(textOf("kpi-pass-rate")).toBe("50.0%");
  });
});
