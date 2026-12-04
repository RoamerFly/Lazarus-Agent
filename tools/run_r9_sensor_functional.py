"""Fresh emulator install and first sensor-page probe of the exported APK."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["REVIVER_SDK"] = os.environ.get("REVIVER_SDK", str(ROOT / "dist/env/android-sdk"))
os.environ["LAZARUS_STORAGE_ROOT"] = os.environ.get(
    "F01_R9_FUNCTIONAL_STORAGE", str(ROOT / "build/f01-r9-functional-storage"))
os.environ["REVIVER_LAB"] = os.environ.get(
    "F01_R9_FUNCTIONAL_LAB", str(ROOT / "build/f01-r9-sensor-workbench/storage/runtimes/android-lab"))

from bench_device import ADB, TOOLS, Device, invoke, old_target_warning, output, shell
from diagnose import inspect_package

OUT = Path(os.environ.get("F01_R9_FUNCTIONAL_OUT", ROOT / "build/f01-r9-sensor-functional"))
OUT.mkdir(parents=True, exist_ok=True)
APK = Path(os.environ.get("F01_R9_FUNCTIONAL_APK", ROOT / "build/f01-r9-sensor-workbench/exported.apk"))


def adb(serial, *args, timeout=30):
    return invoke([ADB, "-s", serial, *args], timeout)


def capture(serial, name):
    result = adb(serial, "exec-out", "screencap", "-p", timeout=30)
    if result.returncode or not result.stdout.startswith(b"\x89PNG\r\n\x1a\n"):
        raise RuntimeError("Emulator screenshot failed")
    (OUT / name).write_bytes(result.stdout)


def main():
    facts = inspect_package(APK, TOOLS)
    assert facts["package"] == "de.onyxbits.sensorreadout"
    device = Device(allow_existing=False)
    receipt = {"apk_sha256": hashlib.sha256(APK.read_bytes()).hexdigest(),
               "package": facts["package"], "api": 36, "avd": "ReviverBench36"}
    try:
        serial = device.ensure("r9-sensor-functional", 36, print)
        receipt["serial"] = serial
        assert shell(serial, "getprop", "ro.build.version.sdk") == "36"
        assert "x86_64" in shell(serial, "getprop", "ro.product.cpu.abilist").split(",")
        before = shell(serial, "pm", "list", "packages", facts["package"])
        assert f"package:{facts['package']}" not in before
        adb(serial, "logcat", "-c")
        test = device.install_run(APK, facts)
        receipt["install_run"] = test
        assert test["install"]["exit"] == 0 and test["launch"]["exit"] == 0
        assert test["launch"]["focused_package"] == facts["package"]
        paths = shell(serial, "pm", "path", facts["package"]).splitlines()
        if len(paths) != 1 or not re.fullmatch(r"package:/data/app/[\w./=+~-]+/base\.apk", paths[0]):
            raise RuntimeError("Installed APK path was not uniquely identified")
        receipt["installed_sha256"] = shell(serial, "sha256sum", "'" + paths[0][8:] + "'", timeout=120).split()[0]
        if receipt["installed_sha256"] != receipt["apk_sha256"]:
            raise RuntimeError("Installed bytes differ from exported APK")
        capture(serial, "01-sensor-list.png")
        tap = adb(serial, "shell", "input", "tap", "200", "130")
        assert tap.returncode == 0
        time.sleep(1)
        windows = output(adb(serial, "shell", "dumpsys", "window", "displays"))
        if old_target_warning(windows):
            assert adb(serial, "shell", "input", "keyevent", "4").returncode == 0
            receipt["second_system_warning_dismissed"] = True
            time.sleep(1)
            windows = output(adb(serial, "shell", "dumpsys", "window", "displays"))
        receipt["focus"] = next((line.strip() for line in windows.splitlines()
                                 if "mCurrentFocus=" in line), "")
        receipt["pid"] = shell(serial, "pidof", facts["package"])
        capture(serial, "02-accelerometer.png")
        logs = output(adb(serial, "logcat", "-d", "-v", "threadtime", "--pid", receipt["pid"], "-t", "1600"))
        receipt["scoped_crash"] = bool(re.search(r"FATAL EXCEPTION|Fatal signal", logs))
        assert "ReadoutActivity" in receipt["focus"] and receipt["pid"] and not receipt["scoped_crash"]
        print(json.dumps({"apk_sha256": receipt["apk_sha256"], "focus": receipt["focus"],
                          "pid": receipt["pid"], "scoped_crash": receipt["scoped_crash"]},
                         ensure_ascii=False), flush=True)
    finally:
        device.stop()
        receipt["device_stopped"] = True
        (OUT / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2),
                                         encoding="utf-8")


if __name__ == "__main__":
    main()
