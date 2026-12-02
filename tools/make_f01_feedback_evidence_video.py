"""Assemble a clearly labeled F01 evidence cut from verified screen captures.

This is an edited presentation of an existing EXE screen recording, two
independent emulator replay screenshots, and a recorded real-model tool trace.
It does not replay the model or claim that the screenshots were captured during
the model call.
"""

from argparse import ArgumentParser
import hashlib
from pathlib import Path
import shutil
import subprocess

from PIL import Image, ImageDraw, ImageFilter, ImageFont


WIDTH, HEIGHT, FPS = 1600, 1000, 25
EXPECTED = {
    "clip": "15ea4368940974a3eb021dbe572673bd5b86aae80f186d9d5b847e10be2b2359",
    "failed": "a7853fa2b68d892d34c37a451ebfd503b215b142dbbfd7c8cf36ee07a072f26f",
    "repaired": "7f1e774a78ffd3dfde8620c8028f49b4753d1d25cc291cb3f57418b6e1ef391c",
}
FONT_DIR = Path(r"C:\Windows\Fonts")
COLOR = {
    "navy": (13, 40, 49),
    "navy2": (24, 65, 73),
    "mint": (109, 221, 204),
    "cream": (244, 250, 249),
    "muted": (184, 211, 213),
    "red": (255, 125, 116),
}


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as src:
        for chunk in iter(lambda: src.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def font(size, *, bold=False):
    return ImageFont.truetype(str(FONT_DIR / ("msyhbd.ttc" if bold else "msyh.ttc")), size)


def canvas():
    im = Image.new("RGB", (WIDTH, HEIGHT), COLOR["navy"])
    glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    g = ImageDraw.Draw(glow)
    g.ellipse((1050, -280, 1820, 490), fill=(*COLOR["mint"], 40))
    g.ellipse((-400, 650, 430, 1500), fill=(106, 178, 205, 35))
    glow = glow.filter(ImageFilter.GaussianBlur(75))
    return Image.alpha_composite(im.convert("RGBA"), glow)


def text(draw, xy, content, size=32, *, fill=None, bold=False):
    draw.text(xy, content, font=font(size, bold=bold), fill=fill or COLOR["cream"])


def badge(draw, xy, content, fill):
    x, y = xy
    f = font(26, bold=True)
    w = int(draw.textlength(content, font=f)) + 44
    draw.rounded_rectangle((x, y, x + w, y + 53), radius=26, fill=fill)
    draw.text((x + 22, y + 7), content, font=f, fill=COLOR["navy"])


def base_card(kicker, title, subtitle, *, badge_text=None, badge_fill=None):
    im = canvas()
    d = ImageDraw.Draw(im)
    text(d, (100, 75), kicker, 27, fill=COLOR["mint"], bold=True)
    text(d, (100, 135), title, 68, bold=True)
    text(d, (105, 240), subtitle, 31, fill=COLOR["muted"])
    if badge_text:
        badge(d, (100, 326), badge_text, badge_fill or COLOR["mint"])
    return im


def add_footer(im, label):
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((98, 896, 1502, 912), radius=8, fill=COLOR["navy2"])
    text(d, (100, 930), label, 21, fill=COLOR["muted"])


def make_intro(path):
    im = base_card("LAZARUS AGENT  /  F01", "遗留软件复活智能体",
                   "Android 16 兼容与截图反馈续修")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((100, 390, 1500, 755), radius=34, fill=(29, 72, 80, 245))
    text(d, (145, 440), "一段同版工作台操作录像", 38, bold=True)
    text(d, (145, 526), "两张已发布候选的模拟器复跑截图", 38, bold=True)
    text(d, (145, 612), "一份真实 Flash 工具轨迹与独立验收回执", 38, bold=True)
    add_footer(im, "证据剪辑 · v0.6.31 · 画面和模型轨迹来自不同的已注明复核环节")
    im.convert("RGB").save(path)


def make_offline_title(path):
    im = base_card("场景 01  /  离线兼容", "旧 APK 在新系统被拒",
                   "Sensor Readout 2.4  ·  当前版 EXE 服务页面录像", badge_text="原包安装受限 → 候选安装启动")
    d = ImageDraw.Draw(im)
    text(d, (105, 468), "原包 targetSdk 17 触发 Android 16 安装门槛。", 38)
    text(d, (105, 545), "工作台生成签名候选并在已准备的模拟器复测。", 38)
    add_footer(im, "本段为离线规则流程，不是模型自主修复录像")
    im.convert("RGB").save(path)


def make_feedback_title(path):
    im = base_card("场景 02  /  同任务反馈", "第一次能打开，功能仍不对",
                   "团队自有茶水计时器  ·  Android 16 / API 36 x86_64", badge_text="第一次验收：incomplete", badge_fill=COLOR["red"])
    d = ImageDraw.Draw(im)
    text(d, (105, 475), "首轮本地协议桩只修改按钮文字。", 38)
    text(d, (105, 555), "真实 Flash 在第二轮接收问题截图后继续修复。", 38)
    add_footer(im, "首轮由本地协议桩产生；第二轮由真实 DeepSeek Flash 执行")
    im.convert("RGB").save(path)


def phone_card(path, screenshot, *, stage, title, lines, footer, status_color):
    im = canvas()
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((75, 47, 695, 956), radius=38, fill=(233, 243, 243, 255))
    src = Image.open(screenshot).convert("RGB")
    src.thumbnail((506, 900), Image.Resampling.LANCZOS)
    x = 132 + (506 - src.width) // 2
    im.alpha_composite(src.convert("RGBA"), (x, 52))
    d = ImageDraw.Draw(im)
    text(d, (760, 108), stage, 29, fill=status_color, bold=True)
    text(d, (760, 174), title, 51, bold=True)
    d.rounded_rectangle((755, 285, 1510, 770), radius=32, fill=(28, 69, 76, 255))
    for i, line in enumerate(lines):
        text(d, (800, 345 + 112 * i), line, 34, fill=COLOR["cream"])
    text(d, (762, 855), footer, 23, fill=COLOR["muted"])
    im.convert("RGB").save(path)


def make_trace(path):
    im = base_card("真实模型工具轨迹  /  第二轮", "模型根据截图继续修改",
                   "9 次响应  ·  41,196 tokens  ·  12 次工具调用")
    d = ImageDraw.Draw(im)
    steps = [
        ("01", "查看截图反馈", "沿用同任务首轮候选"),
        ("02", "搜索并读取", "资源与点击方法"),
        ("03", "精确替换", "active_message 动态计次文字"),
        ("04", "回编与设备测试", "安装、点击两次、提交候选"),
    ]
    for idx, (number, title, detail) in enumerate(steps):
        x = 100 + (idx % 2) * 730
        y = 385 + (idx // 2) * 225
        d.rounded_rectangle((x, y, x + 680, y + 178), radius=28, fill=(29, 72, 80, 255))
        text(d, (x + 32, y + 25), number, 31, fill=COLOR["mint"], bold=True)
        text(d, (x + 105, y + 23), title, 38, bold=True)
        text(d, (x + 105, y + 98), detail, 27, fill=COLOR["muted"])
    add_footer(im, "步骤来自公开工具轨迹；本视频没有重新调用模型")
    im.convert("RGB").save(path)


def make_outro(path):
    im = base_card("复核结论  /  v0.6.31", "反馈后的候选通过行为验收",
                   "原包、首轮失败候选和修复候选均留有 SHA-256 与设备记录")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((100, 390, 1500, 740), radius=34, fill=(29, 72, 80, 255))
    text(d, (145, 445), "已测：自有纯 Java APK · Android 16 x86_64 模拟器", 39, bold=True)
    text(d, (145, 535), "待测：ARM64 真机、更多旧应用及全新 Windows 主机", 38)
    text(d, (145, 625), "完整回执与原始哈希见技术复核包", 36, fill=COLOR["mint"])
    add_footer(im, "github.com/RoamerFly/Lazarus-Agent  ·  证据剪辑，不代替原始验收回执")
    im.convert("RGB").save(path)


def run(*args):
    proc = subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                          text=True, timeout=180)
    if proc.returncode:
        raise RuntimeError(f"ffmpeg exited {proc.returncode}: {proc.stderr[-1600:]}")


def encode_still(ffmpeg, image, seconds, output):
    run(ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-loop", "1",
        "-framerate", str(FPS), "-i", str(image), "-t", str(seconds),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
        "-pix_fmt", "yuv420p", "-r", str(FPS), str(output))


def build(clip, failed, repaired, output, work_dir):
    for name, path in (("clip", clip), ("failed", failed), ("repaired", repaired)):
        if not path.is_file() or sha256(path) != EXPECTED[name]:
            raise ValueError(f"{name} is missing or has a different SHA-256")
    if output.exists():
        raise FileExistsError(output)
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise RuntimeError("ffmpeg and ffprobe are required")
    work_dir.mkdir(parents=True, exist_ok=True)
    cards = [
        ("intro", 5, make_intro),
        ("offline", 4, make_offline_title),
        ("feedback", 5, make_feedback_title),
        ("failed", 9, None),
        ("trace", 12, make_trace),
        ("repaired", 9, None),
        ("outro", 6, make_outro),
    ]
    for name, _, maker in cards:
        image = work_dir / f"{name}.png"
        if maker:
            maker(image)
        elif name == "failed":
            phone_card(image, failed, stage="第一次候选  /  本地协议桩", title="功能验收失败",
                       lines=["安装、启动成功", "点击后仍显示", "Brew 1 started"],
                       footer="截图来自公开候选的独立模拟器复跑", status_color=COLOR["red"])
        else:
            phone_card(image, repaired, stage="第二次候选  /  真实 Flash", title="反馈修复通过",
                       lines=["模型修改动态提示", "两次点击依次显示", "第1次、第2次计时已启动"],
                       footer="截图来自公开候选的独立模拟器复跑", status_color=COLOR["mint"])
    order = []
    for name, seconds, _ in cards:
        image = work_dir / f"{name}.png"
        segment = work_dir / f"{name}.mp4"
        encode_still(ffmpeg, image, seconds, segment)
        order.append(segment)
        if name == "offline":
            order.append(clip)
    concat = work_dir / "segments.txt"
    concat.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in order), encoding="utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    run(ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
        "-i", str(concat), "-c:v", "libx264", "-preset", "medium", "-crf", "21",
        "-pix_fmt", "yuv420p", "-r", str(FPS), "-movflags", "+faststart", str(output))
    import json
    meta = json.loads(subprocess.check_output(
        [ffprobe, "-v", "error", "-show_entries", "format=duration,size:stream=codec_name,width,height",
         "-of", "json", str(output)], text=True, timeout=30))
    duration = float(meta["format"]["duration"])
    if not 45 < duration < 120 or output.stat().st_size >= 200_000_000:
        raise ValueError("output duration or size is outside the F01 video target")
    return {"output": str(output), "sha256": sha256(output), "duration_seconds": duration,
            "bytes": output.stat().st_size, "stream": meta["streams"][0]}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--clip", type=Path, required=True)
    parser.add_argument("--failed", type=Path, required=True)
    parser.add_argument("--repaired", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    args = parser.parse_args()
    import json
    print(json.dumps(build(args.clip, args.failed, args.repaired, args.output, args.work_dir), ensure_ascii=False))
