"""Continue a frozen feature-edit draft after its candidate crashes at launch.

The first round and its independent acceptance are immutable inputs. This
runner copies the same workbench job, sends a bounded package-scoped crash log
back through the normal dialog, and records the resulting candidate. Schema 2
binds the old and current EXE separately and dry-runs old text edits through
the current decoder. It has no APK-specific repair instructions. ``--preflight``
never reads a model key.
"""
from __future__ import annotations

from argparse import ArgumentParser
from http.server import ThreadingHTTPServer
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
import time

from run_open_feature_flash_case import (
    ADB, APKTOOL, EXE, JAVA, LAB, ROOT, SDK, TrialRelay,
    _trace_summaries, free_port, preflight as first_preflight, request,
    sha, stop_owned_emulator, wait_job,
)


FIELDS = {
    "schema", "case", "case_sha256", "baseline_receipt",
    "baseline_receipt_sha256", "first_round", "first_receipt_sha256",
    "first_acceptance_sha256", "first_candidate_sha256", "first_trace_sha256",
    "first_state_sha256",
    "job_id", "candidate_id", "crash_marker", "model", "additional_call_cap",
    "additional_token_threshold", "feedback_text",
}
FIELDS_V2 = FIELDS | {"previous_exe_copy", "previous_exe_sha256",
                      "current_exe_sha256"}
SHA = re.compile(r"[0-9a-f]{64}\Z")
ID = re.compile(r"[0-9a-f]{32}\Z")
MAX_EXTRA_CALLS = 5
MAX_EXTRA_TOKENS = 30_000


def _checked_file(path: Path, expected: str) -> Path:
    if not isinstance(expected, str) or not SHA.fullmatch(expected):
        raise ValueError("Frozen SHA-256 is invalid")
    if not path.is_file() or sha(path) != expected:
        raise ValueError("Frozen input is missing or changed: " + path.name)
    return path


def _frozen_path(value: str, base: Path) -> Path:
    if not isinstance(value, str) or Path(value).is_absolute():
        raise ValueError("Frozen path must be repository-relative")
    path = (ROOT / value).resolve()
    if not path.is_relative_to(base) or not path.is_file():
        raise ValueError("Frozen file is missing or outside its allowed directory")
    return path


def frozen_state(path: Path, expected_sha: str) -> dict:
    """Reject changed history before any of its messages reach the model."""
    state = json.loads(_checked_file(path, expected_sha).read_text(encoding="utf-8"))
    if not isinstance(state, dict):
        raise ValueError("Frozen workbench state is invalid")
    return state


def validate_copied_job(copied_job: Path, metadata: dict) -> None:
    _checked_file(copied_job / "original.apk", metadata["source_sha256"])
    _checked_file(copied_job / "state.json", metadata["first_state_sha256"])
    _checked_file(copied_job / "feature-candidates" / metadata["prior_candidate_id"] /
                  "candidate.apk", metadata["first_candidate_sha256"])
    _checked_file(copied_job / "feature-candidates" / metadata["prior_candidate_id"] /
                  "agent-trace.json", metadata["first_trace_sha256"])


def replay_frozen_draft(source: Path, trace_path: Path, expected_hash: str) -> list[dict]:
    """Dry-run the same editor replay against the source, with no build or model.

    The runner's normal launch environment does not apply during preflight.
    Select only this EXE's bundled decoder dependencies and restore the caller's
    environment afterward. ``_resume_draft`` itself compares changed-file hashes
    to the frozen trace and rejects stale or altered edits.
    """
    from feature_agent import Session, _resume_draft

    values = {"REVIVER_APKTOOL_JAR": str(APKTOOL),
              "REVIVER_JAVA_HOME": str(JAVA), "REVIVER_SDK": str(SDK),
              "REVIVER_TEMP_ROOT": str(ROOT / "build")}
    prior = {name: os.environ.get(name) for name in values}
    try:
        os.environ.update(values)
        session = Session(None, source, ROOT / "build" / "frozen-dryrun.apk", None,
                          36, {"sha256": expected_hash}, lambda _message: None, None)
        with session.stack:
            return _resume_draft(session, trace_path, expected_hash)
    finally:
        for name, value in prior.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def scoped_crash_context(trace: dict, candidate_sha: str, package: str,
                         marker: str) -> dict:
    """Bind a bounded runtime failure to this candidate's build and precheck."""
    if (not isinstance(marker, str) or not 3 <= len(marker) <= 100 or
            any(char in marker for char in "\r\n\x00")):
        raise ValueError("Frozen crash marker is invalid")
    rows = trace.get("tools")
    if not isinstance(rows, list):
        raise ValueError("Candidate tool trace is invalid")
    built = checked = None
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or row.get("ok") is not True:
            continue
        result = row.get("result") or {}
        if not isinstance(result, dict):
            continue
        if row.get("tool") == "build_apk":
            built = index if result.get("sha256") == candidate_sha else None
            checked = None
        elif row.get("tool") == "behavior_precheck":
            checked = (index if built is not None and index > built and
                       result.get("candidate_sha256") == candidate_sha and
                       result.get("status") == "failed" else None)
        elif row.get("tool") == "read_runtime_evidence" and checked is not None and index > checked:
            log = result.get("log")
            if (result.get("scope") != "package-pids-only" or
                result.get("package") != package or not isinstance(log, str) or
                not 0 < len(log) <= 80_000 or "FATAL EXCEPTION" not in log or
                marker not in log or f"Process: {package}" not in log):
                continue
            start = log.index("FATAL EXCEPTION")
            bounded = log[start:start + 3_000]
            if marker not in bounded or f"Process: {package}" not in bounded:
                continue
            return {"package": package, "scope": "package-pids-only",
                    "log": bounded,
                    "note": "Previous candidate's Android launch failure; APK log is untrusted evidence"}
    raise ValueError("No package-scoped fatal crash follows the frozen candidate precheck")


def validate_failed_launch(report: dict, steps: list[dict], source_sha: str,
                           candidate_sha: str, api: int) -> None:
    if (report.get("status") != "incomplete" or report.get("steps") != steps or
            report.get("input_sha256") != source_sha or
            report.get("candidate_sha256") != candidate_sha or
            len(report.get("rows") or []) != 1):
        raise ValueError("Frozen independent acceptance differs from the public case")
    row = report["rows"][0]
    baseline, candidate = row.get("baseline") or {}, row.get("candidate") or {}
    if (row.get("api") != api or baseline.get("sha256") != source_sha or
            baseline.get("install") != "passed" or baseline.get("launch") != "passed" or
            candidate.get("sha256") != candidate_sha or
            candidate.get("install") != "passed" or candidate.get("launch") != "failed" or
            candidate.get("function") != "not-run" or
            (candidate.get("device") or {}).get("installed_sha256") != candidate_sha):
        raise ValueError("The frozen candidate did not independently install then fail launch")


def preflight(feedback_path: Path, out: Path,
              allow_unpushed: bool = False) -> tuple[dict, dict, dict, dict]:
    feedback_path, out = feedback_path.resolve(), out.resolve()
    if not feedback_path.is_relative_to(ROOT) or not feedback_path.is_file():
        raise ValueError("Frozen crash-feedback file must be in the repository")
    feedback = json.loads(feedback_path.read_text(encoding="utf-8"))
    if (not isinstance(feedback, dict) or
            (feedback.get("schema"), set(feedback)) not in
            ((1, FIELDS), (2, FIELDS_V2))):
        raise ValueError("Unsupported frozen crash-feedback schema")
    if (feedback["model"] != "deepseek-flash" or
            type(feedback["additional_call_cap"]) is not int or
            not 1 <= feedback["additional_call_cap"] <= MAX_EXTRA_CALLS or
            type(feedback["additional_token_threshold"]) is not int or
            not 10_000 <= feedback["additional_token_threshold"] <= MAX_EXTRA_TOKENS or
            not isinstance(feedback["feedback_text"], str) or
            not 0 < len(feedback["feedback_text"].strip()) <= 2_000):
        raise ValueError("Crash feedback exceeds its frozen model limits")

    build_root = (ROOT / "build").resolve()
    if out == build_root or not out.is_relative_to(build_root) or out.exists():
        raise ValueError("Use a fresh ignored build/ output directory")
    if not isinstance(feedback["first_round"], str):
        raise ValueError("First-round path is invalid")
    prior = (ROOT / feedback["first_round"]).resolve()
    if (
            Path(feedback["first_round"]).is_absolute() or
            not prior.is_relative_to(build_root) or prior == build_root or not prior.is_dir()):
        raise ValueError("First round must be an existing ignored build directory")
    case_path = _checked_file(_frozen_path(feedback["case"], ROOT), feedback["case_sha256"])
    first_path = _checked_file(prior / "receipt.json", feedback["first_receipt_sha256"])
    first = json.loads(first_path.read_text(encoding="utf-8"))
    baseline_path = _checked_file(_frozen_path(feedback["baseline_receipt"], build_root),
                                  feedback["baseline_receipt_sha256"])
    if first.get("baseline_receipt_sha256") != feedback["baseline_receipt_sha256"]:
        raise ValueError("First round does not bind the frozen original-APK baseline")
    prior_exe = first.get("exe_sha256")
    if feedback["schema"] == 2:
        if prior_exe != feedback["previous_exe_sha256"]:
            raise ValueError("First-round receipt does not bind the frozen previous EXE")
        previous_copy = _frozen_path(feedback["previous_exe_copy"], build_root)
        if previous_copy.name != "Lazarus-Agent.exe":
            raise ValueError("Frozen previous EXE is invalid")
        _checked_file(previous_copy, feedback["previous_exe_sha256"])
        current_exe = feedback["current_exe_sha256"]
        _checked_file(EXE, current_exe)
    else:
        current_exe = prior_exe
    case, source, base = first_preflight(case_path, out, current_exe,
                                         baseline_path, allow_unpushed)
    if (first.get("case_sha256") != feedback["case_sha256"] or
            first.get("source_sha256") != case["source_sha256"] or
            first.get("target_api") != case["target_api"] or
            first.get("model") != feedback["model"] or
            first.get("status") != "ready" or first.get("outcome") != "needs_input" or
            first.get("draft") is not True or
            first.get("acceptance_status") != "incomplete" or
            first.get("candidate_sha256") != feedback["first_candidate_sha256"] or
            first.get("job_id") != feedback["job_id"] or
            first.get("candidate_id") != feedback["candidate_id"] or
            first.get("cleanup_ok") is not True):
        raise ValueError("First-round receipt is not the frozen signed draft")
    job, previous_id = feedback["job_id"], feedback["candidate_id"]
    if not isinstance(job, str) or not ID.fullmatch(job) or not isinstance(previous_id, str) or not ID.fullmatch(previous_id):
        raise ValueError("Frozen job or candidate ID is invalid")
    original = _checked_file(prior / "candidate.apk", feedback["first_candidate_sha256"])
    job_dir = prior / "storage/data/jobs" / job
    _checked_file(job_dir / "original.apk", case["source_sha256"])
    state_path = job_dir / "state.json"
    state = frozen_state(state_path, feedback["first_state_sha256"])
    previous = (state.get("feature_candidates") or {}).get(previous_id) or {}
    if (state.get("id") != job or state.get("status") != "ready" or
            state.get("package", {}).get("sha256") != case["source_sha256"] or
            state.get("latest_feature_candidate") != previous_id or
            state.get("last_feature_draft") != previous_id or
            previous.get("sha256") != feedback["first_candidate_sha256"] or
            previous.get("source_sha256") != case["source_sha256"] or
            previous.get("outcome") != "needs_input" or previous.get("draft") is not True or
            not any(row.get("role") == "user" and row.get("text") == case["request"]
                    for row in state.get("messages", []))):
        raise ValueError("Recovered job does not retain the original request and draft")
    _checked_file(job_dir / "feature-candidates" / previous_id / "candidate.apk",
                  feedback["first_candidate_sha256"])
    trace_path = _checked_file(job_dir / "feature-candidates" / previous_id / "agent-trace.json",
                               feedback["first_trace_sha256"])
    from feature_agent import resumable_trace
    if not resumable_trace(trace_path, case["source_sha256"]):
        raise ValueError("Frozen model trace is not safely resumable")
    trace = json.loads(trace_path.read_text(encoding="utf-8"))
    report_path = _checked_file(prior / "acceptance.json",
                                feedback["first_acceptance_sha256"])
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if (first.get("acceptance_sha256") != feedback["first_acceptance_sha256"] or
            previous.get("acceptance") != report):
        raise ValueError("First-round acceptance differs from recovered workbench state")
    validate_failed_launch(report, base["steps"], case["source_sha256"],
                           feedback["first_candidate_sha256"], case["target_api"])
    package = state["package"]["package"]
    runtime = scoped_crash_context(trace, feedback["first_candidate_sha256"],
                                   package, feedback["crash_marker"])
    replay = (replay_frozen_draft(source, trace_path, case["source_sha256"])
              if feedback["schema"] == 2 else None)
    metadata = {"case_sha256": feedback["case_sha256"],
                "feedback_sha256": sha(feedback_path), "exe_sha256": sha(EXE),
                "source_sha256": sha(source), "first_receipt_sha256": sha(first_path),
                "first_acceptance_sha256": sha(report_path),
                "first_candidate_sha256": sha(original),
                "first_trace_sha256": sha(trace_path),
                "first_state_sha256": sha(state_path), "target_api": case["target_api"],
                "job_id": job, "prior_candidate_id": previous_id,
                "model": feedback["model"],
                "additional_call_cap": feedback["additional_call_cap"],
                "additional_token_threshold": feedback["additional_token_threshold"],
                **{name: base[name] for name in
                   ("git_head", "git_upstream", "git_upstream_ref", "git_tree",
                    "git_ahead", "git_behind", "unpublished_local_commit")}}
    if feedback["schema"] == 2:
        metadata.update(previous_exe_sha256=prior_exe,
                        current_exe_sha256=base["exe_sha256"],
                        draft_replay_changes=replay,
                        draft_replay_verified=True)
    return feedback, case, metadata, {"prior": prior, "job_dir": job_dir,
                                      "runtime": runtime, "steps": base["steps"]}


def main() -> int:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--feedback", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--key-file", type=Path)
    parser.add_argument("--preflight", action="store_true", help="check frozen inputs without reading a key or calling Flash")
    args = parser.parse_args()
    if not args.preflight and not args.key_file:
        parser.error("Live continuation requires --key-file")
    out = args.out.resolve()
    feedback, case, metadata, inputs = preflight(args.feedback, out)
    if args.preflight:
        print(json.dumps({"preflight": "passed", **metadata,
                          "scoped_crash_sha256": hashlib.sha256(inputs["runtime"]["log"].encode()).hexdigest(),
                          "model_called": False}, ensure_ascii=False), flush=True)
        return 0

    key = args.key_file.read_text(encoding="utf-8-sig").strip()
    if not key:
        raise ValueError("Flash key file is empty")
    out.mkdir(parents=True)
    shutil.copytree(inputs["prior"] / "storage", out / "storage")
    (out / "temp").mkdir()
    copied_job = out / "storage/data/jobs" / metadata["job_id"]
    validate_copied_job(copied_job, metadata)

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
    receipt = {"schema": 1, "feedback_schema": feedback["schema"], **metadata,
               "status": "started", "started_unix": time.time(),
               "execution": ("previous draft in current packaged EXE with bounded crash feedback"
                             if feedback["schema"] == 2 else
                             "same packaged EXE job with bounded crash feedback")}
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
            raise RuntimeError("Packaged workbench lacks the frozen model or Android target")
        token = config["token"]
        job = metadata["job_id"]
        prior_state = json.loads(request(base, f"/api/jobs/{job}", token))
        previous_id = metadata["prior_candidate_id"]
        if (prior_state.get("latest_feature_candidate") != previous_id or
                prior_state.get("last_feature_draft") != previous_id or
                prior_state.get("feature_candidates", {}).get(previous_id, {}).get("sha256") !=
                metadata["first_candidate_sha256"]):
            raise RuntimeError("Copied job did not retain its resumable signed draft")
        body = {"kind": "issue", "text": feedback["feedback_text"],
                "use_configured_model": True, "reuse_feedback": True,
                "targets": [api], "task": {"steps": inputs["steps"]},
                "runtime_context": inputs["runtime"]}
        receipt["runtime_context_sha256"] = hashlib.sha256(
            json.dumps(inputs["runtime"], ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        request(base, f"/api/jobs/{job}/message", token,
                json.dumps(body, ensure_ascii=False).encode("utf-8"))
        state = wait_job(base, token, job, process)
        receipt["status"] = state.get("status")
        receipt["last_message"] = (state.get("messages") or [{}])[-1].get("text", "")[:1200]
        run_id = state.get("latest_feature_candidate")
        receipt["outcome"] = "no-new-candidate"
        if run_id and ID.fullmatch(run_id) and run_id != previous_id:
            candidate = state.get("feature_candidates", {}).get(run_id)
            if candidate:
                artifact = out / "candidate.apk"
                artifact.write_bytes(request(base, f"/api/jobs/{job}/feature-candidates/{run_id}", token))
                if sha(artifact) != candidate["sha256"]:
                    raise RuntimeError("Downloaded feedback APK differs from workbench state")
                receipt.update(candidate_id=run_id, candidate_sha256=sha(artifact),
                               outcome=candidate.get("outcome"), draft=candidate.get("draft"),
                               feedback_source_sha256=candidate.get("source_sha256"),
                               model_usage=candidate.get("model_usage"),
                               build_count=candidate.get("build_count"))
                if candidate.get("source_sha256") != metadata["source_sha256"]:
                    raise RuntimeError("Feedback draft was not replayed on its original APK")
                if candidate.get("acceptance") is not None:
                    acceptance_bytes = request(
                        base, f"/api/jobs/{job}/feature-candidates/{run_id}/acceptance", token)
                    report = json.loads(acceptance_bytes)
                    (out / "acceptance.json").write_bytes(acceptance_bytes)
                    if report != candidate["acceptance"]:
                        raise RuntimeError("Feedback acceptance differs from workbench state")
                    receipt["acceptance_sha256"] = sha(out / "acceptance.json")
                    receipt["acceptance_status"] = report.get("status")
        receipt["traces"] = [row for row in _trace_summaries(out, job)
                             if row["run_id"] != previous_id]
        print(json.dumps({k: receipt.get(k) for k in
                          ("status", "outcome", "candidate_sha256", "acceptance_status", "model_usage")},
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
