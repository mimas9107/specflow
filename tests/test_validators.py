"""測試 validators.py：第 10 項閘門檢查、不適用規則、擴充模組與 Stage 2 結構警告。"""

from __future__ import annotations

import json
import unittest

from specflow.core.derivers import derive_area_fields, flow_from_rules
from specflow.core.schema_loader import create_template_draft
from specflow.core.validators import find_issues, section_statuses


def build_complete_draft(*, with_open_questions: bool = False, extra_modules: list[str] | None = None) -> dict:
    draft = create_template_draft(
        "blank",
        system="網銀開戶系統",
        feature="分行選擇器",
        purpose="快速選取往來分行",
        author="Justin",
        extra_modules=extra_modules,
    )
    # Ch1
    draft["chapters"][0]["values"].update(
        {"audience": "內部人員／行員", "screen": "開戶申請表單", "scenario": "填寫表單時選擇往來分行"}
    )
    draft["chapters"][0]["lists"] = {
        "tasks": [{"id": "t1", "text": "輸入分行代碼帶出城市與分行"}],
        "included": [{"id": "i1", "text": "三欄連動"}],
        "excluded": [{"id": "e1", "text": "地圖與定位"}],
    }
    # Ch2
    draft["chapters"][1]["values"].update(
        {"needed": "需要 API", "source": "呼叫後端 API", "reason": "清單小且少變動，一次取得"}
    )
    draft["chapters"][1]["lists"] = {
        "apis": [
            {
                "id": "a1",
                "name": "取得分行清單",
                "purpose": "開啟表單時載入一次",
                "method": "GET 讀取",
                "path": "/api/branches",
                "request": "",
                "response": json.dumps({"branches": [{"branchCode": "S01-01", "city": "台北市"}]}, ensure_ascii=False),
                "failure": "500 回傳 {error:{code,message}}",
            }
        ]
    }
    # Ch3 areas
    area_json = json.dumps({"loading": False, "error": None}, ensure_ascii=False)
    fields = derive_area_fields(area_json)
    for f in fields:
        f["description"] = f"{f['path']} 說明"
        if f["path"] == "error":
            f["type"] = "string | null"
    draft["areas"] = [{"id": "ar1", "name": "載入狀態", "json": area_json, "fields": fields}]
    # Ch4
    draft["chapters"][3]["lists"] = {
        "parts": [
            {
                "id": "p1",
                "name": "branch-selector",
                "owns": "三欄連動與提示",
                "notOwns": "呼叫 API",
                "input": "items, value, disabled",
                "output": "change 事件回傳完整選取值",
                "backend": "提供分行清單 API",
                "props": "items, value, disabled",
                "events": "change",
            }
        ]
    }
    # Ch5
    rules = [
        {
            "id": "r1",
            "before": "清單已載入",
            "action": "輸入 S01-01",
            "process": "比對代碼",
            "after": "帶出台北市／松山分行",
        },
        {
            "id": "r2",
            "before": "已選分行",
            "action": "切換城市",
            "process": "清除舊選取並重新篩選",
            "after": "清空分行與代碼",
        },
    ]
    draft["chapters"][4]["lists"] = {"rules": rules}
    draft["flow"] = flow_from_rules(rules)
    # Ch6
    draft["chapters"][5]["lists"] = {
        "errors": [
            {
                "id": "err1",
                "problem": "查無資料",
                "keep": "輸入代碼",
                "clear": "城市與分行",
                "message": "找不到這個代碼",
                "available": "修改代碼或重選城市",
                "retry": "重新輸入有效代碼",
            }
        ]
    }
    # Ch7
    draft["chapters"][6]["values"].update(
        {
            "first": "畫面開啟時",
            "reload": "按重新整理",
            "cache": "同頁面共用",
            "loading": "停用相關欄位或按鈕",
            "preserve": "保留原本資料",
            "retry": "提供重試按鈕",
        }
    )
    # Ch8
    draft["chapters"][7]["lists"] = {
        "cases": [
            {
                "id": "c1",
                "code": "T01",
                "name": "輸入有效代碼",
                "before": "清單已載入",
                "steps": "輸入 S01-01",
                "expected": "帶入台北市／松山分行",
                "origin": "需求規定",
            },
            {
                "id": "c2",
                "code": "T02",
                "name": "查無代碼",
                "before": "清單已載入",
                "steps": "輸入 S99-99",
                "expected": "保留代碼並提示查無資料",
                "origin": "補充邊界／待確認",
            },
        ]
    }
    # Ch9
    draft["chapters"][8]["values"].update(
        {
            "frontend": "原生 HTML / JavaScript",
            "backend": "Python / FastAPI",
            "source": "提供的靜態資料",
            "environment": "Python 3.11+ (uv)",
            "start": "uv run uvicorn main:app --port 8000",
            "open_questions": "是否需支援全形連字號？" if with_open_questions else "",
        }
    )
    draft["chapters"][8]["lists"] = {"deliverables": [{"id": "d1", "text": "原始碼"}]}
    return draft


class TestValidators(unittest.TestCase):
    def test_complete_draft_passes_init_and_spec(self):
        draft = build_complete_draft()
        report = find_issues(draft)
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["warnings"], [])
        self.assertTrue(report["ok_for_init"])
        self.assertTrue(report["ok_for_spec"])
        st = section_statuses(draft)
        self.assertEqual(st["completedChapters"], 9)

    def test_placeholder_and_na_without_reason_fail(self):
        draft = build_complete_draft()
        draft["chapters"][0]["values"]["screen"] = "【待填】"
        draft["chapters"][6]["na"] = True
        draft["chapters"][6]["reason"] = ""
        report = find_issues(draft)
        self.assertFalse(report["ok_for_init"])
        fields = {e["field"] for e in report["errors"]}
        self.assertIn("screen", fields)
        self.assertIn("reason", fields)

    def test_no_api_skips_api_list_requirement(self):
        draft = build_complete_draft()
        draft["chapters"][1]["values"]["needed"] = "不需要 API"
        draft["chapters"][1]["lists"]["apis"] = []
        report = find_issues(draft)
        self.assertTrue(report["ok_for_init"])

    def test_open_questions_allows_init_but_flags_spec(self):
        draft = build_complete_draft(with_open_questions=True)
        report = find_issues(draft)
        self.assertTrue(report["ok_for_init"])
        self.assertFalse(report["ok_for_spec"])
        codes = {w["code"] for w in report["warnings"]}
        self.assertIn("OPEN_QUESTIONS_REMAIN", codes)

    def test_nullable_type_warning_detected(self):
        draft = build_complete_draft()
        draft["areas"][0]["fields"][1]["type"] = "null"
        report = find_issues(draft)
        codes = {w["code"] for w in report["warnings"]}
        self.assertIn("NULLABLE_TYPE_REVIEW", codes)

    def test_detail_quality_warnings_detected(self):
        draft = build_complete_draft()
        # 1. Ch2 failure 過於籠統
        draft["chapters"][1]["lists"]["apis"][0]["failure"] = "顯示錯誤提示"
        # 2. Ch3 目前選取值有 date，但 Ch4 output 只列了 slot 與 roomCode
        sel_json = json.dumps({"date": "2026-12-18", "slot": "", "roomCode": ""})
        sel_fields = derive_area_fields(sel_json)
        for f in sel_fields:
            f["description"] = f"{f['path']} 說明"
        draft["areas"].append({"id": "sel1", "name": "目前選取值", "json": sel_json, "fields": sel_fields})
        draft["chapters"][3]["lists"]["parts"][0]["output"] = "change 回傳 {slot, roomCode}"
        # 3. Ch5 只剩一條正向規則
        draft["chapters"][4]["lists"]["rules"] = draft["chapters"][4]["lists"]["rules"][:1]

        report = find_issues(draft)
        codes = {w["code"] for w in report["warnings"]}
        self.assertIn("API_FAILURE_CONTRACT_VAGUE", codes)
        self.assertIn("OUTPUT_FIELD_ALIGNMENT", codes)
        self.assertIn("INTERACTION_BOUNDARY_THIN", codes)

    def test_enabled_module_is_validated(self):
        draft = build_complete_draft(extra_modules=["db_schema"])
        report = find_issues(draft)
        self.assertFalse(report["ok_for_init"])
        self.assertTrue(any(e["scope"] == "module" and e["section"] == "db_schema" for e in report["errors"]))


if __name__ == "__main__":
    unittest.main()
