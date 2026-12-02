"""Exercise a fresh Sensor Readout job against the running frozen EXE backend."""
import hashlib
import json
from pathlib import Path
import time
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build/f01-r9-sensor-workbench"
OUT.mkdir(parents=True, exist_ok=True)
BASE = "http://127.0.0.1:18893"
SOURCE = ROOT / "old_apk/Sensor-Readout-2.4.apk"
EXE = ROOT / "dist/Lazarus-Agent.exe"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def request(path, data=None, token="", content_type="application/json"):
    headers = {"x-reviver-token": token}
    if data is not None:
        headers["Content-Type"] = content_type
    with urlopen(Request(BASE + path, data=data, headers=headers), timeout=90) as response:
        return response.read()


def wait_job(job_id, token, action, seconds=900):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        state = json.loads(request(f"/api/jobs/{job_id}", token=token))
        if state["status"] != "running":
            (OUT / f"{action}-state.json").write_text(
                json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
            return state
        time.sleep(2)
    raise TimeoutError(f"Existing {action} job remains live; inspect {BASE}/api/jobs/{job_id}")


def main():
    deadline = time.monotonic() + 55
    while True:
        try:
            config = json.loads(request("/api/config"))
            break
        except OSError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(.5)
    assert config["desktop_protocol"] == 1 and config["targets"]["36"]
    assert config["model"] is None, "Expected isolated no-model configuration"
    token = config["token"]
    original = SOURCE.read_bytes()
    imported = json.loads(request("/api/import/36", original, token,
                                  "application/octet-stream"))
    assert imported["package"]["sha256"] == digest(original)
    job_id = imported["id"]
    print("imported", job_id, flush=True)
    for action in ("original", "repair"):
        request(f"/api/jobs/{job_id}/action/{action}", b"{}", token)
        state = wait_job(job_id, token, action)
        print(action, state["status"], flush=True)
        assert state["status"] == "ready", f"{action} status: {state['status']}"
    failure = state["tests"][0]["install"]
    assert failure["exit"] != 0 and "INSTALL_FAILED_DEPRECATED_SDK_VERSION" in failure["output"]
    repaired = state["tests"][-1]
    assert repaired["install"]["exit"] == 0
    assert repaired["launch"]["exit"] == 0
    assert repaired["launch"].get("focused_package") == state["package"]["package"]
    assert not any(repaired.get("runtime", {}).get(key) for key in ("java_crash", "native_crash"))
    payload = request(f"/api/jobs/{job_id}/export/apk", token=token)
    (OUT / "exported.apk").write_bytes(payload)
    assert state["export"]["sha256"] == digest(payload)
    receipt = {"exe_sha256": digest(EXE.read_bytes()), "input_sha256": digest(original),
               "job_id": job_id, "model": None, "api": 36,
               "original_install_exit": failure["exit"],
               "original_error": "INSTALL_FAILED_DEPRECATED_SDK_VERSION",
               "candidate_install_exit": repaired["install"]["exit"],
               "candidate_launch_exit": repaired["launch"]["exit"],
               "candidate_focus": repaired["launch"].get("focused_package"),
               "export_sha256": digest(payload), "export_bytes": len(payload),
               "evidence_scope": "EXE backend API; no browser button clicks or feature page acceptance"}
    (OUT / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2),
                                      encoding="utf-8")
    print(json.dumps(receipt, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
