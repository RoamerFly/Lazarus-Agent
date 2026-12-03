"""Make a labeled short demo from the frozen v0.6.46 EXE-served UI recording."""
from __future__ import annotations

from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "build/f01-v0646-sensor-ui-video/same-exe-workbench.webm"
UI_RECEIPT = ROOT / "build/f01-v0646-sensor-ui-video/receipt.json"
DEVICE_RECEIPT = ROOT / "build/f01-v0646-sensor-ui-functional/receipt.json"
DEVICE_SCREEN = ROOT / "build/f01-v0646-sensor-ui-functional/02-accelerometer.png"
OUT = ROOT / "交付/2026-12-03-当前版候选/重邮GGBond-F01-v0646-工作台离线兼容演示.mp4"
RAW_SHA = "03e3094bd613cf4f14aa1ebc6a8a3018fc5761a67b49f931b7f5fa935710d6cc"
EXE_SHA = "b127df67aa7307352bc63d5d30a7667191572f804d55e1412c0dd8d5982c59e9"
APK_SHA = "faf9b26e709f2edda49a8e4dcafc27371e5537b5d5977c2d7f7781d425ea68e6"
RANGES = [(0.0, 4.8), (59.0, 61.5), (71.3, 74.8)]


def sha(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def facts() -> dict:
    if sha(RAW) != RAW_SHA:
        raise ValueError("Frozen source video changed")
    ui = json.loads(UI_RECEIPT.read_text(encoding="utf-8"))
    device = json.loads(DEVICE_RECEIPT.read_text(encoding="utf-8"))
    if (ui["video_sha256"] != RAW_SHA or ui["exe_sha256"] != EXE_SHA
            or ui["export_sha256"] != APK_SHA or ui["model"] is not None
            or ui["page_errors"] or ui["candidate_install_exit"] != 0
            or ui["candidate_launch_exit"] != 0
            or "INSTALL_FAILED_DEPRECATED_SDK_VERSION" not in ui["original_install"]
            or device["apk_sha256"] != APK_SHA or device["installed_sha256"] != APK_SHA
            or device["scoped_crash"] or not device["device_stopped"]
            or "ReadoutActivity" not in device["focus"]
            or not DEVICE_SCREEN.is_file()):
        raise ValueError("Recording, APK and independent device evidence disagree")
    return {"ui": ui, "device": device}


def cards(folder: Path) -> tuple[Path, Path]:
    width, height = 1600, 1000
    font = "C:/Windows/Fonts/simhei.ttf"
    title = ImageFont.truetype(font, 70)
    lead = ImageFont.truetype(font, 40)
    body = ImageFont.truetype(font, 31)
    small = ImageFont.truetype(font, 25)
    ink, mint, muted = "#e7f8f5", "#78d9c6", "#a8c4c4"

    def base():
        canvas = Image.new("RGB", (width, height), "#102d35")
        draw = ImageDraw.Draw(canvas)
        draw.rounded_rectangle((70, 70, 1530, 930), radius=44, fill="#183a42", outline="#426e70", width=2)
        draw.rounded_rectangle((112, 115, 310, 125), radius=5, fill=mint)
        return canvas, draw

    intro, draw = base()
    draw.text((112, 185), "遗留软件复活智能体", font=title, fill=ink)
    draw.text((112, 300), "Android 16 旧软件离线兼容演示", font=lead, fill=mint)
    draw.text((112, 415), "1  导入 Sensor Readout 2.4", font=body, fill=ink)
    draw.text((112, 485), "2  原包拒装，工作台生成修复包", font=body, fill=ink)
    draw.text((112, 555), "3  下载 APK，独立重装复测", font=body, fill=ink)
    draw.text((112, 805), "v0.6.46 EXE 页面 · 无头 Edge 录制 · 本段无模型调用", font=small, fill=muted)
    intro_path = folder / "intro.png"
    intro.save(intro_path)

    end, draw = base()
    shot = Image.open(DEVICE_SCREEN).convert("RGB")
    shot.thumbnail((525, 800))
    end.paste(shot, (950, 150))
    draw.text((112, 170), "独立设备复测", font=title, fill=ink)
    draw.text((112, 290), "Android 16 / x86_64", font=lead, fill=mint)
    draw.text((112, 400), "安装与启动通过", font=body, fill=ink)
    draw.text((112, 468), "加速度详情页可打开", font=body, fill=ink)
    draw.text((112, 536), "导出 APK 与设备安装字节一致", font=body, fill=ink)
    draw.text((112, 805), "模拟器截图 · 真机传感器读数仍待验证", font=small, fill=muted)
    end_path = folder / "independent.png"
    end.save(end_path)
    return intro_path, end_path


def build(output: Path, ffmpeg: Path, ffprobe: Path) -> dict:
    facts()
    duration = float(subprocess.check_output([str(ffprobe), "-v", "error", "-show_entries",
                                               "format=duration", "-of", "default=nw=1:nk=1", str(RAW)],
                                              text=True).strip())
    if duration < RANGES[-1][1]:
        raise ValueError("Source recording is shorter than frozen edit")
    if output.exists():
        raise FileExistsError(output)
    work = ROOT / "build/f01-v0646-sensor-ui-video/demo-cards"
    work.mkdir(parents=True, exist_ok=True)
    intro, ending = cards(work)
    # Static cards and the three contiguous source-video excerpts are separately
    # labeled; no synthetic frames are represented as a device recording.
    filters = [
        "[0:v]trim=duration=3,setpts=PTS-STARTPTS,fps=30,format=yuv420p[v0]",
        "[1:v]trim=start=0:end=4.8,setpts=PTS-STARTPTS,fps=30,format=yuv420p[v1]",
        "[1:v]trim=start=59:end=61.5,setpts=PTS-STARTPTS,fps=30,format=yuv420p[v2]",
        "[1:v]trim=start=71.3:end=74.8,setpts=PTS-STARTPTS,fps=30,format=yuv420p[v3]",
        "[2:v]trim=duration=4,setpts=PTS-STARTPTS,fps=30,format=yuv420p[v4]",
        "[v0][v1][v2][v3][v4]concat=n=5:v=1:a=0[v]",
    ]
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [str(ffmpeg), "-hide_banner", "-loglevel", "error", "-y",
               "-loop", "1", "-t", "3", "-i", str(intro), "-i", str(RAW),
               "-loop", "1", "-t", "4", "-i", str(ending),
               "-filter_complex", ";".join(filters), "-map", "[v]",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
               "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output)]
    subprocess.run(command, check=True, timeout=120)
    probe = json.loads(subprocess.check_output([
        str(ffprobe), "-v", "error", "-show_entries",
        "format=duration,size:stream=codec_name,width,height", "-of", "json", str(output)], text=True))
    stream = probe["streams"][0]
    length = float(probe["format"]["duration"])
    if (stream["codec_name"] != "h264" or stream["width"] != 1600 or stream["height"] != 1000
            or not 15 < length < 20 or output.stat().st_size > 200_000_000):
        raise ValueError("Demo video technical requirements failed")
    result = {
        "schema": 1, "role": "edited-evidence-video-not-raw-device-recording",
        "source": "v0.6.46 EXE-served page operated in headless Edge",
        "model_calls": 0, "api": 36, "abi": "x86_64", "exe_sha256": EXE_SHA,
        "apk_sha256": APK_SHA, "raw_video_sha256": RAW_SHA,
        "ui_receipt_sha256": sha(UI_RECEIPT),
        "independent_receipt_sha256": sha(DEVICE_RECEIPT),
        "independent_screenshot_sha256": sha(DEVICE_SCREEN),
        "source_ranges_seconds": RANGES, "intro_card_seconds": 3,
        "independent_screenshot_card_seconds": 4,
        "video_sha256": sha(output), "video_bytes": output.stat().st_size,
        "duration_seconds": length, "width": 1600, "height": 1000, "codec": "h264",
        "native_webview_mouse_test": False, "arm64_phone_verified": False,
    }
    output.with_suffix(".json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--ffmpeg", type=Path, default=Path("E:/A-Environment/FFmpeg/bin/ffmpeg.exe"))
    parser.add_argument("--ffprobe", type=Path, default=Path("E:/A-Environment/FFmpeg/bin/ffprobe.exe"))
    args = parser.parse_args()
    print(json.dumps(build(args.output, args.ffmpeg, args.ffprobe), ensure_ascii=False, indent=2))
