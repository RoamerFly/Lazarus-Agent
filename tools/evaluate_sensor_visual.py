"""Independent screenshot check for the frozen Sensor Readout feedback case.

This is an evaluation fixture, not an APK repair rule. It checks visible text,
layout separation, and a changing chart trace at the same device resolution.
"""
from argparse import ArgumentParser
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re

import cv2
import numpy as np
from rapidocr_onnxruntime import RapidOCR


def file_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(part)
    return digest.hexdigest()


def load(path):
    frame = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if frame is None or frame.ndim != 3:
        raise ValueError(f"Unable to decode screenshot: {path}")
    return frame


def normalized(value):
    return re.sub(r"[^a-z0-9]", "", value.lower())


def inspect_text(frame, engine):
    height, width = frame.shape[:2]
    offset = round(height * .75)
    found, _ = engine(frame[offset:, :])
    rows = []
    for polygon, text, confidence in found or []:
        box = [round(min(point[0] for point in polygon)),
               round(min(point[1] for point in polygon)) + offset,
               round(max(point[0] for point in polygon)),
               round(max(point[1] for point in polygon)) + offset]
        rows.append({"text": text, "confidence": round(float(confidence), 3), "box": box})
    usable = [row for row in rows if row["confidence"] >= .55]
    sample = next((row for row in usable if "samplerate" in normalized(row["text"])), None)
    legends = [row for row in usable if "axis" in normalized(row["text"])]
    combined = "".join(normalized(row["text"]) for row in legends)
    axes = {axis: f"{axis}axis" in combined for axis in "xyz"}
    gap = (sample["box"][1] - max(row["box"][3] for row in legends)
           if sample and legends else None)
    return {"resolution": [width, height], "ocr": rows, "samplerate_visible": sample is not None,
            "axes_visible": axes, "legend_to_samplerate_gap_px": gap,
            "layout_pass": bool(sample and all(axes.values()) and gap is not None and gap >= 12)}


def chart_change(first, second):
    if first.shape != second.shape:
        raise ValueError("Chart frames must have the same resolution")
    height, width = first.shape[:2]
    chart = (slice(round(height * .09), round(height * .86)),
             slice(round(width * .08), round(width * .98)))

    def blue_trace(frame):
        pixels = frame[chart].astype(np.int16)
        return ((pixels[:, :, 0] > 90) &
                (pixels[:, :, 0] > pixels[:, :, 1] * 1.4) &
                (pixels[:, :, 0] > pixels[:, :, 2] * 1.4))

    a, b = blue_trace(first), blue_trace(second)
    changed = int(np.count_nonzero(a ^ b))
    return {"blue_pixels_first": int(a.sum()), "blue_pixels_second": int(b.sum()),
            "changed_blue_pixels": changed,
            "chart_updates": bool(a.sum() >= 50 and b.sum() >= 50 and changed >= 100)}


def evaluate(first_path, rule_path, repaired_a_path, repaired_b_path):
    inputs = {"first_round": Path(first_path), "rule_control": Path(rule_path),
              "repaired_frame_1": Path(repaired_a_path), "repaired_frame_2": Path(repaired_b_path)}
    frames = {name: load(path) for name, path in inputs.items()}
    shapes = {frame.shape for frame in frames.values()}
    if len(shapes) != 1:
        raise ValueError("All screenshots must use the same resolution")
    engine = RapidOCR()
    text = {name: inspect_text(frames[name], engine)
            for name in ("first_round", "rule_control", "repaired_frame_2")}
    curve = chart_change(frames["repaired_frame_1"], frames["repaired_frame_2"])
    verdict = {"first_round_fails_layout": not text["first_round"]["layout_pass"],
               "rule_control_fails_layout": not text["rule_control"]["layout_pass"],
               "repaired_layout_passes": text["repaired_frame_2"]["layout_pass"],
               "repaired_chart_updates": curve["chart_updates"]}
    return {"schema": 1, "method": "rapidocr-text-boxes-and-blue-trace-pixel-change",
            "libraries": {name: importlib.metadata.version(name) for name in
                          ("rapidocr-onnxruntime", "opencv-python", "numpy")},
            "inputs": {name: {"path": str(path.resolve()), "sha256": file_hash(path)}
                       for name, path in inputs.items()},
            "text": text, "curve": curve, "verdict": verdict,
            "passed": all(verdict.values()),
            "scope": "API 36 x86_64 emulator screenshots; image change does not prove physical sensor accuracy"}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--first-round", type=Path, required=True)
    parser.add_argument("--rule-control", type=Path, required=True)
    parser.add_argument("--repaired-first", type=Path, required=True)
    parser.add_argument("--repaired-second", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    report = evaluate(args.first_round, args.rule_control,
                      args.repaired_first, args.repaired_second)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": report["passed"], "verdict": report["verdict"],
                      "gap_px": {key: value["legend_to_samplerate_gap_px"]
                                 for key, value in report["text"].items()},
                      "changed_blue_pixels": report["curve"]["changed_blue_pixels"]}, ensure_ascii=False))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
