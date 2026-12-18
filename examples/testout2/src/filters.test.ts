import { describe, expect, it } from "vitest";
import { filterCases, passRatePercent } from "./filters";
import type { CaseItem } from "./types";

const cases: CaseItem[] = [
  {
    id: "TC-001",
    title: "登錄成功建立帳戶",
    status: "passed",
    failureReason: null,
    checkedAt: "2026-12-17T15:58:00Z",
  },
  {
    id: "TC-002",
    title: "重複註冊顯示錯誤",
    status: "failed",
    failureReason: "預期 E409，實際回 500",
    checkedAt: "2026-12-17T15:59:00Z",
  },
  {
    id: "TC-003",
    title: "Logout clears session",
    status: "not-run",
    failureReason: null,
    checkedAt: "2026-12-17T15:50:00Z",
  },
];

describe("filterCases", () => {
  it("statusFilter=all 且空白關鍵字回傳全部", () => {
    expect(filterCases(cases, "all", "")).toHaveLength(3);
    expect(filterCases(cases, "all", "   ")).toHaveLength(3);
  });

  it("依狀態篩選", () => {
    expect(filterCases(cases, "failed", "").map((c) => c.id)).toEqual(["TC-002"]);
    expect(filterCases(cases, "not-run", "").map((c) => c.id)).toEqual(["TC-003"]);
  });

  it("關鍵字比對前 trim、忽略大小寫、以 substring 比對 id 與 title", () => {
    expect(filterCases(cases, "all", "  tc-00 ").map((c) => c.id)).toEqual(["TC-001", "TC-002", "TC-003"]);
    expect(filterCases(cases, "all", "LOGOUT").map((c) => c.id)).toEqual(["TC-003"]);
    expect(filterCases(cases, "all", "註冊").map((c) => c.id)).toEqual(["TC-002"]);
  });

  it("狀態與關鍵字同時套用（AND）", () => {
    expect(filterCases(cases, "failed", "登錄")).toEqual([]);
    expect(filterCases(cases, "failed", "註冊").map((c) => c.id)).toEqual(["TC-002"]);
  });
});

describe("passRatePercent", () => {
  it("以小數點後一位呈現百分比", () => {
    expect(passRatePercent(0.905)).toBe("90.5%");
    expect(passRatePercent(0)).toBe("0.0%");
    expect(passRatePercent(1)).toBe("100.0%");
  });
});
