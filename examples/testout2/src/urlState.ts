import type { StatusFilter } from "./types";

export interface UrlState {
  runId: string | null;
  statusFilter: StatusFilter;
  keywordQuery: string;
}

const STATUS_FILTERS: readonly StatusFilter[] = ["all", "passed", "failed", "not-run"];

/** 讀取網址列參數：runId / status / q；不合法或缺少時給預設值（status=all、q=""）。 */
export function parseUrlState(search: string): UrlState {
  const params = new URLSearchParams(search);
  const rawRunId = params.get("runId");
  const runId = rawRunId !== null && rawRunId.trim() !== "" ? rawRunId : null;
  const rawStatus = params.get("status");
  const statusFilter: StatusFilter = STATUS_FILTERS.includes(rawStatus as StatusFilter)
    ? (rawStatus as StatusFilter)
    : "all";
  return {
    runId,
    statusFilter,
    keywordQuery: params.get("q") ?? "",
  };
}

/** 序列化為 query string：省略預設值（all / 空關鍵字），讓網址保持精簡。 */
export function buildUrlSearch(state: UrlState): string {
  const params = new URLSearchParams();
  if (state.runId !== null && state.runId !== "") {
    params.set("runId", state.runId);
  }
  if (state.statusFilter !== "all") {
    params.set("status", state.statusFilter);
  }
  if (state.keywordQuery !== "") {
    params.set("q", state.keywordQuery);
  }
  const serialized = params.toString();
  return serialized === "" ? "" : `?${serialized}`;
}

/** 以 History API 同步狀態到 URL；replace 用於載入正規化與自動降級，避免堆疊無效歷史。 */
export function writeUrlState(state: UrlState, mode: "push" | "replace" = "replace"): void {
  const url = `${window.location.pathname}${buildUrlSearch(state)}${window.location.hash}`;
  if (mode === "push") {
    window.history.pushState(null, "", url);
  } else {
    window.history.replaceState(null, "", url);
  }
}
