"""Local Git provenance for bounded, frozen Flash trials (no network/model)."""
from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import run_open_feature_flash_case as first_trial
import continue_open_feature_flash_case as continuation


def git(*args, cwd=None):
    isolated_env = {key: value for key, value in os.environ.items()
                    if not key.startswith("GIT_CONFIG_")}
    try:
        return subprocess.check_output(["git", *map(str, args)], cwd=cwd,
                                       text=True, encoding="utf-8", errors="replace",
                                       stderr=subprocess.PIPE, env=isolated_env).strip()
    except subprocess.CalledProcessError as exc:
        raise AssertionError(f"local git command failed: {exc.stderr.strip()}") from exc


class FrozenGitProvenanceTests(unittest.TestCase):
    def setUp(self):
        isolated_env = {key: value for key, value in os.environ.items()
                        if not key.startswith("GIT_CONFIG_")}
        env_patch = patch.dict(os.environ, isolated_env, clear=True)
        env_patch.start()
        self.addCleanup(env_patch.stop)
        (ROOT / "build").mkdir(exist_ok=True)
        self.temp = TemporaryDirectory(dir=ROOT / "build")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bare = self.root / "origin.git"
        self.work = self.root / "work"
        git("init", "--bare", "--initial-branch=main", self.bare)
        git("clone", self.bare, self.work)
        self._identity(self.work)
        self._commit(self.work, "initial")
        git("push", "-u", "origin", "main", cwd=self.work)

    @staticmethod
    def _identity(path):
        git("config", "user.name", "Frozen Trial", cwd=path)
        git("config", "user.email", "trial@example.invalid", cwd=path)

    @staticmethod
    def _commit(path, text):
        (path / "sample.txt").write_text(text + "\n", encoding="utf-8")
        git("add", "sample.txt", cwd=path)
        git("commit", "-m", text, cwd=path)

    def _remote_commit(self):
        other = self.root / "other"
        git("clone", self.bare, other)
        self._identity(other)
        self._commit(other, "remote update")
        git("push", "origin", "main", cwd=other)
        git("fetch", "origin", cwd=self.work)

    def test_synced_commit_is_accepted_in_strict_mode(self):
        result = first_trial.git_provenance(self.work)
        self.assertEqual(result["git_head"], result["git_upstream"])
        self.assertEqual(result["git_upstream_ref"], "origin/main")
        self.assertEqual(result["git_tree"], git("rev-parse", "HEAD^{tree}", cwd=self.work))
        self.assertEqual((result["git_ahead"], result["git_behind"]), (0, 0))
        self.assertFalse(result["unpublished_local_commit"])

    def test_clean_ahead_requires_explicit_local_mode(self):
        self._commit(self.work, "local update")
        with self.assertRaisesRegex(RuntimeError, "Push the frozen case"):
            first_trial.git_provenance(self.work)
        result = first_trial.git_provenance(self.work, allow_unpushed=True)
        self.assertEqual((result["git_ahead"], result["git_behind"]), (1, 0))
        self.assertNotEqual(result["git_head"], result["git_upstream"])
        self.assertTrue(result["unpublished_local_commit"])

    def test_dirty_tree_rejected_even_in_local_mode(self):
        self._commit(self.work, "local update")
        (self.work / "sample.txt").write_text("dirty\n", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "Commit the frozen case"):
            first_trial.git_provenance(self.work, allow_unpushed=True)

    def test_behind_and_diverged_branches_rejected(self):
        self._remote_commit()
        with self.assertRaisesRegex(RuntimeError, "strictly ahead"):
            first_trial.git_provenance(self.work, allow_unpushed=True)
        self._commit(self.work, "divergent local update")
        with self.assertRaisesRegex(RuntimeError, "strictly ahead"):
            first_trial.git_provenance(self.work, allow_unpushed=True)

    def test_preflight_cli_passes_local_mode_to_both_runners(self):
        with patch.object(first_trial, "preflight", return_value=({}, Path("source.apk"), {})) as mocked:
            with patch.object(sys, "argv", ["first", "--case", "case.json", "--out", "build/out",
                                            "--baseline-receipt", "baseline.json", "--preflight",
                                            "--allow-unpushed"]), redirect_stdout(StringIO()):
                self.assertEqual(first_trial.main(), 0)
            self.assertIs(mocked.call_args.args[-1], True)
        with patch.object(continuation, "preflight", return_value=({}, {}, {}, {})) as mocked:
            with patch.object(sys, "argv", ["next", "--feedback", "feedback.json", "--out",
                                            "build/next", "--preflight", "--allow-unpushed"]), \
                    redirect_stdout(StringIO()):
                self.assertEqual(continuation.main(), 0)
            self.assertIs(mocked.call_args.args[-1], True)


if __name__ == "__main__":
    unittest.main()
