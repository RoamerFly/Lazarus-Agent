"""Build a small, verifiable F01 proposal/source draft without private APKs.

The portable Windows runtime is distributed separately because dist/env is
several gigabytes. This archive is not labeled as the final runnable delivery.
"""
from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "交付/2026-12-03-当前版候选"
PDF_NAME = "遗留软件复活智能体-F01方案候选.pdf"
ARCHIVE_NAME = "重邮GGBond-F01-方案与源码候选.zip"
OMIT_PREFIXES = (".github/", "old_apk/", "交付/", "build/", "dist/", "artifacts/")
OMIT_FILES = {"AGENTS.md", ".gitignore"}
FROZEN_RECEIPTS = {
    "同源对照-v1-一次构建.json": "cb51bff1ad4ee32c64605cf007d8b937c6fb324eef3da97bfe21650429313269",
    "同源对照-v1-Agent.json": "e1e75184e3192c88fc96f714395794d1abe6be070948c8824618a73f5d4aae62",
    "同源对照-v2-一次构建.json": "77aeff87210151f37e7b49136dd41c61307620a4f4f93f4a280695633fd5e5fc",
    "同源对照-v2-Agent.json": "f92a26f7ac37e377f786318dd1b82fa7dc0fcf5dbf4877f88735543b99364476",
    "同源试验-v3-Agent.json": "401625ab993a4d4d252ed0280495c42af1e4a23fb8d1d912921f2f9719c2791a",
    "同源试验-v4-Agent.json": "074717bbbab852fe75cf87e2002db31cb6990118b76ef20a625b9d7f1b21f1e2",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def tracked_files():
    result = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT,
                            check=True, capture_output=True)
    paths = [raw.decode("utf-8") for raw in result.stdout.split(b"\0") if raw]
    return [path for path in sorted(paths)
            if path not in OMIT_FILES and not path.startswith(OMIT_PREFIXES)]


def add(archive, name, data, checksums):
    info = ZipInfo(name, date_time=(2026, 12, 3, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    archive.writestr(info, data)
    checksums[name] = digest(data)


def build(output_dir):
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT).strip():
        raise ValueError("先提交当前源码，再打包候选")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip()
    pdf = output_dir / PDF_NAME
    pdf_meta = output_dir / PDF_NAME.replace(".pdf", ".json")
    for path in (pdf, pdf_meta, ROOT / "dist/Lazarus-Agent.exe", ROOT / "dist/env/manifest.json"):
        if not path.is_file():
            raise FileNotFoundError(path)
    metadata = json.loads(pdf_meta.read_text(encoding="utf-8"))
    pdf_bytes = pdf.read_bytes()
    if metadata["source_commit_at_generation"] != commit[:7] or metadata["sha256"] != digest(pdf_bytes):
        raise ValueError("方案 PDF 未从当前源码提交生成")
    exe_hash = digest((ROOT / "dist/Lazarus-Agent.exe").read_bytes())
    env_hash = digest((ROOT / "dist/env/manifest.json").read_bytes())
    if metadata["exe_sha256"] != exe_hash or metadata["env_manifest_sha256"] != env_hash:
        raise ValueError("方案 PDF 与当前桌面候选不一致")

    evidence = {
        "模拟器设备回执.json": ROOT / "build/f01-p1c-static/fresh-emulator-2026-12-02-r3-device-receipt.json",
        "独立截图验收.json": ROOT / "build/f01-p1c-static/fresh-emulator-2026-12-02-r3-visual.json",
        "同源对照-v1-一次构建.json": ROOT / "build/f01-matched-feedback/one-build/receipt.json",
        "同源对照-v1-Agent.json": ROOT / "build/f01-matched-feedback/agent/receipt.json",
        "同源对照-v2-一次构建.json": ROOT / "build/f01-matched-feedback-v2/one-build/receipt.json",
        "同源对照-v2-Agent.json": ROOT / "build/f01-matched-feedback-v2/agent/receipt.json",
        "同源试验-v3-Agent.json": ROOT / "build/f01-matched-feedback-v3/agent/receipt.json",
        "同源试验-v4-Agent.json": ROOT / "build/f01-matched-feedback-v4/agent/receipt.json",
        "便携环境验证.json": ROOT / "build/f01-portable-verification-2026-12-03-r8.json",
        "桌面程序自检.json": ROOT / "build/f01-exe-selftest-2026-12-03-r8.json",
        "桌面受控启动.json": ROOT / "build/f01-r8-desktop-smoke.json",
        "单元测试.xml": ROOT / "build/f01-pytest-2026-12-03-r8.xml",
        "工作台界面复核.json": ROOT / "build/f01-r8-ui-flow/receipt.json",
        "传感器功能验证.json": ROOT / "build/f01-r8-functional-probe-v2/receipt.json",
    }
    for path in evidence.values():
        if not path.is_file():
            raise FileNotFoundError(path)
    for name, expected in FROZEN_RECEIPTS.items():
        if digest(evidence[name].read_bytes()) != expected:
            raise ValueError("冻结的同源对照回执发生变化：" + name)
    if (metadata["emulator_device_receipt_sha256"] != digest(evidence["模拟器设备回执.json"].read_bytes())
            or metadata["emulator_visual_report_sha256"] != digest(evidence["独立截图验收.json"].read_bytes())
            or metadata["portable_receipt_sha256"] != digest(evidence["便携环境验证.json"].read_bytes())
            or metadata["exe_selftest_sha256"] != digest(evidence["桌面程序自检.json"].read_bytes())
            or metadata["desktop_smoke_sha256"] != digest(evidence["桌面受控启动.json"].read_bytes())
            or metadata["unit_test_report_sha256"] != digest(evidence["单元测试.xml"].read_bytes())
            or metadata["offline_ui_receipt_sha256"] != digest(evidence["工作台界面复核.json"].read_bytes())
            or metadata["offline_functional_receipt_sha256"] != digest(evidence["传感器功能验证.json"].read_bytes())):
        raise ValueError("方案 PDF 与设备或桌面复测回执不一致")

    instructions = ("# F01 方案与源码候选\n\n"
                    f"源码提交：{commit}\n\n"
                    "本压缩包包含当前方案、Git 跟踪的源码与评测记录，以及模拟器与桌面启动回执。"
                    "不包含第三方 APK、私有设备截图、模型密钥、签名私钥、用户数据、CI/Actions 或 Windows 运行环境。\n\n"
                    "当前桌面 EXE 另在完整 dist 目录中；必须连同 dist/env 复制才可迁移。"
                    f"EXE SHA-256：{exe_hash}。环境清单 SHA-256：{env_hash}。"
                    "本包不能单独启动桌面程序，也不是最终平台提交包。\n\n"
                    "模型探索性反馈案例与 P1B 冻结评测条件不同，不得合并计分。"
                    "Sensor Readout 已完成 Android 16 API 36 x86_64 模拟器的基础修复、界面导出和传感器详情页复测；"
                    "本次 EXE 受控启动确认本地服务、原生窗口及退出清理；headless Edge 完成实际界面点击，原生 WebView 点击未单独验收。"
                    "界面测试在完成导出后关闭浏览器驱动时出现异常，见原始回执；另有独立设备复核。"
                    "ARM64 真机、真实传感器读数、通过的同条件对照、非开发者试用、最终视频与后台回执待补。"
                    "本包提供四批同源试验失败回执；v1/v2 四次运行和 v3/v4 Agent 均未生成候选，"
                    "v3/v4 对照组按预注册规则未运行，不计为修复成功。\n\n"
                    "先核对 SHA256SUMS.txt，再阅读方案 PDF、docs/F01-交付验收清单.md 和"
                    "docs/validation/2026-12-02-sensor-flash-vision-loop.md。"
                    "自有可分发演示样本在源码/fixtures/field-route/。\n")

    output_dir.mkdir(parents=True, exist_ok=True)
    archive_path = output_dir / ARCHIVE_NAME
    checksums = {}
    with ZipFile(archive_path, "w") as archive:
        add(archive, "评审说明.md", instructions.encode("utf-8"), checksums)
        add(archive, PDF_NAME, pdf_bytes, checksums)
        add(archive, "方案生成清单.json", pdf_meta.read_bytes(), checksums)
        for name, path in evidence.items():
            add(archive, "证据/" + name, path.read_bytes(), checksums)
        for relative in tracked_files():
            source = ROOT / relative
            if not source.is_file():
                raise FileNotFoundError(source)
            add(archive, "源码/" + relative.replace("\\", "/"), source.read_bytes(), checksums)
        manifest = {"schema": 1, "source_commit": commit, "exe_sha256_external": exe_hash,
                    "env_manifest_sha256_external": env_hash, "files": checksums}
        add(archive, "文件清单.json", (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8"), {})
        lines = [f"{checksum}  {name}" for name, checksum in sorted(checksums.items())]
        add(archive, "SHA256SUMS.txt", ("\n".join(lines) + "\n").encode("utf-8"), {})

    with ZipFile(archive_path) as archive:
        names = set(archive.namelist())
        if names != set(checksums) | {"文件清单.json", "SHA256SUMS.txt"}:
            raise ValueError("压缩包文件清单不一致")
        for name, expected in checksums.items():
            if digest(archive.read(name)) != expected:
                raise ValueError("压缩包文件哈希不一致：" + name)
    result = {"schema": 1, "role": "proposal-and-source-draft-not-runnable",
              "source_commit": commit, "zip": str(archive_path), "zip_sha256": digest(archive_path.read_bytes()),
              "file_count": len(checksums), "exe_sha256_external": exe_hash,
              "env_manifest_sha256_external": env_hash,
              "limitations": ["not final submission", "no portable dist/env", "no third-party APK or private screenshot",
                              "physical ARM64 and final video pending"]}
    archive_path.with_suffix(".json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                                 encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_DIR)
    build(parser.parse_args().output_dir)
