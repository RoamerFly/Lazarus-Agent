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
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.verify_exe_agent_stub import free_port, request, sha


def portable_paths(dist: Path) -> dict[str, Path]:
    """Resolve every executable and sample from the selected portable tree."""
    dist = dist.resolve(strict=True)
    paths = {"dist": dist, "exe": dist / "Lazarus-Agent.exe",
             "adb": dist / "env/android-sdk/platform-tools/adb.exe",
             "sdk": dist / "env/android-sdk", "java": dist / "env/jre",
             "apktool": dist / "env/apktool/apktool_2.12.1.jar",
             "source": dist / "old_apk/Sensor-Readout-2.4.apk"}
    for name in ("exe", "adb", "apktool", "source"):
        if not paths[name].is_file():
            raise FileNotFoundError(paths[name])
    if not (dist / "portable.flag").is_file() or not paths["java"].is_dir():
        raise FileNotFoundError("Selected dist has no portable marker or bundled Java")
    return paths


def stop_owned_emulator(adb: Path) -> bool:
    """Stop only the expected private API 36 AVD, never an unrelated device."""
    devices = subprocess.run([str(adb), "devices"], capture_output=True, timeout=15)
    if devices.returncode or b"emulator-5578\tdevice" not in devices.stdout:
        return False
    name = subprocess.run([str(adb), "-s", "emulator-5578", "emu", "avd", "name"],
                          capture_output=True, timeout=15)
    if name.returncode or name.stdout.splitlines()[:1] != [b"ReviverBench36"]:
        return False
    killed = subprocess.run([str(adb), "-s", "emulator-5578", "emu", "kill"],
                            capture_output=True, timeout=15)
    return killed.returncode == 0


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
    parser.add_argument("--dist", type=Path, default=ROOT / "dist",
                        help="complete portable directory; defaults to the project dist/")
    args = parser.parse_args()
    out = args.out.resolve()
    if not out.is_relative_to((ROOT / "build").resolve()) or out.exists():
        raise ValueError("Use a new directory under ignored build/")
    paths = portable_paths(args.dist)
    devices = subprocess.run([str(paths["adb"]), "devices"], capture_output=True, timeout=15)
    if devices.returncode or devices.stdout.strip() != b"List of devices attached":
        raise RuntimeError("ADB has another device; do not operate it")
    out.mkdir(parents=True)
    port = free_port()
    env = os.environ.copy()
    for name in list(env):
        if name.startswith(("REVIVER_", "LAZARUS_")) or name in {
                "JAVA_HOME", "ANDROID_HOME", "ANDROID_SDK_ROOT"}:
            env.pop(name)
    env.update(REVIVER_PORT=str(port), REVIVER_PORT_STRICT="1",
               LAZARUS_STORAGE_ROOT=str(out / "storage"), LAZARUS_MIGRATE_LEGACY="0",
               REVIVER_SDK=str(paths["sdk"]), REVIVER_LAB=str(out / "lab"),
               REVIVER_APKTOOL_JAR=str(paths["apktool"]), JAVA_HOME=str(paths["java"]),
               REVIVER_TEMP_ROOT=str(out / "temp"))
    receipt = {"exe_sha256": sha(paths["exe"]), "source_sha256": sha(paths["source"]),
               "portable_dist": str(paths["dist"]), "sdk": str(paths["sdk"]),
               "api": 36, "model": None, "real_model_calls": 0}
    process = None
    try:
        process = subprocess.Popen([str(paths["exe"])], cwd=paths["dist"], env=env,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL,
                                   creationflags=subprocess.CREATE_NO_WINDOW)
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
        imported = json.loads(request(base, "/api/import/36", token, paths["source"].read_bytes()))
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
        cleanup = {}
        try:
            if process is not None:
                if process.poll() is None:
                    stop = subprocess.run(["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                                          capture_output=True, timeout=20,
                                          creationflags=subprocess.CREATE_NO_WINDOW)
                    cleanup["taskkill_exit"] = stop.returncode
                process.wait(timeout=15)
                cleanup["exe_cleared"] = process.poll() is not None
        except (OSError, subprocess.SubprocessError) as exc:
            cleanup["exe_error"] = type(exc).__name__
        try:
            cleanup["owned_emulator_stop_requested"] = stop_owned_emulator(paths["adb"])
        except (OSError, subprocess.SubprocessError) as exc:
            cleanup["emulator_error"] = type(exc).__name__
        cleanup["adb_clear"] = False
        try:
            for _ in range(20):
                listed = subprocess.run([str(paths["adb"]), "devices"], capture_output=True, timeout=15)
                if listed.returncode == 0 and listed.stdout.strip() == b"List of devices attached":
                    cleanup["adb_clear"] = True
                    break
                time.sleep(.5)
        except (OSError, subprocess.SubprocessError) as exc:
            cleanup["adb_error"] = type(exc).__name__
        cleanup["ok"] = bool(cleanup.get("exe_cleared") and cleanup["adb_clear"])
        receipt["cleanup"] = cleanup
        (out / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")


if __name__ == "__main__":
    main()
