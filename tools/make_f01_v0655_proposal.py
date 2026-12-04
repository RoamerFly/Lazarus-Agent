"""Build a judge-facing F01 PDF from pinned local v0.6.55 evidence.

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


OUT_DIR = ROOT / "交付/2026-12-04-v0655-当前版候选"
OUT_PDF = OUT_DIR / "遗留软件复活智能体-F01作品方案-v0.6.55.pdf"
OUT_MANIFEST = OUT_DIR / "F01作品方案-v0.6.55-证据清单.json"

FILES = {
    "exe": "dist/Lazarus-Agent.exe",
    "portable": "build/portable-env-0655.json",
    "desktop": "build/desktop-0655.json",
    "clean_stage": "build/f01-v0655-clean-portable.receipt.json",
    "clean_portable": "build/portable-env-0655-clean.json",
    "clean_desktop": "build/desktop-0655-clean.json",
    "sensor_source": "dist/old_apk/Sensor-Readout-2.4.apk",
    "sensor_export": "build/f01-v0655-sensor-offline/exported.apk",
    "sensor_workbench": "build/f01-v0655-sensor-offline/receipt.json",
    "sensor_independent": "build/f01-v0655-sensor-independent/receipt.json",
    "flash54_trial": "build/f01-v0654-open-feature-flash/receipt.json",
    "flash54_acceptance": "build/f01-v0654-open-feature-flash/acceptance.json",
    "flash54_candidate": "build/f01-v0654-open-feature-flash/candidate.apk",
    "flash55_trial": "build/f01-v0655-open-feature-flash/receipt.json",
    "flash55_acceptance": "build/f01-v0655-open-feature-flash/acceptance.json",
    "flash55_candidate": "build/f01-v0655-open-feature-flash/candidate.apk",
    "agent_source": "feature_agent.py",
    "workspace_source": "agent_workspace.py",
    "p1b": "docs/validation/f01-p1b/results.json",
}
EXPECTED = {
    "exe": "323ae2811651e52f5a138680f2011d899ca9bef13544371299168170b502c482",
    "portable": "dcb514cc6e5b2d88ba2e9350d577c9777f21930f084e662d5bb60f15d05f1805",
    "desktop": "48a5d08fda63ee8b7c060352721d2b4f854d8deaef83fe10af5cc1e2ad50cb8e",
    "clean_stage": "27f81de9f7d771a04455156865790da0e56e35676ffb21c5d9da3116d9b8f3ba",
    "clean_portable": "98aaabd8e3dccf3fd148b465492ab0f1a9138d7d7d69b39d9957f696f6d9fe8c",
    "clean_desktop": "b9de7b20ebf5ab6ce57c1497cc96c4a66dd8c90e179c06e65aa053828ef984ec",
    "sensor_source": "75b6eef24b1a236ca597396158d1e1089dc3879e65720c9d4703062639b80ed7",
    "sensor_export": "7d30f892542191420c430c81a1be4a63d7ba533dff7fc0565a78061fec12b024",
    "sensor_workbench": "4c3d8906ae40bb49765348ffac7ffacdfcd0c7cc1892ecd3f425a9b32e9321e0",
    "sensor_independent": "b3d7d8f898507538428fe41c4281fdbdeaf478548e3321f552bbf89a16961293",
    "flash54_trial": "dae8d62a7fc930f20db516c0c0240af5bf461f489fc640d4cfc8461163452a97",
    "flash54_acceptance": "ffe934936fac9d9b813c21694a3610cb5fc15db6000e157a79a660523642b2ac",
    "flash54_candidate": "9210b9c94dbb71426425761d9e786507fafe68c1c4ac520e645839fd50cd5752",
    "flash55_trial": "7637d6faa1e54c20d18235ba8c406f6674ac0384cc266cd349a83eec07ac4f96",
    "flash55_acceptance": "08cc7b09ab833e2b2d153b60e8cb510ac23223d8027e7109a26a3e503f1672aa",
    "flash55_candidate": "2eef98c638fa49400f244f5c5141e3050f44821d493380ec1bb222311a589e6d",
    "agent_source": "ebd77ff808f7a3b62c74c48b2954ed100680b6b74b61b5c7073aff3f870c90ad",
    "workspace_source": "e5dec449c9377121df2c641361602c527cf8b01454807817a9c65ebc4ad26ceb",
    "p1b": "801090c1376e403b1e4a16c0d88d6635c869756320a4257c33e2a452e472265a",
}
SOURCE_DOCS = (
    "README.md",
    "docs/validation/2026-12-04-v0654-open-feature-flash.md",
    "docs/validation/2026-12-04-v0655-behavior-recovery.md",
    "docs/validation/2026-12-04-v0655-open-feature-flash.md",
    "docs/validation/2026-12-04-v0652-engineering.md",
    "docs/validation/f01-p1b/report.md",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def checked_evidence() -> dict:
    if APP_VERSION != "0.6.55":
        raise ValueError(f"Expected application v0.6.55, found {APP_VERSION}")
    for name, rel in FILES.items():
        path = ROOT / rel
        expected = EXPECTED[name]
        if (not isinstance(expected, str) or len(expected) != 64 or
                any(char not in "0123456789abcdef" for char in expected)):
            raise ValueError(f"Evidence hash is not pinned: {rel}")
        if not path.is_file() or sha256(path) != expected:
            raise ValueError(f"Missing or changed evidence: {rel}")
    for rel in SOURCE_DOCS:
        if not (ROOT / rel).is_file():
            raise ValueError(f"Missing source document: {rel}")

    data = {name: json.loads((ROOT / FILES[name]).read_text(encoding="utf-8"))
            for name in ("portable", "desktop", "clean_stage", "clean_portable",
                         "clean_desktop", "sensor_workbench", "sensor_independent",
                         "flash54_trial", "flash54_acceptance", "flash55_trial",
                         "flash55_acceptance", "p1b")}
    portable = data["portable"]
    desktop = data["desktop"]
    clean_stage = data["clean_stage"]
    clean_portable = data["clean_portable"]
    clean_desktop = data["clean_desktop"]
    sensor = data["sensor_workbench"]
    independent = data["sensor_independent"]
    flash54 = data["flash54_trial"]
    acceptance54 = data["flash54_acceptance"]
    flash55 = data["flash55_trial"]
    acceptance55 = data["flash55_acceptance"]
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
    if not (clean_stage["exe_sha256"] == EXPECTED["exe"]
            and clean_stage["file_count"] == 1706
            and clean_stage["included_samples"] == []
            and "data" in clean_stage["excluded_runtime_state"]
            and clean_portable["exe_sha256"] == EXPECTED["exe"]
            and clean_portable["files_verified"] == 1261
            and clean_portable["self_test_exit"] == 0
            and clean_portable["developer_path_removed"]
            and all(v == 0 for v in clean_portable["tool_exits"].values())
            and clean_desktop["exe_sha256"] == EXPECTED["exe"]
            and all(clean_desktop[k] for k in ("backend_ready", "index_ready", "editing_ready",
                                               "api36_ready", "window_title_observed",
                                               "webview_process_observed",
                                               "task_owned_processes_and_listening_port_cleared"))
            and not clean_desktop["forced_stop"] and clean_desktop["failure"] is None
            and clean_desktop["visual_layout_verified"] is False):
        raise ValueError("Clean portable stage evidence does not support the PDF")
    if not (sensor["exe_sha256"] == EXPECTED["exe"]
            and sensor["source_sha256"] == EXPECTED["sensor_source"]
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
    if not (flash54["exe_sha256"] ==
            "f4dfbfc08a8c1855ce9a6a03b6561b45247bb0efb082e59240bff37f15d4b5b8"
            and flash54["source_sha256"] ==
            "84ff3a524df0db31350262fb1c8336aabe75137cc0bcda46a9828b5d80ba40ca"
            and flash54["target_api"] == 36
            and flash54["model"] == "deepseek-flash"
            and flash54["model_call_cap"] == 8
            and flash54["model_token_cap"] == 50000
            and flash54["relay"]["calls"] == 6
            and flash54["model_usage"]["total_tokens"] == 44503
            and flash54["build_count"] == 2
            and flash54["outcome"] == "needs_input" and flash54["draft"]
            and flash54["candidate_sha256"] == EXPECTED["flash54_candidate"]
            and flash54["acceptance_sha256"] == EXPECTED["flash54_acceptance"]
            and flash54["acceptance_status"] == "incomplete"
            and flash54["workbench_acceptance_passed"] is False
            and flash54["cleanup_ok"] and flash54["cleanup"]["relay_closed"]
            and flash54["cleanup"]["exe_cleared"] and flash54["cleanup"]["adb_clear"]):
        raise ValueError("v0.6.54 real Flash trial evidence does not support the PDF")
    if not (acceptance54["status"] == "incomplete"
            and acceptance54["targets"] == [36]
            and len(acceptance54["steps"]) == 15
            and acceptance54["input_sha256"] == flash54["source_sha256"]
            and acceptance54["candidate_sha256"] == EXPECTED["flash54_candidate"]
            and len(acceptance54["rows"]) == 1
            and acceptance54["rows"][0]["api"] == 36):
        raise ValueError("v0.6.54 independent Flash acceptance changed")
    candidate54 = acceptance54["rows"][0]["candidate"]
    steps54 = candidate54["steps"]
    if not (candidate54["install"] == "passed"
            and candidate54["launch"] == "passed"
            and candidate54["function"] == "failed"
            and candidate54["device"]["installed_sha256"] == EXPECTED["flash54_candidate"]
            and len(steps54) == 7
            and all(step["status"] == "passed" for step in steps54[:6])
            and steps54[6]["action"] == "expect"
            and steps54[6]["value"] == "On loan: 2"
            and steps54[6]["status"] == "failed"
            and any(node.get("text") == "On loan: 3" for node in steps54[6]["observed"])):
        raise ValueError("v0.6.54 Flash step 7 observation changed")
    if not (flash55["exe_sha256"] == EXPECTED["exe"]
            and flash55["case_sha256"] == flash54["case_sha256"]
            and flash55["source_sha256"] == flash54["source_sha256"]
            and flash55["target_api"] == 36
            and flash55["model"] == "deepseek-flash"
            and flash55["model_call_cap"] == 8
            and flash55["model_token_cap"] == 50000
            and flash55["relay"]["calls"] == 6
            and flash55["model_usage"]["total_tokens"] == 41833
            and flash55["build_count"] == 1
            and flash55["outcome"] == "needs_input" and flash55["draft"]
            and flash55["candidate_sha256"] == EXPECTED["flash55_candidate"]
            and flash55["acceptance_sha256"] == EXPECTED["flash55_acceptance"]
            and flash55["acceptance_status"] == "incomplete"
            and flash55["workbench_acceptance_passed"] is False
            and flash55["cleanup_ok"] and flash55["cleanup"]["relay_closed"]
            and flash55["cleanup"]["exe_cleared"] and flash55["cleanup"]["adb_clear"]):
        raise ValueError("v0.6.55 real Flash trial evidence does not support the PDF")
    if not (acceptance55["status"] == "incomplete"
            and acceptance55["targets"] == [36]
            and len(acceptance55["steps"]) == 15
            and acceptance55["input_sha256"] == flash55["source_sha256"]
            and acceptance55["candidate_sha256"] == EXPECTED["flash55_candidate"]
            and len(acceptance55["rows"]) == 1
            and acceptance55["rows"][0]["api"] == 36):
        raise ValueError("v0.6.55 independent Flash acceptance changed")
    candidate55 = acceptance55["rows"][0]["candidate"]
    steps55 = candidate55["steps"]
    if not (candidate55["install"] == "passed"
            and candidate55["launch"] == "passed"
            and candidate55["function"] == "failed"
            and candidate55["device"]["installed_sha256"] == EXPECTED["flash55_candidate"]
            and len(steps55) == 7
            and all(step["status"] == "passed" for step in steps55[:6])
            and steps55[6]["action"] == "expect"
            and steps55[6]["value"] == "On loan: 2"
            and steps55[6]["status"] == "failed"
            and any(node.get("text") == "On loan: 3" for node in steps55[6]["observed"])):
        raise ValueError("v0.6.55 Flash step 7 observation changed")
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
    canvas.drawRightString(width - 48, height - 31, "作品方案候选 · v0.6.55")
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
    story.append(box("<b>同版案例 · Sensor Readout 2.4：</b>原包在 Android 16 / API 36 x86_64 上"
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
    story += section("v0.6.55 的通用续修增量",
                     "工作台把失败断言回溯到最近一次点击，再给出静态事件方法候选、当前文件哈希和方法体是否真的改动。"
                     "模型须读取代码后编辑；同一回复内连续精确替换仅在核对本轮自身写入后衔接，跨回复旧哈希继续拒绝。"
                     "这些流程没有写死应用名称、按钮文字或业务补丁。")
    story.append(box("<b>当前验证级别：</b>本版离线回归验证了失败证据包、同回复连续编辑与跨回复旧哈希拒绝；"
                     "v0.6.55 已完成一次限额真实 Flash 试验，候选可安装、启动，但第 7 步仍失败。"
                     "签名包仅为待续修草稿，不能算功能改造成功。", PALE))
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
        ["v0.6.55<br/>桌面与便携", "Python 共 344 项，342 项通过、2 项因 Windows 符号链接权限跳过；前端 13 项通过。便携环境 1,261 个文件匹配。净化副本含 1,706 个文件，EXE/Java/ADB/Apktool 自检与受控窗口启动均通过。", "同机可启动；异机与视觉布局仍待复核。"],
        ["v0.6.55<br/>真实 Flash", "同一冻结需求：6 次请求、41,833 tokens、1 次签名构建。预检提示借出回调且方法体改动数为 0，模型仍未修改回调。候选在 API 36 安装、启动；第 7 步期望 On loan: 2，实得 On loan: 3。", "同版功能未通过；哈希匹配的 APK 仅作待续修草稿。"],
        ["v0.6.54<br/>历史 Flash", "同任务此前运行 6 次请求、44,503 tokens、2 次签名构建，亦在第 7 步失败。本版加入续修线索和安全连续编辑，真实试验仍未达到目标。", "两版均未完成该开放式功能任务。"],
        ["v0.6.55<br/>Sensor Readout", "原版在 API 36 x86_64 拒装；当前 EXE 离线修复后安装、启动、导出。第二全新模拟器独立重装同一 APK，进入 ReadoutActivity，目标进程日志未见致命崩溃。模型调用 0。", "同版通过该旧包兼容路径；未验证传感器数值或 ARM64 真机。"],
        ["历史 P1B<br/>v0.6.15", "冻结评测：正例 16/18、主案例 2/3、反例拒绝 6/6 且误验收 0/6、留出样本 3/3。", "联合门槛未通过；不是当前版本的成功率。"],
    ], [97, 266, 136], padding=7))
    story += section("如何解读这些结果")
    story.append(box("<b>已证实：</b>一个旧包的安装障碍可由离线规则修复，并在 Android 16 模拟器独立重装。<br/>"
                     "<b>仍需攻克：</b>开放式功能修改的正确回调定位与完整行为验收；本版真实 Flash 结果仍是失败草稿。", MINT))
    story += [Spacer(1, 13), para("<b>桌面检查注记：</b>当前 EXE 与净化便携副本均在本机隔离目录启动并清理，观察到窗口、API 与 WebView2 子进程；记录不等于视觉布局或空环境异机验收。", "small")]
    story.append(PageBreak())

    story += heading("03 / 交付与复现", "评委可以怎样独立检查",
                     "当前候选以完整本地 dist/ 和证据文件为准；源码仓库本身不包含可直接运行的 EXE。")
    story.append(grid(["次序", "操作", "应看到"], [
        ["1", "保留整个 dist/；运行 Lazarus-Agent.exe，检查运行环境与 API 36。", "工作台窗口、环境状态和可选设备"],
        ["2", "从 old_apk/ 导入 Sensor-Readout-2.4.apk；选 Android 16，尝试运行原版。", "系统提示目标 SDK 过低，原版拒装"],
        ["3", "点击“修复并验证”，查看运行记录；导出修复后的 APK。", "候选安装、启动和导出记录"],
        ["4", "在新的 API 36 x86_64 设备重装导出包，打开 ReadoutActivity。", "安装包哈希一致；基础页面可进入"],
        ["5", "如需评估功能改造，预先固定步骤，比较原包与候选，并查看失败步。", "不得以“可安装”替代功能通过"],
    ], [42, 286, 171], padding=8))
    story += section("证据索引")
    story.append(grid(["证据", "位置与作用"], [
        ["当前 EXE / 环境", "dist/Lazarus-Agent.exe；build/portable-env-0655.json、desktop-0655.json；净化副本同目录回执"],
        ["同版兼容案例", "build/f01-v0655-sensor-offline/ 与 build/f01-v0655-sensor-independent/；各含 receipt.json"],
        ["真实功能试验", "build/f01-v0655-open-feature-flash/；<br/>docs/validation/2026-12-04-v0655-open-feature-flash.md"],
        ["本版机制与回归", "feature_agent.py、agent_workspace.py；本版工程记录与证据清单"],
        ["冻结评测", "docs/validation/f01-p1b/results.json；版本说明见 docs/validation/"],
    ], [111, 388], padding=6, body_style="path"))
    story += section("交付边界与下一轮验收",
                     "当前便携自检是在开发机上移除开发 SDK / Java 路径影响后进行；尚未在另一台真正空环境 Windows 机器复验。"
                     "Android 16 独立验证使用 x86_64 模拟器，ARM64 真机尚未完成同版验收。"
                     "v0.6.54 和 v0.6.55 的冻结任务均已完成限额真实 Flash 试验，也均未通过第 7 步功能断言。"
                     "后续应依据失败轨迹改进续修上下文与实施预算，并以同一标准复测；再评估未见应用。")
    story += [Spacer(1, 7), para("<b>材料身份：</b>本文件是 F01 补充方案候选；不替代赛事官方表格。证据哈希见同目录 JSON 清单。", "small")]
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
                            title="遗留软件复活智能体 · F01 作品方案候选 v0.6.55",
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
        "limitations": ["v0.6.54 与 v0.6.55 真实模型功能改造均在第 7 步失败", "未完成异机空环境 Windows 复验",
                        "未完成 ARM64 真机同版复验", "Sensor Readout 传感器数值准确性未验收"],
    }
    OUT_MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"pdf": str(OUT_PDF), "sha256": manifest["pdf_sha256"],
                      "manifest": str(OUT_MANIFEST)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
