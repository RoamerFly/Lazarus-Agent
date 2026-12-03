"""Replay a frozen, team-owned route-sheet runtime crash on private API 36.

This is an independent device check, not a product repair rule. It can verify
either the broken input or a later APK candidate against the same UI steps.
"""
from argparse import ArgumentParser
import hashlib
import json
import os
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
PROTOCOL = ROOT / "tools/f01-runtime-crash-case.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--apk", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to((ROOT / "build").resolve()) or output.exists():
        parser.error("Use a fresh ignored build/ output directory")
    case = json.loads(PROTOCOL.read_text(encoding="utf-8"))
    source = ROOT / case["source"]
    if digest(source) != case["source_sha256"]:
        raise ValueError("Frozen source hash differs")
    apk = (args.apk or source).resolve()
    if not apk.is_file():
        raise FileNotFoundError(apk)
    output.mkdir(parents=True)
    os.environ["REVIVER_SDK"] = str((ROOT / "dist/env/android-sdk").resolve())
    os.environ["REVIVER_JAVA_HOME"] = str((ROOT / "dist/env/jre").resolve())
    os.environ["LAZARUS_STORAGE_ROOT"] = str(output / "storage")
    os.environ["LAZARUS_MIGRATE_LEGACY"] = "0"
    os.environ["REVIVER_LAB"] = str(output / "lab")

    import bench_device
    from agent_acceptance import _observe, parse_steps
    from agent_device import AgentDevice

    requested_steps = []
    for step in case["steps"]:
        requested_steps.append({"action": step[0], **({"value": step[1]} if len(step) == 2 else {})})
    steps = parse_steps({"steps": requested_steps})
    device = bench_device.Device(allow_existing=False)
    tester = AgentDevice(device, "f01-runtime-crash-fixture", case["target_api"],
                         bench_device.TOOLS, lambda message: print(message, flush=True))
    try:
        row = _observe(tester, apk, digest(apk), steps)
        try:
            row["runtime_evidence"] = tester.runtime_evidence()
        except (ValueError, RuntimeError, OSError) as error:
            row["runtime_evidence_error"] = str(error)[:500]
        result = {"schema": 1, "source_sha256": case["source_sha256"],
                  "tested_sha256": digest(apk), "target_api": case["target_api"],
                  "source_is_tested": apk == source.resolve(), "row": row}
        (output / "receipt.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                             encoding="utf-8")
        print(json.dumps({"install": row["install"], "launch": row["launch"],
                          "function": row["function"], "steps_passed": sum(
                              step["status"] == "passed" for step in row["steps"]),
                          "failure": row.get("failure"), "output": str(output)}, ensure_ascii=False))
    finally:
        device.stop()


if __name__ == "__main__":
    main()
