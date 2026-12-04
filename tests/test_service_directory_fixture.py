"""Offline integrity checks for a genuinely new, team-owned behavior case."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from zipfile import ZipFile

from tools import run_open_feature_flash_case as flash_case
from tools.run_open_feature_flash_case import supported_case_schema
from tools.verify_behavior_precheck import checked_case, failure_step
from tools.verify_frozen_hidden_case import checked_inputs, run as hidden_run


ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "tools/f01-service-directory-case.json"
HIDDEN = ROOT / "tools/f01-service-directory-hidden.json"


class ServiceDirectoryFreezeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.public = json.loads(PUBLIC.read_text(encoding="utf-8"))
        cls.hidden = json.loads(HIDDEN.read_text(encoding="utf-8"))
        cls.apk = ROOT / cls.public["source"]
        with ZipFile(cls.apk) as archive:
            cls.asset = archive.read("assets/services.txt")
        cls.records = [line.split("|", 1) for line in cls.asset.decode("utf-8").splitlines()]

    def test_binary_and_catalog_match_frozen_source(self):
        self.assertEqual(hashlib.sha256(self.apk.read_bytes()).hexdigest(),
                         self.public["source_sha256"])
        self.assertEqual(self.asset.decode("utf-8").splitlines(),
                         (ROOT / "fixtures/service-directory/assets/services.txt")
                         .read_text(encoding="utf-8").splitlines())
        self.assertEqual(len(self.records), 6)
        self.assertTrue(all(len(record) == 2 and all(record) for record in self.records))
        self.assertEqual(self.hidden["source_sha256"], self.public["source_sha256"])

    def test_public_and_hidden_plans_are_valid_and_distinct(self):
        _, source, baseline, requested = checked_case(PUBLIC)
        self.assertEqual(source, self.apk)
        self.assertEqual((len(baseline), len(requested)), (8, 16))
        self.assertTrue(supported_case_schema(self.public))
        self.assertTrue(supported_case_schema(json.loads(
            (ROOT / "tools/f01-v0648-open-feature-case.json").read_text(encoding="utf-8"))))
        self.assertEqual(failure_step(self.public, requested), 4)
        self.assertEqual(failure_step(self.public, requested, override=5), 5)
        self.assertEqual(failure_step({"steps": []}, requested), 7)
        with self.assertRaises(ValueError):
            failure_step({"expected_failure_step": 0}, requested)
        with self.assertRaises(ValueError):
            failure_step({"expected_failure_step": True}, requested)
        self.assertFalse(supported_case_schema({**self.public, "unfrozen": "extra"}))
        _, _, heldout = checked_inputs(HIDDEN, self.apk, self.public["source_sha256"])
        self.assertEqual(len(heldout), 7)
        public_queries = {step["value"] for step in requested if step["action"] == "input"}
        hidden_queries = {step["value"] for step in heldout if step["action"] == "input"}
        self.assertEqual(hidden_queries, {"CLINIC", "BI"})
        self.assertFalse(hidden_queries & public_queries)
        self.assertNotIn("CLINIC", self.public["request"])
        self.assertNotIn("BI", self.public["request"])

    def test_assertions_are_supported_by_catalog_but_not_exact_baseline(self):
        def partial(term):
            hits = sorted((name, location) for name, location in self.records
                          if term.casefold() in name.casefold())
            return " | ".join(f"{name}: {location}" for name, location in hits)

        self.assertIn(["Water pump", "North Hall"], self.records)
        self.assertFalse(any(name == "pump" for name, _ in self.records))
        self.assertFalse(any(name == "REPAIR" for name, _ in self.records))
        self.assertEqual(partial("pump"), "Bike pump: Dock A | Water pump: North Hall")
        self.assertEqual(partial("REPAIR"),
                         "Bicycle repair: South Hall | Mobile repair: West Hall")
        self.assertEqual(partial("BI"),
                         "Bicycle repair: South Hall | Bike pump: Dock A | Mobile repair: West Hall")
        self.assertEqual(partial("CLINIC"), "Public clinic: Central Wing")

    def test_holdout_check_only_never_starts_device(self):
        with patch("bench_device.Device", side_effect=AssertionError("device started")):
            report, passed = hidden_run(HIDDEN, self.apk, self.public["source_sha256"],
                                        ROOT / "build/unused-hidden-report.json", check_only=True)
        self.assertTrue(passed)
        self.assertEqual(report["status"], "inputs-verified")
        self.assertEqual(report["model_calls"], 0)
        self.assertFalse(report["device_started"])

    def test_baseline_check_only_uses_frozen_index_by_default(self):
        command = [sys.executable, str(ROOT / "tools/verify_behavior_precheck.py"),
                   str(PUBLIC), "--output", str(ROOT / "build/unused-baseline")]
        normal = subprocess.run(command + ["--check-only"], capture_output=True,
                                text=True, check=True)
        frozen = json.loads(normal.stdout)
        self.assertEqual(frozen["frozen_expected_failure_step"], 4)
        self.assertEqual(frozen["checked_failure_step"], 4)
        self.assertFalse(frozen["diagnostic_override"])
        self.assertFalse(frozen["device_started"])
        diagnostic = subprocess.run(command + ["--check-only", "--expected-failure-step", "5"],
                                    capture_output=True, text=True, check=True)
        over = json.loads(diagnostic.stdout)
        self.assertEqual(over["frozen_expected_failure_step"], 4)
        self.assertEqual(over["checked_failure_step"], 5)
        self.assertTrue(over["diagnostic_override"])

    def test_flash_preflight_binds_baseline_to_frozen_failure_index(self):
        _, _, baseline_steps, _ = checked_case(PUBLIC)
        (ROOT / "build").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "build") as directory:
            folder = Path(directory)
            screenshot = folder / "baseline-final.png"
            screenshot.write_bytes(b"\x89PNG\r\n\x1a\nfixture")
            receipt = folder / "baseline-receipt.json"
            frozen = {"source_sha256": self.public["source_sha256"],
                      "case_sha256": hashlib.sha256(PUBLIC.read_bytes()).hexdigest(),
                      "target_api": 36, "expected_failure_step": 4,
                      "model_calls": 0, "steps": baseline_steps,
                      "device_stopped": True,
                      "screenshot_sha256": hashlib.sha256(screenshot.read_bytes()).hexdigest(),
                      "observation": {"sha256": self.public["source_sha256"],
                                      "install": "passed", "launch": "passed",
                                      "function": "passed",
                                      "steps": [{**step, "status": "passed"}
                                                for step in baseline_steps]}}
            receipt.write_text(json.dumps(frozen), encoding="utf-8")
            with (patch.object(flash_case, "EXE", self.apk),
                  patch.object(flash_case, "ADB", self.apk),
                  patch.object(flash_case, "JAVA", folder),
                  patch.object(flash_case, "APKTOOL", self.apk),
                  patch.object(flash_case, "LAB", folder),
                  patch.object(flash_case, "git_provenance", return_value={}),
                  patch.object(flash_case.subprocess, "run", return_value=SimpleNamespace(
                      returncode=0, stdout=b"List of devices attached\n"))):
                _, _, metadata = flash_case.preflight(PUBLIC, folder / "trial", None, receipt)
                self.assertEqual(metadata["expected_failure_step"], 4)
                frozen["expected_failure_step"] = 5
                receipt.write_text(json.dumps(frozen), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "bind the case"):
                    flash_case.preflight(PUBLIC, folder / "trial", None, receipt)


if __name__ == "__main__":
    unittest.main()
