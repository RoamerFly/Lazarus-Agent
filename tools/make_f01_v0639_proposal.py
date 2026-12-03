"""Build the four-page F01 support PDF from frozen v0.6.39 evidence.

This document is supporting material, not the restricted official form.
"""
from __future__ import annotations

from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from xml.sax.saxutils import escape

from reportlab import rl_config
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import HRFlowable, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app_version import APP_VERSION

OUT = ROOT / "交付/2026-12-03-当前版候选/遗留软件复活智能体-F01方案候选-v0.6.39.pdf"
EXE = ROOT / "dist/Lazarus-Agent.exe"
ZIP = ROOT / "交付/2026-12-03-当前版候选/Lazarus-Agent-windows-x64-online-v0.6.39.zip"
RECEIPT = ROOT / "build/f01-v0639-feedback-flash-once/receipt.json"
APK = ROOT / "build/f01-v0639-feedback-flash-once/repaired-candidate.apk"
TRACE = ROOT / "build/f01-v0639-feedback-flash-once/storage/data/jobs/275b2c7851554321bf07fdcd59dd69cd/feature-candidates/cb36cdd8b61848df8aa762dbb9b28e69/agent-trace.json"
PORTABLE = ROOT / "build/portable-env-0639.json"
EXPECTED = {
    EXE: "8671905922741c80b4d06e318120a0cb24824c8a08e86aa19b631e47b35857b8",
    ZIP: "de237897d0aa1e7fd62576832c35b15889696e1096eb12c83de7d1f21f28182d",
    RECEIPT: "0a570c1e3e2d99f1b4e5fa1f5b36a2f3b9b1e1d1c53e989e6f1132ecd9d77385",
    APK: "761a25360b58d71283f8e48953322c755b2fb84f54cc6174e604071ba13ea452",
    TRACE: "0c4dbdc4568cd37a3ad02516097db6aab4a4847ec7e1ddd5a2db1034b3ff969b",
    PORTABLE: "52a462dfc54fa5d989f90f86bb761c2e0d1ad7a183907fb087098cb9ff0d311d",
}
TEAL = colors.HexColor("#076d69")
INK = colors.HexColor("#19353a")
MUTED = colors.HexColor("#5a7074")
PALE = colors.HexColor("#e9f4f2")
LINE = colors.HexColor("#c8dcd7")
WIDTH, _ = A4
CONTENT = WIDTH - 96


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def checked_evidence() -> tuple[dict, dict, dict]:
    if APP_VERSION != "0.6.39":
        raise ValueError("Version no longer matches the frozen proposal")
    for path, expected in EXPECTED.items():
        if not path.is_file() or sha256(path) != expected:
            raise ValueError(f"Evidence changed or missing: {path}")
    receipt = json.loads(RECEIPT.read_text(encoding="utf-8"))
    trace = json.loads(TRACE.read_text(encoding="utf-8"))
    portable = json.loads(PORTABLE.read_text(encoding="utf-8"))
    if not (
        receipt["exe_sha256"] == EXPECTED[EXE]
        and receipt["first"]["acceptance_status"] == "incomplete"
        and receipt["first"]["candidate_install"] == "passed"
        and receipt["first"]["candidate_launch"] == "passed"
        and receipt["first"]["candidate_function"] == "failed"
        and receipt["first_verified_download_rejected"] is True
        and receipt["second_source_sha256"] == receipt["first"]["candidate_sha256"]
        and receipt["second_candidate_sha256"] == EXPECTED[APK]
        and receipt["second_acceptance_status"] == "behavior-verified"
        and all(receipt["second"][f"candidate_{item}"] == "passed" for item in ("install", "launch", "function"))
        and receipt["second"]["feedback_image_sha256"] == receipt["first"]["screenshot_sha256"]
        and receipt["real_model_calls"] == 9
        and receipt["real_model_reported_tokens"] == 41043
        and receipt["stub_error"] is None
        and trace["model_calls"] == 9
        and trace["model_usage"]["total_tokens"] == 41043
        and trace["completion_mode"] == "model"
        and trace["build_count"] == 1
        and len(trace["tools"]) == 12
        and all(item["ok"] for item in trace["tools"])
        and [change["path"] for change in trace["changes"]] == ["res/values/strings.xml"]
        and portable["exe_sha256"] == EXPECTED[EXE]
        and portable["files_verified"] == 1261
        and portable["self_test_exit"] == 0
        and all(portable["tool_exits"][name] == 0 for name in ("java", "adb", "apktool"))
    ):
        raise ValueError("Receipts do not prove the proposed claims")
    return receipt, trace, portable


def build(output: Path) -> None:
    checked_evidence()
    commit = subprocess.check_output(
        ["git", "log", "-1", "--format=%h", "--", "app_version.py", "reviver.py", "feature_agent.py", "workbench.py"],
        cwd=ROOT,
    ).decode().strip()
    rl_config.invariant = 1
    pdfmetrics.registerFont(TTFont("F01Song", "C:/Windows/Fonts/simsun.ttc", subfontIndex=0))
    pdfmetrics.registerFont(TTFont("F01Hei", "C:/Windows/Fonts/simhei.ttf"))
    body = ParagraphStyle("body", fontName="F01Song", fontSize=10, leading=16,
                          spaceAfter=8, wordWrap="CJK", textColor=INK)
    title = ParagraphStyle("title", parent=body, fontName="F01Hei", fontSize=23,
                           leading=31, spaceAfter=10)
    subtitle = ParagraphStyle("subtitle", parent=body, fontName="F01Hei", fontSize=12.2,
                              leading=19, textColor=TEAL, spaceAfter=12)
    head = ParagraphStyle("head", parent=body, fontName="F01Hei", fontSize=12.5,
                          leading=20, textColor=TEAL, spaceBefore=10, spaceAfter=5)
    small = ParagraphStyle("small", parent=body, fontSize=8.5, leading=13,
                           spaceAfter=5, wordWrap="CJK")
    story: list = []

    def p(value: str, style=body) -> Paragraph:
        return Paragraph(value, style)

    def section(name: str, value: str) -> None:
        story.extend((p(name, head), p(value)))

    def table(headers: list[str], rows: list[list[str]], widths: list[float]) -> None:
        values = [[p(escape(str(value)), small) for value in row] for row in [headers, *rows]]
        item = Table(values, colWidths=widths, repeatRows=1, hAlign="LEFT")
        item.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), PALE),
            ("BOX", (0, 0), (-1, -1), .6, LINE),
            ("LINEBELOW", (0, 0), (-1, 0), .8, TEAL),
            ("LINEBELOW", (0, 1), (-1, -1), .3, LINE),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.extend((item, Spacer(1, 8)))

    story.extend((p("F01 数智创意 · 支撑材料候选 / 2026-12-03", small),
                  p("遗留软件复活智能体", title),
                  p("旧 APK 的兼容与功能改造，由对话驱动并在目标 Android 上复测", subtitle),
                  HRFlowable(width="100%", thickness=1.2, color=TEAL, spaceAfter=15)))
    section("问题与目标用户", "设备更换后，旧 Android 工具可能被系统拒绝安装；即使能打开，某个页面、文件操作或功能仍可能出错。面向依法持有并获准修改 APK 的设备维护、实验教学和现场作业团队，使用者导入旧包、选择目标系统、描述可观察需求，并在发现新问题后继续反馈。")
    section("一次完整的使用路径", "选择 APK → 指定 Android 版本和设备 → 查看原包诊断 → 在对话框描述兼容或功能需求 → 智能体搜索、编辑、回编签名 → 设备安装和指定操作验收 → 下载候选 → 手机复测与截图反馈。每个候选保留来源哈希和结果。")
    table(["输入", "可复查输出"], [
        ["原包 + 目标 API/ABI", "包名、SDK、原包安装与运行状态、兼容障碍"],
        ["自然语言需求 + 截图", "工具调用轨迹、精确资源或代码差异、签名 APK"],
        ["预先约定的动作", "候选安装、启动、功能结果和导出文件哈希"],
    ], [CONTENT * .37, CONTENT * .63])
    section("赛题价值", "把仅能由开发者手工逆向的长尾维护任务，转成用户可提出问题、机器可尝试修复、设备可验证结果的流程。成果不是一段建议，而是可安装候选和能复核其来源的证据。当前是单人原型，尚无单位试点或量化经济收益。")
    story.append(PageBreak())

    story.extend((p("技术路线", title), p("开放需求、受限工具、独立验收", subtitle)))
    table(["步骤", "实现"], [
        ["1 固定输入", "记录原包哈希、目标 Android 版本、ABI 和验收动作。"],
        ["2 自主分析", "模型按需列文件、搜索、读取资源与 smali，并结合用户文字和设备截图。"],
        ["3 精确修改", "根据文件哈希编辑资源或代码，回编、对齐、签名；错误回送对话。"],
        ["4 设备测试", "在选定模拟器或 USB 设备安装、启动、交互并收集状态。"],
        ["5 独立验收", "模型外的固定步骤验证目标行为，比较基线与候选，核对候选字节。"],
        ["6 反馈续修", "把新问题和截图接入同一任务，从上个候选继续而不是丢失版本链。"],
    ], [89, CONTENT - 89])
    section("创新与可控性", "模型不是只填固定的“汉化”或“兼容”按钮。它可根据工具返回自行选择分析路径，调用搜索、读取、编辑、构建和设备测试。候选发布与需求通过分开判断；已验收下载与失败候选分开呈现，防止把“可安装”误写成“已修好”。")
    section("工程边界", "Apktool、Android SDK、ADB 和模型服务是外部依赖；自研部分为需求与工具编排、精确修改约束、版本链、设备验收及交付记录。受保护逻辑、缺失原生库和停服后端不保证自动修复；重新签名会改变证书，原有数据迁移需持有方确认。")
    story.append(PageBreak())

    story.extend((p("本版实测", title), p("同一发布版 EXE · Android 16 / API 36 x86_64", subtitle)))
    section("可复现的反馈缺陷", "在自有茶水计时器样本上，本地协议桩先把按钮改为中文，故意保留英文计次提示。第一轮候选安装和启动通过，但点击后仍显示“Brew 1 started”，功能验收为 incomplete，已验收下载被拒。设备实际截图与文字反馈进入第二轮。")
    table(["轮次", "处理方", "安装 / 启动 / 功能", "结论"], [
        ["第一轮", "本地协议桩", "通过 / 通过 / 失败", "保留截图和失败证据"],
        ["第二轮", "DeepSeek Flash", "通过 / 通过 / 通过", "behavior-verified"],
    ], [CONTENT * .15, CONTENT * .21, CONTENT * .35, CONTENT * .29])
    section("模型如何续修", "第二轮真实模型调用 9 次，服务端计 41,043 tokens。它自行选择 12 次工具动作，包括搜索、读文件、替换 res/values/strings.xml、构建和设备操作；修改后提示变为“第1次计时已启动”。构建 1 次，最终候选通过模拟器指定动作。第一轮为本地协议桩，不计为模型自主修复。")
    section("证据链与范围", "第二轮源 APK 哈希等于第一轮候选哈希，输入 JPEG 哈希也与第一轮设备截图一致；签名 APK 通过 v1/v2/v3 验证。这个结果证明同一 v0.6.39 EXE 能在反馈后继续解决一个纯 Java 小样本的问题，不能据此宣称对任意 APK、任意功能或 Android 16 ARM64 真机均成功。")
    story.append(PageBreak())

    story.extend((p("交付与落地", title), p("可安装候选、可迁移程序、可审计证据", subtitle)))
    table(["交付项", "本版已核验范围"], [
        ["Windows v0.6.39", "目录式 EXE，免系统临时解包；本机自检和原生窗口启动成功。"],
        ["便携实验环境", "dist/env 的 1,261 个文件逐项核对；Java、ADB、Apktool 检查通过。"],
        ["公开在线 ZIP", "638,006,108 字节；隔离解压自检通过，Android 组件首次按需下载。"],
        ["反馈候选 APK", "Android 16 x86_64 模拟器安装、启动和指定功能通过。"],
    ], [CONTENT * .31, CONTENT * .69])
    section("落地路径", "提交前继续完成 Android 16 ARM64 真机复测、全新 Windows 主机首次下载及非开发者独立试用。授权试点应逐个应用定义业务动作、回滚和数据边界，再比较人工方案的总工时、模型费用与通过率。此处不填未经测量的节省金额或单位合作成果。")
    section("材料与团队", "队伍为重庆邮电大学单人成员“重邮GGBond”。本 PDF 是作品说明的支撑材料候选，不能替代需从赛事后台获取的官方 F01 DOCX 申报书；正式提交以后台栏位与服务器回执为准。")
    story.extend((Spacer(1, 9), p("实现提交  " + escape(commit), small),
                  p("EXE SHA-256  " + EXPECTED[EXE], small),
                  p("公开 ZIP SHA-256  " + EXPECTED[ZIP], small),
                  p("本版候选 APK SHA-256  " + EXPECTED[APK], small),
                  p("试验回执 SHA-256  " + EXPECTED[RECEIPT], small)))

    def footer(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(LINE)
        canvas.line(48, 43, WIDTH - 48, 43)
        canvas.setFont("F01Song", 8.2)
        canvas.setFillColor(MUTED)
        canvas.drawString(48, 30, "重邮GGBond · F01 支撑材料候选")
        canvas.drawRightString(WIDTH - 48, 30, f"{document.page} / 4")
        canvas.restoreState()

    output.parent.mkdir(parents=True, exist_ok=True)
    document = SimpleDocTemplate(str(output), pagesize=A4, leftMargin=48, rightMargin=48,
                                 topMargin=49, bottomMargin=58,
                                 title="遗留软件复活智能体 F01 方案候选", author="重邮GGBond")
    document.build(story, onFirstPage=footer, onLaterPages=footer)
    result = {"schema": 1, "role": "F01-support-candidate-not-official-application",
              "version": APP_VERSION, "implementation_commit": commit,
              "pdf": str(output), "pdf_sha256": sha256(output),
              "evidence_sha256": {str(path.relative_to(ROOT)): value for path, value in EXPECTED.items()}}
    output.with_suffix(".json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                           encoding="utf-8")
    print(json.dumps({"pdf": str(output), "sha256": result["pdf_sha256"],
                      "version": APP_VERSION}, ensure_ascii=False))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT)
    build(parser.parse_args().output)
