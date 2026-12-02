"""One frozen v0.6.31 P03 Flash comparison; each arm runs in its own process.

The tool uses the current source implementation. It does not claim that the
frozen EXE GUI sent the model request. Raw data and credentials stay local.
"""
from argparse import ArgumentParser
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "fixtures/tea-timer/tea-timer-en.apk"
PROTOCOL = ROOT / "tools/f01-p1-cases.json"
EXE = ROOT / "dist/Lazarus-Agent.exe"
SOURCE_SHA = "1476a30063a68f27a2e3c10d3d99383aeee0afbf5177e09fbc44f36cc6f237da"
PROTOCOL_SHA = "7aae2c9e28c2a3c210515dd78c4b2e28825f7fe91d2b01cdee1725be49842cab"
EXE_SHA = "968b3855183f13d6fb90c77d558bef52603a0de727dd92cd29fd9a3c129df456"
CAP = 60_000
MODES = ("roundtrip", "rules", "agent", "one-build")


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=MODES, required=True)
    parser.add_argument("--key-file", type=Path)
    parser.add_argument("--output-root", type=Path, default=ROOT / "build/f01-p03-v0631-matched")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if digest(SOURCE) != SOURCE_SHA or digest(EXE) != EXE_SHA or digest(PROTOCOL) != PROTOCOL_SHA:
        raise ValueError("冻结的输入 APK、协议或 Windows EXE 哈希已变化")
    protocol = json.loads(PROTOCOL.read_text(encoding="utf-8"))
    case = next(row for row in protocol["cases"] if row["id"] == "P03")
    if protocol["target"] != 36 or protocol["model"] != "deepseek-flash":
        raise ValueError("冻结协议与本轮不一致")
    output_root = args.output_root.resolve()
    if not output_root.is_relative_to((ROOT / "build").resolve()):
        raise ValueError("原始试验数据只能放在被忽略的 build 目录")
    trial = output_root / args.mode
    if trial.exists():
        raise FileExistsError("该组已有记录；不得覆盖或择优重试")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip()
    if dirty:
        raise RuntimeError("先冻结并提交脚本和方案，再执行模型试验")
    metadata = {"case": "P03", "mode": args.mode, "source_sha256": SOURCE_SHA,
                "protocol_sha256": PROTOCOL_SHA, "exe_sha256": EXE_SHA,
                "freeze_commit": head, "target_api": 36, "expected_abi": "x86_64",
                "model": "deepseek-flash" if args.mode in ("agent", "one-build") else None,
                "reasoning_mode": "non-thinking", "model_token_cap": CAP,
                "request": case["request"], "steps": case["steps"],
                "execution": "current Python implementation, not frozen EXE GUI"}
    if args.dry_run:
        print(json.dumps(metadata, ensure_ascii=False))
        return
    if args.mode in ("agent", "one-build"):
        if not args.key_file or not args.key_file.is_file():
            raise FileNotFoundError("本轮需要本地 Flash 凭据文件，勿发到聊天")
        key = args.key_file.read_text(encoding="utf-8-sig").strip()
        if not key:
            raise ValueError("模型凭据文件为空")
    else:
        key = ""
    trial.mkdir(parents=True, exist_ok=False)
    (trial / "freeze.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
                                        encoding="utf-8")
    os.environ["LAZARUS_STORAGE_ROOT"] = str((trial / "storage").resolve())
    os.environ["LAZARUS_MIGRATE_LEGACY"] = "0"
    os.environ["REVIVER_SDK"] = str((ROOT / "dist/env/android-sdk").resolve())
    os.environ["REVIVER_LAB"] = str((output_root / "lab").resolve())
    os.environ["JAVA_HOME"] = str((ROOT / "dist/env/jre").resolve())
    sys.path.insert(0, str(ROOT))
    import feature_agent
    from bench_device import Device, ready
    from tools.run_f01_p1 import run_trial

    if not ready(36):
        raise RuntimeError("专用 Android 16 x86_64 镜像未就绪")
    feature_agent.MAX_MODEL_TOKENS = CAP
    config = ({"url": "https://api.deepseek.com", "model": "deepseek-flash", "key": key,
               "enabled": True, "reasoning_mode": "non-thinking"} if key else {})
    device = Device(allow_existing=False)
    try:
        result = run_trial(case, args.mode, 1, 36, trial, device, config)
    finally:
        device.stop()
    usage = result.get("model_usage") or []
    summary = {"mode": args.mode, "source_sha256": SOURCE_SHA,
               "exe_sha256": EXE_SHA, "freeze_commit": head,
               "model_calls_with_usage": len(usage),
               "reported_total_tokens": sum(row.get("prompt_tokens", 0) + row.get("completion_tokens", 0)
                                            for row in usage),
               "build_attempts": result.get("build_attempts"),
               "behavior_verified": result.get("behavior_verified"),
               "candidate_sha256": (result.get("result") or {}).get("sha256"),
               "candidate_status": result.get("candidate_status"),
               "error": result.get("error")}
    (trial / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
