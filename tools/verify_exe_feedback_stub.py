"""Exercise screenshot feedback through the frozen EXE.

The first round is scripted to produce a failing candidate. By default the
second round is scripted too; --key-file sends only the feedback round to
DeepSeek Flash. This checks state, image transport, version chaining, build
and independent acceptance without rerunning a successful live trial.
"""
from __future__ import annotations

from argparse import ArgumentParser
import base64
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.verify_exe_agent_stub import (ADB, EXE, EXE_SHA256, ROOT, SOURCE,
                                         SOURCE_SHA256, STEPS, free_port,
                                         request, sha, stop_owned_emulator)


DEFAULT_OUT = ROOT / "build/f01-exe-feedback-stub-v0631"
BUTTON_OLD = '<string name="start_brew">Start timer</string>'
BUTTON_NEW = '<string name="start_brew">开始计时</string>'
MESSAGE_OLD = '<string name="active_message">Brew %1$d started</string>'
MESSAGE_NEW = '<string name="active_message">第%1$d次计时已启动</string>'
FIRST_TOOLS = ["read_text", "replace_text", "build_apk", "test_apk",
               "device_action", "capture_screen", "finish"]
SECOND_TOOLS = ["read_text", "replace_text", "build_apk", "test_apk", "finish"]


def feedback_image_sha(messages: list[dict], previous: str | None) -> str:
    """Require the original image once; tolerate later context compaction."""
    images = [part.get("image_url", {}).get("url")
              for row in messages if row.get("role") == "user"
              for part in (row.get("content") if isinstance(row.get("content"), list) else [])
              if isinstance(part, dict) and part.get("type") == "image_url"]
    if not images:
        if previous:
            return previous
        raise ValueError("Live feedback did not receive user screenshot")
    image = images[-1]
    if not isinstance(image, str) or not image.startswith("data:image/jpeg;base64,"):
        raise ValueError("Live feedback screenshot format changed")
    digest = hashlib.sha256(base64.b64decode(image.split(",", 1)[1], validate=True)).hexdigest()
    if previous and digest != previous:
        raise ValueError("Live feedback screenshot changed within the same run")
    return digest


class FeedbackStub(BaseHTTPRequestHandler):
    phase = 0
    sequences: list[list[dict]] = [[], []]
    image_sha256: str | None = None
    error: str | None = None
    live_key: str | None = None
    live_calls = 0
    live_tokens = 0
    live_cap = 25_000

    def log_message(self, _format, *_args):
        pass

    def do_POST(self):
        if self.path != "/chat/completions":
            self.send_error(404)
            return
        try:
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            offered = {row["function"]["name"] for row in payload["tools"]}
            phase = type(self).phase
            if phase == 1 and type(self).live_key:
                type(self).image_sha256 = feedback_image_sha(
                    payload["messages"], type(self).image_sha256)
                if type(self).live_calls >= 10 or type(self).live_tokens >= type(self).live_cap:
                    raise RuntimeError("Live model call or token cap reached")
                live_payload = {**payload, "model": "deepseek-flash",
                                "thinking": {"type": "disabled"}}
                outbound = Request("https://api.deepseek.com/chat/completions",
                                   data=json.dumps(live_payload, ensure_ascii=False).encode("utf-8"),
                                   headers={"Content-Type": "application/json",
                                            "Authorization": "Bearer " + type(self).live_key})
                with urlopen(outbound, timeout=60) as response:
                    data = response.read(2 * 1024 * 1024 + 1)
                if len(data) > 2 * 1024 * 1024:
                    raise RuntimeError("Live model response too large")
                decoded = json.loads(data)
                type(self).live_calls += 1
                type(self).live_tokens += int((decoded.get("usage") or {}).get("total_tokens") or 0)
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            index = len(self.sequences[phase])
            prior = next((row for row in reversed(payload["messages"])
                          if row.get("role") == "tool"), None)
            if index:
                if prior is None:
                    raise ValueError("Previous tool result missing")
                evidence = json.loads(prior["content"])
                if evidence.get("ok") is not True:
                    raise ValueError("Previous tool failed: " + str(evidence.get("error"))[:220])
            else:
                evidence = None
                if phase == 1:
                    type(self).image_sha256 = feedback_image_sha(payload["messages"], None)
            if index == 0:
                name, args = "read_text", {"path": "res/values/strings.xml"}
            elif index == 1:
                result = evidence["result"]
                unnumbered = "\n".join(line.split(": ", 1)[-1]
                                        for line in result["content"].splitlines())
                old, new = ((BUTTON_OLD, BUTTON_NEW) if phase == 0 else
                            (MESSAGE_OLD, MESSAGE_NEW))
                if old not in unnumbered:
                    raise ValueError("Expected source text was not read")
                name, args = "replace_text", {"path": "res/values/strings.xml",
                                             "sha256": result["sha256"], "old": old, "new": new}
            elif index == 2:
                name, args = "build_apk", {}
            elif index == 3:
                name, args = "test_apk", {}
            elif phase == 0 and index == 4:
                name, args = "device_action", {"action": "tap_text", "text": "开始计时"}
            elif phase == 0 and index == 5:
                name, args = "capture_screen", {}
            elif index == (6 if phase == 0 else 4):
                name, args = "finish", {"outcome": "candidate",
                                        "summary": "本地协议桩生成候选；请以独立验收结果判断功能。"}
            else:
                raise ValueError("Unexpected extra model request")
            if name not in offered:
                raise ValueError("Expected tool not offered: " + name)
            self.sequences[phase].append({"tool": name, "ok_before_call":
                                          evidence.get("ok") if evidence is not None else None})
            reply = {"id": f"feedback-stub-{phase}-{index}", "object": "chat.completion",
                     "model": "local-feedback-stub", "usage": {"prompt_tokens": 0,
                     "completion_tokens": 0, "total_tokens": 0},
                     "choices": [{"index": 0, "finish_reason": "tool_calls", "message": {
                         "role": "assistant", "content": None,
                         "tool_calls": [{"id": f"feedback-call-{phase}-{index}",
                                         "type": "function", "function": {"name": name,
                                         "arguments": json.dumps(args, ensure_ascii=False)}}]}}]}
            data = json.dumps(reply, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except Exception as exc:
            type(self).error = str(exc)
            self.send_error(500, str(exc))


def await_job(base: str, token: str, job_id: str, deadline_seconds: int = 900):
    deadline = time.monotonic() + deadline_seconds
    while True:
        state = json.loads(request(base, f"/api/jobs/{job_id}", token))
        if state["status"] != "running":
            return state
        if time.monotonic() > deadline:
            raise TimeoutError("EXE feedback job timed out")
        time.sleep(2)


def download(base: str, token: str, job_id: str, run_id: str, target: Path):
    target.write_bytes(request(base, f"/api/jobs/{job_id}/feature-candidates/{run_id}", token))
    return sha(target)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--key-file", type=Path,
                        help="Run only the second round with real DeepSeek Flash")
    parser.add_argument("--token-cap", type=int, default=25_000)
    parser.add_argument("--exe-sha256", default=EXE_SHA256,
                        help="Freeze a different released EXE without altering historical defaults")
    args = parser.parse_args()
    out = args.out.resolve()
    if not 10_000 <= args.token_cap <= 45_000:
        raise ValueError("Live token cap must be between 10,000 and 45,000")
    live_key = None
    if args.key_file:
        live_key = args.key_file.read_text(encoding="utf-8-sig").strip()
        if not live_key:
            raise ValueError("Live model key file is empty")
        if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip():
            raise RuntimeError("Commit test protocol before one-time live feedback trial")
    if not out.is_relative_to((ROOT / "build").resolve()) or out.exists():
        raise ValueError("Use a fresh ignored build directory")
    if sha(EXE) != args.exe_sha256 or sha(SOURCE) != SOURCE_SHA256:
        raise ValueError("Frozen EXE or self-owned fixture changed")
    if subprocess.run([str(ADB), "devices"], capture_output=True, timeout=15).stdout.strip() != b"List of devices attached":
        raise RuntimeError("Start with no connected device")
    out.mkdir(parents=True)
    model_port, app_port = free_port(), free_port()
    while app_port == model_port:
        app_port = free_port()
    FeedbackStub.phase = 0
    FeedbackStub.sequences = [[], []]
    FeedbackStub.image_sha256 = None
    FeedbackStub.error = None
    FeedbackStub.live_key = live_key
    FeedbackStub.live_calls = 0
    FeedbackStub.live_tokens = 0
    FeedbackStub.live_cap = args.token_cap
    server = ThreadingHTTPServer(("127.0.0.1", model_port), FeedbackStub)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    env = os.environ.copy()
    for key in list(env):
        if key.startswith(("REVIVER_MODEL", "LAZARUS_")):
            env.pop(key)
    env.update(REVIVER_MODEL_URL=f"http://127.0.0.1:{model_port}",
               REVIVER_MODEL="local-feedback-stub", REVIVER_MODEL_KEY="",
               REVIVER_PORT=str(app_port), LAZARUS_STORAGE_ROOT=str(out / "storage"),
               LAZARUS_MIGRATE_LEGACY="0", REVIVER_SDK=str(ROOT / "dist/env/android-sdk"),
               REVIVER_LAB=str(ROOT / "build/f01-r9-sensor-workbench/storage/runtimes/android-lab"),
               JAVA_HOME=str(ROOT / "dist/env/jre"))
    process = subprocess.Popen([str(EXE)], cwd=EXE.parent, env=env,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL,
                               creationflags=subprocess.CREATE_NO_WINDOW)
    receipt = {"exe_sha256": args.exe_sha256, "source_sha256": SOURCE_SHA256,
               "model": "deepseek-flash-second-round" if live_key else "local-scripted-feedback-stub",
               "real_model_calls": 0,
               "freeze_commit": subprocess.check_output(["git", "rev-parse", "HEAD"],
                                                        cwd=ROOT, text=True).strip()}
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
        if config.get("model") != "local-feedback-stub" or not config["targets"].get("36"):
            raise RuntimeError("EXE did not use the isolated stub and API 36")
        token = config["token"]
        job = json.loads(request(base, "/api/import/36", token, SOURCE.read_bytes()))
        job_id = job["id"]
        receipt["job_id"] = job_id
        request(base, f"/api/jobs/{job_id}/message", token,
                json.dumps({"kind": "issue", "text": "把按钮和计次提示改成中文，保留计数。",
                            "use_configured_model": True, "targets": [36],
                            "task": {"steps": STEPS}}, ensure_ascii=False).encode("utf-8"))
        first = await_job(base, token, job_id)
        first_id = first.get("latest_feature_candidate")
        if first["status"] != "ready" or not first_id or FeedbackStub.error:
            raise RuntimeError("First candidate not published: " + str(FeedbackStub.error))
        first_info = first["feature_candidates"][first_id]
        first_hash = download(base, token, job_id, first_id, out / "first-candidate.apk")
        first_acceptance = first_info["acceptance"]
        if (first_hash != first_info["sha256"] or first_acceptance["status"] != "incomplete" or
                first_acceptance["rows"][0]["candidate"]["function"] != "failed" or
                [x["tool"] for x in FeedbackStub.sequences[0]] != FIRST_TOOLS):
            raise RuntimeError("First candidate should install but fail the requested behavior")
        try:
            request(base, f"/api/jobs/{job_id}/feature-candidates/{first_id}/verified", token)
        except HTTPError as exc:
            if exc.code != 409:
                raise
            receipt["first_verified_download_rejected"] = True
        else:
            raise RuntimeError("Unverified first candidate was offered as verified")
        shot = out / "storage/data/jobs" / job_id / "feature-candidates" / first_id / "device-screen-1.jpg"
        if not shot.is_file() or not shot.read_bytes().startswith(b"\xff\xd8\xff"):
            raise RuntimeError("First candidate screenshot missing")
        screenshot_hash = sha(shot)
        receipt["first"] = {"run_id": first_id, "candidate_sha256": first_hash,
                            "source_sha256": first_info["source_sha256"],
                            "acceptance_status": first_acceptance["status"],
                            "candidate_install": first_acceptance["rows"][0]["candidate"]["install"],
                            "candidate_launch": first_acceptance["rows"][0]["candidate"]["launch"],
                            "candidate_function": first_acceptance["rows"][0]["candidate"]["function"],
                            "screenshot_sha256": screenshot_hash}
        FeedbackStub.phase = 1
        attachment = "data:image/jpeg;base64," + base64.b64encode(shot.read_bytes()).decode("ascii")
        request(base, f"/api/jobs/{job_id}/message", token,
                json.dumps({"kind": "issue", "text": "第一次候选能启动，但点击开始计时后仍显示英文 Brew 1 started。请根据截图继续修复提示文字。",
                            "attachment": attachment, "use_configured_model": True,
                            "targets": [36], "task": {"steps": STEPS}},
                           ensure_ascii=False).encode("utf-8"))
        second = await_job(base, token, job_id)
        second_id = second.get("latest_feature_candidate")
        receipt["second_job_status"] = second["status"]
        receipt["second_job_error"] = second.get("error")
        receipt["second_run_id"] = second_id
        if second["status"] != "ready" or not second_id or second_id == first_id or FeedbackStub.error:
            raise RuntimeError("Feedback candidate not published: " + str(FeedbackStub.error))
        second_info = second["feature_candidates"][second_id]
        second_hash = download(base, token, job_id, second_id, out / "repaired-candidate.apk")
        second_acceptance = second_info["acceptance"]
        receipt["second_acceptance_status"] = second_acceptance["status"]
        receipt["second_candidate_sha256"] = second_hash
        receipt["second_source_sha256"] = second_info["source_sha256"]
        verified = request(base, f"/api/jobs/{job_id}/feature-candidates/{second_id}/verified", token)
        if (hashlib.sha256(verified).hexdigest() != second_hash or second_hash != second_info["sha256"] or
                second_info["source_sha256"] != first_hash or
                second_acceptance["status"] != "behavior-verified" or
                second_acceptance["rows"][0]["comparison"] != "baseline-check-failed" or
                FeedbackStub.image_sha256 != screenshot_hash or
                (not live_key and [x["tool"] for x in FeedbackStub.sequences[1]] != SECOND_TOOLS)):
            raise RuntimeError("Feedback chain, screenshot or independent behavior check failed")
        receipt["second"] = {"run_id": second_id, "source_sha256": second_info["source_sha256"],
                             "candidate_sha256": second_hash,
                             "acceptance_status": second_acceptance["status"],
                             "comparison": second_acceptance["rows"][0]["comparison"],
                             "candidate_install": second_acceptance["rows"][0]["candidate"]["install"],
                             "candidate_launch": second_acceptance["rows"][0]["candidate"]["launch"],
                             "candidate_function": second_acceptance["rows"][0]["candidate"]["function"],
                             "feedback_image_sha256": FeedbackStub.image_sha256}
        receipt["stub_tools"] = [[row["tool"] for row in sequence]
                                 for sequence in FeedbackStub.sequences]
        print(json.dumps({"first": first_acceptance["status"],
                          "second": second_acceptance["status"],
                          "source_chain": second_info["source_sha256"] == first_hash,
                          "image_chain": FeedbackStub.image_sha256 == screenshot_hash},
                         ensure_ascii=False), flush=True)
    finally:
        receipt["stub_error"] = FeedbackStub.error
        receipt["real_model_calls"] = FeedbackStub.live_calls
        receipt["real_model_reported_tokens"] = FeedbackStub.live_tokens
        receipt["feedback_image_sha256"] = FeedbackStub.image_sha256
        FeedbackStub.live_key = None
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
