"""Exercise signed-draft publication and continuation in the packaged EXE.

The model endpoint is a deterministic protocol stub, not evidence of model
reasoning. Independent acceptance runs the self-owned fixture on Android 16.
"""
from __future__ import annotations

from argparse import ArgumentParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import subprocess
import threading
import time

from verify_exe_agent_stub import free_port, request, sha, stop_owned_emulator


ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / "dist/Lazarus-Agent.exe"
SOURCE = ROOT / "fixtures/field-route-crash/field-route-crash.apk"
CASE = ROOT / "tools/f01-runtime-crash-case.json"
ADB = ROOT / "dist/env/android-sdk/platform-tools/adb.exe"
SOURCE_SHA256 = "ac4b1d55ccc5aa27b07b88f4b7b028fcf1027e802760b1d45317f927c8a27d35"
SMALI = "smali/org/ggbond/fieldroutecrash/RouteActivity.smali"
OLD = "    if-eqz p1, :cond_1\n\n    const/4 p1, 0x2"
NEW = "    if-eqz p1, :cond_1\n\n    const/4 p1, 0x1"


class LocalDraftStub(BaseHTTPRequestHandler):
    sequence: list[str] = []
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
            if index in {1, 2, 3}:
                if prior is None:
                    raise ValueError("Previous tool result missing")
                evidence = json.loads(prior["content"])
                if evidence.get("ok") is not True:
                    raise ValueError("Previous tool failed: " + str(evidence.get("error"))[:200])
            else:
                evidence = None
            if index == 0:
                name, args = "read_text", {"path": SMALI, "start_line": 70, "line_count": 40}
            elif index == 1:
                row = evidence["result"]
                if "const/4 p1, 0x2" not in row["content"]:
                    raise ValueError("Expected faulty array index was not read")
                name, args = "replace_text", {"path": SMALI, "sha256": row["sha256"],
                                             "old": OLD, "new": NEW}
            elif index == 2:
                name, args = "build_apk", {}
            elif index == 3:
                name, args = "finish", {"outcome": "needs_input",
                                        "summary": "已修正越界并构建；请独立复核南北路线与冷启动。"}
            elif index == 4:
                if not any("恢复" in str(row.get("content")) for row in payload["messages"]):
                    raise ValueError("Follow-up did not receive restored draft context")
                name, args = "finish", {"outcome": "candidate",
                                        "summary": "沿用草稿修改；功能结论以独立验收为准。"}
            else:
                raise ValueError("Unexpected extra model request")
            if name not in offered:
                raise ValueError("Expected tool was not offered: " + name)
            self.sequence.append(name)
            reply = {"id": f"draft-stub-{index}", "object": "chat.completion",
                     "model": "local-draft-stub", "usage": {"prompt_tokens": 0,
                     "completion_tokens": 0, "total_tokens": 0},
                     "choices": [{"index": 0, "finish_reason": "tool_calls",
                                  "message": {"role": "assistant", "content": None,
                                  "tool_calls": [{"id": f"draft-call-{index}",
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


def wait_job(base: str, token: str, job: str) -> dict:
    deadline = time.monotonic() + 900
    next_notice = time.monotonic() + 20
    while True:
        state = json.loads(request(base, f"/api/jobs/{job}", token))
        if state["status"] != "running":
            return state
        if time.monotonic() > deadline:
            raise TimeoutError("EXE Agent job timed out")
        if time.monotonic() > next_notice:
            print("Waiting for packaged EXE and Android 16 acceptance...", flush=True)
            next_notice = time.monotonic() + 20
        time.sleep(2)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--exe-sha256", required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    if not out.is_relative_to((ROOT / "build").resolve()) or out.exists():
        raise ValueError("Use a new ignored build/ directory")
    if not re.fullmatch(r"[0-9a-f]{64}", args.exe_sha256.lower()):
        raise ValueError("Expected EXE SHA-256 is required")
    if sha(EXE) != args.exe_sha256.lower() or sha(SOURCE) != SOURCE_SHA256:
        raise ValueError("EXE or self-owned fixture changed")
    if subprocess.run([str(ADB), "devices"], capture_output=True, timeout=15).stdout.strip() != b"List of devices attached":
        raise RuntimeError("Start with no connected device so test cleanup is attributable")
    case = json.loads(CASE.read_text(encoding="utf-8"))
    steps = [{"action": step[0], **({"value": step[1]} if len(step) == 2 else {})}
             for step in case["steps"]]
    if len(steps) != 12 or case["source_sha256"] != SOURCE_SHA256:
        raise ValueError("Frozen behavior case changed")
    out.mkdir(parents=True)
    model_port, app_port = free_port(), free_port()
    while model_port == app_port:
        app_port = free_port()
    LocalDraftStub.sequence, LocalDraftStub.error = [], None
    server = ThreadingHTTPServer(("127.0.0.1", model_port), LocalDraftStub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = os.environ.copy()
    for key in list(env):
        if key.startswith(("REVIVER_MODEL", "LAZARUS_")):
            env.pop(key)
    env.update(REVIVER_MODEL_URL=f"http://127.0.0.1:{model_port}",
               REVIVER_MODEL="local-draft-stub", REVIVER_MODEL_KEY="",
               REVIVER_PORT=str(app_port), LAZARUS_STORAGE_ROOT=str(out / "storage"),
               LAZARUS_MIGRATE_LEGACY="0", REVIVER_SDK=str(ROOT / "dist/env/android-sdk"),
               REVIVER_APKTOOL_JAR=str(ROOT / "dist/env/apktool/apktool_2.12.1.jar"),
               REVIVER_LAB=str(ROOT / "build/f01-r9-sensor-workbench/storage/runtimes/android-lab"),
               JAVA_HOME=str(ROOT / "dist/env/jre"))
    process = subprocess.Popen([str(EXE)], cwd=EXE.parent, env=env,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL,
                               creationflags=subprocess.CREATE_NO_WINDOW)
    receipt = {"exe_sha256": sha(EXE), "source_sha256": sha(SOURCE),
               "model": "local-scripted-stub", "real_model_calls": 0}
    try:
        base = f"http://127.0.0.1:{app_port}"
        deadline = time.monotonic() + 70
        while True:
            try:
                config = json.loads(request(base, "/api/config"))
                break
            except (OSError, ValueError):
                if process.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("Packaged workbench did not start")
                time.sleep(.5)
        if config.get("model") != "local-draft-stub" or not config.get("targets", {}).get("36"):
            raise RuntimeError("EXE did not use stub model or Android 16 target")
        token = config["token"]
        job = json.loads(request(base, "/api/import/36", token, SOURCE.read_bytes()))["id"]
        receipt["job_id"] = job
        body = {"kind": "issue", "text": case["request"], "use_configured_model": True,
                "targets": [36], "task": {"steps": steps}}
        request(base, f"/api/jobs/{job}/message", token, json.dumps(body, ensure_ascii=False).encode())
        draft_state = wait_job(base, token, job)
        draft_id = draft_state.get("latest_feature_candidate")
        draft = draft_state.get("feature_candidates", {}).get(draft_id)
        if (draft_state["status"] != "ready" or not draft or not draft.get("draft") or
                draft_state.get("last_feature_draft") != draft_id):
            raise RuntimeError("Signed draft was not published: " +
                               str((draft_state.get("messages") or [{}])[-1].get("text"))[-400:])
        downloaded = out / "draft.apk"
        downloaded.write_bytes(request(base, f"/api/jobs/{job}/feature-candidates/{draft_id}", token))
        receipt["draft"] = {"id": draft_id, "sha256": sha(downloaded),
                            "acceptance": draft["acceptance"]["status"]}
        if (sha(downloaded) != draft["sha256"] or draft["source_sha256"] != SOURCE_SHA256 or
                draft["acceptance"]["status"] != "behavior-verified"):
            raise RuntimeError("Draft download or independent Android 16 acceptance failed")
        followup = {**body, "text": "已收到草稿，请继续核查并完成南北路线修复。",
                    "reuse_feedback": True}
        request(base, f"/api/jobs/{job}/message", token,
                json.dumps(followup, ensure_ascii=False).encode())
        final_state = wait_job(base, token, job)
        final_id = final_state.get("latest_feature_candidate")
        final = final_state.get("feature_candidates", {}).get(final_id)
        if final_state["status"] != "ready" or not final or final_id == draft_id or final.get("draft"):
            raise RuntimeError("Draft continuation did not publish a candidate: " +
                               str((final_state.get("messages") or [{}])[-1].get("text"))[-400:])
        published = out / "candidate.apk"
        published.write_bytes(request(base, f"/api/jobs/{job}/feature-candidates/{final_id}", token))
        trace = json.loads((out / "storage/data/jobs" / job / "feature-candidates" /
                            final_id / "agent-trace.json").read_text(encoding="utf-8"))
        receipt["candidate"] = {"id": final_id, "sha256": sha(published),
                                "acceptance": final["acceptance"]["status"],
                                "resumed_changes": len(trace.get("resumed_changes") or [])}
        receipt["stub_tools"] = LocalDraftStub.sequence
        if (sha(published) != final["sha256"] or final["acceptance"]["status"] != "behavior-verified" or
                not trace.get("resumed_changes") or LocalDraftStub.sequence !=
                ["read_text", "replace_text", "build_apk", "finish", "finish"]):
            raise RuntimeError("Candidate download, replay, or independent acceptance failed")
        print(json.dumps(receipt, ensure_ascii=False), flush=True)
    finally:
        receipt["stub_error"] = LocalDraftStub.error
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
