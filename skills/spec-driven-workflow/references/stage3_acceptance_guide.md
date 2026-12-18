# Stage 3：實作後驗收與回饋閉環指南

規格的價值在於可驗證。程式碼實作完成後，必須回到凍結的 `SPEC.md` 逐條對照 Ch8 測案，禁止以「看起來可以動」取代結構化驗收。

---

## 0. Pre-Flight Check（強制：實作目錄與邊界檢查）

進入驗收前，**必須先確認實作程式碼的合法邊界**：
1. 檢查 `spec_get_status` 回傳的 `workspacePath`；若為空，僅檢查使用者當前所在的工作目錄。
2. **嚴禁往上層目錄（如 `~/projects`、`$HOME`）或無關專案廣搜程式碼**，不可因 endpoint 名稱巧合（例如 `/api/rooms`）就讀取其他專案的檔案。
3. 若 `workspacePath` 為空且當前工作目錄為空或找不到對應實作，**立即停止並詢問使用者**：
   - (a) 提供既有實作的目錄路徑（並呼叫 `project_update` 寫入 `workspace_path`）
   - (b) 先依 `SPEC.md` 在指定目錄完成實作後再進入 Stage 3
   - (c) 僅先透過 `spec_get_version` 匯出 `SPEC.md`

---

## 1. 取得驗收清單

- 呼叫 `spec_acceptance_list(project, version_number)` 取得 Ch8 全部測案、`case_id` 與目前的 `acceptanceRevision`。
- 核對測案清單是否同時涵蓋正向流程、邊界輸入、查無資料、失敗重試與更新狀態。

---

## 2. 執行驗證與證據記錄原則

對每一筆測案記錄三個欄位：
- `status`：
  - `passed`：實際執行並符合預期結果。
  - `failed`：實際行為與規格不符，須於 `actual` 與 `notes` 寫明重現步驟與差異。
  - `not-run`：尚未執行或環境受限無法執行（**絕對不可將未執行的項目標為 `passed`**）。
- `actual`：填寫具體觀察證據（例如自動測試指令與輸出摘要、HTTP 回應狀態、畫面欄位值或截圖檔名）。
- `notes`：記錄修正動作與複驗結果。

---

## 3. 發現規格盲點時的處理流程（Spec-Code 雙向同步）

實作或驗收階段常會發現當初 `SPEC.md` 未預見的技術細節（例如 `maxlength` 截斷含空白的貼上字串）。此時嚴禁只改程式碼不改規格：

1. 先記錄失敗原因於驗收備註。
2. 透過 `spec_update_chapter`（與必要模組）同步修訂草稿中的對應規則與測案。
3. 呼叫 `spec_freeze_spec` 產生新修訂版 `SPEC.md`（例如 `0.2.0` → `0.2.1`），並在專案 `CHANGELOG.md` 同步記錄版本與原因。
4. 修正程式碼並重跑全部回歸測試，再更新驗收狀態。

---

## 4. 匯出驗收報告

- 呼叫 `spec_acceptance_record` 寫入最終結果。
- 呼叫 `spec_export_test_report` 產出標準 Markdown 報告，寫入目標專案的 `reports/TEST-YYYYMMDD.md`。
