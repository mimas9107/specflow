import type { CaseItem, StatusFilter } from "./types";

/**
 * SPEC Ch3 keywordQuery / Ch5 R4：
 * - keywordQuery 比對前 trim、忽略大小寫、substring 比對 id 與 title
 * - 空白字串＝不過濾
 * - statusFilter 為 "all" 或特定狀態
 */
export function filterCases(
  cases: CaseItem[],
  statusFilter: StatusFilter,
  keywordQuery: string,
): CaseItem[] {
  const keyword = keywordQuery.trim().toLowerCase();
  return cases.filter((item) => {
    if (statusFilter !== "all" && item.status !== statusFilter) {
      return false;
    }
    if (keyword === "") {
      return true;
    }
    return (
      item.id.toLowerCase().includes(keyword) || item.title.toLowerCase().includes(keyword)
    );
  });
}

export function passRatePercent(passRate: number): string {
  return `${(passRate * 100).toFixed(1)}%`;
}

export const STATUS_LABEL: Record<string, string> = {
  passed: "通過",
  failed: "失敗",
  "not-run": "未測",
};
