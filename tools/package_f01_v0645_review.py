"""Freeze the v0.6.45 self-owned APK case and scoped evidence for reviewers."""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent_acceptance import verified_for
from tools.make_f01_v0645_proposal import EXPECTED, FILES, checked_evidence, sha
from tools.verify_review_package import verify


OUTPUT = ROOT / "交付/Lazarus-Agent-F01-review-v0.6.45.zip"
PDF = ROOT / "交付/2026-12-03-当前版候选/遗留软件复活智能体-F01方案候选-v0.6.45.pdf"
GUIDE = ROOT / "docs/F01-v0.6.45-评委复核说明.md"
CASE = ROOT / "tools/f01-runtime-crash-case.json"
SKIP_PREFIXES = (".github/", "old_apk/", "dist/", "build/", "artifacts/", "交付/")
SKIP_FILES = {"AGENTS.md", ".gitignore"}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encoded(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=ROOT)


def source_archive() -> tuple[str, bytes, int]:
    commit = git("rev-parse", "HEAD").decode("ascii").strip()
    raw = git("archive", "--format=zip", "HEAD")
    output = io.BytesIO()
    count = 0
    with ZipFile(io.BytesIO(raw)) as incoming, ZipFile(output, "w", ZIP_DEFLATED, compresslevel=6) as archive:
        for name in sorted(incoming.namelist()):
            if name.endswith("/") or name in SKIP_FILES or name.startswith(SKIP_PREFIXES):
                continue
            parts = PurePosixPath(name).parts
            if name.startswith("/") or "\\" in name or ":" in name or ".." in parts:
                raise ValueError("Unsafe source path: " + name)
            if name.lower().endswith(".apk") and not name.startswith("fixtures/"):
                raise ValueError("Unexpected source APK: " + name)
            archive.writestr(name, incoming.read(name))
            count += 1
    if count < 200:
        raise ValueError("Source archive is unexpectedly small")
    return commit, output.getvalue(), count


def evidence() -> tuple[dict, dict, dict]:
    checked_evidence()
    receipt = json.loads(FILES["stub"].read_text(encoding="utf-8"))
    state_path = (ROOT / "build/f01-exe-runtime-draft-0645/storage/data/jobs" /
                  receipt["job_id"] / "state.json")
    state = json.loads(state_path.read_text(encoding="utf-8"))
    reports = []
    for label, field in (("draft", "draft"), ("candidate", "candidate")):
        identity = receipt[field]
        report = state["feature_candidates"][identity["id"]]["acceptance"]
        if (report["input_sha256"] != EXPECTED["source"] or
                report["candidate_sha256"] != EXPECTED[field] or
                not verified_for(report, EXPECTED[field]) or
                report["targets"] != [36] or len(report["steps"]) != 12 or
                report["rows"][0]["baseline"]["function"] != "failed"):
            raise ValueError("Invalid " + label + " device acceptance")
        reports.append(report)
    if not GUIDE.is_file() or not CASE.is_file() or sha(PDF) != "ee01c76773604373ea7f34075700db5e7221ce1c75407be7bddc77bda88a0879":
        raise ValueError("Guide or case is missing")
    return receipt, reports[0], reports[1]


def build() -> dict:
    if git("status", "--porcelain").strip() or git("rev-parse", "HEAD").strip() != git("rev-parse", "@{upstream}").strip():
        raise RuntimeError("Commit and push the source before freezing the review ZIP")
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    receipt, draft_report, candidate_report = evidence()
    commit, source, count = source_archive()
    status = {
        "schema": 1, "role": "f01-technical-review-not-official-form",
        "app_version": "0.6.45", "source_commit": commit,
        "current_exe_model": "local-scripted-stub", "current_exe_real_model_calls": 0,
        "current_exe_draft": "behavior-verified", "current_exe_candidate": "behavior-verified",
        "target_api": 36, "abi": "x86_64", "device_steps_each": 12,
        "historic_flash_trial": "previous-source-version", "official_form_included": False,
        "competition_submission_verified": False,
    }
    note = ("# F01 v0.6.45 技术复核附件\n\n"
            f"源码提交：{commit}\n公开 Windows ZIP SHA-256：{EXPECTED['zip']}\n"
            f"EXE SHA-256：{EXPECTED['exe']}\n\n"
            "先核对 SHA256SUMS.txt，再读方案 PDF 和初赛复核说明.md。"
            "可分发样本/离线路线单包含原包、最终候选和独立验收报告；"
            "示例目录另外提供第一轮签名草稿及其验收报告。"
            "原包在 Android 16 x86_64 可安装启动，但点击 Open south route 后功能失败；"
            "草稿和最终候选各通过 12/12 步。协议目录提供具体操作与期望文本。\n\n"
            "当前 EXE 两轮操作由本地脚本化模型接口驱动，真实模型调用为零。"
            "证据目录的 DeepSeek Flash 工具轨迹属于上一版源码的单次试验，"
            "不代表本版 EXE 已用真实模型再次完成修复。"
            "本包不含 EXE、Android SDK、第三方 APK、个人材料或模型密钥；"
            "不是官方 F01 DOCX 申报书压缩包，也不是赛事平台提交回执。\n")
    files = {
        "评审说明.md": note.encode("utf-8"),
        "初赛复核说明.md": GUIDE.read_bytes(),
        "F01-当前源码.zip": source,
        "方案/Lazarus-Agent-F01-proposal-v0.6.45.pdf": PDF.read_bytes(),
        "协议/f01-runtime-crash-case.json": CASE.read_bytes(),
        "示例/自有离线路线单-原包.apk": FILES["source"].read_bytes(),
        "示例/自有离线路线单-签名草稿.apk": FILES["draft"].read_bytes(),
        "示例/自有离线路线单-最终候选.apk": FILES["candidate"].read_bytes(),
        "证据/EXE-本地模型桩-回执.json": FILES["stub"].read_bytes(),
        "证据/EXE-草稿-独立验收.json": encoded(draft_report),
        "证据/EXE-最终候选-独立验收.json": encoded(candidate_report),
        "证据/上一版真实Flash-工具轨迹.json": FILES["model_trace"].read_bytes(),
        "证据/上一版独立回放.json": FILES["independent"].read_bytes(),
        "证据/同版桌面启动.json": FILES["desktop"].read_bytes(),
        "证据/公开包隔离验证.json": FILES["public"].read_bytes(),
        "证据/277项回归.log": FILES["unit"].read_bytes(),
        "可分发样本/离线路线单/base.apk": FILES["source"].read_bytes(),
        "可分发样本/离线路线单/candidate.apk": FILES["candidate"].read_bytes(),
        "可分发样本/离线路线单/agent-acceptance.json": encoded(candidate_report),
        "复核状态.json": encoded(status),
    }
    manifest = {
        "schema": 1, "role": status["role"], "app_version": "0.6.45",
        "source_commit": commit, "source_file_count": count,
        "external_windows_zip_sha256": EXPECTED["zip"],
        "external_exe_sha256": EXPECTED["exe"],
        "files": {name: digest(data) for name, data in files.items()},
    }
    files["文件清单.json"] = encoded(manifest)
    files["SHA256SUMS.txt"] = ("\n".join(f"{digest(data)}  {name}" for name, data in sorted(files.items())) + "\n").encode("utf-8")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(OUTPUT, "w", ZIP_DEFLATED, compresslevel=6) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    with ZipFile(OUTPUT) as archive:
        if archive.testzip() is not None:
            raise ValueError("Review ZIP has a damaged entry")
    proof = verify(OUTPUT)
    result = {
        "schema": 1, "role": status["role"], "archive": str(OUTPUT),
        "archive_bytes": OUTPUT.stat().st_size, "archive_sha256": sha(OUTPUT),
        "source_commit": commit, "source_file_count": count,
        "file_count": proof["file_count"], "sample_proof": proof["samples"],
        "official_form_included": False, "submitted": False,
    }
    OUTPUT.with_suffix(".json").write_bytes(encoded(result))
    return result


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
