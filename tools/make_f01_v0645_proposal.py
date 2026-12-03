"""Generate the v0.6.45 F01 support PDF from checked local evidence."""
from __future__ import annotations

from argparse import ArgumentParser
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

OUT = ROOT / "交付/2026-12-03-当前版候选/遗留软件复活智能体-F01方案候选-v0.6.45.pdf"
FILES = {
    "exe": ROOT / "dist/Lazarus-Agent.exe",
    "zip": ROOT / "交付/Lazarus-Agent-windows-x64-online-v0.6.45.zip",
    "unit": ROOT / "build/unit-0645.log",
    "desktop": ROOT / "build/desktop-startup-0645.json",
    "public": ROOT / "build/public-0645-smoke.json",
    "stub": ROOT / "build/f01-exe-runtime-draft-0645/receipt.json",
    "source": ROOT / "fixtures/field-route-crash/field-route-crash.apk",
    "draft": ROOT / "build/f01-exe-runtime-draft-0645/draft.apk",
    "candidate": ROOT / "build/f01-exe-runtime-draft-0645/candidate.apk",
    "model_trace": ROOT / "docs/validation/f01-runtime-crash/model-trace.json",
    "independent": ROOT / "docs/validation/f01-runtime-crash/independent.json",
}
EXPECTED = {
    "exe": "1a5b451c5086891cb25f4c33f403afe111a0e48a62d818d6a4933b8f71abf758",
    "zip": "f59004d606013263866490d88c29b4da3b94bcdadfa66d6f5b2acbc55dc4c928",
    "unit": "af9697f04a28877384f62abe105b8022d02d55eb18df6f12211603a03cc7a4d6",
    "desktop": "3939fd40d226308b11c2e05bc8e992fad1f63b6c7e94b0c734834522d09807f2",
    "public": "ea0dbf2541a40976b34d49e7d7aa2e6320c862491093f2413591fda752b394e8",
    "stub": "864d70f01f8bbd922b24d6914c5780f6c454e040c1d990b8095da8d9b48f10d1",
    "source": "ac4b1d55ccc5aa27b07b88f4b7b028fcf1027e802760b1d45317f927c8a27d35",
    "draft": "ac58a69aa52c57af6e5ebbe8281959273284f7972a2fca05b98e5a1094af2957",
    "candidate": "3c054b27088bbf845f9aa06939a28083ca6c5e2d0625d7c55ed2bc611125fc5e",
    "model_trace": "9488a1b354fef35166f6104d9ebb8d61da2bed2a5abdbcaa1efe5a0771adb0c9",
    "independent": "e2f45864b4b3c761b661e760adace1837f46e093d5a65598c925a62b12c505e2",
}

INK = colors.HexColor("#17353a")
TEAL = colors.HexColor("#08716d")
MUTED = colors.HexColor("#536e72")
PALE = colors.HexColor("#e7f4f1")
LINE = colors.HexColor("#c9dfdb")
GOLD = colors.HexColor("#e1a35d")
WIDTH, _ = A4
CONTENT = WIDTH - 96


def sha(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def checked_evidence() -> dict:
    if APP_VERSION != "0.6.45":
        raise ValueError("Proposal version differs from the packaged application")
    for name, path in FILES.items():
        if not path.is_file() or sha(path) != EXPECTED[name]:
            raise ValueError("Frozen evidence missing or changed: " + name)
    unit = FILES["unit"].read_text(encoding="utf-16" if FILES["unit"].read_bytes()[:2] == b"\xff\xfe" else "utf-8")
    if "Ran 277 tests" not in unit or "OK" not in unit:
        raise ValueError("Unit result is incomplete")
    desktop = json.loads(FILES["desktop"].read_text(encoding="utf-8"))
    public = json.loads(FILES["public"].read_text(encoding="utf-8"))
    stub = json.loads(FILES["stub"].read_text(encoding="utf-8"))
    trace = json.loads(FILES["model_trace"].read_text(encoding="utf-8"))
    replay = json.loads(FILES["independent"].read_text(encoding="utf-8"))
    job = stub["job_id"]
    state_path = ROOT / "build/f01-exe-runtime-draft-0645/storage/data/jobs" / job / "state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    cases = list(state["feature_candidates"].values())
    if (desktop["exe_sha256"] != EXPECTED["exe"] or not desktop["backend_ready"]
            or not desktop["webview_process_observed"] or desktop["forced_stop"]
            or not desktop["task_owned_processes_and_listening_port_cleared"]
            or public["sha256"] != EXPECTED["zip"] or public["exe_sha256"] != EXPECTED["exe"]
            or public["host_sdk_borrowed"] or public["host_java_borrowed"]
            or stub["exe_sha256"] != EXPECTED["exe"] or stub["source_sha256"] != EXPECTED["source"]
            or stub["real_model_calls"] != 0 or stub["stub_error"] is not None
            or stub["draft"]["sha256"] != EXPECTED["draft"]
            or stub["candidate"]["sha256"] != EXPECTED["candidate"]
            or stub["candidate"]["resumed_changes"] != 1
            or stub["stub_tools"] != ["read_text", "replace_text", "build_apk", "finish", "finish"]
            or len(cases) != 2):
        raise ValueError("Current desktop evidence does not support the proposal")
    for case in cases:
        report = case["acceptance"]
        if (report["status"] != "behavior-verified" or report["targets"] != [36]
                or len(report["rows"]) != 1 or report["rows"][0]["baseline"]["function"] != "failed"
                or report["rows"][0]["candidate"]["function"] != "passed"
                or len(report["rows"][0]["candidate"]["steps"]) != 12
                or any(step["status"] != "passed" for step in report["rows"][0]["candidate"]["steps"])):
            raise ValueError("A draft/candidate did not pass the frozen 12-step behavior case")
    if (trace["model"] != "deepseek-flash" or trace["source_sha256"] != EXPECTED["source"]
            or trace["outcome"]["outcome"] != "needs_input"
            or not any(t.get("tool") == "replace_text" and t.get("ok") for t in trace["tools"])
            or not any(t.get("tool") == "build_apk" and t.get("ok") for t in trace["tools"])
            or replay["tested_sha256"] != "807e53e20a44735a2bf3c75e99fdd78297fc329dab9d879ab22c41751c91696d"
            or replay["row"]["function"] != "passed" or len(replay["row"]["steps"]) != 12
            or any(step["status"] != "passed" for step in replay["row"]["steps"])):
        raise ValueError("Historic model trial does not support the stated scope")
    return {"job_id": job, "trace_model_calls": trace["model_calls"]}


def build(output: Path) -> dict:
    facts = checked_evidence()
    rl_config.invariant = 1
    pdfmetrics.registerFont(TTFont("F01Song", "C:/Windows/Fonts/simsun.ttc", subfontIndex=0))
    pdfmetrics.registerFont(TTFont("F01Hei", "C:/Windows/Fonts/simhei.ttf"))
    body = ParagraphStyle("body", fontName="F01Song", fontSize=11, leading=18,
                          textColor=INK, wordWrap="CJK", spaceAfter=9)
    title = ParagraphStyle("title", parent=body, fontName="F01Hei", fontSize=24,
                           leading=32, spaceAfter=11)
    subtitle = ParagraphStyle("subtitle", parent=body, fontName="F01Hei", fontSize=13,
                              leading=20, textColor=TEAL, spaceAfter=12)
    head = ParagraphStyle("head", parent=body, fontName="F01Hei", fontSize=13,
                          leading=20, textColor=TEAL, spaceBefore=9, spaceAfter=5)
    small = ParagraphStyle("small", parent=body, fontSize=9.2, leading=14.5,
                           spaceAfter=5, wordWrap="CJK")
    story = []

    def p(value, style=body):
        return Paragraph(value, style)

    def section(name, value):
        story.extend((p(name, head), p(value)))

    def table(headers, rows, widths):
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
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.extend((item, Spacer(1, 8)))

    story.extend((p("遗留软件复活智能体", title),
                  p("F01 数智创意 · 作品说明支撑材料候选 · v0.6.45", subtitle)))
    section("作品定位", "面向持有合法旧版 Android APK、但原工程或维护人暂不可用的团队。终端换新后，旧应用可能被系统拒装，也可能只在打开某个页面或执行特定操作时崩溃。工作台接收 APK、目标 Android 版本和自然语言需求，调用受限工具修改代码与资源、回编签名，并用独立设备操作检查候选行为。")
    table(["输入", "智能体工作", "交付"], [[
        "经授权的 APK、目标版本、要保留或增加的操作",
        "分析清单与 smali/资源 → 精确编辑 → 构建 → 设备试验 → 根据反馈续修",
        "签名 APK、原包与候选哈希、修改差异、逐系统验收报告",
    ]], [CONTENT * .28, CONTENT * .40, CONTENT * .32])
    section("典型场景", "现场检测或维护工具长期服役，配套手机已升级至 Android 16；原 APK 安装失败，或安装后某个功能才异常。维护人员在对话框描述复现路径与期望结果，必要时附截图和运行记录。Agent 先尝试修复，再把可下载的草稿或候选交给使用者复测；使用者反馈后在同一任务继续修改。")
    section("评价方式", "目标不是只让图标出现在新手机上。每个样本先固定原包问题、关键操作、目标 API 与 ABI；再核对修复包安装、启动、操作结果、下载字节和设备安装字节。功能证据不足时保留草稿标签，不把模型的说明当作验收。")
    story.append(PageBreak())

    story.extend((p("从需求到 APK 的工作流", title),
                  p("通用工具调用 · 版本来源约束 · 独立验收", subtitle)))
    table(["阶段", "已实现的动作", "留下的证据"], [
        ["1 导入", "读取包名、SDK、ABI、签名与资源；记录原件 SHA-256。", "原包与目标系统绑定。"],
        ["2 分析", "模型按问题选择代码、资源、崩溃栈、截图或设备日志工具。", "工具调用与返回结果。"],
        ["3 编辑", "仅在当前任务工作区按前置文件哈希进行精确修改。", "修改前后哈希和差异。"],
        ["4 构建", "Apktool 回编、对齐、签名；失败可继续修正。", "签名 APK 和构建回执。"],
        ["5 验收", "在选定环境独立安装、启动并执行固定操作序列。", "逐步结果与安装字节核对。"],
        ["6 续修", "按草稿记录找回正确基础 APK，再恢复上轮编辑。", "候选链、草稿与反馈记录。"],
    ], [CONTENT * .15, CONTENT * .47, CONTENT * .38])
    section("本版关键修正", "已签名但模型仍要求补证的草稿可以下载。v0.6.45 修正了续修时把草稿 APK 与原 APK 编辑轨迹混用的问题：工作台按记录的来源哈希找回原件或上一候选，再恢复修改；基础文件缺失则拒绝盲目回放。")
    section("自研与依赖", "自研部分是自然语言到工具调用的编排、受限编辑、草稿恢复、版本链与独立验收。Apktool、Android SDK、WebView2 和可选模型服务是外部组件。当前只在授权范围内处理 APK，不提供绕过服务端停服、受保护逻辑或缺失机器码的保证。")
    story.append(PageBreak())

    story.extend((p("Android 16 可复核结果", title),
                  p("自有故障样本 · 原包失败与候选行为对照", subtitle)))
    section("样本与固定动作", "自制“离线路线单”APK 在 Android 16 / API 36 x86_64 能安装启动，但点击南线时发生数组越界。验收固定 12 步，覆盖南北路线文字、按钮切换与冷启动。原包在相同操作下失败。")
    table(["证据层", "过程", "观察结果"], [
        ["真实 Flash 试验（上一版源码）", "模型读取 smali、修正越界并构建；谨慎返回需要补充验证。随后离线回放该编辑。", "独立重装后 12/12 步通过；这是模型定位证据，不是本版 EXE 的真实模型试验。"],
        ["v0.6.45 正式 EXE 第一轮", "本地脚本化模型接口调用读取、替换、构建，并返回需要更多验证。", "签名草稿可下载；独立验收 12/12 步通过，界面仍标为草稿。"],
        ["v0.6.45 正式 EXE 第二轮", "模拟用户反馈继续修复；找回原包、回放 1 项修改并重新构建。", "最终候选可下载；再次独立验收 12/12 步通过。"],
    ], [CONTENT * .22, CONTENT * .41, CONTENT * .37])
    section("结果边界", "本版两轮使用的是本地固定协议桩，真实模型调用为 0；它证明正式 EXE 的工具、草稿、续修、下载和设备验收链路贯通，不证明模型在任意 APK 上都能自主修复。真实 Flash 证据与本版程序实测分开记录。")
    section("交付可核对项", "本版 EXE 自检确认 16 项智能体工具、WebView2 与 H.264；277 项单元测试通过。在线 Windows ZIP 共 702 个清单文件，隔离解压后服务可启动，未借用宿主 SDK/Java。")
    story.append(PageBreak())

    story.extend((p("交付、部署与下一步", title),
                  p("评委可直接复核的路径与尚待实测的范围", subtitle)))
    table(["评审操作", "预期可见证据"], [
        ["1 核对公开程序", "从 v0.6.45 预发布页取得完整 Windows ZIP；核对大小、SHA-256 与包内 EXE。"],
        ["2 导入自有样本", "在授权测试设备选择 Android 16，观察原包南线操作失败。"],
        ["3 核对两轮候选", "查看草稿及最终候选的来源、编辑记录、下载哈希和 12 步验收。"],
        ["4 独立安装", "在匹配 ABI 的 Android 16 设备上安装候选，按复核说明重走路线动作。"],
    ], [CONTENT * .32, CONTENT * .68])
    section("环境迁移", "公开在线包提供独立桌面窗口与固定版 WebView2，无需宿主 Python。Android SDK、Java、Apktool 和镜像首次按需下载，模拟器需要虚拟化与加速支持。本机完整实验环境已验证；另一台空环境 Windows 从零下载和运行尚待验收。")
    section("后续验证", "补做 Android 16 ARM64 真机、非开发者独立试用和不同类别授权 APK 的同条件对照，记录成功率、人工介入、模型用量和误验率。正式提交仍需队伍后台的官方 F01 DOCX 申报书与平台收件回执。")
    section("团队与材料性质", "重庆邮电大学单人成员队伍“重邮GGBond”。本 PDF 是作品说明支撑材料候选，不代替官方申报书，也不表示赛事平台已经收件。")
    story.extend((Spacer(1, 4), p("程序源码提交  caec320288ebe994a8e42a261dd3510de9695f36", small),
                  p("EXE SHA-256  " + EXPECTED["exe"], small),
                  p("公开 ZIP SHA-256  " + EXPECTED["zip"], small),
                  p("原包 / 草稿 / 候选 SHA-256 前缀  " + " / ".join(EXPECTED[n][:16] for n in ("source", "draft", "candidate")), small)))

    def footer(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(LINE)
        canvas.line(48, 43, WIDTH - 48, 43)
        canvas.setFillColor(TEAL)
        canvas.rect(48, 807, 42, 3, fill=1, stroke=0)
        canvas.setFont("F01Song", 8.2)
        canvas.setFillColor(MUTED)
        canvas.drawString(48, 30, "重邮GGBond · F01 支撑材料候选")
        canvas.drawRightString(WIDTH - 48, 30, f"{document.page} / 4")
        canvas.restoreState()

    output.parent.mkdir(parents=True, exist_ok=True)
    document = SimpleDocTemplate(str(output), pagesize=A4, leftMargin=48, rightMargin=48,
                                 topMargin=49, bottomMargin=58,
                                 title="遗留软件复活智能体 F01 方案候选 v0.6.45", author="重邮GGBond")
    document.build(story, onFirstPage=footer, onLaterPages=footer)
    result = {"schema": 1, "role": "F01-support-candidate-not-official-application",
              "version": APP_VERSION, "implementation_commit": "caec320288ebe994a8e42a261dd3510de9695f36",
              "pdf": str(output), "pdf_sha256": sha(output), "evidence_sha256": EXPECTED,
              "fixture_job_id": facts["job_id"], "historic_flash_model_calls": facts["trace_model_calls"]}
    output.with_suffix(".json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                           encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT)
    print(json.dumps(build(parser.parse_args().output), ensure_ascii=False))
