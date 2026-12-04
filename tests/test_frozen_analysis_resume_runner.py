"""Offline evidence and workbench stubs for analysis-only draft continuation."""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import shutil
import sys
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import continue_frozen_analysis_flash_case as analysis
import continue_frozen_behavior_flash_case as signed
import test_frozen_behavior_feedback_runner as base_tests

digest = base_tests.digest
write = base_tests.write


class FrozenAnalysisResumeTests(unittest.TestCase):
    def setUp(self):
        self.base = base_tests.FrozenBehaviorFeedbackTests(
            "test_preflight_is_offline_and_continues_signed_candidate")
        self.base.setUp()
        self.addCleanup(self.base.doCleanups)
        self.root = self.base.root
        self.analysis_id = "3" * 32
        self.analysis_round = self.root / "build/analysis"
        self.job = self.analysis_round / "storage/data/jobs" / self.base.job
        shutil.copytree(self.base.job_dir, self.job)
        signing = self.analysis_round / "storage/data/signing"
        signing.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(self.base.signing, signing)
        browser = self.analysis_round / "storage/data/desktop-webview2"
        browser.mkdir()
        (browser / "profile.bin").write_bytes(b"private profile must stay out")
        self.analysis_exe = self.root / "build/analysis-portable/Lazarus-Agent.exe"
        self.analysis_exe.parent.mkdir(parents=True)
        self.analysis_exe.write_bytes(self.base.exe.read_bytes())
        self.trace = write(self.job / "feature-candidates" / self.analysis_id /
                           "agent-trace.json", {
            "source_sha256": digest(self.base.candidate), "changes": [],
            "build_count": 0, "model_calls": 2,
            "model_usage": {"total_tokens": 1000},
            "tools": [{"tool": "list_methods", "ok": True,
                       "arguments": {"path": "smali/example/Screen.smali"},
                       "result": {"methods": [{"signature": "onCreate()V"}]}},
                      {"tool": "read_text", "ok": True,
                       "arguments": {"path": "smali/example/Screen.smali"},
                       "result": {"path": "smali/example/Screen.smali"}}]})
        state = json.loads(self.base.state.read_text(encoding="utf-8"))
        state["api"] = 36
        state["last_feature_draft"] = self.analysis_id
        state["messages"].append({"role": "user", "text": self.base.frozen["feedback_text"],
                                  "base_sha256": digest(self.base.candidate),
                                  "acceptance_steps": self.base.steps,
                                  "acceptance_targets": [36]})
        self.state = write(self.job / "state.json", state)
        _, _, base_meta, base_inputs = signed.preflight(
            self.base.feedback, self.root / "build/unused", self.base.manifest)
        self.receipt = write(self.analysis_round / "receipt.json", {
            "status": "ready", "outcome": "no-new-candidate", "cleanup_ok": True,
            "cleanup": {"relay_closed": True, "exe_cleared": True, "adb_clear": True},
            "workbench_acceptance_passed": False,
            "feedback_sha256": digest(self.base.feedback),
            "case_sha256": digest(self.base.case),
            "baseline_receipt_sha256": digest(self.base.baseline),
            "previous_receipt_sha256": digest(self.base.receipt),
            "previous_acceptance_sha256": digest(self.base.acceptance),
            "previous_candidate_sha256": digest(self.base.candidate),
            "previous_trace_sha256": digest(self.base.trace),
            "previous_state_sha256": digest(self.base.state),
            "previous_exe_sha256": digest(self.base.old_exe),
            "current_exe_sha256": digest(self.analysis_exe),
            "source_sha256": digest(self.base.source),
            "next_source_sha256": digest(self.base.candidate),
            "target_api": 36,
            "job_id": self.base.job, "prior_candidate_id": self.base.candidate_id,
            "failed_step": self.base.frozen["failed_step"], "model": "deepseek-flash",
            "additional_call_cap": 5, "additional_token_threshold": 30000,
            "runtime_context_sha256": hashlib.sha256(json.dumps(
                base_inputs["runtime"], ensure_ascii=False,
                sort_keys=True).encode()).hexdigest(),
            "relay": {"calls": 2, "tokens": 1000, "error": ""},
            "traces": [{"run_id": self.analysis_id, "sha256": digest(self.trace),
                        "model_calls": 2, "model_usage": {"total_tokens": 1000},
                        "build_count": 0}]})
        self.frozen = {
            "schema": 1, "signed_feedback": "tools/feedback.json",
            "signed_feedback_sha256": digest(self.base.feedback),
            "analysis_round": "build/analysis",
            "analysis_receipt_sha256": digest(self.receipt),
            "analysis_state_sha256": digest(self.state),
            "analysis_trace_sha256": digest(self.trace),
            "analysis_job_inventory_sha256": signed._inventory_sha256(
                signed._tree_inventory(self.job)),
            "analysis_exe_copy": "build/analysis-portable/Lazarus-Agent.exe",
            "analysis_exe_sha256": digest(self.analysis_exe),
            "current_exe_sha256": digest(self.base.exe),
            "job_id": self.base.job, "signed_candidate_id": self.base.candidate_id,
            "analysis_run_id": self.analysis_id,
            "failed_step": self.base.frozen["failed_step"],
            "signing_material": signed.SIGNING_MATERIAL, "model": "deepseek-flash",
            "additional_call_cap": 5, "additional_token_threshold": 30000,
            "feedback_text": self.base.frozen["feedback_text"]}
        self.feedback = write(self.root / "tools/analysis.json", self.frozen)
        root_patch = patch.object(analysis, "ROOT", self.root)
        root_patch.start()
        self.addCleanup(root_patch.stop)

    def _refresh(self):
        self.frozen["analysis_receipt_sha256"] = digest(self.receipt)
        self.frozen["analysis_state_sha256"] = digest(self.state)
        self.frozen["analysis_trace_sha256"] = digest(self.trace)
        self.frozen["analysis_job_inventory_sha256"] = signed._inventory_sha256(
            signed._tree_inventory(self.job))
        write(self.feedback, self.frozen)

    def _second_analysis_fixture(self):
        """A second no-APK turn keeps the same signed source and adds a draft."""
        next_id = "5" * 32
        second_round = self.root / "build/second-analysis"
        second_job = second_round / "storage/data/jobs" / self.base.job
        shutil.copytree(self.job, second_job)
        signing = second_round / "storage/data/signing"
        signing.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(self.base.signing, signing)
        second_exe = self.root / "build/second-analysis-portable/Lazarus-Agent.exe"
        second_exe.parent.mkdir(parents=True)
        shutil.copy2(self.analysis_exe, second_exe)
        second_trace = write(second_job / "feature-candidates" / next_id /
                             "agent-trace.json", {
            "source_sha256": digest(self.base.candidate), "changes": [],
            "build_count": 0, "model_calls": 3,
            "model_usage": {"total_tokens": 1500},
            "tools": [{"tool": "read_method", "ok": True,
                       "arguments": {"path": "smali/example/Screen.smali",
                                     "method": "onCreate()V"},
                       "result": {"path": "smali/example/Screen.smali",
                                  "signature": "public onCreate()V"}}]})
        state = json.loads(self.state.read_text(encoding="utf-8"))
        state["last_feature_draft"] = next_id
        state["messages"].append({"role": "user", "text": self.frozen["feedback_text"],
                                  "base_sha256": digest(self.base.candidate),
                                  "acceptance_steps": self.base.steps,
                                  "acceptance_targets": [36]})
        second_state = write(second_job / "state.json", state)
        _, prior_meta, prior_inputs = analysis.preflight(
            self.feedback, self.root / "build/next", self.base.manifest)
        second_receipt = write(second_round / "receipt.json", {
            **prior_meta, "status": "ready", "outcome": "no-new-candidate",
            "cleanup_ok": True,
            "cleanup": {"relay_closed": True, "exe_cleared": True,
                        "adb_clear": True},
            "workbench_acceptance_passed": False,
            "runtime_context_sha256": hashlib.sha256(json.dumps(
                prior_inputs["runtime"], ensure_ascii=False,
                sort_keys=True).encode()).hexdigest(),
            "relay": {"calls": 3, "tokens": 1500, "error": ""},
            "traces": [{"run_id": next_id, "sha256": digest(second_trace),
                        "model_calls": 3, "model_usage": {"total_tokens": 1500},
                        "build_count": 0}]})
        second_frozen = {**self.frozen,
                         "schema": 2,
                         "prior_analysis_feedback": "tools/analysis.json",
                         "prior_analysis_feedback_sha256": digest(self.feedback),
                         "analysis_round": "build/second-analysis",
                         "analysis_receipt_sha256": digest(second_receipt),
                         "analysis_state_sha256": digest(second_state),
                         "analysis_trace_sha256": digest(second_trace),
                         "analysis_job_inventory_sha256": signed._inventory_sha256(
                             signed._tree_inventory(second_job)),
                         "analysis_exe_copy":
                             "build/second-analysis-portable/Lazarus-Agent.exe",
                         "analysis_exe_sha256": digest(second_exe),
                         "analysis_run_id": next_id}
        second_feedback = write(self.root / "tools/analysis-chain.json", second_frozen)
        return (second_frozen, second_feedback, second_round, second_job,
                second_receipt, second_state, second_trace)

    def test_schema2_recursively_binds_latest_draft_and_signed_source(self):
        frozen, feedback, round_dir, job, receipt, state, trace = (
            self._second_analysis_fixture())
        with patch.object(signed.subprocess, "run",
                          side_effect=AssertionError("device touched")):
            checked, meta, inputs = analysis.preflight(
                feedback, self.root / "build/next", self.base.manifest)
        self.assertEqual(checked["schema"], 2)
        self.assertEqual(meta["analysis_run_id"], frozen["analysis_run_id"])
        self.assertEqual(meta["prior_analysis_feedback_sha256"],
                         digest(self.feedback))
        self.assertEqual(meta["previous_candidate_sha256"], digest(self.base.candidate))
        self.assertEqual(meta["previous_state_sha256"], digest(state))
        self.assertEqual(inputs["previous"], round_dir)
        self.assertEqual(inputs["job_dir"], job)
        copied = signed.copy_frozen_job(self.root / "build/next", meta, inputs)
        self.assertEqual(digest(copied / "feature-candidates" /
                                frozen["analysis_run_id"] / "agent-trace.json"),
                         digest(trace))

    def test_schema2_rejects_parent_mismatch_and_cycle(self):
        frozen, feedback, *_ = self._second_analysis_fixture()
        frozen["prior_analysis_feedback_sha256"] = "0" * 64
        write(feedback, frozen)
        with self.assertRaisesRegex(ValueError, "missing or changed"):
            analysis.preflight(feedback, self.root / "build/next", self.base.manifest)
        frozen["prior_analysis_feedback"] = "tools/analysis-chain.json"
        frozen["prior_analysis_feedback_sha256"] = digest(feedback)
        write(feedback, frozen)
        with self.assertRaisesRegex(ValueError, "repeats or is too deep|missing or changed"):
            analysis.preflight(feedback, self.root / "build/next", self.base.manifest)

    def test_schema2_rejects_current_turn_screenshot_after_refreeze(self):
        frozen, feedback, _, job, receipt, state_path, _ = (
            self._second_analysis_fixture())
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["messages"][-1]["attachment"] = "old.png"
        write(state_path, state)
        frozen["analysis_state_sha256"] = digest(state_path)
        frozen["analysis_job_inventory_sha256"] = signed._inventory_sha256(
            signed._tree_inventory(job))
        write(feedback, frozen)
        with self.assertRaisesRegex(ValueError, "feedback did not use"):
            analysis.preflight(feedback, self.root / "build/next", self.base.manifest)

    def test_schema2_rejects_refrozen_receipt_chain_change(self):
        frozen, feedback, _, _, receipt_path, _, _ = (
            self._second_analysis_fixture())
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        receipt["analysis_trace_sha256"] = "0" * 64
        write(receipt_path, receipt)
        frozen["analysis_receipt_sha256"] = digest(receipt_path)
        write(feedback, frozen)
        with self.assertRaisesRegex(ValueError, "frozen no-APK turn"):
            analysis.preflight(feedback, self.root / "build/next", self.base.manifest)

    def test_schema2_rejects_non_integer_schema_and_task_drift(self):
        frozen, feedback, *_ = self._second_analysis_fixture()
        frozen["schema"] = True
        write(feedback, frozen)
        with self.assertRaisesRegex(ValueError, "Unsupported frozen analysis"):
            analysis.preflight(feedback, self.root / "build/next", self.base.manifest)
        frozen["schema"] = 2
        frozen["feedback_text"] = "unrelated request"
        write(feedback, frozen)
        with self.assertRaisesRegex(ValueError, "changes the signed failed task"):
            analysis.preflight(feedback, self.root / "build/next", self.base.manifest)

    def test_preflight_is_file_only_and_binds_unchanged_signed_source(self):
        with patch.object(signed.subprocess, "run", side_effect=AssertionError("device touched")):
            frozen, meta, inputs = analysis.preflight(
                self.feedback, self.root / "build/next", self.base.manifest)
        self.assertEqual(meta["previous_candidate_sha256"], digest(self.base.candidate))
        self.assertEqual(meta["analysis_run_id"], self.analysis_id)
        self.assertEqual(inputs["previous"], self.analysis_round)
        self.assertEqual(inputs["runtime"]["first_failed_step"]["index"], 4)
        self.assertNotIn("signing_sha256", meta)
        self.assertEqual(frozen["additional_call_cap"], 5)
        copied = signed.copy_frozen_job(self.root / "build/next", meta, inputs)
        self.assertEqual(digest(copied / "feature-candidates" / self.analysis_id /
                                "agent-trace.json"), digest(self.trace))
        self.assertFalse((self.root / "build/next/storage/data/desktop-webview2").exists())

    def test_cli_preflight_does_not_read_key_or_touch_device(self):
        argv = ["analysis-runner", "--feedback", str(self.feedback),
                "--signing-manifest", str(self.base.manifest),
                "--out", str(self.root / "build/next"), "--preflight"]
        output = io.StringIO()
        with (patch.object(sys, "argv", argv), redirect_stdout(output),
              patch.object(signed.subprocess, "run", side_effect=AssertionError("device touched"))):
            self.assertEqual(analysis.main(), 0)
        receipt = json.loads(output.getvalue())
        self.assertEqual(receipt["preflight"], "passed")
        self.assertIs(receipt["model_called"], False)
        self.assertIs(receipt["device_called"], False)

    def test_rejects_hidden_old_screenshot_and_unbound_source(self):
        state = json.loads(self.state.read_text(encoding="utf-8"))
        state["messages"][0]["attachment"] = "old.png"
        write(self.state, state)
        self._refresh()
        with self.assertRaisesRegex(ValueError, "feedback did not use"):
            analysis.preflight(self.feedback, self.root / "build/next", self.base.manifest)
        state["messages"][0].pop("attachment")
        state["messages"][-1]["base_sha256"] = "0" * 64
        write(self.state, state)
        self._refresh()
        with self.assertRaisesRegex(ValueError, "feedback did not use"):
            analysis.preflight(self.feedback, self.root / "build/next", self.base.manifest)

    def test_rejects_changed_analysis_trace_even_with_refrozen_hashes(self):
        trace = json.loads(self.trace.read_text(encoding="utf-8"))
        trace["changes"] = [{"path": "smali/example/Screen.smali"}]
        write(self.trace, trace)
        receipt = json.loads(self.receipt.read_text(encoding="utf-8"))
        receipt["traces"][0]["sha256"] = digest(self.trace)
        write(self.receipt, receipt)
        self._refresh()
        with self.assertRaisesRegex(ValueError, "unchanged, bounded draft"):
            analysis.preflight(self.feedback, self.root / "build/next", self.base.manifest)

    def test_rejects_mixed_historical_trace_in_receipt(self):
        receipt = json.loads(self.receipt.read_text(encoding="utf-8"))
        receipt["traces"].append({"run_id": "4" * 32, "sha256": "f" * 64})
        write(self.receipt, receipt)
        self._refresh()
        with self.assertRaisesRegex(ValueError, "no-APK turn"):
            analysis.preflight(self.feedback, self.root / "build/next", self.base.manifest)

    def test_live_dispatch_is_bound_to_analysis_run(self):
        argv = ["analysis-runner", "--feedback", str(self.feedback),
                "--signing-manifest", str(self.base.manifest),
                "--out", str(self.root / "build/next"), "--live",
                "--key-file", str(self.root / "unused-key.txt")]
        with patch.object(sys, "argv", argv), patch.object(signed, "_live", return_value=1) as live:
            result = analysis.main()
        self.assertEqual(result, 1)
        self.assertEqual(live.call_args.kwargs["resume_analysis_id"], self.analysis_id)

    def test_workbench_reuses_analysis_trace_on_signed_candidate(self):
        from fastapi.testclient import TestClient
        import time
        import workbench

        captured = []

        def agent(source, output, tools, api, expected_hash, request,
                  config, progress, **kwargs):
            captured.append((source, expected_hash, kwargs.get("resume_trace"),
                             kwargs.get("acceptance_steps")))
            return {"outcome": "analysis", "summary": "stub continuation"}

        _, _, inputs = analysis.preflight(
            self.feedback, self.root / "build/next", self.base.manifest)
        model = {"enabled": True, "url": "http://local", "model": "stub", "key": ""}
        with (patch.object(workbench, "STORAGE", self.analysis_round / "storage/data/jobs"),
              patch("model_settings.get_config", return_value=model),
              patch("feature_agent.run", side_effect=agent),
              patch.object(workbench, "ready", return_value=False)):
            client = TestClient(workbench.app,
                                base_url=f"http://127.0.0.1:{workbench.PORT}")
            body = {"kind": "issue", "text": self.frozen["feedback_text"],
                    "use_configured_model": True, "reuse_feedback": True,
                    "resume_draft_id": self.analysis_id, "targets": [36],
                    "task": {"steps": inputs["steps"]},
                    "runtime_context": inputs["runtime"]}
            route = f"/api/jobs/{self.base.job}"
            response = client.post(route + "/message", json=body,
                                   headers={"x-reviver-token": workbench.TOKEN})
            self.assertEqual(response.status_code, 200, response.text)
            for _ in range(200):
                state = client.get(route, headers={
                    "x-reviver-token": workbench.TOKEN}).json()
                if state["status"] != "running":
                    break
                time.sleep(.01)
        self.assertEqual(len(captured), 1)
        self.assertEqual(captured[0][0], self.job / "feature-candidates" /
                         self.base.candidate_id / "candidate.apk")
        self.assertEqual(captured[0][1], digest(self.base.candidate))
        self.assertEqual(captured[0][2], self.trace)
        self.assertEqual(captured[0][3], self.base.steps)
        latest_user = [row for row in state["messages"] if row["role"] == "user"][-1]
        self.assertEqual(latest_user["base_sha256"], digest(self.base.candidate))
        self.assertEqual(latest_user["acceptance_targets"], [36])

    def test_packaged_live_stub_posts_explicit_draft_and_clears_secret(self):
        frozen, meta, inputs = analysis.preflight(
            self.feedback, self.root / "build/next", self.base.manifest)
        key = self.root / "key.txt"
        key.write_text("fixture-key", encoding="utf-8")
        state = json.loads(self.state.read_text(encoding="utf-8"))
        sent = []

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

        adb = type("AdbResult", (), {"returncode": 0,
                                      "stdout": b"List of devices attached\n"})()

        def fake_request(base, route, *args):
            if route == "/api/config":
                return json.dumps({"model": "deepseek-flash", "targets": {"36": True},
                                   "token": "fixture-token"}).encode()
            if route == f"/api/jobs/{self.base.job}":
                return json.dumps(state).encode()
            if route == f"/api/jobs/{self.base.job}/message":
                body = json.loads(args[-1])
                sent.append(body)
                state["messages"].append({"role": "user", "text": body["text"],
                                          "base_sha256": digest(self.base.candidate),
                                          "acceptance_steps": inputs["steps"],
                                          "acceptance_targets": [36]})
                return b"{}"
            raise AssertionError("Unexpected request: " + route)

        with (patch.object(signed.subprocess, "check_output", return_value=b""),
              patch.object(signed.subprocess, "run", return_value=adb),
              patch.object(signed.subprocess, "Popen", return_value=StubProcess()),
              patch.object(signed, "ThreadingHTTPServer", return_value=StubServer()),
              patch.object(signed.threading, "Thread"),
              patch.object(signed, "free_port", side_effect=[12345, 12346]),
              patch.object(signed, "request", side_effect=fake_request),
              patch.object(signed, "wait_job", return_value=state),
              patch.object(signed, "stop_owned_emulator")):
            result = signed._live(frozen, meta, inputs, self.root / "build/next",
                                  key, resume_analysis_id=self.analysis_id)
        self.assertEqual(result, 1)
        self.assertEqual(len(sent), 1)
        self.assertIs(sent[0]["reuse_feedback"], True)
        self.assertEqual(sent[0]["resume_draft_id"], self.analysis_id)
        self.assertEqual(sent[0]["task"]["steps"], inputs["steps"])
        receipt = json.loads((self.root / "build/next/receipt.json").read_text(encoding="utf-8"))
        self.assertEqual(receipt["status"], "ready")
        self.assertEqual(receipt["traces"], [])
        self.assertTrue(receipt["cleanup_ok"])
        self.assertNotIn("fixture-key", json.dumps(receipt))
        self.assertEqual(signed.TrialRelay.key, "")


if __name__ == "__main__":
    unittest.main()
