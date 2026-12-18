"""測試 mcp_server.py 註冊與 cli.py 指令介面。"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from specflow.mcp_server import create_mcp_server

HAS_MCP = importlib.util.find_spec("mcp") is not None


class TestMcpAndCli(unittest.TestCase):
    def test_mcp_server_creation_or_helpful_error(self):
        if HAS_MCP:
            import asyncio

            mcp = create_mcp_server(":memory:")
            self.assertEqual(mcp.name, "specflow")
            tools = asyncio.run(mcp.list_tools())
            names = {t.name for t in tools}
            self.assertEqual(len(names), 23)
            for required in ("profile_list", "project_update", "spec_list", "spec_list_versions", "spec_get_version"):
                self.assertIn(required, names)
        else:
            with self.assertRaises(RuntimeError) as ctx:
                create_mcp_server(":memory:")
            self.assertIn("uv sync", str(ctx.exception))

    def test_cli_init_and_list_profiles(self):
        src_dir = str(Path(__file__).resolve().parents[1] / "src")
        env = {**os.environ, "PYTHONPATH": src_dir}
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / "test.sqlite3")
            r1 = subprocess.run(
                [sys.executable, "-m", "specflow.cli", "--db", db, "init-db"],
                capture_output=True,
                text=True,
                env=env,
                check=True,
            )
            self.assertTrue(json.loads(r1.stdout)["ok"])
            r2 = subprocess.run(
                [sys.executable, "-m", "specflow.cli", "--db", db, "list-profiles"],
                capture_output=True,
                text=True,
                env=env,
                check=True,
            )
            profiles = json.loads(r2.stdout)
            self.assertEqual(len(profiles), 1)
            self.assertEqual(profiles[0]["slug"], "default")


if __name__ == "__main__":
    unittest.main()
