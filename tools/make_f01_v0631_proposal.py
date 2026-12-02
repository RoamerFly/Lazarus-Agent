"""Build the v0.6.31 F01 support proposal from checked release evidence.

This is a support PDF, never a substitute for the restricted official form.
All input APKs, screenshots and raw receipts stay in the local ignored tree.
"""
from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab import rl_config
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (HRFlowable, Image, PageBreak, Paragraph,
                               SimpleDocTemplate, Spacer, Table, TableStyle)


ROOT = Path(__file__).resolve().parents[1]
rl_config.invariant = 1
OUT = ROOT / "交付/2026-12-03-当前版候选/遗留软件复活智能体-F01方案候选-v0.6.31-flash-feedback.pdf"
EXE = ROOT / "dist/Lazarus-Agent.exe"
WINDOWS_ZIP = ROOT / "交付/2026-12-03-当前版候选/Lazarus-Agent-windows-x64-online-v0.6.31.zip"
APK = ROOT / "交付/2026-12-03-Sensor-Readout-当前版复测/Sensor-Readout-2.4-Android16-v0.6.31-工作台导出.apk"
UI = ROOT / "build/f01-r10-sensor-ui-video/receipt.json"
DEVICE = ROOT / "build/f01-r10-sensor-functional/receipt.json"
REPEAT = ROOT / "build/f01-r10-sensor-emulator-after-restart/receipt.json"
FLASH_REPEAT = ROOT / "build/f01-r10-flash-feedback-emulator-after-restart/receipt.json"
PORTABLE = ROOT / "build/portable-env-verification-0.6.31.json"
PUBLIC = ROOT / "build/public-windows-verification-0.6.31.json"
VIDEO = ROOT / "build/f01-r10-sensor-ui-video/同版界面操作精剪.json"
COHORT = ROOT / "docs/validation/f01-p1b/results.json"
P01_DIR = ROOT / "build/f01-review/0615-P1B评审包 解压复测/P1B 前瞻复验/评测记录/P01-agent-1"
P01_RESULT = P01_DIR / "result.json"
P01_ACCEPTANCE = P01_DIR / "acceptance.json"
P01_TRACE = P01_DIR / "agent-trace.json"
P01_CANDIDATE = P01_DIR / "candidate.apk"
WORKBENCH_SHOT = ROOT / "build/f01-r10-sensor-ui-video/03-repaired.png"
DETAIL_SHOT = ROOT / "build/f01-r10-sensor-emulator-after-restart/02-accelerometer.png"
FEEDBACK_SHOT = ROOT / "build/f01-r10-flash-feedback-emulator-after-restart/02-accelerometer.png"
P03_AGENT_SUMMARY = ROOT / "build/f01-p03-v0631-matched/agent/summary.json"
P03_AGENT_ACCEPTANCE = ROOT / "build/f01-p03-v0631-matched/agent/acceptance.json"
P03_AGENT_TRACE = ROOT / "build/f01-p03-v0631-matched/agent/agent-trace.json"
P03_AGENT_APK = ROOT / "fixtures/verified/tea-timer-v0631-agent-p03.apk"
P03_CONTROL_SUMMARY = ROOT / "build/f01-p03-v0631-matched/one-build/summary.json"
P03_CONTROL_ACCEPTANCE = ROOT / "build/f01-p03-v0631-matched/one-build/acceptance.json"
P03_CONTROL_APK = ROOT / "fixtures/verified/tea-timer-v0631-one-build-p03.apk"
SENSOR_REPEAT = ROOT / "build/f01-p1c-static/fresh-emulator-2026-12-03-v0631-repeat-device-receipt.json"
SENSOR_VISUAL = ROOT / "build/f01-p1c-static/fresh-emulator-2026-12-03-v0631-repeat-visual.json"
FLASH_FINAL_DIR = ROOT / "build/f01-exe-feedback-flash-v0631-final"
FLASH_FINAL_RECEIPT = FLASH_FINAL_DIR / "receipt.json"
FLASH_FINAL_APK = FLASH_FINAL_DIR / "repaired-candidate.apk"
FLASH_FINAL_TRACE = FLASH_FINAL_DIR / "storage/data/jobs/191632cb66174d83bde0de8922824321/feature-candidates/55b21f4f1855471983151d2c5e42664e/agent-trace.json"
EXPECTED = {
    EXE: "968b3855183f13d6fb90c77d558bef52603a0de727dd92cd29fd9a3c129df456",
    WINDOWS_ZIP: "6ad7d661cc470ba58001fec0e4a4b6e6e85ba25e6e04e27ee120a6177ad274eb",
    APK: "66307c67b3c7ff9066a5ac1ec06a69e19fe82392b9f8ed0dd879c5f983f73a0a",
    FLASH_FINAL_RECEIPT: "053479e1fa32abb9383b935aa43d38bf433963d9d30296b9616648e8cc0606c8",
    FLASH_FINAL_APK: "5c83df7af0ef3db3ee7ea86b8891421be290a2898015dfb22fd19ba7fc3430ae",
    FLASH_FINAL_TRACE: "bd30ac9ece55d8cd782a7bd6d5bca2724b7728ad094342417ca4f0870cde5f62",
}
TEAL = colors.HexColor("#076d69")
INK = colors.HexColor("#18333b")
MUTED = colors.HexColor("#5d7378")
PALE = colors.HexColor("#e9f4f2")
LINE = colors.HexColor("#c9ded9")
WIDTH, HEIGHT = A4
CONTENT = WIDTH - 100


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def checked_inputs():
    paths = [*EXPECTED, UI, DEVICE, REPEAT, FLASH_REPEAT, PORTABLE, PUBLIC,
             VIDEO, COHORT, P01_RESULT, P01_ACCEPTANCE, P01_TRACE, P01_CANDIDATE,
             WORKBENCH_SHOT, DETAIL_SHOT, FEEDBACK_SHOT,
             P03_AGENT_SUMMARY, P03_AGENT_ACCEPTANCE, P03_AGENT_TRACE, P03_AGENT_APK,
             P03_CONTROL_SUMMARY, P03_CONTROL_ACCEPTANCE, P03_CONTROL_APK,
             SENSOR_REPEAT, SENSOR_VISUAL]
    for path in paths:
        if not path.is_file():
            raise FileNotFoundError(path)
    for path, expected in EXPECTED.items():
        if digest(path) != expected:
            raise ValueError(f"Artifact hash changed: {path}")
    ui, device, repeat, flash = (json.loads(path.read_text(encoding="utf-8"))
                                 for path in (UI, DEVICE, REPEAT, FLASH_REPEAT))
    portable, public, video, cohort = (json.loads(path.read_text(encoding="utf-8"))
                                       for path in (PORTABLE, PUBLIC, VIDEO, COHORT))
    apk_hash, exe_hash = EXPECTED[APK], EXPECTED[EXE]
    if not (ui["exe_sha256"] == exe_hash and ui["export_sha256"] == apk_hash
            and ui["model"] is None and not ui["page_errors"]
            and "INSTALL_FAILED_DEPRECATED_SDK_VERSION" in ui["original_install"]
            and ui["candidate_install_exit"] == ui["candidate_launch_exit"] == 0):
        raise ValueError("Current EXE workbench receipt does not support the proposal")
    for receipt in (device, repeat):
        if not (receipt["apk_sha256"] == apk_hash and receipt["api"] == 36
                and receipt["install_run"]["install"]["exit"] == 0
                and receipt["install_run"]["launch"]["exit"] == 0
                and "ReadoutActivity" in receipt["focus"] and receipt["pid"]
                and receipt["scoped_crash"] is False and receipt["device_stopped"] is True):
            raise ValueError("Current APK independent emulator result changed")
    if not (flash["apk_sha256"] == "50bda66e12092eb0a0c8ac5e47a7c94fff5c046e5bc8b78c801ede81f5fc7711"
            and flash["scoped_crash"] is False and "ReadoutActivity" in flash["focus"]):
        raise ValueError("Historic Flash feedback replay changed")
    if not (portable["exe_sha256"] == public["exe_sha256"] == exe_hash
            and portable["files_verified"] == 1261 and portable["self_test_exit"] == 0
            and public["self_test_exit"] == 0 and public["self_test_version"] == "0.6.31"
            and public["sha256"] == EXPECTED[WINDOWS_ZIP]
            and public["host_sdk_borrowed"] is False and public["host_java_borrowed"] is False
            and public["service_ready"] is True):
        raise ValueError("Windows release receipts changed")
    if not (video["exe_sha256"] == exe_hash and video["apk_sha256"] == apk_hash
            and video["ui_receipt_sha256"] == digest(UI)
            and video["functional_receipt_sha256"] == digest(DEVICE)):
        raise ValueError("Video no longer matches the current EXE and APK")
    if not (cohort["app_version"] == "0.6.15" and cohort["terminal_trials"] == 42
            and cohort["counts"]["agent_positives"] == 16
            and cohort["counts"]["primary"] == 2
            and cohort["counts"]["agent_negative_rejected"] == 6
            and cohort["counts"]["agent_false_acceptances"] == 0
            and cohort["counts"]["one-build_positive_cases"] == 6
            and cohort["held_out_passes"] == 3
            and cohort["joint_gate"] is False):
        raise ValueError("Historic model evaluation changed")
    p01_result = json.loads(P01_RESULT.read_text(encoding="utf-8"))
    p01_acceptance = json.loads(P01_ACCEPTANCE.read_text(encoding="utf-8"))
    p01_trace = json.loads(P01_TRACE.read_text(encoding="utf-8"))
    if not (p01_result["case"] == "P01" and p01_result["mode"] == "agent"
            and p01_result["build_attempts"] == 2
            and p01_result["behavior_verified"] is True
            and p01_acceptance["candidate_sha256"] == digest(P01_CANDIDATE)
            and any(row["status"] == "behavior-verified"
                    for row in p01_acceptance["rows"])
            and any("Field Route keeps stopping" in str(row.get("result", ""))
                    for row in p01_trace["tools"])):
        raise ValueError("Historic P01 feedback chain changed")
    agent = json.loads(P03_AGENT_SUMMARY.read_text(encoding="utf-8"))
    control = json.loads(P03_CONTROL_SUMMARY.read_text(encoding="utf-8"))
    agent_acceptance = json.loads(P03_AGENT_ACCEPTANCE.read_text(encoding="utf-8"))
    control_acceptance = json.loads(P03_CONTROL_ACCEPTANCE.read_text(encoding="utf-8"))
    agent_trace = json.loads(P03_AGENT_TRACE.read_text(encoding="utf-8"))
    expected_p03 = {"agent": (agent, agent_acceptance, P03_AGENT_APK, 10, 43291),
                    "one-build": (control, control_acceptance, P03_CONTROL_APK, 7, 29789)}
    for mode, (summary, acceptance, apk, calls, tokens) in expected_p03.items():
        if not (summary["mode"] == mode and summary["exe_sha256"] == exe_hash
                and summary["source_sha256"] == "1476a30063a68f27a2e3c10d3d99383aeee0afbf5177e09fbc44f36cc6f237da"
                and summary["candidate_sha256"] == digest(apk) == acceptance["candidate_sha256"]
                and summary["model_calls_with_usage"] == calls
                and summary["reported_total_tokens"] == tokens
                and summary["build_attempts"] == 1 and summary["behavior_verified"] is True
                and acceptance["rows"][0]["status"] == "behavior-verified"):
            raise ValueError("Current P03 matched model evidence changed")
    if not (agent_trace["source_sha256"] == agent["source_sha256"]
            and agent_trace["model_calls"] == 10
            and any(row["tool"] == "device_action" and row["ok"] for row in agent_trace["tools"])):
        raise ValueError("Current P03 Agent trace changed")
    sensor_repeat = json.loads(SENSOR_REPEAT.read_text(encoding="utf-8"))
    sensor_visual = json.loads(SENSOR_VISUAL.read_text(encoding="utf-8"))
    if not (sensor_repeat["api"]["stdout"].strip() == "36"
            and "x86_64" in sensor_repeat["abi"]["stdout"]
            and sensor_repeat["install"]["exit"] == sensor_repeat["launch"]["exit"] == 0
            and sensor_repeat["tap"]["exit"] == 0
            and "ReadoutActivity" in sensor_repeat["focus"]["stdout"]
            and not sensor_repeat["crash"]["stdout"]
            and sensor_visual["passed"] is True
            and sensor_visual["text"]["repaired_frame_2"]["legend_to_samplerate_gap_px"] == 52
            and sensor_visual["curve"]["changed_blue_pixels"] == 719):
        raise ValueError("Sensor Flash emulator repeat changed")
    final = json.loads(FLASH_FINAL_RECEIPT.read_text(encoding="utf-8"))
    final_trace = json.loads(FLASH_FINAL_TRACE.read_text(encoding="utf-8"))
    final_tools = [row.get("tool") for row in final_trace["tools"] if row.get("ok") is True]
    if not (final["exe_sha256"] == EXPECTED[EXE] and final["model"] == "deepseek-flash-second-round"
            and final["real_model_calls"] == 9 and final["real_model_reported_tokens"] == 41196
            and final["stub_error"] is None and final["first"]["acceptance_status"] == "incomplete"
            and final["first_verified_download_rejected"] is True
            and final["second"]["acceptance_status"] == "behavior-verified"
            and final["second"]["candidate_sha256"] == EXPECTED[FLASH_FINAL_APK]
            and final["second"]["source_sha256"] == final["first"]["candidate_sha256"]
            and final["second"]["feedback_image_sha256"] == final["first"]["screenshot_sha256"]
            and final_trace["source_sha256"] == final["first"]["candidate_sha256"]
            and final_trace["outcome"]["outcome"] == "candidate"
            and final_trace["model_calls"] == 9
            and any(row.get("model") == "deepseek-flash" for row in final_trace["model_versions"])
            and {"search_text", "read_text", "replace_text", "build_apk", "test_apk", "device_action", "finish"}.issubset(final_tools)
            and final_tools.count("device_action") >= 2):
        raise ValueError("Current EXE Flash feedback evidence changed")
    return {"ui": ui, "device": device, "repeat": repeat, "flash": flash,
            "portable": portable, "public": public, "video": video, "cohort": cohort,
            "p03_agent": agent, "p03_control": control, "flash_final": final}


def build(output):
    evidence = checked_inputs()
    pdfmetrics.registerFont(TTFont("F01Song", "C:/Windows/Fonts/simsun.ttc", subfontIndex=0))
    pdfmetrics.registerFont(TTFont("F01Hei", "C:/Windows/Fonts/simhei.ttf"))
    body = ParagraphStyle("body", fontName="F01Song", fontSize=9.6, leading=14.8,
                          textColor=INK, wordWrap="CJK", spaceAfter=7)
    title = ParagraphStyle("title", parent=body, fontName="F01Hei", fontSize=22,
                           leading=29, spaceAfter=9)
    subtitle = ParagraphStyle("subtitle", parent=body, fontName="F01Hei", fontSize=12.4,
                              leading=19, textColor=TEAL, spaceAfter=10)
    head = ParagraphStyle("head", parent=body, fontName="F01Hei", fontSize=12,
                          leading=18, textColor=TEAL, spaceBefore=8, spaceAfter=5)
    small = ParagraphStyle("small", parent=body, fontSize=8.1, leading=11.8,
                           textColor=MUTED, spaceAfter=5)
    cell = ParagraphStyle("cell", parent=body, fontSize=8.6, leading=13, spaceAfter=0)
    center = ParagraphStyle("center", parent=small, alignment=TA_CENTER, spaceAfter=6)
    story = []

    def p(value, style=body):
        return Paragraph(escape(str(value)), style)

    def section(label, value):
        story.extend([p(label, head), p(value)])

    def table(headers, rows, widths, *, font=cell):
        values = [[p(x, font) for x in row] for row in [headers, *rows]]
        item = Table(values, colWidths=widths, repeatRows=1, hAlign="LEFT")
        item.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), PALE),
            ("LINEBELOW", (0, 0), (-1, 0), 0.8, TEAL),
            ("LINEBELOW", (0, 1), (-1, -1), 0.3, LINE),
            ("BOX", (0, 0), (-1, -1), 0.5, LINE),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.extend([item, Spacer(1, 7)])

    # Page 1: the problem, user journey, and a real v0.6.31 workbench capture.
    story.extend([p("F01 数智创意 · 支撑方案候选 · 2026-12-03", small),
                  p("遗留软件复活智能体", title),
                  p("导入旧 APK，说明目标系统和需求，由智能体调用工具生成可复测的候选包", subtitle),
                  HRFlowable(width="100%", thickness=1.2, color=TEAL, spaceAfter=12)])
    section("问题与使用者", "长期使用的 Android 工具在终端换新后可能被拒绝安装，也可能在特定页面或操作中出错；原工程、维护者或依赖服务未必可用。面向依法持有并获准修改安装包的维护人员，工作台把导入、分析、按需求修改、回编签名、设备验证及反馈续修放在同一任务中。")
    table(["01 导入", "02 对话", "03 验证", "04 导出"], [[
        "选择 APK 与目标 Android 版本，记录原包哈希和初始问题。",
        "描述兼容故障或功能需求；模型按需读取代码、资源和运行证据。",
        "在模拟器或 USB 设备安装、点击、截图、查看日志；失败继续反馈。",
        "下载签名 APK，并核对候选、下载及设备回读的哈希。",
    ]], [CONTENT / 4] * 4)
    story.extend([p("当前 v0.6.31 工作台画面", head),
                  Image(str(WORKBENCH_SHOT), width=CONTENT, height=CONTENT * .625),
                  p("图：实际 EXE 服务的页面在无头 Edge 中完成原包失败、修复候选安装验证与下载；不是原生 WebView 人工录屏。", small)])
    section("主演示场景", "以 Sensor Readout 2.4 为真实旧应用样本：Android 16 默认安装拒绝 targetSdk 17；工作台离线兼容处理后导出的 APK 可在 API 36 x86_64 模拟器安装、启动并打开加速度详情页。第三方原包和修复包只供本机复核，不进入公开程序包。")
    story.append(PageBreak())

    # Page 2: generic architecture and honest applicability boundaries.
    story.extend([p("技术路线", title), p("需求驱动的工具调用与外部验收", subtitle)])
    table(["环节", "执行与产物"], [
        ["输入固定", "APK、目标 API/ABI、原包状态、期望操作及哈希进入同一任务。"],
        ["自主定位", "模型按需列文件、搜索资源和 smali 方法，并可读取设备截图、日志和崩溃栈；不限定汉化或某个特定需求。"],
        ["受控修改", "在任务工作区按文件哈希执行精确编辑；Apktool 回编、对齐和重新签名。工具错误返回对话。"],
        ["实际试验", "候选在选定环境安装、启动、点击及截图；原包失败、构建成功、启动和目标行为分别记录。"],
        ["反馈续修", "用户能描述新问题并附截图，版本链保留原包、候选、差异和失败证据；模型据此继续选择工具。"],
        ["独立复核", "固定操作断言和候选、下载、设备安装字节哈希由模型外部流程核对，避免把模型自述当成成功。"],
    ], [91, CONTENT - 91])
    section("工程创新", "把开放需求的智能体决策、受限 APK 编辑、可回退版本链和设备行为证据接成闭环。软件可以先用本地规则解决已知兼容门槛；接入兼容模型接口后，模型可对未预设的功能或运行问题自行分析并选择工具。反馈不要求一次生成即成功。")
    section("适用边界", "签名变化可能影响原应用数据与升级；缺失目标 ABI 的原生库、停服后台、受保护逻辑及未知业务数据无法保证自动修复。用户需拥有修改权限，并在生产设备上审核备份、功能差异和回滚方案。模拟器的传感器画面不等于真机读数正确。")
    table(["可复核的能力", "现有证据", "尚待验证"], [
        ["离线兼容与桌面交付", "v0.6.31 EXE 的工作台流程及 API 36 模拟器安装、详情页。", "新 Windows 主机首次下载后的完整修复。"],
        ["模型工具与反馈续修", "同版 EXE 服务完成真实 Flash 截图反馈、改动、构建及独立四步验收；P03 当前 Python 对照另列。", "原生窗口人工操作、同条件多轮优势及 ARM64 真机续修。"],
    ], [CONTENT * .26, CONTENT * .39, CONTENT * .35])
    story.append(PageBreak())

    # Page 3: measured same-version case and screenshots from separate cold boots.
    story.extend([p("当前程序实测", title), p("同一 v0.6.31 EXE、导出 APK 与独立设备复核", subtitle)])
    table(["检查点", "观察结果"], [
        ["原包与目标", "Sensor Readout 2.4；目标 Android 16 / API 36。原包默认安装返回 INSTALL_FAILED_DEPRECATED_SDK_VERSION。"],
        ["工作台操作", "从 EXE 提供的页面导入、运行原包、离线修复并验证、下载候选；页面错误列表为空，本轮未调用模型。"],
        ["独立安装", "界面下载 APK 与冷启动模拟器复测同哈希；安装和启动退出码均为 0，详情页在前台，进程存活，限定日志未见崩溃。"],
        ["时间与录像", "实际页面操作原片 61.64 秒；另有只删等待片段的同版精剪视频，已单独打成可选材料 ZIP 并附在 GitHub 预发布。"],
    ], [CONTENT * .24, CONTENT * .76])
    shots = Table([[Image(str(DETAIL_SHOT), width=190, height=338),
                    Image(str(FEEDBACK_SHOT), width=190, height=338)]],
                  colWidths=[CONTENT / 2] * 2, hAlign="CENTER")
    shots.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"),
                               ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    story.extend([shots, p("左：当前版离线修复包的加速度详情页。右：历史 Flash 截图反馈修复包将采样率移至独立底栏；它不属于本版离线修复成果。两图均来自 API 36 x86_64 模拟器。", center)])
    section("结果边界", "当前版的同版工作台演示证明了离线兼容流程及导出包的模拟器行为；历史 Flash 视觉续修证明模型在先前任务里曾处理截图反馈。二者是不同来源的 APK，不合并为 v0.6.31 一次端到端模型成功。ARM64 真机和真实传感器仍待复测。")
    story.append(PageBreak())

    # Page 4: historic agent evidence, release, and official submission status.
    story.extend([p("模型证据与交付", title), p("按批次陈述结果，按文件哈希复核本版", subtitle)])
    section("发布版 EXE 的真实 Flash 截图反馈续修", "自有计时器第一轮故意只改按钮，安装、启动通过而计次提示仍为英文；独立验收判为 incomplete。第二轮把实际设备截图和反馈交给 DeepSeek Flash，模型自行搜索、读取、替换提示、构建、安装并点击两次，最后结束任务。9 次模型响应、41,196 tokens；新候选经独立四步验收为 behavior-verified，来源哈希、截图哈希及下载哈希均匹配。通过的是 EXE 服务接口与 Android 16 x86_64 模拟器，尚未录制原生窗口人工对话。")
    section("当前源码真实模型对照（P03）", "按运行前冻结方案，以团队自制离线计时器和 API 36 模拟器检验未内置功能需求：点击开始计时后分别显示第 1、2 次状态。当前 v0.6.31 Python 实现调用 DeepSeek Flash；不是 EXE 原生窗口模型对话。")
    table(["组别", "模型用量", "独立设备结果"], [
        ["Agent", "10 次，43,291 tokens；1 次构建", "安装、启动和四步行为通过。"],
        ["同模型一次构建", "7 次，29,789 tokens；1 次构建", "安装、启动和四步行为通过。"],
    ], [CONTENT * .25, CONTENT * .37, CONTENT * .38])
    section("历史真实应用与对照边界", "Sensor Readout 的 Flash 探索轮曾基于失败候选、截图和崩溃草稿编辑、构建并发布 APK；重新冷启动模拟器复测无崩溃，图例与采样率相距 52 像素、两帧图表变化 719 个蓝色像素。它与当前计时器的完整反馈试验是不同样本。历史 P1B 主案例 2/3、同模型一次构建 6/6，未达联合门槛；ARM64 真机读数待验。")
    table(["当前交付", "证据与状态"], [
        ["Windows 程序", "v0.6.31 EXE 自检通过；本机完整 env 核对 1261 个文件、Java、ADB、Apktool。公开试用 ZIP 随附 EXE、WebView2 和空 old_apk 等启动文件，Android 组件首次按需下载。"],
        ["隔离迁移", "公开 ZIP 在开发机独立目录解压，剔除开发 SDK/Java 路径后 EXE 自检与本地工作台服务启动通过；尚不是全新 Windows 主机验收。"],
        ["程序来源", "GitHub 预发布 f01-2026-12-03-v0.6.31-rc1；公开 ZIP 与本机资产的大小、SHA-256 相同。"],
    ], [CONTENT * .25, CONTENT * .75])
    story.extend([p("EXE SHA-256  " + EXPECTED[EXE], small),
                  p("公开 ZIP SHA-256  " + EXPECTED[WINDOWS_ZIP], small),
                  p("工作台导出 APK SHA-256  " + EXPECTED[APK], small)])
    section("F01 提交与下一步", "官网公开 F01 提交页将“申报书及支撑材料”列为必填压缩包，提示包内仅含 Word、PDF、JPG；“其他材料”可放视频或 PPT。本 PDF 是支撑方案候选，不代替限制下载的官方申报书 DOCX。仍需取得模板、填写并复核、打包合规材料，在队伍后台上传后保留服务端回执。计划补 Android 16 ARM64 真机、非开发者试用及最终同版冻结。")
    section("队伍与试点", "重邮GGBond；成员刘飞扬；重庆邮电大学。先在授权的非生产离线应用试点，用关键操作通过率、适配工时、复测次数、环境准备及模型成本评价收益；目前没有真实单位试点或已核算的节省金额。")

    def decorate(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(TEAL)
        canvas.rect(0, HEIGHT - 8, WIDTH, 8, stroke=0, fill=1)
        canvas.setFont("F01Hei", 8.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(50, HEIGHT - 30, "中国电科网信杯 / F01 数智创意")
        canvas.drawRightString(WIDTH - 50, HEIGHT - 30, "重邮GGBond · v0.6.31")
        canvas.setStrokeColor(LINE)
        canvas.line(50, 42, WIDTH - 50, 42)
        canvas.setFont("F01Song", 8)
        canvas.drawString(50, 27, "2026-12-03 · 支撑方案候选；正式申报书另按官网模板填写")
        canvas.drawRightString(WIDTH - 50, 27, str(doc.page))
        canvas.restoreState()

    output.parent.mkdir(parents=True, exist_ok=True)
    document = SimpleDocTemplate(str(output), pagesize=A4, leftMargin=50,
                                 rightMargin=50, topMargin=52, bottomMargin=53,
                                 title="遗留软件复活智能体 F01 方案候选 v0.6.31")
    document.build(story, onFirstPage=decorate, onLaterPages=decorate)
    sources = {path.relative_to(ROOT).as_posix(): digest(path)
               for path in (EXE, WINDOWS_ZIP, APK, UI, DEVICE, REPEAT, FLASH_REPEAT,
                            PORTABLE, PUBLIC, VIDEO, COHORT, P01_RESULT, P01_ACCEPTANCE,
                            P01_TRACE, P01_CANDIDATE, WORKBENCH_SHOT,
                            DETAIL_SHOT, FEEDBACK_SHOT,
                            P03_AGENT_SUMMARY, P03_AGENT_ACCEPTANCE, P03_AGENT_TRACE,
                            P03_AGENT_APK, P03_CONTROL_SUMMARY, P03_CONTROL_ACCEPTANCE,
                            P03_CONTROL_APK, SENSOR_REPEAT, SENSOR_VISUAL,
                            FLASH_FINAL_RECEIPT, FLASH_FINAL_APK, FLASH_FINAL_TRACE)}
    receipt = {"role": "F01 support proposal candidate; official DOCX still required",
               "pdf": str(output), "pdf_sha256": digest(output), "version": "0.6.31",
               "sources": sources, "model_called_in_current_python_implementation": True,
               "model_called_via_current_exe_service": True,
               "model_called_via_current_exe_gui": False,
               "android16_arm64_phone_verified": False, "submitted": False}
    output.with_suffix(".json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    print(json.dumps({"pdf": str(output), "sha256": receipt["pdf_sha256"],
                      "sources": len(sources)}, ensure_ascii=False))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT)
    build(parser.parse_args().output)
