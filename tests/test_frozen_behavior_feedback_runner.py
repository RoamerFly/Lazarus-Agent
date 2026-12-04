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
                       "previous_exe_copy": "build/previous-portable/Lazarus-Agent.exe",
                       "previous_exe_sha256": digest(self.old_exe),
                       "current_exe_sha256": digest(self.exe),
                       "job_id": self.job, "candidate_id": self.candidate_id,
                       "failed_step": {"index": 4, "action": "expect", "value": "Saved",
                                       "status": "failed"},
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

    def test_preflight_is_offline_and_continues_signed_candidate(self):
        with patch.object(runner.subprocess, "run", side_effect=AssertionError("device touched")):
            _, _, metadata, inputs = runner.preflight(
                self.feedback, self.root / "build/next")
        self.assertEqual(metadata["next_source_sha256"], digest(self.candidate))
        self.assertEqual(inputs["runtime"]["first_failed_step"]["index"], 4)
        self.assertEqual(inputs["runtime"]["first_failed_step"]["visible_text"],
                         ["not saved"])
        body = runner.feedback_body(self.frozen, metadata, inputs)
        self.assertIs(body["reuse_feedback"], False)
        self.assertNotIn("resume_draft_id", body)
        self.assertEqual(body["task"]["steps"], self.steps)

    def test_preflight_rejects_changed_state_and_exe(self):
        self.state.write_text(self.state.read_text(encoding="utf-8") + " ", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "state.json"):
            runner.preflight(self.feedback, self.root / "build/next")
        self.state.write_text(self.state.read_text(encoding="utf-8").rstrip(), encoding="utf-8")
        self.exe.write_bytes(b"another exe")
        with self.assertRaisesRegex(ValueError, "Lazarus-Agent.exe"):
            runner.preflight(self.feedback, self.root / "build/next")

    def test_preflight_rejects_wrong_failed_step_and_budget(self):
        self.frozen["failed_step"]["index"] = 3
        write(self.feedback, self.frozen)
        with self.assertRaisesRegex(ValueError, "Explicit failed step"):
            runner.preflight(self.feedback, self.root / "build/next")
        self.frozen["failed_step"]["index"] = 4
        self.frozen["additional_call_cap"] = 6
        write(self.feedback, self.frozen)
        with self.assertRaisesRegex(ValueError, "bounded DeepSeek Flash"):
            runner.preflight(self.feedback, self.root / "build/next")

    def test_cli_preflight_never_opens_key_or_device(self):
        buffer = io.StringIO()
        with (patch.object(sys, "argv", ["runner", "--feedback", str(self.feedback),
                                        "--out", str(self.root / "build/next"), "--preflight",
                                        "--key-file", str(self.root / "missing-key.txt")]),
              patch.object(runner.subprocess, "run", side_effect=AssertionError("device touched")),
              redirect_stdout(buffer)):
            self.assertEqual(runner.main(), 0)
        result = json.loads(buffer.getvalue())
        self.assertFalse(result["model_called"])
        self.assertFalse(result["device_called"])


if __name__ == "__main__":
    unittest.main()
