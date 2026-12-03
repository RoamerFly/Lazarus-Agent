"""Freeze v0.6.40 self-owned samples and evidence as a technical review ZIP."""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "交付/2026-12-03-当前版候选"
FLASH = ROOT / "build/f01-v0640-feedback-flash-once"
INDEPENDENT = ROOT / "build/f01-v0640-feedback-independent-r2"
TRACE = FLASH / ("storage/data/jobs/412abc39569b4a9699d60b234bcdbe6e/"
                 "feature-candidates/fc987e7ac5c742bcb2ce646ceb230a4c/agent-trace.json")
PUBLIC_ZIP = OUT / "Lazarus-Agent-windows-x64-online-v0.6.40.zip"
EXE = ROOT / "dist/Lazarus-Agent.exe"
PDF = OUT / "遗留软件复活智能体-F01方案候选-v0.6.40-r2.pdf"
ORIGINAL = ROOT / "fixtures/tea-timer/tea-timer-en.apk"
FIRST = FLASH / "first-candidate.apk"
FINAL = FLASH / "repaired-candidate.apk"
FLASH_RECEIPT = FLASH / "receipt.json"
INDEPENDENT_RECEIPT = INDEPENDENT / "receipt.json"
SCREEN = INDEPENDENT / "02-after-two-taps.png"
EXPECTED = {
    EXE: "2d53b0f782082acb936047ced1e0ecccd9712f401a93c5989b8a70f452cee69a",
    PUBLIC_ZIP: "e426f29b0beb3c7a5357749fb46d9c1d15b0adaa9896135c3ba8b584e3564c2f",
    PDF: "41e85c71c1fbc90cf2cef20f8ad59b6a09c0c7f70e059017af3cccf511682f76",
    ORIGINAL: "1476a30063a68f27a2e3c10d3d99383aeee0afbf5177e09fbc44f36cc6f237da",
    FIRST: "e7badafec44ce9c0ffc9d589c19a50ea48e956aafb2bfbbc429e17d4ff5d7cb3",
    FINAL: "4ab6b82728db65eac10b4d84870bac10e3c549aaafe58d7344c3a8e2ef1e936c",
    FLASH_RECEIPT: "c583555777a3931487e570b570576daf03aae1ad787ef02d9647b8b997cc7df9",
    TRACE: "c0cf440e7c5a23f6b882e85b73ca920ae84d13f28a413a3bfac4c8d026c66bb5",
    INDEPENDENT_RECEIPT: "e5a30fb7e96efe02d9e01a42f56f6eec7c5e9ab6bf2a65d1ad2de8becd0c2e23",
    SCREEN: "e17ca5b8b878a1c64707eff6d4317dc6ef8714575af331034788ab729265e54e",
}
SKIP_PREFIXES = (".github/", "old_apk/", "dist/", "build/", "artifacts/", "交付/")
SKIP_FILES = {"AGENTS.md", ".gitignore"}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_hash(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=ROOT)


def filtered_source() -> tuple[str, bytes, int]:
    commit = git("rev-parse", "HEAD").decode("ascii").strip()
    source = git("archive", "--format=zip", "HEAD")
    output = io.BytesIO()
    count = 0
    with ZipFile(io.BytesIO(source)) as incoming, ZipFile(output, "w", ZIP_DEFLATED, compresslevel=6) as archive:
        for name in sorted(incoming.namelist()):
            if name.endswith("/") or name in SKIP_FILES or name.startswith(SKIP_PREFIXES):
                continue
            if name.startswith("/") or "\\" in name or ".." in Path(name).parts:
                raise ValueError("Unsafe source path: " + name)
            if name.lower().endswith(".apk") and not name.startswith("fixtures/"):
                raise ValueError("Unexpected source APK: " + name)
            archive.writestr(name, incoming.read(name))
            count += 1
    if count < 200:
        raise ValueError("Source archive is unexpectedly small")
    return commit, output.getvalue(), count


def verify_evidence() -> dict:
    for path, expected in EXPECTED.items():
        if not path.is_file() or file_hash(path) != expected:
            raise ValueError("Frozen evidence changed: " + str(path))
    if 'APP_VERSION = "0.6.40"' not in (ROOT / "app_version.py").read_text(encoding="utf-8"):
        raise ValueError("The source is no longer v0.6.40")
    receipt = json.loads(FLASH_RECEIPT.read_text(encoding="utf-8"))
    trace = json.loads(TRACE.read_text(encoding="utf-8"))
    repeat = json.loads(INDEPENDENT_RECEIPT.read_text(encoding="utf-8"))
    if (receipt["exe_sha256"] != EXPECTED[EXE] or receipt["source_sha256"] != EXPECTED[ORIGINAL]
            or receipt["first"]["candidate_sha256"] != EXPECTED[FIRST]
            or receipt["first"]["acceptance_status"] != "incomplete"
            or receipt["second"]["source_sha256"] != EXPECTED[FIRST]
            or receipt["second"]["candidate_sha256"] != EXPECTED[FINAL]
            or receipt["second"]["acceptance_status"] != "behavior-verified"
            or receipt["second"]["feedback_image_sha256"] != receipt["first"]["screenshot_sha256"]
            or receipt["real_model_calls"] != 9 or receipt["real_model_reported_tokens"] != 42462):
        raise ValueError("Flash feedback chain changed")
    actions = [{"tool": row.get("tool"), "ok": row.get("ok") is True} for row in trace["tools"]]
    if (trace["model_calls"] != 9 or trace["build_count"] != 1 or len(actions) != 12
            or any(not row["ok"] for row in actions) or trace["completion_mode"] != "model"
            or trace["outcome"]["outcome"] != "candidate"
            or not any(row.get("model") == "deepseek-flash" for row in trace["model_versions"])
            or not {"replace_text", "build_apk", "test_apk", "device_action", "finish"}.issubset(
                {row["tool"] for row in actions})):
        raise ValueError("Model tool sequence changed")
    row = repeat["report"]["rows"][0]
    if (repeat["exe_sha256"] != EXPECTED[EXE] or repeat["baseline_sha256"] != EXPECTED[FIRST]
            or repeat["candidate_sha256"] != EXPECTED[FINAL] or repeat["model_calls"] != 0
            or repeat["screenshot_sha256"] != EXPECTED[SCREEN] or repeat["device_stopped"] is not True
            or row["status"] != "behavior-verified" or row["baseline"]["function"] != "failed"
            or row["candidate"]["function"] != "passed"):
        raise ValueError("Independent Android 16 replay changed")
    return {"schema": 1, "exe_sha256": EXPECTED[EXE], "original_sha256": EXPECTED[ORIGINAL],
            "first_sha256": EXPECTED[FIRST], "final_sha256": EXPECTED[FINAL],
            "full_private_trace_sha256": EXPECTED[TRACE], "real_model_calls": 9,
            "provider_reported_tokens": 42462, "tool_actions": actions, "build_count": 1,
            "first_status": "incomplete", "final_status": "behavior-verified",
            "independent_replay": "behavior-verified", "api": 36, "abi": "x86_64"}


def build() -> dict:
    if git("status", "--porcelain").strip() or git("rev-parse", "HEAD").strip() != git("rev-parse", "@{upstream}").strip():
        raise RuntimeError("Commit and push the source before freezing the review ZIP")
    summary = verify_evidence()
    commit, source, source_count = filtered_source()
    output = OUT / f"Lazarus-Agent-F01-review-v0.6.40-r2-{commit[:12]}.zip"
    if output.exists():
        raise FileExistsError(output)
    note = ("# F01 v0.6.40 技术复核附件 r2\n\n"
            f"源码提交：{commit}\n公开 Windows ZIP SHA-256：{EXPECTED[PUBLIC_ZIP]}\n"
            f"EXE SHA-256：{EXPECTED[EXE]}\n\n"
            "本包提供四页方案、过滤后的源码、自有计时器三份 APK、真实 Flash 工具动作摘要、"
            "Android 16 x86_64 独立重装回执与设备截图。先用 SHA256SUMS.txt 核对包内文件，"
            "再看方案 PDF 与证据目录。公开 Windows 程序请从 v0.6.40 RC1 Release 另行下载，"
            "本包不含 EXE、Android SDK、第三方 APK、个人材料或模型密钥。\n\n"
            "在专用 Android 16 x86_64 模拟器中，先安装示例/自有茶水计时器-首轮失败候选.apk，"
            "启动后点击‘开始计时’：仍会显示英文 Brew 1 started。卸载包名 org.ggbond.teatimer，"
            "再安装示例/自有茶水计时器-Flash反馈候选.apk，连续点击‘开始计时’两次，"
            "应依次看到‘第1次计时已启动’和‘第2次计时已启动’。"
            "证据/Android16-独立重装回执.json 记录同一对 APK 的安装哈希、基线失败及最终四步通过；"
            "截图/第二次计时.png 对应第二次点击。不要在有个人数据的手机上卸载同包名应用。\n\n"
            "首轮候选由本地固定协议桩有意保留功能缺陷，不能算作模型首次失败。"
            "第二轮由 DeepSeek Flash 根据设备截图与文字反馈自行调用工具，9 次真实响应、"
            "42,462 tokens、12 次成功工具动作和 1 次构建；完整模型轨迹只在本机留存，"
            "证据/真实Flash工具动作摘要.json 记录其 SHA-256。"
            "这只覆盖一个自有小样本，不证明任意 APK、ARM64 真机或空环境电脑首次下载均通过。"
            "本包不是官网必填的 F01 申报书压缩包；官方 DOCX 仍须另行取得。\n")
    files = {
        "评审说明.md": note.encode("utf-8"),
        "F01-当前源码.zip": source,
        "方案/Lazarus-Agent-F01-proposal-v0.6.40-r2.pdf": PDF.read_bytes(),
        "示例/自有茶水计时器-原包.apk": ORIGINAL.read_bytes(),
        "示例/自有茶水计时器-首轮失败候选.apk": FIRST.read_bytes(),
        "示例/自有茶水计时器-Flash反馈候选.apk": FINAL.read_bytes(),
        "证据/真实Flash工具动作摘要.json": (json.dumps(summary, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
        "证据/Android16-独立重装回执.json": INDEPENDENT_RECEIPT.read_bytes(),
        "截图/第二次计时.png": SCREEN.read_bytes(),
        "证据/同版验证说明.md": (ROOT / "docs/validation/2026-12-03-v0640-real-flash-feedback.md").read_bytes(),
    }
    checksums = {name: sha256(data) for name, data in files.items()}
    manifest = {"schema": 1, "role": "f01-technical-review-not-official-form", "app_version": "0.6.40",
                "source_commit": commit, "source_file_count": source_count,
                "external_windows_zip_sha256": EXPECTED[PUBLIC_ZIP], "external_exe_sha256": EXPECTED[EXE],
                "files": checksums}
    files["文件清单.json"] = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    files["SHA256SUMS.txt"] = ("\n".join(f"{sha256(data)}  {name}" for name, data in sorted(files.items())) + "\n").encode("utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", ZIP_DEFLATED, compresslevel=6) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    with ZipFile(output) as archive:
        if archive.testzip() is not None or set(archive.namelist()) != set(files):
            raise ValueError("Review ZIP structure changed")
        for name, data in files.items():
            if archive.read(name) != data:
                raise ValueError("Review ZIP content changed: " + name)
    result = {"schema": 1, "role": manifest["role"], "archive": str(output),
              "archive_bytes": output.stat().st_size, "archive_sha256": file_hash(output),
              "source_commit": commit, "source_file_count": source_count,
              "files": checksums, "official_form_included": False, "submitted": False}
    output.with_suffix(".json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
