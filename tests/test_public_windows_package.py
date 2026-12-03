from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from tools.package_public_windows import build, verify


class PublicWindowsPackageTests(unittest.TestCase):
    def test_public_zip_contains_onedir_runtime_but_no_private_data(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            dist = root / "dist"
            runtime = dist / "env" / "webview2"
            runtime.mkdir(parents=True)
            (dist / "Lazarus-Agent.exe").write_bytes(b"fixture exe")
            internal = dist / "_internal"
            internal.mkdir()
            (internal / "python310.dll").write_bytes(b"fixture python runtime")
            (dist / "portable.flag").write_text("portable\n", encoding="ascii")
            (dist / "环境自检.cmd").write_text("echo test\n", encoding="ascii")
            (runtime / "msedgewebview2.exe").write_bytes(b"fixture webview")
            (dist / "old_apk").mkdir()
            (dist / "old_apk" / "private.apk").write_bytes(b"APK private")
            (dist / "env" / "android-sdk").mkdir()
            (dist / "env" / "android-sdk" / "system.img").write_bytes(b"SDK private")
            (dist / "runtimes").mkdir()
            (dist / "runtimes" / "snapshot.img").write_bytes(b"device private")
            (dist / "data").mkdir()
            (dist / "data" / "key.txt").write_bytes(b"credential private")
            readme = root / "readme.md"
            readme.write_text("Public instructions", encoding="utf-8")
            archive = root / "release.zip"
            receipt = build(dist, readme, archive)
            self.assertEqual(receipt["exe_sha256"], verify(archive)["exe_sha256"])
            with ZipFile(archive) as bundle:
                names = bundle.namelist()
                self.assertIn("Lazarus-Agent/old_apk/", names)
                self.assertIn("Lazarus-Agent/env/webview2/msedgewebview2.exe", names)
                self.assertIn("Lazarus-Agent/_internal/python310.dll", names)
                self.assertFalse(any(name.endswith(".apk") or "android-sdk" in name or
                                     "snapshot" in name or "key.txt" in name for name in names))

    def test_missing_onedir_runtime_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "env/webview2").mkdir(parents=True)
            with self.assertRaises(FileNotFoundError):
                build(root, root / "readme.md", root / "release.zip")

    def test_existing_release_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "release.zip"
            archive.write_bytes(b"keep")
            with self.assertRaises(FileExistsError):
                build(root, root / "readme.md", archive)
            self.assertEqual(archive.read_bytes(), b"keep")


if __name__ == "__main__":
    unittest.main()
