"""測試 compiler.py：INIT.md、SPEC.md（含擴充模組與差異附錄）及 TEST 報告編譯。"""

from __future__ import annotations

import unittest

from specflow.core.compiler import compile_markdown, compile_test_report, extract_acceptance_cases
from test_validators import build_complete_draft


class TestCompiler(unittest.TestCase):
    def test_compile_init_and_spec_with_module_and_diff(self):
        draft = build_complete_draft(extra_modules=["db_schema"])
        draft["modules"]["db_schema"]["values"].update(
            {
                "engine": "SQLite",
                "ddl": "CREATE TABLE branches (code CHAR(6) PRIMARY KEY);",
                "migration_strategy": "PRAGMA user_version",
            }
        )
        draft["modules"]["db_schema"]["lists"]["design_notes"] = [
            {"id": "n1", "target": "code CHAR(6)", "rationale": "保留代碼固定格式與前導零"}
        ]

        init_md = compile_markdown(draft, kind="init", semver="0.1.0", created_date="2026/12/17")
        self.assertIn('name: "INIT.md"', init_md)
        self.assertIn("## 10. 資料庫設計（DB Schema）", init_md)
        self.assertIn("```sql", init_md)
        self.assertNotIn("附錄：與 INIT.md 的差異", init_md)

        spec_md = compile_markdown(
            draft,
            kind="spec",
            semver="0.2.0",
            parent_semver="0.1.0",
            diff_summary=[{"item": "error 型別", "init": "null", "spec": "string | null"}],
            created_date="2026/12/17",
        )
        self.assertIn('name: "SPEC.md"', spec_md)
        self.assertIn("`INIT.md` 0.1.0", spec_md)
        self.assertIn("## 附錄：與 INIT.md 的差異", spec_md)
        self.assertIn("| error 型別 | null | string \\| null |", spec_md)

    def test_compile_test_report(self):
        draft = build_complete_draft()
        cases = extract_acceptance_cases(draft)
        self.assertEqual(len(cases), 2)
        report_md = compile_test_report(
            feature="分行選擇器",
            semver="0.2.0",
            version_kind="spec",
            cases=cases,
            results={
                "c1": {"status": "passed", "actual": "帶入台北市／松山分行", "notes": "自動化通過"},
                "c2": {"status": "failed", "actual": "未清空舊城市", "notes": "待修正"},
            },
            report_date="20261217",
        )
        self.assertIn('name: "TEST-20261217.md"', report_md)
        self.assertIn("共 2 項｜通過 1｜失敗 1｜未測 0", report_md)
        self.assertIn("| T01 | 輸入有效代碼 | 通過 |", report_md)
        self.assertIn("| T02 | 查無代碼 | 失敗 |", report_md)


if __name__ == "__main__":
    unittest.main()
