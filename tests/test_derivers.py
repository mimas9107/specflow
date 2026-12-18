"""測試 derivers.py：JSON 錯誤定位、欄位展開、流程圖與 Mermaid 轉換。"""

from __future__ import annotations

import json
import unittest

from specflow.core.derivers import (
    derive_area_fields,
    flow_from_rules,
    flow_to_mermaid,
    format_example_text,
    locate_json_error,
)


class TestDerivers(unittest.TestCase):
    def test_locate_json_error_valid_and_empty(self):
        self.assertIsNone(locate_json_error(""))
        self.assertIsNone(locate_json_error("   "))
        self.assertIsNone(locate_json_error('{"ok": true, "items": [1, 2]}'))

    def test_locate_json_error_missing_comma_points_to_previous_line(self):
        bad = '{\n  "a": 1\n  "b": 2\n}'
        err = locate_json_error(bad)
        self.assertIsNotNone(err)
        self.assertEqual(err["line"], 2)
        self.assertIn("少了逗號", err["message"])

    def test_derive_area_fields_preserves_description_and_nullable_type(self):
        sample = json.dumps(
            {
                "branches": [
                    {"branchCode": "S01-01", "city": "台北市"},
                    {"branchCode": "S01-02", "city": "台北市"},
                ],
                "loading": False,
                "error": None,
            },
            ensure_ascii=False,
        )
        first = derive_area_fields(sample)
        by_path = {f["path"]: f for f in first}
        self.assertEqual(by_path["branches"]["type"], "array")
        self.assertEqual(by_path["branches[].branchCode"]["type"], "string")
        self.assertEqual(by_path["loading"]["type"], "boolean")
        self.assertEqual(by_path["error"]["type"], "null")
        self.assertEqual(format_example_text(by_path["branches"]), "陣列，2 筆")

        # 手動補上描述並把 error 型別細化為 string | null，再重新展開應保留
        by_path["error"]["description"] = "載入失敗訊息，無錯誤時為 null"
        by_path["error"]["type"] = "string | null"
        by_path["error"]["required"] = "否"
        second = derive_area_fields(sample, list(by_path.values()))
        by_path2 = {f["path"]: f for f in second}
        self.assertEqual(by_path2["error"]["type"], "string | null")
        self.assertEqual(by_path2["error"]["description"], "載入失敗訊息，無錯誤時為 null")
        self.assertEqual(by_path2["error"]["required"], "否")

    def test_flow_from_rules_and_mermaid_escaping(self):
        rules = [
            {
                "before": "已載入清單",
                "action": '輸入 "S01-01"',
                "process": "比對 <branchCode>",
                "after": "帶入台北市／松山分行",
            }
        ]
        flow = flow_from_rules(rules)
        self.assertEqual(len(flow["nodes"]), 4)
        self.assertEqual(len(flow["edges"]), 3)
        mermaid = flow_to_mermaid(flow)
        self.assertIn("flowchart TD", mermaid)
        self.assertIn('r0n0{"已載入清單"}', mermaid)
        self.assertIn('r0n0 -->|"符合條件"| r0n1', mermaid)
        self.assertIn("&lt;branchCode&gt;", mermaid)
        self.assertNotIn('""S01-01""', mermaid)


if __name__ == "__main__":
    unittest.main()
