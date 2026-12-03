"""Package the short current-version demonstration as optional F01 video material."""
from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import zipfile
from pathlib import PurePosixPath


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_VIDEO = ROOT / "交付/2026-12-03-当前版候选/重邮GGBond-F01-v0638-同版设备对照.mp4"
MAX_BYTES = 200_000_000


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def default_output(video):
    return ROOT / "交付/2026-12-03-当前版候选" / (
        f"重邮GGBond-F01-其他材料视频候选-v0.6.38-{digest(video)[:12]}.zip")


def inspect_video(video):
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("需要 ffprobe 核对 H.264、分辨率和时长")
    proc = subprocess.run([ffprobe, "-v", "error", "-show_entries",
                           "format=duration,size:stream=codec_name,codec_type,width,height",
                           "-of", "json", str(video)], capture_output=True, text=True,
                          timeout=30, check=True)
    data = json.loads(proc.stdout)
    streams = [row for row in data["streams"] if row.get("codec_type") == "video"]
    if len(streams) != 1:
        raise ValueError("演示视频应恰好包含一路视频流")
    stream = streams[0]
    width, height = int(stream["width"]), int(stream["height"])
    duration = float(data["format"]["duration"])
    if (stream["codec_name"] != "h264" or min(width, height) < 720 or
            not 0 < duration <= 120 or video.stat().st_size > MAX_BYTES):
        raise ValueError("演示视频须为 H.264、短边至少 720、原则上不超过 2 分钟及 200 MB")
    return {"codec": "h264", "width": width, "height": height,
            "duration_seconds": duration, "size_bytes": video.stat().st_size}


def package(video, output, archive_name="重邮GGBond-F01-Android16设备对照.mp4"):
    if video.suffix.lower() != ".mp4" or not video.is_file():
        raise ValueError("Expected an existing MP4 video")
    if (not archive_name.endswith(".mp4") or PurePosixPath(archive_name).name != archive_name
            or "\\" in archive_name or ":" in archive_name or archive_name in {".", ".."}):
        raise ValueError("Video archive name must be a safe MP4 basename")
    if output.exists() or output.with_suffix(".json").exists():
        raise FileExistsError("保留已生成的视频候选；请改用新输出路径")
    inspected = inspect_video(video)
    with video.open("rb") as stream:
        header = stream.read(12)
    if header[4:8] != b"ftyp":
        raise ValueError("Video is not an MP4 file")
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.write(video, arcname=archive_name)
    with zipfile.ZipFile(output) as archive:
        if archive.testzip() is not None or archive.namelist() != [archive_name]:
            raise ValueError("Optional video ZIP did not verify")
        if hashlib.sha256(archive.read(archive.namelist()[0])).hexdigest() != digest(video):
            raise ValueError("Optional video ZIP changed the video bytes")
    manifest = {"role": "optional-other-materials-candidate; not submitted",
                "video_sha256": digest(video), "zip_sha256": digest(output),
                "zip_size_bytes": output.stat().st_size,
                "video_technical_check": inspected,
                "video_source": str(video), "video_archive_name": archive_name}
    output.with_suffix(".json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False))


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--video", type=Path, default=DEFAULT_VIDEO)
    cli.add_argument("--output", type=Path)
    cli.add_argument("--archive-name", default="重邮GGBond-F01-Android16设备对照.mp4")
    args = cli.parse_args()
    package(args.video, args.output or default_output(args.video), args.archive_name)
