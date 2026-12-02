"""Bounded current-screen evidence for the dedicated Agent test device."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import cv2
import numpy as np

from agent_device import AgentDevice


class ScreenCaptureTests(unittest.TestCase):
    def test_capture_uses_owned_device_and_returns_scaled_jpeg(self):
        owners = []

        class Device:
            def check(self, owner):
                owners.append(owner)

        tester = AgentDevice(Device(), "job-owner", 36, None, lambda _: None)
        tester.facts = {"package": "example.app"}
        tester.serial = "emulator-5578"
        png = cv2.imencode(".png", np.zeros((2800, 1260, 3), dtype=np.uint8))[1].tobytes()
        with patch("agent_device.bench_device.invoke", return_value=SimpleNamespace(
                returncode=0, stdout=png)) as invoke:
            result = tester.capture_screen()
        self.assertEqual(owners, ["job-owner"])
        self.assertEqual((result["width"], result["height"]), (1260, 2800))
        self.assertTrue(result["jpeg"].startswith(b"\xff\xd8\xff"))
        self.assertLessEqual(max(cv2.imdecode(np.frombuffer(result["jpeg"], dtype=np.uint8),
                                                 cv2.IMREAD_COLOR).shape[:2]), 1280)
        self.assertEqual(invoke.call_args.args[0][-3:], ["exec-out", "screencap", "-p"])


if __name__ == "__main__":
    unittest.main()
