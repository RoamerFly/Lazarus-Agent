"""Bounded real Flash continuation of the frozen Sensor Readout edit draft.

Only the prior model-authored edits are replayed. The v0.6.38 EXE builds and
accepts or rejects the result. No key, APK, or private trace is published.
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
from verify_exe_sensor_draft_checkpoint_v0636 import (BASE_SHA256, DRAFT_ID, JOB_ID,
                                                        PRIOR, SOURCE_SHA256)
from verify_exe_sensor_persistence_flash import FlashRelay, PROMPT, STEPS, await_job


EXE_SHA256 = "fbff97cf112622dd58fba81c675c123e52de75b58aea5749bfc1310e360eddbe"
PRIOR_TRACE_SHA256 = "985a3b06f75fe97b68f65ec464b0f280e761fcfe26af2e2a0683322791f5321f"
OUT = ROOT / "build/f01-v0638-sensor-real-flash-budget-continuation"
MODEL_CALL_CAP = 3
MODEL_TOKEN_CAP = 20_000
WORKBENCH_TOKEN_CAP = 10_000


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--key-file", type=Path, required=True)
    args = parser.parse_args()
    if OUT.exists() or sha(EXE) != EXE_SHA256:
        raise ValueError("Use the frozen EXE and a fresh ignored output directory")
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT).strip():
        raise RuntimeError("Commit the trial protocol before calling Flash")
    if subprocess.run([str(ADB), "devices"], capture_output=True, timeout=15).stdout.strip() != b"List of devices attached":
        raise RuntimeError("Another ADB device is connected")
    trace = PRIOR / "storage/data/jobs" / JOB_ID / "feature-candidates" / DRAFT_ID / "agent-trace.json"
    if sha(trace) != PRIOR_TRACE_SHA256:
        raise RuntimeError("Real Flash authored draft differs from frozen hash")
    original = json.loads(trace.read_text(encoding="utf-8"))
    if (original["source_sha256"] != BASE_SHA256 or
            {row["tool"] for row in original["tools"] if row.get("ok") and
             row.get("tool") in {"replace_text", "replace_lines", "create_text_file"}} != {"replace_text"} or
            len(original["changes"]) != 2):
        raise RuntimeError("Expected two real Flash edit changes")
    key = args.key_file.read_text(encoding="utf-8-sig").strip()
    if not key:
        raise ValueError("Flash key file is empty")

    OUT.mkdir(parents=True)
    shutil.copytree(PRIOR / "storage", OUT / "storage")
    temp = OUT / "tmp"
    temp.mkdir()
    FlashRelay.key = key
    FlashRelay.calls = FlashRelay.tokens = 0
    FlashRelay.token_cap = MODEL_TOKEN_CAP
    FlashRelay.call_cap = MODEL_CALL_CAP
    FlashRelay.usage = []
    FlashRelay.error = None
    model_port, app_port = free_port(), free_port()
    while model_port == app_port:
        app_port = free_port()
    server = ThreadingHTTPServer(("127.0.0.1", model_port), FlashRelay)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    env = os.environ.copy()
    for name in list(env):
        if name.startswith(("REVIVER_MODEL", "REVIVER_AGENT_MODEL", "LAZARUS_")):
            env.pop(name)
    env.update(REVIVER_MODEL_URL=f"http://127.0.0.1:{model_port}",
               REVIVER_MODEL="deepseek-flash", REVIVER_MODEL_KEY="",
               REVIVER_AGENT_MODEL_TOKEN_CAP=str(WORKBENCH_TOKEN_CAP),
               REVIVER_PORT=str(app_port), LAZARUS_STORAGE_ROOT=str(OUT / "storage"),
               LAZARUS_MIGRATE_LEGACY="0", REVIVER_SDK=str(ROOT / "dist/env/android-sdk"),
               REVIVER_LAB=str(ROOT / "build/f01-r9-sensor-workbench/storage/runtimes/android-lab"),
               JAVA_HOME=str(ROOT / "dist/env/jre"), TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp))
    log = (OUT / "exe-launch.log").open("wb")
    process = subprocess.Popen([str(EXE)], cwd=EXE.parent, env=env,
                               stdin=subprocess.DEVNULL, stdout=log,
                               stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
    receipt = {"exe_sha256": EXE_SHA256, "source_sha256": SOURCE_SHA256,
               "base_sha256": BASE_SHA256, "draft_trace_sha256": PRIOR_TRACE_SHA256,
               "model": "deepseek-flash", "model_call_cap": MODEL_CALL_CAP,
               "model_token_cap": MODEL_TOKEN_CAP,
               "workbench_token_cap": WORKBENCH_TOKEN_CAP,
               "prompt": PROMPT, "steps": STEPS}
    try:
        base = f"http://127.0.0.1:{app_port}"
        deadline = time.monotonic() + 180
        while True:
            try:
                config = json.loads(request(base, "/api/config"))
                break
            except OSError:
                if process.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("Frozen EXE did not start")
                time.sleep(.5)
        token = config["token"]
        state = json.loads(request(base, f"/api/jobs/{JOB_ID}", token))
        if (state["status"] != "ready" or state["package"]["sha256"] != SOURCE_SHA256 or
                state["versions"][-1]["sha256"] != BASE_SHA256 or
                state.get("last_feature_draft") != DRAFT_ID):
            raise RuntimeError("Copied job differs from frozen Flash draft")
        body = {"kind": "issue", "text": PROMPT, "use_configured_model": True,
                "version": 1, "resume_draft_id": DRAFT_ID, "targets": [36],
                "task": {"steps": STEPS}}
        request(base, f"/api/jobs/{JOB_ID}/message", token,
                json.dumps(body, ensure_ascii=False).encode("utf-8"))
        state = await_job(base, token, JOB_ID)
        receipt["status"] = state["status"]
        receipt["last_message"] = (state.get("messages") or [{}])[-1].get("text", "")[:1000]
        run_id = state.get("latest_feature_candidate")
        if run_id:
            candidate = state["feature_candidates"][run_id]
            artifact = OUT / "candidate.apk"
            artifact.write_bytes(request(base, f"/api/jobs/{JOB_ID}/feature-candidates/{run_id}", token))
            receipt["candidate_sha256"] = sha(artifact)
            receipt["agent_outcome"] = candidate.get("outcome")
            receipt["completion_mode"] = candidate.get("completion_mode")
            receipt["model_usage"] = candidate.get("model_usage")
            receipt["acceptance"] = candidate.get("acceptance")
            if receipt["candidate_sha256"] != candidate["sha256"]:
                raise RuntimeError("Downloaded candidate hash differs from workbench")
        else:
            receipt["agent_outcome"] = "no-candidate"
        print(json.dumps({"status": receipt["status"], "outcome": receipt["agent_outcome"],
                          "completion_mode": receipt.get("completion_mode"),
                          "acceptance": (receipt.get("acceptance") or {}).get("status")},
                         ensure_ascii=False), flush=True)
    finally:
        receipt["relay"] = {"calls": FlashRelay.calls, "tokens": FlashRelay.tokens,
                            "usage": FlashRelay.usage, "error": FlashRelay.error}
        (OUT / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
        server.shutdown()
        server.server_close()
        subprocess.run(["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                       capture_output=True, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
        process.wait(timeout=15)
        log.close()
        stop_owned_emulator()


if __name__ == "__main__":
    main()
