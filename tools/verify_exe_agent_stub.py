"""Exercise the packaged EXE's model tool path with a local scripted endpoint.

The endpoint is deliberately not an LLM. This is a packaging and protocol
smoke test; it cannot be counted as model reasoning or an Agent benchmark.
"""
from __future__ import annotations

from argparse import ArgumentParser
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import threading
import time
from urllib.error import URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / "dist/Lazarus-Agent.exe"
SOURCE = ROOT / "fixtures/tea-timer/tea-timer-en.apk"
OUT = ROOT / "build/f01-exe-agent-stub-v0631"
ADB = ROOT / "dist/env/android-sdk/platform-tools/adb.exe"
EXE_SHA256 = "968b3855183f13d6fb90c77d558bef52603a0de727dd92cd29fd9a3c129df456"
SOURCE_SHA256 = "1476a30063a68f27a2e3c10d3d99383aeee0afbf5177e09fbc44f36cc6f237da"
OLD = ('    <string name="active_message">Brew %1$d started</string>\n'
       '    <string name="screen_name">Tea timer</string>\n'
       '    <string name="start_brew">Start timer</string>')
NEW = ('    <string name="active_message">第%1$d次计时已启动</string>\n'
       '    <string name="screen_name">Tea timer</string>\n'
       '    <string name="start_brew">开始计时</string>')
STEPS = [
    {"action": "tap", "value": "开始计时"},
    {"action": "expect", "value": "第1次计时已启动"},
    {"action": "tap", "value": "开始计时"},
    {"action": "expect", "value": "第2次计时已启动"},
]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class LocalToolStub(BaseHTTPRequestHandler):
    sequence: list[dict] = []
    error: str | None = None

    def log_message(self, _format, *_args):
        pass

    def do_POST(self):
        if self.path != "/chat/completions":
            self.send_error(404)
            return
        try:
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            offered = {row["function"]["name"] for row in payload["tools"]}
            index = len(self.sequence)
            prior = next((row for row in reversed(payload["messages"])
                          if row.get("role") == "tool"), None)
            if index:
                if prior is None:
                    raise ValueError("Previous tool result missing")
                evidence = json.loads(prior["content"])
                if evidence.get("ok") is not True:
                    raise ValueError("Previous tool failed: " + str(evidence.get("error"))[:200])
            else:
                evidence = None
            if index == 0:
                name, args = "read_text", {"path": "res/values/strings.xml"}
            elif index == 1:
                row = evidence["result"]
                if OLD not in "\n".join(line.split(": ", 1)[-1]
                                        for line in row["content"].splitlines()):
                    raise ValueError("Expected source strings were not read")
                name, args = "replace_text", {"path": "res/values/strings.xml",
                                             "sha256": row["sha256"], "old": OLD, "new": NEW}
            elif index == 2:
                name, args = "build_apk", {}
            elif index == 3:
                name, args = "test_apk", {}
            elif index == 4:
                name, args = "finish", {"outcome": "candidate",
                                        "summary": "本地协议桩完成改字、构建和设备安装；功能结论以独立验收报告为准。"}
            else:
                raise ValueError("Unexpected extra model request")
            if name not in offered:
                raise ValueError("Expected tool was not offered: " + name)
            self.sequence.append({"tool": name, "arguments": args if name != "replace_text"
                                  else {"path": args["path"], "sha256": args["sha256"]}})
            reply = {"id": "local-stub-%d" % index, "object": "chat.completion",
                     "model": "local-tool-stub", "usage": {"prompt_tokens": 0,
                     "completion_tokens": 0, "total_tokens": 0},
                     "choices": [{"index": 0, "finish_reason": "tool_calls",
                                  "message": {"role": "assistant", "content": None,
                                  "tool_calls": [{"id": "stub-call-%d" % index,
                                                  "type": "function", "function": {
                                                  "name": name, "arguments": json.dumps(args, ensure_ascii=False)}}]}}]}
            data = json.dumps(reply, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except Exception as exc:
            type(self).error = str(exc)
            self.send_error(500, str(exc))


def request(base: str, path: str, token: str = "", body: bytes | None = None):
    headers = {"x-reviver-token": token, "Content-Type": "application/json"}
    with urlopen(Request(base + path, data=body, headers=headers), timeout=120) as response:
        return response.read()


def stop_owned_emulator():
    devices = subprocess.run([str(ADB), "devices"], capture_output=True, timeout=15)
    if b"emulator-5578\tdevice" not in devices.stdout:
        return
    name = subprocess.run([str(ADB), "-s", "emulator-5578", "emu", "avd", "name"],
                          capture_output=True, timeout=15)
    if name.stdout.splitlines()[:1] == [b"ReviverBench36"]:
        subprocess.run([str(ADB), "-s", "emulator-5578", "emu", "kill"],
                       capture_output=True, timeout=15)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--exe-sha256", default=EXE_SHA256,
                        help="Expected packaged EXE digest; defaults to the original frozen run")
    args = parser.parse_args()
    out = args.out.resolve()
    expected_exe_sha256 = args.exe_sha256.lower()
    if not re.fullmatch(r"[0-9a-f]{64}", expected_exe_sha256):
        raise ValueError("--exe-sha256 must be a 64-character SHA-256 digest")
    if not out.is_relative_to((ROOT / "build").resolve()):
        raise ValueError("Raw smoke data must stay in the ignored build directory")
    if out.exists():
        raise FileExistsError("Smoke result already exists: " + str(out))
    if not EXE.is_file() or not SOURCE.is_file():
        raise FileNotFoundError("EXE or self-owned fixture missing")
    if sha(EXE) != expected_exe_sha256 or sha(SOURCE) != SOURCE_SHA256:
        raise ValueError("Frozen EXE or self-owned fixture changed")
    if subprocess.run([str(ADB), "devices"], capture_output=True, timeout=15).stdout.strip() != b"List of devices attached":
        raise RuntimeError("Start with no connected device so cleanup can be attributed to this test")
    out.mkdir(parents=True)
    model_port, app_port = free_port(), free_port()
    if model_port == app_port:
        app_port = free_port()
    LocalToolStub.sequence = []
    LocalToolStub.error = None
    server = ThreadingHTTPServer(("127.0.0.1", model_port), LocalToolStub)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    env = os.environ.copy()
    for key in list(env):
        if key.startswith(("REVIVER_MODEL", "LAZARUS_")):
            env.pop(key)
    env.update(REVIVER_MODEL_URL="http://127.0.0.1:%d" % model_port,
               REVIVER_MODEL="local-tool-stub", REVIVER_MODEL_KEY="",
               REVIVER_PORT=str(app_port), LAZARUS_STORAGE_ROOT=str(out / "storage"),
               LAZARUS_MIGRATE_LEGACY="0", REVIVER_SDK=str(ROOT / "dist/env/android-sdk"),
               REVIVER_LAB=str(ROOT / "build/f01-r9-sensor-workbench/storage/runtimes/android-lab"),
               JAVA_HOME=str(ROOT / "dist/env/jre"))
    process = subprocess.Popen([str(EXE)], cwd=EXE.parent, env=env,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL,
                               creationflags=subprocess.CREATE_NO_WINDOW)
    receipt = {"exe_sha256": sha(EXE), "source_sha256": sha(SOURCE),
               "model": "local-scripted-stub", "real_model_calls": 0}
    try:
        base = "http://127.0.0.1:%d" % app_port
        deadline = time.monotonic() + 70
        while True:
            try:
                config = json.loads(request(base, "/api/config"))
                break
            except (OSError, ValueError, URLError):
                if process.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("Packaged workbench did not start")
                time.sleep(.5)
        if config.get("model") != "local-tool-stub" or not config.get("targets", {}).get("36"):
            raise RuntimeError("EXE did not use the local stub or portable API 36 environment")
        token = config["token"]
        job = json.loads(request(base, "/api/import/36", token, SOURCE.read_bytes()))
        job_id = job["id"]
        receipt["job_id"] = job_id
        body = {"kind": "issue", "text": "将计时器按钮与计次提示改为中文，保留计次行为。",
                "use_configured_model": True, "targets": [36], "task": {"steps": STEPS}}
        request(base, "/api/jobs/%s/message" % job_id, token,
                json.dumps(body, ensure_ascii=False).encode("utf-8"))
        deadline = time.monotonic() + 900
        while True:
            state = json.loads(request(base, "/api/jobs/%s" % job_id, token))
            if state["status"] != "running":
                break
            if time.monotonic() > deadline:
                raise TimeoutError("EXE Agent job timed out")
            time.sleep(2)
        receipt["status"] = state["status"]
        receipt["stub_tools"] = LocalToolStub.sequence
        receipt["stub_error"] = LocalToolStub.error
        run_id = state.get("latest_feature_candidate")
        if run_id is None:
            receipt["last_message"] = (state.get("messages") or [{}])[-1].get("text")
            raise RuntimeError("EXE Agent did not publish a candidate")
        result = state["feature_candidates"][run_id]
        data = request(base, "/api/jobs/%s/feature-candidates/%s" % (job_id, run_id), token)
        candidate = out / "candidate.apk"
        candidate.write_bytes(data)
        receipt["candidate_sha256"] = sha(candidate)
        receipt["acceptance"] = result.get("acceptance")
        if (receipt["candidate_sha256"] != result["sha256"] or
                result["acceptance"]["status"] != "behavior-verified" or
                [x["tool"] for x in LocalToolStub.sequence] !=
                ["read_text", "replace_text", "build_apk", "test_apk", "finish"]):
            raise RuntimeError("EXE toolchain, download or independent behavior check failed")
        print(json.dumps({"candidate_sha256": receipt["candidate_sha256"],
                          "acceptance": result["acceptance"]["status"],
                          "stub_tools": [x["tool"] for x in LocalToolStub.sequence]},
                         ensure_ascii=False), flush=True)
    finally:
        (out / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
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
