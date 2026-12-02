"""One bounded real Flash continuation of the failed Sensor Readout task."""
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
from verify_exe_sensor_persistence_flash import FlashRelay, PROMPT, STEPS, await_job


EXE_SHA256 = "e3060af75b06192886d3ec13d541df1d86d074801d59bfc956920650b5169ed6"
SOURCE_SHA256 = "75b6eef24b1a236ca597396158d1e1089dc3879e65720c9d4703062639b80ed7"
BASE_SHA256 = "45e6c82a116db5ed84a7906e3ecd53a6c68ab0da30d2594459751e3c0d79197e"
PRIOR = ROOT / "build/f01-v0635-sensor-persistence-flash"
PRIOR_RECEIPT_SHA256 = "5fda5a7730292d77ef52e384f15e8d81fd0346720c1673856aeb2850fb8e902b"
PRIOR_TRACE_SHA256 = "880e057bf7593fd40aeb03101d09da1662042d1ca3ff742a97b05bb3eeae0c9b"
DEFAULT_OUT = ROOT / "build/f01-v0636-sensor-persistence-resume-flash"
TOKEN_CAP = 50_000
CALL_CAP = 10


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--key-file", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    out = args.out.resolve()
    if not out.is_relative_to((ROOT / "build").resolve()) or out.exists():
        raise ValueError("Use a fresh ignored build directory")
    if sha(EXE) != EXE_SHA256:
        raise ValueError("Frozen EXE hash changed")
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip():
        raise RuntimeError("Commit the frozen protocol before calling Flash")
    if subprocess.run([str(ADB), "devices"], capture_output=True, timeout=15).stdout.strip() != b"List of devices attached":
        raise RuntimeError("ADB has another device; do not operate it")
    previous = json.loads((PRIOR / "receipt.json").read_text(encoding="utf-8"))
    if (sha(PRIOR / "receipt.json") != PRIOR_RECEIPT_SHA256 or
            previous["source_sha256"] != SOURCE_SHA256 or
            previous["offline_sha256"] != BASE_SHA256 or
            previous["agent_outcome"] != "no-candidate"):
        raise RuntimeError("Prior failed trial is not the frozen baseline")
    job_id = previous["job_id"]
    candidates = list((PRIOR / "storage/data/jobs" / job_id / "feature-candidates").glob("*/agent-trace.json"))
    if len(candidates) != 1 or sha(candidates[0]) != PRIOR_TRACE_SHA256:
        raise RuntimeError("Prior no-edit Agent trace changed")
    draft_id = candidates[0].parent.name
    prior_trace = json.loads(candidates[0].read_text(encoding="utf-8"))
    if prior_trace["source_sha256"] != BASE_SHA256 or prior_trace.get("changes"):
        raise RuntimeError("Prior trace is not a no-edit trial on V1")
    key = args.key_file.read_text(encoding="utf-8-sig").strip()
    if not key:
        raise ValueError("Key file is empty")
    out.mkdir(parents=True)
    shutil.copytree(PRIOR / "storage", out / "storage")
    copied_trace = out / "storage/data/jobs" / job_id / "feature-candidates" / draft_id / "agent-trace.json"
    if sha(copied_trace) != PRIOR_TRACE_SHA256:
        raise RuntimeError("Isolated trace copy differs")
    FlashRelay.key = key
    FlashRelay.calls = FlashRelay.tokens = 0
    FlashRelay.token_cap = TOKEN_CAP
    FlashRelay.call_cap = CALL_CAP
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
               REVIVER_AGENT_MODEL_TOKEN_CAP=str(TOKEN_CAP),
               REVIVER_PORT=str(app_port), LAZARUS_STORAGE_ROOT=str(out / "storage"),
               LAZARUS_MIGRATE_LEGACY="0", REVIVER_SDK=str(ROOT / "dist/env/android-sdk"),
               REVIVER_LAB=str(ROOT / "build/f01-r9-sensor-workbench/storage/runtimes/android-lab"),
               JAVA_HOME=str(ROOT / "dist/env/jre"))
    process = subprocess.Popen([str(EXE)], cwd=EXE.parent, env=env,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    receipt = {"exe_sha256": EXE_SHA256, "source_sha256": SOURCE_SHA256,
               "offline_sha256": BASE_SHA256, "prior_receipt_sha256": PRIOR_RECEIPT_SHA256,
               "prior_trace_sha256": PRIOR_TRACE_SHA256, "job_id": job_id,
               "resume_draft_id": draft_id, "model": "deepseek-flash",
               "token_cap": TOKEN_CAP, "call_cap": CALL_CAP,
               "prompt": PROMPT, "acceptance_steps": STEPS}
    try:
        base = f"http://127.0.0.1:{app_port}"
        deadline = time.monotonic() + 70
        while True:
            try:
                config = json.loads(request(base, "/api/config"))
                break
            except OSError:
                if process.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("Frozen EXE did not start")
                time.sleep(.5)
        if config.get("model") != "deepseek-flash" or not config.get("targets", {}).get("36"):
            raise RuntimeError("Frozen model or Android 16 runtime not configured")
        token = config["token"]
        state = json.loads(request(base, f"/api/jobs/{job_id}", token))
        if (state["status"] != "ready" or state["package"]["sha256"] != SOURCE_SHA256 or
                state["versions"][-1]["sha256"] != BASE_SHA256 or state.get("latest_feature_candidate")):
            raise RuntimeError("Copied task changed before continuation")
        body = {"kind": "issue", "text": PROMPT, "use_configured_model": True,
                "version": 1, "resume_draft_id": draft_id, "targets": [36],
                "task": {"steps": STEPS}}
        request(base, f"/api/jobs/{job_id}/message", token,
                json.dumps(body, ensure_ascii=False).encode("utf-8"))
        state = await_job(base, token, job_id)
        receipt["status"] = state["status"]
        receipt["last_message"] = (state.get("messages") or [{}])[-1].get("text", "")[:1000]
        run_id = state.get("latest_feature_candidate")
        if run_id:
            candidate = state["feature_candidates"][run_id]
            output = out / "candidate.apk"
            output.write_bytes(request(base, f"/api/jobs/{job_id}/feature-candidates/{run_id}", token))
            receipt["candidate_sha256"] = sha(output)
            receipt["agent_outcome"] = candidate.get("outcome")
            receipt["acceptance"] = candidate.get("acceptance")
            receipt["model_usage"] = candidate.get("model_usage")
            if receipt["candidate_sha256"] != candidate["sha256"]:
                raise RuntimeError("Candidate download hash mismatch")
        else:
            receipt["agent_outcome"] = "no-candidate"
        print(json.dumps({"status": receipt["status"], "outcome": receipt["agent_outcome"],
                          "candidate_sha256": receipt.get("candidate_sha256"),
                          "acceptance": (receipt.get("acceptance") or {}).get("status")},
                         ensure_ascii=False), flush=True)
    finally:
        receipt["relay"] = {"calls": FlashRelay.calls, "tokens": FlashRelay.tokens,
                            "usage": FlashRelay.usage, "error": FlashRelay.error}
        (out / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
        server.shutdown()
        server.server_close()
        subprocess.run(["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                       capture_output=True, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
        process.wait(timeout=15)
        stop_owned_emulator()


if __name__ == "__main__":
    main()
