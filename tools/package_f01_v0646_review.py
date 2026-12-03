"""Freeze v0.6.46 self-owned APKs and scoped evidence for technical review."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent_acceptance import verified_for
from tools.make_f01_v0646_proposal import EXPECTED, FILES, OUTPUT as PDF, checked_evidence, sha
from tools.package_f01_v0645_review import source_archive
from tools.verify_review_package import verify

OUTPUT = ROOT / "交付/Lazarus-Agent-F01-review-v0.6.46.zip"
GUIDE = ROOT / "docs/F01-v0.6.46-评委复核说明.md"
CASE = ROOT / "tools/f01-runtime-crash-case.json"
TRACE = (ROOT / "build/f01-exe-runtime-flash-0645-feedback/storage/data/jobs"
         / "d6772c1ae8e7491691670eea222b51c2/feature-candidates"
         / "d18486ecf6584c9f9dc6ad7f65e9886b/agent-trace.json")
TRACE_SHA = "32dbb1f5d32c0b8fe5d1ba96e218a7f13f337a94071f2d5ed5f8680c41138fba"
SENSITIVE = re.compile(rb"sk-[a-z0-9]{16,}|api[_ -]?key|authorization|deep\.txt|roverfly@|5002332002|136227", re.I)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encoded(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def reports() -> tuple[dict, dict]:
    facts = checked_evidence()
    return facts["reports"]["draft"], facts["reports"]["candidate"]


def build() -> dict:
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT).strip():
        raise RuntimeError("Commit source changes before freezing review ZIP")
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).strip() != subprocess.check_output(
            ["git", "rev-parse", "@{upstream}"], cwd=ROOT).strip():
        raise RuntimeError("Push source before freezing review ZIP")
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    draft_report, candidate_report = reports()
    if (not GUIDE.is_file() or not CASE.is_file() or not PDF.is_file()
            or sha(TRACE) != TRACE_SHA):
        raise ValueError("Review guide, case, PDF or model trace missing")
    if (not verified_for(draft_report, EXPECTED["draft"])
            or not verified_for(candidate_report, EXPECTED["candidate"])):
        raise ValueError("Independent report does not match APK")
    commit, source, source_count = source_archive()
    status = {
        "schema": 1, "role": "f01-technical-review-not-official-form", "app_version": "0.6.46",
        "source_commit": commit, "published_tag_commit": "8b203dbca7e1c6a2348ae1f4c33af25db0729059",
        "current_exe_model": "local-scripted-interruption", "current_exe_real_model_calls": 0,
        "current_exe_draft": "behavior-verified", "current_exe_candidate": "behavior-verified",
        "historic_flash_trial": "v0.6.45-exe-real-model", "flash_final_export": "offline-replay-not-exe",
        "target_api": 36, "abi": "x86_64", "device_steps_each": 12,
        "official_form_included": False, "competition_submission_verified": False,
    }
    note = (
        "# F01 v0.6.46 技术复核附件\n\n"
        f"源码提交：{commit}\n公开 Windows ZIP SHA-256：{EXPECTED['zip']}\n"
        f"EXE SHA-256：{EXPECTED['exe']}\n\n"
        "先核对 SHA256SUMS.txt，再读方案 PDF 与初赛复核说明.md。"
        "可分发样本/离线路线单包含自有原包、v0.6.46 EXE 经本地脚本化端点导出的最终候选，"
        "以及其独立 Android 16 x86_64 验收。示例目录包含签名草稿和真实 Flash 编辑的离线回放包。"
        "真实 Flash 调用发生在 v0.6.45 EXE：第一轮候选行为验收失败，第二轮模型修改并构建后触及调用上限；"
        "第二轮编辑按哈希轨迹离线回放后 12/12 步通过，但不是 EXE 直接导出。"
        "v0.6.46 EXE 验证使用本地脚本化端点，真实模型调用为零。"
        "本包不含 EXE、第三方 APK、模型密钥、个人资料或官方 DOCX；不是赛事平台收件回执。\n"
    )
    files = {
        "评审说明.md": note.encode("utf-8"),
        "初赛复核说明.md": GUIDE.read_bytes(),
        "F01-当前源码.zip": source,
        "方案/Lazarus-Agent-F01-proposal-v0.6.46.pdf": PDF.read_bytes(),
        "协议/f01-runtime-crash-case.json": CASE.read_bytes(),
        "示例/自有离线路线单-原包.apk": FILES["base"].read_bytes(),
        "示例/v0646-本地端点中断后签名草稿.apk": FILES["draft"].read_bytes(),
        "示例/v0646-本地端点续修候选.apk": FILES["candidate"].read_bytes(),
        "示例/真实Flash-第一轮失败候选.apk": FILES["flash_first_apk"].read_bytes(),
        "示例/真实Flash-第二轮编辑离线回放.apk": FILES["flash_replay_apk"].read_bytes(),
        "证据/v0646-EXE本地端点回执.json": FILES["stub"].read_bytes(),
        "证据/v0646-草稿独立验收.json": encoded(draft_report),
        "证据/v0646-最终候选独立验收.json": encoded(candidate_report),
        "证据/v0645-真实Flash第一轮回执.json": FILES["flash_first"].read_bytes(),
        "证据/v0645-真实Flash反馈回执.json": FILES["flash_feedback"].read_bytes(),
        "证据/v0645-真实Flash反馈编辑轨迹.json": TRACE.read_bytes(),
        "证据/真实Flash编辑离线回放回执.json": FILES["flash_replay"].read_bytes(),
        "证据/真实Flash编辑独立验收.json": FILES["flash_acceptance"].read_bytes(),
        "证据/同版桌面启动.json": FILES["desktop"].read_bytes(),
        "证据/公开包隔离验证.json": FILES["public"].read_bytes(),
        "证据/278项回归.log": FILES["unit"].read_bytes(),
        "可分发样本/离线路线单/base.apk": FILES["base"].read_bytes(),
        "可分发样本/离线路线单/candidate.apk": FILES["candidate"].read_bytes(),
        "可分发样本/离线路线单/agent-acceptance.json": encoded(candidate_report),
        "复核状态.json": encoded(status),
    }
    for name, data in files.items():
        if name.startswith("证据/") and SENSITIVE.search(data):
            raise ValueError("Potential credential or personal data in: " + name)
    manifest = {
        "schema": 1, "role": status["role"], "app_version": "0.6.46",
        "source_commit": commit, "source_file_count": source_count,
        "external_windows_zip_sha256": EXPECTED["zip"], "external_exe_sha256": EXPECTED["exe"],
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
        "source_commit": commit, "source_file_count": source_count,
        "file_count": proof["file_count"], "sample_proof": proof["samples"],
        "official_form_included": False, "submitted": False,
    }
    OUTPUT.with_suffix(".json").write_bytes(encoded(result))
    return result


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
