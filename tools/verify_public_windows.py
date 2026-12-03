"""Extract the public ZIP and test the EXE without a developer toolchain."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.package_public_windows import FOLDER, verify


def isolated_environment(folder: Path, port: int) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("REVIVER_", "LAZARUS_"))
           and key not in {"JAVA_HOME", "ANDROID_HOME", "ANDROID_SDK_ROOT"}}
    for name in ("temp", "fake-local", "fake-roaming"):
        (folder / name).mkdir(exist_ok=True)
    env.update(PATH=str(Path(env.get("SystemRoot", r"C:\Windows")) / "System32"),
               TEMP=str(folder / "temp"), TMP=str(folder / "temp"),
               LOCALAPPDATA=str(folder / "fake-local"),
               APPDATA=str(folder / "fake-roaming"),
               REVIVER_PORT=str(port), LAZARUS_MIGRATE_LEGACY="0")
    return env


def check(archive: Path, extract_to: Path, port: int, receipt: Path, smoke_service: bool) -> dict:
    if smoke_service:
        if type(port) is not int or not 0 <= port <= 65535:
            raise ValueError("Invalid isolated service port")
        with socket.socket() as probe:
            exclusive = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
            if exclusive is not None:
                probe.setsockopt(socket.SOL_SOCKET, exclusive, 1)
            probe.bind(("127.0.0.1", port))
            port = probe.getsockname()[1]
    archive = archive.resolve(strict=True)
    extract_to = extract_to.resolve(strict=False)
    receipt = receipt.resolve(strict=False)
    package = verify(archive)
    if extract_to.exists():
        raise FileExistsError(f"Isolated extraction directory already exists: {extract_to}")
    extract_to.mkdir(parents=True)
    with ZipFile(archive) as bundle:
        bundle.extractall(extract_to)
    folder = extract_to / FOLDER
    exe = folder / "Lazarus-Agent.exe"
    env = isolated_environment(folder, port)
    selftest = folder / "self-test.json"
    run = subprocess.Popen([str(exe), "--self-test", "--self-test-report", str(selftest)],
                           cwd=folder, env=env, stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        run.wait(timeout=120)
    except subprocess.TimeoutExpired as error:
        subprocess.run(["taskkill.exe", "/PID", str(run.pid), "/T", "/F"],
                       capture_output=True, timeout=15,
                       creationflags=subprocess.CREATE_NO_WINDOW)
        raise RuntimeError("Isolated EXE self-test timed out") from error
    if run.returncode or not selftest.is_file():
        raise RuntimeError(f"Isolated EXE self-test failed: {run.returncode}")
    payload = json.loads(selftest.read_text(encoding="utf-8"))
    if (payload.get("version") != package["version"] or
            payload["environment"]["sdk"] is not None or
            payload["environment"]["java"] is not None or
            payload["environment"]["webview2_bundled"] is not True):
        raise ValueError("Public package borrowed host SDK/Java or lacks its WebView2 runtime")
    result = {**package, "extracted_to": str(folder), "self_test_exit": 0,
              "self_test_version": payload["version"], "host_sdk_borrowed": False,
              "host_java_borrowed": False, "webview2_bundled": True}
    if smoke_service:
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                raise RuntimeError(f"Port {port} was already in use")
        process = subprocess.Popen([str(exe)], cwd=folder, env=env,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL,
                                   creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            deadline = time.monotonic() + 45
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    raise RuntimeError(f"Public EXE exited during startup: {process.returncode}")
                try:
                    with urlopen(f"http://127.0.0.1:{port}/api/config", timeout=2) as response:
                        config = json.load(response)
                    break
                except (OSError, ValueError):
                    time.sleep(.4)
            else:
                raise RuntimeError("Public EXE workbench service did not start")
            if config.get("desktop_protocol") != 1:
                raise RuntimeError("Unexpected workbench protocol")
            result["service_ready"] = True
            result["api36_ready_before_download"] = bool(config.get("targets", {}).get("36"))
            with urlopen(f"http://127.0.0.1:{port}/api/runtime", timeout=15) as response:
                runtime = json.load(response)
            target = runtime.get("targets", {}).get("36", {})
            if runtime.get("terms_accepted") is not False or target.get("ready") is not False:
                raise RuntimeError("Fresh public package unexpectedly has a prepared runtime or prior consent")
            if not target.get("networkRequired") or "system-image" not in target.get("missing", []):
                raise RuntimeError("Fresh public package did not report missing Android components")
            request = Request(f"http://127.0.0.1:{port}/api/runtime/prepare",
                              data=b'{"targets":[36],"accept_terms":false}',
                              headers={"Content-Type": "application/json",
                                       "X-Reviver-Token": config["token"]}, method="POST")
            try:
                with urlopen(request, timeout=15):
                    raise RuntimeError("Runtime preparation started without consent")
            except HTTPError as error:
                if error.code != 400:
                    raise RuntimeError(f"Unexpected no-consent response: HTTP {error.code}") from error
            runtime_root = Path(target["runtime"])
            if (runtime_root.parent / "runtime-prepare.json").exists() or (runtime_root / "downloads").exists():
                raise RuntimeError("No-consent request created runtime state or downloads")
            result["runtime_api_ready"] = True
            result["api36_missing_components"] = target["missing"]
            result["download_requires_consent"] = True
        finally:
            if process.poll() is None:
                subprocess.run(["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                               capture_output=True, timeout=15,
                               creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                raise RuntimeError("Test-owned EXE process did not exit")
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--extract-to", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--port", type=int, default=0,
                        help="0 selects an OS-assigned loopback port for the smoke test")
    parser.add_argument("--smoke-service", action="store_true")
    args = parser.parse_args()
    print(json.dumps(check(args.archive, args.extract_to, args.port,
                           args.receipt, args.smoke_service), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
