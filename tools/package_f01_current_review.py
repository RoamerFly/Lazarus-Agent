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
PDF = ROOT / "交付/2026-12-03-当前版候选/遗留软件复活智能体-F01方案候选-v0.6.31-flash-feedback.pdf"
GUIDE = ROOT / "初赛复核说明.md"
VIDEO = ROOT / "build/f01-r10-sensor-ui-video/同版界面操作精剪.mp4"
EXE = ROOT / "dist/Lazarus-Agent.exe"
WINDOWS_ZIP = ROOT / "交付/2026-12-03-当前版候选/Lazarus-Agent-windows-x64-online-v0.6.31.zip"
AGENT_ACCEPTANCE = ROOT / "build/f01-p03-v0631-matched/agent/acceptance.json"
CONTROL_ACCEPTANCE = ROOT / "build/f01-p03-v0631-matched/one-build/acceptance.json"
EXE_STUB_RECEIPT = ROOT / "build/f01-exe-agent-stub-v0631/receipt.json"
FEEDBACK_STUB_RECEIPT = ROOT / "build/f01-exe-feedback-stub-v0631/receipt.json"
FLASH_DRAFT_TRACE = ROOT / "build/f01-exe-feedback-flash-v0631-cap30/storage/data/jobs/e2dcc46984394563975ac924b033197d/feature-candidates/7fc16a33333544cd918b6fab12607c6b/agent-trace.json"
FLASH_RECOVERY_RECEIPT = ROOT / "build/f01-exe-feedback-flash-v0631-cap30/recovery-receipt.json"
FLASH_RECOVERED_APK = ROOT / "build/f01-exe-feedback-flash-v0631-cap30/recovered-candidate.apk"
FLASH_FINAL_RECEIPT = ROOT / "build/f01-exe-feedback-flash-v0631-final/receipt.json"
FLASH_FINAL_TRACE = ROOT / "build/f01-exe-feedback-flash-v0631-final/storage/data/jobs/191632cb66174d83bde0de8922824321/feature-candidates/55b21f4f1855471983151d2c5e42664e/agent-trace.json"
FLASH_FINAL_APK = ROOT / "build/f01-exe-feedback-flash-v0631-final/repaired-candidate.apk"
FLASH_SOURCE_APK = ROOT / "fixtures/tea-timer/tea-timer-en.apk"
FLASH_FIRST_APK = ROOT / "build/f01-exe-feedback-flash-v0631-final/first-candidate.apk"
REPLAY_RECEIPT = ROOT / "build/f01-reviewer-replay-ui/receipt.json"
REPLAY_FAILED_SCREEN = ROOT / "build/f01-reviewer-replay-ui/failed.png"
REPLAY_REPAIRED_SCREEN = ROOT / "build/f01-reviewer-replay-ui/repaired.png"
EXPECTED = {
    EXE: "968b3855183f13d6fb90c77d558bef52603a0de727dd92cd29fd9a3c129df456",
    WINDOWS_ZIP: "6ad7d661cc470ba58001fec0e4a4b6e6e85ba25e6e04e27ee120a6177ad274eb",
    PDF: "589670cd036124c6f3162d9f0456c4e0b825707d68e3476b9d292b12443830f8",
    VIDEO: "15ea4368940974a3eb021dbe572673bd5b86aae80f186d9d5b847e10be2b2359",
    AGENT_ACCEPTANCE: "4379505adf5a6b9235874c29b31d80878aca6624306ee5ff7cf34822cbefe696",
    CONTROL_ACCEPTANCE: "ae44d0a88d61e6f09e83cc6435142e610ff85d37b574c349378b22e9a9f420aa",
    EXE_STUB_RECEIPT: "390299db720022e906036dfcdd7f16122df284a4e4bf5e64091767dcf688bb4f",
    FEEDBACK_STUB_RECEIPT: "cb6a1c877f0463fa874fc1f14874d40865eb83f325eb64fb30b52fd339193c8c",
    FLASH_DRAFT_TRACE: "34dfc144ea258fcefaafdaa5402e0f93e5db83ff6e6a08191f08aa05df5e76ce",
    FLASH_RECOVERY_RECEIPT: "4ac0073c9578a5bad216c920612d8cf6477c98e778febf8ff7ffab9a7279a4ce",
    FLASH_RECOVERED_APK: "7b04eac9483f1c0ec9afcc74467cacd7bfeceaf64fbba68ec740bfd53b14a234",
    FLASH_FINAL_RECEIPT: "053479e1fa32abb9383b935aa43d38bf433963d9d30296b9616648e8cc0606c8",
    FLASH_FINAL_TRACE: "bd30ac9ece55d8cd782a7bd6d5bca2724b7728ad094342417ca4f0870cde5f62",
    FLASH_FINAL_APK: "5c83df7af0ef3db3ee7ea86b8891421be290a2898015dfb22fd19ba7fc3430ae",
    FLASH_SOURCE_APK: "1476a30063a68f27a2e3c10d3d99383aeee0afbf5177e09fbc44f36cc6f237da",
    FLASH_FIRST_APK: "f94ef45394ef38cd0e2dfd29d1137fe161374ef709830539ebf4855363f6fc2a",
    REPLAY_RECEIPT: "fc4487b698de4642a3c49d5b2ce373d1792226e3d77132e4962e2d9e9ee2076d",
    REPLAY_FAILED_SCREEN: "a7853fa2b68d892d34c37a451ebfd503b215b142dbbfd7c8cf36ee07a072f26f",
    REPLAY_REPAIRED_SCREEN: "7f1e774a78ffd3dfde8620c8028f49b4753d1d25cc291cb3f57418b6e1ef391c",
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


def default_output() -> Path:
    commit = git("rev-parse", "--short=12", "HEAD").decode("ascii").strip()
    return ROOT / "交付/2026-12-03-当前版候选" / f"重邮GGBond-F01-v0.6.31-技术复核附件-{commit}.zip"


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
    if git("rev-parse", "HEAD").strip() != git("rev-parse", "@{upstream}").strip():
        raise RuntimeError("Push the current commit before freezing review material")
    if GUIDE.read_bytes().replace(b"\r\n", b"\n") != git("show", "HEAD:初赛复核说明.md"):
        raise ValueError("Review guide differs from the pushed source commit")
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
    feedback = json.loads(FEEDBACK_STUB_RECEIPT.read_text(encoding="utf-8"))
    if (feedback["exe_sha256"] != EXPECTED[EXE] or feedback["real_model_calls"] != 0 or
            feedback["first"]["acceptance_status"] != "incomplete" or
            feedback["second"]["acceptance_status"] != "behavior-verified" or
            feedback["second"]["source_sha256"] != feedback["first"]["candidate_sha256"] or
            feedback["first"]["screenshot_sha256"] != feedback["second"]["feedback_image_sha256"]):
        raise ValueError("EXE feedback stub receipt does not prove the two-round chain")
    recovery = json.loads(FLASH_RECOVERY_RECEIPT.read_text(encoding="utf-8"))
    trace = json.loads(FLASH_DRAFT_TRACE.read_text(encoding="utf-8"))
    tools = [row.get("tool") for row in trace["tools"] if row.get("ok") is True]
    if (recovery["exe_sha256"] != EXPECTED[EXE] or recovery["new_model_calls"] != 0 or
            recovery["draft_trace_sha256"] != EXPECTED[FLASH_DRAFT_TRACE] or
            recovery["candidate_sha256"] != EXPECTED[FLASH_RECOVERED_APK] or
            recovery["acceptance_status"] != "behavior-verified" or
            recovery["candidate_acceptance"]["function"] != "passed" or
            not {"replace_text", "build_apk", "test_apk", "device_action"}.issubset(tools) or
            not any(row.get("model") == "deepseek-flash" for row in trace["model_versions"])):
        raise ValueError("Flash draft and scripted recovery do not match the frozen evidence")
    final = json.loads(FLASH_FINAL_RECEIPT.read_text(encoding="utf-8"))
    final_trace = json.loads(FLASH_FINAL_TRACE.read_text(encoding="utf-8"))
    live_tools = [row.get("tool") for row in final_trace["tools"] if row.get("ok") is True]
    if (final["exe_sha256"] != EXPECTED[EXE] or final["source_sha256"] != EXPECTED[FLASH_SOURCE_APK]
            or final["first"]["candidate_sha256"] != EXPECTED[FLASH_FIRST_APK]
            or final["real_model_calls"] != 9
            or final["real_model_reported_tokens"] != 41196 or final["stub_error"] is not None
            or final["first"]["acceptance_status"] != "incomplete"
            or final["second"]["acceptance_status"] != "behavior-verified"
            or final["second"]["candidate_sha256"] != EXPECTED[FLASH_FINAL_APK]
            or final["second"]["source_sha256"] != final["first"]["candidate_sha256"]
            or final["second"]["feedback_image_sha256"] != final["first"]["screenshot_sha256"]
            or final_trace["model_calls"] != 9 or final_trace["outcome"]["outcome"] != "candidate"
            or not any(row.get("model") == "deepseek-flash" for row in final_trace["model_versions"])
            or not {"replace_text", "build_apk", "test_apk", "device_action", "finish"}.issubset(live_tools)):
        raise ValueError("Completed EXE Flash feedback trial changed")
    replay = json.loads(REPLAY_RECEIPT.read_text(encoding="utf-8"))
    cases = replay.get("cases") or []
    if not (replay.get("exe_sha256") == EXPECTED[EXE]
            and replay.get("archive_sha256") == "a1dcae759876c3d4d6e52dd8d0995eaae7de05be9c6a3aae8f8b851b502badcc"
            and replay.get("model_calls") == 0 and not replay.get("error") and len(cases) == 2
            and cases[0]["import_sha256"] == cases[0]["installed_sha256"] == EXPECTED[FLASH_FIRST_APK]
            and cases[1]["import_sha256"] == cases[1]["installed_sha256"] == EXPECTED[FLASH_FINAL_APK]
            and cases[0]["screen_sha256"] == EXPECTED[REPLAY_FAILED_SCREEN]
            and cases[1]["screen_sha256"] == EXPECTED[REPLAY_REPAIRED_SCREEN]
            and [row["expected"] for row in cases[0]["observations"]] == ["Brew 1 started"]
            and [row["expected"] for row in cases[1]["observations"]] == ["第1次计时已启动", "第2次计时已启动"]):
        raise ValueError("Public reviewer ZIP replay evidence changed")
    agent = json.loads(AGENT_ACCEPTANCE.read_text(encoding="utf-8"))
    control = json.loads(CONTROL_ACCEPTANCE.read_text(encoding="utf-8"))
    if agent["status"] != "behavior-verified" or control["status"] != "behavior-verified":
        raise ValueError("P03 comparison evidence changed")

    note = ("# F01 v0.6.31 技术复核附件\n\n"
            f"源码提交：{commit}\n"
            f"同版 EXE SHA-256：{EXPECTED[EXE]}\n"
            f"Windows 公开 ZIP SHA-256：{EXPECTED[WINDOWS_ZIP]}\n\n"
            "本包提供四页方案、同版工作台页面录像、当前源码、自有样本 APK 和可复核的验收回执。"
            "Windows 程序另从 GitHub v0.6.31 预发布页下载；本包不含 EXE、第三方 APK、"
            "Android SDK、密钥或私人设备截图。\n\n"
            "P03 是当前源码的真实 DeepSeek Flash 对照：Agent 与同模型一次构建均通过四步行为，"
            "不能据此称 Agent 更优。EXE 协议桩只验证打包工具链，不能作为模型自主决策成绩。"
            "早期 Flash 草稿由真实模型修改、回编和设备点击；其 APK 由固定收尾恢复，不能称完整自主续修。"
            "新增的发布版 EXE 试验让真实 Flash 根据设备截图自行编辑、回编、安装、点击并结束；"
            "独立验收四步通过，但只覆盖自有纯 Java 样本与 Android 16 x86_64 模拟器。"
            "示例目录依次提供该试验的原包、首轮失败候选和第二轮修复候选，"
            "可用本包根目录的《初赛复核说明.md》按哈希和界面复跑。"
            "另附从前一版公开技术 ZIP 解压后零模型调用复跑的设备回执与前后截图。"
            "Sensor Readout 的第三方 APK 只在本机测试；模拟器证据见源码内的验证文档。"
            "Android 16 ARM64 真机和非开发者试用仍待补。\n\n"
            "本附件不是官网必填的申报书压缩包。官方 F01 DOCX 模板尚未取得，"
            "四页方案 PDF 不能代替该模板。\n")
    files = {
        "评审说明.md": note.encode("utf-8"),
        "初赛复核说明.md": GUIDE.read_bytes(),
        "F01-当前源码.zip": source,
        PDF.name: PDF.read_bytes(),
        "同版工作台页面演示.mp4": VIDEO.read_bytes(),
        "证据/P03-Agent-独立验收.json": AGENT_ACCEPTANCE.read_bytes(),
        "证据/P03-一次构建-独立验收.json": CONTROL_ACCEPTANCE.read_bytes(),
        "证据/EXE-本地模型协议桩-回执.json": EXE_STUB_RECEIPT.read_bytes(),
        "证据/EXE-两轮反馈协议桩-回执.json": FEEDBACK_STUB_RECEIPT.read_bytes(),
        "证据/Flash-反馈草稿工具轨迹.json": FLASH_DRAFT_TRACE.read_bytes(),
        "证据/Flash-草稿恢复独立验收.json": FLASH_RECOVERY_RECEIPT.read_bytes(),
        "证据/EXE-真实Flash反馈-回执.json": FLASH_FINAL_RECEIPT.read_bytes(),
        "证据/EXE-真实Flash反馈-轨迹.json": FLASH_FINAL_TRACE.read_bytes(),
        "证据/公开复核包-独立重放.json": REPLAY_RECEIPT.read_bytes(),
        "截图/首轮失败.png": REPLAY_FAILED_SCREEN.read_bytes(),
        "截图/修复候选.png": REPLAY_REPAIRED_SCREEN.read_bytes(),
        "示例/自有茶水计时器-Android16-x86_64.apk": FLASH_RECOVERED_APK.read_bytes(),
        "示例/自有茶水计时器-原包.apk": FLASH_SOURCE_APK.read_bytes(),
        "示例/自有茶水计时器-首轮失败候选.apk": FLASH_FIRST_APK.read_bytes(),
        "示例/自有茶水计时器-Flash反馈自主候选.apk": FLASH_FINAL_APK.read_bytes(),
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
    parser.add_argument("--output", type=Path, default=default_output())
    args = parser.parse_args()
    print(json.dumps(build(args.output), ensure_ascii=False))
