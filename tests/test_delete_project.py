"""測試專案刪除：連帶刪除範圍、帳戶隔離與 CLI 二次確認。"""

from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from specflow.cli import main
from specflow.core.errors import NotFoundError
from specflow.core.service import SpecFlowService


class TestDeleteProject(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db_path = str(Path(self.tmp.name) / "test.sqlite3")
        self.svc = SpecFlowService(self.db_path)
        self.addCleanup(self.svc.close)
        self.svc.ensure_profile("other", "Other")
        for profile, slug in (("default", "target"), ("default", "keep"), ("other", "target")):
            self.svc.create_project(profile=profile, slug=slug, name=slug)
            self.svc.create_spec(profile=profile, project=slug)

    def _count(self, table: str) -> int:
        return self.svc.store.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    def _run_cli(self, *argv: str) -> None:
        with patch("sys.argv", ["specflow-cli", "--db", self.db_path, *argv]):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                main()

    def test_cascade_removes_only_target(self):
        # 建立互為父子的兩個版本，確認 parent_version_id 不會阻擋連帶刪除
        spec_id = self.svc.get_spec_draft(project="target")["id"]
        with self.svc.store.db as db:
            for vid, number, parent in (("v1", 1, None), ("v2", 2, "v1")):
                db.execute(
                    """INSERT INTO spec_versions
                       (id, spec_id, version_number, kind, semver, parent_version_id, draft_json, markdown, created_at)
                       VALUES (?, ?, ?, 'init', '0.1.0', ?, '{}', '', '2026-12-24')""",
                    (vid, spec_id, number, parent),
                )
        self.assertEqual(self._count("spec_versions"), 2)

        self.assertEqual(self.svc.delete_project(slug="target")["slug"], "target")

        self.assertEqual([p["slug"] for p in self.svc.list_projects()], ["keep"])
        self.assertEqual([p["slug"] for p in self.svc.list_projects(profile="other")], ["target"])
        self.assertEqual(self._count("specs"), 2)
        self.assertEqual(self._count("spec_versions"), 0)

    def test_missing_project_raises(self):
        with self.assertRaises(NotFoundError):
            self.svc.delete_project(slug="missing")
        with self.assertRaises(NotFoundError):
            self.svc.delete_project(profile="other", slug="keep")

    def test_cli_requires_matching_confirm(self):
        for extra in ([], ["--confirm", "keep"]):
            with self.assertRaises(SystemExit) as ctx:
                self._run_cli("delete-project", "--project", "target", *extra)
            self.assertEqual(ctx.exception.code, 2)
        self.assertEqual(len(self.svc.list_projects()), 2)

        self._run_cli("delete-project", "--project", "target", "--confirm", "target")
        self.assertEqual([p["slug"] for p in self.svc.list_projects()], ["keep"])


if __name__ == "__main__":
    unittest.main()
