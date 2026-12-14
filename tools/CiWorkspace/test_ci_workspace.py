"""CiWorkspace 单元测试（纯本地，不连接真实服务器）。"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ci_workspace as cw


class TestCiWorkspace(unittest.TestCase):
    def test_load_default_config(self):
        cfg = cw.load_config()
        self.assertEqual(cfg["ssh_host"], "yaohua@10.0.12.42")
        self.assertEqual(cfg["workspace_root"], "/comp/user_data/yaohua/01_Src")
        self.assertEqual(cfg["default_target"], "mcu_app_j6_v2")

    def test_load_custom_config_override(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "custom.json"
            p.write_text(
                json.dumps({"workspace_root": "/data/ci_root", "default_target": "mcu_app_j6"}),
                encoding="utf-8",
            )
            cfg = cw.load_config(str(p))
            self.assertEqual(cfg["workspace_root"], "/data/ci_root")
            self.assertEqual(cfg["default_target"], "mcu_app_j6")
            self.assertEqual(cfg["ssh_host"], "yaohua@10.0.12.42")

    def test_validate_workspace_name_rejects_bad_names(self):
        for bad in ("", ".", "..", "a/b", "foo bar", "-dash", "ws;rm"):
            with self.assertRaises(cw.CiWorkspaceError):
                cw.validate_workspace_name(bad)

    def test_validate_remote_root_rejects_relative_or_slash(self):
        for bad in ("", "relative/path", "/"):
            with self.assertRaises(cw.CiWorkspaceError):
                cw.validate_remote_root(bad)
        self.assertEqual(cw.validate_remote_root("/comp/user_data/yaohua/01_Src/"), "/comp/user_data/yaohua/01_Src")

    def test_build_create_script_standard_steps(self):
        script = cw.build_create_script(
            workspace_name="02_Workspace_J6_Test",
            workspace_root="/comp/user_data/yaohua/01_Src/",
            imobuilder_src="02_Workspace_J6/.imobuilder",
            build_config_url="ssh://git@bitbucket.imotion.ai:7999/bldtools/build_config.git",
            target="mcu_app_j6_v2",
        )
        self.assertIn("set -euo pipefail", script)
        self.assertIn("cd /comp/user_data/yaohua/01_Src\n", script)
        self.assertIn("mkdir 02_Workspace_J6_Test\n", script)
        self.assertIn("cd /comp/user_data/yaohua/01_Src/02_Workspace_J6_Test\n", script)
        self.assertIn("cp /comp/user_data/yaohua/01_Src/02_Workspace_J6/.imobuilder .imobuilder\n", script)
        self.assertIn("\nsync\n", script)
        self.assertIn("git clone ssh://git@bitbucket.imotion.ai:7999/bldtools/build_config.git\n", script)
        self.assertIn("mv build_config/ config/\n", script)
        self.assertIn("imobuilder init mcu_app_j6_v2 -r\n", script)

    def test_build_create_script_with_product_and_exclude(self):
        script = cw.build_create_script(
            workspace_name="ws_j02",
            workspace_root="/data/src",
            imobuilder_src="/data/src/02_Workspace_J6/.imobuilder",
            build_config_url="ssh://git@bitbucket.imotion.ai:7999/bldtools/build_config.git",
            target="mcu_app_j6_v2",
            build_product="FAWVW/J02_C097/mcu/develop",
            excludes=["parking_dr", "uper_app"],
        )
        self.assertIn("config/FAWVW/J02_C097/mcu/develop", script)
        self.assertIn("imobuilder init mcu_app_j6_v2 -r -x parking_dr uper_app\n", script)

    def test_build_create_script_skip_init(self):
        script = cw.build_create_script(
            workspace_name="ws_no_init",
            workspace_root="/data/src",
            imobuilder_src="/data/src/02_Workspace_J6/.imobuilder",
            build_config_url="ssh://git@bitbucket.imotion.ai:7999/bldtools/build_config.git",
            target="mcu_app_j6_v2",
            skip_init=True,
        )
        self.assertNotIn("\nimobuilder init ", script)
        self.assertIn("--skip-init", script)

    def test_cli_dry_run_exit_zero(self):
        rc = cw.main([
            "create",
            "02_Workspace_J6_Demo",
            "--root",
            "/tmp/custom_root",
            "--dry-run",
        ])
        self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
