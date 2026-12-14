#!/usr/bin/env python3
"""用桌面端自带 CLI 验证合成的 Stop hook 配置，不启动 GUI 或接触日常配置。"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile


def desktop_cli():
    for root in (Path("/Applications"), Path.home() / "Applications"):
        for app in ("ChatGPT.app", "Codex.app"):
            resources = root / app / "Contents/Resources"
            for relative in ("codex-cli/CodexCLI.app/Contents/MacOS/codex", "codex"):
                candidate = resources / relative
                if candidate.is_file() and os.access(candidate, os.X_OK):
                    return candidate
    return None


def check(cli):
    child = '[[hooks.Stop.hooks]]\ntype = "command"\ncommand = "true"\n'
    for valid in (True, False):
        with tempfile.TemporaryDirectory(prefix="codex-config-") as tmp:
            home = Path(tmp) / ".codex"
            home.mkdir()
            config = ("[[hooks.Stop]]\n" if valid else "") + child
            (home / "config.toml").write_text(config, encoding="utf-8")
            result = subprocess.run(
                [str(cli), "features", "list"], cwd=tmp, timeout=30,
                env={"HOME": tmp, "CODEX_HOME": str(home), "TMPDIR": tmp, "PATH": os.defpath},
                capture_output=True, text=True,
            )
            if valid and result.returncode:
                raise RuntimeError("桌面 CLI 无法加载完整的 Stop hook 配置")
            if not valid and (not result.returncode or
                              "invalid type: map, expected a sequence" not in result.stderr):
                raise RuntimeError("缺少父数组的样例未触发预期配置错误，请核对桌面 CLI 版本及诊断")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", type=Path, help="桌面端自带的 codex 可执行文件")
    args = parser.parse_args()
    cli = args.cli or desktop_cli()
    if not cli:
        parser.error("未找到桌面 CLI，请用 --cli 指定")
    check(cli.expanduser().resolve())
    print("桌面 CLI 已接受完整的 Stop hook，并拒绝缺少父数组的样例。")
