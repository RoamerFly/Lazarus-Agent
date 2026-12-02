"""The official-material archive must not silently include source or receipts."""
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from tools.package_f01_formal_materials import build


class FormalMaterialsTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.application = self.root / "申报书.docx"
        with ZipFile(self.application, "w") as document:
            document.writestr("[Content_Types].xml", "<Types/>")
            document.writestr("word/document.xml", "<document/>")
        self.support = self.root / "方案.pdf"
        self.support.write_bytes(b"%PDF-1.4\n1 0 obj\n%%EOF\n")

    def test_archive_contains_only_supported_documents_and_external_receipt(self):
        image = self.root / "截图.jpg"
        image.write_bytes(b"\xff\xd8\xff\xe0\xff\xd9")
        output = self.root / "正式材料.zip"
        receipt = build(self.application, [self.support, image], output)
        with ZipFile(output) as archive:
            self.assertEqual(archive.namelist(), ["申报书.docx", "方案.pdf", "截图.jpg"])
            self.assertIsNone(archive.testzip())
            self.assertFalse(any(name.endswith((".py", ".json")) for name in archive.namelist()))
        self.assertFalse(receipt["authenticated_upload_verified"])
        self.assertEqual(json.loads(output.with_suffix(".json").read_text(encoding="utf-8")), receipt)

    def test_rejects_source_files_and_fake_application(self):
        code = self.root / "source.py"
        code.write_text("print('x')", encoding="utf-8")
        with self.assertRaises(ValueError):
            build(self.application, [self.support, code], self.root / "no-source.zip")
        self.assertFalse((self.root / "no-source.zip").exists())
        self.application.write_bytes(b"not a DOCX")
        with self.assertRaises(ValueError):
            build(self.application, [self.support], self.root / "bad-doc.zip")

    def test_rejects_case_insensitive_duplicate_names(self):
        duplicate = self.root / "方案.PDF"
        duplicate.write_bytes(self.support.read_bytes())
        with self.assertRaises(ValueError):
            build(self.application, [self.support, duplicate], self.root / "duplicate.zip")


if __name__ == "__main__":
    unittest.main()
