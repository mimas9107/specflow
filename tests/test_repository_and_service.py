"""端對端測試 repository.py 與 service.py：帳戶隔離、樂觀鎖、SemVer 與三階段完整閉環。"""

from __future__ import annotations

import json
import unittest

from specflow.core.errors import ConflictError, NotFoundError, ValidationError
from specflow.core.repository import bump_semver
from specflow.core.service import SpecFlowService
from test_validators import build_complete_draft


class TestRepositoryAndService(unittest.TestCase):
    def setUp(self):
        self.svc = SpecFlowService(":memory:")

    def tearDown(self):
        self.svc.close()

    def test_semver_bump_rules(self):
        self.assertEqual(bump_semver(None), "0.1.0")
        self.assertEqual(bump_semver("0.1.8", level="patch"), "0.1.9")
        self.assertEqual(bump_semver("0.1.9", level="patch"), "0.2.0")
        self.assertEqual(bump_semver("0.9.9", level="patch"), "1.0.0")
        self.assertEqual(bump_semver("0.1.3", level="minor"), "0.2.0")
        self.assertEqual(bump_semver("1.9.2", level="minor"), "2.0.0")

    def test_profile_isolation(self):
        self.svc.ensure_profile("alice", "Alice")
        self.svc.ensure_profile("bob", "Bob")
        self.svc.create_project(profile="alice", slug="proj-a", name="Alice Project")
        self.svc.create_spec(profile="alice", project="proj-a", spec="main", feature="核心功能")

        # Bob 看不到 Alice 的專案，也無法讀取或修改其專案
        self.assertEqual(self.svc.list_projects(profile="bob"), [])
        with self.assertRaises(NotFoundError):
            self.svc.get_spec_status(profile="bob", project="proj-a", spec="main")
        with self.assertRaises(NotFoundError):
            self.svc.update_project(profile="bob", slug="proj-a", workspace_path="/tmp/hijack")

        # Alice 綁定 workspace_path 後，get_spec_status 可直接讀到
        updated = self.svc.update_project(profile="alice", slug="proj-a", workspace_path="/home/alice/proj-a")
        self.assertEqual(updated["workspacePath"], "/home/alice/proj-a")
        st = self.svc.get_spec_status(profile="alice", project="proj-a", spec="main")
        self.assertEqual(st["workspacePath"], "/home/alice/proj-a")

    def test_full_three_stage_lifecycle_and_optimistic_lock(self):
        self.svc.create_project(slug="branch-app", name="分行選擇器")
        created = self.svc.create_spec(
            project="branch-app",
            spec="main",
            template="web_component",
            system="網銀開戶系統",
            feature="分行選擇器",
            purpose="三欄連動選擇分行",
            author="Justin",
        )
        rev = created["revision"]
        self.assertEqual(created["stage"], "init")
        self.assertIn("testing_debug_strategy", created["draft"]["enabledModules"])

        # 關閉 web_component 預設模組以測 toggle，再透過 update_chapter 填入完整資料
        toggled = self.svc.toggle_module(project="branch-app", revision=rev, module_id="testing_debug_strategy", enabled=False)
        rev = toggled["revision"]
        self.assertEqual(toggled["enabledModules"], [])

        # 測試樂觀鎖衝突（刻意使用過期 revision=0）
        with self.assertRaises(ConflictError):
            self.svc.update_meta(project="branch-app", revision=0, feature="衝突測試")

        # 填入完整九章（含一條 open_question，驗證可凍結 INIT 但不可直接凍結 SPEC）
        sample = build_complete_draft(with_open_questions=True)
        for idx, ch in enumerate(sample["chapters"]):
            res = self.svc.update_chapter(
                project="branch-app",
                revision=rev,
                chapter=idx,
                na=ch["na"],
                reason=ch["reason"],
                values=ch["values"],
                lists=ch["lists"],
            )
            rev = res["revision"]

        # 測試衍生 Ch3 資料區與 Ch5 流程圖
        derived = self.svc.derive_area_fields(
            project="branch-app",
            revision=rev,
            area_name_or_id="資料清單",
            json_text=json.dumps({"loading": False, "error": None}),
        )
        rev = derived["revision"]
        # 補上其餘兩個預設 area 或替換為單一完整 area
        res = self.svc.update_chapter(project="branch-app", revision=rev, chapter="data_structures", areas=sample["areas"])
        rev = res["revision"]

        synced = self.svc.sync_flow(project="branch-app", revision=rev)
        rev = synced["revision"]
        self.assertIn("flowchart TD", synced["mermaid"])

        # Stage 1：凍結 INIT.md (0.1.0)
        init_res = self.svc.freeze_version(project="branch-app", revision=rev, kind="init")
        self.assertEqual(init_res["version"]["semver"], "0.1.0")
        self.assertEqual(init_res["version"]["kind"], "init")
        self.assertEqual(init_res["suggestedFilename"], "INIT.md")

        # 有未結案 open_questions 時凍結 SPEC 應被攔截
        with self.assertRaises(ValidationError) as ctx:
            self.svc.freeze_version(project="branch-app", revision=rev, kind="spec")
        self.assertEqual(ctx.exception.code, "OPEN_QUESTIONS_UNRESOLVED")

        # Stage 2：清空 open_questions 後凍結正式 SPEC.md (0.2.0)
        res = self.svc.update_chapter(
            project="branch-app",
            revision=rev,
            chapter="implementation_delivery",
            values={"open_questions": ""},
        )
        rev = res["revision"]
        spec_res = self.svc.freeze_version(
            project="branch-app",
            revision=rev,
            kind="spec",
            diff_summary=[{"item": "全形連字號", "init": "未決", "spec": "轉半形後比對"}],
        )
        spec_ver = spec_res["version"]
        self.assertEqual(spec_ver["semver"], "0.2.0")
        self.assertEqual(spec_ver["parentVersionId"], init_res["version"]["id"])
        self.assertIn("附錄：與 INIT.md 的差異", spec_ver["markdown"])

        # Stage 3：驗收清單、樂觀鎖、回寫證據與匯出報告
        acc = self.svc.get_acceptance(project="branch-app", version_number=spec_ver["versionNumber"])
        self.assertEqual(acc["counts"]["total"], 2)
        self.assertEqual(acc["counts"]["not-run"], 2)

        acc2 = self.svc.record_acceptance(
            project="branch-app",
            version_number=spec_ver["versionNumber"],
            acceptance_revision=acc["acceptanceRevision"],
            results={
                "c1": {"status": "passed", "actual": "台北市／松山分行", "notes": "OK"},
                "c2": {"status": "passed", "actual": "顯示找不到代碼", "notes": "OK"},
            },
        )
        self.assertEqual(acc2["counts"]["passed"], 2)
        self.assertEqual(acc2["acceptanceRevision"], 1)

        with self.assertRaises(ConflictError):
            self.svc.record_acceptance(
                project="branch-app",
                version_number=spec_ver["versionNumber"],
                acceptance_revision=0,
                results={"c1": {"status": "failed", "actual": "stale", "notes": ""}},
            )

        report = self.svc.export_test_report(
            project="branch-app",
            version_number=spec_ver["versionNumber"],
            report_date="2026-12-17",
        )
        self.assertEqual(report["suggestedFilename"], "TEST-20261217.md")
        self.assertIn("共 2 項｜通過 2｜失敗 0｜未測 0", report["markdown"])


if __name__ == "__main__":
    unittest.main()
