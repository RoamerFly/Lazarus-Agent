"""The Android 16 old-target warning must not masquerade as app launch failure."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import bench_device


class OldTargetWarningTest(TestCase):
    def test_read_only_crash_baseline_hook_runs_after_install_before_launch(self):
        for install_exit in (0, 1):
            with self.subTest(install_exit=install_exit), TemporaryDirectory() as folder:
                events = []
                source = Path(folder) / "input.apk"
                source.write_bytes(b"apk")
                device = bench_device.Device()
                device.owner, device.serial, device.api = "job", "emulator-5578", 36

                def invoke(args, timeout=120):
                    command = list(map(str, args))
                    if "install" in command:
                        events.append("install")
                        return subprocess.CompletedProcess(command, install_exit,
                                                           b"Success" if not install_exit else b"Failure", b"")
                    if "start" in command:
                        events.append("start")
                        return subprocess.CompletedProcess(command, 0, b"Status: ok", b"")
                    return subprocess.CompletedProcess(command, 0, b"", b"")

                with (patch.object(device, "check"),
                      patch.object(bench_device, "_tool_temp_root", return_value=Path(folder)),
                      patch.object(bench_device, "shell", side_effect=lambda serial, *parts:
                                   "x86_64" if "getprop" in parts else ""),
                      patch.object(bench_device, "invoke", side_effect=invoke),
                      patch.object(bench_device.time, "sleep")):
                    device.install_run(source, {"package": "example.app", "launcher": ".Screen"},
                                       before_launch=lambda: events.append("baseline"))
                self.assertEqual(events[:3], ["install", "baseline", "start"] if not install_exit
                                 else ["install"])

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
