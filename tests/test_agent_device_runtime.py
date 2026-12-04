"""Crash evidence stays scoped to a current signed candidate without clearing logs."""
from pathlib import Path
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from agent_device import AgentDevice


SHA = "a" * 64
OTHER_SHA = "b" * 64
OLD = (b"12-04 10:00:00.000  111  111 E AndroidRuntime: FATAL EXCEPTION: main\n"
       b"12-04 10:00:00.001  111  111 E AndroidRuntime: Process: example.app, PID: 111\n"
       b"12-04 10:00:00.002  111  111 E AndroidRuntime: old failure\n")
CURRENT = (b"12-04 10:01:00.000  222  222 E AndroidRuntime: FATAL EXCEPTION: main\n"
           b"12-04 10:01:00.001  222  222 E AndroidRuntime: Process: example.app, PID: 222\n"
           b"12-04 10:01:00.002  222  222 E AndroidRuntime: current failure\n")
UNRELATED = (b"12-04 10:01:00.000  333  333 E AndroidRuntime: FATAL EXCEPTION: main\n"
             b"12-04 10:01:00.001  333  333 E AndroidRuntime: Process: other.app, PID: 333\n")
INSTALL_CRASH = (b"12-04 10:00:30.000  444  444 E AndroidRuntime: FATAL EXCEPTION: main\n"
                 b"12-04 10:00:30.001  444  444 E AndroidRuntime: Process: example.app, PID: 444\n"
                 b"12-04 10:00:30.002  444  444 E AndroidRuntime: old package died during install\n")


class Device:
    def __init__(self, *, owned=True):
        self.owned = owned
        self.events = []

    def ensure(self, owner, api, progress, abis):
        self.events.append("ensure")
        return "emulator-5578"

    def check(self, owner):
        self.events.append("check")
        if not self.owned:
            raise ValueError("not an owned lab")

    def install_run(self, artifact, facts, *, before_launch=None):
        self.events.append("install_run")
        if before_launch:
            before_launch()
        self.events.append("launch")
        return {"install": {"exit": 0, "output": "Success"},
                "launch": {"exit": 0, "output": "Status: ok"},
                "abis": ["x86_64"]}


class RuntimeEvidenceTests(unittest.TestCase):
    def run_candidate(self, *, before=OLD, after=OLD + CURRENT,
                      installed=SHA, owned=True):
        device = Device(owned=owned)
        tester = AgentDevice(device, "job-owner", 36, None, lambda _: None)
        facts = {"sha256": SHA, "package": "example.app", "native_abis": [],
                 "launcher": "example.app.Screen"}
        buffers = iter([before, after])
        commands = []

        def invoke(args, timeout):
            commands.append(args)
            if "logcat" in args and "-b" in args:
                device.events.append("crash_snapshot")
                snapshot = next(buffers)
                if snapshot is None:
                    raise subprocess.TimeoutExpired(args, timeout)
                return SimpleNamespace(returncode=0, stdout=snapshot)
            if "pidof" in args:
                return SimpleNamespace(returncode=1, stdout=b"")
            raise AssertionError(args)

        reads = [0]
        def shell(serial, *args, **kwargs):
            if args[:2] == ("pm", "path"):
                return "package:/data/app/example.app/base.apk"
            if args[:1] == ("sha256sum",):
                reads[0] += 1
                return ((SHA if reads[0] <= 2 else installed) +
                        "  /data/app/example.app/base.apk")
            raise AssertionError(args)

        with (patch("agent_device.inspect_package", return_value=facts),
              patch("agent_device.bench_device.shell", side_effect=shell),
              patch("agent_device.bench_device.invoke", side_effect=invoke)):
            if not owned:
                with self.assertRaisesRegex(ValueError, "owned lab"):
                    tester.test(Path("candidate.apk"), SHA, capture_ui=False)
                self.assertEqual(commands, [])
                return None, commands, device
            result = tester.test(Path("candidate.apk"), SHA, capture_ui=False)
            evidence = tester.runtime_evidence()
        self.assertEqual(result["installed_sha256"], SHA)
        self.assertEqual(device.events[:3], ["ensure", "check", "install_run"])
        self.assertLess(device.events.index("crash_snapshot"), device.events.index("launch"))
        self.assertFalse(any(args[-2:] == ["logcat", "-c"] for args in commands))
        self.assertEqual(evidence["candidate_sha256"], SHA)
        self.assertEqual(evidence["installed_sha256"], installed)
        return evidence, commands, device

    def test_owned_candidate_reads_only_new_same_package_crash(self):
        evidence, commands, _ = self.run_candidate()
        self.assertTrue(evidence["fresh_crash_after_launch"])
        self.assertIn("current failure", evidence["log"])
        self.assertNotIn("old failure", evidence["log"])
        self.assertEqual(sum("-b" in args for args in commands), 2)

    def test_old_crash_without_new_bytes_cannot_be_rescued(self):
        evidence, _, _ = self.run_candidate(after=OLD)
        self.assertFalse(evidence["fresh_crash_after_launch"])
        self.assertNotIn("old failure", evidence["log"])

    def test_old_package_crash_during_install_is_inside_baseline(self):
        evidence, _, _ = self.run_candidate(before=OLD + INSTALL_CRASH,
                                            after=OLD + INSTALL_CRASH + CURRENT)
        self.assertTrue(evidence["fresh_crash_after_launch"])
        self.assertIn("current failure", evidence["log"])
        self.assertNotIn("old package died during install", evidence["log"])

    def test_concurrent_other_package_crash_cannot_be_rescued(self):
        evidence, _, _ = self.run_candidate(after=OLD + UNRELATED)
        self.assertFalse(evidence["fresh_crash_after_launch"])
        self.assertNotIn("other.app", evidence["log"])

    def test_buffer_rollover_cannot_be_rescued(self):
        evidence, _, _ = self.run_candidate(after=CURRENT)
        self.assertFalse(evidence["fresh_crash_after_launch"])
        self.assertEqual(evidence["log"], "")

    def test_oversized_buffer_cannot_be_rescued(self):
        evidence, _, _ = self.run_candidate(after=OLD + CURRENT + b"x" * 1_000_000)
        self.assertFalse(evidence["fresh_crash_after_launch"])
        self.assertEqual(evidence["log"], "")

    def test_logcat_timeout_does_not_stop_install_or_claim_fresh_crash(self):
        for before, after in ((None, OLD + CURRENT), (OLD, None)):
            with self.subTest(before=before is None):
                evidence, _, device = self.run_candidate(before=before, after=after)
                self.assertIn("launch", device.events)
                self.assertFalse(evidence["fresh_crash_after_launch"])

    def test_current_device_package_hash_must_match_candidate(self):
        evidence, _, _ = self.run_candidate(installed=OTHER_SHA)
        self.assertFalse(evidence["fresh_crash_after_launch"])

    def test_unowned_device_never_reads_or_clears_logs(self):
        self.run_candidate(owned=False)


if __name__ == "__main__":
    unittest.main()
