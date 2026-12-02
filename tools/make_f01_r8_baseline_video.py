"""Make a truthful, same-version baseline walkthrough from captured UI frames."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DELIVERY = ROOT / "交付/2026-12-03-Sensor-Readout-模拟器验证"
FRAMES = [
    ROOT / "build/f01-r8-ui-flow/01-import.png",
    ROOT / "build/f01-r8-ui-flow/02-original-failed.png",
    ROOT / "build/f01-r8-ui-flow/04-delivery.png",
    DELIVERY / "05-模拟器传感器列表.png",
    DELIVERY / "03-传感器功能页.png",
]
OUT = DELIVERY / "Sensor-Readout-Android16-基础流程演示.mp4"
ASS = ROOT / "build/f01-r8-baseline-demo.ass"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg or OUT.exists():
        raise RuntimeError("FFmpeg missing or output already exists")
    for frame in FRAMES:
        if not frame.is_file():
            raise FileNotFoundError(frame)
    ASS.write_text("""[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,Microsoft YaHei,42,&H00FFFFFF,&H00FFFFFF,&HBB082525,&H55000000,-1,0,0,0,100,100,0,0,1,2,0,2,80,80,24,1
Style: Scope,Microsoft YaHei,26,&H00FFFFFF,&H00FFFFFF,&HBB082525,&H55000000,0,0,0,0,100,100,0,0,1,2,0,9,40,52,24,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:01:00.00,Scope,,0,0,0,,API 36 · x86_64 模拟器 · 离线基础修复
Dialogue: 0,0:00:00.00,0:00:12.00,Caption,,0,0,0,,导入 Sensor Readout 2.4，选择 Android 16
Dialogue: 0,0:00:12.00,0:00:24.00,Caption,,0,0,0,,原包因目标 SDK 过低，被系统拒绝安装
Dialogue: 0,0:00:24.00,0:00:36.00,Caption,,0,0,0,,工作台生成候选；安装、启动通过并导出 APK
Dialogue: 0,0:00:36.00,0:00:48.00,Caption,,0,0,0,,同一导出 APK 重新安装，打开传感器列表
Dialogue: 0,0:00:48.00,0:01:00.00,Caption,,0,0,0,,进入加速度详情页；真机读数仍待复核
""", encoding="utf-8")
    command = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]
    for frame in FRAMES:
        command.extend(["-loop", "1", "-framerate", "25", "-t", "12", "-i", str(frame)])
    command.extend(["-f", "lavfi", "-t", "60", "-i", "anullsrc=r=48000:cl=stereo"])
    filters = []
    for index in range(len(FRAMES)):
        filters.extend([
            f"[{index}:v]split=2[bg{index}][fg{index}]",
            f"[bg{index}]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,boxblur=20:1[blur{index}]",
            f"[fg{index}]scale=1700:900:force_original_aspect_ratio=decrease[front{index}]",
            f"[blur{index}][front{index}]overlay=(W-w)/2:(H-h)/2,format=yuv420p[v{index}]",
        ])
    joined = "".join(f"[v{i}]" for i in range(len(FRAMES)))
    filters.append(f"{joined}concat=n={len(FRAMES)}:v=1:a=0,"
                   "drawbox=x=0:y=0:w=iw:h=80:color=0x0a2028@0.95:t=fill,"
                   "drawbox=x=0:y=980:w=iw:h=100:color=0x0a2028@0.95:t=fill,"
                   "ass=build/f01-r8-baseline-demo.ass[outv]")
    command.extend(["-filter_complex", ";".join(filters), "-map", "[outv]", "-map", "5:a",
                    "-c:v", "libx264", "-crf", "23", "-preset", "fast", "-pix_fmt", "yuv420p",
                    "-r", "25", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
                    "-shortest", str(OUT)])
    subprocess.run(command, cwd=ROOT, check=True)
    receipt = {"role": "same-version-baseline-slideshow; no live screen recording or model run",
               "exe_sha256": digest(ROOT / "dist/Lazarus-Agent.exe"),
               "apk_sha256": digest(DELIVERY / "Sensor-Readout-2.4-Android16-工作台修复.apk"),
               "frames": {str(path.relative_to(ROOT)): digest(path) for path in FRAMES},
               "video_sha256": digest(OUT), "video_bytes": OUT.stat().st_size}
    OUT.with_suffix(".json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"video_sha256": receipt["video_sha256"], "video_bytes": receipt["video_bytes"]}))


if __name__ == "__main__":
    main()
