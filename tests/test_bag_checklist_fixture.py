"""Freeze checks for the second team-owned, offline behavior case."""
import hashlib
import json
from pathlib import Path
import unittest
from zipfile import ZipFile

from tools.run_open_feature_flash_case import supported_case_schema
from tools.verify_behavior_precheck import checked_case, failure_step
from tools.verify_frozen_hidden_case import checked_inputs


ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "tools/f01-bag-checklist-case.json"
HIDDEN = ROOT / "tools/f01-bag-checklist-hidden.json"


class BagChecklistFreezeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.public = json.loads(PUBLIC.read_text(encoding="utf-8"))
        cls.hidden = json.loads(HIDDEN.read_text(encoding="utf-8"))
        cls.apk = ROOT / cls.public["source"]

    def test_signed_apk_contains_frozen_offline_items(self):
        self.assertEqual(hashlib.sha256(self.apk.read_bytes()).hexdigest(),
                         self.public["source_sha256"])
        with ZipFile(self.apk) as archive:
            self.assertIn("classes.dex", archive.namelist())
            self.assertIn("META-INF/REVIVER.RSA", archive.namelist())
            items = archive.read("assets/items.txt")
        self.assertEqual(items, (ROOT / "fixtures/bag-checklist/assets/items.txt").read_bytes())
        self.assertEqual(items.decode("utf-8").splitlines(), ["Charger", "Notebook"])
        self.assertEqual(self.hidden["source_sha256"], self.public["source_sha256"])

    def test_public_failure_and_alternate_holdout_are_frozen(self):
        _, source, baseline, requested = checked_case(PUBLIC)
        self.assertEqual(source, self.apk)
        self.assertTrue(supported_case_schema(self.public))
        self.assertEqual((len(baseline), len(requested)), (9, 16))
        self.assertEqual(failure_step(self.public, requested), 5)
        self.assertEqual(requested[3]["action"], "cold_start")
        self.assertEqual(requested[4]["value"], "Charger: packed")
        self.assertEqual(baseline[6]["value"], "Charger: unpacked")
        _, _, heldout = checked_inputs(HIDDEN, self.apk, self.public["source_sha256"])
        self.assertEqual(len(heldout), 9)
        self.assertEqual(heldout[1]["value"], "Pack Notebook")
        self.assertEqual(heldout[4]["value"], "Notebook: packed")
        public_taps = [row["value"] for row in requested if row["action"] == "tap"]
        hidden_taps = [row["value"] for row in heldout if row["action"] == "tap"]
        self.assertEqual(public_taps[0], "Pack Charger")
        self.assertEqual(hidden_taps[0], "Pack Notebook")


if __name__ == "__main__":
    unittest.main()
