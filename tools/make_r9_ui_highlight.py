"""Cut emulator-startup waits from a recorded EXE-served UI run.

The original Playwright video remains available beside the cut. The manifest
records exactly which time ranges were retained; neither is a native WebView
screen recording.
"""
from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import subprocess


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def main(raw, receipt_path, functional_path, output, ffmpeg, ffprobe):
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    functional = json.loads(functional_path.read_text(encoding="utf-8"))
    if digest(raw) != receipt["video_sha256"]:
        raise ValueError("Raw video differs from the UI receipt")
    if functional["apk_sha256"] != receipt["export_sha256"] or functional["scoped_crash"]:
        raise ValueError("Independent APK functional receipt does not match the recording")
    duration = float(subprocess.check_output([
        str(ffprobe), "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(raw),
    ], text=True).strip())
    points = receipt["milestones_seconds"]
    segments = [
        (0.0, min(8.0, points["imported"] + 3.5)),
        (max(0.0, points["original_failed"] - 2.5), min(duration, points["original_failed"] + 3.5)),
        (max(0.0, points["repair_passed"] - 2.5), min(duration, points["downloaded"] + 1.5)),
    ]
    if any(end - start < 2 for start, end in segments):
        raise ValueError(f"Insufficient retained action window: {segments}")
    filters = [f"[0:v]trim=start={start:.2f}:end={end:.2f},setpts=PTS-STARTPTS[v{i}]"
               for i, (start, end) in enumerate(segments)]
    filters.append("".join(f"[v{i}]" for i in range(len(segments))) +
                   f"concat=n={len(segments)}:v=1:a=0[v]")
    output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([str(ffmpeg), "-hide_banner", "-loglevel", "error", "-y", "-i", str(raw),
                    "-filter_complex", ";".join(filters), "-map", "[v]", "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                    str(output)], check=True)
    manifest = {
        "source": "Current EXE-served frontend in headless Edge; not a native WebView capture",
        "edit": "Only emulator and processing waits removed; original video retained",
        "raw_video_sha256": digest(raw), "highlight_sha256": digest(output),
        "raw_duration_seconds": duration,
        "retained_ranges_seconds": [[round(a, 2), round(b, 2)] for a, b in segments],
        "ui_receipt_sha256": digest(receipt_path),
        "functional_receipt_sha256": digest(functional_path),
        "exe_sha256": receipt["exe_sha256"], "apk_sha256": receipt["export_sha256"],
    }
    output.with_suffix(".json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                           encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for argument in ("raw", "receipt", "functional", "output", "ffmpeg", "ffprobe"):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    main(args.raw, args.receipt, args.functional, args.output, args.ffmpeg, args.ffprobe)
