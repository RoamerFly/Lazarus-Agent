"""Continue one failed EXE candidate with bounded real Flash feedback.

The feedback contains observed device results, not a predetermined code edit.
The prior job is copied to a fresh ignored directory to preserve both rounds.
"""
from __future__ import annotations

from argparse import ArgumentParser
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time

from verify_exe_agent_stub import ADB, EXE, ROOT, free_port, request, sha, stop_owned_emulator
from verify_exe_runtime_draft_stub import wait_job
from verify_exe_runtime_flash_once import CASE, EXE_SHA256, LAB
from verify_exe_sensor_persistence_flash import FlashRelay


MAX_CALLS = 6
TOKEN_THRESHOLD = 35_000


def preflight(prior: Path, out: Path) -> tuple[dict, dict, str, str, list[dict]]:
    build = (ROOT / "build").resolve()
    if not prior.is_relative_to(build) or not out.is_relative_to(build) or out.exists():
        raise ValueError("Prior and fresh output must be in ignored build/")
    if sha(EXE) != EXE_SHA256 or not LAB.is_dir():
        raise ValueError("Frozen EXE or Android 16 lab changed")
    receipt = json.loads((prior / "receipt.json").read_text(encoding="utf-8"))
    case = json.loads(CASE.read_text(encoding="utf-8"))
    job, first_id = receipt["job_id"], receipt["candidate_id"]
    state = json.loads((prior / "storage/data/jobs" / job / "state.json").read_text(encoding="utf-8"))
    first = state["feature_candidates"][first_id]
    report = first["acceptance"]
    failed = [step for step in report["rows"][0]["candidate"]["steps"]
              if step["status"] != "passed"]
    if (receipt["exe_sha256"] != EXE_SHA256 or
            receipt["source_sha256"] != case["source_sha256"] or
            receipt["relay"]["calls"] < 1 or
            receipt["candidate_sha256"] != sha(prior / "candidate.apk") or
            first["sha256"] != receipt["candidate_sha256"] or
            state["latest_feature_candidate"] != first_id or
            report["status"] != "incomplete" or
            report["rows"][0]["candidate"]["install"] != "passed" or
            report["rows"][0]["candidate"]["launch"] != "passed" or not failed):
        raise ValueError("Prior live-model candidate is not a verified feedback base")
    devices = subprocess.run([str(ADB), "devices"], capture_output=True, timeout=15)
    if devices.returncode or devices.stdout.strip() != b"List of devices attached":
        raise RuntimeError("Start with no connected ADB device")
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT).strip() or (
            subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).strip() !=
            subprocess.check_output(["git", "rev-parse", "@{upstream}"], cwd=ROOT).strip()):
        raise RuntimeError("Commit and push this continuation protocol before the live call")
    return case, report, job, first_id, failed


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--key-file", type=Path, required=True)
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--preflight", action="store_true")
    args = parser.parse_args()
    prior, out = args.prior.resolve(), args.out.resolve()
    case, report, job, first_id, failed = preflight(prior, out)
    if args.preflight:
        print(json.dumps({"preflight": "passed", "prior_job": job,
                          "failed_steps": len(failed), "model_called": False}))
        return
    key = args.key_file.read_text(encoding="utf-8-sig").strip()
    if not key:
        raise ValueError("Flash key file is empty")
    out.mkdir(parents=True)
    shutil.copytree(prior / "storage", out / "storage")
    (out / "temp").mkdir(exist_ok=True)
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
               "source_sha256": case["source_sha256"], "job_id": job,
               "prior_candidate_id": first_id,
               "prior_candidate_sha256": sha(prior / "candidate.apk"),
               "prior_acceptance_status": report["status"],
               "model": "deepseek-flash", "model_call_cap": MAX_CALLS,
               "model_token_threshold": TOKEN_THRESHOLD, "status": "started"}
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
                    raise RuntimeError("Packaged workbench did not restart")
                time.sleep(.5)
        if config.get("model") != "deepseek-flash":
            raise RuntimeError("EXE did not load the Flash relay")
        token = config["token"]
        prior_state = json.loads(request(base, f"/api/jobs/{job}", token))
        if prior_state.get("latest_feature_candidate") != first_id:
            raise RuntimeError("Copied job lost the failed candidate")
        observed = report["rows"][0]["candidate"]["steps"]
        passed = [f"{i}. {step['action']} {step.get('value', '')}" for i, step in enumerate(observed, 1)
                  if step["status"] == "passed"]
        failure = [f"{i}. {step['action']} {step.get('value', '')}" for i, step in enumerate(observed, 1)
                   if step["status"] != "passed"]
        feedback = ("上一轮候选 APK 能安装和启动，但 Android 16 独立操作验收未通过。"
                    f"已通过：{'；'.join(passed[:4])}。未通过：{'；'.join(failure[:4])}。"
                    "请分析当前候选 APK 并继续修复，保持原需求中的南北路线及冷启动行为；"
                    "使用通用工具核对修改，生成可安装 APK。")
        steps = [{"action": step[0], **({"value": step[1]} if len(step) == 2 else {})}
                 for step in case["steps"]]
        body = {"kind": "issue", "text": feedback, "use_configured_model": True,
                "reuse_feedback": True, "targets": [36], "task": {"steps": steps}}
        request(base, f"/api/jobs/{job}/message", token,
                json.dumps(body, ensure_ascii=False).encode("utf-8"))
        state = wait_job(base, token, job)
        receipt["status"] = state["status"]
        receipt["last_message"] = (state.get("messages") or [{}])[-1].get("text", "")[:1000]
        run_id = state.get("latest_feature_candidate")
        if run_id and run_id != first_id:
            candidate = state["feature_candidates"][run_id]
            artifact = out / "candidate.apk"
            artifact.write_bytes(request(base, f"/api/jobs/{job}/feature-candidates/{run_id}", token))
            if sha(artifact) != candidate["sha256"]:
                raise RuntimeError("Downloaded feedback APK differs from workbench state")
            receipt.update(candidate_id=run_id, candidate_sha256=sha(artifact),
                           outcome=candidate.get("outcome"), draft=candidate.get("draft"),
                           acceptance=candidate.get("acceptance"),
                           model_usage=candidate.get("model_usage"))
            trace = out / "storage/data/jobs" / job / "feature-candidates" / run_id / "agent-trace.json"
            if trace.is_file():
                receipt["trace_sha256"] = sha(trace)
        else:
            receipt["outcome"] = "no-new-candidate"
        print(json.dumps({"status": receipt["status"], "outcome": receipt["outcome"],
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
