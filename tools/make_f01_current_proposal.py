"""Create a dated F01 proposal candidate from the current, measured artifacts.

The PDF is a submission draft. It deliberately separates the current desktop
build, historic frozen cohort, and exploratory Sensor Readout feedback loop.
"""
from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import re
import subprocess
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "交付/2026-12-03-当前版候选/遗留软件复活智能体-F01方案候选-r9.pdf"
TEAL = colors.HexColor("#076d69")
INK = colors.HexColor("#1c353b")
MUTED = colors.HexColor("#5a7075")
PALE = colors.HexColor("#e8f4f1")
WIDTH, HEIGHT = A4
CONTENT = WIDTH - 104


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def build(output):
    exe = ROOT / "dist/Lazarus-Agent.exe"
    env_manifest = ROOT / "dist/env/manifest.json"
    candidate = ROOT / "artifacts/verified/Sensor-Readout-2.4-Flash工作台反馈修复-Android16模拟器.apk"
    cohort = ROOT / "docs/validation/f01-p1b/results.json"
    visual_report = ROOT / "build/f01-p1c-static/fresh-emulator-2026-12-02-r3-visual.json"
    device_receipt = ROOT / "build/f01-p1c-static/fresh-emulator-2026-12-02-r3-device-receipt.json"
    portable_receipt = ROOT / "build/f01-r9-portable-verification.json"
    exe_selftest = ROOT / "build/f01-r9-exe-selftest.json"
    desktop_smoke = ROOT / "build/f01-r9-desktop-smoke-2.json"
    test_report = ROOT / "build/f01-r9-unit.log"
    offline_candidate = ROOT / "build/f01-r9-sensor-workbench/exported.apk"
    offline_api = ROOT / "build/f01-r9-sensor-workbench/receipt.json"
    offline_functional = ROOT / "build/f01-r9-sensor-functional/receipt.json"
    ui_candidate = ROOT / "build/f01-r9-sensor-ui-video3/exported-ui.apk"
    ui_receipt = ROOT / "build/f01-r9-sensor-ui-video3/receipt.json"
    ui_functional = ROOT / "build/f01-r9-sensor-ui-video-functional/receipt.json"
    ui_video = ROOT / "build/f01-r9-sensor-ui-video3/same-exe-workbench.webm"
    ui_highlight = ROOT / "build/f01-r9-sensor-ui-video3/同版界面操作精剪.mp4"
    ui_video_manifest = ui_highlight.with_suffix(".json")
    optional_video_zip = ROOT / "交付/2026-12-03-当前版候选/重邮GGBond-F01-其他材料视频候选.zip"
    optional_video_receipt = optional_video_zip.with_suffix(".json")
    p01_trial = ROOT / "build/f01-review/0615-P1B评审包 解压复测/P1B 前瞻复验/评测记录/P01-agent-1"
    p01_result, p01_acceptance, p01_trace, p01_candidate = (
        p01_trial / name for name in ("result.json", "acceptance.json", "agent-trace.json", "candidate.apk")
    )
    for path in (exe, env_manifest, candidate, cohort, visual_report, device_receipt,
                 portable_receipt, exe_selftest, desktop_smoke, test_report,
                 offline_candidate, offline_api, offline_functional,
                 ui_candidate, ui_receipt, ui_functional, ui_video, ui_highlight, ui_video_manifest,
                 optional_video_zip, optional_video_receipt,
                 p01_result, p01_acceptance, p01_trace, p01_candidate):
        if not path.is_file():
            raise FileNotFoundError(path)
    exe_hash, env_hash, candidate_hash = map(sha256, (exe, env_manifest, candidate))
    if candidate_hash != "50bda66e12092eb0a0c8ac5e47a7c94fff5c046e5bc8b78c801ede81f5fc7711":
        raise ValueError("Sensor Readout candidate no longer matches verified evidence")
    commit = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT).decode().strip()
    app_commit = subprocess.check_output(
        ["git", "log", "-1", "--format=%h", "--", "agent_workspace.py", "feature_agent.py", "desktop.py", "workbench.py", "bench_device.py", "web/about.js"],
        cwd=ROOT).decode().strip()
    data = json.loads(cohort.read_text(encoding="utf-8"))
    counts = data["counts"]
    p01 = json.loads(p01_result.read_text(encoding="utf-8"))
    p01_check = json.loads(p01_acceptance.read_text(encoding="utf-8"))
    p01_steps = json.loads(p01_trace.read_text(encoding="utf-8"))["tools"]
    p01_hash = sha256(p01_candidate)
    if (p01.get("build_attempts") != 2 or p01.get("behavior_verified") is not True
            or p01_check.get("status") != "behavior-verified"
            or p01_check.get("candidate_sha256") != p01_hash
            or p01_hash != "849c1d09545c7b413f39df5dd9d0bf3c42a6a9a6f35496a6046a49848ed4ee97"
            or not any("Field Route keeps stopping" in str(row.get("result", "")) for row in p01_steps)
            or next((row.get("state") for row in data["rows"] if row.get("trial") == "P01-one-build-1"), None) != "passed"):
        raise ValueError("P01 feedback trace or one-build comparison no longer matches the proposal")
    visual = json.loads(visual_report.read_text(encoding="utf-8"))
    device = json.loads(device_receipt.read_text(encoding="utf-8"))
    portable = json.loads(portable_receipt.read_text(encoding="utf-8"))
    selftest = json.loads(exe_selftest.read_text(encoding="utf-8"))
    smoke = json.loads(desktop_smoke.read_text(encoding="utf-8"))
    api_receipt = json.loads(offline_api.read_text(encoding="utf-8"))
    functional = json.loads(offline_functional.read_text(encoding="utf-8"))
    ui = json.loads(ui_receipt.read_text(encoding="utf-8"))
    ui_function = json.loads(ui_functional.read_text(encoding="utf-8"))
    video = json.loads(ui_video_manifest.read_text(encoding="utf-8"))
    other_video = json.loads(optional_video_receipt.read_text(encoding="utf-8"))
    ui_hash = sha256(ui_candidate)
    if (ui.get("exe_sha256") != exe_hash or ui.get("api") != 36
            or ui.get("model") is not None or ui.get("page_errors")
            or ui.get("candidate_install_exit") != 0 or ui.get("candidate_launch_exit") != 0
            or ui.get("export_sha256") != ui_hash
            or ui_function.get("apk_sha256") != ui_hash
            or ui_function.get("scoped_crash") is not False
            or ui_function.get("device_stopped") is not True
            or "ReadoutActivity" not in ui_function.get("focus", "")
            or video.get("raw_video_sha256") != sha256(ui_video)
            or video.get("highlight_sha256") != sha256(ui_highlight)
            or video.get("apk_sha256") != ui_hash
            or video.get("exe_sha256") != exe_hash
            or other_video.get("video_sha256") != sha256(ui_highlight)
            or other_video.get("zip_sha256") != sha256(optional_video_zip)):
        raise ValueError("Current EXE UI or independent sensor-page evidence no longer matches")
    if (not visual["passed"] or visual["text"]["repaired_frame_2"]["legend_to_samplerate_gap_px"] != 52
            or visual["curve"]["changed_blue_pixels"] != 720
            or device["api"]["stdout"].strip() != "36"
            or device["abi"]["stdout"].strip() != "x86_64"
            or device["install"]["exit"] != 0 or device["launch"]["exit"] != 0
            or device["crash"]["stdout"].strip()
            or "ReadoutActivity" not in device["focus"]["stdout"]):
        raise ValueError("Fresh simulator evidence no longer matches the proposal")
    if (portable["exe_sha256"] != exe_hash or portable["files_verified"] != 1261
            or portable["self_test_exit"] != 0
            or any(portable["tool_exits"].get(name) != 0 for name in ("java", "adb", "apktool"))
            or "list_methods" not in selftest["agent_tools"]):
        raise ValueError("Desktop or portable self-test evidence no longer matches the proposal")
    if (smoke.get("exe_sha256") != exe_hash
            or smoke.get("window_title_observed") != "Lazarus Agent"
            or not all(smoke.get(key) for key in (
                "backend_ready", "index_ready", "editing_ready", "api36_ready",
                "bundled_webview_profile_created", "webview_process_observed",
                "server_shutdown_logged",
                "task_owned_processes_and_listening_port_cleared"))
            or smoke.get("webview_initialization_error_logged") is not False
            or smoke.get("forced_stop") is not False
            or smoke.get("failure") is not None
            or smoke.get("visual_layout_verified") is not False):
        raise ValueError("桌面受控启动回执与当前候选或证据边界不一致")
    unit_log = test_report.read_text(encoding="utf-8", errors="replace")
    if not re.search(r"(?m)^Ran 240 tests in [0-9.]+s\s+OK\s*$", unit_log):
        raise ValueError("当前单元测试回执与方案不一致")
    offline_hash = sha256(offline_candidate)
    if (api_receipt.get("exe_sha256") != exe_hash or api_receipt.get("input_sha256") != "75b6eef24b1a236ca597396158d1e1089dc3879e65720c9d4703062639b80ed7"
            or api_receipt.get("model") is not None or api_receipt.get("api") != 36
            or api_receipt.get("original_install_exit") == 0
            or api_receipt.get("original_error") != "INSTALL_FAILED_DEPRECATED_SDK_VERSION"
            or api_receipt.get("candidate_install_exit") != 0 or api_receipt.get("candidate_launch_exit") != 0
            or api_receipt.get("candidate_focus") != "de.onyxbits.sensorreadout"
            or api_receipt.get("export_sha256") != offline_hash
            or api_receipt.get("export_bytes") != offline_candidate.stat().st_size):
        raise ValueError("当前 EXE 工作台 API 回执与导出 APK 不一致")
    if (functional.get("api") != 36 or functional.get("avd") != "ReviverBench36"
            or functional.get("apk_sha256") != offline_hash
            or functional.get("install_run", {}).get("install", {}).get("exit") != 0
            or functional.get("install_run", {}).get("launch", {}).get("exit") != 0
            or "ReadoutActivity" not in functional.get("focus", "")
            or not functional.get("pid") or functional.get("scoped_crash")
            or functional.get("device_stopped") is not True):
        raise ValueError("同一导出 APK 的传感器功能复测未通过")

    pdfmetrics.registerFont(TTFont("F01Song", "C:/Windows/Fonts/simsun.ttc", subfontIndex=0))
    pdfmetrics.registerFont(TTFont("F01Hei", "C:/Windows/Fonts/simhei.ttf"))
    body = ParagraphStyle("body", fontName="F01Song", fontSize=10.2, leading=16.5,
                          spaceAfter=8, wordWrap="CJK", textColor=INK)
    title = ParagraphStyle("title", parent=body, fontName="F01Hei", fontSize=23,
                           leading=30, spaceAfter=11)
    subtitle = ParagraphStyle("subtitle", parent=body, fontName="F01Hei", fontSize=13,
                              leading=20, textColor=TEAL, spaceAfter=13)
    head = ParagraphStyle("head", parent=body, fontName="F01Hei", fontSize=13,
                          leading=20, textColor=TEAL, spaceBefore=12, spaceAfter=7)
    small = ParagraphStyle("small", parent=body, fontSize=8.8, leading=13.5, spaceAfter=5)
    center = ParagraphStyle("center", parent=body, alignment=TA_CENTER,
                            fontName="F01Hei", fontSize=10, leading=16)
    story = []

    def p(value, style=body):
        return Paragraph(value, style)

    def section(name, content):
        story.extend((p(name, head), p(content)))

    def table(headers, rows, widths):
        values = [[p(escape(str(item)), small) for item in row]
                  for row in [headers, *rows]]
        item = Table(values, colWidths=widths, repeatRows=1, hAlign="LEFT")
        item.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), PALE),
            ("BOX", (0, 0), (-1, -1), .5, colors.HexColor("#b9d7d2")),
            ("LINEBELOW", (0, 0), (-1, 0), .7, TEAL),
            ("LINEBELOW", (0, 1), (-1, -1), .3, colors.HexColor("#d8e8e4")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.extend((item, Spacer(1, 8)))

    story.extend((p("F01 数智创意 · 参赛方案候选 / 2026-12-03", small),
                  p("遗留软件复活智能体", title),
                  p("从旧 APK 和一段自然语言需求，走到可在指定 Android 上复测的候选应用", subtitle)))
    story.append(HRFlowable(width="100%", thickness=1.2, color=TEAL, spaceAfter=17))
    section("面向的实际问题", "维护人员手里只有旧版 Android APK，原工程或维护者暂时不可用。换新终端后，旧应用可能被系统拒绝安装，也可能在打开某个页面、读取文件或执行操作时才出错。只调整安装门槛不能保证业务继续可用；需要按原操作要求定位问题、修改、回编、在目标设备验证，并保留下一轮反馈的入口。")
    section("目标使用者与场景", "面向依法持有并获准修改 APK 的设备维护或现场作业团队。主演示使用团队自制的离线巡检单：旧包在 Android 16 默认安装被拒，用户要求恢复使用并记住上次选择的路线，且原说明不能丢失。使用者在导入时选目标系统、写出预期操作，随后可在对话中反馈新的故障或功能需求。该巡检单是合成场景，不代表企业实际部署。")
    table(["使用者操作", "工作台输出及可核验点"], [
        ["导入合法持有的 APK，选择 Android 版本", "分析包名、SDK、ABI、签名及初始运行状态"],
        ["在对话中描述兼容问题或功能修改", "模型按需读取、搜索、编辑代码与资源，构建签名候选"],
        ["实际点击验证，并反馈截图或报错", "设备测试、运行日志、截图、修改差异和继续修复版本链"],
        ["确认关键操作", "下载 APK、行为报告、原包/候选/设备安装哈希"],
    ], [CONTENT * .43, CONTENT * .57])
    section("项目价值的测量方式", "以拿到旧 APK 到关键操作通过的总工时、成功修复率、复测次数、模型调用量、环境准备时间与回滚成本评估，不用一次启动替代功能通过。尚无真实单位试点或经核算的经济收益。")
    story.append(PageBreak())

    story.extend((p("技术路线", title), p("需求驱动的工具执行 + 独立行为验收", subtitle)))
    table(["环节", "执行内容"], [
        ["1 固定输入", "记录输入 SHA-256、目标 API/ABI 与预期操作。保留原包，指定每轮可观察的验收步骤。"],
        ["2 自主分析", "模型按需列文件、搜索文本、读取资源和 smali 方法；可结合用户截图与设备运行证据判断问题。"],
        ["3 修改和构建", "受限工作区中执行有前置哈希的精确修改，Apktool 回编、对齐、签名。错误与预算状态返回对话。"],
        ["4 设备试验", "在选定环境安装候选，启动、点击、读取界面和应用日志，也可截屏给支持视觉输入的模型。"],
        ["5 独立验收", "另行执行固定行为断言，区分已构建、已安装启动及行为通过；核对下载包与设备安装包哈希。"],
        ["6 反馈续修", "失败保持试验候选和诊断，下一轮从明确版本继续；成功版本及差异可追溯。"],
    ], [85, CONTENT - 85])
    section("工程创新点", "把开放自然语言需求与受限工具调用、可回退的 APK 版本链以及模型外部的设备行为验收连成一个闭环。模型可以分析未预先写死的操作需求，工具只允许访问当前任务工作区；候选是否满足用户目标由设备操作与固定断言核验，而不是让模型自行宣称成功。")
    section("依赖与适用边界", "项目自研对话编排、编辑约束、构建/试验协调与独立验收。解包回编依赖 Apktool，设备操作依赖 Android SDK，智能分析可接入 DeepSeek Flash 等兼容接口。缺失目标 ABI 的原生机器码、已经停服的后台、受保护逻辑与未知业务数据不保证自动修复；签名变化和数据迁移应由持有方审核。")
    story.append(PageBreak())

    story.extend((p("已测证据", title), p("分别报告冻结评测、探索性反馈与当前程序", subtitle)))
    section("冻结的跨应用评测（历史批次 P1B）", "DeepSeek Flash 在 Android 16 / API 36 x86_64 专用模拟器运行 42 轮并保存全部终态。该批正例 "
            f"{counts['agent_positives']}/18、主案例 {counts['primary']}/3、反例明确拒绝 {counts['agent_negative_rejected']}/6、错误验收 {counts['agent_false_acceptances']}/6；独立留出任务 {data['held_out_passes']}/3。"
            f"主案例未达预设 3/3，联合门槛未通过。同模型一次构建对照为 {counts['one-build_positive_cases']}/6，因此不能宣称多轮 Agent 普遍优于单次构建。")
    section("冻结批次中的具体反馈续修", "自制离线巡检单 P01 的一次 Flash 轨迹中，首次候选完成构建和安装，但冷启动显示应用持续停止；智能体再读代码、修改 smali、二次构建。第二候选在 Android 16 点击南北路线及两次冷启动后保留选择与原说明，独立验收通过。该题 Agent 三次重复仅两次通过，同模型一次构建对照也通过；此例展示反馈续修过程，不构成多轮优势结论。")
    section("真实旧应用的反馈续修（探索性）", "Sensor Readout 2.4 原包 targetSdk 17，在 Android 16 默认安装被拒。首轮 Flash 候选可启动，但高分辨率详情页图例与采样率不可见。续修时工作台让 Flash 使用设备点击、截图和日志工具，恢复上轮草稿并构建候选；6 次模型请求、68,809 tokens。工作台导出、设备安装回读与候选 SHA-256 一致。该轮使用已有模型草稿和补充提示，属于探索性案例，不能作为冻结对照中的胜率。")
    section("同源反馈对照（12 月 2 日）", "另将首轮候选、同一截图和要求用于冻结的对照。v1/v2 四次运行均在首次修改前超出 60,000 token 限额；v3 的 Agent 用量 42,341，v4 为 32,418，仍无修改或构建，按预注册规则未运行两批对照组。四批没有新候选或设备验收，不能证明 Agent 优于一次构建。v4 后的通用历史压缩改动仅通过离线回归。")
    section("当前程序的离线工作台流程", f"当前 EXE 先经本地 API 完成 Sensor Readout 2.4 导入、原包失败、离线修复和导出；再用该 EXE 提供的页面，在无头 Edge 点击目标版本、选择 APK、运行原包、修复并验证和下载，并录得 64 秒原片与删去等待的精剪。界面下载 APK SHA-256 {ui_hash}，同一文件在重置的 API 36 x86_64 模拟器独立安装并进入加速度详情页，图表、图例、采样率可见，限定日志未见崩溃。此轮不调用模型；原生 WebView 的人工点击和 ARM64 真机仍待复核。")
    story.append(PageBreak())

    story.extend((p("部署、试点与提交", title), p("评委可复核什么，后续还需要什么", subtitle)))
    section("当前 Windows 候选", f"源码提交 {commit}；应用实现提交 {app_commit}；EXE SHA-256 前缀 {exe_hash[:12]}，环境清单前缀 {env_hash[:12]}，完整值见同包清单。240 项单元测试通过；剔除开发机 PATH 后，1261 个环境文件及内置 Java、ADB、Apktool 校验通过。受控启动确认原生窗口、WebView2 和退出清理；该 EXE 提供的页面在无头 Edge 完成导入、修复、预览与下载，原生 WebView 人工点击尚未单独验收。")
    section("使用与迁移", "Windows 桌面程序导入 APK 后选择 Android 版本，离线兼容规则可在不启用模型时使用；复杂需求需配置兼容模型接口。便携目录随附 Java、Android SDK、Apktool 与 WebView2 依赖，模拟器镜像和工具体积较大。用户应保留完整 dist/env 目录并按运行设备准备磁盘与加速能力。模拟器实测范围为 API 36 x86_64；只含 ARM 原生库的应用需相应 ARM 环境。")
    section("评审复核入口", "公开源码提供任务协议、独立验收器、失败记录和差异审查。团队自制样本可随包提供；第三方 Sensor Readout APK 与私有设备日志只用于本机复测，许可核清前不放入公开交付包。评委可分别核对程序哈希、输入与候选哈希、模拟器安装行为和固定评测分母。官方 F01 评分权重为场景 30%、创新 35%、实施 20%、团队 15%。")
    section("官方提交格式", "官网 F01 提交页将“申报书及支撑材料”列为必填压缩包，提示包内仅含 Word、PDF、JPG；“其他材料”用于视频、PPT。同版精剪视频已另打可选候选 ZIP，尚未上传。正式 DOCX 申报书模板仅限审核通过的报名队伍下载，当前尚未取得。此四页 PDF 是支撑方案候选，含源码与 JSON 的独立复核 ZIP 不能直接作为该必填栏位上传；最终以登录后的实际校验为准。")
    table(["下一步", "完成凭据"], [
        ["Android 16 ARM64 真机", "重连并授权后，验证同一候选的安装、详情页与真实传感器读数"],
        ["同条件模型对照", "四批均未出包，v3/v4 未运行对照组；需在新任务冻结成功标准后再验证"],
        ["非开发者试用", "实际试用人的步骤、耗时、卡点与求助；当前未取得"],
        ["最终同版交付", "按官方 DOCX 模板填报并另打合规格式的申报 ZIP；补原生窗口交互录像，登录后台核对并留回执"],
    ], [CONTENT * .37, CONTENT * .63])
    section("试点与团队", "先在获准修改的离线应用试点，固定关键操作、备份与回退，再比较人工与智能体辅助的工时。队伍重邮GGBond，成员刘飞扬，重庆邮电大学；研发使用 AI 辅助，模型服务与开源工具为外部依赖。")

    def decorate(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(TEAL)
        canvas.rect(0, HEIGHT - 8, WIDTH, 8, stroke=0, fill=1)
        canvas.setFont("F01Hei", 8.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(52, HEIGHT - 31, "中国电科网信杯 / F01 数智创意")
        canvas.drawRightString(WIDTH - 52, HEIGHT - 31, "重邮GGBond · 方案候选")
        canvas.setStrokeColor(colors.HexColor("#cedfda"))
        canvas.line(52, 43, WIDTH - 52, 43)
        canvas.setFont("F01Song", 8)
        canvas.drawString(52, 29, "2026-12-03 · 当前源码与设备证据；最终提交前须再冻结")
        canvas.drawRightString(WIDTH - 52, 29, str(doc.page))
        canvas.restoreState()

    output.parent.mkdir(parents=True, exist_ok=True)
    document = SimpleDocTemplate(str(output), pagesize=A4, rightMargin=52, leftMargin=52,
                                 topMargin=55, bottomMargin=57, title="遗留软件复活智能体 F01 方案候选")
    document.build(story, onFirstPage=decorate, onLaterPages=decorate)
    manifest = {"output": str(output), "sha256": sha256(output), "source_commit_at_generation": commit,
                "app_implementation_commit": app_commit, "exe_sha256": exe_hash,
                "env_manifest_sha256": env_hash, "candidate_sha256": candidate_hash,
                "p1b_results_sha256": sha256(cohort), "emulator_visual_report_sha256": sha256(visual_report),
                "emulator_device_receipt_sha256": sha256(device_receipt),
                "portable_receipt_sha256": sha256(portable_receipt),
                "exe_selftest_sha256": sha256(exe_selftest),
                "desktop_smoke_sha256": sha256(desktop_smoke),
                "unit_test_report_sha256": sha256(test_report),
                "offline_api_receipt_sha256": sha256(offline_api),
                "offline_functional_receipt_sha256": sha256(offline_functional),
                "offline_candidate_sha256": offline_hash,
                "ui_candidate_sha256": ui_hash,
                "ui_receipt_sha256": sha256(ui_receipt),
                "ui_functional_receipt_sha256": sha256(ui_functional),
                "ui_raw_video_sha256": sha256(ui_video),
                "ui_highlight_sha256": sha256(ui_highlight),
                "ui_video_manifest_sha256": sha256(ui_video_manifest),
                "optional_video_zip_sha256": sha256(optional_video_zip),
                "optional_video_receipt_sha256": sha256(optional_video_receipt),
                "p01_result_sha256": sha256(p01_result),
                "p01_acceptance_sha256": sha256(p01_acceptance),
                "p01_trace_sha256": sha256(p01_trace),
                "p01_candidate_sha256": p01_hash,
                "status": "submission-draft; physical ARM64 and final video pending"}
    output.with_suffix(".json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    build(parser.parse_args().output)
