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
            trace = job / "feature-candidates" / ("1" * 32) / "agent-trace.json"
            trace.write_bytes(b'{"tools":[]}')
            metadata = {"source_sha256": runner.sha(original),
                        "first_state_sha256": runner.sha(state),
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
