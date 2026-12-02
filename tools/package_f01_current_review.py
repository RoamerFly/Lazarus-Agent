"""Package the current F01 technical review evidence without private APKs.

This archive is supplementary engineering material. It is not the official
"application and support" ZIP, which requires the restricted F01 DOCX form.
"""
from __future__ import annotations

from argparse import ArgumentParser
import hashlib
import io
import json
from pathlib import Path
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / "交付/2026-12-03-当前版候选/遗留软件复活智能体-F01方案候选-v0.6.31.pdf"
VIDEO = ROOT / "build/f01-r10-sensor-ui-video/同版界面操作精剪.mp4"
EXE = ROOT / "dist/Lazarus-Agent.exe"
WINDOWS_ZIP = ROOT / "交付/2026-12-03-当前版候选/Lazarus-Agent-windows-x64-online-v0.6.31.zip"
AGENT_ACCEPTANCE = ROOT / "build/f01-p03-v0631-matched/agent/acceptance.json"
CONTROL_ACCEPTANCE = ROOT / "build/f01-p03-v0631-matched/one-build/acceptance.json"
EXE_STUB_RECEIPT = ROOT / "build/f01-exe-agent-stub-v0631/receipt.json"
EXPECTED = {
    EXE: "968b3855183f13d6fb90c77d558bef52603a0de727dd92cd29fd9a3c129df456",
    WINDOWS_ZIP: "6ad7d661cc470ba58001fec0e4a4b6e6e85ba25e6e04e27ee120a6177ad274eb",
    PDF: "956c0bb92d1634cad06f900a2972fcbf445ca110c317c5f19dac7ebf8c7df9d1",
    VIDEO: "15ea4368940974a3eb021dbe572673bd5b86aae80f186d9d5b847e10be2b2359",
    AGENT_ACCEPTANCE: "4379505adf5a6b9235874c29b31d80878aca6624306ee5ff7cf34822cbefe696",
    CONTROL_ACCEPTANCE: "ae44d0a88d61e6f09e83cc6435142e610ff85d37b574c349378b22e9a9f420aa",
    EXE_STUB_RECEIPT: "390299db720022e906036dfcdd7f16122df284a4e4bf5e64091767dcf688bb4f",
}
SKIP_PREFIXES = (".github/", "old_apk/", "dist/", "build/", "artifacts/", "交付/")
SKIP_FILES = frozenset({"AGENTS.md", ".gitignore"})


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=ROOT)


def source_archive() -> tuple[str, bytes, int]:
    commit = git("rev-parse", "HEAD").decode().strip()
    original = git("archive", "--format=zip", "HEAD")
    output = io.BytesIO()
    count = 0
    with ZipFile(io.BytesIO(original)) as source, ZipFile(output, "w", ZIP_DEFLATED, compresslevel=6) as result:
        for name in sorted(source.namelist()):
            if name.endswith("/") or name in SKIP_FILES or name.startswith(SKIP_PREFIXES):
                continue
            if name.startswith("/") or ".." in Path(name).parts or "\\" in name:
                raise ValueError("Source archive has an unsafe path: " + name)
            if name.lower().endswith(".apk") and not name.startswith("fixtures/"):
                raise ValueError("Source archive contains a non-fixture APK: " + name)
            result.writestr(name, source.read(name))
            count += 1
    if count < 200:
        raise ValueError("Unexpectedly incomplete tracked source archive")
    return commit, output.getvalue(), count


def build(output: Path) -> dict:
    output = output.resolve()
    if output.exists():
        raise FileExistsError(output)
    if git("status", "--porcelain").strip():
        raise RuntimeError("Commit and push the current source before freezing review material")
    for path, expected in EXPECTED.items():
        if not path.is_file() or file_digest(path) != expected:
            raise ValueError("Frozen release or evidence changed: " + str(path))
    commit, source, source_count = source_archive()
    if (ROOT / "app_version.py").read_text(encoding="utf-8").find('APP_VERSION = "0.6.31"') < 0:
        raise ValueError("Source is no longer v0.6.31")
    report = json.loads(EXE_STUB_RECEIPT.read_text(encoding="utf-8"))
    if (report["exe_sha256"] != EXPECTED[EXE] or report["real_model_calls"] != 0 or
            report["acceptance"]["status"] != "behavior-verified"):
        raise ValueError("EXE stub receipt no longer describes the frozen build")
    agent = json.loads(AGENT_ACCEPTANCE.read_text(encoding="utf-8"))
    control = json.loads(CONTROL_ACCEPTANCE.read_text(encoding="utf-8"))
    if agent["status"] != control["status"] != "behavior-verified":
        raise ValueError("P03 comparison evidence changed")

    note = ("# F01 v0.6.31 技术复核附件\n\n"
            f"源码提交：{commit}\n"
            f"同版 EXE SHA-256：{EXPECTED[EXE]}\n"
            f"Windows 公开 ZIP SHA-256：{EXPECTED[WINDOWS_ZIP]}\n\n"
            "本包提供四页方案、同版工作台页面录像、当前源码和可复核的自有样本验收回执。"
            "Windows 程序另从 GitHub v0.6.31 预发布页下载；本包不含 EXE、第三方 APK、"
            "Android SDK、密钥或私人设备截图。\n\n"
            "P03 是当前源码的真实 DeepSeek Flash 对照：Agent 与同模型一次构建均通过四步行为，"
            "不能据此称 Agent 更优。EXE 协议桩只验证打包工具链，不能作为模型自主决策成绩。"
            "Sensor Readout 的第三方 APK 只在本机测试；模拟器证据见源码内的验证文档。"
            "Android 16 ARM64 真机和非开发者试用仍待补。\n\n"
            "本附件不是官网必填的申报书压缩包。官方 F01 DOCX 模板尚未取得，"
            "四页方案 PDF 不能代替该模板。\n")
    files = {
        "评审说明.md": note.encode("utf-8"),
        "F01-当前源码.zip": source,
        "遗留软件复活智能体-F01方案候选-v0.6.31.pdf": PDF.read_bytes(),
        "同版工作台页面演示.mp4": VIDEO.read_bytes(),
        "证据/P03-Agent-独立验收.json": AGENT_ACCEPTANCE.read_bytes(),
        "证据/P03-一次构建-独立验收.json": CONTROL_ACCEPTANCE.read_bytes(),
        "证据/EXE-本地模型协议桩-回执.json": EXE_STUB_RECEIPT.read_bytes(),
    }
    checksums = {name: digest(data) for name, data in files.items()}
    manifest = {"schema": 1, "role": "f01-technical-review-supplement-not-official-submission",
                "source_commit": commit, "app_version": "0.6.31", "source_file_count": source_count,
                "exe_sha256_external": EXPECTED[EXE],
                "windows_zip_sha256_external": EXPECTED[WINDOWS_ZIP], "files": checksums}
    files["文件清单.json"] = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    files["SHA256SUMS.txt"] = ("\n".join(f"{value}  {name}" for name, value in sorted(checksums.items())) + "\n").encode("utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", ZIP_DEFLATED, compresslevel=6) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    with ZipFile(output) as archive:
        if archive.testzip() is not None or set(archive.namelist()) != set(files):
            raise ValueError("Technical archive structure is invalid")
        for name, data in files.items():
            if archive.read(name) != data:
                raise ValueError("Technical archive bytes changed: " + name)
        with ZipFile(io.BytesIO(archive.read("F01-当前源码.zip"))) as source_zip:
            names = source_zip.namelist()
            if len(names) != source_count or any(n.startswith(SKIP_PREFIXES) or n in SKIP_FILES for n in names):
                raise ValueError("Filtered source archive is invalid")
    receipt = {"schema": 1, "source_commit": commit, "archive": str(output),
               "archive_sha256": file_digest(output), "archive_bytes": output.stat().st_size,
               "source_file_count": source_count, "files": checksums,
               "official_form_included": False, "submitted": False}
    output.with_suffix(".json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    return receipt


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=ROOT / "交付/2026-12-03-当前版候选/重邮GGBond-F01-v0.6.31-技术复核附件.zip")
    args = parser.parse_args()
    print(json.dumps(build(args.output), ensure_ascii=False))
