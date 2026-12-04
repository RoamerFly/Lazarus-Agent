"""Independently replay a frozen holdout plan on a signed candidate, without a model.

The holdout JSON must not be sent to the feature-edit agent. This command owns
its disposable Android device and records the candidate's installed APK hash.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent_acceptance import parse_steps, verify, verified_for
from agent_device import AgentDevice
from agent_workspace import digest_file
import bench_device


def checked_inputs(case_path: Path, candidate: Path, expected_sha: str):
    case_path, candidate = case_path.resolve(), candidate.resolve()
    if not case_path.is_file() or not case_path.is_relative_to(ROOT):
        raise ValueError("留出用例必须是项目内的冻结文件")
    case = json.loads(case_path.read_text(encoding="utf-8"))
    if (not isinstance(case, dict) or case.get("schema") != 1 or
            case.get("target_api") != 36 or not isinstance(case.get("source"), str) or
            not isinstance(case.get("source_sha256"), str) or
            not isinstance(case.get("steps"), list)):
        raise ValueError("留出用例格式或目标版本不受支持")
    source = (ROOT / case["source"]).resolve()
    if (not source.is_relative_to(ROOT) or not source.is_file() or
            source.suffix.lower() != ".apk" or
            digest_file(source) != case["source_sha256"]):
        raise ValueError("原 APK 与冻结哈希不符")
    if (not candidate.is_file() or candidate.suffix.lower() != ".apk" or
            not re.fullmatch(r"[0-9a-f]{64}", expected_sha) or
            digest_file(candidate) != expected_sha):
        raise ValueError("候选 APK 与指定哈希不符")
    steps = parse_steps({"steps": [{"action": row[0],
                                    **({"value": row[1]} if len(row) == 2 else {})}
                                   for row in case["steps"]]})
    return case, source, steps


def run(case_path: Path, candidate: Path, expected_sha: str, output: Path, check_only=False):
    from compatibility_matrix import normalize_targets
    from reviver import INSTALL_FLOOR

    case, source, steps = checked_inputs(case_path, candidate, expected_sha)
    metadata = {"schema": 1, "case_sha256": digest_file(case_path),
                "source_sha256": case["source_sha256"],
                "candidate_sha256": expected_sha, "target_api": case["target_api"],
                "model_calls": 0, "steps": steps}
    if check_only:
        return {**metadata, "status": "inputs-verified", "device_started": False}, True
    output = output.resolve()
    if output.exists():
        raise FileExistsError("请为留出复核使用新的报告路径")
    devices = subprocess.run([str(bench_device.ADB), "devices"],
                             capture_output=True, timeout=15, check=True)
    if devices.stdout.strip() != b"List of devices attached":
        raise RuntimeError("留出复核要求先退出其他 ADB 设备")
    device = bench_device.Device(allow_existing=False)
    owner = "heldout-feature-" + uuid.uuid4().hex
    targets = normalize_targets([case["target_api"]], INSTALL_FLOOR, 36)
    try:
        report = verify(source, case["source_sha256"], candidate, expected_sha,
                        targets, steps,
                        lambda api: AgentDevice(device, owner, api, bench_device.TOOLS, print),
                        bench_device.ready, print)
    finally:
        device.stop()
    result = {**metadata, "device_stopped": True, "report": report,
              "status": report["status"]}
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    return result, verified_for(report, expected_sha)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--candidate-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args(argv)
    result, passed = run(args.case, args.candidate, args.candidate_sha,
                         args.output, args.check_only)
    print(json.dumps({key: result[key] for key in
                      ("status", "source_sha256", "candidate_sha256", "model_calls")},
                     ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
