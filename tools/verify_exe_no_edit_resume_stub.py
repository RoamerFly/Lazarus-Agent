"""Exercise a packaged EXE's no-edit Agent continuation without a real model."""
from __future__ import annotations

from argparse import ArgumentParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import threading
import time

from verify_exe_agent_stub import ADB, EXE, ROOT, SOURCE, free_port, request, sha


EXE_SHA256 = "e3060af75b06192886d3ec13d541df1d86d074801d59bfc956920650b5169ed6"
SMALI = "smali/org/ggbond/teatimer/MainActivity.smali"


class NavigationStub(BaseHTTPRequestHandler):
    phase = 0
    resume_summary = ""
    error = None

    def log_message(self, _format, *_args):
        pass

    def do_POST(self):
        cls = type(self)
        try:
            if self.path != "/chat/completions":
                self.send_error(404)
                return
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            offered = {item["function"]["name"] for item in payload["tools"]}
            if cls.phase == 0:
                if "list_methods" not in offered:
                    raise ValueError("First round lacks class-navigation tool")
                name, args = "list_methods", {"path": SMALI}
            elif cls.phase == 1:
                previous = next((item for item in reversed(payload["messages"])
                                 if item.get("role") == "tool"), None)
                if previous is None:
                    raise ValueError("First navigation result missing")
                evidence = json.loads(previous["content"])
                if evidence.get("ok") is not True or not any(
                        "onCreate" in item.get("signature", "")
                        for item in evidence["result"].get("methods", [])):
                    raise ValueError("Actual APK method outline not returned")
                cls.phase = 2
                self.send_error(502, "Intentional first-round model interruption")
                return
            elif cls.phase == 2:
                evidence = json.loads(payload["messages"][1]["content"])
                summary = evidence.get("previous_navigation", "")
                if not isinstance(summary, str) or SMALI not in summary or "onCreate" not in summary:
                    raise ValueError("Retry lost first-round method navigation")
                cls.resume_summary = summary
                if "finish" not in offered:
                    raise ValueError("Retry lacks finish tool")
                name, args = "finish", {"outcome": "analysis", "summary": "已复用首轮方法定位；本地协议验证结束。"}
            else:
                raise ValueError("Unexpected extra model call")
            index = cls.phase
            cls.phase = 1 if index == 0 else 3
            reply = {"id": f"navigation-stub-{index}", "object": "chat.completion",
                     "model": "local-navigation-stub", "usage": {"prompt_tokens": 0,
                     "completion_tokens": 0, "total_tokens": 0},
                     "choices": [{"index": 0, "finish_reason": "tool_calls", "message": {
                         "role": "assistant", "content": None, "tool_calls": [{"id": f"nav-{index}",
                             "type": "function", "function": {"name": name,
                             "arguments": json.dumps(args, ensure_ascii=False)}}]}}]}
            data = json.dumps(reply, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except Exception as exc:
            cls.error = type(exc).__name__ + ": " + str(exc)[:250]
            self.send_error(500, "Navigation stub failed")


def await_ready(base: str, token: str, job_id: str) -> dict:
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        state = json.loads(request(base, f"/api/jobs/{job_id}", token))
        if state["status"] != "running":
            return state
        time.sleep(1)
    raise TimeoutError("Packaged workbench did not finish local stub turn")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    if not out.is_relative_to((ROOT / "build").resolve()) or out.exists():
        raise ValueError("Use a fresh ignored build directory")
    if sha(EXE) != EXE_SHA256:
        raise ValueError("Frozen EXE hash changed")
    if subprocess.run([str(ADB), "devices"], capture_output=True, timeout=15).stdout.strip() != b"List of devices attached":
        raise RuntimeError("ADB must have no connected device")
    out.mkdir(parents=True)
    model_port, app_port = free_port(), free_port()
    while model_port == app_port:
        app_port = free_port()
    NavigationStub.phase = 0
    NavigationStub.error = None
    NavigationStub.resume_summary = ""
    server = ThreadingHTTPServer(("127.0.0.1", model_port), NavigationStub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = os.environ.copy()
    for name in list(env):
        if name.startswith(("REVIVER_MODEL", "LAZARUS_")):
            env.pop(name)
    env.update(REVIVER_MODEL_URL=f"http://127.0.0.1:{model_port}",
               REVIVER_MODEL="local-navigation-stub", REVIVER_MODEL_KEY="",
               REVIVER_PORT=str(app_port), LAZARUS_STORAGE_ROOT=str(out / "storage"),
               LAZARUS_MIGRATE_LEGACY="0", REVIVER_SDK=str(ROOT / "dist/env/android-sdk"),
               JAVA_HOME=str(ROOT / "dist/env/jre"))
    process = subprocess.Popen([str(EXE)], cwd=EXE.parent, env=env,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    receipt = {"exe_sha256": sha(EXE), "source_sha256": sha(SOURCE),
               "model": "local-navigation-stub", "real_model_calls": 0}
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
        token = config["token"]
        job = json.loads(request(base, "/api/import/36", token, SOURCE.read_bytes()))
        job_id = job["id"]
        receipt["job_id"] = job_id
        body = {"kind": "issue", "text": "分析计时器的点击处理，后续再修改。",
                "use_configured_model": True}
        request(base, f"/api/jobs/{job_id}/message", token,
                json.dumps(body, ensure_ascii=False).encode("utf-8"))
        first = await_ready(base, token, job_id)
        receipt["first_status"] = first["status"]
        receipt["first_message"] = first["messages"][-1]["text"][:450]
        draft_id = first.get("last_feature_draft")
        if (first["status"] != "ready" or not draft_id or NavigationStub.phase != 2 or
                "本轮未生成 APK" not in receipt["first_message"]):
            raise RuntimeError("No-edit analysis was not retained after model failure")
        receipt["draft_id"] = draft_id
        retry = {"kind": "issue", "text": "继续分析点击处理", "use_configured_model": True,
                 "reuse_feedback": True}
        request(base, f"/api/jobs/{job_id}/message", token,
                json.dumps(retry, ensure_ascii=False).encode("utf-8"))
        second = await_ready(base, token, job_id)
        receipt["retry_status"] = second["status"]
        receipt["retry_message"] = second["messages"][-1]["text"][:450]
        receipt["resume_summary_chars"] = len(NavigationStub.resume_summary)
        receipt["stub_phase"] = NavigationStub.phase
        receipt["stub_error"] = NavigationStub.error
        if (second["status"] != "ready" or NavigationStub.phase != 3 or
                NavigationStub.error or not NavigationStub.resume_summary or
                "已复用首轮方法定位" not in receipt["retry_message"]):
            raise RuntimeError("Packaged EXE did not resume the prior navigation")
        print(json.dumps({"first": receipt["first_status"], "retry": receipt["retry_status"],
                          "resumed_chars": receipt["resume_summary_chars"]}, ensure_ascii=False), flush=True)
    finally:
        (out / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
        server.shutdown()
        server.server_close()
        subprocess.run(["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                       capture_output=True, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
        process.wait(timeout=15)


if __name__ == "__main__":
    main()
