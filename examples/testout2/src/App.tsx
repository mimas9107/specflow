import { useEffect, useMemo, useRef, useState } from "react";
import {
  getCases,
  getRuns,
  getSummary,
  isAbortError,
  isNotFoundError,
  toDisplayError,
} from "./api";
import { filterCases } from "./filters";
import { formatHHmm } from "./time";
import { parseUrlState, writeUrlState } from "./urlState";
import type { CaseItem, Run, StatusFilter, Summary } from "./types";
import { KpiCards } from "./components/KpiCards";
import { StatusChart } from "./components/StatusChart";
import { CaseList } from "./components/CaseList";

const STATUS_TABS: { value: StatusFilter; label: string }[] = [
  { value: "all", label: "全部" },
  { value: "passed", label: "通過" },
  { value: "failed", label: "失敗" },
  { value: "not-run", label: "未測" },
];

const DEBOUNCE_MS = 300;

function errorWithTime(previousUpdated: string | null): string {
  const time = previousUpdated ? formatHHmm(previousUpdated) : "--:--";
  return `更新失敗，目前顯示舊資料（更新於 ${time}）`;
}

export default function App() {
  const initialUrl = useRef(parseUrlState(window.location.search)).current;

  const [runs, setRuns] = useState<Run[]>([]);
  const [runsLoading, setRunsLoading] = useState(true);
  const [runsLoadedOnce, setRunsLoadedOnce] = useState(false);
  const [runsError, setRunsError] = useState<string | null>(null);

  const [selectedRunId, setSelectedRunId] = useState<string | null>(initialUrl.runId);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [summaryLoading, setSummaryLoading] = useState(false);
  const [summaryError, setSummaryError] = useState<string | null>(null);
  const [cases, setCases] = useState<CaseItem[]>([]);
  const [casesLoading, setCasesLoading] = useState(false);
  const [casesError, setCasesError] = useState<string | null>(null);

  const [statusFilter, setStatusFilter] = useState<StatusFilter>(initialUrl.statusFilter);
  const [keywordInput, setKeywordInput] = useState(initialUrl.keywordQuery);
  const [keywordQuery, setKeywordQuery] = useState(initialUrl.keywordQuery);
  const [debounceNonce, setDebounceNonce] = useState(0);

  const [expandedCaseId, setExpandedCaseId] = useState<string | null>(null);
  const [lastUpdatedAt, setLastUpdatedAt] = useState<string | null>(null);
  const [updateError, setUpdateError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Refs 供非同步流程讀取最新狀態，避免 stale closure。
  const runsRef = useRef(runs);
  const selectedRef = useRef(selectedRunId);
  const summaryRef = useRef(summary);
  const casesRef = useRef(cases);
  const statusRef = useRef(statusFilter);
  const keywordRef = useRef(keywordQuery);
  const expandedRef = useRef(expandedCaseId);
  const lastUpdatedRef = useRef(lastUpdatedAt);
  const summaryErrorRef = useRef(summaryError);
  const casesErrorRef = useRef(casesError);
  const activeControllersRef = useRef<Set<AbortController>>(new Set());
  const composingRef = useRef(false);
  const mountedRef = useRef(true);

  runsRef.current = runs;
  selectedRef.current = selectedRunId;
  summaryRef.current = summary;
  casesRef.current = cases;
  statusRef.current = statusFilter;
  keywordRef.current = keywordQuery;
  expandedRef.current = expandedCaseId;
  lastUpdatedRef.current = lastUpdatedAt;
  summaryErrorRef.current = summaryError;
  casesErrorRef.current = casesError;

  function startRequest(): AbortController {
    const controller = new AbortController();
    activeControllersRef.current.add(controller);
    return controller;
  }

  function finishRequest(controller: AbortController): void {
    activeControllersRef.current.delete(controller);
  }

  function abortAllDataRequests(): void {
    for (const controller of activeControllersRef.current) {
      controller.abort();
    }
    activeControllersRef.current.clear();
  }

  function syncUrl(runId: string | null): void {
    writeUrlState({
      runId,
      statusFilter: statusRef.current,
      keywordQuery: keywordRef.current,
    });
  }

  function markUpdated(): void {
    const now = new Date().toISOString();
    lastUpdatedRef.current = now;
    setLastUpdatedAt(now);
  }

  function collapseExpandedIfMissing(nextCases: CaseItem[]): void {
    const expanded = expandedRef.current;
    if (expanded !== null && !nextCases.some((item) => item.id === expanded)) {
      expandedRef.current = null;
      setExpandedCaseId(null);
    }
  }

  function clearRunData(): void {
    summaryRef.current = null;
    setSummary(null);
    casesRef.current = [];
    setCases([]);
    summaryErrorRef.current = null;
    setSummaryError(null);
    casesErrorRef.current = null;
    setCasesError(null);
    expandedRef.current = null;
    setExpandedCaseId(null);
  }

  async function fetchRunData(runId: string, opts: { urlRunMissing?: boolean } = {}): Promise<void> {
    const hadData = summaryRef.current !== null || casesRef.current.length > 0;
    abortAllDataRequests();
    const controller = startRequest();
    setSummaryLoading(true);
    setCasesLoading(true);
    summaryErrorRef.current = null;
    setSummaryError(null);
    casesErrorRef.current = null;
    setCasesError(null);
    setUpdateError(null);

    const [summaryResult, casesResult] = await Promise.allSettled([
      getSummary(runId, controller.signal),
      getCases(runId, controller.signal),
    ]);
    finishRequest(controller);
    if (controller.signal.aborted || !mountedRef.current) return;

    const summary404 = summaryResult.status === "rejected" && isNotFoundError(summaryResult.reason);
    const cases404 = casesResult.status === "rejected" && isNotFoundError(casesResult.reason);

    // E4 / C1：URL 帶入的 runId 查無 → 回落第一個場次、replaceState 修正 URL、一次性提示。
    if (opts.urlRunMissing && (summary404 || cases404)) {
      const first = runsRef.current[0];
      if (first) {
        selectedRef.current = first.id;
        setSelectedRunId(first.id);
        syncUrl(first.id);
        setNotice("連結指定的場次不存在");
        await fetchRunData(first.id);
        return;
      }
    }

    let allOk = true;
    if (summaryResult.status === "fulfilled") {
      summaryRef.current = summaryResult.value;
      setSummary(summaryResult.value);
      summaryErrorRef.current = null;
      setSummaryError(null);
    } else {
      allOk = false;
      const message = toDisplayError(summaryResult.reason);
      if (message !== null) {
        summaryErrorRef.current = message;
        setSummaryError(message);
      }
    }

    if (casesResult.status === "fulfilled") {
      casesRef.current = casesResult.value;
      setCases(casesResult.value);
      casesErrorRef.current = null;
      setCasesError(null);
      collapseExpandedIfMissing(casesResult.value);
    } else {
      allOk = false;
      const message = toDisplayError(casesResult.reason);
      if (message !== null) {
        casesErrorRef.current = message;
        setCasesError(message);
      }
    }

    setSummaryLoading(false);
    setCasesLoading(false);

    if (allOk) {
      markUpdated();
      setUpdateError(null);
    } else if (hadData) {
      setUpdateError(errorWithTime(lastUpdatedRef.current));
    }
  }

  async function loadRunsFlow(): Promise<void> {
    abortAllDataRequests();
    setRunsLoading(true);
    setRunsError(null);
    setUpdateError(null);
    setNotice(null);
    summaryErrorRef.current = null;
    setSummaryError(null);
    casesErrorRef.current = null;
    setCasesError(null);

    const url = parseUrlState(window.location.search);
    let fetchedRuns: Run[];
    try {
      fetchedRuns = await getRuns();
    } catch (error) {
      const message = toDisplayError(error);
      if (mountedRef.current && message !== null) {
        setRunsLoading(false);
        setRunsError(message);
      }
      return;
    }
    if (!mountedRef.current) return;

    runsRef.current = fetchedRuns;
    setRuns(fetchedRuns);
    setRunsLoadedOnce(true);
    setRunsLoading(false);

    if (fetchedRuns.length === 0) {
      // E5 / B4：空清單不發 summary/cases 請求。
      selectedRef.current = null;
      setSelectedRunId(null);
      clearRunData();
      syncUrl(null);
      return;
    }

    const urlRunExists = url.runId !== null && fetchedRuns.some((run) => run.id === url.runId);
    const targetRunId = url.runId !== null ? url.runId : fetchedRuns[0].id;
    selectedRef.current = targetRunId;
    setSelectedRunId(targetRunId);
    syncUrl(targetRunId);

    await fetchRunData(targetRunId, {
      urlRunMissing: url.runId !== null && !urlRunExists,
    });
  }

  function handleReload(): void {
    if (runsLoading) return;
    void loadRunsFlow();
  }

  function handleRunChange(nextRunId: string): void {
    if (!nextRunId || nextRunId === selectedRef.current) return;
    selectedRef.current = nextRunId;
    setSelectedRunId(nextRunId);
    setNotice(null);
    syncUrl(nextRunId);
    void fetchRunData(nextRunId);
  }

  async function handleRefresh(): Promise<void> {
    if (runsLoading || summaryLoading || casesLoading || runsRef.current.length === 0) return;
    const previousUpdated = lastUpdatedRef.current;
    const previousSelected = selectedRef.current;

    setNotice(null);
    setUpdateError(null);
    setRunsLoading(true);

    let fetchedRuns: Run[];
    try {
      fetchedRuns = await getRuns();
    } catch (error) {
      const message = toDisplayError(error);
      if (!mountedRef.current) return;
      setRunsLoading(false);
      if (message !== null) {
        setUpdateError(errorWithTime(previousUpdated));
      }
      return;
    }
    if (!mountedRef.current) return;

    if (fetchedRuns.length === 0) {
      // 更新後清單變空 → E5 空狀態為準，清空畫面資料。
      setRunsLoading(false);
      runsRef.current = [];
      setRuns([]);
      selectedRef.current = null;
      setSelectedRunId(null);
      clearRunData();
      setUpdateError(null);
      syncUrl(null);
      return;
    }

    let targetRunId = previousSelected;
    let runRemoved = false;
    if (targetRunId === null || !fetchedRuns.some((run) => run.id === targetRunId)) {
      targetRunId = fetchedRuns[0].id;
      runRemoved = true;
    }

    abortAllDataRequests();
    const controller = startRequest();
    setSummaryLoading(true);
    setCasesLoading(true);
    const [summaryResult, casesResult] = await Promise.allSettled([
      getSummary(targetRunId, controller.signal),
      getCases(targetRunId, controller.signal),
    ]);
    finishRequest(controller);
    if (controller.signal.aborted) {
      if (mountedRef.current) setRunsLoading(false);
      return;
    }
    if (!mountedRef.current) return;

    setRunsLoading(false);
    setSummaryLoading(false);
    setCasesLoading(false);

    const allOk = summaryResult.status === "fulfilled" && casesResult.status === "fulfilled";
    if (!allOk) {
      const reason =
        summaryResult.status === "rejected"
          ? summaryResult.reason
          : casesResult.status === "rejected"
            ? casesResult.reason
            : null;
      const message = toDisplayError(reason);
      if (message !== null) {
        setUpdateError(errorWithTime(previousUpdated));
      }
      return;
    }

    const nextSummary = summaryResult.value;
    const nextCases = casesResult.value;

    runsRef.current = fetchedRuns;
    setRuns(fetchedRuns);
    summaryRef.current = nextSummary;
    setSummary(nextSummary);
    casesRef.current = nextCases;
    setCases(nextCases);
    summaryErrorRef.current = null;
    setSummaryError(null);
    casesErrorRef.current = null;
    setCasesError(null);
    setUpdateError(null);
    markUpdated();
    collapseExpandedIfMissing(nextCases);

    if (runRemoved) {
      // E8：更新後選取場次消失 → 自動降級至最新場次並一次性提示。
      selectedRef.current = targetRunId;
      setSelectedRunId(targetRunId);
      syncUrl(targetRunId);
      setNotice("原本選擇的場次已不存在，已切回最新場次");
    }
  }

  async function retrySummary(): Promise<void> {
    const runId = selectedRef.current;
    if (!runId || summaryLoading) return;
    const controller = startRequest();
    setSummaryLoading(true);
    summaryErrorRef.current = null;
    setSummaryError(null);
    try {
      const result = await getSummary(runId, controller.signal);
      finishRequest(controller);
      if (controller.signal.aborted || !mountedRef.current) return;
      summaryRef.current = result;
      setSummary(result);
      setSummaryLoading(false);
      if (casesErrorRef.current === null) {
        markUpdated();
      }
    } catch (error) {
      finishRequest(controller);
      if (controller.signal.aborted || isAbortError(error) || !mountedRef.current) return;
      setSummaryLoading(false);
      const message = toDisplayError(error);
      if (message !== null) {
        summaryErrorRef.current = message;
        setSummaryError(message);
      }
    }
  }

  async function retryCases(): Promise<void> {
    const runId = selectedRef.current;
    if (!runId || casesLoading) return;
    const controller = startRequest();
    setCasesLoading(true);
    casesErrorRef.current = null;
    setCasesError(null);
    try {
      const result = await getCases(runId, controller.signal);
      finishRequest(controller);
      if (controller.signal.aborted || !mountedRef.current) return;
      casesRef.current = result;
      setCases(result);
      setCasesLoading(false);
      collapseExpandedIfMissing(result);
      if (summaryErrorRef.current === null) {
        markUpdated();
      }
    } catch (error) {
      finishRequest(controller);
      if (controller.signal.aborted || isAbortError(error) || !mountedRef.current) return;
      setCasesLoading(false);
      const message = toDisplayError(error);
      if (message !== null) {
        casesErrorRef.current = message;
        setCasesError(message);
      }
    }
  }

  function handleFilterChange(next: StatusFilter): void {
    if (next === statusRef.current) return;
    statusRef.current = next;
    setStatusFilter(next);
    syncUrl(selectedRef.current);
  }

  function handleToggleCase(caseId: string): void {
    const next = expandedRef.current === caseId ? null : caseId;
    expandedRef.current = next;
    setExpandedCaseId(next);
  }

  // 初始載入。
  useEffect(() => {
    mountedRef.current = true;
    void loadRunsFlow();
    return () => {
      mountedRef.current = false;
      abortAllDataRequests();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // 關鍵字 debounce 300ms（IME 選字期間不排程、不比對）。
  useEffect(() => {
    if (composingRef.current) return;
    const timer = window.setTimeout(() => {
      if (composingRef.current) return;
      keywordRef.current = keywordInput;
      setKeywordQuery(keywordInput);
      syncUrl(selectedRef.current);
    }, DEBOUNCE_MS);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [keywordInput, debounceNonce]);

  const visibleCases = useMemo(
    () => filterCases(cases, statusFilter, keywordQuery),
    [cases, statusFilter, keywordQuery],
  );

  const anyLoading = runsLoading || summaryLoading || casesLoading;
  const showInitialError = runsError !== null && !runsLoadedOnce;
  const showEmpty = runsLoadedOnce && !runsLoading && runsError === null && runs.length === 0;
  const showInitialSkeleton = !runsLoadedOnce && !runsError;

  function tabCount(filter: StatusFilter): string {
    if (!summary) return "–";
    if (filter === "all") return String(summary.total);
    if (filter === "passed") return String(summary.passed);
    if (filter === "failed") return String(summary.failed);
    return String(summary.notRun);
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            ◆
          </span>
          <div>
            <h1>測試驗收儀表板</h1>
            <p className="brand-sub">即時掌握各版本驗收通過率與失敗原因</p>
          </div>
        </div>
        <div className="toolbar">
          <label className="run-select-label">
            <span>版本／場次</span>
            <select
              className="run-select"
              data-testid="run-select"
              value={selectedRunId ?? ""}
              onChange={(event) => handleRunChange(event.target.value)}
              disabled={runsLoading || runs.length === 0}
            >
              {runs.length === 0 && <option value="">—</option>}
              {runs.map((run) => (
                <option key={run.id} value={run.id}>
                  {run.name}（v{run.version}）
                </option>
              ))}
            </select>
          </label>
          {runs.length > 0 && (
            <button
              type="button"
              className="button button-primary"
              data-testid="refresh-button"
              onClick={() => void handleRefresh()}
              disabled={anyLoading || runs.length === 0}
            >
              {anyLoading ? "更新中…" : "重新整理"}
            </button>
          )}
          {lastUpdatedAt && (
            <span className="updated-at" data-testid="last-updated">
              資料更新於 {formatHHmm(lastUpdatedAt)}
            </span>
          )}
        </div>
      </header>

      <main className="content">
        {notice && (
          <div className="banner banner-info" role="status" data-testid="notice-banner">
            <span>{notice}</span>
            <button
              type="button"
              className="banner-close"
              aria-label="關閉提示"
              onClick={() => setNotice(null)}
            >
              ×
            </button>
          </div>
        )}

        {updateError && (
          <div className="banner banner-error" role="alert" data-testid="update-error">
            {updateError}
          </div>
        )}

        {showInitialError && (
          <section className="state-panel" data-testid="initial-error">
            <div className="state-icon error" aria-hidden="true">
              !
            </div>
            <h2>無法載入儀表板</h2>
            <p className="state-message">{runsError}</p>
            <p className="state-hint">請確認後端服務與匯出檔狀態後重新載入。</p>
            <button
              type="button"
              className="button button-primary"
              data-testid="reload-button"
              onClick={handleReload}
              disabled={runsLoading}
            >
              {runsLoading ? "重新載入中…" : "重新載入"}
            </button>
          </section>
        )}

        {showInitialSkeleton && (
          <section className="state-panel loading-panel" data-testid="initial-loading">
            <span className="skeleton skeleton-title" aria-hidden="true" />
            <div className="kpi-grid">
              {Array.from({ length: 5 }).map((_, index) => (
                <div key={index} className="kpi-card">
                  <span className="skeleton skeleton-label" aria-hidden="true" />
                  <span className="skeleton skeleton-value" aria-hidden="true" />
                </div>
              ))}
            </div>
            <div className="skeleton skeleton-block" aria-hidden="true" />
            <span className="loading-text">載入中…</span>
          </section>
        )}

        {showEmpty && (
          <>
            <section className="state-panel" data-testid="empty-runs">
              <div className="state-icon empty" aria-hidden="true">
                ◌
              </div>
              <h2>尚無驗收場次</h2>
              <p className="state-message">目前匯出檔中沒有任何驗收場次。</p>
              <p className="state-hint">請於新匯出產生後重新整理頁面。</p>
            </section>
            <section className="card disabled-filters" data-testid="disabled-controls" aria-disabled="true">
              <div className="filter-bar">
                <div className="filter-tabs">
                  {STATUS_TABS.map((tab) => (
                    <button key={tab.value} type="button" className="filter-tab" disabled>
                      {tab.label}
                      <span className="count-badge">–</span>
                    </button>
                  ))}
                </div>
                <input className="keyword-input" type="text" placeholder="搜尋測案編號或標題" disabled />
              </div>
              <p className="muted">場次清單為空，篩選與明細區已停用。</p>
            </section>
          </>
        )}

        {runsLoadedOnce && runs.length > 0 && (
          <>
            <KpiCards summary={summary} loading={summaryLoading} error={summaryError} onRetry={() => void retrySummary()} />

            <div className="dashboard-grid">
              <section className="card chart-card" aria-label="狀態分佈圖">
                <div className="card-header">
                  <h2>狀態分佈</h2>
                  {summaryLoading && <span className="pill">更新中…</span>}
                </div>
                {summary ? (
                  <StatusChart summary={summary} />
                ) : (
                  <div className="chart-placeholder">
                    {summaryLoading ? <span className="skeleton skeleton-block" aria-hidden="true" /> : "尚無統計資料"}
                  </div>
                )}
              </section>

              <section className="card cases-card" aria-label="測案明細">
                <div className="card-header">
                  <h2>測案明細</h2>
                  <span className="case-total">
                    {visibleCases.length} / {cases.length} 筆
                  </span>
                </div>

                <div className="filter-bar">
                  <div className="filter-tabs" role="tablist" aria-label="狀態篩選">
                    {STATUS_TABS.map((tab) => (
                      <button
                        key={tab.value}
                        type="button"
                        role="tab"
                        aria-selected={statusFilter === tab.value}
                        className={`filter-tab ${statusFilter === tab.value ? "is-active" : ""}`}
                        data-testid={`filter-${tab.value}`}
                        onClick={() => handleFilterChange(tab.value)}
                      >
                        {tab.label}
                        <span className="count-badge">{tabCount(tab.value)}</span>
                      </button>
                    ))}
                  </div>
                  <input
                    className="keyword-input"
                    type="text"
                    data-testid="keyword-input"
                    placeholder="搜尋測案編號或標題…"
                    aria-label="關鍵字搜尋測案"
                    value={keywordInput}
                    onChange={(event) => setKeywordInput(event.target.value)}
                    onCompositionStart={() => {
                      composingRef.current = true;
                    }}
                    onCompositionEnd={(event) => {
                      composingRef.current = false;
                      setKeywordInput(event.currentTarget.value);
                      setDebounceNonce((value) => value + 1);
                    }}
                  />
                </div>

                <CaseList
                  cases={cases}
                  visibleCases={visibleCases}
                  loading={casesLoading}
                  error={casesError}
                  expandedCaseId={expandedCaseId}
                  onToggle={handleToggleCase}
                  onRetry={() => void retryCases()}
                />
              </section>
            </div>
          </>
        )}
      </main>
      <footer className="footer">唯讀檢視 · 資料來源：SpecFlow 驗收紀錄匯出檔</footer>
    </div>
  );
}
