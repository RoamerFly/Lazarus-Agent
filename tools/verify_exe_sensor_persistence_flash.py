"""One bounded Flash trial: add last-viewed-sensor resume to Sensor Readout.

The key is read only by this local relay. Raw state and third-party APKs remain
inside an ignored build directory; the trial never uploads the APK to GitHub.
"""
from __future__ import annotations

from argparse import ArgumentParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.verify_exe_agent_stub import (ADB, EXE, ROOT,
                                         free_port, request, sha, stop_owned_emulator)

SOURCE = ROOT / "old_apk/Sensor-Readout-2.4.apk"
SOURCE_SHA = "75b6eef24b1a236ca597396158d1e1089dc3879e65720c9d4703062639b80ed7"
EXE_SHA256 = "83f0f60eb49b306a40955a1176f322eb0be9a2bfd715756c244bd03e41b68d06"
DEFAULT_OUT = ROOT / "build/f01-v0633-sensor-persistence-flash"
PROMPT = ("Sensor Readout 里，我打开传感器详情后，退出应用再次打开会回到列表。"
          "请记住上次查看的传感器，冷启动时直接回到同一详情；如果该传感器已不存在则留在列表。"
          "其他传感器查看功能保持可用。")
STEPS = [{"action": "tap", "value": "Goldfish 3-axis Accelerometer"},
         {"action": "expect", "value": "RESTART"},
         {"action": "cold_start"},
         {"action": "expect", "value": "RESTART"}]


class FlashRelay(BaseHTTPRequestHandler):
    key = ""
    calls = 0
    tokens = 0
    token_cap = 65_000
    call_cap = 12
    usage: list[dict] = []
    error: str | None = None

    def log_message(self, _format, *_args):
        pass

    def do_POST(self):
        if self.path != "/chat/completions":
            self.send_error(404)
            return
        cls = type(self)
        try:
            if cls.calls >= cls.call_cap or cls.tokens >= cls.token_cap:
                raise RuntimeError("Frozen Flash trial budget reached")
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if payload.get("model") != "deepseek-flash":
                raise ValueError("Only deepseek-flash is allowed in this trial")
            outbound = {**payload, "model": "deepseek-flash", "thinking": {"type": "disabled"}}
            req = Request("https://api.deepseek.com/chat/completions",
                          data=json.dumps(outbound, ensure_ascii=False).encode("utf-8"),
                          headers={"Content-Type": "application/json",
                                   "Authorization": "Bearer " + cls.key})
            with urlopen(req, timeout=90) as response:
                data = response.read(2 * 1024 * 1024 + 1)
            if len(data) > 2 * 1024 * 1024:
                raise ValueError("Flash response exceeded 2 MiB")
            decoded = json.loads(data)
            usage = decoded.get("usage") or {}
            cls.calls += 1
            cls.tokens += int(usage.get("total_tokens") or 0)
            cls.usage.append({"call": cls.calls, "prompt_tokens": usage.get("prompt_tokens"),
                              "completion_tokens": usage.get("completion_tokens"),
                              "total_tokens": usage.get("total_tokens"),
                              "finish_reason": (decoded.get("choices") or [{}])[0].get("finish_reason")})
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except Exception as exc:
            cls.error = type(exc).__name__ + ": " + str(exc)[:300]
            self.send_error(502, "Flash relay failed; inspect local receipt")


def await_job(base, token, job_id, timeout=1200):
    deadline = time.monotonic() + timeout
    last_event = ""
    while time.monotonic() < deadline:
        state = json.loads(request(base, f"/api/jobs/{job_id}", token))
        if state["status"] != "running":
            return state
        events = state.get("events") or []
        event = events[-1].get("text", "") if events else ""
        if event and event != last_event:
            print("progress:", event[:160], flush=True)
            last_event = event
        time.sleep(3)
    raise TimeoutError("EXE agent trial timed out")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--key-file", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--token-cap", type=int, default=65_000)
    args = parser.parse_args()
    out = args.out.resolve()
    if not 30_000 <= args.token_cap <= 65_000:
        raise ValueError("Frozen token cap must be 30,000 to 65,000")
    if not out.is_relative_to((ROOT / "build").resolve()) or out.exists():
        raise ValueError("Use a fresh ignored build directory")
    if sha(EXE) != EXE_SHA256 or sha(SOURCE) != SOURCE_SHA:
        raise ValueError("Frozen EXE or original APK hash changed")
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip():
        raise RuntimeError("Commit frozen protocol before one-time live trial")
    if subprocess.run([str(ADB), "devices"], capture_output=True, timeout=15).stdout.strip() != b"List of devices attached":
        raise RuntimeError("Start with no ADB devices, so the test owns the emulator")
    key = args.key_file.read_text(encoding="utf-8-sig").strip()
    if not key:
        raise ValueError("Key file is empty")
    out.mkdir(parents=True)
    FlashRelay.key = key
    FlashRelay.token_cap = args.token_cap
    FlashRelay.calls = FlashRelay.tokens = 0
    FlashRelay.usage = []
    FlashRelay.error = None
    model_port, app_port = free_port(), free_port()
    while app_port == model_port:
        app_port = free_port()
    server = ThreadingHTTPServer(("127.0.0.1", model_port), FlashRelay)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = os.environ.copy()
    for name in list(env):
        if name.startswith(("REVIVER_MODEL", "LAZARUS_")):
            env.pop(name)
    env.update(REVIVER_MODEL_URL=f"http://127.0.0.1:{model_port}",
               REVIVER_MODEL="deepseek-flash", REVIVER_MODEL_KEY="",
               REVIVER_AGENT_MODEL_TOKEN_CAP=str(args.token_cap),
               REVIVER_PORT=str(app_port), LAZARUS_STORAGE_ROOT=str(out / "storage"),
               LAZARUS_MIGRATE_LEGACY="0", REVIVER_SDK=str(ROOT / "dist/env/android-sdk"),
               REVIVER_LAB=str(ROOT / "build/f01-r9-sensor-workbench/storage/runtimes/android-lab"),
               JAVA_HOME=str(ROOT / "dist/env/jre"))
    process = subprocess.Popen([str(EXE)], cwd=EXE.parent, env=env, stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               creationflags=subprocess.CREATE_NO_WINDOW)
    receipt = {"exe_sha256": sha(EXE), "source_sha256": sha(SOURCE), "api": 36,
               "model": "deepseek-flash", "prompt": PROMPT, "acceptance_steps": STEPS,
               "token_cap": args.token_cap, "call_cap": FlashRelay.call_cap}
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
            raise RuntimeError("EXE did not load frozen model or API 36 environment")
        token = config["token"]
        job = json.loads(request(base, "/api/import/36", token, SOURCE.read_bytes()))
        job_id = job["id"]
        receipt["job_id"] = job_id
        request(base, f"/api/jobs/{job_id}/action/repair", token, b"{}")
        state = await_job(base, token, job_id)
        if state["status"] != "ready" or not state.get("export"):
            raise RuntimeError("Offline compatibility repair did not yield a candidate")
        version = state["versions"][-1]
        baseline = out / "offline-base.apk"
        baseline.write_bytes(request(base, f"/api/jobs/{job_id}/export/apk", token))
        receipt["offline_sha256"] = sha(baseline)
        receipt["offline_version"] = version["number"]
        if receipt["offline_sha256"] != version["sha256"]:
            raise RuntimeError("Offline source/version hash mismatch")
        if FlashRelay.calls:
            raise RuntimeError("Deterministic install repair unexpectedly spent Flash calls")
        print("offline_base:", receipt["offline_sha256"], flush=True)
        body = {"kind": "issue", "text": PROMPT, "use_configured_model": True,
                "version": version["number"], "targets": [36], "task": {"steps": STEPS}}
        request(base, f"/api/jobs/{job_id}/message", token,
                json.dumps(body, ensure_ascii=False).encode("utf-8"))
        state = await_job(base, token, job_id)
        receipt["status"] = state["status"]
        receipt["last_message"] = (state.get("messages") or [{}])[-1].get("text", "")[:1200]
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
                raise RuntimeError("Downloaded candidate hash mismatch")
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
