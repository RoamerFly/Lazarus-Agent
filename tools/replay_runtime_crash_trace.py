"""Offline replay of one frozen Flash edit trace for independent Android 16 QA.

This evaluation helper uses the product's generic, hash-checked draft replay.
It adds no package-specific repair path and makes no model request.
"""
from argparse import ArgumentParser
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys


ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "tools/f01-runtime-crash-case.json"
TRACE = ROOT / "docs/validation/f01-runtime-crash/model-trace.json"
TRACE_SHA256 = "9488a1b354fef35166f6104d9ebb8d61da2bed2a5abdbcaa1efe5a0771adb0c9"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to((ROOT / "build").resolve()) or output.exists():
        parser.error("Use a fresh ignored build/ output directory")
    case = json.loads(PROTOCOL.read_text(encoding="utf-8"))
    source = ROOT / case["source"]
    trace = json.loads(TRACE.read_text(encoding="utf-8"))
    if (digest(source) != case["source_sha256"] or digest(TRACE) != TRACE_SHA256
            or trace["source_sha256"] != case["source_sha256"]
            or trace["model"] != "deepseek-flash"
            or trace["outcome"]["outcome"] != "needs_input"):
        raise ValueError("Frozen input or model trace differs")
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
    session = Session(None, source, output / "candidate.apk", TOOLS, 36, facts,
                      lambda _message: None, None)
    with session.stack:
        changes = _resume_draft(session, TRACE, case["source_sha256"])
        if not changes:
            raise RuntimeError("No model-authored edit to replay")
        result = session.build()
        artifact = output / "candidate.apk"
        shutil.copyfile(session.artifact, artifact)
        if digest(artifact) != result["sha256"]:
            raise RuntimeError("Replayed candidate hash differs from build")
        receipt = {"source_sha256": case["source_sha256"], "trace_sha256": TRACE_SHA256,
                   "model": trace["model"], "model_calls": trace["model_calls"],
                   "model_usage": trace["model_usage"], "target_api": 36,
                   "candidate_sha256": result["sha256"], "changed_files": changes,
                   "verification": "build-and-signature-only; run independent device check next"}
        (output / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                                             encoding="utf-8")
    print(json.dumps({"candidate_sha256": receipt["candidate_sha256"],
                      "changed_files": len(changes), "model_called": False}, ensure_ascii=False))


if __name__ == "__main__":
    main()
