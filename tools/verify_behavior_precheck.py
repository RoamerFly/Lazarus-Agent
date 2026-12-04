"""Exercise the same-round candidate precheck on a frozen, team-owned APK case.

This is a device integration check without a model or APK modification. The
case's baseline should pass on its source; its requested behavior should fail
at the pre-registered step on that same source.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def steps(rows):
    from agent_acceptance import parse_steps

    return parse_steps({"steps": [{"action": row[0], **({"value": row[1]} if len(row) == 2 else {})}
                                  for row in rows]})


def run(case_path: Path, output: Path):
    from agent_workspace import digest_file

    case_path = case_path.resolve()
    output = output.resolve()
    case = json.loads(case_path.read_text(encoding="utf-8"))
    source = (ROOT / case["source"]).resolve()
    if ROOT not in source.parents or not source.is_file() or source.suffix.lower() != ".apk":
        raise ValueError("用例 APK 不在本项目中")
    if digest_file(source) != case["source_sha256"]:
        raise ValueError("用例 APK 与冻结哈希不符")
    if case["target_api"] != 36:
        raise ValueError("当前集成检查只配置了 Android 16")
    if output.exists():
        raise FileExistsError("输出目录已存在，请使用本轮独立路径")
    output.mkdir(parents=True)
    os.environ["REVIVER_SDK"] = str(ROOT / "dist/env/android-sdk")
    os.environ["LAZARUS_STORAGE_ROOT"] = str(output / "storage")
    os.environ["REVIVER_LAB"] = str(output / "lab")
    os.environ["LAZARUS_MIGRATE_LEGACY"] = "0"

    from agent_acceptance import precheck_candidate
    from agent_device import AgentDevice
    from bench_device import ADB, TOOLS, Device

    listed = subprocess.run([str(ADB), "devices"], capture_output=True, text=True, timeout=15)
    if listed.returncode or any("\t" in line for line in listed.stdout.splitlines()[1:]):
        raise RuntimeError("ADB 已有设备，请先退出其他设备测试")

    device = Device(allow_existing=False)
    tester = AgentDevice(device, "behavior-precheck-" + uuid.uuid4().hex, 36, TOOLS, print)
    report = {"schema": 1, "case": case_path.name,
              "source_sha256": case["source_sha256"], "api": 36}
    try:
        for name, plan in (("baseline", steps(case["baseline_steps"])),
                           ("requested", steps(case["steps"]))):
            directory = output / name
            directory.mkdir()
            report[name] = precheck_candidate(tester, source, case["source_sha256"],
                                              plan, directory)
        if report["baseline"]["status"] != "passed":
            raise AssertionError("原包冻结基线未通过")
        failed = report["requested"].get("first_failed_step")
        if report["requested"]["status"] != "failed" or not failed:
            raise AssertionError("原包没有复现预定行为失败")
        if failed["index"] != 7:
            raise AssertionError(f"需求在非预定步骤失败：{failed['index']}")
    finally:
        device.stop()
        report["device_stopped"] = True
        (output / "receipt.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                               encoding="utf-8")
    print(json.dumps({"baseline": report["baseline"]["status"],
                      "requested": report["requested"]["status"],
                      "first_failed_step": report["requested"]["first_failed_step"]["index"]},
                     ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    run(args.case, args.output)
