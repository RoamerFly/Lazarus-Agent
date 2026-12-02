"""Click through the current EXE-served workbench against an isolated API 36 emulator.

The PowerShell wrapper owns the EXE lifetime. Playwright uses headless Edge and
the actual frontend assets served by that EXE; it does not claim native WebView
mouse acceptance.
"""
import hashlib
import json
import os
from pathlib import Path
import time

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.environ.get("F01_R9_UI_OUT", ROOT / "build/f01-r9-sensor-ui"))
OUT.mkdir(parents=True, exist_ok=True)
BASE = "http://127.0.0.1:" + os.environ.get("F01_R9_UI_PORT", "18894")
SOURCE = ROOT / "old_apk/Sensor-Readout-2.4.apk"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def state(page):
    return page.evaluate("job")


def snapshot(page, name):
    page.screenshot(path=str(OUT / name), animations="disabled", full_page=True)


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        recording = os.environ.get("F01_R9_VIDEO") == "1"
        page = browser.new_page(viewport={"width": 1600, "height": 1000}, accept_downloads=True,
                                **({"record_video_dir": str(OUT / "video-raw"),
                                    "record_video_size": {"width": 1600, "height": 1000}}
                                   if recording else {}))
        video = page.video
        begun = time.monotonic()
        milestones = {}
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        deadline = time.monotonic() + 60
        while True:
            try:
                page.goto(BASE, wait_until="domcontentloaded", timeout=4000)
                page.locator("#file:not([disabled])").wait_for(timeout=4000)
                page.wait_for_function("typeof config !== 'undefined' && config && config.targets && config.targets['36']", timeout=8000)
                break
            except Exception:
                if time.monotonic() > deadline:
                    raise
                time.sleep(.5)
        config = page.evaluate("config")
        assert config["targets"]["36"] and config["model"] is None
        page.locator("#scopeSummary").click()
        page.locator("#target").select_option("36")
        page.locator("#scopeDialog [data-close-dialog]").click()
        page.locator("#file").set_input_files(str(SOURCE))
        page.wait_for_function("job && job.assessment && job.package.label === 'Sensor Readout'", timeout=60000)
        imported = state(page)
        snapshot(page, "01-imported.png")
        milestones["imported"] = round(time.monotonic() - begun, 2)
        if recording:
            page.wait_for_timeout(1500)

        page.locator('[data-act="original"]').click()
        page.wait_for_function("job && job.status === 'ready' && job.tests && job.tests.length >= 1", timeout=900000)
        original = state(page)
        assert "INSTALL_FAILED_DEPRECATED_SDK_VERSION" in original["tests"][0]["install"]["output"]
        assert page.locator("#runResult").get_attribute("data-tone") == "error"
        snapshot(page, "02-original-failed.png")
        milestones["original_failed"] = round(time.monotonic() - begun, 2)
        if recording:
            page.wait_for_timeout(1500)

        page.locator('[data-act="repair"]').click()
        page.wait_for_function("job && job.status === 'ready' && job.export && job.tests && job.tests.length >= 2", timeout=900000)
        repaired = state(page)
        assert repaired["tests"][-1]["install"]["exit"] == 0
        assert repaired["tests"][-1]["launch"]["exit"] == 0
        assert page.locator("#runResult").get_attribute("data-tone") == "success"
        snapshot(page, "03-repaired.png")
        milestones["repair_passed"] = round(time.monotonic() - begun, 2)
        if recording:
            page.wait_for_timeout(1500)

        page.locator('[data-open-dialog="deliveryDialog"]').click()
        page.locator("#apk:visible").wait_for(timeout=15000)
        with page.expect_download(timeout=60000) as info:
            page.locator("#apk").click()
        downloaded = info.value
        exported = OUT / "exported-ui.apk"
        downloaded.save_as(str(exported))
        snapshot(page, "04-delivery.png")
        milestones["downloaded"] = round(time.monotonic() - begun, 2)
        if recording:
            page.wait_for_timeout(1500)
        assert digest(exported) == repaired["export"]["sha256"]
        assert not errors, errors
        page.close()
        if video:
            recording_path = OUT / "same-exe-workbench.webm"
            video.save_as(str(recording_path))
        browser.close()
        receipt = {
            "exe_sha256": digest(ROOT / "dist/Lazarus-Agent.exe"),
            "input_sha256": digest(SOURCE),
            "job_id": imported["id"], "api": 36, "model": None,
            "frontend": "EXE-served page in headless Edge; not native WebView mouse acceptance",
            "original_install": original["tests"][0]["install"]["output"],
            "candidate_install_exit": repaired["tests"][-1]["install"]["exit"],
            "candidate_launch_exit": repaired["tests"][-1]["launch"]["exit"],
            "export_sha256": digest(exported),
            "page_errors": errors,
            "milestones_seconds": milestones,
            "screenshots": ["01-imported.png", "02-original-failed.png", "03-repaired.png", "04-delivery.png"],
        }
        if video:
            receipt["video_sha256"] = digest(recording_path)
        (OUT / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(receipt, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
