from app_version import APP_VERSION
import hashlib
from pathlib import Path
import tempfile
import time
import threading
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import workbench
import updates_router
from updater import UpdateAsset, UpdateManifest


class UpdatesRouterTests(unittest.TestCase):
    def test_hung_proxy_check_times_out_without_blocking_shutdown(self):
        gate = threading.Event()
        calls = []

        def stalled():
            calls.append(1)
            gate.wait(1)
            return None

        updates_router._check_task = None
        try:
            with patch("updates_router.check_for_update", side_effect=stalled), \
                 patch.object(updates_router, "CHECK_TIMEOUT_SECONDS", 0.02):
                with self.assertRaisesRegex(updates_router.UpdateError, "更新检查超时"):
                    updates_router._bounded_check_for_update()
                with self.assertRaisesRegex(updates_router.UpdateError, "更新检查超时"):
                    updates_router._bounded_check_for_update()
            self.assertEqual(len(calls), 1)
        finally:
            gate.set()
            updates_router._check_task["done"].wait(1)
            updates_router._check_task = None

    def test_about_route_is_mounted_on_loopback_workbench(self):
        client = TestClient(workbench.app, base_url="http://127.0.0.1:8767")
        response = client.get("/api/updates/about")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["developer"], "RoamerFly")
        self.assertEqual(response.json()["version"], APP_VERSION)
        self.assertEqual(response.json()["publication_status"], "local-validation")

    def test_local_validation_check_uses_no_release_request(self):
        client = TestClient(workbench.app, base_url="http://127.0.0.1:8767")
        token = client.get("/api/config").json()["token"]
        headers = {"x-reviver-token": token}
        updates_router._cached.clear()
        with patch("updates_router.check_for_update", side_effect=AssertionError("network access")):
            response = client.post("/api/updates/check?startup=true", headers=headers)
            self.assertEqual(response.status_code, 200)
            self.assertFalse(response.json()["available"])
            self.assertEqual(response.json()["publication_status"], "local-validation")
            download = client.post("/api/updates/download", headers=headers)
            self.assertEqual(download.status_code, 409)
            self.assertIn("暂无发布包", download.json()["detail"])

    def test_post_update_flow_requires_token_and_works_with_loopback_middleware(self):
        client = TestClient(workbench.app, base_url="http://127.0.0.1:8767")
        token = client.get("/api/config").json()["token"]
        content = b"signed update fixture"
        manifest = UpdateManifest("0.2.1", "now", "fixture", {
            "windows-x64-portable-exe": UpdateAsset("fixture.exe", "https://fixture.invalid/fixture.exe", hashlib.sha256(content).hexdigest()),
        })
        with tempfile.TemporaryDirectory() as raw:
            artifact = Path(raw).resolve() / "fixture.exe"
            def fake_download(*_args, **_kwargs):
                artifact.write_bytes(content)
                return artifact
            updates_router._cached.clear(); updates_router._downloads.clear()
            with patch.object(updates_router, "LOCAL_VALIDATION_STAGE", False), \
                 patch("updates_router.check_for_update", return_value=manifest), \
                 patch("updates_router.download_asset", side_effect=fake_download):
                self.assertEqual(client.post("/api/updates/check").status_code, 403)
                checked = client.post("/api/updates/check", headers={"x-reviver-token": token})
                self.assertEqual(checked.status_code, 200)
                started = client.post("/api/updates/download?kind=windows-x64-portable-exe", headers={"x-reviver-token": token})
                self.assertEqual(started.status_code, 200)
                job_id = started.json()["id"]
                for _ in range(30):
                    state = client.get(f"/api/updates/download/{job_id}")
                    if state.json()["ready"]:
                        break
                    time.sleep(.01)
                self.assertTrue(state.json()["ready"])
                self.assertEqual(client.post(f"/api/updates/download/{job_id}/use", headers={"x-reviver-token": token}).status_code, 200)

    def test_install_copies_a_separate_helper_before_starting_it(self):
        content = b"trusted artifact"
        manifest = UpdateManifest("0.2.1", "now", "fixture", {
            "windows-x64-portable-exe": UpdateAsset("fixture.exe", "https://fixture.invalid/fixture.exe", hashlib.sha256(content).hexdigest()),
        })
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw).resolve()
            artifact, target = root / "fixture.exe", root / "Lazarus-Agent.exe"
            artifact.write_bytes(content); target.write_bytes(b"running image")
            class Paths: temp = root / "temp"
            updates_router._cached.clear()
            updates_router._cached.update(manifest=manifest, artifact=artifact, kind="windows-x64-portable-exe")
            with patch.object(updates_router, "LOCAL_VALIDATION_STAGE", False), \
                 patch.object(updates_router.sys, "frozen", True, create=True), \
                 patch.object(updates_router.sys, "executable", str(target)), \
                 patch("updates_router.configure_environment", return_value=Paths()), \
                 patch("updates_router.subprocess.Popen") as launched:
                result = updates_router.install()
            self.assertTrue(result["close_app"])
            command = launched.call_args.args[0]
            helper = Path(command[0])
            self.assertNotEqual(helper, target)
            self.assertTrue(helper.is_file())
            self.assertEqual(command[command.index("--source-sha256") + 1], hashlib.sha256(content).hexdigest())


if __name__ == "__main__":
    unittest.main()
