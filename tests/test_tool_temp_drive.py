"""Portable Android tools must not silently fall back to a full C: drive."""
import os
from pathlib import Path
from unittest import TestCase, skipUnless
from unittest.mock import patch

import reviver


@skipUnless(os.name == "nt", "Windows drive staging only")
class ToolTempDriveTests(TestCase):
    def test_unicode_storage_uses_same_drive_ascii_staging(self):
        env = {"REVIVER_TOOL_TEMP": "",
               "REVIVER_TEMP_ROOT": r"E:\Agent\projects\电科网信杯\storage\temp"}
        with patch.dict(os.environ, env), \
             patch.object(reviver.tempfile, "gettempdir", return_value=r"C:\Temp"), \
             patch.object(Path, "mkdir") as mkdir:
            selected = reviver._tool_temp_root()
        self.assertEqual(selected, Path(r"E:\Lazarus-Agent-tool-temp\Lazarus-Agent-work"))
        mkdir.assert_called_once_with(parents=True, exist_ok=True)

    def test_explicit_ascii_tool_directory_wins(self):
        env = {"REVIVER_TOOL_TEMP": r"E:\CustomTools",
               "REVIVER_TEMP_ROOT": r"E:\中文目录\temp"}
        with patch.dict(os.environ, env), patch.object(Path, "mkdir"):
            selected = reviver._tool_temp_root()
        self.assertEqual(selected, Path(r"E:\CustomTools\Lazarus-Agent-work"))
