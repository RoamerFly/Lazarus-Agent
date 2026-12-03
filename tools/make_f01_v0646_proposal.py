"""Generate the v0.6.46 F01 support PDF from frozen, scoped evidence."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
from xml.sax.saxutils import escape

from reportlab import rl_config
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app_version import APP_VERSION
from agent_acceptance import verified_for

OUTPUT = ROOT / "交付/2026-12-03-当前版候选/遗留软件复活智能体-F01方案候选-v0.6.46.pdf"
FILES = {
    "exe": ROOT / "dist/Lazarus-Agent.exe",
    "zip": ROOT / "交付/Lazarus-Agent-windows-x64-online-v0.6.46.zip",
    "unit": ROOT / "build/unit-0646.log",
    "desktop": ROOT / "build/desktop-startup-0646.json",
    "public": ROOT / "build/public-0646-smoke.json",
    "stub": ROOT / "build/f01-exe-interrupted-stub-0646/receipt.json",
    "base": ROOT / "fixtures/field-route-crash/field-route-crash.apk",
    "draft": ROOT / "build/f01-exe-interrupted-stub-0646/draft.apk",
    "candidate": ROOT / "build/f01-exe-interrupted-stub-0646/candidate.apk",
    "flash_first": ROOT / "build/f01-exe-runtime-flash-0645-once/receipt.json",
    "flash_feedback": ROOT / "build/f01-exe-runtime-flash-0645-feedback/receipt.json",
    "flash_first_apk": ROOT / "build/f01-exe-runtime-flash-0645-once/candidate.apk",
    "flash_replay_apk": ROOT / "build/f01-exe-runtime-flash-0645-feedback-replay/candidate.apk",
    "flash_replay": ROOT / "build/f01-exe-runtime-flash-0645-feedback-replay/receipt.json",
    "flash_acceptance": ROOT / "build/f01-exe-runtime-flash-0645-feedback-acceptance/receipt.json",
}
EXPECTED = {
    "exe": "b127df67aa7307352bc63d5d30a7667191572f804d55e1412c0dd8d5982c59e9",
    "zip": "6977c2f3e155f57bcab2d53346f277326dd90da253201df0b173b716e162dd10",
    "unit": "879c76b73a60824fb70aecfda3dd313b0945fe5380ea25c9101496ce6e76ca36",
    "desktop": "7b9079e71117be3fe79c95486ac3f191af21159a8072aca7e0af9d3e4c169eae",
    "public": "62868e7619a0d0a96cf9929aa7f400c1b7b2e641e260cb3e07ac9b6ad3df5d13",
    "stub": "7add3664cd01f19ff5e0860b82809b945dfbda013d1ad75ca919cb95c05ae954",
    "base": "ac4b1d55ccc5aa27b07b88f4b7b028fcf1027e802760b1d45317f927c8a27d35",
    "draft": "7a5e195c29df9304c7d706dd579b625dd3728d7f97f406974e972d1d8aef7659",
    "candidate": "0f46e9503992dcf2c0b80c2d68a5e6c7760e79db403d58d8d75f375407b78f0d",
    "flash_first": "29df322b1ecc5b6aa3ecd26536bcbf3266874920fb88c5039295f922f5f42d6e",
    "flash_feedback": "dae621a2a0978badf3f869474dbd107322e9cf8df8342976bac73a35b7beae7a",
    "flash_first_apk": "fa2d14d591d39a101ce23bb613ca78d5a83cd0582408cf599b267bfd76fc4e91",
    "flash_replay_apk": "3834e6d97ed47db68fe52e20da1a724e71c44aea30d5a2ccafdc1450e543da7c",
    "flash_replay": "2be27d7dc8d535bfd7124ef5d96629df9ac301a6f976c12dc90d8a494897feee",
    "flash_acceptance": "44a8d824e23bba1ec89f8af5b4f018a670b8b6d45e9611bc18d9f4994c09beb4",
}


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def checked_evidence() -> dict:
    if APP_VERSION != "0.6.46":
        raise ValueError("Application version differs from support PDF")
    for name, path in FILES.items():
        if not path.is_file() or sha(path) != EXPECTED[name]:
            raise ValueError("Missing or changed evidence: " + name)
    unit = FILES["unit"].read_text(encoding="utf-16" if FILES["unit"].read_bytes()[:2] == b"\xff\xfe" else "utf-8")
    if "Ran 278 tests" not in unit or "OK" not in unit:
        raise ValueError("Unit test result missing")
    desktop, public, stub = [json.loads(FILES[n].read_text(encoding="utf-8")) for n in ("desktop", "public", "stub")]
    if (desktop["exe_sha256"] != EXPECTED["exe"] or not desktop["backend_ready"]
            or not desktop["webview_process_observed"] or desktop["forced_stop"]
            or not desktop["task_owned_processes_and_listening_port_cleared"]
            or public["sha256"] != EXPECTED["zip"] or public["exe_sha256"] != EXPECTED["exe"]
            or public["host_sdk_borrowed"] or public["host_java_borrowed"]
            or stub["exe_sha256"] != EXPECTED["exe"] or stub["source_sha256"] != EXPECTED["base"]
            or stub["real_model_calls"] != 0 or stub["stub_error"] is not None
            or stub["draft"]["sha256"] != EXPECTED["draft"]
            or stub["draft"]["completion_mode"] != "model-interrupted-draft"
            or stub["candidate"]["sha256"] != EXPECTED["candidate"]):
        raise ValueError("Current EXE evidence mismatch")
    state = json.loads((ROOT / "build/f01-exe-interrupted-stub-0646/storage/data/jobs" / stub["job_id"] / "state.json").read_text(encoding="utf-8"))
    reports = {}
    for name in ("draft", "candidate"):
        report = state["feature_candidates"][stub[name]["id"]]["acceptance"]
        if (report["input_sha256"] != EXPECTED["base"] or report["targets"] != [36]
                or not verified_for(report, EXPECTED[name])
                or report["rows"][0]["baseline"]["function"] != "failed"
                or len(report["rows"][0]["candidate"]["steps"]) != 12):
            raise ValueError("Independent device report mismatch: " + name)
        reports[name] = report
    first, feedback, replay, acceptance = [json.loads(FILES[n].read_text(encoding="utf-8"))
                                            for n in ("flash_first", "flash_feedback", "flash_replay", "flash_acceptance")]
    if (first["candidate_sha256"] != EXPECTED["flash_first_apk"]
            or feedback["prior_candidate_sha256"] != EXPECTED["flash_first_apk"]
            or replay["source_sha256"] != EXPECTED["flash_first_apk"]
            or replay["candidate_sha256"] != EXPECTED["flash_replay_apk"]
            or replay["replay_model_calls"] != 0
            or acceptance["tested_sha256"] != EXPECTED["flash_replay_apk"]
            or acceptance["row"]["function"] != "passed"
            or len(acceptance["row"]["steps"]) != 12
            or any(step["status"] != "passed" for step in acceptance["row"]["steps"])):
        raise ValueError("Real model and offline replay chain mismatch")
    return {"stub": stub, "reports": reports, "flash_first": first, "flash_feedback": feedback}


def build(output: Path = OUTPUT) -> dict:
    checked_evidence()
    rl_config.invariant = 1
    pdfmetrics.registerFont(TTFont("F01Song46", "C:/Windows/Fonts/simsun.ttc", subfontIndex=0))
    pdfmetrics.registerFont(TTFont("F01Hei46", "C:/Windows/Fonts/simhei.ttf"))
    ink, teal, muted = [colors.HexColor(c) for c in ("#17353a", "#08716d", "#536e72")]
    pale, line = [colors.HexColor(c) for c in ("#e7f4f1", "#c9dfdb")]
    width, _ = A4
    content = width - 96
    body = ParagraphStyle("body46", fontName="F01Song46", fontSize=10.5, leading=17,
                          textColor=ink, wordWrap="CJK", spaceAfter=8)
    title = ParagraphStyle("title46", parent=body, fontName="F01Hei46", fontSize=23, leading=31, spaceAfter=10)
    sub = ParagraphStyle("sub46", parent=body, fontName="F01Hei46", fontSize=12, leading=18,
                         textColor=teal, spaceAfter=12)
    head = ParagraphStyle("head46", parent=body, fontName="F01Hei46", fontSize=12.3, leading=19,
                          textColor=teal, spaceBefore=7, spaceAfter=4)
    small = ParagraphStyle("small46", parent=body, fontSize=9, leading=14, spaceAfter=5)
    story = []

    def p(value, style=body):
        return Paragraph(value, style)

    def section(name, value):
        story.extend((p(name, head), p(value)))

    def table(headers, rows, widths):
        cells = [[p(escape(str(v)), small) for v in row] for row in [headers, *rows]]
        item = Table(cells, colWidths=widths, repeatRows=1, hAlign="LEFT")
        item.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), pale), ("BOX", (0, 0), (-1, -1), .6, line),
            ("LINEBELOW", (0, 0), (-1, 0), .8, teal), ("LINEBELOW", (0, 1), (-1, -1), .3, line),
            ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7), ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.extend((item, Spacer(1, 8)))

    story.extend((p("遗留软件复活智能体", title), p("F01 数智创意 · 作品说明支撑材料候选 · v0.6.46", sub)))
    section("作品定位", "面向合法持有旧版 Android APK、但原工程或维护人暂不可用的场景。用户导入 APK、指定目标 Android 版本，在对话框提出兼容或功能需求。工作台分析清单、代码、资源和运行证据，选择工具编辑、回编签名，交付可复测 APK；若仍有问题，用户反馈后继续修改。")
    table(["输入", "智能体处理", "输出"], [["授权 APK、目标版本、自然语言需求与复现步骤", "按需读取文件和设备证据、精确编辑、签名构建、安装及行为验证", "草稿或候选 APK、改动轨迹、设备验收与下载哈希"]],
          [content * .28, content * .43, content * .29])
    section("为什么需要续修", "安装成功不等于功能恢复：旧应用可能只在特定按钮、页面或冷启动路径出错，模型也可能修掉崩溃却改错文案。工作台保留同一任务的来源哈希和编辑链，让失败步骤变成下一轮反馈；已有签名构建遭遇模型接口中断时，先提供明确标为草稿的 APK 供验证。")
    section("评价原则", "同一目标 API 和 ABI 下，对原包与候选执行固定操作序列。核对安装、启动、页面文字、按钮行为、冷启动、候选文件哈希与设备安装字节。模型声称成功、仅有签名或只见启动画面均不足以证明功能修复。")
    story.append(PageBreak())

    story.extend((p("通用修复与受控工具", title), p("从问题描述到可追溯 APK", sub)))
    table(["阶段", "工作台能力", "可核对证据"], [
        ["导入分析", "读取包信息、SDK、ABI、签名和资源；记录原件哈希。", "原包身份及目标版本。"],
        ["自主选择", "模型根据问题选择文件、截图、日志、差异或设备工具。", "工具调用和返回值。"],
        ["精确编辑", "对当前工作区做带前置哈希的代码或资源修改。", "前后哈希和差异。"],
        ["构建验收", "回编、对齐、签名；独立安装并执行固定步骤。", "构建回执及逐步设备报告。"],
        ["反馈续修", "按来源链重建工作区；中断后仅发布哈希和修订匹配的签名草稿。", "草稿标签、可下载 APK 和续修链。"],
    ], [content * .17, content * .48, content * .35])
    section("v0.6.46 关键改进", "真实 Flash 反馈续修时，模型已成功调用构建工具，但实验设定的调用上限使接口在下一步中断；旧版仅留下轨迹。新版本只在当前修订已有成功签名构建且文件哈希与构建报告一致时发布可下载草稿。若后续编辑未构建或文件发生变化，继续保留轨迹而不误发旧 APK。")
    section("自研边界", "自研核心是自然语言工具编排、受限文件修改、签名构建链、来源恢复和独立验收。Apktool、Android SDK、WebView2 与可选模型服务为外部依赖。第三方停服、缺失原生机器码和受保护逻辑不能保证自动修复。")
    story.append(PageBreak())

    story.extend((p("Android 16 实测结果", title), p("真实 Flash 的失败反馈与本版程序恢复能力分开记录", sub)))
    section("自有样本", "团队自制“离线路线单”在 Android 16 / API 36 x86_64 可安装启动，点击南线时发生数组越界。固定 12 步覆盖南北路线文字、按钮切换和冷启动。原包在同设备功能失败。")
    table(["证据链", "过程与身份", "结果"], [
        ["v0.6.45 EXE：真实 Flash 第 1 轮", "6 次响应；模型用通用工具修正越界并导出签名候选。", "崩溃修正，但南北文案调反；验收第 2 步失败。"],
        ["v0.6.45 EXE：真实 Flash 反馈轮", "6 次响应；模型按失败反馈再编辑并成功调用构建。", "下一请求触及实验调用上限；旧工作台未提供下载。"],
        ["第二轮模型编辑离线回放", "不再调用模型，按哈希匹配轨迹重建并签名。", "Android 16 x86_64 独立验收 12/12 步通过；不是 EXE 直接导出。"],
        ["v0.6.46 EXE：本地端点断线", "脚本化端点模拟读、改、构建后中断；继续修复。", "草稿和最终候选可下载，各自独立验收 12/12；真实模型调用 0。"],
    ], [content * .27, content * .39, content * .34])
    section("证据边界", "真实 Flash 两轮共 12 次响应、服务报告 69,281 tokens，发生在 v0.6.45 EXE。v0.6.46 EXE 的修复点使用本地脚本化端点验证，不声称本版再次调用真实模型。通过结果仅适用于该自有样本和 Android 16 x86_64；不代表任意 APK 都可修复。")
    story.append(PageBreak())

    story.extend((p("交付与复核路径", title), p("程序版本、可复测样本和剩余验收", sub)))
    table(["复核步骤", "核对内容"], [
        ["1 获取 Windows 包", "从 v0.6.46 RC1 发布页下载完整 ZIP；核对 SHA-256 和包内 EXE。"],
        ["2 阅读技术复核包", "核对 SHA256SUMS.txt、源码提交、自有原包、候选、独立报告。"],
        ["3 在匹配设备复测", "Android 16 / API 36 x86_64 按固定 12 步重走；记录与现有结果的差异。"],
        ["4 反馈续修", "在对话框给出失败步骤和期望；确认草稿标签与实际下载文件哈希。"],
    ], [content * .31, content * .69])
    section("部署方式", "公开 ZIP 自带固定版 WebView2，完整解压后无需宿主 Python。SDK、Java、Apktool 和系统镜像首次按需下载；模拟器还需要虚拟化及加速支持。本机隔离解压确认服务可启动且未借用宿主 SDK/Java，但另一台空环境 Windows 的完整首次下载仍未实测。")
    section("尚待验证", "Android 16 ARM64 真机、非开发者独立试用、更多授权旧 APK 的同条件对照仍待完成。官方 F01 DOCX 申报书与赛事平台收件回执尚缺；本 PDF 是支撑材料候选，不代替官方申报书。")
    story.extend((Spacer(1, 4), p("重庆邮电大学 · 重邮GGBond · 单人成员队伍", small),
                  p("源码标签提交  8b203dbca7e1c6a2348ae1f4c33af25db0729059", small),
                  p("EXE SHA-256  " + EXPECTED["exe"], small),
                  p("Windows ZIP SHA-256  " + EXPECTED["zip"], small),
                  p("自有原包 / 本版候选 / Flash 回放 APK 前缀  " + " / ".join(EXPECTED[n][:16] for n in ("base", "candidate", "flash_replay_apk")), small)))

    def footer(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(line)
        canvas.line(48, 43, width - 48, 43)
        canvas.setFillColor(teal)
        canvas.rect(48, 807, 42, 3, fill=1, stroke=0)
        canvas.setFont("F01Song46", 8.2)
        canvas.setFillColor(muted)
        canvas.drawString(48, 30, "重邮GGBond · F01 支撑材料候选")
        canvas.drawRightString(width - 48, 30, f"{document.page} / 4")
        canvas.restoreState()

    output.parent.mkdir(parents=True, exist_ok=True)
    document = SimpleDocTemplate(str(output), pagesize=A4, leftMargin=48, rightMargin=48,
                                 topMargin=49, bottomMargin=58,
                                 title="遗留软件复活智能体 F01 方案候选 v0.6.46", author="重邮GGBond")
    document.build(story, onFirstPage=footer, onLaterPages=footer)
    result = {"schema": 1, "role": "F01-support-candidate-not-official-application",
              "version": APP_VERSION, "tag_commit": "8b203dbca7e1c6a2348ae1f4c33af25db0729059",
              "pdf": str(output), "pdf_sha256": sha(output), "evidence_sha256": EXPECTED}
    output.with_suffix(".json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False))
