"""Offline integrity checks for a genuinely new, team-owned behavior case."""
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools.verify_behavior_precheck import checked_case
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


if __name__ == "__main__":
    unittest.main()
