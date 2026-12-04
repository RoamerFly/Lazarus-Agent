"""Bind crash logs to the current build on an owned test device."""
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from agent_device import AgentDevice


SHA = "a" * 64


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

    def install_run(self, artifact, facts):
        self.events.append("install_run")
        return {"install": {"exit": 0, "output": "Success"},
                "launch": {"exit": 0, "output": "Status: ok"},
                "abis": ["x86_64"]}


def shell(serial, *args, **kwargs):
    if args[:2] == ("pm", "path"):
        return "package:/data/app/example.app/base.apk"
    if args[:1] == ("sha256sum",):
        return SHA + "  /data/app/example.app/base.apk"
    raise AssertionError(args)


class RuntimeEvidenceTests(unittest.TestCase):
    def run_candidate(self, *, clear_exit=0, owned=True):
        device = Device(owned=owned)
        tester = AgentDevice(device, "job-owner", 36, None, lambda _: None)
        facts = {"sha256": SHA, "package": "example.app", "native_abis": [],
                 "launcher": "example.app.Screen"}
        with (patch("agent_device.inspect_package", return_value=facts),
              patch("agent_device.bench_device.shell", side_effect=shell),
              patch("agent_device.bench_device.invoke", return_value=SimpleNamespace(
                  returncode=clear_exit, stdout=b"")) as invoke,
              patch("preview_device.runtime_evidence", return_value={
                  "package": "example.app", "scope": "package-pids-only",
                  "log": "FATAL EXCEPTION: main\nProcess: example.app, PID: 123"})):
            if not owned:
                with self.assertRaisesRegex(ValueError, "owned lab"):
                    tester.test(Path("candidate.apk"), SHA, capture_ui=False)
                self.assertEqual(invoke.call_count, 0)
                return
            result = tester.test(Path("candidate.apk"), SHA, capture_ui=False)
            evidence = tester.runtime_evidence()
        self.assertEqual(result["installed_sha256"], SHA)
        self.assertEqual(invoke.call_count, 1)
        self.assertEqual(invoke.call_args.args[0][-2:], ["logcat", "-c"])
        self.assertEqual(device.events[:3], ["ensure", "check", "install_run"])
        self.assertEqual(evidence["candidate_sha256"], SHA)
        self.assertEqual(evidence["installed_sha256"], SHA)
        self.assertEqual(evidence["fresh_log_before_launch"], clear_exit == 0)

    def test_owned_candidate_clears_earlier_logs_before_launch(self):
        self.run_candidate()

    def test_failed_log_clear_is_not_marked_fresh(self):
        self.run_candidate(clear_exit=1)

    def test_unowned_device_never_clears_log_buffer(self):
        self.run_candidate(owned=False)


if __name__ == "__main__":
    unittest.main()
