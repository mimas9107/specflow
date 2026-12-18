import { expect, test, type Page } from "@playwright/test";
import fs from "node:fs";
import { exportFilePath, resetExportDir, clearExportDir } from "./helpers";

const row = (id: string) => `[data-testid="case-row-${id}"]`;

function trackApiRequests(page: Page): string[] {
  const paths: string[] = [];
  page.on("request", (request) => {
    const url = request.url();
    if (url.includes("/api/")) {
      paths.push(new URL(url).pathname);
    }
  });
  return paths;
}

async function openDashboard(page: Page): Promise<void> {
  await page.goto("/");
  await expect(page.getByTestId("kpi-pass-rate")).toBeVisible();
}

test.beforeEach(() => {
  resetExportDir();
});

// ===========================================================================
// A 類：正向（A1–A6）
// ===========================================================================

test("A1 首次載入自動選場次", async ({ page }) => {
  const api = trackApiRequests(page);
  await openDashboard(page);

  await expect(page.getByTestId("run-select")).toHaveValue("run-2026-12-17");
  await expect(page).toHaveURL(/runId=run-2026-12-17/);
  await expect(page.getByTestId("kpi-pass-rate")).toHaveText("40.0%");
  await expect(page.getByTestId("kpi-total")).toHaveText("5");
  await expect(page.locator(row("TC-002"))).toBeVisible();

  // GET /api/runs 為第一個請求，之後才平行 GET summary 與 cases。
  expect(api[0]).toBe("/api/runs");
  expect(api).toContain("/api/runs/run-2026-12-17/summary");
  expect(api).toContain("/api/runs/run-2026-12-17/cases");
});

test("A2 切換場次同步資料與 URL", async ({ page }) => {
  const api = trackApiRequests(page);
  await openDashboard(page);

  await page.getByTestId("run-select").selectOption("run-2026-12-10");

  await expect(page).toHaveURL(/runId=run-2026-12-10/);
  await expect(page.getByTestId("kpi-total")).toHaveText("3");
  await expect(page.getByTestId("kpi-pass-rate")).toHaveText("66.7%");
  await expect(page.locator(row("TC-101"))).toBeVisible();
  expect(api).toContain("/api/runs/run-2026-12-10/summary");
  expect(api).toContain("/api/runs/run-2026-12-10/cases");
});

test("A3 狀態篩選純本地過濾", async ({ page }) => {
  const api = trackApiRequests(page);
  await openDashboard(page);
  const before = api.length;

  await page.getByTestId("filter-failed").click();

  await expect(page.getByTestId("filter-failed")).toHaveAttribute("aria-selected", "true");
  await expect(page.locator(row("TC-002"))).toBeVisible();
  await expect(page.locator(row("TC-004"))).toBeVisible();
  await expect(page.locator(row("TC-001"))).toBeHidden();
  await expect(page.locator(row("TC-005"))).toBeHidden();
  await expect(page).toHaveURL(/status=failed/);
  expect(api.length).toBe(before);
});

test("A4 關鍵字 debounce 與 IME 防護", async ({ page }) => {
  await openDashboard(page);
  const input = page.getByTestId("keyword-input");

  // debounce：輸入後立即仍未過濾，300ms 後才套用。
  await input.fill("  TC-002  ");
  await expect(page.locator(row("TC-001"))).toBeVisible();
  await expect(page.locator(row("TC-001"))).toBeHidden();
  await expect(page.locator(row("TC-002"))).toBeVisible();
  await expect(page).toHaveURL(/q=/);

  // 清空並等待還原全部。
  await input.fill("");
  await expect(page.locator(row("TC-001"))).toBeVisible();

  // IME 選字期間不比對、不重繪清單。
  await page.evaluate(() => {
    const element = document.querySelector('[data-testid="keyword-input"]') as HTMLInputElement;
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!;
    element.dispatchEvent(new CompositionEvent("compositionstart", { bubbles: true }));
    setter.call(element, "TC-004");
    element.dispatchEvent(new Event("input", { bubbles: true }));
  });
  await page.waitForTimeout(500);
  await expect(page.locator(row("TC-001"))).toBeVisible();

  await page.evaluate(() => {
    const element = document.querySelector('[data-testid="keyword-input"]') as HTMLInputElement;
    element.dispatchEvent(new CompositionEvent("compositionend", { bubbles: true, data: "TC-004" }));
  });
  await expect(page.locator(row("TC-001"))).toBeHidden({ timeout: 2000 });
  await expect(page.locator(row("TC-004"))).toBeVisible();
});

test("A5 展開失敗測案", async ({ page }) => {
  const api = trackApiRequests(page);
  await openDashboard(page);
  const before = api.length;

  await page.locator(`${row("TC-002")} button`).click();
  const detail = page.getByTestId("case-detail-TC-002");
  await expect(detail).toBeVisible();
  await expect(detail).toContainText("預期 E409，實際回 500");
  await expect(detail).toContainText("2026-12-17T15:59:00Z");
  expect(api.length).toBe(before);

  await page.locator(`${row("TC-002")} button`).click();
  await expect(detail).toHaveCount(0);
  expect(api.length).toBe(before);
});

test("A6 重新整理保留狀態", async ({ page }) => {
  await openDashboard(page);

  await page.getByTestId("filter-passed").click();
  await page.getByTestId("keyword-input").fill("TC-00");
  await expect(page.locator(row("TC-002"))).toBeHidden();
  await expect(page.locator(row("TC-001"))).toBeVisible();
  await expect(page.locator(row("TC-003"))).toBeVisible();
  await expect(page.getByTestId("last-updated")).toBeVisible();

  await page.getByTestId("refresh-button").click();
  await expect(page.getByTestId("refresh-button")).toBeEnabled();
  await expect(page.getByTestId("refresh-button")).toHaveText("重新整理");

  await expect(page.getByTestId("filter-passed")).toHaveAttribute("aria-selected", "true");
  await expect(page.getByTestId("keyword-input")).toHaveValue("TC-00");
  await expect(page.getByTestId("run-select")).toHaveValue("run-2026-12-17");
  await expect(page.locator(row("TC-001"))).toBeVisible();
  await expect(page.locator(row("TC-003"))).toBeVisible();
  await expect(page.locator(row("TC-002"))).toBeHidden();
  await expect(page).toHaveURL(/status=passed/);
  await expect(page).toHaveURL(/q=TC-00/);
  await expect(page.getByTestId("last-updated")).toContainText("資料更新於");
});

// ===========================================================================
// B 類：邊界（B1–B4）
// ===========================================================================

test("B1 關鍵字無符合", async ({ page }) => {
  const api = trackApiRequests(page);
  await openDashboard(page);
  const before = api.length;

  await page.getByTestId("keyword-input").fill("不存在的測案關鍵字");
  await expect(page.getByTestId("case-empty")).toBeVisible();
  await expect(page.getByTestId("case-empty")).toContainText("查無符合測案");
  expect(api.length).toBe(before);
});

test("B2 重複選同一場次", async ({ page }) => {
  const api = trackApiRequests(page);
  await openDashboard(page);
  const before = api.length;

  await page.getByTestId("run-select").selectOption("run-2026-12-17");
  await page.waitForTimeout(150);

  await expect(page.getByTestId("run-select")).toHaveValue("run-2026-12-17");
  await expect(page).toHaveURL(/runId=run-2026-12-17/);
  expect(api.length).toBe(before);
});

test("B3 快速連續切換場次", async ({ page }) => {
  const runs = [1, 2, 3, 4, 5].map((i) => ({
    id: `run-${i}`,
    name: `v0.1.${i} 驗收`,
    version: `0.1.${i}`,
    createdAt: `2026-12-${String(10 + i).padStart(2, "0")}T10:00:00Z`,
  }));

  await page.route(/\/api\/runs$/, (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ runs }) }),
  );
  await page.route(/\/api\/runs\/(run-\d+)\/summary$/, async (route) => {
    const id = route.request().url().match(/run-(\d+)\/summary$/)![0].split("/")[0];
    const index = Number(id.split("-")[1]);
    // 先選的場次回應較慢，若無 AbortController 就會被舊回應覆蓋。
    await new Promise((resolve) => setTimeout(resolve, (6 - index) * 150));
    try {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          runId: id,
          total: index,
          passed: index,
          failed: 0,
          notRun: 0,
          passRate: 1,
        }),
      });
    } catch {
      /* 請求已被 AbortController 取消 */
    }
  });
  await page.route(/\/api\/runs\/(run-\d+)\/cases$/, async (route) => {
    const match = route.request().url().match(/run-(\d+)\/cases$/);
    const index = Number(match![1]);
    await new Promise((resolve) => setTimeout(resolve, (6 - index) * 150));
    try {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          cases: [
            {
              id: `TC-${index}`,
              title: `測案 run-${index}`,
              status: "passed",
              failureReason: null,
              checkedAt: "2026-12-17T15:00:00Z",
            },
          ],
        }),
      });
    } catch {
      /* 請求已被 AbortController 取消 */
    }
  });

  await openDashboard(page);
  await expect(page.locator(row("TC-1"))).toBeVisible();

  // 1 秒內連續切換 run-1→run-2→…→run-5。
  for (const i of [2, 3, 4, 5]) {
    await page.getByTestId("run-select").selectOption(`run-${i}`);
  }

  await expect(page.getByTestId("run-select")).toHaveValue("run-5");
  await expect(page.getByTestId("kpi-total")).toHaveText("5");
  await expect(page.locator(row("TC-5"))).toBeVisible();
  await expect(page.locator(row("TC-1"))).toHaveCount(0);
  await page.waitForTimeout(900);
  await expect(page.getByTestId("summary-error")).toHaveCount(0);
  await expect(page.getByTestId("cases-error")).toHaveCount(0);
  await expect(page.getByTestId("update-error")).toHaveCount(0);
});

test("B4 場次清單為空", async ({ page }) => {
  clearExportDir();
  const api = trackApiRequests(page);

  await page.goto("/");
  await expect(page.getByTestId("empty-runs")).toBeVisible();
  await expect(page.getByTestId("empty-runs")).toContainText("尚無驗收場次");
  await expect(page.getByTestId("run-select")).toBeDisabled();
  await expect(page.getByTestId("refresh-button")).toHaveCount(0);
  await expect(page.getByTestId("disabled-controls").locator("input")).toBeDisabled();
  expect(api.filter((path) => path.includes("/summary") || path.includes("/cases"))).toEqual([]);
});

// ===========================================================================
// C 類：查無與衝突（C1–C2）
// ===========================================================================

test("C1 URL 場次查無", async ({ page }) => {
  await page.goto("/?runId=not-exist&status=failed&q=TC");

  await expect(page.getByTestId("notice-banner")).toContainText("連結指定的場次不存在");
  await expect(page.getByTestId("run-select")).toHaveValue("run-2026-12-17");

  const url = new URL(page.url());
  expect(url.searchParams.get("runId")).toBe("run-2026-12-17");
  expect(url.searchParams.get("status")).toBe("failed");
  expect(url.searchParams.get("q")).toBe("TC");

  await expect(page.locator(row("TC-002"))).toBeVisible();
  await expect(page.locator(row("TC-004"))).toBeVisible();
  await expect(page.locator(row("TC-001"))).toBeHidden();
});

test("C2 統計以後端為準", async ({ page }) => {
  await page.route(/\/api\/runs\/[^/]+\/summary$/, (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      // 刻意讓 total 與三個狀態加總不一致、passRate 也與 38/42 不同，驗證前端不自行重算。
      body: JSON.stringify({
        runId: "run-2026-12-17",
        total: 42,
        passed: 38,
        failed: 3,
        notRun: 1,
        passRate: 0.805,
      }),
    }),
  );

  await openDashboard(page);
  await expect(page.getByTestId("kpi-total")).toHaveText("42");
  await expect(page.getByTestId("kpi-passed")).toHaveText("38");
  await expect(page.getByTestId("kpi-failed")).toHaveText("3");
  await expect(page.getByTestId("kpi-not-run")).toHaveText("1");
  await expect(page.getByTestId("kpi-pass-rate")).toHaveText("80.5%");
});

// ===========================================================================
// D 類：載入失敗與重試（D1–D6）
// ===========================================================================

test("D1 首次載入失敗（E1）", async ({ page }) => {
  const api = trackApiRequests(page);
  await page.route(/\/api\/runs$/, (route) =>
    route.fulfill({
      status: 503,
      contentType: "application/json",
      body: JSON.stringify({
        error: { code: "SOURCE_UNAVAILABLE", message: "測試結果來源目前無法讀取" },
      }),
    }),
  );

  await page.goto("/");
  await expect(page.getByTestId("initial-error")).toContainText("無法讀取測試結果來源");
  await expect(page.getByTestId("reload-button")).toBeVisible();

  await page.unroute(/\/api\/runs$/);
  await page.getByTestId("reload-button").click();
  await expect(page.getByTestId("kpi-pass-rate")).toBeVisible();
  await expect(page.getByTestId("kpi-total")).toHaveText("5");
  expect(api).toContain("/api/runs/run-2026-12-17/summary");
  expect(api).toContain("/api/runs/run-2026-12-17/cases");
});

test("D2 局部載入失敗（E2）", async ({ page }) => {
  const api = trackApiRequests(page);
  let summaryCalls = 0;
  await page.route(/\/api\/runs\/run-2026-12-17\/summary$/, async (route) => {
    summaryCalls += 1;
    if (summaryCalls === 1) {
      await route.fulfill({
        status: 503,
        contentType: "application/json",
        body: JSON.stringify({
          error: { code: "SOURCE_UNAVAILABLE", message: "測試結果來源目前無法讀取" },
        }),
      });
    } else {
      await route.continue();
    }
  });

  await page.goto("/");
  await expect(page.getByTestId("summary-error")).toContainText("無法讀取測試結果來源");
  await expect(page.getByTestId("run-select")).toHaveValue("run-2026-12-17");
  await expect(page.locator(row("TC-002"))).toBeVisible();
  const casesBefore = api.filter((path) => path.endsWith("/cases")).length;

  await page.getByTestId("retry-summary").click();
  await expect(page.getByTestId("kpi-pass-rate")).toHaveText("40.0%");
  await expect(page.getByTestId("summary-error")).toHaveCount(0);
  expect(summaryCalls).toBe(2);
  expect(api.filter((path) => path.endsWith("/cases")).length).toBe(casesBefore);
});

test("D3 更新失敗保留舊資料（E3）", async ({ page }) => {
  await openDashboard(page);
  const updatedText = (await page.getByTestId("last-updated").textContent()) ?? "";
  const updatedHHmm = updatedText.match(/(\d{1,2}:\d{2})/)![1];

  await page.getByTestId("filter-failed").click();
  await page.locator(`${row("TC-002")} button`).click();
  await expect(page.getByTestId("case-detail-TC-002")).toBeVisible();

  await page.route(
    /\/api\/runs$/,
    (route) =>
      route.fulfill({
        status: 503,
        contentType: "application/json",
        body: JSON.stringify({
          error: { code: "SOURCE_UNAVAILABLE", message: "測試結果來源目前無法讀取" },
        }),
      }),
    { times: 1 },
  );

  await page.getByTestId("refresh-button").click();
  await expect(page.getByTestId("update-error")).toContainText("更新失敗，目前顯示舊資料");
  await expect(page.getByTestId("update-error")).toContainText(updatedHHmm);

  // 舊資料、篩選與展開狀態全部保留。
  await expect(page.getByTestId("kpi-pass-rate")).toHaveText("40.0%");
  await expect(page.getByTestId("filter-failed")).toHaveAttribute("aria-selected", "true");
  await expect(page.locator(row("TC-002"))).toBeVisible();
  await expect(page.locator(row("TC-001"))).toBeHidden();
  await expect(page.getByTestId("case-detail-TC-002")).toBeVisible();
  await expect(page.getByTestId("refresh-button")).toBeEnabled();

  // 再按一次重新整理可恢復。
  await page.getByTestId("refresh-button").click();
  await expect(page.getByTestId("update-error")).toHaveCount(0);
  await expect(page.getByTestId("refresh-button")).toBeEnabled();
});

test("D4 請求被取消靜默（E6）", async ({ page }) => {
  await openDashboard(page);

  // 較舊場次的回應延遲 800ms；切過去後立即切回，讓它被 AbortController 取消。
  await page.route(/\/api\/runs\/run-2026-12-10\/(summary|cases)$/, async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 800));
    try {
      await route.continue();
    } catch {
      /* 請求已被取消 */
    }
  });

  await page.getByTestId("run-select").selectOption("run-2026-12-10");
  await page.getByTestId("run-select").selectOption("run-2026-12-17");

  await expect(page.getByTestId("run-select")).toHaveValue("run-2026-12-17");
  await expect(page.locator(row("TC-005"))).toBeVisible();
  await expect(page).toHaveURL(/runId=run-2026-12-17/);

  await page.waitForTimeout(1000);
  await expect(page.getByTestId("summary-error")).toHaveCount(0);
  await expect(page.getByTestId("cases-error")).toHaveCount(0);
  await expect(page.getByTestId("update-error")).toHaveCount(0);
  await expect(page.getByTestId("kpi-total")).toHaveText("5");
});

test("D5 匯出檔損壞（E7）", async ({ page }) => {
  const brokenFile = exportFilePath("broken.json");
  fs.writeFileSync(brokenFile, "{ not valid json", "utf8");

  // 後端回 503 與統一 error envelope。
  const apiResponse = await page.request.get("http://127.0.0.1:8080/api/runs");
  expect(apiResponse.status()).toBe(503);
  const envelope = await apiResponse.json();
  expect(envelope.error.code).toBe("SOURCE_UNAVAILABLE");

  await page.goto("/");
  await expect(page.getByTestId("initial-error")).toContainText("無法讀取測試結果來源");
  await expect(page.getByTestId("reload-button")).toBeVisible();

  fs.rmSync(brokenFile, { force: true });
  await page.getByTestId("reload-button").click();
  await expect(page.getByTestId("kpi-pass-rate")).toHaveText("40.0%");

  // 更新時匯出檔又損壞：保留舊資料。
  fs.writeFileSync(brokenFile, "{ not valid json", "utf8");
  await page.getByTestId("refresh-button").click();
  await expect(page.getByTestId("update-error")).toContainText("更新失敗，目前顯示舊資料");
  await expect(page.getByTestId("kpi-pass-rate")).toHaveText("40.0%");
  await expect(page.locator(row("TC-002"))).toBeVisible();
  fs.rmSync(brokenFile, { force: true });
});

test("D6 更新後選取消失降級（E8）", async ({ page }) => {
  await openDashboard(page);
  await page.locator(`${row("TC-004")} button`).click();
  await expect(page.getByTestId("case-detail-TC-004")).toBeVisible();

  // 匯出檔移除最新場次（含 TC-004）。
  fs.rmSync(exportFilePath("run-2026-12-17.json"), { force: true });
  await page.getByTestId("refresh-button").click();

  await expect(page.getByTestId("notice-banner")).toContainText("原本選擇的場次已不存在，已切回最新場次");
  await expect(page.getByTestId("run-select")).toHaveValue("run-2026-12-10");
  await expect(page).toHaveURL(/runId=run-2026-12-10/);
  await expect(page.getByTestId("case-detail-TC-004")).toHaveCount(0);
  await expect(page.locator(row("TC-101"))).toBeVisible();
  await expect(page.getByTestId("kpi-pass-rate")).toHaveText("66.7%");
});
