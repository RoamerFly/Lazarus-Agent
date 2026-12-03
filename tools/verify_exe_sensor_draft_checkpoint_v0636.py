"""Resume a real Flash-authored draft in the frozen EXE with a local finish stub.

The stub only acknowledges a successful automatic checkpoint and calls finish;
it does not author edits or count as a real-model success.
"""
from __future__ import annotations

from argparse import ArgumentParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time

from verify_exe_agent_stub import ADB, EXE, ROOT, free_port, request, sha, stop_owned_emulator
from verify_exe_sensor_persistence_flash import PROMPT, STEPS, await_job


EXE_SHA256 = "e3060af75b06192886d3ec13d541df1d86d074801d59bfc956920650b5169ed6"
SOURCE_SHA256 = "75b6eef24b1a236ca597396158d1e1089dc3879e65720c9d4703062639b80ed7"
BASE_SHA256 = "45e6c82a116db5ed84a7906e3ecd53a6c68ab0da30d2594459751e3c0d79197e"
JOB_ID = "66667368a8b648c5bd4d07879f1db37b"
DRAFT_ID = "002205d0ae974f0e8cbf9882f162190a"
PRIOR = ROOT / "build/f01-v0636-sensor-persistence-resume-flash"
DEFAULT_OUT = ROOT / "build/f01-v0636-sensor-draft-exe-checkpoint-r5"


class FinishStub(BaseHTTPRequestHandler):
    label = "local-finish-stub"
    calls = 0
    checkpoint_sha = None
    error = None

    def log_message(self, _format, *_args):
        pass

    def do_POST(self):
        cls = type(self)
        try:
            if self.path != "/chat/completions" or cls.calls:
                raise ValueError("Unexpected stub call")
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if "finish" not in {tool["function"]["name"] for tool in payload["tools"]}:
                raise ValueError("finish tool missing")
            checkpoint = next((item for item in payload["messages"] if
                               item.get("role") == "user" and
                               "恢复草稿后的自动构建检查" in str(item.get("content"))), None)
            if checkpoint is None:
                raise ValueError("automatic build checkpoint missing")
            content = str(checkpoint["content"])
            start = content.index("{")
            evidence = json.loads(content[start:content.rindex("。请检查结果")])
            if evidence.get("ok") is not True or evidence["result"].get("built") is not True:
                raise ValueError("draft did not build successfully")
            cls.checkpoint_sha = evidence["result"]["sha256"]
            changed = {item["path"] for item in evidence["result"].get("changed_files", [])}
            if changed != {"smali/de/onyxbits/sensorreadout/ReadoutActivity.smali",
                           "smali/de/onyxbits/sensorreadout/OverviewActivity.smali"}:
                raise ValueError("checkpoint changed files differ from real draft")
            args = {"outcome": "candidate", "summary":
                    "离线协议桩仅确认恢复草稿已回编；目标行为由工作台独立验收报告裁定。"}
            reply = {"id": "checkpoint-stub", "object": "chat.completion", "model": "local-finish-stub",
                     "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
                     "choices": [{"index": 0, "finish_reason": "tool_calls", "message": {
                         "role": "assistant", "content": None, "tool_calls": [{"id": "finish-1",
                             "type": "function", "function": {"name": "finish",
                             "arguments": json.dumps(args, ensure_ascii=False)}}]}}]}
            data = json.dumps(reply, ensure_ascii=False).encode("utf-8")
            cls.calls += 1
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except Exception as exc:
            cls.error = type(exc).__name__ + ": " + str(exc)[:300]
            self.send_error(500, "Finish stub rejected checkpoint")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--exe", type=Path, default=EXE)
    parser.add_argument("--exe-sha256", default=EXE_SHA256)
    parser.add_argument("--auto-tool-temp", action="store_true")
    args = parser.parse_args()
    out = args.out.resolve()
    exe = args.exe.resolve(strict=True)
    if not out.is_relative_to((ROOT / "build").resolve()) or out.exists() or sha(exe) != args.exe_sha256:
        raise ValueError("Expected a fresh output directory and frozen EXE")
    if subprocess.run([str(ADB), "devices"], capture_output=True, timeout=15).stdout.strip() != b"List of devices attached":
        raise RuntimeError("Another ADB device is connected")
    trace = PRIOR / "storage/data/jobs" / JOB_ID / "feature-candidates" / DRAFT_ID / "agent-trace.json"
    if not trace.is_file() or not json.loads(trace.read_text(encoding="utf-8")).get("changes"):
        raise RuntimeError("Real Flash draft is unavailable")
    out.mkdir(parents=True)
    shutil.copytree(PRIOR / "storage", out / "storage")
    temp = out / "tmp"
    temp.mkdir()
    tool_temp = Path(out.anchor) / "Lazarus-Agent-TestTemp-v0636"
    if not str(tool_temp).isascii():
        raise ValueError("Test drive must have an ASCII root")
    tool_temp.mkdir(exist_ok=True)
    model_port, app_port = free_port(), free_port()
    while model_port == app_port:
        app_port = free_port()
    FinishStub.calls = 0
    FinishStub.checkpoint_sha = FinishStub.error = None
    server = ThreadingHTTPServer(("127.0.0.1", model_port), FinishStub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = os.environ.copy()
    for name in list(env):
        if name.startswith(("REVIVER_MODEL", "REVIVER_AGENT_MODEL", "LAZARUS_")):
            env.pop(name)
    env.pop("REVIVER_TOOL_TEMP", None)
    env.update(REVIVER_MODEL_URL=f"http://127.0.0.1:{model_port}",
               REVIVER_MODEL="local-finish-stub", REVIVER_MODEL_KEY="",
               REVIVER_PORT=str(app_port), LAZARUS_STORAGE_ROOT=str(out / "storage"),
               LAZARUS_MIGRATE_LEGACY="0", REVIVER_SDK=str(ROOT / "dist/env/android-sdk"),
               REVIVER_LAB=str(ROOT / "build/f01-r9-sensor-workbench/storage/runtimes/android-lab"),
               JAVA_HOME=str(ROOT / "dist/env/jre"), TMP=str(temp), TEMP=str(temp), TMPDIR=str(temp))
    if not args.auto_tool_temp:
        env["REVIVER_TOOL_TEMP"] = str(tool_temp)
    launch_log = (out / "exe-launch.log").open("wb")
    process = subprocess.Popen([str(exe)], cwd=exe.parent, env=env,
                               stdin=subprocess.DEVNULL, stdout=launch_log,
                               stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
    receipt = {"exe_sha256": args.exe_sha256, "source_sha256": SOURCE_SHA256,
               "base_sha256": BASE_SHA256, "draft_id": DRAFT_ID,
               "model": FinishStub.label, "real_model_calls": 0,
               "tool_temp_mode": "auto" if args.auto_tool_temp else "explicit"}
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
            raise RuntimeError("Copied job differs from frozen draft")
        body = {"kind": "issue", "text": PROMPT, "use_configured_model": True,
                "version": 1, "resume_draft_id": DRAFT_ID, "targets": [36],
                "task": {"steps": STEPS}}
        request(base, f"/api/jobs/{JOB_ID}/message", token,
                json.dumps(body, ensure_ascii=False).encode("utf-8"))
        state = await_job(base, token, JOB_ID)
        receipt["status"] = state["status"]
        receipt["last_message"] = (state.get("messages") or [{}])[-1].get("text", "")[:1000]
        receipt["stub_calls"] = FinishStub.calls
        receipt["stub_error"] = FinishStub.error
        receipt["checkpoint_sha256"] = FinishStub.checkpoint_sha
        run_id = state.get("latest_feature_candidate")
        if run_id:
            item = state["feature_candidates"][run_id]
            candidate = out / "candidate.apk"
            candidate.write_bytes(request(base, f"/api/jobs/{JOB_ID}/feature-candidates/{run_id}", token))
            receipt["candidate_sha256"] = sha(candidate)
            receipt["acceptance"] = item.get("acceptance")
            receipt["completion_mode"] = item.get("completion_mode")
        if (state["status"] != "ready" or FinishStub.calls != 1 or FinishStub.error or
                receipt.get("candidate_sha256") != FinishStub.checkpoint_sha or
                (receipt.get("acceptance") or {}).get("status") != "behavior-verified" or
                (FinishStub.label == "local-budget-stub" and
                 receipt.get("completion_mode") != "automatic-draft")):
            raise RuntimeError("Frozen EXE did not publish a behavior-verified candidate")
        print(json.dumps({"status": receipt["status"], "candidate_sha256": receipt["candidate_sha256"],
                          "acceptance": receipt["acceptance"]["status"]}, ensure_ascii=False), flush=True)
    finally:
        (out / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
        server.shutdown()
        server.server_close()
        subprocess.run(["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                       capture_output=True, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
        process.wait(timeout=15)
        launch_log.close()
        stop_owned_emulator()


if __name__ == "__main__":
    main()
