"""Close out one preserved Flash draft with a scripted finish and independent acceptance.

No model call is made. The edit comes from the recorded real Flash trace; this
does not count as an end-to-end autonomous model run.
"""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from urllib.error import URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.verify_exe_agent_stub import (ADB, EXE, EXE_SHA256, ROOT, STEPS,
                                         free_port, request, sha, stop_owned_emulator)
from tools.verify_exe_feedback_stub import await_job


TRIAL = ROOT / "build/f01-exe-feedback-flash-v0631-cap30"
JOB_ID = "e2dcc46984394563975ac924b033197d"
FIRST_ID = "bd7cc6ae83aa4498baa64560c6599165"
DRAFT_ID = "7fc16a33333544cd918b6fab12607c6b"
FIRST_SHA = "07b76f5af4b58dac87da50012a3f7d5ffef84ee5b4230c3d05898e08439970f3"
DRAFT_SHA = "34dfc144ea258fcefaafdaa5402e0f93e5db83ff6e6a08191f08aa05df5e76ce"
SCREEN_SHA = "d82c464d89cdb604b12fb681977f1c0e255374d946cdf6de2264344a2b5638f9"


class CloseoutStub(BaseHTTPRequestHandler):
    calls = 0
    error: str | None = None

    def log_message(self, _format, *_args):
        pass

    def do_POST(self):
        try:
            if self.path != "/chat/completions" or type(self).calls:
                raise ValueError("Unexpected model request")
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            names = {row["function"]["name"] for row in body["tools"]}
            if "finish" not in names or "test_apk" not in names:
                raise ValueError("Draft was not automatically rebuilt")
            type(self).calls += 1
            response = {"id": "draft-closeout-0", "object": "chat.completion",
                        "model": "local-closeout-stub",
                        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
                        "choices": [{"index": 0, "finish_reason": "tool_calls",
                                     "message": {"role": "assistant", "content": None,
                                                 "tool_calls": [{"id": "draft-finish-0",
                                                                 "type": "function", "function": {
                                                                     "name": "finish", "arguments": json.dumps({
                                                                         "outcome": "candidate",
                                                                         "summary": "从上一轮真实 Flash 草稿恢复资源修改；实际效果以工作台独立行为验收为准。"},
                                                                         ensure_ascii=False)}}]}}]}
            data = json.dumps(response, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except Exception as exc:
            type(self).error = str(exc)
            self.send_error(500, str(exc))


def main():
    first = TRIAL / "storage/data/jobs" / JOB_ID / "feature-candidates" / FIRST_ID
    draft = TRIAL / "storage/data/jobs" / JOB_ID / "feature-candidates" / DRAFT_ID
    receipt_path = TRIAL / "recovery-receipt.json"
    output = TRIAL / "recovered-candidate.apk"
    if receipt_path.exists() or output.exists():
        raise FileExistsError("Preserve the first recovery result; do not overwrite it")
    if (sha(EXE) != EXE_SHA256 or sha(first / "candidate.apk") != FIRST_SHA or
            sha(draft / "agent-trace.json") != DRAFT_SHA or
            sha(first / "device-screen-1.jpg") != SCREEN_SHA):
        raise ValueError("Frozen EXE, first candidate, draft or screenshot changed")
    devices = subprocess.run([str(ADB), "devices"], capture_output=True, timeout=15)
    if devices.stdout.strip() != b"List of devices attached":
        raise RuntimeError("Start with no connected device")
    app_port, model_port = free_port(), free_port()
    while app_port == model_port:
        model_port = free_port()
    CloseoutStub.calls = 0
    CloseoutStub.error = None
    server = ThreadingHTTPServer(("127.0.0.1", model_port), CloseoutStub)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    env = os.environ.copy()
    for key in list(env):
        if key.startswith(("REVIVER_MODEL", "LAZARUS_")):
            env.pop(key)
    env.update(REVIVER_MODEL_URL=f"http://127.0.0.1:{model_port}",
               REVIVER_MODEL="local-closeout-stub", REVIVER_MODEL_KEY="",
               REVIVER_PORT=str(app_port), LAZARUS_STORAGE_ROOT=str(TRIAL / "storage"),
               LAZARUS_MIGRATE_LEGACY="0", REVIVER_SDK=str(ROOT / "dist/env/android-sdk"),
               REVIVER_LAB=str(ROOT / "build/f01-r9-sensor-workbench/storage/runtimes/android-lab"),
               JAVA_HOME=str(ROOT / "dist/env/jre"))
    process = subprocess.Popen([str(EXE)], cwd=EXE.parent, env=env,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL,
                               creationflags=subprocess.CREATE_NO_WINDOW)
    result = {"exe_sha256": EXE_SHA256, "source_candidate_sha256": FIRST_SHA,
              "draft_trace_sha256": DRAFT_SHA, "feedback_screenshot_sha256": SCREEN_SHA,
              "model": "scripted-closeout-of-real-flash-draft", "new_model_calls": 0}
    try:
        base = f"http://127.0.0.1:{app_port}"
        deadline = time.monotonic() + 70
        while True:
            try:
                config = json.loads(request(base, "/api/config"))
                break
            except (OSError, ValueError, URLError):
                if process.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("Packaged EXE did not start")
                time.sleep(.5)
        if config.get("model") != "local-closeout-stub":
            raise RuntimeError("Wrong isolated model endpoint")
        token = config["token"]
        state = json.loads(request(base, f"/api/jobs/{JOB_ID}", token))
        if (state["status"] != "ready" or state.get("last_feature_draft") != DRAFT_ID or
                state.get("latest_feature_candidate") != FIRST_ID):
            raise RuntimeError("Preserved draft state changed")
        shot = first / "device-screen-1.jpg"
        import base64
        image = "data:image/jpeg;base64," + base64.b64encode(shot.read_bytes()).decode("ascii")
        body = {"kind": "issue", "text": "继续上轮已修改的草稿，构建候选并验证点击后中文计次提示。",
                "attachment": image, "resume_draft_id": DRAFT_ID,
                "use_configured_model": True, "targets": [36], "task": {"steps": STEPS}}
        request(base, f"/api/jobs/{JOB_ID}/message", token,
                json.dumps(body, ensure_ascii=False).encode("utf-8"))
        final = await_job(base, token, JOB_ID)
        run_id = final.get("latest_feature_candidate")
        result["job_status"] = final["status"]
        result["run_id"] = run_id
        if final["status"] != "ready" or not run_id or run_id == FIRST_ID or CloseoutStub.error:
            raise RuntimeError("Draft recovery did not publish: " + str(CloseoutStub.error))
        candidate = final["feature_candidates"][run_id]
        data = request(base, f"/api/jobs/{JOB_ID}/feature-candidates/{run_id}", token)
        output.write_bytes(data)
        digest = hashlib.sha256(data).hexdigest()
        result.update(candidate_sha256=digest, source_sha256=candidate["source_sha256"],
                      acceptance_status=candidate["acceptance"]["status"],
                      candidate_acceptance=candidate["acceptance"]["rows"][0]["candidate"])
        verified = request(base, f"/api/jobs/{JOB_ID}/feature-candidates/{run_id}/verified", token)
        if (digest != candidate["sha256"] or digest != hashlib.sha256(verified).hexdigest() or
                candidate["source_sha256"] != FIRST_SHA or
                candidate["acceptance"]["status"] != "behavior-verified" or
                CloseoutStub.calls != 1):
            raise RuntimeError("Recovered candidate failed independent acceptance")
        print(json.dumps({"status": result["acceptance_status"], "sha256": digest,
                          "new_model_calls": 0}, ensure_ascii=False), flush=True)
    finally:
        result["stub_calls"] = CloseoutStub.calls
        result["stub_error"] = CloseoutStub.error
        receipt_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                encoding="utf-8")
        server.shutdown()
        server.server_close()
        subprocess.run(["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                       capture_output=True, timeout=20,
                       creationflags=subprocess.CREATE_NO_WINDOW)
        process.wait(timeout=15)
        stop_owned_emulator()


if __name__ == "__main__":
    main()
