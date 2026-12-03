"""One bounded Flash trial: repair a frozen runtime crash through generic tools.

The model sees only the APK, user request, scoped crash evidence and tool API.
The checked-in Java source is not exposed to the model. Raw traces remain in
the ignored build directory, and no APK-specific edit rule is added to product.
"""
from argparse import ArgumentParser
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "tools/f01-runtime-crash-case.json"
BASELINE = ROOT / "build/f01-runtime-crash-baseline-0643/receipt.json"
DEFAULT_OUTPUT = ROOT / "build/f01-runtime-crash-flash-0643"
TOKEN_CAP = 40_000


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--key-file", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--preflight", action="store_true", help="verify local editor without reading key or calling model")
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to((ROOT / "build").resolve()) or output.exists():
        parser.error("Use a fresh ignored build/ output directory")
    case = json.loads(PROTOCOL.read_text(encoding="utf-8"))
    source = ROOT / case["source"]
    if digest(source) != case["source_sha256"]:
        raise ValueError("Frozen source hash differs")
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    row = baseline["row"]
    scoped = row["runtime_evidence"]
    if (baseline["tested_sha256"] != case["source_sha256"] or baseline["target_api"] != 36
            or row["install"] != "passed" or row["launch"] != "passed"
            or row["function"] != "failed" or scoped["scope"] != "package-pids-only"
            or "FATAL EXCEPTION" not in scoped["log"]
            or "ArrayIndexOutOfBoundsException" not in scoped["log"]):
        raise ValueError("Baseline does not prove the intended runtime crash")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    metadata = {"protocol": "f01-runtime-crash-0643", "freeze_commit": head,
                "source_sha256": case["source_sha256"], "baseline_sha256": digest(BASELINE),
                "target_api": 36, "model": "deepseek-flash", "reasoning_mode": "non-thinking",
                "model_token_cap": TOKEN_CAP, "request": case["request"], "steps": case["steps"],
                "execution": "current generic feature_agent, independent device acceptance; not EXE GUI"}
    if args.dry_run:
        print(json.dumps(metadata, ensure_ascii=False))
        return
    if not args.preflight and subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT).strip():
        raise RuntimeError("Commit and push the frozen trial protocol before calling Flash")
    output.mkdir(parents=True)
    os.environ["LAZARUS_STORAGE_ROOT"] = str(output / "storage")
    os.environ["LAZARUS_MIGRATE_LEGACY"] = "0"
    os.environ["REVIVER_SDK"] = str((ROOT / "dist/env/android-sdk").resolve())
    os.environ["REVIVER_JAVA_HOME"] = str((ROOT / "dist/env/jre").resolve())
    os.environ["REVIVER_APKTOOL_JAR"] = str((ROOT / "dist/env/apktool/apktool_2.12.1.jar").resolve())
    os.environ["REVIVER_LAB"] = str(output / "lab")
    os.environ["REVIVER_AGENT_MODEL_TOKEN_CAP"] = str(TOKEN_CAP)
    sys.path.insert(0, str(ROOT))

    import bench_device
    import feature_agent
    from agent_acceptance import _observe, parse_steps
    from agent_device import AgentDevice
    from apk_edit_build import apktool_jar, decoded_apk

    if not bench_device.ready(36):
        raise RuntimeError("Private Android 16 x86_64 image is unavailable")
    # Fail before the first paid model request if the local APK editor is absent
    # or cannot decode this exact input. The verified bundled JAR avoids a
    # redundant GitHub download in source-mode trials.
    apktool_jar()
    with decoded_apk(source) as decoded:
        if not (decoded / "AndroidManifest.xml").is_file():
            raise RuntimeError("Fixture did not decode")
    if args.preflight:
        print(json.dumps({"local_apktool_verified": True, "source_decoded": True,
                          "model_called": False}, ensure_ascii=False), flush=True)
        return
    if not args.key_file.is_file():
        raise FileNotFoundError("Local Flash key file unavailable")
    key = args.key_file.read_text(encoding="utf-8-sig").strip()
    if not key:
        raise ValueError("Local Flash key file is empty")
    feature_agent.MAX_MODEL_TOKENS = TOKEN_CAP
    config = {"url": "https://api.deepseek.com", "model": "deepseek-flash",
              "key": key, "enabled": True, "reasoning_mode": "non-thinking"}
    steps = parse_steps({"steps": [{"action": item[0], **({"value": item[1]} if len(item) == 2 else {})}
                                    for item in case["steps"]]})
    device = bench_device.Device(allow_existing=False)
    tester = AgentDevice(device, "f01-runtime-crash-flash", 36, bench_device.TOOLS,
                         lambda message: progress(message))
    receipt = {**metadata, "started": time.time(), "outcome": "error", "candidate_verified": False}

    def progress(message):
        with (output / "progress.log").open("a", encoding="utf-8") as log:
            log.write(str(message).replace(key, "<redacted>")[:1000] + "\n")

    try:
        runtime_feedback = {"package": scoped["package"], "scope": scoped["scope"],
                            "log": scoped["log"][-5000:],
                            "note": "Captured after tapping Open south route on Android 16"}
        result = feature_agent.run(source, output / "candidate.apk", bench_device.TOOLS,
                                   36, case["source_sha256"], case["request"], config, progress,
                                   tester=tester, acceptance_steps=steps,
                                   runtime_context=runtime_feedback)
        receipt.update(outcome=result["outcome"], summary=result.get("summary"),
                       model_calls=result.get("model_calls"), model_usage=result.get("model_usage"),
                       build_count=result.get("build_count"),
                       successful_build_count=result.get("successful_build_count"),
                       candidate_sha256=result.get("sha256"))
        candidate = output / "candidate.apk"
        if candidate.is_file() and result.get("sha256") == digest(candidate):
            receipt["independent"] = _observe(tester, candidate, digest(candidate), steps)
            proof = receipt["independent"]
            receipt["candidate_verified"] = (proof["install"] == "passed"
                                             and proof["launch"] == "passed"
                                             and proof["function"] == "passed"
                                             and len(proof["steps"]) == len(steps))
    except (Exception, KeyboardInterrupt) as error:
        receipt.update(outcome="error", error_type=type(error).__name__,
                       error=str(error).replace(key, "<redacted>")[:800])
    finally:
        device.stop()
        trace = output / "agent-trace.json"
        if trace.is_file():
            receipt["trace_sha256"] = digest(trace)
        receipt["duration_seconds"] = round(time.time() - receipt["started"], 1)
        (output / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                                             encoding="utf-8")
    print(json.dumps({name: receipt.get(name) for name in
                      ("outcome", "candidate_verified", "model_calls", "model_usage",
                       "build_count", "candidate_sha256", "error_type", "duration_seconds")},
                     ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
