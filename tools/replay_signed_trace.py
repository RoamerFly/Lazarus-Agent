"""Rebuild a hash-matched APK edit trace offline without a model request.

This is an evaluation helper for a trace produced by the generic Agent tools.
The rebuilt APK still needs independent device acceptance.
"""
from __future__ import annotations

from argparse import ArgumentParser
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys


ROOT = Path(__file__).resolve().parents[1]


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--trace", type=Path, required=True)
    parser.add_argument("--trace-sha256", required=True)
    parser.add_argument("--api", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source, trace_path, output = args.source.resolve(), args.trace.resolve(), args.output.resolve()
    if not output.is_relative_to((ROOT / "build").resolve()) or output.exists():
        parser.error("Use a fresh ignored build/ output directory")
    if not all(re.fullmatch(r"[0-9a-f]{64}", value.lower()) for value in
               (args.source_sha256, args.trace_sha256)):
        parser.error("Provide both frozen SHA-256 values")
    if sha(source) != args.source_sha256.lower() or sha(trace_path) != args.trace_sha256.lower():
        raise ValueError("Source or trace differs from its frozen SHA-256")
    trace = json.loads(trace_path.read_text(encoding="utf-8"))
    if trace.get("source_sha256") != args.source_sha256.lower():
        raise ValueError("The trace belongs to a different APK")
    output.mkdir(parents=True)
    os.environ["REVIVER_SDK"] = str((ROOT / "dist/env/android-sdk").resolve())
    os.environ["REVIVER_JAVA_HOME"] = str((ROOT / "dist/env/jre").resolve())
    os.environ["REVIVER_APKTOOL_JAR"] = str((ROOT / "dist/env/apktool/apktool_2.12.1.jar").resolve())
    os.environ["LAZARUS_STORAGE_ROOT"] = str(output / "storage")
    os.environ["LAZARUS_MIGRATE_LEGACY"] = "0"
    sys.path.insert(0, str(ROOT))
    from bench_device import TOOLS
    from diagnose import inspect_package
    from feature_agent import Session, _resume_draft

    facts = inspect_package(source, TOOLS)
    session = Session(None, source, output / "candidate.apk", TOOLS, args.api, facts,
                      lambda _message: None, None)
    with session.stack:
        changes = _resume_draft(session, trace_path, args.source_sha256.lower())
        if not changes:
            raise RuntimeError("The trace has no hash-matched edit to replay")
        build = session.build()
        candidate = output / "candidate.apk"
        shutil.copyfile(session.artifact, candidate)
        if sha(candidate) != build["sha256"]:
            raise RuntimeError("Rebuilt APK differs from signing report")
    result = {"schema": 1, "source_sha256": args.source_sha256.lower(),
              "trace_sha256": args.trace_sha256.lower(), "trace_model": trace.get("model"),
              "trace_model_calls": trace.get("model_calls"), "replay_model_calls": 0,
              "target_api": args.api, "candidate_sha256": sha(output / "candidate.apk"),
              "changed_files": changes, "verification": "build-and-signature-only"}
    (output / "receipt.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8")
    print(json.dumps({"candidate_sha256": result["candidate_sha256"],
                      "changed_files": len(changes), "model_called": False}, ensure_ascii=False))


if __name__ == "__main__":
    main()
