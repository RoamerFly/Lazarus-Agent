"""The portable stage must exclude runtime state and reject unsafe sources."""
import hashlib
import json
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools.stage_clean_portable import _safe_type, REPARSE_POINT, stage


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class CleanPortableStageTests(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.dist = self.root / "dist"
        self.build = self.root / "build"
        self.build.mkdir()
        (self.dist / "_internal").mkdir(parents=True)
        (self.dist / "env" / "jre").mkdir(parents=True)
        (self.dist / "old_apk").mkdir()
        for name in ("Lazarus-Agent.exe", "portable.flag", "环境自检.cmd", "使用说明.md"):
            (self.dist / name).write_bytes(name.encode())
        (self.dist / "_internal" / "runtime.dll").write_bytes(b"runtime")
        (self.dist / "env" / "jre" / "java.exe").write_bytes(b"java")
        self._write_manifest()

    def _write_manifest(self, *, sha=None):
        data = b"java"
        manifest = {"schema": 1, "files": [{"path": "jre/java.exe", "bytes": len(data),
                                              "sha256": sha or digest(data)}], "bytes": len(data)}
        (self.dist / "env" / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    def _stage(self, name="clean", **kwargs):
        return stage(self.build / name, dist=self.dist, build_root=self.build, **kwargs)

    def test_allowlist_excludes_user_state_and_samples_by_default(self):
        for name in ("data", "runtimes", "output", "temp", "models"):
            path = self.dist / name
            path.mkdir()
            (path / "private.key").write_text("do not copy", encoding="utf-8")
        (self.dist / "old_apk" / "sample.apk").write_bytes(b"sample")
        result = self._stage()
        output = self.build / "clean"
        self.assertEqual(result["included_samples"], [])
        self.assertEqual(result["file_count"], 7)
        self.assertTrue((output / "old_apk").is_dir())
        self.assertEqual(list((output / "old_apk").iterdir()), [])
        self.assertEqual((output / "_internal" / "runtime.dll").read_bytes(), b"runtime")
        self.assertEqual((output / "env" / "jre" / "java.exe").read_bytes(), b"java")
        self.assertFalse(any((output / name).exists()
                             for name in ("data", "runtimes", "output", "temp", "models")))
        receipt = json.loads(Path(result["receipt"]).read_text(encoding="utf-8"))
        self.assertEqual(receipt["exe_sha256"], digest(b"Lazarus-Agent.exe"))
        self.assertEqual(receipt["inventory_sha256"], result["inventory_sha256"])
        self.assertTrue((self.dist / "data" / "private.key").is_file())

    def test_explicit_apk_selection_only_copies_selected_file(self):
        (self.dist / "old_apk" / "selected.apk").write_bytes(b"selected")
        (self.dist / "old_apk" / "other.apk").write_bytes(b"other")
        result = self._stage(samples=("selected.apk",))
        self.assertEqual(result["included_samples"], ["selected.apk"])
        self.assertEqual((self.build / "clean" / "old_apk" / "selected.apk").read_bytes(),
                         b"selected")
        self.assertFalse((self.build / "clean" / "old_apk" / "other.apk").exists())

    def test_unlisted_environment_runtime_state_is_ignored(self):
        (self.dist / "env" / "jre" / "generated.log").write_text("runtime state", encoding="utf-8")
        result = self._stage()
        self.assertEqual(result["ignored_unlisted_env_file_count"], 1)
        self.assertFalse((self.build / "clean" / "env" / "jre" / "generated.log").exists())

    def test_rejects_existing_and_outside_output_without_touching_source(self):
        (self.build / "existing").mkdir()
        with self.assertRaises(FileExistsError):
            self._stage("existing")
        with self.assertRaises(ValueError):
            stage(self.root / "outside", dist=self.dist, build_root=self.build)
        self.assertTrue((self.dist / "Lazarus-Agent.exe").is_file())
        self.assertFalse((self.root / "outside").exists())

    def test_rejects_manifest_mismatch_and_bad_sample_name(self):
        self._write_manifest(sha="0" * 64)
        with self.assertRaises(ValueError):
            self._stage()
        self.assertFalse((self.build / "clean").exists())
        self._write_manifest()
        with self.assertRaises(ValueError):
            self._stage(samples=("../secret.apk",))
        self.assertFalse((self.build / "clean").exists())

    def test_rejects_state_hidden_inside_environment_manifest(self):
        state = self.dist / "env" / "data"
        state.mkdir()
        (state / "private.key").write_bytes(b"secret")
        manifest = {"schema": 1, "files": [
            {"path": "jre/java.exe", "bytes": 4, "sha256": digest(b"java")},
            {"path": "data/private.key", "bytes": 6, "sha256": digest(b"secret")}],
            "bytes": 10}
        (self.dist / "env" / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaises(ValueError):
            self._stage()
        self.assertFalse((self.build / "clean").exists())

    def test_rejects_source_symlink(self):
        target = self.root / "secret.key"
        target.write_bytes(b"secret")
        link = self.dist / "_internal" / "linked.dll"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("This Windows account cannot create symbolic links")
        with self.assertRaisesRegex(ValueError, "重解析链接"):
            self._stage()
        self.assertFalse((self.build / "clean").exists())

    def test_rejects_windows_reparse_attribute_even_without_symlink_api(self):
        file = self.dist / "_internal" / "runtime.dll"
        with patch.object(Path, "lstat", return_value=SimpleNamespace(
                st_mode=stat.S_IFREG, st_file_attributes=REPARSE_POINT)), \
             patch.object(Path, "is_symlink", return_value=False):
            with self.assertRaisesRegex(ValueError, "重解析链接"):
                _safe_type(file, directory=False)


if __name__ == "__main__":
    unittest.main()
