import type { Summary } from "../types";
import { passRatePercent } from "../filters";

interface KpiCardsProps {
  summary: Summary | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
}

const KPIS: {
  key: "passRate" | "total" | "passed" | "failed" | "notRun";
  label: string;
  tone: string;
  testId: string;
  format: (summary: Summary) => string;
}[] = [
  {
    key: "passRate",
    label: "通過率",
    tone: "accent",
    testId: "kpi-pass-rate",
    format: (s) => passRatePercent(s.passRate),
  },
  { key: "total", label: "測案總數", tone: "neutral", testId: "kpi-total", format: (s) => String(s.total) },
  { key: "passed", label: "通過", tone: "passed", testId: "kpi-passed", format: (s) => String(s.passed) },
  { key: "failed", label: "失敗", tone: "failed", testId: "kpi-failed", format: (s) => String(s.failed) },
  { key: "notRun", label: "未測", tone: "notrun", testId: "kpi-not-run", format: (s) => String(s.notRun) },
];

export function KpiCards({ summary, loading, error, onRetry }: KpiCardsProps) {
  const hasSummary = summary !== null;
  return (
    <section className="kpi-section" aria-label="驗收統計摘要">
      <div className={`kpi-grid ${loading && hasSummary ? "is-refreshing" : ""}`}>
        {KPIS.map((kpi) => {
          const value = summary ? kpi.format(summary) : "—";
          const showSkeleton = loading && !hasSummary;
          return (
            <article key={kpi.key} className={`kpi-card tone-${kpi.tone}`}>
              <span className="kpi-label">{kpi.label}</span>
              {showSkeleton ? (
                <span className="skeleton skeleton-value" aria-hidden="true" />
              ) : (
                <span className={`kpi-value ${kpi.tone === "accent" ? "kpi-pass-rate" : ""}`} data-testid={kpi.testId}>
                  {value}
                </span>
              )}
            </article>
          );
        })}
      </div>
      {loading && hasSummary && (
        <div className="inline-loading" data-testid="summary-refreshing">
          統計更新中…
        </div>
      )}
      {loading && !hasSummary && !error && (
        <div className="inline-loading" data-testid="summary-loading">
          統計載入中…
        </div>
      )}
      {error && (
        <div className="block-error" role="alert" data-testid="summary-error">
          <span>統計摘要載入失敗：{error}</span>
          <button
            type="button"
            className="button button-small"
            data-testid="retry-summary"
            onClick={onRetry}
            disabled={loading}
          >
            重試
          </button>
        </div>
      )}
    </section>
  );
}
