"""The workbench must not wait for a boot that Windows cannot perform."""
import subprocess
from unittest import TestCase
from unittest.mock import patch

import bench_device


class EmulatorAccelerationTests(TestCase):
    def test_missing_acceleration_fails_before_starting_emulator(self):
        calls = []

        def invoke(args, timeout=120):
            calls.append(args)
            if "-accel-check" in args:
                return subprocess.CompletedProcess(args, 6, b"accel: 6\nAEHD is missing", b"")
            return subprocess.CompletedProcess(args, 0, b"List of devices attached\n", b"")

        with (patch.object(bench_device, "avd_ready", return_value=True),
              patch.object(bench_device, "invoke", side_effect=invoke),
              patch.object(bench_device.subprocess, "run", side_effect=AssertionError("emulator started"))):
            with self.assertRaisesRegex(RuntimeError, "Windows Hypervisor Platform"):
                bench_device.Device().ensure("test", 36, lambda _message: None)

        self.assertTrue(any("-accel-check" in command for command in calls))
