import type { CaseItem } from "../types";
import { STATUS_LABEL } from "../filters";
import { formatHHmm } from "../time";

interface CaseListProps {
  cases: CaseItem[];
  visibleCases: CaseItem[];
  loading: boolean;
  error: string | null;
  expandedCaseId: string | null;
  onToggle: (caseId: string) => void;
  onRetry: () => void;
}

export function CaseList({
  cases,
  visibleCases,
  loading,
  error,
  expandedCaseId,
  onToggle,
  onRetry,
}: CaseListProps) {
  const showSkeleton = loading && cases.length === 0;
  const showEmptyState = !loading && !error && visibleCases.length === 0;

  return (
    <div className="case-list-container">
      {error && (
        <div className="block-error" role="alert" data-testid="cases-error">
          <span>測案明細載入失敗：{error}</span>
          <button
            type="button"
            className="button button-small"
            data-testid="retry-cases"
            onClick={onRetry}
            disabled={loading}
          >
            重試
          </button>
        </div>
      )}

      {showSkeleton && (
        <div className="case-skeleton" data-testid="cases-loading" aria-hidden="true">
          {Array.from({ length: 5 }).map((_, index) => (
            <div key={index} className="skeleton skeleton-row" />
          ))}
        </div>
      )}

      {loading && cases.length > 0 && (
        <div className="inline-loading" data-testid="cases-refreshing">
          明細更新中…
        </div>
      )}

      {visibleCases.length > 0 && (
        <ul className={`case-list ${loading && cases.length > 0 ? "is-refreshing" : ""}`} data-testid="case-list">
          {visibleCases.map((item) => {
            const expanded = expandedCaseId === item.id;
            return (
              <li
                key={item.id}
                className={`case-row status-${item.status} ${expanded ? "is-expanded" : ""}`}
                data-testid={`case-row-${item.id}`}
              >
                <button
                  type="button"
                  className="case-row-button"
                  aria-expanded={expanded}
                  onClick={() => onToggle(item.id)}
                >
                  <span className="case-id">{item.id}</span>
                  <span className="case-title">{item.title}</span>
                  <span className={`status-badge status-${item.status}`}>{STATUS_LABEL[item.status]}</span>
                  <span className="case-time">{formatHHmm(item.checkedAt)}</span>
                  <span className="chevron" aria-hidden="true">
                    {expanded ? "▲" : "▼"}
                  </span>
                </button>
                {expanded && (
                  <div className="case-detail" data-testid={`case-detail-${item.id}`}>
                    <div className="detail-item">
                      <span className="detail-label">失敗原因與證據</span>
                      <span className="detail-value">{item.failureReason ?? "無失敗原因"}</span>
                    </div>
                    <div className="detail-item">
                      <span className="detail-label">驗證時間</span>
                      <span className="detail-value">{item.checkedAt}</span>
                    </div>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}

      {showEmptyState && (
        <div className="empty-inline" data-testid="case-empty">
          <p>{cases.length === 0 ? "此場次尚無測案" : "查無符合測案"}</p>
          <span>調整狀態篩選或清除關鍵字試試看</span>
        </div>
      )}
    </div>
  );
}
