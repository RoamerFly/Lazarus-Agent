"""One bounded real Flash trial through the packaged desktop workbench.

The relay keeps the key out of the EXE and enforces a call count. The model
receives the self-owned APK, frozen crash observation and generic tool API;
this script contains no repair instruction or fixture-specific edit.
"""
from __future__ import annotations

from argparse import ArgumentParser
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import threading
import time

from verify_exe_agent_stub import ADB, EXE, ROOT, free_port, request, sha, stop_owned_emulator
from verify_exe_runtime_draft_stub import wait_job
from verify_exe_sensor_persistence_flash import FlashRelay


SOURCE = ROOT / "fixtures/field-route-crash/field-route-crash.apk"
CASE = ROOT / "tools/f01-runtime-crash-case.json"
BASELINE = ROOT / "docs/validation/f01-runtime-crash/baseline.json"
EXE_SHA256 = "1a5b451c5086891cb25f4c33f403afe111a0e48a62d818d6a4933b8f71abf758"
MAX_CALLS = 9
TOKEN_THRESHOLD = 50_000
LAB = ROOT / "build/f01-r9-sensor-workbench/storage/runtimes/android-lab"


def preflight(out: Path) -> tuple[dict, dict, list[dict]]:
    if not out.is_relative_to((ROOT / "build").resolve()) or out.exists():
        raise ValueError("Use a fresh ignored build/ output directory")
    if sha(EXE) != EXE_SHA256:
        raise ValueError("Packaged EXE differs from v0.6.45")
    case = json.loads(CASE.read_text(encoding="utf-8"))
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    row = baseline["row"]
    runtime = row["runtime_evidence"]
    if (sha(SOURCE) != case["source_sha256"] or
            baseline["tested_sha256"] != case["source_sha256"] or
            baseline["target_api"] != 36 or row["function"] != "failed" or
            runtime["scope"] != "package-pids-only" or
            "ArrayIndexOutOfBoundsException" not in runtime["log"]):
        raise ValueError("Frozen APK or scoped runtime evidence changed")
    steps = [{"action": step[0], **({"value": step[1]} if len(step) == 2 else {})}
             for step in case["steps"]]
    if len(steps) != 12 or not LAB.is_dir():
        raise ValueError("Frozen behavior case or private Android 16 lab missing")
    devices = subprocess.run([str(ADB), "devices"], capture_output=True, timeout=15)
    if devices.returncode or devices.stdout.strip() != b"List of devices attached":
        raise RuntimeError("Start with no connected ADB device")
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT).strip():
        raise RuntimeError("Commit the trial script before the live model call")
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).strip() != subprocess.check_output(
            ["git", "rev-parse", "@{upstream}"], cwd=ROOT).strip():
        raise RuntimeError("Push the frozen trial script before the live model call")
    return case, runtime, steps


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--key-file", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--preflight", action="store_true")
    args = parser.parse_args()
    out = args.out.resolve()
    case, runtime, steps = preflight(out)
    if args.preflight:
        print(json.dumps({"preflight": "passed", "exe_sha256": EXE_SHA256,
                          "source_sha256": case["source_sha256"], "model_called": False}))
        return
    key = args.key_file.read_text(encoding="utf-8-sig").strip()
    if not key:
        raise ValueError("Flash key file is empty")
    out.mkdir(parents=True)
    (out / "temp").mkdir()
    FlashRelay.key = key
    FlashRelay.calls = FlashRelay.tokens = 0
    FlashRelay.call_cap = MAX_CALLS
    FlashRelay.token_cap = TOKEN_THRESHOLD
    FlashRelay.usage = []
    FlashRelay.error = None
    model_port, app_port = free_port(), free_port()
    while model_port == app_port:
        app_port = free_port()
    server = ThreadingHTTPServer(("127.0.0.1", model_port), FlashRelay)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = os.environ.copy()
    for name in list(env):
        if name.startswith(("REVIVER_MODEL", "LAZARUS_")):
            env.pop(name)
    env.update(REVIVER_MODEL_URL=f"http://127.0.0.1:{model_port}",
               REVIVER_MODEL="deepseek-flash", REVIVER_MODEL_KEY="",
               REVIVER_AGENT_MODEL_TOKEN_CAP=str(TOKEN_THRESHOLD),
               REVIVER_PORT=str(app_port), REVIVER_PORT_STRICT="1",
               LAZARUS_STORAGE_ROOT=str(out / "storage"),
               LAZARUS_MIGRATE_LEGACY="0", REVIVER_SDK=str(ROOT / "dist/env/android-sdk"),
               REVIVER_APKTOOL_JAR=str(ROOT / "dist/env/apktool/apktool_2.12.1.jar"),
               REVIVER_LAB=str(LAB), JAVA_HOME=str(ROOT / "dist/env/jre"),
               TEMP=str(out / "temp"), TMP=str(out / "temp"), TMPDIR=str(out / "temp"))
    log = (out / "exe-launch.log").open("wb")
    process = None
    receipt = {"schema": 1, "exe_sha256": EXE_SHA256,
               "source_sha256": case["source_sha256"], "target_api": 36,
               "model": "deepseek-flash", "model_call_cap": MAX_CALLS,
               "model_token_threshold": TOKEN_THRESHOLD,
               "baseline_sha256": sha(BASELINE), "status": "started"}
    try:
        process = subprocess.Popen([str(EXE)], cwd=EXE.parent, env=env,
                                   stdin=subprocess.DEVNULL, stdout=log,
                                   stderr=subprocess.STDOUT,
                                   creationflags=subprocess.CREATE_NO_WINDOW)
        base = f"http://127.0.0.1:{app_port}"
        deadline = time.monotonic() + 90
        while True:
            try:
                config = json.loads(request(base, "/api/config"))
                break
            except (OSError, ValueError):
                if process.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("Packaged workbench did not start")
                time.sleep(.5)
        if config.get("model") != "deepseek-flash" or not config.get("targets", {}).get("36"):
            raise RuntimeError("EXE did not load Flash relay or Android 16 target")
        token = config["token"]
        job = json.loads(request(base, "/api/import/36", token, SOURCE.read_bytes()))["id"]
        receipt["job_id"] = job
        body = {"kind": "issue", "text": case["request"], "use_configured_model": True,
                "targets": [36], "task": {"steps": steps},
                "runtime_context": {"package": runtime["package"], "scope": runtime["scope"],
                                    "log": runtime["log"][-5000:],
                                    "note": "Android 16 observation after tapping Open south route"}}
        request(base, f"/api/jobs/{job}/message", token,
                json.dumps(body, ensure_ascii=False).encode("utf-8"))
        state = wait_job(base, token, job)
        receipt["status"] = state["status"]
        receipt["last_message"] = (state.get("messages") or [{}])[-1].get("text", "")[:1000]
        run_id = state.get("latest_feature_candidate")
        if run_id:
            candidate = state["feature_candidates"][run_id]
            artifact = out / "candidate.apk"
            artifact.write_bytes(request(base, f"/api/jobs/{job}/feature-candidates/{run_id}", token))
            if sha(artifact) != candidate["sha256"]:
                raise RuntimeError("Downloaded APK differs from workbench state")
            receipt.update(candidate_id=run_id, candidate_sha256=sha(artifact),
                           outcome=candidate.get("outcome"), draft=candidate.get("draft"),
                           acceptance=candidate.get("acceptance"),
                           model_usage=candidate.get("model_usage"))
            trace = out / "storage/data/jobs" / job / "feature-candidates" / run_id / "agent-trace.json"
            if trace.is_file():
                receipt["trace_sha256"] = sha(trace)
        else:
            receipt["outcome"] = "no-candidate"
        print(json.dumps({"status": receipt["status"], "outcome": receipt["outcome"],
                          "draft": receipt.get("draft"),
                          "candidate_sha256": receipt.get("candidate_sha256"),
                          "acceptance": (receipt.get("acceptance") or {}).get("status")},
                         ensure_ascii=False), flush=True)
    except (Exception, KeyboardInterrupt) as error:
        receipt.update(status="error", error_type=type(error).__name__,
                       error=str(error).replace(key, "<redacted>")[:500])
        print(json.dumps({"status": "error", "error_type": receipt["error_type"]}), flush=True)
    finally:
        receipt["relay"] = {"calls": FlashRelay.calls, "tokens": FlashRelay.tokens,
                            "usage": FlashRelay.usage, "error": FlashRelay.error}
        (out / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
        server.shutdown()
        server.server_close()
        if process is not None:
            try:
                process.terminate()
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)
        log.close()
        stop_owned_emulator()
        FlashRelay.key = ""


if __name__ == "__main__":
    main()
