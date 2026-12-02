"""The Android 16 old-target warning must not masquerade as app launch failure."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import bench_device


class OldTargetWarningTest(TestCase):
    def test_dismisses_only_known_warning_then_observes_app(self):
        warning = "mCurrentFocus=Window{4922a52 u0 DeprecatedTargetSdkVersionDialog}"
        app = "mCurrentFocus=Window{c7c37b u0 de.onyxbits.sensorreadout/de.onyxbits.sensorreadout.OverviewActivity}"
        commands = []

        def invoke(args, timeout=120):
            command = list(map(str, args))
            commands.append(command)
            if "install" in command:
                output = "Success"
            elif "start" in command:
                output = "Status: ok"
            elif "dumpsys" in command:
                output = warning if sum("dumpsys" in call for call in commands) == 1 else app
            else:
                output = ""
            return subprocess.CompletedProcess(command, 0, output.encode(), b"")

        device = bench_device.Device()
        device.owner, device.serial, device.api = "job", "emulator-5578", 36
        with TemporaryDirectory() as folder:
            source = Path(folder) / "input.apk"
            source.write_bytes(b"apk")
            with patch.object(device, "check"), patch.object(bench_device, "_tool_temp_root", return_value=Path(folder)), \
                 patch.object(bench_device, "shell", side_effect=lambda serial, *parts: "x86_64" if "getprop" in parts else ""), \
                 patch.object(bench_device, "invoke", side_effect=invoke), patch.object(bench_device.time, "sleep"):
                result = device.install_run(source, {"package": "de.onyxbits.sensorreadout", "launcher": ".OverviewActivity"})
        self.assertEqual(result["launch"]["focused_package"], "de.onyxbits.sensorreadout")
        self.assertEqual(result["launch"]["system_warning_dismissed"], "DeprecatedTargetSdkVersionDialog")
        self.assertEqual(sum("keyevent" in call for call in commands), 1)

    def test_other_overlay_is_not_dismissed(self):
        self.assertFalse(bench_device.old_target_warning("mCurrentFocus=Window{1 u0 PermissionControllerDialog}"))
        self.assertIsNone(bench_device.focused_package("mCurrentFocus=Window{1 u0 PermissionControllerDialog}"))
