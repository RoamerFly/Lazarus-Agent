"""Evidence gates for bounded, same-job Flash crash continuation."""
from __future__ import annotations

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import continue_open_feature_crash_flash_case as runner


SHA = "a" * 64
PACKAGE = "example.offline"
LOG = ("FATAL EXCEPTION: main\nProcess: example.offline, PID: 12\n"
       "java.lang.VerifyError: Verifier rejected class example.offline.Main\n"
       + " at example.offline.Main.onCreate(Main.java:10)\n" * 60)


def trace(log=LOG, *, build_hash=SHA, precheck_hash=SHA, scope="package-pids-only",
          package=PACKAGE):
    return {"tools": [
        {"tool": "build_apk", "ok": True, "result": {"sha256": build_hash}},
        {"tool": "behavior_precheck", "ok": True,
         "result": {"candidate_sha256": precheck_hash, "status": "failed"}},
        {"tool": "read_runtime_evidence", "ok": True,
         "result": {"scope": scope, "package": package, "log": log}},
    ]}


def report(*, launch="failed", install="passed", function="not-run"):
    steps = [{"action": "expect", "value": "Offline list"}]
    return ({"status": "incomplete", "steps": steps,
             "input_sha256": "b" * 64, "candidate_sha256": SHA,
             "rows": [{"api": 36,
                       "baseline": {"sha256": "b" * 64, "install": "passed",
                                    "launch": "passed"},
                       "candidate": {"sha256": SHA, "install": install,
                                     "launch": launch, "function": function,
                                     "device": {"installed_sha256": SHA}}}]}, steps)


class CrashEvidenceTests(unittest.TestCase):
    def frozen_fixture(self, root, *, schema=2):
        build = root / "build"
        prior = build / "first"
        job = "1" * 32
        candidate = "2" * 32
        job_dir = prior / "storage/data/jobs" / job
        trace_dir = job_dir / "feature-candidates" / candidate
        trace_dir.mkdir(parents=True)
        old_exe = build / "v59/Lazarus-Agent.exe"
        old_exe.parent.mkdir()
        old_exe.write_bytes(b"old exe")
        current_exe = root / "dist/Lazarus-Agent.exe"
        current_exe.parent.mkdir()
        current_exe.write_bytes(b"new exe")
        source = root / "fixtures/source.apk"
        source.parent.mkdir()
        source.write_bytes(b"source")
        (job_dir / "original.apk").write_bytes(source.read_bytes())
        built = prior / "candidate.apk"
        built.write_bytes(b"candidate")
        (trace_dir / "candidate.apk").write_bytes(built.read_bytes())
        app_package = "example.offline"
        crash_log = ("FATAL EXCEPTION: main\nProcess: example.offline, PID: 12\n"
                     "java.lang.VerifyError: rejected\n")
        tool_trace = {"source_sha256": runner.sha(source), "tools": [
            {"tool": "read_text", "ok": True, "arguments": {"path": "smali/example.smali"}},
            {"tool": "build_apk", "ok": True,
             "result": {"sha256": runner.sha(built)}},
            {"tool": "behavior_precheck", "ok": True,
             "result": {"candidate_sha256": runner.sha(built), "status": "failed"}},
            {"tool": "read_runtime_evidence", "ok": True,
             "result": {"scope": "package-pids-only", "package": app_package,
                        "log": crash_log}},
        ]}
        trace_path = trace_dir / "agent-trace.json"
        trace_path.write_text(json.dumps(tool_trace), encoding="utf-8")
        steps = [{"action": "expect", "value": "Offline list"}]
        report = {"status": "incomplete", "steps": steps,
                  "input_sha256": runner.sha(source),
                  "candidate_sha256": runner.sha(built),
                  "rows": [{"api": 36,
                            "baseline": {"sha256": runner.sha(source),
                                         "install": "passed", "launch": "passed"},
                            "candidate": {"sha256": runner.sha(built),
                                          "install": "passed", "launch": "failed",
                                          "function": "not-run",
                                          "device": {"installed_sha256": runner.sha(built)}}}]}
        report_path = prior / "acceptance.json"
        report_path.write_text(json.dumps(report), encoding="utf-8")
        request = "Keep state after cold start"
        case = {"source_sha256": runner.sha(source), "target_api": 36, "request": request}
        case_path = root / "tools/case.json"
        case_path.parent.mkdir()
        case_path.write_text(json.dumps(case), encoding="utf-8")
        baseline = build / "baseline.json"
        baseline.write_text("{}", encoding="utf-8")
        prior_state = {"id": job, "status": "ready",
                       "package": {"sha256": runner.sha(source), "package": app_package},
                       "latest_feature_candidate": candidate, "last_feature_draft": candidate,
                       "feature_candidates": {candidate: {
                           "sha256": runner.sha(built), "source_sha256": runner.sha(source),
                           "outcome": "needs_input", "draft": True, "acceptance": report}},
                       "messages": [{"role": "user", "text": request}]}
        state = job_dir / "state.json"
        state.write_text(json.dumps(prior_state), encoding="utf-8")
        first = {"baseline_receipt_sha256": runner.sha(baseline),
                 "exe_sha256": runner.sha(old_exe), "case_sha256": runner.sha(case_path),
                 "source_sha256": runner.sha(source), "target_api": 36,
                 "model": "deepseek-flash", "status": "ready", "outcome": "needs_input",
                 "draft": True, "acceptance_status": "incomplete",
                 "candidate_sha256": runner.sha(built), "job_id": job,
                 "candidate_id": candidate, "cleanup_ok": True,
                 "acceptance_sha256": runner.sha(report_path)}
        first_path = prior / "receipt.json"
        first_path.write_text(json.dumps(first), encoding="utf-8")
        feedback = {"schema": schema, "case": "tools/case.json",
                    "case_sha256": runner.sha(case_path),
                    "baseline_receipt": "build/baseline.json",
                    "baseline_receipt_sha256": runner.sha(baseline),
                    "first_round": "build/first",
                    "first_receipt_sha256": runner.sha(first_path),
                    "first_acceptance_sha256": runner.sha(report_path),
                    "first_candidate_sha256": runner.sha(built),
                    "first_trace_sha256": runner.sha(trace_path),
                    "first_state_sha256": runner.sha(state),
                    "job_id": job, "candidate_id": candidate,
                    "crash_marker": "java.lang.VerifyError", "model": "deepseek-flash",
                    "additional_call_cap": 5, "additional_token_threshold": 30000,
                    "feedback_text": "Please continue repair"}
        if schema == 2:
            feedback.update(previous_exe_copy="build/v59/Lazarus-Agent.exe",
                            previous_exe_sha256=runner.sha(old_exe),
                            current_exe_sha256=runner.sha(current_exe))
        feedback_path = root / "tools/feedback.json"
        feedback_path.write_text(json.dumps(feedback), encoding="utf-8")
        base = {"exe_sha256": runner.sha(current_exe), "steps": steps,
                "git_head": "3" * 40, "git_upstream": "3" * 40,
                "git_upstream_ref": "origin/main", "git_tree": "4" * 40,
                "git_ahead": 0, "git_behind": 0, "unpublished_local_commit": False}
        return feedback_path, feedback, case, source, baseline, base

    def test_cross_version_preflight_checks_both_exes_and_replays_draft(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            feedback_path, feedback, case, source, baseline, base = self.frozen_fixture(root)
            def first(case_file, out, expected_exe, baseline_file, allow_unpushed):
                self.assertEqual((case_file, baseline_file, expected_exe),
                                 (root / "tools/case.json", baseline,
                                  feedback["current_exe_sha256"]))
                return case, source, base
            with (patch.object(runner, "ROOT", root),
                  patch.object(runner, "EXE", root / "dist/Lazarus-Agent.exe"),
                  patch.object(runner, "first_preflight", side_effect=first),
                  patch.object(runner, "replay_frozen_draft", return_value=[
                      {"path": "smali/example.smali", "after_sha256": SHA}]) as replay):
                _, _, metadata, _ = runner.preflight(feedback_path, root / "build/new")
            replay.assert_called_once()
            self.assertEqual(metadata["previous_exe_sha256"],
                             feedback["previous_exe_sha256"])
            self.assertEqual(metadata["current_exe_sha256"],
                             feedback["current_exe_sha256"])
            self.assertTrue(metadata["draft_replay_verified"])

    def test_cross_version_rejects_changed_previous_exe_before_current_preflight(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            feedback_path, feedback, _, _, _, _ = self.frozen_fixture(root)
            (root / feedback["previous_exe_copy"]).write_bytes(b"tampered old exe")
            with (patch.object(runner, "ROOT", root),
                  patch.object(runner, "first_preflight") as first,
                  patch.object(runner, "replay_frozen_draft") as replay):
                with self.assertRaises(ValueError):
                    runner.preflight(feedback_path, root / "build/new")
            first.assert_not_called()
            replay.assert_not_called()

    def test_cross_version_rejects_changed_current_exe_before_model_or_replay(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            feedback_path, _, _, _, _, _ = self.frozen_fixture(root)
            (root / "dist/Lazarus-Agent.exe").write_bytes(b"changed current exe")
            with (patch.object(runner, "ROOT", root),
                  patch.object(runner, "EXE", root / "dist/Lazarus-Agent.exe"),
                  patch.object(runner, "first_preflight") as first,
                  patch.object(runner, "replay_frozen_draft") as replay):
                with self.assertRaises(ValueError):
                    runner.preflight(feedback_path, root / "build/new")
            first.assert_not_called()
            replay.assert_not_called()

    def test_original_schema_still_requires_same_packaged_exe(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            feedback_path, feedback, case, source, baseline, base = self.frozen_fixture(root,
                                                                                         schema=1)
            expected = runner.sha(root / "build/v59/Lazarus-Agent.exe")
            with (patch.object(runner, "ROOT", root),
                  patch.object(runner, "EXE", root / "dist/Lazarus-Agent.exe"),
                  patch.object(runner, "first_preflight",
                               return_value=(case, source, base)) as first,
                  patch.object(runner, "replay_frozen_draft") as replay):
                runner.preflight(feedback_path, root / "build/new")
            self.assertEqual(first.call_args.args[2], expected)
            replay.assert_not_called()

    def test_frozen_state_rejects_history_tampering_before_and_after_copy(self):
        self.assertIn("first_state_sha256", runner.FIELDS)
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            job = root / "job"
            (job / "feature-candidates" / ("1" * 32)).mkdir(parents=True)
            original = job / "original.apk"
            original.write_bytes(b"original")
            state = job / "state.json"
            state.write_text('{"messages":[{"role":"user","text":"original request"}]}',
                             encoding="utf-8")
            candidate_apk = job / "feature-candidates" / ("1" * 32) / "candidate.apk"
            candidate_apk.write_bytes(b"signed draft")
            trace = job / "feature-candidates" / ("1" * 32) / "agent-trace.json"
            trace.write_bytes(b'{"tools":[]}')
            metadata = {"source_sha256": runner.sha(original),
                        "first_state_sha256": runner.sha(state),
                        "first_candidate_sha256": runner.sha(candidate_apk),
                        "first_trace_sha256": runner.sha(trace),
                        "prior_candidate_id": "1" * 32}
            self.assertEqual(runner.frozen_state(state, metadata["first_state_sha256"])
                             ["messages"][0]["text"], "original request")
            runner.validate_copied_job(job, metadata)
            state.write_text('{"messages":[{"role":"user","text":"altered request"}]}',
                             encoding="utf-8")
            with self.assertRaises(ValueError):
                runner.frozen_state(state, metadata["first_state_sha256"])
            with self.assertRaises(ValueError):
                runner.validate_copied_job(job, metadata)
            state.write_text('{"messages":[{"role":"user","text":"original request"}]}',
                             encoding="utf-8")
            candidate_apk.write_bytes(b"altered signed draft")
            with self.assertRaises(ValueError):
                runner.validate_copied_job(job, metadata)

    def test_scoped_log_is_bound_to_built_failed_candidate_and_bounded(self):
        result = runner.scoped_crash_context(trace(), SHA, PACKAGE,
                                             "java.lang.VerifyError")
        self.assertEqual((result["package"], result["scope"]),
                         (PACKAGE, "package-pids-only"))
        self.assertIn("VerifyError", result["log"])
        self.assertLessEqual(len(result["log"]), 3000)
        self.assertNotIn("at example.offline.Main.onCreate", result["note"])

    def test_rejects_stale_or_unscoped_crash_evidence(self):
        for variant in ("different-build", "different-precheck", "different-package",
                        "unscoped", "no-verify-error", "wrong-order", "newer-build"):
            with self.subTest(variant=variant):
                data = trace()
                if variant == "different-build":
                    data = trace(build_hash="c" * 64)
                elif variant == "different-precheck":
                    data = trace(precheck_hash="c" * 64)
                elif variant == "different-package":
                    data = trace(package="other.app")
                elif variant == "unscoped":
                    data = trace(scope="whole-device")
                elif variant == "no-verify-error":
                    data = trace(log=LOG.replace("VerifyError", "IOException"))
                elif variant == "wrong-order":
                    data["tools"].reverse()
                elif variant == "newer-build":
                    data["tools"].insert(2, {"tool": "build_apk", "ok": True,
                                               "result": {"sha256": "c" * 64}})
                with self.assertRaises(ValueError):
                    runner.scoped_crash_context(data, SHA, PACKAGE,
                                                "java.lang.VerifyError")

    def test_requires_installed_candidate_that_failed_to_launch(self):
        observed, steps = report()
        runner.validate_failed_launch(observed, steps, "b" * 64, SHA, 36)
        for change in ({"launch": "passed"}, {"install": "failed"},
                       {"function": "failed"}):
            with self.subTest(change=change):
                row, steps = report(**change)
                with self.assertRaises(ValueError):
                    runner.validate_failed_launch(row, steps, "b" * 64, SHA, 36)
        with self.assertRaises(ValueError):
            runner.validate_failed_launch(observed, [{"action": "cold_start"}],
                                          "b" * 64, SHA, 36)

    def test_preflight_mode_does_not_read_key_or_start_model(self):
        frozen = {"additional_call_cap": 5, "additional_token_threshold": 30000}
        metadata = {"job_id": "1" * 32, "source_sha256": "b" * 64}
        output = StringIO()
        with (patch.object(runner, "preflight", return_value=(
                  frozen, {}, metadata, {"runtime": {"log": LOG}})),
              patch.object(sys, "argv", ["runner", "--feedback", "frozen.json",
                                        "--out", "build/new", "--preflight",
                                        "--key-file", "missing-private-key.txt"]),
              patch.object(Path, "read_text", side_effect=AssertionError("key was read")),
              patch.object(runner, "ThreadingHTTPServer",
                           side_effect=AssertionError("server started")),
              redirect_stdout(output)):
            self.assertEqual(runner.main(), 0)
        result = json.loads(output.getvalue())
        self.assertEqual(result["preflight"], "passed")
        self.assertFalse(result["model_called"])


if __name__ == "__main__":
    unittest.main()
