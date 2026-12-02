"""Verify Sensor Readout's offline install repair through the packaged EXE.

Uses a fresh private workbench store and the owned Android 16 emulator. No
model endpoint or API key is configured. The exported APK can then be checked
by run_r9_sensor_functional.py in a second, fresh emulator session.
"""
from __future__ import annotations

from argparse import ArgumentParser
import json
import os
from pathlib import Path
import subprocess
import time

from verify_exe_agent_stub import ADB, EXE, ROOT, free_port, request, sha, stop_owned_emulator


SOURCE = ROOT / "old_apk/Sensor-Readout-2.4.apk"


def wait_job(base: str, token: str, job_id: str, action: str) -> dict:
    deadline = time.monotonic() + 900
    while time.monotonic() < deadline:
        state = json.loads(request(base, f"/api/jobs/{job_id}", token))
        if state["status"] != "running":
            return state
        events = state.get("events") or []
        if events:
            print(action, events[-1].get("text", "")[:150], flush=True)
        time.sleep(3)
    raise TimeoutError(f"{action} did not finish in 900 seconds")


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    if not out.is_relative_to((ROOT / "build").resolve()) or out.exists():
        raise ValueError("Use a new directory under ignored build/")
    if not EXE.is_file() or not SOURCE.is_file():
        raise FileNotFoundError("Packaged EXE or Sensor Readout original missing")
    devices = subprocess.run([str(ADB), "devices"], capture_output=True, timeout=15)
    if devices.stdout.strip() != b"List of devices attached":
        raise RuntimeError("ADB has another device; do not operate it")
    out.mkdir(parents=True)
    port = free_port()
    env = os.environ.copy()
    for name in list(env):
        if name.startswith(("REVIVER_MODEL", "REVIVER_AGENT_MODEL", "LAZARUS_")):
            env.pop(name)
    env.update(REVIVER_PORT=str(port), LAZARUS_STORAGE_ROOT=str(out / "storage"),
               LAZARUS_MIGRATE_LEGACY="0", REVIVER_SDK=str(ROOT / "dist/env/android-sdk"),
               REVIVER_LAB=str(ROOT / "build/f01-r9-sensor-workbench/storage/runtimes/android-lab"),
               JAVA_HOME=str(ROOT / "dist/env/jre"))
    process = subprocess.Popen([str(EXE)], cwd=EXE.parent, env=env,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL,
                               creationflags=subprocess.CREATE_NO_WINDOW)
    receipt = {"exe_sha256": sha(EXE), "source_sha256": sha(SOURCE),
               "api": 36, "model": None, "real_model_calls": 0}
    try:
        base = f"http://127.0.0.1:{port}"
        deadline = time.monotonic() + 70
        while True:
            try:
                config = json.loads(request(base, "/api/config"))
                break
            except OSError:
                if process.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("Packaged workbench did not start")
                time.sleep(.5)
        if config.get("model") is not None or not config.get("targets", {}).get("36"):
            raise RuntimeError("Isolated workbench did not load offline Android 16 configuration")
        token = config["token"]
        imported = json.loads(request(base, "/api/import/36", token, SOURCE.read_bytes()))
        job_id = imported["id"]
        receipt["job_id"] = job_id
        if imported["package"]["sha256"] != receipt["source_sha256"]:
            raise RuntimeError("Imported source digest mismatch")
        for action in ("original", "repair"):
            request(base, f"/api/jobs/{job_id}/action/{action}", token, b"{}")
            state = wait_job(base, token, job_id, action)
            receipt[f"{action}_status"] = state["status"]
            if state["status"] != "ready":
                raise RuntimeError(f"{action} ended with {state['status']}")
        original = state["tests"][0]
        repaired = state["tests"][-1]
        receipt["original_install"] = original["install"]
        receipt["repaired_install"] = repaired["install"]
        receipt["repaired_launch"] = repaired["launch"]
        receipt["repaired_runtime"] = repaired.get("runtime")
        if (original["install"]["exit"] == 0 or
                "INSTALL_FAILED_DEPRECATED_SDK_VERSION" not in original["install"]["output"]):
            raise RuntimeError("Original install failure was not reproduced")
        if (repaired["install"]["exit"] or repaired["launch"]["exit"] or
                repaired["launch"].get("focused_package") != "de.onyxbits.sensorreadout"):
            raise RuntimeError("Workbench repair did not install and launch")
        data = request(base, f"/api/jobs/{job_id}/export/apk", token)
        target = out / "exported.apk"
        target.write_bytes(data)
        receipt["export_sha256"] = sha(target)
        receipt["export_bytes"] = len(data)
        if state["export"]["sha256"] != receipt["export_sha256"]:
            raise RuntimeError("Export digest mismatch")
        print(json.dumps({"job_id": job_id, "original_install_exit": original["install"]["exit"],
                          "repaired_install_exit": repaired["install"]["exit"],
                          "repaired_launch_exit": repaired["launch"]["exit"],
                          "export_sha256": receipt["export_sha256"]}, ensure_ascii=False), flush=True)
    finally:
        (out / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
        subprocess.run(["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                       capture_output=True, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
        process.wait(timeout=15)
        stop_owned_emulator()


if __name__ == "__main__":
    main()
