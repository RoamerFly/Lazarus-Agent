"""Run one frozen, matched Sensor Readout feedback trial with DeepSeek Flash.

Run each mode in a separate process. Model credentials never enter receipts.
This harness exercises the generic Agent; it adds no APK-specific edit rule.
"""
from argparse import ArgumentParser
import base64
from contextlib import nullcontext
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "artifacts/verified/Sensor-Readout-2.4-Flash首轮-Android16模拟器.apk"
SCREEN = ROOT / "build/f01-p1c-static/flash-first-candidate-feedback.png"
SOURCE_SHA = "09405311377eda664f93922725d2ffc3ed319381013f7dda5cf8a2f0765348e8"
SCREEN_SHA = "5f44fbd1c4f3e653be5c05d23b29d6e47988c9a69747f4878e22099d6345f839"
PROMPT = ("这是第一轮在 Android 16 能安装并打开的修复包。进入加速度传感器详情页后，"
          "X/Y/Z 三轴图例与采样率都看不到（见截图）。请在不隐藏任何一项、不把读数写成固定值的前提下，"
          "修复布局，使图例、采样率和持续更新的曲线都可见。生成可在 Android 16 复测的 APK。")
TOKEN_CAP = 60_000


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("one-build", "agent"), required=True)
    parser.add_argument("--key-file", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, default=ROOT / "build/f01-matched-feedback")
    parser.add_argument("--reasoning-mode", choices=("thinking", "non-thinking"), default="thinking")
    parser.add_argument("--token-cap", type=int, default=TOKEN_CAP)
    parser.add_argument("--dry-run", action="store_true", help="validate inputs without reading key or calling model")
    args = parser.parse_args()
    if not 10_000 <= args.token_cap <= TOKEN_CAP:
        raise ValueError("模型 token 限额必须在 10,000 到 60,000 之间")
    if digest(SOURCE) != SOURCE_SHA or digest(SCREEN) != SCREEN_SHA:
        raise ValueError("冻结输入的 SHA-256 不符")
    if not (ROOT / "dist/env/android-sdk/platform-tools/adb.exe").is_file():
        raise FileNotFoundError("项目便携 SDK 不完整")
    trial = args.output_root / args.mode
    if (trial / "receipt.json").exists() or (trial / "agent-trace.json").exists():
        raise RuntimeError("此模式已有记录；保留原轮次，不覆盖或重试")
    if args.dry_run:
        print(json.dumps({"mode": args.mode, "source_sha256": SOURCE_SHA,
                          "screen_sha256": SCREEN_SHA, "model": "deepseek-flash",
                          "reasoning_mode": args.reasoning_mode,
                          "token_cap": args.token_cap, "output": str(trial)}, ensure_ascii=False))
        return

    key = args.key_file.read_text(encoding="utf-8-sig").strip()
    if not key:
        raise ValueError("模型密钥文件为空")
    trial.mkdir(parents=True, exist_ok=False)
    os.environ["LAZARUS_STORAGE_ROOT"] = str((trial / "storage").resolve())
    os.environ["LAZARUS_MIGRATE_LEGACY"] = "0"
    os.environ["REVIVER_SDK"] = str((ROOT / "dist/env/android-sdk").resolve())
    os.environ["JAVA_HOME"] = str((ROOT / "dist/env/jre").resolve())
    sys.path.insert(0, str(ROOT))

    import bench_device
    import feature_agent
    from agent_device import AgentDevice
    from model_tools import ModelToolError
    from tools.run_f01_p1 import one_build_dispatch

    class FixedScreenTester(AgentDevice):
        def test(self, artifact, expected_hash, *, capture_ui=True):
            facts = __import__("diagnose").inspect_package(artifact, self.tools)
            serial = self.device.ensure(self.owner, self.api, self.progress, facts["native_abis"])
            if serial != f"emulator-{bench_device.PORT[36]}":
                raise RuntimeError("本试验仅允许专用 API 36 x86_64 模拟器")
            bench_device.shell(serial, "wm", "size", "1260x2800")
            bench_device.shell(serial, "wm", "density", "480")
            return super().test(artifact, expected_hash, capture_ui=capture_ui)

    feature_agent.MAX_MODEL_TOKENS = args.token_cap
    config = {"url": "https://api.deepseek.com", "model": "deepseek-flash",
              "key": key, "enabled": True, "reasoning_mode": args.reasoning_mode}
    screenshot = "data:image/png;base64," + base64.b64encode(SCREEN.read_bytes()).decode("ascii")
    device = bench_device.Device(allow_existing=False)
    owner = "f01-matched-feedback-" + args.mode
    tester = FixedScreenTester(device, owner, 36, bench_device.TOOLS, lambda message: progress(message))
    receipt = {"protocol": "2026-12-02-f01-matched-feedback", "mode": args.mode,
               "source_sha256": SOURCE_SHA, "feedback_image_sha256": SCREEN_SHA,
               "request": PROMPT, "model": "deepseek-flash", "model_token_cap": args.token_cap,
               "reasoning_mode": args.reasoning_mode,
               "target_api": 36, "resolution": [1260, 2800], "density": 480,
               "build_feedback_allowed": args.mode == "agent", "started": time.time()}

    def progress(message):
        with (trial / "progress.log").open("a", encoding="utf-8") as stream:
            stream.write(str(message)[:800] + "\n")

    original_dispatch = feature_agent.Session.dispatch

    def first_build(session, name, arguments):
        return one_build_dispatch(original_dispatch, session, name, arguments)

    try:
        context = (patch.object(feature_agent.Session, "dispatch", first_build)
                   if args.mode == "one-build" else nullcontext())
        with context:
            result = feature_agent.run(SOURCE, trial / "candidate.apk", bench_device.TOOLS,
                                       36, SOURCE_SHA, PROMPT, config, progress,
                                       tester=tester, feedback_image=screenshot)
        receipt.update(outcome=result.get("outcome"), model_calls=result.get("model_calls"),
                       model_usage=result.get("model_usage"), model_versions=result.get("model_versions"),
                       build_count=result.get("build_count"),
                       candidate_sha256=result.get("sha256"), summary=result.get("summary"))
    except (Exception, KeyboardInterrupt) as exc:
        receipt.update(outcome="error", error_type=type(exc).__name__,
                       error=str(exc).replace(key, "<redacted>")[:500])
    finally:
        if device.serial == f"emulator-{bench_device.PORT[36]}":
            try:
                bench_device.shell(device.serial, "wm", "size", "reset")
                bench_device.shell(device.serial, "wm", "density", "reset")
            except Exception:
                pass
        device.stop()
        trace = trial / "agent-trace.json"
        if trace.is_file():
            saved = json.loads(trace.read_text(encoding="utf-8"))
            receipt.setdefault("model_calls", saved.get("model_calls"))
            receipt.setdefault("model_usage", saved.get("model_usage"))
            receipt.setdefault("model_versions", saved.get("model_versions"))
            receipt.setdefault("build_count", saved.get("build_count"))
            receipt["agent_trace_sha256"] = digest(trace)
        candidate = trial / "candidate.apk"
        receipt["candidate_exists"] = candidate.is_file()
        if candidate.is_file():
            receipt["candidate_file_sha256"] = digest(candidate)
        receipt["duration_seconds"] = round(time.time() - receipt["started"], 1)
        (trial / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8")
    print(json.dumps({key: receipt.get(key) for key in
                      ("mode", "outcome", "model_calls", "model_usage", "build_count",
                       "candidate_exists", "candidate_file_sha256", "duration_seconds", "error_type")},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
