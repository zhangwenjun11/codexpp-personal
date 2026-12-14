"""用本机无操作程序的副本验包，不执行样包或写入仓库交付目录。"""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import package_dmg as dmg


@unittest.skipUnless(sys.platform == "darwin", "需要 macOS 镜像及签名工具")
class PackageTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(suffix=".noindex")
        self.addCleanup(temp.cleanup)
        self.output = Path(temp.name) / "delivery"
        self.icon = Path(__file__).resolve().parents[4] / "apps/codex-plus-manager/src-tauri/icons/icon-macos.png"
        self.binary = Path("/usr/bin/true")
        self.plan = {"version": "0.0.0", "architecture": "test", "localHead": "0" * 40}
        self.work = None
        self.mount = None
        self.fail_at = None
        self.detached = False
        self.real_run = dmg.run

    def run_command(self, args):
        if args[:2] == ["hdiutil", "create"]:
            self.work = args[-1].parent
            self.assertTrue((self.work / "stage/Codex++.app").is_dir())
            if self.fail_at == "create":
                raise RuntimeError("create failed")
        if args[:2] == ["hdiutil", "attach"]:
            self.mount = args[args.index("-mountpoint") + 1]
        if self.mount and args[0] == "codesign" and self.fail_at == "verify":
            raise RuntimeError("verify failed")
        result = self.real_run(args)
        if args[:2] == ["hdiutil", "detach"]:
            self.assertEqual(args[-1], self.mount)
            self.detached = True
        return result

    def package(self):
        with patch.object(dmg, "run", self.run_command):
            dmg.package(self.plan, self.binary, self.icon, self.output)

    def test_success(self):
        self.package()
        self.assertTrue(self.detached)
        self.assertFalse(self.mount.is_mount())
        self.assertFalse(self.work.exists())
        manifest = json.loads((self.output / "manifest.json").read_text())
        image = Path(manifest["dmg"])
        self.assertEqual(manifest["dmgSha256"], dmg.sha256(image))
        self.assertEqual({p.name for p in self.output.iterdir()}, {image.name, "manifest.json", "SHA256SUMS"})

    def test_create_failure(self):
        self.fail_at = "create"
        with self.assertRaisesRegex(RuntimeError, "create failed"):
            self.package()
        self.assertFalse(self.work.exists())
        self.assertFalse(self.output.exists())

    def test_mounted_verification_failure(self):
        self.fail_at = "verify"
        with self.assertRaisesRegex(RuntimeError, "verify failed"):
            self.package()
        self.assertTrue(self.detached)
        self.assertFalse(self.mount.is_mount())
        self.assertFalse(self.work.exists())
        self.assertFalse(self.output.exists())

    def test_existing_delivery_is_untouched(self):
        self.output.mkdir()
        marker = self.output / "manifest.json"
        marker.write_text("existing")
        with patch.object(dmg, "build_image"), self.assertRaises(FileExistsError):
            self.package()
        self.assertEqual(marker.read_text(), "existing")


if __name__ == "__main__":
    unittest.main()
