"""File-only gates for the frozen behavior-feedback runner."""
from __future__ import annotations

from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import continue_frozen_behavior_flash_case as runner


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path: Path, value: object) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    return path


class FrozenBehaviorFeedbackTests(unittest.TestCase):
    def test_verified_draft_uses_independent_steps_and_gated_download(self):
        apk = b"signed draft"
        candidate_sha = hashlib.sha256(apk).hexdigest()
        step = {"action": "expect", "value": "Saved"}
        report = {"status": "behavior-verified", "candidate_sha256": candidate_sha,
                  "targets": [36], "steps": [step], "rows": [{
                      "api": 36, "status": "behavior-verified", "candidate": {
                          "device": {"installed_sha256": candidate_sha},
                          "install": "passed", "launch": "passed", "function": "passed",
                          "steps": [{**step, "status": "passed"}]}}]}
        with patch.object(runner, "request", return_value=apk) as download:
            self.assertEqual(runner.verified_download_sha(
                "http://127.0.0.1", "token", "a" * 32, "b" * 32,
                report, candidate_sha), candidate_sha)
            self.assertTrue(download.call_args.args[1].endswith("/verified"))
        for changed in ({**report, "steps": []},
                        {**report, "candidate_sha256": "0" * 64},
                        {**report, "rows": [{**report["rows"][0], "status": "failed"}]}):
            with self.subTest(changed=changed), patch.object(runner, "request") as download:
                self.assertIsNone(runner.verified_download_sha(
                    "http://127.0.0.1", "token", "a" * 32, "b" * 32,
                    changed, candidate_sha))
                download.assert_not_called()
        with patch.object(runner, "request", return_value=b"different bytes"):
            with self.assertRaisesRegex(RuntimeError, "Verified download differs"):
                runner.verified_download_sha(
                    "http://127.0.0.1", "token", "a" * 32, "b" * 32,
                    report, candidate_sha)

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.job = "1" * 32
        self.candidate_id = "2" * 32
        self.previous = self.root / "build/previous"
        self.previous.mkdir(parents=True)
        self.exe = self.root / "dist/Lazarus-Agent.exe"
        self.exe.parent.mkdir(parents=True)
        self.exe.write_bytes(b"current exe")
        self.old_exe = self.root / "build/previous-portable/Lazarus-Agent.exe"
        self.old_exe.parent.mkdir(parents=True)
        self.old_exe.write_bytes(b"old exe")
        self.source = self.root / "fixtures/source.apk"
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(b"source apk")
        self.candidate = self.previous / "candidate.apk"
        self.candidate.write_bytes(b"signed candidate")
        self.steps = [{"action": "expect", "value": "Ready"},
                      {"action": "tap", "value": "Save"},
                      {"action": "cold_start"},
                      {"action": "expect", "value": "Saved"}]
        case = {"schema": 1, "target_api": 36,
                "source": "fixtures/source.apk", "source_sha256": digest(self.source),
                "model": "deepseek-flash", "request": "Remember the saved value",
                "steps": [[s["action"], s["value"]] if "value" in s else [s["action"]]
                          for s in self.steps]}
        self.case = write(self.root / "tools/case.json", case)
        self.baseline = write(self.root / "build/baseline/receipt.json", {
            "source_sha256": digest(self.source), "target_api": 36,
            "model_calls": 0, "observation": {"function": "passed"}})
        self.acceptance = write(self.previous / "acceptance.json", {
            "status": "incomplete", "input_sha256": digest(self.source),
            "candidate_sha256": digest(self.candidate), "steps": self.steps,
            "rows": [{"api": 36,
                      "baseline": {"sha256": digest(self.source),
                                   "install": "passed", "launch": "passed"},
                      "candidate": {"sha256": digest(self.candidate),
                                    "install": "passed", "launch": "passed",
                                    "function": "failed",
                                    "device": {"installed_sha256": digest(self.candidate)},
                                    "steps": [{**s, "status": "failed" if i == 3 else "passed",
                                               "observed": [{"text": "not saved"}]}
                                              for i, s in enumerate(self.steps)]}}]})
        self.job_dir = self.previous / "storage/data/jobs" / self.job
        (self.job_dir / "feature-candidates" / self.candidate_id).mkdir(parents=True)
        self.signing = self.previous / "storage/data/signing"
        self.signing.mkdir(parents=True)
        (self.signing / "lab.p12").write_bytes(b"private-signing-fixture")
        (self.signing / "lab.pass").write_bytes(b"private-password-fixture")
        unrelated = self.previous / "storage/data/desktop-webview2"
        unrelated.mkdir(parents=True)
        (unrelated / "browser-profile.bin").write_bytes(b"not-for-copy")
        (self.job_dir / "original.apk").write_bytes(self.source.read_bytes())
        (self.job_dir / "feature-candidates" / self.candidate_id /
         "candidate.apk").write_bytes(self.candidate.read_bytes())
        changes = [{"path": "smali/example/Main.smali", "before_sha256": "a" * 64,
                    "after_sha256": "b" * 64}]
        self.trace = write(self.job_dir / "feature-candidates" / self.candidate_id /
                           "agent-trace.json", {
            "source_sha256": digest(self.source), "changes": changes,
            "tools": [{"tool": "build_apk", "ok": True,
                       "result": {"sha256": digest(self.candidate)}}]})
        candidate = {"sha256": digest(self.candidate), "source_sha256": digest(self.source),
                     "outcome": "needs_input", "draft": True,
                     "acceptance": json.loads(self.acceptance.read_text(encoding="utf-8")),
                     "changes": changes}
        self.state = write(self.job_dir / "state.json", {
            "id": self.job, "status": "ready", "package": {"sha256": digest(self.source)},
            "latest_feature_candidate": self.candidate_id,
            "last_feature_draft": self.candidate_id,
            "feature_candidates": {self.candidate_id: candidate},
            "messages": [{"role": "user", "text": case["request"]}]})
        self.receipt = write(self.previous / "receipt.json", {
            "case_sha256": digest(self.case), "baseline_receipt_sha256": digest(self.baseline),
            "source_sha256": digest(self.source), "target_api": 36,
            "model": "deepseek-flash", "status": "ready", "outcome": "needs_input",
            "draft": True, "acceptance_status": "incomplete",
            "candidate_sha256": digest(self.candidate),
            "acceptance_sha256": digest(self.acceptance),
            "job_id": self.job, "candidate_id": self.candidate_id,
            "exe_sha256": digest(self.old_exe), "cleanup_ok": True})
        self.frozen = {"schema": 1, "case": "tools/case.json",
                       "case_sha256": digest(self.case),
                       "baseline_receipt": "build/baseline/receipt.json",
                       "baseline_receipt_sha256": digest(self.baseline),
                       "previous_round": "build/previous",
                       "previous_receipt_sha256": digest(self.receipt),
                       "previous_acceptance_sha256": digest(self.acceptance),
                       "previous_candidate_sha256": digest(self.candidate),
                       "previous_trace_sha256": digest(self.trace),
                       "previous_state_sha256": digest(self.state),
                       "previous_job_inventory_sha256": runner._inventory_sha256(
                           runner._tree_inventory(self.job_dir)),
                       "previous_exe_copy": "build/previous-portable/Lazarus-Agent.exe",
                       "previous_exe_sha256": digest(self.old_exe),
                       "current_exe_sha256": digest(self.exe),
                       "job_id": self.job, "candidate_id": self.candidate_id,
                       "failed_step": {"index": 4, "action": "expect", "value": "Saved",
                                       "status": "failed"},
                       "signing_material": {"mode": "ignored-local-hash-sidecar",
                                            "files": ["lab.p12", "lab.pass"]},
                       "model": "deepseek-flash", "additional_call_cap": 5,
                       "additional_token_threshold": 30000,
                       "feedback_text": "Fix the frozen failing behavior"}
        self.feedback = write(self.root / "tools/feedback.json", self.frozen)
        self.patchers = [patch.object(runner, "ROOT", self.root),
                         patch.object(runner, "EXE", self.exe),
                         patch.object(runner, "ADB", self.root / "adb.exe"),
                         patch.object(runner, "APKTOOL", self.root / "apktool.jar"),
                         patch.object(runner, "JAVA", self.root / "java"),
                         patch.object(runner, "LAB", self.root / "lab")]
        for patcher in self.patchers:
            patcher.start()
            self.addCleanup(patcher.stop)
        (self.root / "adb.exe").write_bytes(b"adb")
        (self.root / "apktool.jar").write_bytes(b"apktool")
        (self.root / "java").mkdir()
        (self.root / "lab").mkdir()
        self.manifest = self.root / "build/signing.local.json"
        runner.write_signing_manifest(self.feedback, self.manifest)

    def test_preflight_is_offline_and_continues_signed_candidate(self):
        with patch.object(runner.subprocess, "run", side_effect=AssertionError("device touched")):
            _, _, metadata, inputs = runner.preflight(
                self.feedback, self.root / "build/next", self.manifest)
        self.assertEqual(metadata["next_source_sha256"], digest(self.candidate))
        self.assertEqual(inputs["runtime"]["first_failed_step"]["index"], 4)
        self.assertEqual(inputs["runtime"]["first_failed_step"]["visible_text"],
                         ["not saved"])
        body = runner.feedback_body(self.frozen, metadata, inputs)
        self.assertIs(body["reuse_feedback"], False)
        self.assertNotIn("resume_draft_id", body)
        self.assertEqual(body["task"]["steps"], self.steps)
        self.assertNotIn("signing_sha256", metadata)
        self.assertNotIn(digest(self.signing / "lab.pass"), json.dumps(metadata))

    def test_preflight_allows_a_new_private_lab_without_creating_it(self):
        lab = self.root / "lab"
        lab.rmdir()
        with patch.object(runner.subprocess, "run", side_effect=AssertionError("device touched")):
            _, _, metadata, _ = runner.preflight(
                self.feedback, self.root / "build/next", self.manifest)
        self.assertEqual(metadata["next_source_sha256"], digest(self.candidate))
        self.assertFalse(lab.exists())

    def test_copy_only_job_and_signer_and_verify_copies(self):
        _, _, metadata, inputs = runner.preflight(
            self.feedback, self.root / "build/next", self.manifest)
        copied = runner.copy_frozen_job(self.root / "build/next", metadata, inputs)
        self.assertTrue((copied / "state.json").is_file())
        self.assertEqual(digest(self.root / "build/next/storage/data/signing/lab.pass"),
                         digest(self.signing / "lab.pass"))
        self.assertFalse((self.root / "build/next/storage/data/desktop-webview2").exists())
        self.assertEqual({p.name for p in
                          (self.root / "build/next/storage/data").iterdir()},
                         {"jobs", "signing"})

    def test_live_receipt_excludes_all_old_runs_even_on_error(self):
        older_id, new_id = "3" * 32, "4" * 32
        write(self.job_dir / "feature-candidates" / older_id / "agent-trace.json", {
            "model_calls": 7, "build_count": 1})
        self.frozen["previous_job_inventory_sha256"] = runner._inventory_sha256(
            runner._tree_inventory(self.job_dir))
        write(self.feedback, self.frozen)
        key = self.root / "key.txt"
        key.write_text("fixture-key", encoding="utf-8")
        old_state = json.loads(self.state.read_text(encoding="utf-8"))

        class StubServer:
            def serve_forever(self):
                pass

            def shutdown(self):
                pass

            def server_close(self):
                pass

        class StubProcess:
            pid = 1

            def poll(self):
                return 0

            def wait(self, timeout=None):
                return 0

        adb_result = type("Result", (), {"returncode": 0,
                                          "stdout": b"List of devices attached\n"})()
        for fail_wait in (False, True):
            with self.subTest(fail_wait=fail_wait):
                out = self.root / ("build/error" if fail_wait else "build/success")
                _, _, metadata, inputs = runner.preflight(
                    self.feedback, out, self.manifest)

                def fake_request(base, path, *args):
                    if path == "/api/config":
                        return json.dumps({"model": "deepseek-flash",
                                           "targets": {"36": True},
                                           "token": "fixture-token"}).encode()
                    if path == f"/api/jobs/{self.job}":
                        return json.dumps(old_state).encode()
                    if path == f"/api/jobs/{self.job}/message":
                        write(out / "storage/data/jobs" / self.job /
                              "feature-candidates" / new_id / "agent-trace.json", {
                            "model_calls": 1, "build_count": 0})
                        return b"{}"
                    raise AssertionError("Unexpected workbench request: " + path)

                wait_patch = (patch.object(runner, "wait_job",
                                           side_effect=RuntimeError("injected wait failure"))
                              if fail_wait else
                              patch.object(runner, "wait_job", return_value=old_state))
                with (patch.object(runner.subprocess, "check_output", return_value=b""),
                      patch.object(runner.subprocess, "run", return_value=adb_result),
                      patch.object(runner.subprocess, "Popen", return_value=StubProcess()),
                      patch.object(runner, "ThreadingHTTPServer", return_value=StubServer()),
                      patch.object(runner.threading, "Thread"),
                      patch.object(runner, "free_port", side_effect=[12345, 12346]),
                      patch.object(runner, "request", side_effect=fake_request),
                      wait_patch,
                      patch.object(runner, "stop_owned_emulator")):
                    self.assertEqual(runner._live(self.frozen, metadata, inputs, out, key), 1)
                receipt = json.loads((out / "receipt.json").read_text(encoding="utf-8"))
                self.assertEqual([item["run_id"] for item in receipt["traces"]],
                                 [new_id])
                self.assertEqual(receipt["traces"][0]["build_count"], 0)
                self.assertNotIn("candidate_id", receipt)
                self.assertNotIn("fixture-key", json.dumps(receipt))
                self.assertEqual(receipt["status"], "error" if fail_wait else "ready")

    def test_copy_failure_removes_partial_private_staging(self):
        _, _, metadata, inputs = runner.preflight(
            self.feedback, self.root / "build/next", self.manifest)
        original = runner.shutil.copy2

        def fail_password(source, target):
            if Path(source).name == "lab.pass":
                raise OSError("injected copy failure")
            return original(source, target)

        with patch.object(runner.shutil, "copy2", side_effect=fail_password):
            with self.assertRaisesRegex(OSError, "injected copy failure"):
                runner.copy_frozen_job(self.root / "build/next", metadata, inputs)
        self.assertFalse((self.root / "build/next").exists())

    def test_copied_signer_hash_mismatch_removes_staging(self):
        _, _, metadata, inputs = runner.preflight(
            self.feedback, self.root / "build/next", self.manifest)
        original = runner.shutil.copy2

        def corrupt_copy(source, target):
            result = original(source, target)
            if Path(source).name == "lab.pass":
                Path(target).write_bytes(b"tampered copy")
            return result

        with patch.object(runner.shutil, "copy2", side_effect=corrupt_copy):
            with self.assertRaisesRegex(ValueError, "lab.pass"):
                runner.copy_frozen_job(self.root / "build/next", metadata, inputs)
        self.assertFalse((self.root / "build/next").exists())

    def test_relay_setup_failure_removes_private_staging(self):
        _, _, metadata, inputs = runner.preflight(
            self.feedback, self.root / "build/next", self.manifest)
        key = self.root / "key.txt"
        key.write_text("fixture-key", encoding="utf-8")
        fake_adb = type("Result", (), {"returncode": 0,
                                       "stdout": b"List of devices attached\n"})()
        with (patch.object(runner.subprocess, "check_output", return_value=b""),
              patch.object(runner.subprocess, "run", return_value=fake_adb),
              patch.object(runner, "ThreadingHTTPServer",
                           side_effect=OSError("relay setup failed"))):
            with self.assertRaisesRegex(OSError, "relay setup failed"):
                runner._live(self.frozen, metadata, inputs,
                             self.root / "build/next", key)
        self.assertFalse((self.root / "build/next").exists())
        self.assertEqual(runner.TrialRelay.key, "")

    def test_started_relay_shutdown_error_still_clears_key_and_staging(self):
        _, _, metadata, inputs = runner.preflight(
            self.feedback, self.root / "build/next", self.manifest)
        key = self.root / "key.txt"
        key.write_text("fixture-key", encoding="utf-8")
        fake_adb = type("Result", (), {"returncode": 0,
                                       "stdout": b"List of devices attached\n"})()
        class BrokenServer:
            closed = False

            def serve_forever(self):
                pass

            def shutdown(self):
                assert runner.TrialRelay.key == ""
                raise RuntimeError("injected shutdown failure")

            def server_close(self):
                self.closed = True

        server = BrokenServer()
        original_open = Path.open

        def fail_log_open(path, *args, **kwargs):
            if path.name == "exe-launch.log":
                raise OSError("injected log failure")
            return original_open(path, *args, **kwargs)

        with (patch.object(runner.subprocess, "check_output", return_value=b""),
              patch.object(runner.subprocess, "run", return_value=fake_adb),
              patch.object(runner, "ThreadingHTTPServer", return_value=server),
              patch.object(runner.threading, "Thread") as thread,
              patch.object(runner, "free_port", side_effect=[12345, 12346]),
              patch.object(Path, "open", autospec=True, side_effect=fail_log_open)):
            with self.assertRaisesRegex(OSError, "injected log failure"):
                runner._live(self.frozen, metadata, inputs,
                             self.root / "build/next", key)
        thread.return_value.start.assert_called_once()
        self.assertTrue(server.closed)
        self.assertFalse((self.root / "build/next").exists())
        self.assertEqual(runner.TrialRelay.key, "")

    def test_inventory_rejects_link_or_reparse_path(self):
        original = Path.is_symlink

        def fake_link(path):
            return path.name == "state.json" or original(path)

        with patch.object(Path, "is_symlink", autospec=True, side_effect=fake_link):
            with self.assertRaisesRegex(ValueError, "link or junction"):
                runner._tree_inventory(self.job_dir)

    def test_preflight_rejects_extra_unfrozen_regular_file(self):
        (self.job_dir / "unfrozen.txt").write_text("extra", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "inventory changed"):
            runner.preflight(self.feedback, self.root / "build/next", self.manifest)

    def test_preflight_rejects_changed_state_and_exe(self):
        self.state.write_text(self.state.read_text(encoding="utf-8") + " ", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "inventory changed"):
            runner.preflight(self.feedback, self.root / "build/next", self.manifest)
        self.state.write_text(self.state.read_text(encoding="utf-8").rstrip(), encoding="utf-8")
        self.exe.write_bytes(b"another exe")
        with self.assertRaisesRegex(ValueError, "Lazarus-Agent.exe"):
            runner.preflight(self.feedback, self.root / "build/next", self.manifest)

    def test_preflight_rejects_signer_drift(self):
        (self.signing / "lab.pass").write_bytes(b"changed password")
        with self.assertRaisesRegex(ValueError, "lab.pass"):
            runner.preflight(self.feedback, self.root / "build/next", self.manifest)

    def test_preflight_rejects_wrong_failed_step_and_budget(self):
        self.frozen["failed_step"]["index"] = 3
        write(self.feedback, self.frozen)
        with self.assertRaisesRegex(ValueError, "Explicit failed step"):
            runner.preflight(self.feedback, self.root / "build/next", self.manifest)
        self.frozen["failed_step"]["index"] = 4
        self.frozen["additional_call_cap"] = 6
        write(self.feedback, self.frozen)
        with self.assertRaisesRegex(ValueError, "bounded DeepSeek Flash"):
            runner.preflight(self.feedback, self.root / "build/next", self.manifest)

    def test_cli_preflight_never_opens_key_or_device(self):
        buffer = io.StringIO()
        with (patch.object(sys, "argv", ["runner", "--feedback", str(self.feedback),
                                        "--out", str(self.root / "build/next"), "--preflight",
                                        "--signing-manifest", str(self.manifest),
                                        "--key-file", str(self.root / "missing-key.txt")]),
              patch.object(runner.subprocess, "run", side_effect=AssertionError("device touched")),
              redirect_stdout(buffer)):
            self.assertEqual(runner.main(), 0)
        result = json.loads(buffer.getvalue())
        self.assertFalse(result["model_called"])
        self.assertFalse(result["device_called"])
        self.assertNotIn(digest(self.signing / "lab.pass"), buffer.getvalue())

    def test_cli_freeze_signing_writes_only_ignored_sidecar(self):
        target = self.root / "build/second.local.json"
        buffer = io.StringIO()
        with (patch.object(sys, "argv", ["runner", "--feedback", str(self.feedback),
                                        "--signing-manifest", str(target),
                                        "--freeze-signing"]), redirect_stdout(buffer)):
            self.assertEqual(runner.main(), 0)
        self.assertTrue(target.is_file())
        self.assertNotIn(digest(self.signing / "lab.pass"), buffer.getvalue())
        self.assertNotIn("private-password-fixture", buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
