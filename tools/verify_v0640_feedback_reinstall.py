"""Independently reinstall the frozen v0.6.40 Flash feedback candidates.

This uses a new dedicated Android 16 emulator session and no model calls.
The APKs and screenshot remain in the ignored build directory.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build/f01-v0640-feedback-independent-r2"
SOURCE = ROOT / "build/f01-v0640-feedback-flash-once/first-candidate.apk"
CANDIDATE = ROOT / "build/f01-v0640-feedback-flash-once/repaired-candidate.apk"
EXE = ROOT / "dist/Lazarus-Agent.exe"
EXPECTED = {
    EXE: "2d53b0f782082acb936047ced1e0ecccd9712f401a93c5989b8a70f452cee69a",
    SOURCE: "e7badafec44ce9c0ffc9d589c19a50ea48e956aafb2bfbbc429e17d4ff5d7cb3",
    CANDIDATE: "4ab6b82728db65eac10b4d84870bac10e3c549aaafe58d7344c3a8e2ef1e936c",
}
STEPS = [
    {"action": "tap", "value": "开始计时"},
    {"action": "expect", "value": "第1次计时已启动"},
    {"action": "tap", "value": "开始计时"},
    {"action": "expect", "value": "第2次计时已启动"},
]


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    if OUT.exists():
        raise FileExistsError("The independent trial already exists")
    if any(not path.is_file() or sha(path) != expected for path, expected in EXPECTED.items()):
        raise ValueError("Frozen EXE or APK bytes changed")
    adb = ROOT / "dist/env/android-sdk/platform-tools/adb.exe"
    if subprocess.run([str(adb), "devices"], capture_output=True, timeout=15).stdout.strip() != b"List of devices attached":
        raise RuntimeError("Start with no connected ADB device")
    OUT.mkdir(parents=True)
    os.environ["REVIVER_SDK"] = str(ROOT / "dist/env/android-sdk")
    os.environ["REVIVER_LAB"] = str(ROOT / "build/f01-r9-sensor-workbench/storage/runtimes/android-lab")
    os.environ["LAZARUS_STORAGE_ROOT"] = str(OUT / "storage")
    os.environ["LAZARUS_MIGRATE_LEGACY"] = "0"
    sys.path.insert(0, str(ROOT))
    from agent_acceptance import verify
    from agent_device import AgentDevice
    from bench_device import ADB, TOOLS, Device, invoke

    device = Device(allow_existing=False)
    receipt = {"schema": 1, "api": 36, "exe_sha256": EXPECTED[EXE],
               "baseline_sha256": EXPECTED[SOURCE], "candidate_sha256": EXPECTED[CANDIDATE],
               "model_calls": 0, "steps": STEPS}
    try:
        report = verify(SOURCE, EXPECTED[SOURCE], CANDIDATE, EXPECTED[CANDIDATE],
                        [36], STEPS,
                        lambda api: AgentDevice(device, "v0640-independent", api, TOOLS,
                                                lambda message: print(message, flush=True)),
                        lambda api: api == 36,
                        lambda message: print(message, flush=True))
        receipt["report"] = report
        row = report["rows"][0]
        if not (report["status"] == "behavior-verified"
                and row["comparison"] == "baseline-check-failed"
                and row["baseline"]["function"] == "failed"
                and row["candidate"]["install"] == "passed"
                and row["candidate"]["launch"] == "passed"
                and row["candidate"]["function"] == "passed"
                and row["candidate"]["device"]["installed_sha256"] == EXPECTED[CANDIDATE]
                and all(step["status"] == "passed" for step in row["candidate"]["steps"])):
            raise RuntimeError("Fresh-device behavior comparison failed")
        serial = device.serial
        frame = invoke([ADB, "-s", serial, "exec-out", "screencap", "-p"], 30)
        if frame.returncode or not frame.stdout.startswith(b"\x89PNG\r\n\x1a\n"):
            raise RuntimeError("Final device screenshot failed")
        screenshot = OUT / "02-after-two-taps.png"
        screenshot.write_bytes(frame.stdout)
        receipt["screenshot_sha256"] = sha(screenshot)
        print(json.dumps({"status": report["status"], "comparison": row["comparison"],
                          "candidate_sha256": EXPECTED[CANDIDATE],
                          "screenshot_sha256": receipt["screenshot_sha256"]},
                         ensure_ascii=False), flush=True)
    except Exception as error:
        receipt["error"] = f"{type(error).__name__}: {str(error)[:500]}"
        raise
    finally:
        device.stop()
        receipt["device_stopped"] = True
        (OUT / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")


if __name__ == "__main__":
    main()
