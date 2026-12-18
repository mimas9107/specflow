"""透過真實 MCP stdio 協定啟動 specflow-mcp，走完 Stage 1 (INIT.md) → Stage 2 清洗 → SPEC.md 完整端對端示範。"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "examples" / "demo_output"
DEMO_DB = OUT_DIR / "demo.sqlite3"


def parse_tool_result(result: Any) -> Any:
    if result.isError:
        text = "\n".join(getattr(c, "text", str(c)) for c in result.content)
        raise RuntimeError(text)
    if getattr(result, "structuredContent", None) is not None:
        sc = result.structuredContent
        if isinstance(sc, dict) and "result" in sc and len(sc) == 1:
            return sc["result"]
        return sc
    texts = [getattr(c, "text", "") for c in result.content if getattr(c, "text", "")]
    joined = "\n".join(texts).strip()
    try:
        return json.loads(joined)
    except ValueError:
        return joined


async def call(session: ClientSession, name: str, args: dict[str, Any]) -> Any:
    res = await session.call_tool(name, args)
    return parse_tool_result(res)


async def run_demo() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if DEMO_DB.exists():
        DEMO_DB.unlink()

    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "specflow.mcp_server", "--db", str(DEMO_DB), "--transport", "stdio"],
        cwd=str(ROOT),
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            resources = await session.list_resources()
            print(f"[MCP 連線成功] 已載入 {len(tools.tools)} 個 Tools、{len(resources.resources)} 個靜態 Resources")

            # 1. 建立專案與規格草稿（使用 web_component 模板）
            proj = await call(
                session,
                "project_create",
                {
                    "slug": "demo-coupon",
                    "name": "電商結帳優惠碼組件",
                    "description": "SpecFlow 端對端示範專案：優惠碼折抵選擇器",
                    "workspace_path": str(OUT_DIR),
                },
            )
            print(f"[建立專案] {proj['profileSlug']}/{proj['slug']} ({proj['name']})")

            created = await call(
                session,
                "spec_create",
                {
                    "project": "demo-coupon",
                    "spec": "main",
                    "template": "web_component",
                    "system": "電商結帳系統",
                    "feature": "優惠碼折抵選擇器",
                    "purpose": "讓會員輸入優惠碼或從可用清單選擇優惠券，即時試算折抵金額。",
                    "author": "Mimas",
                },
            )
            rev = created["revision"]

            # 2. Stage 1：填寫核心九章 + 衍生 Ch3 欄位表與 Ch5 流程圖
            # Ch1 範圍
            res = await call(
                session,
                "spec_update_chapter",
                {
                    "project": "demo-coupon",
                    "revision": rev,
                    "chapter": "goal_scope",
                    "values": {
                        "audience": "會員",
                        "screen": "結帳確認頁的優惠折抵區塊",
                        "scenario": "會員結帳時可輸入優惠碼或從下拉清單挑選可用優惠券，畫面即時顯示折抵金額與套用狀態。",
                    },
                    "lists": {
                        "tasks": [
                            {"text": "手動輸入優惠碼套用折抵"},
                            {"text": "從可用優惠券清單選取套用"},
                            {"text": "取消已套用的優惠券"},
                        ],
                        "included": [
                            {"text": "優惠碼輸入框與可用清單雙向連動"},
                            {"text": "最低消費門檻與無效代碼提示"},
                            {"text": "載入失敗重試與更新中狀態鎖定"},
                        ],
                        "excluded": [
                            {"text": "多張優惠券疊加計算"},
                            {"text": "最終訂單送出與金流扣款"},
                        ],
                    },
                },
            )
            rev = res["revision"]

            # Ch2 API 契約
            res = await call(
                session,
                "spec_update_chapter",
                {
                    "project": "demo-coupon",
                    "revision": rev,
                    "chapter": "api_contract",
                    "values": {
                        "needed": "需要 API",
                        "source": "呼叫後端 API",
                        "reason": "單一會員可用優惠券通常低於 20 張，進結帳頁一次取得清單即可在前端即時比對，減少每次輸入等待。",
                    },
                    "lists": {
                        "apis": [
                            {
                                "name": "取得可用優惠券清單",
                                "purpose": "進入結帳頁時取得目前會員可用的優惠券清單",
                                "method": "GET 讀取",
                                "path": "/api/coupons/available",
                                "request": "{}",
                                "response": json.dumps(
                                    {
                                        "coupons": [
                                            {"code": "SAVE100", "title": "滿千折百", "minSpend": 1000, "discount": 100},
                                            {"code": "VIP200", "title": "VIP 折兩百", "minSpend": 1500, "discount": 200},
                                        ]
                                    },
                                    ensure_ascii=False,
                                    indent=2,
                                ),
                                "failure": "回傳錯誤訊息並讓畫面提供重試按鈕",
                            }
                        ]
                    },
                },
            )
            rev = res["revision"]

            # Ch3 資料結構：透過 MCP 確定性衍生工具展開欄位表（刻意保留 error=null 讓 Stage 2 抓出）
            coupons_json = json.dumps(
                {
                    "coupons": [
                        {"code": "SAVE100", "title": "滿千折百", "minSpend": 1000, "discount": 100},
                    ]
                },
                ensure_ascii=False,
                indent=2,
            )
            d1 = await call(
                session,
                "spec_derive_area_fields",
                {
                    "project": "demo-coupon",
                    "revision": rev,
                    "area_name_or_id": "資料清單",
                    "json_text": coupons_json,
                },
            )
            rev = d1["revision"]

            selected_json = json.dumps({"code": "", "discount": 0}, ensure_ascii=False, indent=2)
            d2 = await call(
                session,
                "spec_derive_area_fields",
                {
                    "project": "demo-coupon",
                    "revision": rev,
                    "area_name_or_id": "目前選取值",
                    "json_text": selected_json,
                },
            )
            rev = d2["revision"]

            state_json = json.dumps({"loading": False, "error": None}, ensure_ascii=False, indent=2)
            d3 = await call(
                session,
                "spec_derive_area_fields",
                {
                    "project": "demo-coupon",
                    "revision": rev,
                    "area_name_or_id": "載入與操作狀態",
                    "json_text": state_json,
                },
            )
            rev = d3["revision"]

            # 補齊展開欄位的用途說明（此時 error 型別仍維持自動推導的 null）
            draft_now = await call(session, "spec_get_draft", {"project": "demo-coupon"})
            areas = draft_now["draft"]["areas"]
            descriptions = {
                "coupons": "目前會員可用優惠券清單",
                "coupons[]": "單張優惠券資料",
                "coupons[].code": "優惠碼字串（大寫英數）",
                "coupons[].title": "優惠券顯示名稱",
                "coupons[].minSpend": "最低消費門檻金額",
                "coupons[].discount": "折抵金額",
                "code": "目前輸入或套用的優惠碼",
                "discount": "目前套用折抵金額，未套用為 0",
                "loading": "是否正在載入優惠券清單",
                "error": "清單載入失敗訊息，無錯誤時為 null",
            }
            for area in areas:
                for field in area["fields"]:
                    field["description"] = descriptions.get(field["path"], f"{field['path']} 欄位")
            res = await call(
                session,
                "spec_update_chapter",
                {"project": "demo-coupon", "revision": rev, "chapter": "data_structures", "areas": areas},
            )
            rev = res["revision"]

            # Ch4 責任分工（初稿故意寫得略偏 Vue 風格，留待 Stage 2 清洗成原生介面）
            res = await call(
                session,
                "spec_update_chapter",
                {
                    "project": "demo-coupon",
                    "revision": rev,
                    "chapter": "responsibility_contract",
                    "lists": {
                        "parts": [
                            {
                                "name": "優惠碼選擇器組件",
                                "owns": "代碼比對、最低門檻檢查、提示訊息與雙向同步",
                                "notOwns": "呼叫 API、送出訂單",
                                "input": "可用優惠券清單、購物車小計、目前套用值、停用狀態",
                                "output": "更新後的優惠碼與折抵金額",
                                "backend": "提供會員可用優惠券清單 API",
                                "props": "coupons, subtotal, modelValue, disabled",
                                "events": "update:modelValue",
                            }
                        ]
                    },
                },
            )
            rev = res["revision"]

            # Ch5 操作規則 + 自動生成流程圖
            res = await call(
                session,
                "spec_update_chapter",
                {
                    "project": "demo-coupon",
                    "revision": rev,
                    "chapter": "interaction_rules",
                    "lists": {
                        "rules": [
                            {
                                "before": "清單已載入且購物車滿 1000 元",
                                "action": "輸入 SAVE100 並按套用",
                                "process": "比對清單並確認小計 >= minSpend",
                                "after": "顯示已折抵 100 元，下拉選單同步選中 SAVE100",
                            },
                            {
                                "before": "清單已載入且購物車僅 800 元",
                                "action": "輸入 SAVE100 並按套用",
                                "process": "比對到優惠券但未達門檻",
                                "after": "保留輸入碼、折抵維持 0，顯示需滿 1000 元提示",
                            },
                            {
                                "before": "清單已載入",
                                "action": "從下拉選單選取 VIP200",
                                "process": "依選定代碼檢查門檻並同步輸入框",
                                "after": "輸入框帶入 VIP200 並更新折抵結果",
                            },
                        ]
                    },
                },
            )
            rev = res["revision"]

            synced = await call(session, "spec_sync_flow", {"project": "demo-coupon", "revision": rev})
            rev = synced["revision"]

            # Ch6 例外處理
            res = await call(
                session,
                "spec_update_chapter",
                {
                    "project": "demo-coupon",
                    "revision": rev,
                    "chapter": "error_handling",
                    "lists": {
                        "errors": [
                            {
                                "problem": "查無資料",
                                "keep": "使用者輸入的優惠碼",
                                "clear": "已套用折抵金額歸 0、下拉選單歸空",
                                "message": "查無此優惠碼，請確認後再試。",
                                "available": "修改優惠碼或改用下拉選單",
                                "retry": "輸入有效代碼或改選清單項目",
                            },
                            {
                                "problem": "資料載入失敗",
                                "keep": "原本已載入清單（若有）",
                                "clear": "首次失敗時清單維持空白",
                                "message": "優惠券清單暫時無法取得，請稍後再試。",
                                "available": "重新載入按鈕",
                                "retry": "點擊重新載入再次呼叫 API",
                            },
                        ]
                    },
                },
            )
            rev = res["revision"]

            # Ch7 載入與更新
            res = await call(
                session,
                "spec_update_chapter",
                {
                    "project": "demo-coupon",
                    "revision": rev,
                    "chapter": "lifecycle_and_cache",
                    "values": {
                        "first": "畫面開啟時",
                        "reload": "按重新整理",
                        "cache": "同頁面共用",
                        "loading": "停用相關欄位或按鈕",
                        "preserve": "保留原本資料",
                        "retry": "提供重試按鈕",
                    },
                },
            )
            rev = res["revision"]

            # Ch8 驗收測案
            res = await call(
                session,
                "spec_update_chapter",
                {
                    "project": "demo-coupon",
                    "revision": rev,
                    "chapter": "acceptance_cases",
                    "lists": {
                        "cases": [
                            {
                                "code": "T01",
                                "name": "輸入有效優惠碼且達門檻",
                                "before": "清單已載入、小計 1200",
                                "steps": "輸入 SAVE100 並按套用",
                                "expected": "折抵 100，下拉選單同步為 SAVE100",
                                "origin": "需求規定",
                            },
                            {
                                "code": "T02",
                                "name": "未達低消門檻",
                                "before": "清單已載入、小計 800",
                                "steps": "輸入 SAVE100 並按套用",
                                "expected": "折抵為 0，顯示低消提示",
                                "origin": "需求規定",
                            },
                            {
                                "code": "T03",
                                "name": "查無優惠碼",
                                "before": "清單已載入",
                                "steps": "輸入 NOPE999 並按套用",
                                "expected": "保留 NOPE999、折抵為 0、顯示查無優惠碼",
                                "origin": "補充邊界／待確認",
                            },
                            {
                                "code": "T04",
                                "name": "清單載入失敗可重試",
                                "before": "模擬 API 500",
                                "steps": "開啟結帳頁看到錯誤後恢復服務並按重新載入",
                                "expected": "首次失敗停用欄位並顯示錯誤；重試成功後恢復操作",
                                "origin": "補充邊界／待確認",
                            },
                        ]
                    },
                },
            )
            rev = res["revision"]

            # Ch9 技術棧與交付（刻意留一條 open_questions 驗證 Stage 2 閘門）
            res = await call(
                session,
                "spec_update_chapter",
                {
                    "project": "demo-coupon",
                    "revision": rev,
                    "chapter": "implementation_delivery",
                    "values": {
                        "frontend": "原生 HTML / JavaScript",
                        "backend": "Python / FastAPI",
                        "source": "真實 API",
                        "environment": "Python 3.11+ (uv)",
                        "start": "uv run uvicorn main:app --port 8000",
                        "open_questions": "1. 輸入小寫 save100 或含前後空白時是否自動正規化？\n2. 小計變動導致原本已套用的優惠券不再符合門檻時如何處理？",
                    },
                    "lists": {
                        "deliverables": [
                            {"text": "原始碼"},
                            {"text": "README 與啟動說明"},
                            {"text": "測試程式與測試報告"},
                        ]
                    },
                },
            )
            rev = res["revision"]

            # 填寫 web_component 預設啟用的 testing_debug_strategy 模組
            res = await call(
                session,
                "spec_update_module",
                {
                    "project": "demo-coupon",
                    "revision": rev,
                    "module_id": "testing_debug_strategy",
                    "values": {"debug_guard": "僅於環境變數 COUPON_DEBUG=1 時啟用除錯模擬端點"},
                    "lists": {
                        "test_layers": [
                            {"layer": "後端單元/API", "tool": "uv run pytest", "scope": "200/500 回應格式與模擬開關"},
                            {"layer": "前端純邏輯單元", "tool": "node --test", "scope": "代碼正規化、門檻檢查與連動規則"},
                        ],
                        "debug_switches": [
                            {"mechanism": "POST /api/_debug/failure", "behavior": "切換 off / next / always 失敗模式"},
                        ],
                    },
                },
            )
            rev = res["revision"]

            # 第 10 項靜態閘門檢查
            v1_check = await call(session, "spec_validate", {"project": "demo-coupon"})
            print(
                f"[Stage 1 閘門] ok_for_init={v1_check['ok_for_init']}, "
                f"ok_for_spec={v1_check['ok_for_spec']}, "
                f"errors={len(v1_check['errors'])}, warnings={len(v1_check['warnings'])}"
            )
            for w in v1_check["warnings"]:
                print(f"  - [Stage 2 提醒 {w['code']}] {w['message']}")

            # 凍結 INIT.md (0.1.0)
            init_frozen = await call(session, "spec_freeze_init", {"project": "demo-coupon", "revision": rev})
            init_path = OUT_DIR / "INIT.md"
            init_path.write_text(init_frozen["version"]["markdown"], encoding="utf-8")
            print(f"[凍結 INIT.md] version={init_frozen['version']['semver']} -> {init_path}")

            # 驗證未結案 open_questions 時無法直接凍結正式 SPEC.md
            try:
                await call(session, "spec_freeze_spec", {"project": "demo-coupon", "revision": rev})
                raise AssertionError("預期應阻擋未結案的 SPEC 凍結")
            except RuntimeError as blocked:
                print(f"[Stage 2 閘門攔截成功] {blocked}")

            # 3. Stage 2：依 8 點語意清洗清單修訂草稿並凍結正式 SPEC.md
            # 3a. 修正 Ch2 明確 5xx 錯誤 JSON 格式
            res = await call(
                session,
                "spec_update_chapter",
                {
                    "project": "demo-coupon",
                    "revision": rev,
                    "chapter": "api_contract",
                    "lists": {
                        "apis": [
                            {
                                "name": "取得可用優惠券清單",
                                "purpose": "進入結帳頁時取得目前會員可用的優惠券清單；按重新整理或重新載入時再次呼叫",
                                "method": "GET 讀取",
                                "path": "/api/coupons/available",
                                "request": "{}",
                                "response": json.dumps(
                                    {
                                        "coupons": [
                                            {"code": "SAVE100", "title": "滿千折百", "minSpend": 1000, "discount": 100},
                                            {"code": "VIP200", "title": "VIP 折兩百", "minSpend": 1500, "discount": 200},
                                        ]
                                    },
                                    ensure_ascii=False,
                                    indent=2,
                                ),
                                "failure": 'HTTP 503 回傳 {"error": {"code": "COUPON_LIST_UNAVAILABLE", "message": "Temporarily unavailable."}}；前端對非 2xx、斷網、逾時(10s)或格式錯一律顯示固定文案。',
                            }
                        ]
                    },
                },
            )
            rev = res["revision"]

            # 3b. 修正 Ch3 error 型別從 null -> string | null
            draft_s2 = await call(session, "spec_get_draft", {"project": "demo-coupon"})
            areas_s2 = draft_s2["draft"]["areas"]
            for area in areas_s2:
                for field in area["fields"]:
                    if field["path"] == "error":
                        field["type"] = "string | null"
            res = await call(
                session,
                "spec_update_chapter",
                {"project": "demo-coupon", "revision": rev, "chapter": "data_structures", "areas": areas_s2},
            )
            rev = res["revision"]

            # 3c. 修正 Ch4 介面與 Ch9 原生 JS 對齊（Custom Element）
            res = await call(
                session,
                "spec_update_chapter",
                {
                    "project": "demo-coupon",
                    "revision": rev,
                    "chapter": "responsibility_contract",
                    "lists": {
                        "parts": [
                            {
                                "name": "<coupon-selector> 原生 Custom Element",
                                "owns": "代碼正規化（trim+大寫）、比對、門檻檢查、查無/未達門檻提示與 change 事件",
                                "notOwns": "呼叫 API、管理 loading/error、送出訂單",
                                "input": "coupons 清單、subtotal 購物車小計、value 目前選取值、disabled 狀態",
                                "output": "CustomEvent('change')，detail 為完整 {code, discount}",
                                "backend": "提供 GET /api/coupons/available 與 503 錯誤格式",
                                "props": "coupons, subtotal, value, disabled",
                                "events": "change (bubbles: true, composed: true)",
                            }
                        ]
                    },
                },
            )
            rev = res["revision"]

            # 3d. 補齊 Ch5 邊界規則（正規化、清空取消、小計變動重驗）並重新同步 Mermaid
            res = await call(
                session,
                "spec_update_chapter",
                {
                    "project": "demo-coupon",
                    "revision": rev,
                    "chapter": "interaction_rules",
                    "values": {
                        "notes": "輸入套用前先執行 trim 並轉大寫，不使用 maxlength 截斷空白；IME 選字期間不觸發比對；外部更新 value 不觸發 change 事件。"
                    },
                    "lists": {
                        "rules": [
                            {
                                "before": "清單已載入且小計 >= 1000",
                                "action": "輸入 save100（含空白或小寫）並按套用",
                                "process": "trim 並轉大寫為 SAVE100，比對清單且通過門檻",
                                "after": "折抵 100，下拉選單同步選中 SAVE100，送出 change",
                            },
                            {
                                "before": "清單已載入且小計 < 1000",
                                "action": "輸入 SAVE100 並按套用",
                                "process": "比對到優惠券但未達最低消費門檻",
                                "after": "保留輸入碼、折抵維持 0，顯示「需滿 1000 元方可使用」",
                            },
                            {
                                "before": "已套用 SAVE100",
                                "action": "點擊清除或下拉選回「請選擇」",
                                "process": "重設選取值並清除提示",
                                "after": "code 清空、discount 歸 0，送出 change",
                            },
                            {
                                "before": "已套用 SAVE100（門檻 1000）",
                                "action": "外層更新 subtotal 降至 800",
                                "process": "組件自動重驗目前套用優惠券門檻",
                                "after": "保留代碼 SAVE100、discount 歸 0、顯示未達門檻提示並送出 change",
                            },
                        ]
                    },
                },
            )
            rev = res["revision"]
            synced2 = await call(session, "spec_sync_flow", {"project": "demo-coupon", "revision": rev})
            rev = synced2["revision"]

            # 3e. 補齊 Ch8 對應測案並清零 Ch9 open_questions
            res = await call(
                session,
                "spec_update_chapter",
                {
                    "project": "demo-coupon",
                    "revision": rev,
                    "chapter": "acceptance_cases",
                    "lists": {
                        "cases": [
                            {
                                "code": "T01",
                                "name": "輸入小寫含空白有效優惠碼",
                                "before": "清單已載入、小計 1200",
                                "steps": "輸入 ' save100 ' 並按套用",
                                "expected": "正規化為 SAVE100，折抵 100，下拉選單同步為 SAVE100",
                                "origin": "需求規定",
                            },
                            {
                                "code": "T02",
                                "name": "未達低消門檻",
                                "before": "清單已載入、小計 800",
                                "steps": "輸入 SAVE100 並按套用",
                                "expected": "折抵為 0，顯示「需滿 1000 元方可使用」",
                                "origin": "需求規定",
                            },
                            {
                                "code": "T03",
                                "name": "查無優惠碼",
                                "before": "清單已載入",
                                "steps": "輸入 NOPE999 並按套用",
                                "expected": "保留 NOPE999、折抵為 0、顯示查無此優惠碼",
                                "origin": "需求規定",
                            },
                            {
                                "code": "T04",
                                "name": "清單載入失敗可重試",
                                "before": "debug failure=always",
                                "steps": "開啟結帳頁看到錯誤 → 切回 off → 按重新載入",
                                "expected": "首次失敗停用欄位並顯示錯誤；重試成功後恢復操作",
                                "origin": "需求規定",
                            },
                            {
                                "code": "T05",
                                "name": "小計降低導致已套用券失效",
                                "before": "已套用 SAVE100、小計 1200",
                                "steps": "將小計修改為 800",
                                "expected": "保留 SAVE100、discount 歸 0、顯示未達門檻提示",
                                "origin": "需求規定",
                            },
                        ]
                    },
                },
            )
            rev = res["revision"]

            res = await call(
                session,
                "spec_update_chapter",
                {
                    "project": "demo-coupon",
                    "revision": rev,
                    "chapter": "implementation_delivery",
                    "values": {"open_questions": ""},
                },
            )
            rev = res["revision"]

            # 3f. 啟用並填寫 architecture_deploy 擴充模組
            res = await call(
                session,
                "spec_toggle_module",
                {"project": "demo-coupon", "revision": rev, "module_id": "architecture_deploy", "enabled": True},
            )
            rev = res["revision"]

            res = await call(
                session,
                "spec_update_module",
                {
                    "project": "demo-coupon",
                    "revision": rev,
                    "module_id": "architecture_deploy",
                    "values": {
                        "topology_mermaid": "flowchart LR\n  B[\"瀏覽器\"] --> F[\"前端靜態頁 :5500\"]\n  B -->|\"GET /api/coupons/available\"| A[\"FastAPI :8000\"]",
                        "network_cors": "前端 :5500、後端 :8000，後端啟用 CORSMiddleware 並由 CORS_ORIGINS 控制允許來源。",
                    },
                    "lists": {
                        "env_vars": [
                            {"name": "CORS_ORIGINS", "default_value": "*", "purpose": "允許跨域的前端來源清單"},
                            {"name": "COUPON_DEBUG", "default_value": "0", "purpose": "設為 1 時啟用除錯模擬開關"},
                        ]
                    },
                },
            )
            rev = res["revision"]

            # 再次執行第 10 項閘門檢查（此時 errors 與 warnings 皆應歸零）
            v2_check = await call(session, "spec_validate", {"project": "demo-coupon"})
            print(
                f"[Stage 2 閘門] ok_for_init={v2_check['ok_for_init']}, "
                f"ok_for_spec={v2_check['ok_for_spec']}, "
                f"errors={len(v2_check['errors'])}, warnings={len(v2_check['warnings'])}"
            )
            assert v2_check["ok_for_spec"] is True

            # 凍結正式 SPEC.md (0.2.0) 並附帶與 INIT.md 的差異對照表
            diff_summary = [
                {"item": "組件介面風格", "init": "Vue modelValue / update:modelValue", "spec": "原生 Custom Element (value + change 事件)"},
                {"item": "錯誤格式契約", "init": "僅文字描述回傳錯誤訊息", "spec": "HTTP 503 + {error:{code,message}} 與 10s 逾時判定"},
                {"item": "error 欄位型別", "init": "null", "spec": "string | null"},
                {"item": "輸入正規化與門檻重驗", "init": "未定義（列於待確認事項）", "spec": "trim + 轉大寫 + 小計變更時自動重驗（補 T05）"},
                {"item": "部署與環境設定", "init": "僅一行啟動指令", "spec": "掛載 architecture_deploy 模組，補齊埠口、CORS 與環境變數"},
            ]
            spec_frozen = await call(
                session,
                "spec_freeze_spec",
                {"project": "demo-coupon", "revision": rev, "diff_summary": diff_summary},
            )
            spec_path = OUT_DIR / "SPEC.md"
            spec_path.write_text(spec_frozen["version"]["markdown"], encoding="utf-8")
            print(f"[凍結 SPEC.md] version={spec_frozen['version']['semver']} -> {spec_path}")

            # 驗證新增的純 MCP 查詢與取檔 Tools（確保不需繞道直查 SQLite）
            profiles = await call(session, "profile_list", {})
            specs = await call(session, "spec_list", {"project": "demo-coupon"})
            versions = await call(session, "spec_list_versions", {"project": "demo-coupon"})
            v2_tool = await call(session, "spec_get_version", {"project": "demo-coupon", "version_number": 2})
            assert any(p["slug"] == "default" for p in profiles)
            assert any(s["slug"] == "main" for s in specs)
            assert len(versions) == 2
            assert v2_tool["suggestedFilename"] == "SPEC.md"
            assert v2_tool["semver"] == "0.2.0"
            print(
                f"[純 MCP 取檔驗證成功] profiles={len(profiles)}, specs={len(specs)}, "
                f"versions={len(versions)}, spec_get_version(v2) -> {v2_tool['suggestedFilename']}"
            )

            # 驗證 MCP Resource 可正確讀回凍結的 v2 版本
            res_read = await session.read_resource(
                "specflow://profiles/default/projects/demo-coupon/specs/main/versions/2"
            )
            ver_payload = json.loads(res_read.contents[0].text)
            assert ver_payload["kind"] == "spec"
            assert ver_payload["semver"] == "0.2.0"
            print(f"[MCP Resource 驗證成功] 讀回 v{ver_payload['versionNumber']} ({ver_payload['kind']} {ver_payload['semver']})")


if __name__ == "__main__":
    asyncio.run(run_demo())
