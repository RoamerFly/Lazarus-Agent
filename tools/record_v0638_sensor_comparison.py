"""Record a real API 36 emulator comparison of the frozen V1 and v0.6.38 APK.

Only the dedicated ReviverBench36 emulator may be reset or uninstalled from.
The video is device footage with labels, not a recording of model tool calls.
"""
from __future__ import annotations

import hashlib
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
from xml.etree import ElementTree as ET

from verify_exe_agent_stub import ADB, ROOT, stop_owned_emulator


SERIAL = "emulator-5578"
AVD = "ReviverBench36"
PACKAGE = "de.onyxbits.sensorreadout"
LAUNCHER = PACKAGE + ".OverviewActivity"
SENSOR = "Goldfish 3-axis Accelerometer"
BASE = (ROOT / "build/f01-v0638-sensor-real-flash-budget-continuation/storage/data/jobs/"
        "66667368a8b648c5bd4d07879f1db37b/versions/1.apk")
CANDIDATE = ROOT / "build/f01-v0638-sensor-real-flash-budget-continuation/candidate.apk"
EXPECTED = {BASE: "45e6c82a116db5ed84a7906e3ecd53a6c68ab0da30d2594459751e3c0d79197e",
            CANDIDATE: "618dcc152a88d7d9f4ce6133610cf9fdf1c966689e82ef1ec4cf557914f4eb9a"}
EXE = ROOT / "dist/Lazarus-Agent.exe"
EXE_SHA = "fbff97cf112622dd58fba81c675c123e52de75b58aea5749bfc1310e360eddbe"
LAB = ROOT / "build/f01-r9-sensor-workbench/storage/runtimes/android-lab"
OUT = ROOT / "build/f01-v0638-sensor-device-video-r3"
VIDEO = ROOT / "交付/2026-12-03-当前版候选/重邮GGBond-F01-v0638-同版设备对照.mp4"
WINDOWS_NO_CONSOLE = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def command(*args, timeout=45, check=True, env=None):
    result = subprocess.run([str(x) for x in args], capture_output=True, timeout=timeout,
                            env=env,
                            creationflags=WINDOWS_NO_CONSOLE)
    if check and result.returncode:
        raise RuntimeError(f"Command failed ({result.returncode}): {args[0]} {args[1:3]} "
                           + result.stderr.decode("utf-8", "replace")[-400:])
    return result.stdout.decode("utf-8", "replace")


def adb(*args, timeout=45):
    return command(ADB, "-s", SERIAL, *args, timeout=timeout)


def all_nodes():
    adb("shell", "uiautomator", "dump", "/sdcard/window.xml", timeout=40)
    tree = ET.fromstring(adb("exec-out", "cat", "/sdcard/window.xml", timeout=30))
    return [element.attrib for element in tree.iter("node")]


def nodes():
    return [node for node in all_nodes() if node.get("package") == PACKAGE]


def dismiss_legacy_warning():
    visible = all_nodes()
    warning = any(node.get("package") == "android" and
                  node.get("text", "").startswith("This app was built for an older version of Android.")
                  for node in visible)
    if not warning:
        return False
    buttons = [node for node in visible if node.get("package") == "android"
               and node.get("resource-id") == "android:id/button1"
               and node.get("text") == "OK"]
    if len(buttons) != 1:
        raise RuntimeError("Legacy warning lacks a unique OK button")
    bounds = re.fullmatch(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", buttons[0]["bounds"])
    if not bounds:
        raise RuntimeError("Legacy warning button bounds are invalid")
    x1, y1, x2, y2 = map(int, bounds.groups())
    adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))
    print("Dismissed Android legacy-version warning", flush=True)
    return True


def app_texts():
    return [n.get("text", "") for n in nodes() if n.get("text")]


def tap_sensor():
    matches = [n for n in nodes() if n.get("text") == SENSOR]
    if len(matches) != 1:
        raise RuntimeError(f"Expected one sensor row, saw {len(matches)}")
    bounds = re.fullmatch(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", matches[0]["bounds"])
    if not bounds:
        raise RuntimeError("Sensor row bounds are invalid")
    x1, y1, x2, y2 = map(int, bounds.groups())
    adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))


def wait_for_text(value, *, present=True, seconds=18):
    deadline = time.monotonic() + seconds
    last = []
    while time.monotonic() < deadline:
        try:
            if dismiss_legacy_warning():
                time.sleep(.5)
                continue
            last = app_texts()
        except (RuntimeError, ET.ParseError):
            time.sleep(.6)
            continue
        if (value in last) == present and last:
            return last
        time.sleep(.6)
    (OUT / "last-ui.xml").write_text(
        adb("exec-out", "cat", "/sdcard/window.xml"), encoding="utf-8")
    (OUT / "last-activity.txt").write_text(
        adb("shell", "dumpsys", "activity", "activities"), encoding="utf-8")
    (OUT / "last-logcat.txt").write_text(
        adb("logcat", "-d", "-t", "300"), encoding="utf-8")
    raise RuntimeError(f"Expected {value!r} present={present}; observed {last[:20]}; "
                       "saved UI, activity and logcat diagnostic")


def capture(label, apk, expect_restored):
    if adb("install", str(apk), timeout=75).strip().splitlines()[-1] != "Success":
        raise RuntimeError(f"Could not install {label}")
    print(f"Installed {label}; launching", flush=True)
    print(adb("shell", "am", "start", "-W", "-n", PACKAGE + "/" + LAUNCHER).strip(),
          flush=True)
    initial = wait_for_text(SENSOR)
    remote = f"/sdcard/{label}-v0638.mp4"
    recorder = subprocess.Popen([str(ADB), "-s", SERIAL, "shell", "screenrecord",
                                 "--bit-rate", "2500000", "--time-limit", "16", remote],
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                creationflags=WINDOWS_NO_CONSOLE)
    try:
        time.sleep(1.7)
        tap_sensor()
        detail = wait_for_text("RESTART")
        time.sleep(1.2)
        adb("shell", "am", "force-stop", PACKAGE)
        adb("shell", "am", "start", "-W", "-n", PACKAGE + "/" + LAUNCHER)
        after = wait_for_text("RESTART" if expect_restored else SENSOR)
        if ("RESTART" in after) != expect_restored:
            raise RuntimeError(f"Unexpected {label} cold-start state")
        recorder.wait(timeout=35)
        if recorder.returncode:
            raise RuntimeError("screenrecord failed: " +
                               (recorder.stderr.read().decode("utf-8", "replace")[-400:]))
        local = OUT / f"{label}.mp4"
        adb("pull", remote, str(local), timeout=90)
        # screencap is binary; use a separate raw subprocess for the evidence image.
        shot = subprocess.run([str(ADB), "-s", SERIAL, "exec-out", "screencap", "-p"],
                              capture_output=True, timeout=30,
                              creationflags=WINDOWS_NO_CONSOLE)
        if shot.returncode or not shot.stdout.startswith(b"\x89PNG"):
            raise RuntimeError("Final screenshot was invalid")
        image = OUT / f"{label}-cold-start.png"
        image.write_bytes(shot.stdout)
        return {"apk_sha256": sha(apk), "raw_video_sha256": sha(local),
                "final_screen_sha256": sha(image), "initial_texts": initial[:18],
                "detail_texts": detail[:18], "cold_start_texts": after[:18],
                "restored_detail": "RESTART" in after}
    finally:
        if recorder.poll() is None:
            recorder.wait(timeout=35)


def compose():
    subtitle = OUT / "labels.ass"
    subtitle.write_text("""[Script Info]
ScriptType: v4.00+
PlayResX: 1600
PlayResY: 900

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Title,Microsoft YaHei,31,&H00FFFFFF,&H00FFFFFF,&H00192B2F,&H60000000,-1,0,0,0,100,100,0,0,1,2,0,8,25,25,11,1
Style: Stage,Microsoft YaHei,25,&H00FFFFFF,&H00FFFFFF,&H00192B2F,&H60000000,0,0,0,0,100,100,0,0,1,2,0,2,40,40,19,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:16.00,Title,,0,0,0,,Android 16 / API 36 x86_64 · 同一操作对照
Dialogue: 0,0:00:00.00,0:00:10.00,Stage,,0,0,0,,左：原兼容 V1     右：v0.6.38 续修候选
Dialogue: 0,0:00:10.00,0:00:16.00,Stage,,0,0,0,,强制结束并冷启动：左侧回列表，右侧仍在详情
""", encoding="utf-8")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg unavailable")
    VIDEO.parent.mkdir(parents=True, exist_ok=True)
    filters = ("[0:v]scale=450:800,setsar=1[left];"
               "[1:v]scale=450:800,setsar=1[right];"
               "color=c=0x102831:s=1600x900:r=25:d=16[bg];"
               "[bg][left]overlay=250:60:shortest=1[one];"
               "[one][right]overlay=900:60:shortest=1[two];"
               f"[two]ass={OUT.relative_to(ROOT).as_posix()}/labels.ass[v]")
    command(ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-i", OUT / "baseline.mp4", "-i", OUT / "candidate.mp4",
            "-f", "lavfi", "-t", "16", "-i", "anullsrc=r=48000:cl=stereo",
            "-filter_complex", filters, "-map", "[v]", "-map", "2:a",
            "-c:v", "libx264", "-crf", "22", "-preset", "fast",
            "-pix_fmt", "yuv420p", "-r", "25", "-c:a", "aac", "-b:a", "96k",
            "-movflags", "+faststart", "-shortest", VIDEO, timeout=180)
    probe = json.loads(command(shutil.which("ffprobe"), "-v", "error", "-show_streams",
                               "-show_format", "-of", "json", VIDEO, timeout=30))
    video = next(row for row in probe["streams"] if row["codec_type"] == "video")
    if (video["codec_name"] != "h264" or video["width"] != 1600 or
            video["height"] != 900 or float(probe["format"]["duration"]) > 120 or
            VIDEO.stat().st_size > 200 * 1024 * 1024):
        raise RuntimeError("Video does not meet the published optional-video guidance")
    return {"path": str(VIDEO), "sha256": sha(VIDEO), "bytes": VIDEO.stat().st_size,
            "duration_seconds": float(probe["format"]["duration"]),
            "codec": video["codec_name"], "width": video["width"], "height": video["height"]}


def main():
    global OUT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse-dedicated-emulator", action="store_true")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    OUT = args.out.resolve()
    if not OUT.is_relative_to((ROOT / "build").resolve()):
        raise ValueError("Raw recording data must stay in the ignored build directory")
    if OUT.exists() or VIDEO.exists() or sha(EXE) != EXE_SHA:
        raise RuntimeError("Frozen EXE or fresh output requirement failed")
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT).strip():
        raise RuntimeError("Commit the recording protocol before capture")
    for apk, expected in EXPECTED.items():
        if not apk.is_file() or sha(apk) != expected:
            raise RuntimeError("Frozen APK changed: " + str(apk))
    devices = command(ADB, "devices").replace("\r\n", "\n").strip()
    expected_devices = ("List of devices attached\nemulator-5578\tdevice"
                        if args.reuse_dedicated_emulator else "List of devices attached")
    if devices != expected_devices:
        raise RuntimeError(f"Unexpected ADB device inventory: {devices!r}")
    OUT.mkdir(parents=True)
    env = os.environ.copy()
    safe_temp = Path("E:/Lazarus-Agent-build-tmp")
    safe_temp.mkdir(exist_ok=True)
    env.update(TEMP=str(safe_temp), TMP=str(safe_temp), REVIVER_TOOL_TEMP=str(safe_temp))
    started = args.reuse_dedicated_emulator
    receipt = {"schema": 1, "role": "actual-emulator-footage; no-model-call-or-workbench-recording",
               "exe_sha256": EXE_SHA, "serial": SERIAL, "avd": AVD, "target_api": 36,
               "baseline_sha256": EXPECTED[BASE], "candidate_sha256": EXPECTED[CANDIDATE]}
    try:
        if not args.reuse_dedicated_emulator:
            # A background emulator can inherit a captured pipe from PowerShell.
            # Do not wait for that pipe's EOF after the starter process exits.
            subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                            "-File", str(ROOT / "tools/start_lab.ps1"), "-Api", "36",
                            "-Name", AVD, "-Port", "5578",
                            "-Sdk", str(ROOT / "dist/env/android-sdk"),
                            "-Lab", str(LAB), "-ResetBench"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=75, env=env, check=True,
                           creationflags=WINDOWS_NO_CONSOLE)
            started = True
        print("Dedicated emulator started or safely reused", flush=True)
        deadline = time.monotonic() + 240
        while time.monotonic() < deadline:
            try:
                if adb("shell", "getprop", "sys.boot_completed", timeout=12).strip() == "1":
                    break
            except RuntimeError as exc:
                if "device 'emulator-5578' not found" not in str(exc) and "device offline" not in str(exc):
                    raise
            time.sleep(2)
        else:
            raise RuntimeError("Dedicated emulator did not boot")
        avd_name = adb("emu", "avd", "name").splitlines()[0].strip()
        api = adb("shell", "getprop", "ro.build.version.sdk").strip()
        abi = adb("shell", "getprop", "ro.product.cpu.abi").strip()
        if avd_name != AVD or api != "36" or abi != "x86_64":
            raise RuntimeError(f"Unexpected emulator identity: {avd_name}, {api}, {abi}")
        print(f"Emulator identity confirmed: {avd_name}, API {api}, {abi}", flush=True)
        receipt.update(api=int(api), abi=abi)
        adb("shell", "input", "keyevent", "82")
        receipt["baseline"] = capture("baseline", BASE, False)
        print("Baseline capture passed", flush=True)
        if adb("uninstall", PACKAGE).strip().splitlines()[-1] != "Success":
            raise RuntimeError("Could not clear baseline from dedicated emulator")
        receipt["candidate"] = capture("candidate", CANDIDATE, True)
        print("Candidate capture passed", flush=True)
        receipt["video"] = compose()
        print(json.dumps({"video": receipt["video"],
                          "baseline_restored": receipt["baseline"]["restored_detail"],
                          "candidate_restored": receipt["candidate"]["restored_detail"]},
                         ensure_ascii=False), flush=True)
    finally:
        (OUT / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
        if started:
            stop_owned_emulator()


if __name__ == "__main__":
    main()
