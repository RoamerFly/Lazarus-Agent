"""Build a judge-facing F01 PDF from pinned local v0.6.57 evidence.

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


OUT_DIR = ROOT / "交付/2026-12-04-v0657-当前版候选"
OUT_PDF = OUT_DIR / "遗留软件复活智能体-F01作品方案-v0.6.57.pdf"
OUT_MANIFEST = OUT_DIR / "F01作品方案-v0.6.57-证据清单.json"

FILES = {
    "exe": "dist/Lazarus-Agent.exe",
    "portable": "build/portable-env-0657.json",
    "desktop": "build/desktop-0657.json",
    "clean_stage": "build/f01-v0657-clean-portable.receipt.json",
    "clean_portable": "build/portable-env-0657-clean.json",
    "clean_desktop": "build/desktop-0657-clean.json",
    "sensor_source": "dist/old_apk/Sensor-Readout-2.4.apk",
    "sensor_export": "build/f01-v0657-sensor-offline/exported.apk",
    "sensor_workbench": "build/f01-v0657-sensor-offline/receipt.json",
    "sensor_independent": "build/f01-v0657-sensor-independent/receipt.json",
    "flash57_case": "tools/f01-v0648-open-feature-case.json",
    "flash57_baseline": "build/f01-v0648-open-feature-baseline/receipt.json",
    "flash57_trial": "build/f01-v0657-open-feature-flash/receipt.json",
    "flash57_acceptance": "build/f01-v0657-open-feature-flash/acceptance.json",
    "flash57_candidate": "build/f01-v0657-open-feature-flash/candidate.apk",
    "flash57_independent": "build/f01-v0657-open-feature-independent-run.json",
    "flash57_trace": "build/f01-v0657-open-feature-flash/storage/data/jobs/8f2257cebe1c473fb0ac89083bbf9662/feature-candidates/64c167ace45d4377b0e0ac7415b14899/agent-trace.json",
    "agent_source": "feature_agent.py",
    "workspace_source": "agent_workspace.py",
    "trial_runner": "tools/run_open_feature_flash_case.py",
    "p1b": "docs/validation/f01-p1b/results.json",
}
EXPECTED = {
    "exe": "cb7c58ae85648b9393b367c98a8f35e70517c787fe039548081428d0cf8f6d13",
    "portable": "3551f06a9c7a99e4c8ab269120e096a93aca33bb3d5de636d662e1b8b8986472",
    "desktop": "3451e19c2959cc8c727f237e62bc2e1f07e6425717a38284e04a61a7e701abd3",
    "clean_stage": "758735a79a7a8830b91f40a2da878cff46eea5267a93d77a9e1369af85ab96a1",
    "clean_portable": "0cde65e0f1ddcacffc47d8c83b8841ca58e0e9c5b0db422878fe21fa1ae22a85",
    "clean_desktop": "6991e018f25146433134fc72f9cfba9c9f9cc8f6e7be82fb554c879d7df8d85c",
    "sensor_source": "75b6eef24b1a236ca597396158d1e1089dc3879e65720c9d4703062639b80ed7",
    "sensor_export": "43f8f0b5c0fb387317a5d320493d7ed0c13aed0f8ee5b39a7b354ffdb60e82e3",
    "sensor_workbench": "0b4e7cb4e3aec5c8f5dca434a3d7b4da0d8e1bfbc49c295c265a52caadb9952a",
    "sensor_independent": "be71a988834429bd1b0bc32bf68fe21b9c9da2604b12b22a0d813c35c804a8e6",
    "flash57_case": "c6fcee5b1c73f84a7de9dbf82b5447ec5d438d76520700be079b7bb5a2f33b70",
    "flash57_baseline": "ba5ef301c96ce5b7531e072e82f5707c4e37f9774cb1b6f0ff556ea8e12c1a3d",
    "flash57_trial": "322d6365f784a89c6913b3c0b6ac459679829ddc856cf28db701550d8f60f24f",
    "flash57_acceptance": "58859098e6b8fb24d681235701607669285c01402fd7a0a284fdab2be787b0ba",
    "flash57_candidate": "2188358bc2c47da40bbb986e530248e6b31fb9b73eb49b855a0e136ba2a4fb88",
    "flash57_independent": "561b24fd77b57b28f888c0a7e52059b5102826ff3b04adf2e23fbfddad287b3b",
    "flash57_trace": "2086455f4eec1a43a017db86c3031807388e83b120ca75ed68039c6139d6a7b2",
    "agent_source": "ee743ca198c5f7ee736f8e1c5caf874f929536b7ff87342d65a31b5f1a078228",
    "workspace_source": "50a0399ef033923b12928e6cd6f04b95e4293f301f34624dd64331c2421d4891",
    "trial_runner": "916cd39bf356d6311256a12d8a51e3c974d5309614a915594c78e9294fbc81a3",
    "p1b": "801090c1376e403b1e4a16c0d88d6635c869756320a4257c33e2a452e472265a",
}
SOURCE_DOCS = (
    "README.md",
    "docs/validation/2026-12-04-v0657-batch-lines-flash.md",
    "docs/validation/2026-12-04-v0656-behavior-focus.md",
    "docs/validation/f01-p1b/report.md",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def checked_evidence() -> dict:
    if APP_VERSION != "0.6.57":
        raise ValueError(f"Expected application v0.6.57, found {APP_VERSION}")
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
                         "flash57_case", "flash57_baseline", "flash57_trial",
                         "flash57_acceptance", "flash57_independent",
                         "flash57_trace", "p1b")}
    portable = data["portable"]
    desktop = data["desktop"]
    clean_stage = data["clean_stage"]
    clean_portable = data["clean_portable"]
    clean_desktop = data["clean_desktop"]
    sensor = data["sensor_workbench"]
    independent = data["sensor_independent"]
    frozen_case = data["flash57_case"]
    baseline = data["flash57_baseline"]
    flash = data["flash57_trial"]
    acceptance = data["flash57_acceptance"]
    independent_flash = data["flash57_independent"]
    trace = data["flash57_trace"]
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
    if not (frozen_case["source_sha256"] == flash["source_sha256"]
            and frozen_case["target_api"] == 36
            and frozen_case["model"] == "deepseek-flash"
            and frozen_case["max_model_calls"] == 8
            and frozen_case["model_token_cap"] == 50000
            and baseline["source_sha256"] == flash["source_sha256"]
            and baseline["target_api"] == 36
            and baseline["model_calls"] == 0
            and baseline["observation"]["function"] == "passed"
            and baseline["device_stopped"] is True):
        raise ValueError("Frozen Flash case or original baseline changed")
    if not (flash["exe_sha256"] == EXPECTED["exe"]
            and flash["case_sha256"] == EXPECTED["flash57_case"]
            and flash["baseline_receipt_sha256"] == EXPECTED["flash57_baseline"]
            and flash["target_api"] == 36
            and flash["model"] == "deepseek-flash"
            and flash["model_call_cap"] == 8
            and flash["model_token_cap"] == 50000
            and flash["relay"]["calls"] == 6
            and flash["model_usage"]["total_tokens"] == 42638
            and flash["build_count"] == 1
            and flash["outcome"] == "needs_input" and flash["draft"]
            and flash["candidate_sha256"] == EXPECTED["flash57_candidate"]
            and flash["acceptance_sha256"] == EXPECTED["flash57_acceptance"]
            and flash["acceptance_status"] == "incomplete"
            and flash["traces"][0]["sha256"] == EXPECTED["flash57_trace"]
            and flash["workbench_acceptance_passed"] is False
            and flash["cleanup_ok"] and flash["cleanup"]["relay_closed"]
            and flash["cleanup"]["exe_cleared"] and flash["cleanup"]["adb_clear"]):
        raise ValueError("v0.6.57 real Flash trial evidence does not support the PDF")
    for name, report in (("workbench", acceptance),
                         ("independent", independent_flash)):
        if not (report["status"] == "incomplete"
                and report["targets"] == [36]
                and len(report["steps"]) == 15
                and report["input_sha256"] == flash["source_sha256"]
                and report["candidate_sha256"] == EXPECTED["flash57_candidate"]
                and len(report["rows"]) == 1
                and report["rows"][0]["api"] == 36):
            raise ValueError(f"v0.6.57 {name} Flash acceptance changed")
        candidate = report["rows"][0]["candidate"]
        steps = candidate["steps"]
        if not (candidate["install"] == "passed"
                and candidate["launch"] == "passed"
                and candidate["function"] == "failed"
                and candidate["device"]["installed_sha256"] == EXPECTED["flash57_candidate"]
                and len(steps) == 7
                and all(step["status"] == "passed" for step in steps[:6])
                and steps[6]["action"] == "expect"
                and steps[6]["value"] == "On loan: 2"
                and steps[6]["status"] == "failed"
                and any(node.get("text") == "On loan: 3" for node in steps[6]["observed"])):
            raise ValueError(f"v0.6.57 {name} Flash step 7 changed")
    precheck_rows = [row for row in trace["tools"] if row["tool"] == "behavior_precheck"]
    prefetched = [row for row in trace["tools"] if row.get("behavior_recovery_prefetch")]
    changed = {row["path"] for row in trace["changes"]}
    if not (trace["model_calls"] == 6
            and trace["model_usage"]["total_tokens"] == 42638
            and trace["build_count"] == 1
            and trace["outcome"]["outcome"] == "needs_input"
            and trace["completion_mode"] == "automatic-draft"
            and len(precheck_rows) == 1 and len(prefetched) == 2
            and all(row["ok"] for row in prefetched)
            and precheck_rows[0]["result"]["behavior_recovery"]["preceding_tap"]["index"] == 6
            and precheck_rows[0]["result"]["behavior_recovery"]["modified_method_count"] == 0
            and len(precheck_rows[0]["result"]["behavior_recovery"]["current_method_reads"]) == 2
            and changed == {"res/values/strings.xml",
                            "smali/org/ggbond/umbrelladesk/R$string.smali"}):
        raise ValueError("v0.6.57 Flash callback prefetch or resource-only trace changed")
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
    canvas.drawRightString(width - 48, height - 31, "作品方案候选 · v0.6.57")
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
    story += section("失败回调证据与通用编辑",
                     "行为预检失败后，工作台从失败步骤回溯最近点击，最多精确预读两个静态回调的当前方法全文与哈希。"
                     "v0.6.57 新增受约束的同回复行编辑，离线回归验证批量编辑的顺序和哈希校验。"
                     "静态候选不等于真实事件绑定；模型仍须实际修改正确方法，并由设备步骤验收。")
    story.append(box("<b>真实试验未通过：</b>当前 Flash 收到了两个回调的当前方法全文与哈希，也看到了第 6 步点击线索；"
                     "随后仍读取 onCreate / showCount，只改了字符串资源，未改借出按钮回调。"
                     "6 次请求耗费 42,638 tokens，预算内无法再发一次完整请求；候选第 7 步仍失败。", ROSE, colors.HexColor("#E6C5BF")))
    story += section("三个面向评审的技术点")
    story.append(grid(["目标版本驱动", "可控工具调用", "证据绑定验收"], [[
        "同一 APK 可选择目标版本；安装策略与运行环境按版本检查。",
        "模型是可选的；读取、编辑、构建和设备操作有边界、预算与轨迹。",
        "源包、候选包、设备安装包用哈希关联；失败步骤保留为可复测证据。",
    ]], [166, 166, 167], padding=8))
    story.append(PageBreak())

    story += heading("02 / 可复核结果", "能力、失败与证据放在同一页",
                     "当前桌面、兼容案例和功能试验均绑定 v0.6.57；历史评测单独标明。")
    story.append(grid(["范围", "结果", "结论"], [
        ["桌面与便携", "Python 共 362 项，360 项通过、2 项因 Windows 符号链接权限跳过；前端 13 项通过。便携环境 1,261 个文件匹配。净化副本含 1,706 个文件，EXE / Java / ADB / Apktool 自检与受控窗口启动通过。", "同机可启动；异机与视觉布局仍待复核。"],
        ["通用编辑机制", "离线回归覆盖受约束的同回复批量行编辑、原子失败和哈希校验；失败步骤可预读两个静态回调的当前方法。", "机制已测；不能推断真实模型会改对代码。"],
        ["真实 Flash 功能试验", "6 次请求、42,638 tokens、1 次签名构建。预读两个回调后，模型仍只改 strings.xml 与 R$string.smali；方法体改动数 0。候选安装、启动，但第 7 步期望 On loan: 2，实得 On loan: 3；独立重装复现。", "功能未通过；哈希匹配的 APK 仅作待续修草稿。"],
        ["Sensor Readout", "原版在 API 36 x86_64 拒装；当前 EXE 离线修复后安装、启动、导出。第二全新模拟器独立重装同一 APK，进入 ReadoutActivity，目标进程日志未见致命崩溃。模型调用 0。", "同版通过该旧包兼容路径；未验证传感器数值或 ARM64 真机。"],
        ["历史 P1B<br/>v0.6.15", "冻结评测：正例 16/18、主案例 2/3、反例拒绝 6/6 且误验收 0/6、留出样本 3/3。", "联合门槛未通过；不是当前版本的成功率。"],
    ], [97, 266, 136], padding=7))
    story += section("如何解读这些结果")
    story.append(box("<b>已证实：</b>一个旧包的安装障碍可由离线规则修复，并在 Android 16 模拟器独立重装。<br/>"
                     "<b>尚未通过：</b>真实模型的开放式功能修改。证据已指向回调，模型仍未修改它；下一轮需压缩上下文、创造有效编辑机会，再按同一功能步骤重测。", MINT))
    story += [Spacer(1, 13), para("<b>桌面检查注记：</b>当前 EXE 与净化便携副本均在本机隔离目录启动并清理，观察到窗口、API 与 WebView2 子进程；记录不等于视觉布局或空环境异机验收。", "small")]
    story.append(PageBreak())

    story += heading("03 / 交付与复现", "评委可以怎样独立检查",
                     "当前候选以净化便携包和同版本证据为准；源码仓库本身不包含可直接运行的 EXE。")
    story.append(grid(["次序", "操作", "应看到"], [
        ["1", "保留整个 dist/；运行 Lazarus-Agent.exe，检查运行环境与 API 36。", "工作台窗口、环境状态和可选设备"],
        ["2", "合法取得 Sensor Readout 2.4 原包，放入空的 old_apk/ 并在 Android 16 运行。", "系统提示目标 SDK 过低，原版拒装"],
        ["3", "点击“修复并验证”，查看运行记录；导出修复后的 APK。", "候选安装、启动和导出记录"],
        ["4", "在新的 API 36 x86_64 设备重装导出包，打开 ReadoutActivity。", "安装包哈希一致；基础页面可进入"],
        ["5", "如需评估功能改造，预先固定步骤，比较原包与候选，并查看失败步。", "不得以“可安装”替代功能通过"],
    ], [42, 286, 171], padding=8))
    story += section("证据索引")
    story.append(grid(["证据", "位置与作用"], [
        ["当前 EXE / 环境", "dist/Lazarus-Agent.exe；build/portable-env-0657.json、desktop-0657.json；build/portable-env-0657-clean.json、desktop-0657-clean.json"],
        ["同版兼容案例", "build/f01-v0657-sensor-offline/ 与 build/f01-v0657-sensor-independent/；各含 receipt.json"],
        ["同版真实功能试验", "build/f01-v0657-open-feature-flash/receipt.json、acceptance.json、candidate.apk；build/f01-v0657-open-feature-independent-run.json"],
        ["机制与工程记录", "feature_agent.py、agent_workspace.py；<br/>docs/validation/2026-12-04-v0657-batch-lines-flash.md"],
        ["冻结评测", "docs/validation/f01-p1b/results.json；版本说明见 docs/validation/"],
    ], [111, 388], padding=6, body_style="path"))
    story += section("交付边界与下一轮验收",
                     "便携自检在开发机移除开发 SDK / Java 路径影响后完成；空环境异机 Windows 待验。"
                     "Android 16 独立验证仅为 x86_64，ARM64 真机待验。"
                     "当前 Flash 候选第 7 步失败；下一轮应减少无效读取、留出正确回调的编辑机会，"
                     "再用同一 15 步验收。可安装不等于功能通过。")
    story += [Spacer(1, 6), para("<b>样本与材料：</b>净化包的 old_apk/ 为空，不附第三方 APK；另行合法取得 Sensor 原包并核对 SHA-256。"
                                  "本文件是 F01 补充方案候选，不替代官方表格；证据哈希见同目录 JSON 清单。", "small")]
    return story


def main() -> None:
    evidence = checked_evidence()
    fonts()
    rl_config.invariant = 1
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
                            title="遗留软件复活智能体 · F01 作品方案候选 v0.6.57",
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
        "limitations": ["v0.6.57 Flash 功能改造在第 7 步失败，候选只作待续修草稿", "未完成异机空环境 Windows 复验",
                        "未完成 ARM64 真机同版复验", "Sensor Readout 传感器数值准确性未验收",
                        "净化便携包 old_apk 为空，需另行合法取得样本"],
    }
    OUT_MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"pdf": str(OUT_PDF), "sha256": manifest["pdf_sha256"],
                      "manifest": str(OUT_MANIFEST)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
