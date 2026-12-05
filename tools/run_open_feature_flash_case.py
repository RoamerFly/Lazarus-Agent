"""Run a frozen, bounded Flash feature-edit case through the packaged workbench.

The case supplies the APK, request, and independent UI assertions. This runner
contains no APK-specific edit instructions. Raw traces and APKs stay in an
ignored build directory; the model key is held only by a local relay.
"""
from __future__ import annotations

from argparse import ArgumentParser
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent_acceptance import parse_steps
from tools.verify_behavior_precheck import failure_step
from tools.verify_exe_agent_stub import ADB, EXE, free_port, request, sha, stop_owned_emulator
from tools.verify_exe_sensor_persistence_flash import FlashRelay


# Keep trial AVD state separate from older run directories, which may be
# archived after their receipts are frozen.
LAB = ROOT / "build/f01-private-lab"
SDK = ROOT / "dist/env/android-sdk"
JAVA = ROOT / "dist/env/jre"
APKTOOL = ROOT / "dist/env/apktool/apktool_2.12.1.jar"
SHA256 = re.compile(r"[0-9a-f]{64}")
FROZEN_CASE_FIELDS = {"schema", "target_api", "source", "source_sha256", "model",
                      "max_model_calls", "model_token_cap", "request", "baseline_steps", "steps"}


class TrialRelay(FlashRelay):
    """Count outbound attempts as well as successful Flash responses."""

    attempts = 0
    attempt_lock = threading.Lock()

    def do_POST(self):
        cls = type(self)
        if self.path == "/chat/completions":
            with cls.attempt_lock:
                if cls.attempts >= cls.call_cap:
                    self.send_error(429, "Frozen Flash trial call cap reached")
                    return
                cls.attempts += 1
        super().do_POST()


def _steps(rows: object) -> list[dict]:
    if not isinstance(rows, list):
        raise ValueError("Case steps must be a list")
    normalized = []
    for row in rows:
        if not isinstance(row, list) or len(row) not in (1, 2):
            raise ValueError("Case steps must be [action] or [action, value]")
        normalized.append({"action": row[0], **({"value": row[1]} if len(row) == 2 else {})})
    return parse_steps({"steps": normalized})


def supported_case_schema(case: object) -> bool:
    return (isinstance(case, dict) and case.get("schema") == 1 and
            set(case) in (FROZEN_CASE_FIELDS,
                          FROZEN_CASE_FIELDS | {"expected_failure_step"}))


def git_provenance(repository: Path, allow_unpushed: bool = False) -> dict:
    """Freeze a clean commit, optionally ahead of its cached tracking ref.

    This never contacts the remote. Local-frozen mode only accepts commits
    strictly ahead of the cached upstream, not a behind or divergent branch.
    """
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=repository).strip():
        raise RuntimeError("Commit the frozen case and runner before testing")

    def git(*arguments: str) -> str:
        return subprocess.check_output(["git", *arguments], cwd=repository,
                                       text=True, stderr=subprocess.PIPE).strip()

    head = git("rev-parse", "HEAD")
    upstream_ref = git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
    upstream = git("rev-parse", "@{upstream}")
    tree = git("rev-parse", "HEAD^{tree}")
    ahead = int(git("rev-list", "--count", f"{upstream}..{head}"))
    behind = int(git("rev-list", "--count", f"{head}..{upstream}"))
    if head != upstream:
        if not allow_unpushed:
            raise RuntimeError("Push the frozen case and runner before testing")
        ancestor = subprocess.run(["git", "merge-base", "--is-ancestor", upstream, head],
                                  cwd=repository, capture_output=True)
        if ancestor.returncode or behind or ahead < 1:
            raise RuntimeError("Local-frozen trial requires a strictly ahead branch")
    return {"git_head": head, "git_upstream": upstream,
            "git_upstream_ref": upstream_ref, "git_tree": tree,
            "git_ahead": ahead, "git_behind": behind,
            "unpublished_local_commit": head != upstream}


def preflight(case_path: Path, out: Path, expected_exe: str | None,
              baseline_path: Path, allow_unpushed: bool = False) -> tuple[dict, Path, dict]:
    build_root = (ROOT / "build").resolve()
    case_path, out = case_path.resolve(), out.resolve()
    if not case_path.is_file() or not case_path.is_relative_to(ROOT):
        raise ValueError("The frozen case must be a repository file")
    if not out.is_relative_to(build_root) or out == build_root or out.exists():
        raise ValueError("Use a fresh ignored build/ output directory")
    case = json.loads(case_path.read_text(encoding="utf-8"))
    if not supported_case_schema(case):
        raise ValueError("Unsupported frozen case schema")
    if case["model"] != "deepseek-flash":
        raise ValueError("Only deepseek-flash is allowed in this trial")
    if case["target_api"] not in (34, 35, 36):
        raise ValueError("Target Android API must be 34, 35, or 36")
    if not isinstance(case["request"], str) or not 0 < len(case["request"].strip()) <= 2000:
        raise ValueError("Case request must be 1 to 2000 characters")
    if type(case["max_model_calls"]) is not int or not 1 <= case["max_model_calls"] <= 12:
        raise ValueError("Flash response cap must be 1 to 12")
    if type(case["model_token_cap"]) is not int or not 10_000 <= case["model_token_cap"] <= 65_000:
        raise ValueError("Flash token cap must be 10,000 to 65,000")
    if not isinstance(case["source"], str):
        raise ValueError("Case source must be a repository-relative APK")
    source = (ROOT / case["source"]).resolve()
    if (Path(case["source"]).is_absolute() or not source.is_relative_to(ROOT)
            or source.suffix.lower() != ".apk" or not source.is_file()):
        raise ValueError("Case source must be an existing repository APK")
    if not isinstance(case["source_sha256"], str) or not SHA256.fullmatch(case["source_sha256"]):
        raise ValueError("Case source_sha256 must be a SHA-256 digest")
    if sha(source) != case["source_sha256"]:
        raise ValueError("Frozen APK hash changed")
    if (not EXE.is_file() or not ADB.is_file() or not JAVA.is_dir() or
            not APKTOOL.is_file() or not LAB.parent.is_dir() or
            (LAB.exists() and not LAB.is_dir())):
        raise RuntimeError("Packaged EXE, Android tools, Java, Apktool, or private lab is missing")
    exe_digest = sha(EXE)
    if expected_exe is not None:
        if not SHA256.fullmatch(expected_exe) or exe_digest != expected_exe:
            raise ValueError("Packaged EXE differs from the frozen digest")
    candidate_steps = _steps(case["steps"])
    expected_failure = failure_step(case, candidate_steps)
    baseline_steps = _steps(case["baseline_steps"])
    baseline_path = baseline_path.resolve()
    if not baseline_path.is_relative_to(build_root) or not baseline_path.is_file():
        raise ValueError("Baseline receipt must be an existing ignored build/ file")
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    observation = baseline.get("observation") or {}
    shot = baseline_path.parent / "baseline-final.png"
    if (baseline.get("source_sha256") != case["source_sha256"] or
            baseline.get("target_api") != case["target_api"] or
            baseline.get("model_calls") != 0 or
            baseline.get("steps") != baseline_steps or
            baseline.get("device_stopped") is not True or
            observation.get("sha256") != case["source_sha256"] or
            any(observation.get(field) != "passed" for field in ("install", "launch", "function")) or
            len(observation.get("steps") or []) != len(baseline_steps) or
            any(row.get("status") != "passed" for row in observation["steps"]) or
            not shot.is_file() or baseline.get("screenshot_sha256") != sha(shot)):
        raise ValueError("Frozen original-APK baseline is missing or incomplete")
    if "expected_failure_step" in case and (
            baseline.get("case_sha256") != sha(case_path) or
            baseline.get("expected_failure_step") != expected_failure):
        raise ValueError("Frozen baseline does not bind the case and expected failure step")
    devices = subprocess.run([str(ADB), "devices"], capture_output=True, timeout=15)
    if devices.returncode or devices.stdout.strip() != b"List of devices attached":
        raise RuntimeError("Start with no ADB devices; this trial must own its emulator")
    provenance = git_provenance(ROOT, allow_unpushed)
    metadata = {"case_sha256": sha(case_path), "exe_sha256": exe_digest,
                "baseline_receipt_sha256": sha(baseline_path),
                "source": case["source"], "source_sha256": case["source_sha256"],
                **provenance,
                "target_api": case["target_api"], "model": case["model"],
                "request": case["request"],
                "model_call_cap": case["max_model_calls"],
                "model_token_cap": case["model_token_cap"],
                "expected_failure_step": expected_failure,
                "baseline_steps": baseline_steps, "steps": candidate_steps}
    return case, source, metadata


def wait_job(base: str, token: str, job: str, process: subprocess.Popen, timeout: int = 1200) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        state = json.loads(request(base, f"/api/jobs/{job}", token))
        if state.get("status") != "running":
            return state
        if process.poll() is not None:
            raise RuntimeError("Packaged workbench exited during the trial")
        time.sleep(3)
    raise TimeoutError("Workbench Agent trial timed out")


def _trace_summaries(out: Path, job: str) -> list[dict]:
    folder = out / "storage/data/jobs" / job / "feature-candidates"
    results = []
    for trace in sorted(folder.glob("*/agent-trace.json")):
        record = json.loads(trace.read_text(encoding="utf-8"))
        results.append({"run_id": trace.parent.name, "sha256": sha(trace),
                        "model_calls": record.get("model_calls"),
                        "model_usage": record.get("model_usage"),
                        "build_count": record.get("build_count"),
                        "successful_build_count": record.get("successful_build_count")})
    return results


def main() -> int:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--baseline-receipt", type=Path, required=True,
                        help="Independent original-APK observation from the same target API")
    parser.add_argument("--expect-exe-sha", help="Frozen packaged EXE SHA-256; required for live trial")
    parser.add_argument("--key-file", type=Path, help="Local Flash key file; never copied to the EXE")
    parser.add_argument("--preflight", action="store_true", help="check all local inputs without reading a key or calling Flash")
    parser.add_argument("--allow-unpushed", action="store_true",
                        help="accept a clean committed HEAD strictly ahead of the cached upstream")
    args = parser.parse_args()
    if not args.preflight and (not args.expect_exe_sha or not args.key_file):
        parser.error("Live trial requires --expect-exe-sha and --key-file")
    out = args.out.resolve()
    case, source, metadata = preflight(args.case, out, args.expect_exe_sha,
                                       args.baseline_receipt, args.allow_unpushed)
    if args.preflight:
        print(json.dumps({"preflight": "passed", **metadata, "model_called": False}, ensure_ascii=False))
        return 0

    key = args.key_file.read_text(encoding="utf-8-sig").strip()
    if not key:
        raise ValueError("Flash key file is empty")
    LAB.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True)
    (out / "temp").mkdir()
    TrialRelay.key = key
    TrialRelay.calls = TrialRelay.tokens = TrialRelay.attempts = 0
    TrialRelay.call_cap = case["max_model_calls"]
    TrialRelay.token_cap = case["model_token_cap"]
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
               REVIVER_AGENT_MODEL_TOKEN_CAP=str(case["model_token_cap"]),
               REVIVER_PORT=str(app_port), REVIVER_PORT_STRICT="1",
               LAZARUS_STORAGE_ROOT=str(out / "storage"), LAZARUS_MIGRATE_LEGACY="0",
               REVIVER_STORAGE_ROOT=str(out / "storage"),
               REVIVER_JOBS=str(out / "storage/data/jobs"),
               REVIVER_TEMP_ROOT=str(out / "storage/temp"),
               REVIVER_SDK=str(SDK), REVIVER_APKTOOL_JAR=str(APKTOOL),
               REVIVER_LAB=str(LAB), JAVA_HOME=str(JAVA),
               TEMP=str(out / "temp"), TMP=str(out / "temp"), TMPDIR=str(out / "temp"))
    receipt = {"schema": 1, **metadata, "status": "started", "started_unix": time.time(),
               "execution": "packaged EXE workbench with bounded real Flash relay"}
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
                    raise RuntimeError("Packaged workbench did not start")
                time.sleep(.5)
        api = case["target_api"]
        if config.get("model") != "deepseek-flash" or not config.get("targets", {}).get(str(api)):
            raise RuntimeError("Packaged workbench lacks the frozen model or target Android image")
        token = config["token"]
        job = json.loads(request(base, f"/api/import/{api}", token, source.read_bytes()))["id"]
        receipt["job_id"] = job
        body = {"kind": "issue", "text": case["request"], "use_configured_model": True,
                "targets": [api], "task": {"steps": metadata["steps"]}}
        request(base, f"/api/jobs/{job}/message", token,
                json.dumps(body, ensure_ascii=False).encode("utf-8"))
        state = wait_job(base, token, job, process)
        receipt["status"] = state.get("status")
        receipt["last_message"] = (state.get("messages") or [{}])[-1].get("text", "")[:1200]
        run_id = state.get("latest_feature_candidate")
        receipt["outcome"] = "no-candidate"
        if run_id and re.fullmatch(r"[a-f0-9]{32}", run_id):
            candidate = state.get("feature_candidates", {}).get(run_id)
            if candidate:
                artifact = out / "candidate.apk"
                artifact.write_bytes(request(base, f"/api/jobs/{job}/feature-candidates/{run_id}", token))
                if sha(artifact) != candidate["sha256"]:
                    raise RuntimeError("Downloaded candidate hash differs from workbench state")
                receipt.update(candidate_id=run_id, candidate_sha256=sha(artifact),
                               outcome=candidate.get("outcome"), draft=candidate.get("draft"),
                               model_usage=candidate.get("model_usage"),
                               build_count=candidate.get("build_count"))
                if candidate.get("acceptance") is not None:
                    acceptance_bytes = request(
                        base, f"/api/jobs/{job}/feature-candidates/{run_id}/acceptance", token)
                    report = json.loads(acceptance_bytes)
                    (out / "acceptance.json").write_bytes(acceptance_bytes)
                    if report != candidate["acceptance"]:
                        raise RuntimeError("Downloaded acceptance differs from workbench state")
                    receipt["acceptance_sha256"] = sha(out / "acceptance.json")
                    receipt["acceptance_status"] = report.get("status")
        receipt["traces"] = _trace_summaries(out, job)
        print(json.dumps({k: receipt.get(k) for k in ("status", "outcome", "candidate_sha256",
                                                        "acceptance_status", "model_usage")},
                         ensure_ascii=False), flush=True)
    except (Exception, KeyboardInterrupt) as exc:
        error = True
        receipt.update(status="error", error_type=type(exc).__name__,
                       error=str(exc).replace(key, "<redacted>")[:500])
        print(json.dumps({"status": "error", "error_type": receipt["error_type"]}), flush=True)
    finally:
        if "job_id" in receipt and "traces" not in receipt:
            try:
                receipt["traces"] = _trace_summaries(out, receipt["job_id"])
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
        if "job_id" in receipt:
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
