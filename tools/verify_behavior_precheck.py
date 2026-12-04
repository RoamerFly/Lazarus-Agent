"""Exercise the same-round candidate precheck on a frozen, team-owned APK case.

This is a device integration check without a model or APK modification. The
case's baseline should pass on its source; its requested behavior should fail
at the pre-registered step on that same source.
"""
from __future__ import annotations

import argparse
import hashlib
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


def failure_step(case: dict, requested_steps: list, override: int | None = None) -> int:
    """Use the frozen index; a CLI override is explicitly diagnostic only."""
    frozen = case.get("expected_failure_step", 7)
    for value in (frozen, override):
        if value is not None and (type(value) is not int or not 1 <= value <= len(requested_steps)):
            raise ValueError("预定失败步骤超出需求步骤范围")
    return frozen if override is None else override


def checked_case(case_path: Path):
    from agent_workspace import digest_file

    case_path = case_path.resolve()
    case = json.loads(case_path.read_text(encoding="utf-8"))
    source = (ROOT / case["source"]).resolve()
    if ROOT not in source.parents or not source.is_file() or source.suffix.lower() != ".apk":
        raise ValueError("用例 APK 不在本项目中")
    if digest_file(source) != case["source_sha256"]:
        raise ValueError("用例 APK 与冻结哈希不符")
    if case["target_api"] != 36:
        raise ValueError("当前集成检查只配置了 Android 16")
    baseline, requested = steps(case["baseline_steps"]), steps(case["steps"])
    failure_step(case, requested)
    return case, source, baseline, requested


def run(case_path: Path, output: Path, expected_failure_step: int | None = None):
    case_path = case_path.resolve()
    case, source, baseline_steps, requested_steps = checked_case(case_path)
    output = output.resolve()
    expected = failure_step(case, requested_steps, expected_failure_step)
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
              "source_sha256": case["source_sha256"], "api": 36,
              "frozen_expected_failure_step": failure_step(case, requested_steps),
              "checked_failure_step": expected,
              "diagnostic_override": expected_failure_step is not None}
    try:
        for name, plan in (("baseline", baseline_steps), ("requested", requested_steps)):
            directory = output / name
            directory.mkdir()
            report[name] = precheck_candidate(tester, source, case["source_sha256"],
                                              plan, directory)
            if name == "baseline" and report[name]["status"] == "passed":
                screenshot = subprocess.run([str(ADB), "-s", tester.serial, "exec-out",
                                             "screencap", "-p"], capture_output=True,
                                            timeout=20, check=True).stdout
                if not screenshot.startswith(b"\x89PNG\r\n\x1a\n") or len(screenshot) > 20_000_000:
                    raise ValueError("原包基线截图无效")
                (output / "baseline-final.png").write_bytes(screenshot)
        if report["baseline"]["status"] != "passed":
            raise AssertionError("原包冻结基线未通过")
        failed = report["requested"].get("first_failed_step")
        if report["requested"]["status"] != "failed" or not failed:
            raise AssertionError("原包没有复现预定行为失败")
        if failed["index"] != expected:
            raise AssertionError(f"需求在非预定步骤失败：{failed['index']}")
    finally:
        device.stop()
        report["device_stopped"] = True
        (output / "receipt.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                               encoding="utf-8")
    if expected_failure_step is None:
        baseline_report = output / "baseline" / f"behavior-precheck-{case['source_sha256']}.json"
        observation = json.loads(baseline_report.read_text(encoding="utf-8"))["row"]
        screenshot_path = output / "baseline-final.png"
        frozen_baseline = {"schema": 1,
                           "case_sha256": hashlib.sha256(case_path.read_bytes()).hexdigest(),
                           "source_sha256": case["source_sha256"],
                           "target_api": case["target_api"], "model_calls": 0,
                           "expected_failure_step": expected,
                           "steps": baseline_steps, "observation": observation,
                           "screenshot_sha256": hashlib.sha256(screenshot_path.read_bytes()).hexdigest(),
                           "device_stopped": True}
        (output / "baseline-receipt.json").write_text(
            json.dumps(frozen_baseline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"baseline": report["baseline"]["status"],
                      "requested": report["requested"]["status"],
                      "first_failed_step": report["requested"]["first_failed_step"]["index"],
                      "baseline_receipt_written": expected_failure_step is None},
                     ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--expected-failure-step", type=int,
                        help="diagnostic override only; no frozen baseline receipt is produced")
    parser.add_argument("--check-only", action="store_true",
                        help="validate the frozen APK hash and both plans without starting a device")
    args = parser.parse_args()
    if args.check_only:
        case, source, baseline, requested = checked_case(args.case)
        expected = failure_step(case, requested, args.expected_failure_step)
        print(json.dumps({"case": str(args.case), "source": str(source),
                          "source_sha256": case["source_sha256"],
                          "baseline_steps": len(baseline), "requested_steps": len(requested),
                          "frozen_expected_failure_step": failure_step(case, requested),
                          "checked_failure_step": expected,
                          "diagnostic_override": args.expected_failure_step is not None,
                          "device_started": False}, ensure_ascii=False))
    else:
        run(args.case, args.output, args.expected_failure_step)
