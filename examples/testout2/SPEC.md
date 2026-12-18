---
name: "SPEC.md"
description: "測試驗收結果視覺化儀表板 功能規格（正式規格）"
created_date: "2026/12/17"
modified_date: "2026/12/17"
project_version: "0.1.0"
document_version: "0.1.0"
spec_stage: "spec"
---

# 測試驗收結果視覺化儀表板 規格文件

- **系統**：測試驗收儀表板系統
- **功能**：測試驗收結果視覺化儀表板
- **用途**：讓測試人員與 PM 一眼掌握各版本測試案例的通過／失敗分布、追蹤未驗收項目，並快速定位失敗原因
- **作者**：opencode/agent
- **文件版本**：0.1.0（正式規格 SPEC）
- **修訂來源**：`INIT.md` 0.1.0

> 本文件已經過語意一致性與技術可行性清洗審查，實作與測試以本文件為準。

## 1. 這次要做出什麼？

**使用對象**：測試人員、PM、開發 Lead——驗收階段需要即時掌握測案通過情況的專案關係人

**在哪個畫面或入口使用**：儀表板首頁（單頁）：頂部版本／場次選擇器、通過率 KPI 卡片列、狀態分佈圖、測案明細清單（可展開失敗原因）

**使用情境**：PM 在驗收會議前打開儀表板，切換到本次驗收的版本，先看通過率與失敗分布，再點開任一失敗測案查看錯誤訊息與重跑結果

### 使用者要完成的事情

- 選擇版本／驗收場次並載入該場次的測案統計
- 檢視通過率 KPI 與通過／失敗／未測的狀態分佈
- 依狀態篩選測案明細，展開查看失敗原因與證據
- 手動重新整理取得最新測試結果

### 本次包含的功能

- 單場次驗收統計總覽（通過率、各狀態數量）
- 測案明細清單與狀態篩選
- 失敗原因／證據展開檢視
- 手動重新整理

### 本次不包含的功能

- 使用者登入與角色權限（v1 內網唯讀開放）
- 自動排程觸發測試與 CI 整合
- 測案的新增／編輯／刪除（唯讀，不回寫）
- 跨版本通過率趨勢圖與通知推播

### 補充說明

唯讀儀表板：不提供測案新增／編輯／刪除；資料由後端 API 彙整既有測試結果。跨版本通過率趨勢圖明確排除於初版之外。

## 2. 系統對外或前後端要交換什麼資料？

**是否需要 API**：前端需要三樣：① 可選擇的場次清單 ② 單場次統計摘要（通過率與各狀態數量）③ 單場次測案明細（含狀態與失敗原因）

**資料取得方式**：SpecFlow 驗收紀錄：後端讀 spec_export_test_report 產出的驗收資料作為唯一事實來源

**API 拆分或合併的理由**：單場次量級小，採「整批明細 + 前端本地篩選」避免每次切篩選都打網路；場次清單與統計摘要拆成輕量端點，讓首屏只抓必要資料

### API

#### 取得場次清單

| 取得方式 | 路徑 | 用途 |
| --- | --- | --- |
| GET | `/api/runs` | 取得可選擇的驗收場次清單 |

送出的內容（Request）：
```json
{}
```

回傳的內容（Response）：
```json
{ "runs": [ { "id": "run-2026-12-17", "name": "v0.1.3 驗收", "version": "0.1.3", "createdAt": "2026-12-17T16:00:00Z" } ] }
```

失敗時回傳：503 SOURCE_UNAVAILABLE：SpecFlow 驗收紀錄不可讀

#### 取得單場次統計摘要

| 取得方式 | 路徑 | 用途 |
| --- | --- | --- |
| GET | `/api/runs/{runId}/summary` | 單場次統計摘要（通過率與各狀態數量），passRate 由後端算好回傳 |

送出的內容（Request）：
```json
{ "runId": "run-2026-12-17" }
```

回傳的內容（Response）：
```json
{ "runId": "run-2026-12-17", "total": 42, "passed": 38, "failed": 3, "notRun": 1, "passRate": 0.905 }
```

失敗時回傳：404 NOT_FOUND：場次不存在；503 SOURCE_UNAVAILABLE：來源不可讀

#### 取得單場次測案明細

| 取得方式 | 路徑 | 用途 |
| --- | --- | --- |
| GET | `/api/runs/{runId}/cases` | 測案明細整批回傳，狀態與關鍵字篩選由前端本地執行；status 列舉為 passed \| failed \| not-run |

送出的內容（Request）：
```json
{ "runId": "run-2026-12-17" }
```

回傳的內容（Response）：
```json
{ "cases": [ { "id": "TC-001", "title": "登錄成功建立帳戶", "status": "passed", "failureReason": null, "checkedAt": "2026-12-17T15:58:00Z" } ] }
```

失敗時回傳：404 NOT_FOUND：場次不存在；503 SOURCE_UNAVAILABLE：來源不可讀

### 補充說明

全唯讀；統一 error envelope（404/503 + {error:{code,message}}；400 已刪除——格式不符與查無一律 404）；前端請求逾時 10 秒，逾時與斷網視為失敗並顯示前端固定文案「無法連線伺服器」（不外洩後端內部字串），首次／更新之分照 E1/E3；「重新整理」＝前端重新 GET，不新增寫入 API；passRate 由後端算好回傳

## 3. 資料與狀態要怎麼放？

### 核心領域資料

```json
{
  "runs": [
    { "id": "run-2026-12-17", "name": "v0.1.3 驗收", "version": "0.1.3", "createdAt": "2026-12-17T16:00:00Z" }
  ],
  "summary": { "runId": "run-2026-12-17", "total": 42, "passed": 38, "failed": 3, "notRun": 1, "passRate": 0.905 },
  "cases": [
    { "id": "TC-001", "title": "登錄成功建立帳戶", "status": "passed", "failureReason": null, "checkedAt": "2026-12-17T15:58:00Z" },
    { "id": "TC-002", "title": "重複註冊顯示錯誤", "status": "failed", "failureReason": "預期 E409，實際回 500", "checkedAt": "2026-12-17T15:59:00Z" }
  ]
}
```

| 欄位路徑 | 型別 | 必填 | 用途 | 範例值 |
| --- | --- | --- | --- | --- |
| `runs` | array | 是 | 可選擇的驗收場次清單（來自 GET /api/runs） | 陣列，0 筆 |
| `runs[]` | object | 是 | 單一場次摘要物件 | — |
| `runs[].id` | string | 是 | 場次代碼，即路徑參數 runId；字串避免格式綁死 | run-2026-12-17 |
| `runs[].name` | string | 是 | 場次顯示名稱（下拉選單文字） | v0.1.3 驗收 |
| `runs[].version` | string | 是 | 被驗收版本號；字串保留 0.1.3 完整格式 | 0.1.3 |
| `runs[].createdAt` | string | 是 | 場次建立時間（ISO 8601） | 2026-12-17T16:00:00Z |
| `summary` | object | 是 | 單場次統計摘要（來自 GET /api/runs/{runId}/summary） | — |
| `summary.runId` | string | 是 | 對應場次代碼 | run-2026-12-17 |
| `summary.total` | number | 是 | 測案總數 | 42 |
| `summary.passed` | number | 是 | 通過數 | 38 |
| `summary.failed` | number | 是 | 失敗數 | 3 |
| `summary.notRun` | number | 是 | 未測數 | 1 |
| `summary.passRate` | number | 是 | 通過率 0–1，由後端計算回傳避免前後端不一致 | 0.905 |
| `cases` | array | 是 | 測案明細整批（來自 GET /api/runs/{runId}/cases） | 陣列，0 筆 |
| `cases[]` | object | 是 | 單一測案 | — |
| `cases[].id` | string | 是 | 測案編號（TC- 前綴字串，用 number 會吃掉格式） | TC-001 |
| `cases[].title` | string | 是 | 測案標題 | 登錄成功建立帳戶 |
| `cases[].status` | string | 是 | 狀態列舉 passed \| failed \| not-run | passed |
| `cases[].failureReason` | string \| null | 是 | 失敗原因與證據；通過／未測時為 null | null |
| `cases[].checkedAt` | string | 是 | 最後驗證時間（ISO 8601） | 2026-12-17T15:58:00Z |

### 介面操作狀態

```json
{
  "selectedRunId": "run-2026-12-17",
  "statusFilter": "all",
  "keywordQuery": "",
  "expandedCaseId": null
}
```

| 欄位路徑 | 型別 | 必填 | 用途 | 範例值 |
| --- | --- | --- | --- | --- |
| `selectedRunId` | string | 是 | 目前選取的場次；首次載入自動選第一筆 | run-2026-12-17 |
| `statusFilter` | string | 是 | 狀態篩選 all \| passed \| failed \| not-run | all |
| `keywordQuery` | string | 是 | 關鍵字本地搜尋：比對前 trim、忽略大小寫、以 substring 比對 id 與 title；空白字串＝不過濾 | — |
| `expandedCaseId` | string \| null | 是 | 目前展開的明細 id；無展開為 null | null |

### 載入與錯誤狀態

```json
{
  "runsLoading": false,
  "summaryLoading": false,
  "casesLoading": false,
  "runsError": null,
  "summaryError": null,
  "casesError": null,
  "lastUpdatedAt": "2026-12-17T16:05:00Z"
}
```

| 欄位路徑 | 型別 | 必填 | 用途 | 範例值 |
| --- | --- | --- | --- | --- |
| `runsLoading` | boolean | 是 | 場次清單載入中旗標 | false |
| `summaryLoading` | boolean | 是 | 統計摘要載入中旗標 | false |
| `casesLoading` | boolean | 是 | 測案明細載入中旗標 | false |
| `runsError` | { code: string, message: string } \| null | 是 | 場次清單錯誤物件（對應 Ch2 error envelope）；無錯誤為 null | null |
| `summaryError` | { code: string, message: string } \| null | 是 | 統計摘要錯誤物件；無錯誤為 null | null |
| `casesError` | { code: string, message: string } \| null | 是 | 測案明細錯誤物件；無錯誤為 null | null |
| `lastUpdatedAt` | string | 是 | 最近一次成功更新時間，畫面顯示「資料更新於 …」 | 2026-12-17T16:05:00Z |

### 補充說明

三區切分：核心領域資料＝後端權威唯讀資料；介面操作狀態＝使用者操作產生，selectedRunId/statusFilter/keywordQuery 同步到 URL（重新整理與分享連結不丟狀態）；載入與錯誤狀態＝每資源獨立 loading/error，供 Ch6 區分首次載入失敗與更新失敗。代碼類欄位（id、version、runId、TC 編號）一律 string；範例為 null 的欄位已改寫為可空型別。

## 4. 哪個部分負責什麼？

### 責任分工

| 模組或組件名稱 | 負責什麼 | 外部提供什麼 | 操作後交回什麼 | 後端／底層負責什麼 |
| --- | --- | --- | --- | --- |
| 前端儀表板（SPA） | 渲染 KPI／狀態分佈圖／測案明細、本地篩選（狀態＋關鍵字）、URL 狀態同步、loading 與錯誤 UI、重新整理與重試按鈕、明細展開 | 後端三支 GET 回應（runs/summary/cases）與統一 error envelope；瀏覽器網址列 query 參數（重新整理或分享時還原狀態） | selectedRunId、statusFilter、keywordQuery、expandedCaseId（操作後同步到 URL 與元件狀態）；事件 runChange、filterChange、refreshClick、caseExpand | 不負責計算 passRate、不存取 SpecFlow 資料、不決定資料新鮮度 |
| 後端 API 服務 | 讀取 SpecFlow 驗收紀錄匯出檔、計算統計（含 passRate）、正規化為 Ch2 契約、產出統一 error envelope | SpecFlow 驗收紀錄匯出檔（唯一事實來源）；前端傳入的 runId 路徑參數 | GET /api/runs、GET /api/runs/{runId}/summary、GET /api/runs/{runId}/cases 回應體；404/503 + {error:{code,message}} | v1 無資料庫寫入、無 webhook 推送；每次請求重讀匯出檔、不做快取（Ch7 已定案） |
| SpecFlow 驗收紀錄（外部來源） | 提供驗收測案與結果的唯一事實來源 | Stage 3 驗收執行結果（由 spec_acceptance_record 回寫） | spec_export_test_report 產出的匯出檔，供後端讀取 | 由 SpecFlow CLI/MCP 服務負責產出；本系統不修改其內容、不即時推送（v1 靠手動重新整理） |

### 補充說明

涵蓋核對：前端 output 四欄（selectedRunId、statusFilter、keywordQuery、expandedCaseId）100% 涵蓋 Ch3 區域 2 全部欄位。前端不負責任何數學運算（passRate 由後端算）；後端為無狀態讀取（讀 SpecFlow 匯出檔，不碰內部資料庫）；v1 無 webhook，資料更新唯一手段是前端手動重新整理。

## 5. 操作或事件發生後，系統與畫面怎麼變？

### 操作規則

| 操作前狀態 | 使用者操作／觸發事件 | 系統處理 | 操作後結果 |
| --- | --- | --- | --- |
| 首次進入頁面（可能帶 URL 參數） | 頁面載入（含 URL 還原） | 讀網址列參數：有有效 runId 則採用，否則取第一個場次；GET runs 後平行 GET summary 與 cases | KPI 與明細渲染；載入中顯示骨架 |
| 已顯示某場次資料 | 切換場次選擇器（runChange）；🧭 重複選同一場次不觸發請求 | 更新 selectedRunId 並寫入 URL；AbortController 取消進行中的舊請求；重新 GET summary 與 cases，舊資料保留至新資料抵達 | 明細區顯示載入中後換上新資料；URL 反映新場次 |
| 明細已載入 | 切換狀態篩選（filterChange） | 更新 statusFilter 寫入 URL；純本地過濾，不打網路 | 清單與通過／失敗／未測計數徽章立即更新 |
| 明細已載入 | 輸入關鍵字（🧭 IME 選字期間不比對） | debounce 300ms 後更新 keywordQuery 寫入 URL；比對前 trim、忽略大小寫、以 substring 比對 id 與 title；空白字串不過濾 | 清單過濾；無符合時顯示「查無符合測案」空狀態 |
| 明細已載入 | 點擊測案列展開（caseExpand） | 切換 expandedCaseId；🧭 同列再按一次＝收合設回 null；不打網路 | 展開列顯示 failureReason 與驗證時間 |
| 已有部分或完整資料 | 按重新整理（refreshClick） | 保留篩選與選取狀態，重新 GET 三支；成功更新 lastUpdatedAt；失敗依 Ch6 例外表處理 | 成功→新資料與「資料更新於…」；失敗→舊資料保留並顯示錯誤與重試鈕 |
| 場次清單為空 | runs 載入完成且為空陣列 | 不發任何 summary／cases 請求 | 顯示「尚無驗收場次」空狀態文案；篩選器與明細區停用 |
| URL 帶 runId 參數 | GET summary 或 cases 回 404 NOT_FOUND | 回落第一個場次，並以 replaceState 修正 URL | 顯示一次性提示「連結指定的場次不存在」，其餘正常載入 |

### 流程圖

```mermaid
flowchart TD
  r0n0{"首次進入頁面（可能帶 URL 參數）"}
  r0n1["頁面載入（含 URL 還原）"]
  r0n2["讀網址列參數：有有效 runId 則採用，否則取第一個場次；GET runs 後平行 GET summary 與 cases"]
  r0n3["KPI 與明細渲染；載入中顯示骨架"]
  r1n0{"已顯示某場次資料"}
  r1n1["切換場次選擇器（runChange）；🧭 重複選同一場次不觸發請求"]
  r1n2["更新 selectedRunId 並寫入 URL；AbortController 取消進行中的舊請求；重新 GET summary 與 cases，舊資料保留至新資料抵達"]
  r1n3["明細區顯示載入中後換上新資料；URL 反映新場次"]
  r2n0{"明細已載入"}
  r2n1["切換狀態篩選（filterChange）"]
  r2n2["更新 statusFilter 寫入 URL；純本地過濾，不打網路"]
  r2n3["清單與通過／失敗／未測計數徽章立即更新"]
  r3n0{"明細已載入"}
  r3n1["輸入關鍵字（🧭 IME 選字期間不比對）"]
  r3n2["debounce 300ms 後更新 keywordQuery 寫入 URL；本地比對 id 與 title"]
  r3n3["清單過濾；無符合時顯示「查無符合測案」空狀態"]
  r4n0{"明細已載入"}
  r4n1["點擊測案列展開（caseExpand）"]
  r4n2["切換 expandedCaseId；🧭 同列再按一次＝收合設回 null；不打網路"]
  r4n3["展開列顯示 failureReason 與驗證時間"]
  r5n0{"已有部分或完整資料"}
  r5n1["按重新整理（refreshClick）"]
  r5n2["保留篩選與選取狀態，重新 GET 三支；成功更新 lastUpdatedAt；失敗依 Ch6 例外表處理"]
  r5n3["成功→新資料與「資料更新於…」；失敗→舊資料保留並顯示錯誤與重試鈕"]
  r6n0{"場次清單為空"}
  r6n1["runs 載入完成且為空陣列"]
  r6n2["不發任何 summary／cases 請求"]
  r6n3["顯示空狀態文案；篩選器與明細區停用"]
  r7n0{"URL 帶 runId 參數"}
  r7n1["GET summary 或 cases 回 404 NOT_FOUND"]
  r7n2["回落第一個場次，並以 replaceState 修正 URL"]
  r7n3["顯示一次性提示「連結指定的場次不存在」，其餘正常載入"]
  r0n0 -->|"符合條件"| r0n1
  r0n1 --> r0n2
  r0n2 --> r0n3
  r1n0 -->|"符合條件"| r1n1
  r1n1 --> r1n2
  r1n2 --> r1n3
  r2n0 -->|"符合條件"| r2n1
  r2n1 --> r2n2
  r2n2 --> r2n3
  r3n0 -->|"符合條件"| r3n1
  r3n1 --> r3n2
  r3n2 --> r3n3
  r4n0 -->|"符合條件"| r4n1
  r4n1 --> r4n2
  r4n2 --> r4n3
  r5n0 -->|"符合條件"| r5n1
  r5n1 --> r5n2
  r5n2 --> r5n3
  r6n0 -->|"符合條件"| r6n1
  r6n1 --> r6n2
  r6n2 --> r6n3
  r7n0 -->|"符合條件"| r7n1
  r7n1 --> r7n2
  r7n2 --> r7n3
```

### 補充說明

關鍵字搜尋：debounce 300ms、IME 選字期間不比對，比對前 trim、忽略大小寫、substring 比對 id 與 title、空白字串不過濾；狀態篩選與關鍵字為純本地行為不打網路；場次切換用 AbortController 防舊回應覆蓋；重新整理保留篩選與選取狀態。按鈕狀態矩陣（三者互斥）：【重新整理】顯示＝場次清單已載入且≥1 場次，停用＝任一請求進行中或清單為空，按下＝重 GET 三支；【重新載入】顯示＝僅首次載入失敗（runsError 有值且從無任何資料），停用＝請求進行中，按下＝重 GET 三支；【重試（區塊級）】顯示＝該區塊 *Error 有值，停用＝該區塊請求進行中，按下＝只重抓該支 API。

## 6. 發生問題時，系統與畫面怎麼處理？

### 例外情境

| 發生什麼問題 | 哪些資料保留 | 哪些資料清空 | 畫面或回應顯示什麼訊息 | 哪些操作仍可使用 | 如何重試或恢復 |
| --- | --- | --- | --- | --- | --- |
| E1 首次載入失敗：GET /api/runs 回 503 SOURCE_UNAVAILABLE 或前端逾時／斷網（無任何舊資料） | 無（本來就無資料） | 無 | 「無法讀取測試結果來源」或「無法連線伺服器」＋重新載入鈕 | 僅重新載入鈕；篩選與明細區停用 | 按「重新載入」整批重抓三支 API |
| E2 首次載入部分失敗：summary 或 cases 回 404/503（場次清單已到） | 場次選擇器與已抵達的資料區塊 | 未抵達的區塊維持空狀態 | 對應區塊內顯示錯誤文案＋區塊級重試鈕 | 切換場次、重新整理、已到區塊的篩選 | 按區塊「重試」只重抓該支 API |
| E3 更新失敗：按重新整理時回 503 或前端逾時／斷網（已有舊資料） | 全部舊資料＋篩選與選取狀態 | 無——絕不清空畫面 | 「更新失敗，目前顯示舊資料（更新於 HH:mm）」 | 全部操作仍可用 | 再按一次重新整理 |
| E4 URL 帶入的 runId 查無（404 NOT_FOUND） | 現有畫面資料 | 無（selectedRunId 回落第一個場次） | 一次性提示「連結指定的場次不存在」，自動以 replaceState 修正 URL | 全部操作 | 無需重試，自動回落 |
| E5 匯出檔為空：查無任何驗收場次 | 無 | 明細與統計區維持空 | 「尚無驗收場次」空狀態文案 | 全域停用（無可切換對象） | 新匯出產生後按重新整理 |
| E6 請求被切換場次取消（AbortError） | 現有畫面資料 | 無 | 不顯示任何錯誤（靜默忽略） | 全部操作 | 無需——新請求已接管 |
| E7 匯出檔損壞：後端解析失敗，回 503 SOURCE_UNAVAILABLE | 同 E1（首次）或 E3（更新） | 同對應情境 | 同 error envelope：{error:{code:'SOURCE_UNAVAILABLE',message:'測試結果來源目前無法讀取'}} | 同對應情境 | 同對應情境；後端記錄解析錯誤供除錯 |
| E8 更新後選取項消失：重新整理後 selectedRunId 已不在新 runs 清單，或 expandedCaseId 已不在新明細中 | 其餘畫面資料與篩選狀態 | selectedRunId 回落第一個場次；expandedCaseId 若不在新明細中自動收合設 null | 一次性提示「原本選擇的場次已不存在，已切回最新場次」 | 全部操作 | 無需——已自動回落；可再按重新整理 |

### 補充說明

核心鐵律：首次載入失敗（E1/E2/E5）與已有資料但更新失敗（E3）畫面策略完全不同——更新失敗一律保留舊資料並標示「顯示舊資料（更新於…）」，絕不清空畫面。被 AbortController 取消的請求（E6）靜默忽略不顯示錯誤。E8 為更新後選取項消失的自動降級。共八態 E1–E8。

## 7. 資料什麼時候載入、快取或更新？

**第一次載入時機**：進入頁面即 GET /api/runs；採用 URL 有效 runId 或第一個場次，隨後平行 GET /summary 與 GET /cases

**哪些操作會重新取得資料**：① 切換場次（summary+cases）② 按重新整理（三支全部）③ 區塊重試鈕（單支）④ 首次失敗的「重新載入」；狀態篩選、關鍵字、展開明細不觸發任何重抓

**是否共用或快取**：前端僅保留當前畫面資料（非持久化），狀態靠 URL 還原；後端每次請求重讀匯出檔、不做快取，確保資料最新鮮

**更新期間如何顯示**：更新期間：明細區顯示骨架／載入蒙版，KPI 卡片保留舊值；runsLoading/summaryLoading/casesLoading 三旗標互不阻塞；重新整理鈕於請求期間停用防連點

**更新期間是否保留原本資料**：更新期間保留原本資料與篩選狀態（Ch5 R2/R6）；失敗時保留舊資料（Ch6 E3）；任何更新後 URL 狀態保留（Ch3 決策）

**載入失敗如何重試**：僅手動重試、無自動重試：首次失敗→整批「重新載入」鈕；局部失敗→區塊重試鈕；更新失敗→再按重新整理

### 補充說明

防競態：切換場次以 AbortController 取消舊請求，快速連續切換只認最後一次請求的回應；重新整理鈕請求期間停用。

## 8. 怎麼確認功能做對了？

### 測案

| 案例名稱 | 操作前狀態（Given） | 操作步驟（When） | 預期結果（Then） |
| --- | --- | --- | --- |
| 【需求規定】A1 首次載入自動選場次 | 首次進入頁面，URL 無參數，後端有 ≥1 個場次 | 開啟儀表板首頁 | 自動選第一個場次，GET runs 後平行 GET summary/cases，KPI 與明細渲染，URL 帶上 runId |
| 【需求規定】A2 切換場次同步資料與 URL | 已顯示場次 X 資料 | 於場次選擇器改選場次 Y | summary+cases 重新請求、URL 更新為 Y、舊資料保留至新資料抵達後才替換 |
| 【需求規定】A3 狀態篩選純本地過濾 | 明細已載入 | 切換狀態篩選為 failed | 清單立即只顯示 failed，計數徽章同步，瀏覽器網路請求數為 0 |
| 【需求規定】A4 關鍵字 debounce 與 IME 防護 | 明細已載入 | 連續輸入關鍵字；中文輸入法處於選字狀態時觀察比對行為 | 停止輸入 300ms 後才比對；IME 選字期間不觸發比對與重繪 |
| 【需求規定】A5 展開失敗測案 | 明細已載入且含 failed 測案 | 點擊某 failed 測案列，再點一次同列 | 第一次展開顯示 failureReason 與驗證時間；第二次收合（expandedCaseId 回 null），全程無網路請求 |
| 【需求規定】A6 重新整理保留狀態 | 已套用狀態篩選與關鍵字，資料更新於 10:00 | 按重新整理並等待成功 | 篩選與選取狀態完全保留，資料更新，lastUpdatedAt 顯示新時間 |
| 【補充邊界】B1 關鍵字無符合 | 明細已載入 | 輸入不存在的關鍵字並等待 debounce | 顯示「查無符合測案」空狀態，不發任何網路請求 |
| 【補充邊界】B2 重複選同一場次 | 已選場次 X 且資料已載入 | 於場次選擇器重複選 X | selectedRunId 不變、不觸發任何新請求、畫面無變化 |
| 【補充邊界】B3 快速連續切換場次 | 已顯示場次 X 資料 | 1 秒內連續切換場次 X→Y→Z→…共 5 次 | 僅最後一次請求的回應被渲染（AbortController 取消舊請求），畫面最終一致且無錯誤提示 |
| 【需求規定】B4 場次清單為空 | 後端匯出檔無任何場次 | 載入頁面 | 顯示「尚無驗收場次」，不發 summary/cases 請求，篩選器與明細區停用 |
| 【需求規定】C1 URL 場次查無 | URL 帶不存在的 runId | 開啟該連結 | GET summary/cases 回 404 後回落第一個場次，replaceState 修正 URL，顯示一次性提示「連結指定的場次不存在」 |
| 【補充邊界】C2 統計以後端為準 | 後端 summary 回傳 total=42, passed=38, failed=3, notRun=1（加總 ≠ total） | 檢視 KPI 卡片 | 顯示後端回傳值，前端不自行重算、不出現前後端不一致的通過率 |
| 【需求規定】D1 首次載入失敗（E1） | GET /api/runs 回 503，無任何舊資料 | 開啟頁面 | 顯示「無法讀取測試結果來源」＋重新載入鈕；按鈕可整批重抓三支 API |
| 【需求規定】D2 局部載入失敗（E2） | runs 成功、summary 回 503 | 載入頁面後按區塊重試 | 場次選擇器與已到區塊正常，失敗區塊顯示錯誤＋重試鈕；重試只重抓該支 API |
| 【需求規定】D3 更新失敗保留舊資料（E3） | 已有完整舊資料，更新於 10:00 | 按重新整理時後端回 503 | 舊資料與篩選狀態完全保留，顯示「更新失敗，目前顯示舊資料（更新於 10:00）」，可再按重新整理 |
| 【需求規定】D4 請求被取消靜默（E6） | 場次 X 資料已載入 | 切換場次 X→Y（Y 請求發出後立即再切回 X） | 被取消的請求不顯示任何錯誤提示，畫面最終顯示最後選擇的場次資料 |
| 【需求規定】D5 匯出檔損壞（E7） | SpecFlow 匯出檔格式損壞 | 載入頁面（首次）與按重新整理（已有資料）各一次 | 後端回 503 與 {error:{code:'SOURCE_UNAVAILABLE'}}；首次顯示錯誤鈕，更新時保留舊資料 |
| 【需求規定】D6 更新後選取消失降級（E8） | 已顯示場次 X 資料且已展開某測案 | 匯出檔移除場次 X（或其測案）後按重新整理 | selectedRunId 回落第一個場次、replaceState 修正 URL、顯示一次性提示「原本選擇的場次已不存在，已切回最新場次」；expandedCaseId 若已不在新明細中自動收合為 null |

### 補充說明

18 條測案分 4 類（正向 6、邊界 4、查無衝突 2、載入失敗重試 6），完整覆蓋 Ch6 八態例外（E1→D1、E2→D2、E3→D3、E4→C1、E5→B4、E6→D4、E7→D5、E8→D6）。標【需求規定】者為已拍板規則，【補充邊界】者為 AI 主動補充經使用者認可。

## 9. 要用什麼做，最後交什麼？

**前端技術**：React 18 + TypeScript + Vite；圖表 Recharts（定案，狀態分佈用長條／圓環圖）；URL 狀態同步用 History API（免路由庫）

**後端技術**：Python + FastAPI + uv（依環境規範：Python 一律以 uv 管理，不用系統 pip）；無資料庫，每次請求重讀匯出檔

**資料來源**：SpecFlow 驗收紀錄匯出檔（spec_export_test_report 產出），由人工按需匯出後放入 EXPORT_DIR（v1 無自動排程）

**執行環境**：開發與部署皆為內網機直接跑：前端 nvm Node v22.23.2、後端 uv 管理 Python；v1 不採 Docker，無需 Dockerfile

**啟動方式**：前端 npm run dev（:5173）；後端 uv run uvicorn server.main:app --reload（:8080）；npm run build 產物模式

**待確認事項與假設清單**：無（已全數釐清）

### 預計交付內容

- 前端原始碼（src/，含 URL 狀態同步與四類測案對應的測試）
- 後端原始碼（server/，FastAPI 應用與匯出檔讀取層）
- API 契約文件（Ch2 三支 GET 與 error envelope）
- README（啟動步驟：npm run dev 與 uv run uvicorn）
- 測試與驗收報告 reports/TEST-YYYYMMDD.md（Stage 3 產出）

### 補充說明

交付前後端共享的 API 契約以 Ch2 為準；測試與驗收報告輸出至 reports/TEST-YYYYMMDD.md。三條 open_questions 已全數結案：圖表庫＝Recharts、部署＝內網機直接跑、匯出檔＝人工按需產生。

## 10. 資料庫設計（DB Schema）

不適用：v1 為唯讀儀表板：後端每次請求重讀 SpecFlow 匯出檔、無任何寫入與持久化需求，故不設資料庫；若未來需要快取或寫入回補再啟用本模組

## 11. 系統架構與部署

### 系統架構圖（Mermaid）

```mermaid
flowchart LR
  B[瀏覽器 SPA :5173] -->|GET /api/*| A[FastAPI :8080]
  A -->|每次請求重讀| F[(SpecFlow 匯出檔)]
```

**埠口、網路綁定與 CORS 設定**：前端 dev :5173 → 後端 :8080；FastAPI allow_origins=["http://localhost:5173"]；後端預設綁 127.0.0.1，正式部署改由反向代理接收（0.0.0.0）

### 預期目錄結構

```text
testout2/
├── src/       # 前端 React + TS（Vite）
├── server/    # 後端 FastAPI（uv 管理）
├── reports/   # TEST-YYYYMMDD.md
└── README.md
```

### 環境變數

| 變數名稱 | 用途說明 |
| --- | --- |
| EXPORT_DIR | SpecFlow 匯出檔所在目錄 |
| PORT | 後端埠口（預設 8080） |
| ALLOWED_ORIGIN | CORS 允許的前端來源（預設 http://localhost:5173） |

### 補充說明

v1 無資料庫、無持久化；前後端分離以 HTTP 通訊，失敗契約統一 error envelope。

## 12. 測試分層與除錯模擬

**除錯功能啟用條件（避免外洩至正式環境）**：所有模擬開關僅在非生產環境可啟用（啟動時檢查 ENV != production 否則拒絕啟動），避免誤開造成假資料。

### 測試分層

| 層級 | 測試工具與指令 | 驗證範圍 |
| --- | --- | --- |
| 單元測試 | pytest（後端）／Vitest（前端） | passRate 計算、error envelope 解析、本地篩選與 URL 狀態函式 |
| 整合測試 | FastAPI TestClient ＋ mock 匯出檔 | 三支 GET 契約、404/503 失敗契約 |
| 端對端 E2E | Playwright | Ch8 的 A/B/C/D 四類測案，特別是 B3 防競態與 D3 舊資料保留 |

### 測試用模擬開關

| 開關方式（環境變數／API／Query） | 模擬行為說明 |
| --- | --- |
| 環境變數 MOCK_MODE=503 | 模擬來源不可用（測 D1/D2/D3） |
| 環境變數 EMPTY_EXPORT=1 | 模擬空匯出檔（測 B4/E5） |
| 環境變數 CORRUPT_EXPORT=1 | 模擬匯出檔損壞（測 D5/E7） |

### 補充說明

測試分層對應 Ch8 四類測案；模擬開關讓 D1/D2/D3/D5 與 B4/E5 可在無真實故障時重現。

## 附錄：與 INIT.md 的差異

| 項目 | INIT.md | 本規格（SPEC.md） |
| --- | --- | --- |
| Ch2 錯誤契約 | envelope 400/404/503；無逾時、斷網定義 | 刪除 400（查無統一 404）；補前端逾時 10 秒＋斷網固定文案「無法連線伺服器」 |
| Ch3 keywordQuery 用途 | 比對 id 與 title | ＋trim、忽略大小寫、substring 比對、空白字串不過濾 |
| Ch4 後端責任 | 每次重讀（或進程內短快取，細節待 Ch7）、400/404/503 | 每次重讀、不做快取（Ch7 定案）、404/503 |
| Ch5 操作規則 | R4 無輸入正規化；R7 空文案未寫死；無按鈕矩陣 | R4 補 trim/忽略大小寫/substring；R7 寫死「尚無驗收場次」；notes 新增三按鈕狀態矩陣（重新整理／重新載入／重試，互斥） |
| Ch6 例外矩陣 | E1–E7 七態 | E1–E8 八態（新增 E8 更新後選取消失自動降級）；E1/E3 補逾時/斷網文案 |
| Ch8 測案 | 17 條，覆蓋 E1–E7 | 18 條（新增 D6 覆蓋 E8），八態全覆蓋 |
| Ch9 open_questions | 3 條未決（圖表庫／部署／匯出檔） | 全數結案並清空：Recharts／內網機直接跑／人工按需匯出 |
| Ch9 environment/source | 本機或 Docker（可選） | 內網機直接跑（不採 Docker）；匯出檔人工放入 EXPORT_DIR |
