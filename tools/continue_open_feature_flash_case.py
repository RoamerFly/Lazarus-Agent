"""Continue a frozen feature-edit job from real independent failure evidence.

This runner copies the prior workbench job into new ignored storage, sends the
frozen text, image and bounded runtime evidence to the same job, then records a
new candidate. It contains no APK-specific repair operation.
"""
from __future__ import annotations

from argparse import ArgumentParser
import base64
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
import time

from run_open_feature_flash_case import (
    ADB, APKTOOL, EXE, JAVA, LAB, ROOT, SDK, TrialRelay, _steps,
    _trace_summaries, free_port, preflight as first_preflight, request, sha,
    stop_owned_emulator, wait_job,
)


MAX_EXTRA_CALLS = 5
MAX_EXTRA_TOKENS = 30_000


def _repository_file(value: str) -> Path:
    if not isinstance(value, str) or Path(value).is_absolute():
        raise ValueError("Frozen path must be repository-relative")
    path = (ROOT / value).resolve()
    if not path.is_relative_to(ROOT) or not path.is_file():
        raise ValueError("Frozen file is missing or outside the repository")
    return path


def _frozen_file(value: str, expected: str, prior: Path) -> Path:
    path = _repository_file(value)
    if not path.is_relative_to(prior) or not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ValueError("Feedback evidence path or digest is invalid")
    if sha(path) != expected:
        raise ValueError("Frozen feedback evidence hash changed: " + path.name)
    return path


def _failed_steps(report: dict, steps: list[dict], expected_sha: str) -> list[tuple[int, dict]]:
    if (report.get("status") != "incomplete" or report.get("candidate_sha256") != expected_sha
            or report.get("steps") != steps or len(report.get("rows") or []) != 1):
        raise ValueError("Independent report does not match the frozen candidate and steps")
    row = report["rows"][0]["candidate"]
    if row.get("install") != "passed" or row.get("launch") != "passed" or row.get("function") != "failed":
        raise ValueError("The prior candidate must install and launch but fail behavior")
    observed = row.get("steps") or []
    failed = [(i, item) for i, item in enumerate(observed, 1) if item.get("status") != "passed"]
    if not failed or any(observed[i-1].get("action") != steps[i-1]["action"] or
                         observed[i-1].get("value") != steps[i-1].get("value")
                         for i in range(1, len(observed)+1)):
        raise ValueError("Independent failure sequence differs from frozen steps")
    return failed


def preflight(feedback_path: Path, out: Path,
              allow_unpushed: bool = False) -> tuple[dict, dict, dict, dict]:
    feedback_path = feedback_path.resolve()
    feedback = json.loads(feedback_path.read_text(encoding="utf-8"))
    required = {"schema", "case", "case_sha256", "first_round", "baseline_receipt",
                "first_receipt_sha256",
                "first_candidate_sha256", "first_trace_sha256", "independent_report",
                "independent_report_sha256", "feedback_observation", "feedback_observation_sha256",
                "feedback_image", "feedback_image_sha256", "model", "additional_call_cap",
                "additional_token_threshold", "feedback_text"}
    if (not feedback_path.is_relative_to(ROOT) or not isinstance(feedback, dict)
            or set(feedback) != required or feedback["schema"] != 1):
        raise ValueError("Unsupported frozen feedback schema")
    if (feedback["model"] != "deepseek-flash" or
            type(feedback["additional_call_cap"]) is not int or
            not 1 <= feedback["additional_call_cap"] <= MAX_EXTRA_CALLS or
            type(feedback["additional_token_threshold"]) is not int or
            not 10_000 <= feedback["additional_token_threshold"] <= MAX_EXTRA_TOKENS):
        raise ValueError("Feedback model or additional budget is outside the frozen limits")
    if not isinstance(feedback["feedback_text"], str) or not 0 < len(feedback["feedback_text"].strip()) <= 2000:
        raise ValueError("Frozen feedback text must be 1 to 2000 characters")
    build = (ROOT / "build").resolve()
    prior = (ROOT / feedback["first_round"]).resolve()
    if (Path(feedback["first_round"]).is_absolute() or not prior.is_relative_to(build)
            or not prior.is_dir() or prior == out.resolve()):
        raise ValueError("First-round directory must be an existing ignored build directory")
    first_receipt_path = _frozen_file(feedback["first_round"] + "/receipt.json",
                                      feedback["first_receipt_sha256"], prior)
    first = json.loads(first_receipt_path.read_text(encoding="utf-8"))
    case_path = _repository_file(feedback["case"])
    if sha(case_path) != feedback["case_sha256"]:
        raise ValueError("Frozen original case hash changed")
    baseline_path = _repository_file(feedback["baseline_receipt"])
    if sha(baseline_path) != first.get("baseline_receipt_sha256"):
        raise ValueError("Frozen original-APK baseline receipt hash changed")
    case, source, base = first_preflight(case_path, out, first.get("exe_sha256"),
                                         baseline_path, allow_unpushed)
    if (first.get("case_sha256") != feedback["case_sha256"] or
            first.get("source_sha256") != case["source_sha256"] or
            first.get("target_api") != case["target_api"] or
            first.get("model") != feedback["model"] or
            first.get("status") != "ready" or first.get("outcome") != "candidate" or
            first.get("acceptance_status") != "incomplete" or
            first.get("candidate_sha256") != feedback["first_candidate_sha256"]):
        raise ValueError("First-round receipt is not the frozen incomplete case")
    original = prior / "candidate.apk"
    if not original.is_file() or sha(original) != feedback["first_candidate_sha256"]:
        raise ValueError("First-round downloaded candidate hash changed")
    job, previous_id = first.get("job_id"), first.get("candidate_id")
    if not isinstance(job, str) or not re.fullmatch(r"[a-f0-9]{32}", job) or not isinstance(previous_id, str) or not re.fullmatch(r"[a-f0-9]{32}", previous_id):
        raise ValueError("First-round job or candidate ID is invalid")
    job_dir = prior / "storage/data/jobs" / job
    if (not job_dir.is_dir() or sha(job_dir / "original.apk") != case["source_sha256"]):
        raise ValueError("Recovered job is missing the original APK")
    state = json.loads((job_dir / "state.json").read_text(encoding="utf-8"))
    previous = state.get("feature_candidates", {}).get(previous_id)
    if (state.get("id") != job or state.get("status") != "ready" or
            state.get("package", {}).get("sha256") != case["source_sha256"] or
            state.get("latest_feature_candidate") != previous_id or
            not previous or previous.get("sha256") != feedback["first_candidate_sha256"] or
            previous.get("acceptance", {}).get("status") != "incomplete" or
            not any(m.get("role") == "user" and m.get("text") == case["request"]
                    for m in state.get("messages", []))):
        raise ValueError("Recovered workbench job differs from the frozen first round")
    trace_path = job_dir / "feature-candidates" / previous_id / "agent-trace.json"
    if not trace_path.is_file() or sha(trace_path) != feedback["first_trace_sha256"]:
        raise ValueError("First-round model trace hash changed")
    independent_path = _frozen_file(feedback["independent_report"],
                                    feedback["independent_report_sha256"], prior)
    independent = json.loads(independent_path.read_text(encoding="utf-8"))
    if independent.get("input_sha256") != case["source_sha256"]:
        raise ValueError("Independent report used a different original APK")
    failed = _failed_steps(independent, base["steps"], feedback["first_candidate_sha256"])
    observation_path = _frozen_file(feedback["feedback_observation"],
                                    feedback["feedback_observation_sha256"], prior)
    observation = json.loads(observation_path.read_text(encoding="utf-8"))
    if (observation.get("candidate_sha256") != feedback["first_candidate_sha256"] or
            observation.get("target_api") != case["target_api"] or
            observation.get("model_calls") != 0):
        raise ValueError("Device feedback is not an independent observation of this candidate")
    observed = observation.get("observation", {})
    if (observed.get("sha256") != feedback["first_candidate_sha256"] or
            observed.get("install") != "passed" or observed.get("launch") != "passed" or
            observed.get("function") != "failed" or
            not any(i <= len(observed.get("steps") or []) and
                    observed["steps"][i-1].get("status") != "passed" and
                    observed["steps"][i-1].get("action") == row.get("action") and
                    observed["steps"][i-1].get("value") == row.get("value")
                    for i, row in failed)):
        raise ValueError("Screenshot observation does not show the same failed step")
    image_path = _frozen_file(feedback["feedback_image"], feedback["feedback_image_sha256"], prior)
    image = image_path.read_bytes()
    if (not image.startswith(b"\xff\xd8\xff") or len(image) > 3_000_000 or
            observation.get("screenshot_sha256") != sha(image_path)):
        raise ValueError("Frozen feedback screenshot is invalid")
    runtime = observation.get("runtime", {})
    if (runtime.get("scope") != "package-pids-only" or
            runtime.get("package") != state["package"]["package"] or
            not isinstance(runtime.get("log"), str)):
        raise ValueError("Feedback runtime log is not scoped to the APK")
    metadata = {"case_sha256": feedback["case_sha256"],
                "feedback_sha256": sha(feedback_path), "exe_sha256": sha(EXE),
                "source_sha256": sha(source), "first_receipt_sha256": sha(first_receipt_path),
                "first_candidate_sha256": sha(original),
                "first_trace_sha256": sha(trace_path),
                "independent_report_sha256": sha(independent_path),
                "feedback_observation_sha256": sha(observation_path),
                "feedback_image_sha256": sha(image_path),
                "target_api": case["target_api"], "job_id": job,
                "prior_candidate_id": previous_id,
                "failed_steps": [{"index": i, "action": row.get("action"),
                                  "value": row.get("value")} for i, row in failed],
                "model": feedback["model"],
                "additional_call_cap": feedback["additional_call_cap"],
                "additional_token_threshold": feedback["additional_token_threshold"],
                **{name: base[name] for name in
                   ("git_head", "git_upstream", "git_upstream_ref", "git_tree",
                    "git_ahead", "git_behind", "unpublished_local_commit")}}
    return feedback, case, metadata, {"prior": prior, "job_dir": job_dir,
                                      "image": image, "runtime": runtime,
                                      "source": source, "steps": base["steps"]}


def main() -> int:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--feedback", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--key-file", type=Path)
    parser.add_argument("--preflight", action="store_true", help="validate frozen evidence without reading a key or calling Flash")
    parser.add_argument("--allow-unpushed", action="store_true",
                        help="accept a clean committed HEAD strictly ahead of the cached upstream")
    args = parser.parse_args()
    if not args.preflight and not args.key_file:
        parser.error("Live continuation requires --key-file")
    out = args.out.resolve()
    feedback, case, metadata, inputs = preflight(args.feedback, out, args.allow_unpushed)
    if args.preflight:
        print(json.dumps({"preflight": "passed", **metadata, "model_called": False}, ensure_ascii=False))
        return 0
    key = args.key_file.read_text(encoding="utf-8-sig").strip()
    if not key:
        raise ValueError("Flash key file is empty")
    out.mkdir(parents=True)
    shutil.copytree(inputs["prior"] / "storage", out / "storage")
    (out / "temp").mkdir()
    copied_job = out / "storage/data/jobs" / metadata["job_id"]
    if (sha(copied_job / "original.apk") != metadata["source_sha256"] or
            sha(copied_job / "feature-candidates" / metadata["prior_candidate_id"] /
                "agent-trace.json") != metadata["first_trace_sha256"]):
        raise RuntimeError("Copied job differs from the frozen source and trace")
    TrialRelay.key = key
    TrialRelay.calls = TrialRelay.tokens = TrialRelay.attempts = 0
    TrialRelay.call_cap = feedback["additional_call_cap"]
    TrialRelay.token_cap = feedback["additional_token_threshold"]
    TrialRelay.usage = []
    TrialRelay.error = None
    model_port, app_port = free_port(), free_port()
    while model_port == app_port:
        app_port = free_port()
    server = ThreadingHTTPServer(("127.0.0.1", model_port), TrialRelay)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = os.environ.copy()
    for name in list(env):
        if name.startswith(("REVIVER_MODEL", "LAZARUS_")) or name in {
                "REVIVER_JOBS", "REVIVER_STORAGE_ROOT", "REVIVER_TEMP_ROOT"}:
            env.pop(name)
    env.update(REVIVER_MODEL_URL=f"http://127.0.0.1:{model_port}",
               REVIVER_MODEL="deepseek-flash", REVIVER_MODEL_KEY="",
               REVIVER_AGENT_MODEL_TOKEN_CAP=str(feedback["additional_token_threshold"]),
               REVIVER_PORT=str(app_port), REVIVER_PORT_STRICT="1",
               LAZARUS_STORAGE_ROOT=str(out / "storage"), LAZARUS_MIGRATE_LEGACY="0",
               REVIVER_STORAGE_ROOT=str(out / "storage"),
               REVIVER_JOBS=str(out / "storage/data/jobs"),
               REVIVER_TEMP_ROOT=str(out / "storage/temp"),
               REVIVER_SDK=str(SDK), REVIVER_APKTOOL_JAR=str(APKTOOL),
               REVIVER_LAB=str(LAB), JAVA_HOME=str(JAVA),
               TEMP=str(out / "temp"), TMP=str(out / "temp"), TMPDIR=str(out / "temp"))
    receipt = {"schema": 1, **metadata, "status": "started", "started_unix": time.time(),
               "execution": "same packaged EXE job with bounded Flash feedback"}
    log = (out / "exe-launch.log").open("wb")
    process = None
    error = False
    try:
        process = subprocess.Popen([str(EXE)], cwd=EXE.parent, env=env,
                                   stdin=subprocess.DEVNULL, stdout=log,
                                   stderr=subprocess.STDOUT,
                                   creationflags=subprocess.CREATE_NO_WINDOW)
        base = f"http://127.0.0.1:{app_port}"
        deadline = time.monotonic() + 90
        while True:
            try:
                config = json.loads(request(base, "/api/config"))
                break
            except (OSError, ValueError):
                if process.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("Packaged workbench did not restart")
                time.sleep(.5)
        api = case["target_api"]
        if config.get("model") != "deepseek-flash" or not config.get("targets", {}).get(str(api)):
            raise RuntimeError("Packaged workbench lacks the frozen Flash model or Android target")
        token = config["token"]
        job = metadata["job_id"]
        prior_state = json.loads(request(base, f"/api/jobs/{job}", token))
        previous_id = metadata["prior_candidate_id"]
        if (prior_state.get("latest_feature_candidate") != previous_id or
                prior_state.get("feature_candidates", {}).get(previous_id, {}).get("sha256") !=
                metadata["first_candidate_sha256"]):
            raise RuntimeError("Copied job did not retain its failed first candidate")
        runtime = inputs["runtime"]
        runtime_context = {"package": runtime["package"], "scope": runtime["scope"],
                           "log": runtime["log"][-3000:],
                           "note": "Independent Android device observation after failed step"}
        attachment = "data:image/jpeg;base64," + base64.b64encode(inputs["image"]).decode("ascii")
        body = {"kind": "issue", "text": feedback["feedback_text"],
                "attachment": attachment, "use_configured_model": True,
                "reuse_feedback": True, "targets": [api],
                "task": {"steps": inputs["steps"]},
                "runtime_context": runtime_context}
        receipt["runtime_context_sha256"] = __import__("hashlib").sha256(
            json.dumps(runtime_context, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
        request(base, f"/api/jobs/{job}/message", token,
                json.dumps(body, ensure_ascii=False).encode("utf-8"))
        state = wait_job(base, token, job, process)
        receipt["status"] = state.get("status")
        receipt["last_message"] = (state.get("messages") or [{}])[-1].get("text", "")[:1200]
        run_id = state.get("latest_feature_candidate")
        receipt["outcome"] = "no-new-candidate"
        if run_id and re.fullmatch(r"[a-f0-9]{32}", run_id) and run_id != previous_id:
            candidate = state.get("feature_candidates", {}).get(run_id)
            if candidate:
                artifact = out / "candidate.apk"
                artifact.write_bytes(request(base, f"/api/jobs/{job}/feature-candidates/{run_id}", token))
                if sha(artifact) != candidate["sha256"]:
                    raise RuntimeError("Downloaded feedback candidate hash differs from job state")
                receipt.update(candidate_id=run_id, candidate_sha256=sha(artifact),
                               outcome=candidate.get("outcome"), draft=candidate.get("draft"),
                               source_candidate_sha256=candidate.get("source_sha256"),
                               model_usage=candidate.get("model_usage"),
                               build_count=candidate.get("build_count"))
                if candidate.get("source_sha256") != metadata["first_candidate_sha256"]:
                    raise RuntimeError("Feedback candidate was not based on the failed first candidate")
                if candidate.get("acceptance") is not None:
                    acceptance_bytes = request(
                        base, f"/api/jobs/{job}/feature-candidates/{run_id}/acceptance", token)
                    report = json.loads(acceptance_bytes)
                    (out / "acceptance.json").write_bytes(acceptance_bytes)
                    if report != candidate["acceptance"]:
                        raise RuntimeError("Feedback acceptance differs from job state")
                    receipt["acceptance_sha256"] = sha(out / "acceptance.json")
                    receipt["acceptance_status"] = report.get("status")
        receipt["traces"] = [row for row in _trace_summaries(out, job)
                             if row["run_id"] != previous_id]
        print(json.dumps({k: receipt.get(k) for k in ("status", "outcome", "candidate_sha256",
                                                        "acceptance_status", "model_usage")},
                         ensure_ascii=False), flush=True)
    except (Exception, KeyboardInterrupt) as exc:
        error = True
        receipt.update(status="error", error_type=type(exc).__name__,
                       error=str(exc).replace(key, "<redacted>")[:500])
        print(json.dumps({"status": "error", "error_type": receipt["error_type"]}), flush=True)
    finally:
        if "traces" not in receipt:
            try:
                receipt["traces"] = [row for row in _trace_summaries(out, metadata["job_id"])
                                     if row["run_id"] != metadata["prior_candidate_id"]]
            except (OSError, ValueError) as exc:
                receipt["trace_read_error"] = type(exc).__name__
        receipt["relay"] = {"attempts": TrialRelay.attempts, "calls": TrialRelay.calls,
                            "tokens": TrialRelay.tokens, "usage": TrialRelay.usage,
                            "error": (TrialRelay.error or "").replace(key, "<redacted>")}
        receipt["duration_seconds"] = round(time.time() - receipt["started_unix"], 1)
        cleanup = {}
        try:
            server.shutdown()
            server.server_close()
            cleanup["relay_closed"] = True
        except (OSError, RuntimeError) as exc:
            cleanup["relay_error"] = type(exc).__name__
        if process is not None:
            try:
                if process.poll() is None:
                    stopped = subprocess.run(
                        ["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                        capture_output=True, timeout=20,
                        creationflags=subprocess.CREATE_NO_WINDOW)
                    cleanup["taskkill_exit"] = stopped.returncode
                process.wait(timeout=15)
            except (OSError, subprocess.TimeoutExpired) as exc:
                cleanup["exe_error"] = type(exc).__name__
            cleanup["exe_cleared"] = process.poll() is not None
        log.close()
        try:
            stop_owned_emulator()
        except (OSError, subprocess.TimeoutExpired) as exc:
            cleanup["emulator_error"] = type(exc).__name__
        try:
            cleanup["adb_clear"] = False
            for _ in range(20):
                devices = subprocess.run([str(ADB), "devices"], capture_output=True, timeout=15)
                if devices.returncode == 0 and devices.stdout.strip() == b"List of devices attached":
                    cleanup["adb_clear"] = True
                    break
                time.sleep(.5)
        except (OSError, subprocess.TimeoutExpired) as exc:
            cleanup["adb_error"] = type(exc).__name__
        receipt["cleanup"] = cleanup
        receipt["workbench_acceptance_passed"] = bool(
            receipt.get("outcome") == "candidate" and
            receipt.get("acceptance_status") == "behavior-verified" and
            receipt.get("candidate_sha256") and not receipt.get("draft"))
        receipt["cleanup_ok"] = bool(cleanup.get("relay_closed") and
                                     cleanup.get("exe_cleared") and cleanup.get("adb_clear"))
        TrialRelay.key = ""
        key = ""
        (out / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    return 0 if not error and receipt["workbench_acceptance_passed"] and receipt["cleanup_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
