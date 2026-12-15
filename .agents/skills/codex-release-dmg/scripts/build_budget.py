"""Run one local build stage with a shared Cargo target and macOS disk accounting."""

import argparse
import datetime
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import time


GB = 1_000_000_000
MIN_FREE = 30 * GB


def main_target():
    common = Path(subprocess.check_output(
        ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], text=True
    ).strip())
    if common.name != ".git" or not (common.parent / "Cargo.toml").is_file():
        raise ValueError("无法确定主工作树，请指定 --target-dir")
    return common.parent / "target"


def write_counter(drivers, disk):
    # APFS 容器和每层虚拟设备可能重复统计同一写入，只读指定物理盘的驱动。
    for driver in drivers:
        if any(media.get("BSD Name") == disk and media.get("Whole")
               for media in driver.get("IORegistryEntryChildren", [])):
            count = driver.get("Statistics", {}).get("Bytes (Write)")
            key = driver.get("IORegistryEntryID")
            if isinstance(count, int) and key is not None:
                return key, count
    return None


def counter(path):
    if sys.platform != "darwin":
        return None
    try:
        def plist(*args):
            return plistlib.loads(subprocess.check_output(args, stderr=subprocess.DEVNULL, timeout=8))

        device = subprocess.check_output(["df", "-P", str(path)], text=True,
                                         stderr=subprocess.DEVNULL, timeout=8).splitlines()[-1].split()[0]
        info = plist("diskutil", "info", "-plist", device)
        stores = info.get("APFSPhysicalStores", [])
        if len(stores) != 1:
            return None
        disk = re.fullmatch(r"(disk\d+)s\d+", stores[0].get("APFSPhysicalStore", ""))
        if disk:
            return write_counter(plist("ioreg", "-arl", "-c", "IOBlockStorageDriver", "-d", "2"),
                                 disk.group(1))
    except (OSError, ValueError, IndexError, plistlib.InvalidFileException, subprocess.SubprocessError):
        pass
    return None


def delta(start, end):
    if start and end and start[0] == end[0] and end[1] >= start[1]:
        return end[1] - start[1]
    return None


def cache_bytes(target):
    if not target.exists():
        return 0
    return int(subprocess.check_output(["du", "-sk", str(target)]).split()[0]) * 1024


def summarize(log):
    stages = [json.loads(line) for line in log if line.strip()]
    if not stages or len({row["target"] for row in stages}) != 1:
        raise ValueError("需要同一缓存目录的非空阶段日志")
    measured = [row["deviceWriteBytes"] for row in stages if row["deviceWriteBytes"] is not None]
    total = sum(measured) if len(measured) == len(stages) else None
    if sum(measured) > 5 * GB:
        print("已计量阶段累计整盘写入超过 5 GB，含后台活动和交换。", file=sys.stderr)
    return {"stages": len(stages), "failedStages": sum(row["exitCode"] != 0 for row in stages),
            "cacheBefore": stages[0]["cacheBefore"], "cacheAfter": stages[-1]["cacheAfter"],
            "minFreeSampled": min(row["minFreeSampled"] for row in stages),
            "deviceWriteBytes": total, "measuredStages": len(measured),
            "measuredWriteBytes": sum(measured)}


def run(target, command, log):
    if target.is_symlink():
        raise ValueError("请直接指定共享缓存的真实目录")
    root = next(p for p in (target, *target.parents) if p.exists())
    volumes = {root, Path.cwd(), Path(tempfile.gettempdir())}

    def free():
        return min(shutil.disk_usage(p).free for p in volumes)

    env = dict(os.environ, CARGO_TARGET_DIR=str(target), CARGO_INCREMENTAL="0",
               CARGO_PROFILE_RELEASE_INCREMENTAL="false", CARGO_BUILD_JOBS="1")
    before = free()
    data = {"started": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "target": str(target), "freeBefore": before, "cacheBefore": cache_bytes(target),
            "jobs": 1, "incremental": False, "stage": Path(command[0]).name if command else "check"}
    if command and data["stage"] == "cargo":
        if command[1:2] not in (["test"], ["build"]):
            raise ValueError("此流程仅运行 cargo test 或 cargo build")
        flags = command[2:command.index("--") if "--" in command else None]
        if not {"--release", "--locked"}.issubset(flags) or any(
                flag.startswith(("-j", "--jobs", "--target-dir", "--profile", "--config"))
                for flag in flags):
            raise ValueError("请使用 --release --locked，并由脚本统一指定并发、缓存和 profile")
        data["stage"] += " " + command[1]

    low = before
    status = 0
    start = counter(root)
    begin = time.monotonic()
    if before < MIN_FREE:
        print("可用空间不足 30 GB，未启动本阶段。", file=sys.stderr)
        status = 75
    elif command:
        with subprocess.Popen(command, env=env) as process:
            while True:
                try:
                    status = process.wait(timeout=5)
                    break
                except subprocess.TimeoutExpired:
                    low = min(low, free())
    end = counter(root)
    after = free()
    data.update(exitCode=status, elapsedSeconds=round(time.monotonic() - begin, 2),
                freeAfter=after, minFreeSampled=min(low, after), cacheAfter=cache_bytes(target),
                deviceWriteBytes=delta(start, end), deviceDriverID=start[0] if start else None)
    if data["cacheAfter"] > 5 * GB:
        print("缓存超过 5 GB，请检查过期产物，未自动清理。", file=sys.stderr)
    if (data["deviceWriteBytes"] or 0) > 5 * GB:
        print("本阶段整盘写入超过 5 GB，含后台活动和交换。", file=sys.stderr)
    if data["minFreeSampled"] < MIN_FREE:
        print("检测到可用空间低于 30 GB，后续阶段请重新检查空间。", file=sys.stderr)
    line = json.dumps(data, ensure_ascii=False)
    print(line, file=sys.stderr)
    if log:
        log.write(line + "\n")
    return status if status >= 0 else 128 - status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-dir", type=Path)
    parser.add_argument("--log", type=Path)
    parser.add_argument("--summary", type=Path)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    try:
        if args.summary:
            if command or args.log or args.target_dir:
                parser.error("--summary 仅用于汇总已有日志")
            with args.summary.open(encoding="utf-8") as log:
                print(json.dumps(summarize(log), ensure_ascii=False))
            return 0
        target = args.target_dir.absolute() if args.target_dir else main_target()
        if args.log:
            with args.log.open("a", encoding="utf-8") as log:
                return run(target, command, log)
        return run(target, command, None)
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
