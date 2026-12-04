"""Build a judge-facing F01 PDF from pinned local v0.6.53 evidence.

The PDF is a supplementary candidate, not an official competition form.
Run from any directory with the project's Python environment and ReportLab.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sys
from xml.sax.saxutils import escape

from reportlab import rl_config
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app_version import APP_VERSION


OUT_DIR = ROOT / "交付/2026-12-04-v0653-当前版候选"
OUT_PDF = OUT_DIR / "遗留软件复活智能体-F01作品方案-v0.6.53.pdf"
OUT_MANIFEST = OUT_DIR / "F01作品方案-v0.6.53-证据清单.json"

FILES = {
    "exe": "dist/Lazarus-Agent.exe",
    "portable": "build/portable-env-0653.json",
    "desktop": "build/desktop-0653-retry.json",
    "sensor_source": "dist/old_apk/Sensor-Readout-2.4.apk",
    "sensor_export": "build/f01-v0652-sensor-offline/exported.apk",
    "sensor_workbench": "build/f01-v0652-sensor-offline/receipt.json",
    "sensor_independent": "build/f01-v0652-sensor-functional/receipt.json",
    "flash_trial": "build/f01-v0652-open-feature-flash/receipt.json",
    "flash_acceptance": "build/f01-v0652-open-feature-flash/acceptance.json",
    "flash53_trial": "build/f01-v0653-open-feature-flash/receipt.json",
    "flash53_acceptance": "build/f01-v0653-open-feature-flash/acceptance.json",
    "flash53_candidate": "build/f01-v0653-open-feature-flash/candidate.apk",
    "p1b": "docs/validation/f01-p1b/results.json",
}
EXPECTED = {
    "exe": "1d7d1fbf266fb35d8d1d48eb22521b40fac2320c44532a69cad2add6fc1b6aa5",
    "portable": "5adefe129218598072b5091fbb6474f2aac19804662adabae1ecb259b1b736af",
    "desktop": "2421db807c01cb0e2dcdd551a7a1812c949627d33bee0ae1727434d499629f67",
    "sensor_source": "75b6eef24b1a236ca597396158d1e1089dc3879e65720c9d4703062639b80ed7",
    "sensor_export": "95f13d675b45c135616579c1bec0991fffc75c9e58296348a96d2e1cacf61ea0",
    "sensor_workbench": "e296c4a42cc95853b6348c93dd7f8033e66e6cebeed85cd9e28d42a0cac89673",
    "sensor_independent": "7037551f872b3fae45440e51ae7c0379e4fca92760129295a22085bc8735410d",
    "flash_trial": "23352b14f1b7c7365ca84bc506c6745706a50b04709e2a0d5aed10cf98d81c27",
    "flash_acceptance": "7e5d63f9b4eee5e271779e8ac8cebc90bb748d0693792533931f030b9a3c2876",
    "flash53_trial": "11146d9b05113790448b969f02173dd43df08269e71406b0aec3d8e70ca37e0f",
    "flash53_acceptance": "c83bb1c31085ccc3290aa2907d2ee6e624797bc39154568509961778780730da",
    "flash53_candidate": "12fb66e0648907e2ee154662ccd0b1ceed2effbe181bd85f1d9b84a375088707",
    "p1b": "801090c1376e403b1e4a16c0d88d6635c869756320a4257c33e2a452e472265a",
}
SOURCE_DOCS = (
    "README.md",
    "docs/validation/2026-12-04-v0653-navigation.md",
    "docs/validation/2026-12-04-v0652-engineering.md",
    "docs/validation/2026-12-04-v0652-open-feature-flash.md",
    "docs/validation/f01-p1b/report.md",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def checked_evidence() -> dict:
    if APP_VERSION != "0.6.53":
        raise ValueError(f"Expected application v0.6.53, found {APP_VERSION}")
    for name, rel in FILES.items():
        path = ROOT / rel
        if not path.is_file() or sha256(path) != EXPECTED[name]:
            raise ValueError(f"Missing or changed evidence: {rel}")
    for rel in SOURCE_DOCS:
        if not (ROOT / rel).is_file():
            raise ValueError(f"Missing source document: {rel}")

    data = {name: json.loads((ROOT / FILES[name]).read_text(encoding="utf-8"))
            for name in ("portable", "desktop", "sensor_workbench", "sensor_independent",
                         "flash_trial", "flash_acceptance", "flash53_trial",
                         "flash53_acceptance", "p1b")}
    portable = data["portable"]
    desktop = data["desktop"]
    sensor = data["sensor_workbench"]
    independent = data["sensor_independent"]
    flash = data["flash_trial"]
    acceptance = data["flash_acceptance"]
    flash53 = data["flash53_trial"]
    acceptance53 = data["flash53_acceptance"]
    p1b = data["p1b"]
    if not (portable["exe_sha256"] == EXPECTED["exe"]
            and portable["files_verified"] == 1261
            and portable["apis"] == [36]
            and portable["self_test_exit"] == 0
            and all(v == 0 for v in portable["tool_exits"].values())
            and portable["developer_path_removed"]
            and portable["environment"]["webview2_bundled"]):
        raise ValueError("Portable runtime evidence does not support the PDF")
    if not (desktop["exe_sha256"] == EXPECTED["exe"]
            and all(desktop[k] for k in ("backend_ready", "index_ready", "editing_ready",
                                        "api36_ready", "window_title_observed",
                                        "webview_process_observed",
                                        "task_owned_processes_and_listening_port_cleared"))
            and not desktop["forced_stop"] and desktop["failure"] is None
            and desktop["visual_layout_verified"] is False):
        raise ValueError("Controlled desktop start evidence does not support the PDF")
    if not (sensor["source_sha256"] == EXPECTED["sensor_source"]
            and sensor["export_sha256"] == EXPECTED["sensor_export"]
            and sensor["api"] == 36 and sensor["real_model_calls"] == 0
            and sensor["original_install"]["exit"] != 0
            and "INSTALL_FAILED_DEPRECATED_SDK_VERSION" in sensor["original_install"]["output"]
            and sensor["repaired_install"]["exit"] == 0
            and sensor["repaired_launch"]["exit"] == 0
            and sensor["cleanup"]["ok"]):
        raise ValueError("Sensor workbench evidence does not support the PDF")
    if not (independent["apk_sha256"] == EXPECTED["sensor_export"]
            and independent["installed_sha256"] == EXPECTED["sensor_export"]
            and independent["api"] == 36
            and "ReadoutActivity" in independent["focus"]
            and independent["scoped_crash"] is False
            and independent["device_stopped"]):
        raise ValueError("Independent Sensor replay evidence does not support the PDF")
    if not (flash["model"] == "deepseek-flash" and flash["target_api"] == 36
            and flash["relay"]["calls"] == 7
            and flash["model_usage"]["total_tokens"] == 45593
            and flash["build_count"] == 2
            and flash["outcome"] == "needs_input" and flash["draft"]
            and flash["acceptance_status"] == "incomplete"
            and not flash["workbench_acceptance_passed"]
            and acceptance["status"] == "incomplete"
            and acceptance["candidate_sha256"] == flash["candidate_sha256"]
            and acceptance["targets"] == [36]
            and len(acceptance["steps"]) == 15
            and acceptance["rows"][0]["candidate"]["steps"][-1]["status"] == "failed"):
        raise ValueError("Flash trial evidence does not support the PDF")
    seventh = acceptance["rows"][0]["candidate"]["steps"][-1]
    if not (seventh["value"] == "On loan: 2"
            and any(node.get("text") == "On loan: 3" for node in seventh["observed"])):
        raise ValueError("Flash step 7 observation changed")
    if not (flash53["exe_sha256"] == EXPECTED["exe"]
            and flash53["case_sha256"] == flash["case_sha256"]
            and flash53["source_sha256"] == flash["source_sha256"]
            and flash53["target_api"] == 36
            and flash53["model"] == "deepseek-flash"
            and flash53["model_call_cap"] == 8
            and flash53["model_token_cap"] == 50000
            and flash53["relay"]["calls"] == 6
            and flash53["model_usage"]["total_tokens"] == 44190
            and flash53["build_count"] == 2
            and flash53["outcome"] == "needs_input" and flash53["draft"]
            and flash53["candidate_sha256"] == EXPECTED["flash53_candidate"]
            and flash53["acceptance_sha256"] == EXPECTED["flash53_acceptance"]
            and flash53["acceptance_status"] == "incomplete"
            and flash53["workbench_acceptance_passed"] is False
            and flash53["cleanup_ok"] and flash53["cleanup"]["relay_closed"]
            and flash53["cleanup"]["exe_cleared"] and flash53["cleanup"]["adb_clear"]):
        raise ValueError("v0.6.53 real Flash trial evidence does not support the PDF")
    if not (acceptance53["status"] == "incomplete"
            and acceptance53["targets"] == [36]
            and len(acceptance53["steps"]) == 15
            and acceptance53["input_sha256"] == flash53["source_sha256"]
            and acceptance53["candidate_sha256"] == EXPECTED["flash53_candidate"]
            and len(acceptance53["rows"]) == 1
            and acceptance53["rows"][0]["api"] == 36):
        raise ValueError("v0.6.53 independent Flash acceptance changed")
    candidate53 = acceptance53["rows"][0]["candidate"]
    steps53 = candidate53["steps"]
    if not (candidate53["install"] == "passed"
            and candidate53["launch"] == "passed"
            and candidate53["function"] == "failed"
            and candidate53["device"]["installed_sha256"] == EXPECTED["flash53_candidate"]
            and len(steps53) == 7
            and all(step["status"] == "passed" for step in steps53[:6])
            and steps53[6]["action"] == "expect"
            and steps53[6]["value"] == "On loan: 2"
            and steps53[6]["status"] == "failed"
            and any(node.get("text") == "On loan: 3" for node in steps53[6]["observed"])):
        raise ValueError("v0.6.53 Flash step 7 observation changed")
    counts = p1b["counts"]
    if not (p1b["app_version"] == "0.6.15" and p1b["target_api"] == 36
            and p1b["joint_gate"] is False
            and p1b["planned_trials"] == p1b["terminal_trials"] == 42
            and counts["agent_positives"] == 16 and counts["primary"] == 2
            and counts["agent_negative_rejected"] == 6
            and counts["agent_false_acceptances"] == 0
            and p1b["held_out_passes"] == 3):
        raise ValueError("Frozen P1B cohort evidence changed")
    return data


NAVY = colors.HexColor("#102C3A")
TEAL = colors.HexColor("#087C78")
MINT = colors.HexColor("#E5F5F1")
PALE = colors.HexColor("#F3F7F8")
LINE = colors.HexColor("#C9DBDA")
GRAY = colors.HexColor("#536A72")
RED = colors.HexColor("#A84A3A")
ROSE = colors.HexColor("#FCEFEA")


def fonts() -> None:
    font_dir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    song = font_dir / "simsun.ttc"
    hei = font_dir / "simhei.ttf"
    if not song.is_file() or not hei.is_file():
        raise FileNotFoundError("Chinese fonts SimSun and SimHei are required")
    pdfmetrics.registerFont(TTFont("F01Song", str(song), subfontIndex=0))
    pdfmetrics.registerFont(TTFont("F01Hei", str(hei)))
    pdfmetrics.registerFontFamily("F01Song", normal="F01Song", bold="F01Hei")
    rl_config.warnOnMissingFontGlyphs = 1


def style(name: str, *, size: float, leading: float, color=NAVY,
          font="F01Song", space_after=0, alignment=TA_LEFT) -> ParagraphStyle:
    return ParagraphStyle(name, fontName=font, fontSize=size, leading=leading,
                          textColor=color, spaceAfter=space_after, alignment=alignment,
                          wordWrap="CJK", allowWidows=0, allowOrphans=0)


ST = {}


def para(text: str, key="body") -> Paragraph:
    return Paragraph(text, ST[key])


def heading(kicker: str, title: str, desc: str = "") -> list:
    items = [para(kicker, "kicker"), Spacer(1, 7), para(title, "h1"), Spacer(1, 8)]
    if desc:
        items += [para(desc, "lead"), Spacer(1, 14)]
    return items


def section(title: str, body: str | None = None) -> list:
    items = [Spacer(1, 13), para(title, "h2"), Spacer(1, 6)]
    if body:
        items += [para(body), Spacer(1, 3)]
    return items


def box(text: str, bg=MINT, border=LINE, pad=11) -> Table:
    tab = Table([[para(text, "box")]], colWidths=[499])
    tab.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("BOX", (0, 0), (-1, -1), 0.8, border),
        ("LEFTPADDING", (0, 0), (-1, -1), pad),
        ("RIGHTPADDING", (0, 0), (-1, -1), pad),
        ("TOPPADDING", (0, 0), (-1, -1), pad),
        ("BOTTOMPADDING", (0, 0), (-1, -1), pad),
    ]))
    return tab


def grid(headers: list[str], rows: list[list[str]], widths: list[int],
         *, padding=9, body_style="table") -> Table:
    all_rows = [[para(escape(h), "tablehead") for h in headers]]
    all_rows += [[para(cell, body_style) for cell in row] for row in rows]
    tab = Table(all_rows, colWidths=widths, repeatRows=1, hAlign="LEFT")
    tab.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE]),
        ("LINEBELOW", (0, 0), (-1, 0), 0.7, NAVY),
        ("LINEBELOW", (0, 1), (-1, -1), 0.55, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), padding),
        ("RIGHTPADDING", (0, 0), (-1, -1), padding),
        ("TOPPADDING", (0, 0), (-1, -1), padding),
        ("BOTTOMPADDING", (0, 0), (-1, -1), padding),
    ]))
    return tab


def page_chrome(canvas, doc) -> None:
    canvas.saveState()
    width, height = A4
    canvas.setFillColor(TEAL)
    canvas.rect(0, height - 10, width, 10, fill=1, stroke=0)
    canvas.setFont("F01Hei", 8)
    canvas.setFillColor(GRAY)
    canvas.drawString(48, height - 31, "LAZARUS AGENT  /  F01")
    canvas.drawRightString(width - 48, height - 31, "作品方案候选 · v0.6.53")
    canvas.setStrokeColor(LINE)
    canvas.line(48, 42, width - 48, 42)
    canvas.setFont("F01Song", 8)
    canvas.drawString(48, 27, "2026-12-04  ·  本地工程证据")
    canvas.drawRightString(width - 48, 27, f"第 {doc.page} 页")
    canvas.restoreState()


def build_story(data: dict) -> list:
    story: list = []
    story += heading("F01 · 数智创意赛题 / 补充材料", "遗留软件复活智能体",
                     "把老 APK 变成面向指定 Android 版本、可追溯且可继续修复的候选安装包。")
    story.append(box("<b>输入：</b>旧 APK、目标 Android 版本及自然语言需求。<br/>"
                     "<b>输出：</b>分析记录、签名候选 APK、设备验证结果与失败反馈。"
                     "用户可在对话中继续提交复现步骤或截图，形成下一轮修复。"))
    story += section("问题与使用场景",
                     "旧应用可能因目标 SDK 门槛、权限和运行时变化无法在新手机安装或启动；"
                     "即使成功运行，原维护者停止更新后，界面或行为问题仍无处反馈。"
                     "普通用户缺少解包、修改、签名和 Android 设备复测能力。")
    story.append(box("<b>真实案例 · Sensor Readout 2.4：</b>原包在 Android 16 / API 36 x86_64 上"
                     "因过低目标 SDK 被系统拒装。工作台离线生成修复包后，已完成安装、启动、导出；"
                     "另一个全新模拟器独立重装同一导出包，进入 ReadoutActivity。"
                     "这是兼容性修复案例，不代表传感器数值准确性已验证。", PALE))
    story += section("用户看到的完整流程")
    story.append(grid(["步骤", "工作台动作", "可核对的结果"], [
        ["01  导入", "选择或拖入 APK，指定目标版本；可先运行原包。", "原包清单、安装与启动基线"],
        ["02  分析", "离线规则先检查；可选模型按证据读取资源、代码与日志。", "问题判断与工具轨迹"],
        ["03  修改", "限制写入范围，编辑后重打包、签名。", "带哈希的候选 APK"],
        ["04  验证", "在隔离设备安装、操作并对照复现步骤。", "设备回执与通过/失败状态"],
        ["05  继续", "把运行错误、截图和步骤送回对话。", "下一轮修复或明确待验证草稿"],
    ], [61, 233, 205], padding=7))
    story += [Spacer(1, 12), para("<b>设计原则：</b>候选 APK 可安装，仅说明安装检查通过；功能是否完成由独立设备步骤决定。", "small")]
    story.append(PageBreak())

    story += heading("01 / 方案机制", "一个可审计的修复回路",
                     "以目标版本和用户验收步骤约束修复过程，保留每轮输入、工具操作与设备结果。")
    story.append(grid(["层级", "工作内容"], [
        ["任务入口", "导入旧 APK、选择 Android 版本；对话接收兼容问题、功能需求、运行错误与截图反馈。"],
        ["证据整理", "读取 Manifest、资源、smali、设备日志和截图；为候选修改建立文件路径与方法定位。"],
        ["工具执行", "Agent 在受限工具面中读取、编辑、构建、签名、安装与操作；执行记录可以复查。"],
        ["独立验收", "对照原版行为和固定步骤，比较候选在目标系统中的安装、启动、界面与功能。"],
        ["反馈迭代", "失败时保留草稿和具体失败步，用户可继续说明问题；通过时提供可导出的安装包。"],
    ], [96, 403], padding=9))
    story += section("v0.6.53 的通用导航增量",
                     "系统将可追踪的界面文字关联到资源 ID、smali 引用与同类事件方法候选，"
                     "例如监听器注册和 lambda 回调；首轮只给简短线索，修改前仍需读取完整方法并核对当前哈希。"
                     "若线索不足，Agent 可扩大工具范围。这些机制没有写死具体应用名或“汉化”等需求类型。")
    story.append(box("<b>当前验证级别：</b>已在自有雨伞借还 APK 上离线找到 setOnClickListener 与两个"
                     "lambda$onCreate 候选；两处点击文字的首轮证据约 3,229 字符。"
                     "同版真实 Flash 试验随后运行，但行为验收仍在第 7 步失败；静态线索不能替代功能验证。", PALE))
    story += section("三个面向评审的技术点")
    story.append(grid(["目标版本驱动", "可控工具调用", "证据绑定验收"], [[
        "同一 APK 可选择目标版本；安装策略与运行环境按版本检查。",
        "模型是可选的；读取、编辑、构建和设备操作有边界、预算与轨迹。",
        "源包、候选包、设备安装包用哈希关联；失败步骤保留为可复测证据。",
    ]], [166, 166, 167], padding=8))
    story += [Spacer(1, 13), para("<b>适用边界：</b>静态候选用于缩小搜索范围，不等于已找到正确业务回调；任意旧 APK 与任意功能需求都需逐项验证。", "small")]
    story.append(PageBreak())

    story += heading("02 / 可复核结果", "能力、失败与证据放在同一页",
                     "以下数字均来自冻结回执或版本记录；不同版本的结果不混作同一次验收。")
    story.append(grid(["范围", "结果", "结论"], [
        ["v0.6.53<br/>桌面入口", "Python 328 项通过、2 项因 Windows 符号链接权限跳过；前端 13 项通过。便携环境 1,261 个文件匹配，EXE 自检及 Java/ADB/Apktool 退出 0。受控窗口与 API 启动复测通过。", "工程可启动；功能结果见同版独立验收。"],
        ["v0.6.53<br/>真实 Flash", "冻结雨伞借还需求：6 次请求、44,190 tokens、2 次签名构建。候选在 API 36 安装、启动；15 步验收的第 7 步期望 On loan: 2，实际仍为 On loan: 3。", "功能未通过；结果为待补充反馈，候选保留为草稿。设备与候选哈希一致。"],
        ["v0.6.52<br/>Sensor Readout", "原版在 API 36 x86_64 拒装；工作台离线修复后安装、启动、导出。独立新模拟器重装同一 APK，进入 ReadoutActivity，目标进程日志未见致命崩溃。模型调用 0。", "已通过该旧包的兼容路径；未验证传感器数据准确性或 ARM64 真机。"],
        ["v0.6.52<br/>历史 Flash", "同一冻结需求此前运行 7 次请求、45,593 tokens、2 次签名构建；候选同样在第 7 步未达到 On loan: 2。", "两版均未完成该功能；v0.6.53 的静态导航尚未转化为行为成功。"],
        ["历史 P1B<br/>v0.6.15", "冻结评测：正例 16/18、主案例 2/3、反例拒绝 6/6 且误验收 0/6、留出样本 3/3。", "联合门槛未通过；它是历史基线，不是 v0.6.53 成功率。"],
    ], [97, 266, 136], padding=7))
    story += section("如何解读这些结果")
    story.append(box("<b>已证实：</b>旧包的一个明确安装障碍能被离线修复，并在 Android 16 模拟器独立重装。<br/>"
                     "<b>仍需攻克：</b>开放式功能修改中的正确回调定位与行为代码改动。"
                     "v0.6.53 已做限额真实模型试验，但最终行为验收未通过。", MINT))
    story += [Spacer(1, 13), para("<b>桌面检查注记：</b>首次脚本仅采样一次 WebView2 进程而退出 1；改为最长 12 秒轮询后，隔离目录复测观察到窗口、API 和子进程就绪，正常退出并清理。此记录不等于视觉布局验收。", "small")]
    story.append(PageBreak())

    story += heading("03 / 交付与复现", "评委可以怎样独立检查",
                     "当前候选以完整本地 dist/ 和证据文件为准；源码仓库本身不包含可直接运行的 EXE。")
    story.append(grid(["次序", "操作", "应看到"], [
        ["1", "保留整个 dist/；运行 Lazarus-Agent.exe，检查运行环境与 API 36。", "工作台窗口、环境状态和可选设备"],
        ["2", "从 old_apk/ 导入 Sensor-Readout-2.4.apk；选 Android 16，尝试运行原版。", "系统提示目标 SDK 过低，原版拒装"],
        ["3", "点击“修复并验证”，查看运行记录；导出修复后的 APK。", "候选安装、启动和导出记录"],
        ["4", "在新的 API 36 x86_64 设备重装导出包，打开 ReadoutActivity。", "安装包哈希一致；基础页面可进入"],
        ["5", "如需评估功能改造，使用冻结步骤比较原包与候选，并查看失败步。", "不得以“可安装”替代功能通过"],
    ], [42, 286, 171], padding=8))
    story += section("证据索引")
    story.append(grid(["证据", "位置与作用"], [
        ["当前 EXE / 环境", "dist/Lazarus-Agent.exe；build/portable-env-0653.json；build/desktop-0653-retry.json"],
        ["兼容案例", "build/f01-v0652-sensor-offline/receipt.json；build/f01-v0652-sensor-functional/receipt.json"],
        ["当前功能试验", "build/f01-v0653-open-feature-flash/receipt.json、acceptance.json 与 candidate.apk"],
        ["历史功能对照", "build/f01-v0652-open-feature-flash/receipt.json 与 acceptance.json"],
        ["冻结评测", "docs/validation/f01-p1b/results.json；版本说明见 docs/validation/"],
    ], [111, 388], padding=6, body_style="path"))
    story += section("交付边界与下一轮验收",
                     "当前便携自检是在开发机上移除开发 SDK / Java 路径影响后进行；尚未在另一台真正空环境 Windows 机器复验。"
                     "Android 16 独立验证使用 x86_64 模拟器，ARM64 真机尚未完成同版验收。"
                     "v0.6.53 冻结任务的真实 Flash 试验已完成，仍未通过功能步骤。下一轮应围绕错误回调"
                     "与行为代码改动补强通用流程，保持 APK、任务、预算和独立验收标准可比。")
    story.append(box("<b>材料身份：</b>本文件是当前版本的 F01 补充方案候选；不替代赛事官方表格或终评材料。"
                     "本地证据哈希随附于同目录 JSON 清单。", PALE))
    return story


def main() -> None:
    evidence = checked_evidence()
    fonts()
    ST.update({
        "kicker": style("kicker", size=9, leading=13, color=TEAL, font="F01Hei"),
        "h1": style("h1", size=24, leading=30, font="F01Hei"),
        "h2": style("h2", size=13, leading=19, font="F01Hei"),
        "lead": style("lead", size=11.1, leading=17.5, color=GRAY),
        "body": style("body", size=10.1, leading=16.5),
        "box": style("box", size=10.1, leading=16),
        "tablehead": style("tablehead", size=9.4, leading=14.2, color=colors.white, font="F01Hei"),
        "table": style("table", size=9.1, leading=14.2),
        "path": style("path", size=8.65, leading=13.3),
        "small": style("small", size=8.8, leading=14, color=GRAY),
    })
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(OUT_PDF), pagesize=A4, leftMargin=48,
                            rightMargin=48, topMargin=58, bottomMargin=55,
                            title="遗留软件复活智能体 · F01 作品方案候选 v0.6.53",
                            author="重邮GGBond", subject="F01 数智创意赛题补充材料")
    doc.build(build_story(evidence), onFirstPage=page_chrome, onLaterPages=page_chrome)
    manifest = {
        "schema": 1,
        "candidate": True,
        "app_version": APP_VERSION,
        "pdf": OUT_PDF.name,
        "pdf_sha256": sha256(OUT_PDF),
        "evidence": {FILES[name]: EXPECTED[name] for name in FILES},
        "source_documents": {rel: sha256(ROOT / rel) for rel in SOURCE_DOCS},
        "limitations": ["v0.6.53 真实模型功能改造验收未通过", "未完成异机空环境 Windows 复验",
                        "未完成 ARM64 真机同版复验", "Sensor Readout 传感器数值准确性未验收"],
    }
    OUT_MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"pdf": str(OUT_PDF), "sha256": manifest["pdf_sha256"],
                      "manifest": str(OUT_MANIFEST)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
