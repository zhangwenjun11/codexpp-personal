#!/usr/bin/env python3
"""打包已构建的本地修订版，只清理本次临时文件，不安装或启动应用。"""
import argparse
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import time


def run(args):
    result = subprocess.run([str(a) for a in args], capture_output=True, check=False)
    if result.returncode:
        raise RuntimeError("命令失败：" + " ".join(map(str, args)) + "\n" +
                           result.stderr.decode(errors="replace")[-2500:])
    return result.stdout


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def indexed_apps():
    try:
        paths = run(["mdfind", "-0", 'kMDItemFSName == "Codex++.app"'])
    except (OSError, RuntimeError) as error:
        print("无法核对 Spotlight：" + str(error), file=sys.stderr)
        return None
    return {os.fsdecode(p) for p in paths.split(b"\0") if p and os.path.isdir(p)}


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--upstream-tag", required=True)
    parser.add_argument("--upstream-sha", required=True)
    parser.add_argument("--customizations-branch", required=True)
    parser.add_argument("--customizations-sha", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true", help="检查输入并输出计划，不写文件")
    return parser.parse_args()


def main():
    args = parse_args()
    if sys.platform != "darwin":
        raise RuntimeError("DMG 打包仅支持 macOS")
    repo, binary, output = (p.expanduser().resolve() for p in
                            (args.repo, args.binary, args.output_dir))
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,3}(?:[-+][A-Za-z0-9.-]+)?", args.version):
        raise ValueError("版本号不合法")
    if not re.fullmatch(r"[0-9a-fA-F]{40}", args.upstream_sha):
        raise ValueError("上游 SHA 必须为完整的 40 位提交 SHA")
    if not re.fullmatch(r"[0-9a-fA-F]{40}", args.customizations_sha):
        raise ValueError("定制源 SHA 必须为完整的 40 位提交 SHA")
    if not args.upstream_tag or any(ord(c) < 32 for c in args.upstream_tag):
        raise ValueError("上游标签不合法")
    if not (repo / "Cargo.toml").is_file() or not binary.is_file():
        raise ValueError("仓库或本次构建产物不存在")
    if not os.access(binary, os.X_OK):
        raise ValueError("构建产物不可执行")
    if output.exists():
        raise FileExistsError("拒绝覆盖已有交付目录：" + str(output))
    for tool in ["git", "plutil", "hdiutil", "codesign", "lipo", "sips", "iconutil"]:
        if not shutil.which(tool):
            raise RuntimeError("缺少系统工具：" + tool)
    head = run(["git", "-C", repo, "rev-parse", "HEAD"]).decode().strip()
    source_changes = run(["git", "-C", repo, "diff", "--name-only", "HEAD", "--",
                          "apps", "crates", "assets", "Cargo.toml", "Cargo.lock"]).decode().strip()
    if source_changes:
        raise ValueError("源码仍有未提交改动，先固定构建身份：\n" + source_changes)
    upstream = run(["git", "-C", repo, "rev-parse", args.upstream_sha + "^{commit}"]).decode().strip()
    if upstream != args.upstream_sha.lower():
        raise ValueError("上游 SHA 核对失败")
    tag_sha = run(["git", "-C", repo, "rev-parse", "refs/tags/" + args.upstream_tag + "^{commit}"]).decode().strip()
    if tag_sha != upstream:
        raise ValueError("标签对应 SHA 与用户确认值不一致")
    package_section = (repo / "Cargo.toml").read_text().split("[workspace.package]", 1)[1].split("\n[", 1)[0]
    source_version = re.search(r'^version\s*=\s*"([^"]+)"', package_section, re.M)
    if not source_version or source_version[1] != args.version or args.upstream_tag.removeprefix("v") != args.version:
        raise ValueError("标签、源码和打包版本不一致")
    # 不要求工作树 HEAD 等于上游：它应包含本地补丁，但必须基于确认的版本。
    run(["git", "-C", repo, "merge-base", "--is-ancestor", upstream, head])
    custom_sha = run(["git", "-C", repo, "rev-parse", args.customizations_sha + "^{commit}"]).decode().strip()
    branch_sha = run(["git", "-C", repo, "rev-parse", "refs/heads/" + args.customizations_branch]).decode().strip()
    if branch_sha != custom_sha:
        raise ValueError("常用定制分支已变化，需重新核对确认的源版本")
    # 集成结果必须保留全部旧定制历史，而不是只 cherry-pick 一项已知功能。
    run(["git", "-C", repo, "merge-base", "--is-ancestor", custom_sha, head])
    architectures = run(["lipo", "-archs", binary]).decode().strip().split()
    if set(architectures) == {"arm64", "x86_64"}:
        arch = "universal"
    elif len(architectures) == 1 and architectures[0] in ["arm64", "x86_64"]:
        arch = architectures[0]
    else:
        raise ValueError("不支持的架构：" + repr(architectures))
    icons = repo / "apps/codex-plus-manager/src-tauri/icons"
    icon = icons / "icon-macos.png"
    if not icon.is_file():
        icon = icons / "icon.png"
    if not icon.is_file():
        raise FileNotFoundError("缺少仓库图标")
    plan = {"version": args.version, "upstreamTag": args.upstream_tag,
            "upstreamSha": upstream, "localHead": head, "architecture": arch,
            "customizationsBranch": args.customizations_branch, "customizationsSourceSha": custom_sha,
            "binary": str(binary), "output": str(output), "signing": "ad-hoc",
            "deliveryMode": "dmg-only"}
    if args.dry_run:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return

    package(plan, binary, icon, output)
    print(json.dumps(plan, ensure_ascii=False, indent=2))


def package(plan, binary, icon, output):
    name = f"CodexPlusPlus-{plan['version']}-local-customizations-macos-{plan['architecture']}.dmg"
    dmg = output / name
    before = indexed_apps()
    try:
        with tempfile.TemporaryDirectory(prefix="codex-dmg-", suffix=".noindex") as tmp:
            work = Path(tmp)
            signed_hash = build_image(work, binary, icon, plan["version"], plan["localHead"], work / name)
            output.mkdir(parents=True, exist_ok=False)
            shutil.move(work / name, dmg)
    finally:
        after = indexed_apps()
        added = sorted(after - before) if before is not None and after is not None else None
        if added:
            print("Spotlight 新增同名应用，请核对来源，未自动清理：" + repr(added), file=sys.stderr)
    digest = sha256(dmg)
    (output / "SHA256SUMS").write_text(digest + "  " + name + "\n", encoding="utf-8")
    plan.update({"createdAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                 "binarySha256": sha256(binary), "signedBinarySha256": signed_hash,
                 "dmg": str(dmg), "dmgSha256": digest, "dmgBytes": dmg.stat().st_size,
                 "newIndexedApps": added, "notarized": False, "imageAndBundleVerified": True,
                 "installed": False, "verificationScope": "镜像完整性、签名和包内哈希，源码与 binary 身份由本次成功构建记录确认"})
    (output / "manifest.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_image(work, binary, icon, version, head, dmg):
    stage = work / "stage"
    app = stage / "Codex++.app"
    contents = app / "Contents"
    (contents / "MacOS").mkdir(parents=True)
    (contents / "Resources").mkdir()
    packaged = contents / "MacOS/CodexPlusPlus"
    shutil.copyfile(binary, packaged)
    packaged.chmod(0o755)
    iconset = work / "iconset.iconset"
    iconset.mkdir()
    for size in [16, 32, 128, 256, 512]:
        for scale, suffix in [(1, ""), (2, "@2x")]:
            run(["sips", "-z", str(size * scale), str(size * scale), icon,
                 "--out", iconset / ("icon_" + str(size) + "x" + str(size) + suffix + ".png")])
    run(["iconutil", "-c", "icns", iconset, "-o", contents / "Resources/codex-plus-plus.icns"])
    metadata = {"CFBundleName": "Codex++", "CFBundleDisplayName": "Codex++",
                "CFBundleIdentifier": "com.bigpizzav3.codexplusplus",
                "CFBundleExecutable": "CodexPlusPlus", "CFBundlePackageType": "APPL",
                "CFBundleVersion": version, "CFBundleShortVersionString": version,
                "CFBundleInfoDictionaryVersion": "6.0", "CFBundleIconFile": "codex-plus-plus.icns",
                "LSMinimumSystemVersion": "12.0", "NSHighResolutionCapable": True,
                "LSUIElement": False, "CodexPlusUnifiedApp": True,
                "CodexPlusLocalPatch": "local-customizations",
                "CodexPlusCustomizationHead": head,
                "CFBundleURLTypes": [{"CFBundleURLName": "Codex++ Links",
                                      "CFBundleURLSchemes": ["codexplusplus", "dreamskin"]}]}
    with (contents / "Info.plist").open("wb") as stream:
        plistlib.dump(metadata, stream)
    (contents / "PkgInfo").write_bytes(b"APPL????")
    (stage / "Applications").symlink_to("/Applications", target_is_directory=True)
    (stage / "安装说明.txt").write_text(
        "Codex++ " + version + " 本地修订版\n\n"
        "退出 Codex++ 管理器，将 Codex++.app 拖入 Applications 替换，然后从 Applications 打开。\n"
        "这是常用本地定制分支构建，具体功能和使用入口以本次交付清单为准。\n"
        "安装包不包含个人配置，安装本身不改变各功能开关。\n"
        "本地签名，未经 Apple 公证，不是官方发布包。后续官方更新可能覆盖补丁。\n"
        "本包不会自动安装、启动或更改个人配置，也不保证消除所有卡顿。\n", encoding="utf-8")
    run(["codesign", "--force", "--deep", "--sign", "-", app])
    run(["codesign", "--verify", "--deep", "--strict", app])
    run(["plutil", "-lint", contents / "Info.plist"])
    signed_hash = sha256(packaged)
    stage_bytes = sum(p.stat().st_size for p in stage.rglob("*") if p.is_file() and not p.is_symlink())
    capacity_mb = max(512, math.ceil(stage_bytes / (1024 * 1024) * 1.5) + 128)
    run(["hdiutil", "create", "-size", str(capacity_mb) + "m", "-fs", "HFS+",
         "-volname", "Codex++ 本地修订版", "-srcfolder", stage, "-format", "UDZO", dmg])
    run(["hdiutil", "verify", dmg])
    # 挂载点独立于待清理的工作目录。卸载失败时也不遍历挂载卷。
    mount = work.with_name(work.name + "-mount")
    attached = False
    try:
        run(["hdiutil", "attach", "-readonly", "-nobrowse", "-noautoopen", "-mountpoint", mount, dmg])
        attached = True
        mounted_app = mount / "Codex++.app"
        run(["codesign", "--verify", "--deep", "--strict", mounted_app])
        if sha256(mounted_app / "Contents/MacOS/CodexPlusPlus") != signed_hash:
            raise RuntimeError("挂载后的程序哈希不匹配")
        with (mounted_app / "Contents/Info.plist").open("rb") as stream:
            if "LSEnvironment" in plistlib.load(stream):
                raise RuntimeError("安装包意外包含测试环境覆盖项")
        forbidden = {"settings.json", "auth.json", "gateway.json", "config.toml", ".env"}
        if any(p.name in forbidden for p in mounted_app.rglob("*")):
            raise RuntimeError("安装包包含不允许的个人配置文件")
    finally:
        if attached or mount.is_mount():
            for attempt in range(3):
                try:
                    run(["hdiutil", "detach", mount])
                    break
                except RuntimeError:
                    if attempt == 2:
                        raise
                    time.sleep(1)
    return signed_hash


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError) as error:
        print("打包未完成：" + str(error), file=sys.stderr)
        sys.exit(1)
