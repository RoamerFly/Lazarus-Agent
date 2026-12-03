"""Verify packaged EXE keeps a signed draft when its model endpoint drops.

The endpoint is a scripted protocol stub. It proves recovery and packaging,
not model reasoning; no external model request is made.
"""
from __future__ import annotations

from argparse import ArgumentParser
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import threading
import time

from verify_exe_agent_stub import ADB, EXE, free_port, request, sha, stop_owned_emulator
from verify_exe_runtime_draft_stub import CASE, ROOT, SOURCE, SOURCE_SHA256, LocalDraftStub, wait_job


class DropAfterBuild(LocalDraftStub):
    sequence = []
    error = None
    dropped = False

    def do_POST(self):
        cls = type(self)
        if self.path == "/chat/completions" and len(cls.sequence) == 3:
            if not cls.dropped:
                cls.dropped = True
                self.send_error(503, "scripted model endpoint interruption")
                return
            try:
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                offered = {row["function"]["name"] for row in payload["tools"]}
                if "finish" not in offered or not any(
                        "恢复" in str(row.get("content")) for row in payload["messages"]):
                    raise ValueError("Continuation did not restore the signed draft")
                cls.sequence.append("finish")
                reply = {"id": "interrupted-followup", "object": "chat.completion",
                         "model": "local-interrupted-stub", "usage": {"total_tokens": 0},
                         "choices": [{"index": 0, "finish_reason": "tool_calls",
                                      "message": {"role": "assistant", "content": None,
                                      "tool_calls": [{"id": "followup-finish", "type": "function",
                                                      "function": {"name": "finish", "arguments": json.dumps({
                                                          "outcome": "candidate",
                                                          "summary": "草稿修改已恢复；以设备验收结果为准。"},
                                                          ensure_ascii=False)}}]}}]}
                data = json.dumps(reply, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except Exception as error:
                cls.error = str(error)
                self.send_error(500, "stub continuation failed")
            return
        super().do_POST()


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--exe-sha256", required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    if not out.is_relative_to((ROOT / "build").resolve()) or out.exists():
        raise ValueError("Use a fresh ignored build/ directory")
    if sha(EXE) != args.exe_sha256.lower() or sha(SOURCE) != SOURCE_SHA256:
        raise ValueError("Packaged EXE or self-owned fixture changed")
    if subprocess.run([str(ADB), "devices"], capture_output=True, timeout=15).stdout.strip() != b"List of devices attached":
        raise RuntimeError("Start with no ADB device")
    case = json.loads(CASE.read_text(encoding="utf-8"))
    steps = [{"action": row[0], **({"value": row[1]} if len(row) == 2 else {})}
             for row in case["steps"]]
    out.mkdir(parents=True)
    model_port, app_port = free_port(), free_port()
    while model_port == app_port:
        app_port = free_port()
    DropAfterBuild.sequence, DropAfterBuild.error, DropAfterBuild.dropped = [], None, False
    server = ThreadingHTTPServer(("127.0.0.1", model_port), DropAfterBuild)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = os.environ.copy()
    for name in list(env):
        if name.startswith(("REVIVER_MODEL", "LAZARUS_")):
            env.pop(name)
    env.update(REVIVER_MODEL_URL=f"http://127.0.0.1:{model_port}",
               REVIVER_MODEL="local-interrupted-stub", REVIVER_MODEL_KEY="",
               REVIVER_PORT=str(app_port), REVIVER_PORT_STRICT="1",
               LAZARUS_STORAGE_ROOT=str(out / "storage"), LAZARUS_MIGRATE_LEGACY="0",
               REVIVER_SDK=str(ROOT / "dist/env/android-sdk"),
               REVIVER_APKTOOL_JAR=str(ROOT / "dist/env/apktool/apktool_2.12.1.jar"),
               REVIVER_LAB=str(ROOT / "build/f01-r9-sensor-workbench/storage/runtimes/android-lab"),
               JAVA_HOME=str(ROOT / "dist/env/jre"))
    process = subprocess.Popen([str(EXE)], cwd=EXE.parent, env=env,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL,
                               creationflags=subprocess.CREATE_NO_WINDOW)
    receipt = {"schema": 1, "exe_sha256": args.exe_sha256.lower(),
               "source_sha256": SOURCE_SHA256, "model": "local-scripted-interruption",
               "real_model_calls": 0}
    try:
        base = f"http://127.0.0.1:{app_port}"
        deadline = time.monotonic() + 80
        while True:
            try:
                config = json.loads(request(base, "/api/config"))
                break
            except (OSError, ValueError):
                if process.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("Packaged workbench did not start")
                time.sleep(.5)
        if config.get("model") != "local-interrupted-stub":
            raise RuntimeError("EXE did not load the local endpoint")
        token = config["token"]
        job = json.loads(request(base, "/api/import/36", token, SOURCE.read_bytes()))["id"]
        receipt["job_id"] = job
        body = {"kind": "issue", "text": case["request"], "use_configured_model": True,
                "targets": [36], "task": {"steps": steps}}
        request(base, f"/api/jobs/{job}/message", token,
                json.dumps(body, ensure_ascii=False).encode("utf-8"))
        state = wait_job(base, token, job)
        draft_id = state.get("latest_feature_candidate")
        draft = (state.get("feature_candidates") or {}).get(draft_id)
        if (state["status"] != "ready" or not draft or not draft.get("draft") or
                draft.get("completion_mode") != "model-interrupted-draft" or
                draft["acceptance"]["status"] != "behavior-verified" or
                state.get("last_feature_draft") != draft_id):
            raise RuntimeError("Interrupted signed build was not published as a verified draft")
        downloaded = out / "draft.apk"
        downloaded.write_bytes(request(base, f"/api/jobs/{job}/feature-candidates/{draft_id}", token))
        if sha(downloaded) != draft["sha256"]:
            raise RuntimeError("Draft download hash mismatch")
        receipt["draft"] = {"id": draft_id, "sha256": sha(downloaded),
                            "acceptance": draft["acceptance"]["status"],
                            "completion_mode": draft["completion_mode"]}
        followup = {**body, "text": "请继续核查并完成上一轮草稿。", "reuse_feedback": True}
        request(base, f"/api/jobs/{job}/message", token,
                json.dumps(followup, ensure_ascii=False).encode("utf-8"))
        state = wait_job(base, token, job)
        final_id = state.get("latest_feature_candidate")
        final = (state.get("feature_candidates") or {}).get(final_id)
        if (state["status"] != "ready" or not final or final_id == draft_id or
                final.get("draft") or final["acceptance"]["status"] != "behavior-verified"):
            raise RuntimeError("Interrupted draft did not resume into a verified candidate")
        downloaded = out / "candidate.apk"
        downloaded.write_bytes(request(base, f"/api/jobs/{job}/feature-candidates/{final_id}", token))
        if sha(downloaded) != final["sha256"]:
            raise RuntimeError("Final download hash mismatch")
        receipt["candidate"] = {"id": final_id, "sha256": sha(downloaded),
                                "acceptance": final["acceptance"]["status"]}
        receipt["stub_tools"] = DropAfterBuild.sequence
        if not DropAfterBuild.dropped or DropAfterBuild.error or DropAfterBuild.sequence != [
                "read_text", "replace_text", "build_apk", "finish"]:
            raise RuntimeError("The scripted interruption sequence changed")
        print(json.dumps(receipt, ensure_ascii=False), flush=True)
    finally:
        receipt["stub_error"] = DropAfterBuild.error
        (out / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
        server.shutdown()
        server.server_close()
        process.terminate()
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=10)
        stop_owned_emulator()


if __name__ == "__main__":
    main()
