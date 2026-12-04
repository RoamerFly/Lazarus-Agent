"""Check crash attribution for a pinned APK on a dedicated Android emulator.

This is a device evidence check, not an APK repair or a model trial. It starts
with no ADB device, installs the supplied APK, and writes an ignored receipt.
"""
from argparse import ArgumentParser
import hashlib
import json
import os
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--apk", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--package", required=True)
    parser.add_argument("--expect-marker", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    apk, out = args.apk.resolve(), args.out.resolve()
    if (not apk.is_file() or sha(apk) != args.sha256 or
            out.exists() or out == (ROOT / "build").resolve() or
            not out.is_relative_to((ROOT / "build").resolve())):
        parser.error("Use a pinned APK and a fresh ignored build/ output directory")
    if not args.expect_marker or len(args.expect_marker) > 200:
        parser.error("--expect-marker must be 1 to 200 characters")
    out.mkdir(parents=True)
    os.environ["REVIVER_SDK"] = str((ROOT / "dist/env/android-sdk").resolve())
    os.environ["REVIVER_JAVA_HOME"] = str((ROOT / "dist/env/jre").resolve())
    os.environ["LAZARUS_STORAGE_ROOT"] = str(out / "storage")
    os.environ["LAZARUS_MIGRATE_LEGACY"] = "0"
    os.environ["REVIVER_LAB"] = str(out / "lab")

    import bench_device
    from agent_device import AgentDevice
    from diagnose import inspect_package

    facts = inspect_package(apk, bench_device.TOOLS)
    if facts["package"] != args.package:
        raise ValueError("Pinned APK package differs from expected package")
    devices = bench_device.invoke([bench_device.ADB, "devices"], 15)
    if devices.returncode or devices.stdout.strip() != b"List of devices attached":
        raise RuntimeError("Start with no ADB device; only the owned emulator may be tested")
    device = bench_device.Device(allow_existing=False)
    tester = AgentDevice(device, "runtime-evidence-candidate", 36,
                         bench_device.TOOLS, lambda message: print(message, flush=True))
    receipt = {"schema": 1, "apk_sha256": args.sha256,
               "package": args.package, "target_api": 36,
               "expected_marker": args.expect_marker}
    try:
        result = tester.test(apk, args.sha256, capture_ui=False)
        runtime = tester.runtime_evidence()
        receipt["device"] = result
        receipt["runtime"] = runtime
        receipt["marker_found"] = args.expect_marker in runtime["log"]
        receipt["passed"] = bool(
            result["installed_sha256"] == args.sha256 and
            runtime["candidate_sha256"] == args.sha256 and
            runtime["installed_sha256"] == args.sha256 and
            runtime["scope"] == "package-pids-only" and
            runtime["fresh_crash_after_launch"] is True and
            receipt["marker_found"])
    finally:
        device.stop()
        remaining = bench_device.invoke([bench_device.ADB, "devices"], 15)
        receipt["device_stopped"] = bool(
            remaining.returncode == 0 and
            remaining.stdout.strip() == b"List of devices attached")
        (out / "receipt.json").write_text(
            json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": receipt["passed"],
                      "fresh_crash_after_launch": runtime["fresh_crash_after_launch"],
                      "installed_sha256": runtime["installed_sha256"],
                      "marker_found": receipt["marker_found"]}, ensure_ascii=False))
    return 0 if receipt["passed"] and receipt["device_stopped"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
