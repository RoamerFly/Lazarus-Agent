"""Build the v0.6.40 F01 support PDF after the real Flash feedback trial.

The PDF is supporting material, not the restricted official application form.
"""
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
from reportlab.platypus import HRFlowable, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app_version import APP_VERSION

OUT = ROOT / "交付/2026-12-03-当前版候选/遗留软件复活智能体-F01方案候选-v0.6.40-r2.pdf"
FILES = {
    "exe": ROOT / "dist/Lazarus-Agent.exe",
    "zip": ROOT / "交付/2026-12-03-当前版候选/Lazarus-Agent-windows-x64-online-v0.6.40.zip",
    "sensor": ROOT / "build/f01-v0640-sensor-offline-exe/receipt.json",
    "sensor_apk": ROOT / "build/f01-v0640-sensor-offline-exe/exported.apk",
    "functional": ROOT / "build/f01-v0640-sensor-functional/receipt.json",
    "stub": ROOT / "build/f01-v0640-agent-stub/receipt.json",
    "stub_apk": ROOT / "build/f01-v0640-agent-stub/candidate.apk",
    "flash": ROOT / "build/f01-v0640-feedback-flash-once/receipt.json",
    "flash_apk": ROOT / "build/f01-v0640-feedback-flash-once/repaired-candidate.apk",
    "flash_trace": ROOT / "build/f01-v0640-feedback-flash-once/storage/data/jobs/412abc39569b4a9699d60b234bcdbe6e/feature-candidates/fc987e7ac5c742bcb2ce646ceb230a4c/agent-trace.json",
    "independent": ROOT / "build/f01-v0640-feedback-independent-r2/receipt.json",
    "portable": ROOT / "build/portable-env-0640-final.json",
    "public": ROOT / "build/v0640-public-verify.json",
}
EXPECTED = {
    "exe": "2d53b0f782082acb936047ced1e0ecccd9712f401a93c5989b8a70f452cee69a",
    "zip": "e426f29b0beb3c7a5357749fb46d9c1d15b0adaa9896135c3ba8b584e3564c2f",
    "sensor": "26461cf3dd47ea5b3e3eaf8e816ff69082b20eb16df484fe6f570f85c864b729",
    "sensor_apk": "ed4066829c8a14bd212b2d36142f1d9141fbb5748a09c8138ce6c28e69a277ba",
    "functional": "04c22a64345f4cb119029526ecc3ac80692e3c75ea24b558d1561d987240db86",
    "stub": "b894873e602dd44ab30f31cba059469cc96d2088090e32241bb34b095de05e74",
    "stub_apk": "445caecb2f9c17a4b2f5176e0137ab0fcb74310a53224aa6e64377f2e0daa226",
    "flash": "c583555777a3931487e570b570576daf03aae1ad787ef02d9647b8b997cc7df9",
    "flash_apk": "4ab6b82728db65eac10b4d84870bac10e3c549aaafe58d7344c3a8e2ef1e936c",
    "flash_trace": "c0cf440e7c5a23f6b882e85b73ca920ae84d13f28a413a3bfac4c8d026c66bb5",
    "independent": "e5a30fb7e96efe02d9e01a42f56f6eec7c5e9ab6bf2a65d1ad2de8becd0c2e23",
    "portable": "9195656a91f553dc386dadb0706a13cdd3ab98afca31a1f38b28f7527ba3db0f",
    "public": "3d8d2c6b4ff8ff89e25fb75cf83dd1376b6acf9dfe502746fbc99cd94c94fea8",
}
INK = colors.HexColor("#183539")
TEAL = colors.HexColor("#086c68")
MUTED = colors.HexColor("#52696d")
PALE = colors.HexColor("#e8f4f1")
LINE = colors.HexColor("#c9ded9")
WIDTH, _ = A4
CONTENT = WIDTH - 96


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def checked_evidence() -> None:
    if APP_VERSION != "0.6.40":
        raise ValueError("Proposal version does not match the frozen EXE")
    for name, path in FILES.items():
        if not path.is_file() or sha(path) != EXPECTED[name]:
            raise ValueError(f"Evidence changed or missing: {name}")
    sensor = json.loads(FILES["sensor"].read_text(encoding="utf-8"))
    functional = json.loads(FILES["functional"].read_text(encoding="utf-8"))
    stub = json.loads(FILES["stub"].read_text(encoding="utf-8"))
    flash = json.loads(FILES["flash"].read_text(encoding="utf-8"))
    trace = json.loads(FILES["flash_trace"].read_text(encoding="utf-8"))
    independent = json.loads(FILES["independent"].read_text(encoding="utf-8"))
    portable = json.loads(FILES["portable"].read_text(encoding="utf-8"))
    public = json.loads(FILES["public"].read_text(encoding="utf-8"))
    rows = stub["acceptance"]["rows"]
    if not (
        sensor["exe_sha256"] == stub["exe_sha256"] == EXPECTED["exe"]
        and sensor["api"] == functional["api"] == 36
        and sensor["model"] is None and sensor["real_model_calls"] == 0
        and sensor["original_install"]["exit"] != 0
        and "INSTALL_FAILED_DEPRECATED_SDK_VERSION" in sensor["original_install"]["output"]
        and sensor["repaired_install"]["exit"] == sensor["repaired_launch"]["exit"] == 0
        and sensor["export_sha256"] == functional["apk_sha256"] == EXPECTED["sensor_apk"]
        and functional["install_run"]["install"]["exit"] == 0
        and functional["install_run"]["launch"]["exit"] == 0
        and "ReadoutActivity" in functional["focus"]
        and functional["pid"] and functional["scoped_crash"] is False
        and functional["device_stopped"] is True
        and stub["model"] == "local-scripted-stub" and stub["real_model_calls"] == 0
        and stub["stub_error"] is None and stub["candidate_sha256"] == EXPECTED["stub_apk"]
        and [item["tool"] for item in stub["stub_tools"]]
        == ["read_text", "replace_text", "build_apk", "test_apk", "finish"]
        and stub["acceptance"]["status"] == "behavior-verified"
        and len(rows) == 1 and rows[0]["api"] == 36
        and rows[0]["baseline"]["function"] == "failed"
        and rows[0]["candidate"]["function"] == "passed"
        and flash["exe_sha256"] == EXPECTED["exe"]
        and flash["freeze_commit"] == "ce5d31028472c5343958a30fa38459e4d54c3565"
        and flash["first_verified_download_rejected"] is True
        and flash["first"]["acceptance_status"] == "incomplete"
        and flash["first"]["candidate_function"] == "failed"
        and flash["second_source_sha256"] == flash["first"]["candidate_sha256"]
        and flash["feedback_image_sha256"] == flash["first"]["screenshot_sha256"]
        and flash["second_acceptance_status"] == "behavior-verified"
        and all(flash["second"][f"candidate_{name}"] == "passed"
                for name in ("install", "launch", "function"))
        and flash["second_candidate_sha256"] == EXPECTED["flash_apk"]
        and flash["real_model_calls"] == trace["model_calls"] == 9
        and flash["real_model_reported_tokens"] == trace["model_usage"]["total_tokens"] == 42462
        and trace["completion_mode"] == "model" and trace["build_count"] == 1
        and len(trace["tools"]) == 12 and all(item["ok"] for item in trace["tools"])
        and [item["path"] for item in trace["changes"]] == ["res/values/strings.xml"]
        and independent["exe_sha256"] == EXPECTED["exe"]
        and independent["candidate_sha256"] == EXPECTED["flash_apk"]
        and independent["report"]["status"] == "behavior-verified"
        and independent["report"]["rows"][0]["comparison"] == "baseline-check-failed"
        and independent["report"]["rows"][0]["candidate"]["device"]["installed_sha256"] == EXPECTED["flash_apk"]
        and all(item["status"] == "passed" for item in independent["report"]["rows"][0]["candidate"]["steps"])
        and independent["device_stopped"] is True
        and portable["exe_sha256"] == public["exe_sha256"] == EXPECTED["exe"]
        and portable["files_verified"] == 1261 and portable["self_test_exit"] == 0
        and all(portable["tool_exits"][name] == 0 for name in ("java", "adb", "apktool"))
        and public["sha256"] == EXPECTED["zip"] and public["self_test_exit"] == 0
        and public["service_ready"] is True and public["host_sdk_borrowed"] is False
        and public["host_java_borrowed"] is False
    ):
        raise ValueError("Receipts do not prove the proposal claims")


def build(output: Path) -> None:
    checked_evidence()
    rl_config.invariant = 1
    pdfmetrics.registerFont(TTFont("F01Song", "C:/Windows/Fonts/simsun.ttc", subfontIndex=0))
    pdfmetrics.registerFont(TTFont("F01Hei", "C:/Windows/Fonts/simhei.ttf"))
    body = ParagraphStyle("body", fontName="F01Song", fontSize=10, leading=16,
                          textColor=INK, wordWrap="CJK", spaceAfter=8)
    title = ParagraphStyle("title", parent=body, fontName="F01Hei", fontSize=23,
                           leading=31, spaceAfter=10)
    subtitle = ParagraphStyle("subtitle", parent=body, fontName="F01Hei", fontSize=12,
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
                  p("导入旧 APK、描述需求、调用工具改造，并在目标 Android 上验证", subtitle),
                  HRFlowable(width="100%", thickness=1.2, color=TEAL, spaceAfter=15)))
    section("用户问题", "旧应用可能在新 Android 上无法安装，或安装后某项功能出现错误。使用者通常没有原维护者的构建环境，也不一定能准确定位资源、代码和签名问题。项目面向依法持有并获准修改 APK 的设备维护、实验教学与现场作业团队。")
    section("作品方案", "使用者导入 APK，选择目标 Android 版本，在对话中提出兼容或功能需求；智能体检索并阅读包内文件，按需编辑资源或代码，回编、签名、试装。用户可在模拟器或 USB 真机验证候选，反馈截图和复现步骤后继续修复。每轮保留来源哈希、修改轨迹与候选。")
    table(["输入", "可复核输出"], [
        ["旧 APK + Android 版本", "包信息、原包安装及运行证据、失败原因"],
        ["文字需求 + 可选截图", "工具选择、文件差异、重新签名的候选 APK"],
        ["预设操作 + 设备反馈", "安装、启动、功能对照与导出哈希"],
    ], [CONTENT * .37, CONTENT * .63])
    section("价值边界", "项目把一次性的人工修补转为可继续对话、可验证、可追溯的尝试。当前为单人原型；尚无单位试点、人工成本对照或经济收益测量。")
    story.append(PageBreak())

    story.extend((p("技术路线", title), p("开放需求 · 受限工具 · 设备验收", subtitle)))
    table(["环节", "当前实现"], [
        ["固定输入", "记录 APK 哈希、目标 API、设备 ABI 和用户需求。"],
        ["分析与修改", "模型可搜索、读取、编辑资源或 smali；工具校验路径与文件哈希。"],
        ["构建与签名", "回编、对齐和签名；无有效改动不耗构建额度，相同已签名候选可复用。"],
        ["设备运行", "ADB 安装、启动、点击、截图及日志反馈；可选择模拟器或 USB 设备。"],
        ["独立验收", "按预设步骤比较基线和候选，区分安装、启动与功能结果。"],
        ["续修与导出", "保留候选版本链；失败或新增需求进入下一轮，导出 APK 核对字节哈希。"],
    ], [91, CONTENT - 91])
    section("智能体的职责", "对话不局限于汉化或固定兼容按钮。模型可根据工具返回选择下一步文件、提出补丁并请求构建或设备测试；工具负责范围限制和可复核结果。模型给出建议与候选，设备验收独立于模型陈述。")
    section("实现边界", "Apktool、Android SDK、ADB 与模型服务是外部依赖；本项目实现对话编排、修改约束、版本链、设备操作和验收记录。缺失原生库、停服后端和受保护逻辑不能保证自动修复。重新签名会改变证书，旧数据迁移需应用持有方处理。")
    story.append(PageBreak())

    story.extend((p("v0.6.40 同版实测", title), p("Android 16 / API 36 x86_64 专用模拟器", subtitle)))
    section("真实旧包：离线安装兼容", "Sensor Readout 2.4 原包 targetSdkVersion 17，在 Android 16 被安装门槛拒绝。工作台离线修复并导出 targetSdkVersion 24 的候选，安装、启动成功。新模拟器会话重装同一 APK，进入传感器列表和加速度详情页；应用进程仍在，范围内日志无崩溃标记。此项没有调用模型。")
    table(["测试", "基线", "候选与独立复测"], [
        ["Sensor Readout", "原包安装失败", "候选安装启动；详情页可见"],
        ["Tea Timer 首轮", "协议桩只改按钮", "安装启动，但英文计次提示未修好"],
        ["Tea Timer 续修", "上轮截图 + 用户反馈", "真实 Flash 改动；两次中文计次提示通过"],
    ], [CONTENT * .25, CONTENT * .34, CONTENT * .41])
    section("真实 Flash 截图反馈续修", "第一轮自有 Tea Timer 候选点击后仍显示 Brew 1 started，功能验收 incomplete，已验收下载被拒。第二轮在同一任务中把实际设备 JPEG 和文字反馈交给 DeepSeek Flash 非思考模式。模型自行选 12 次工具动作，修改 res/values/strings.xml，构建 1 次；9 次模型响应共 42,462 tokens。新候选安装、启动、功能均通过，截图、来源 APK 与导出字节哈希贯通。")
    section("独立复测与范围", "在另一场新模拟器会话重装首轮与最终 APK：首轮安装启动成功、功能失败；最终包四项操作全通过，第二次点击后显示“第2次计时已启动”。协议桩首轮不计模型推理；真实模型只在自有小样本上验证。不能把 Sensor Readout 离线修复记为模型成果，也不能推断任意 APK 或 ARM64 真机均成功。")
    story.append(PageBreak())

    story.extend((p("交付与后续验证", title), p("可用程序 · 本地证据 · 清楚的试用边界", subtitle)))
    table(["交付项", "v0.6.40 已核验范围"], [
        ["Windows EXE", "目录式原生窗口、自检与自然退出成功；265 项单元测试通过。"],
        ["完整便携环境", "本机 dist/env 的 1,261 个文件核对，Java、ADB、Apktool 检查通过。"],
        ["公开在线 ZIP", "638,008,263 字节，702 文件；隔离解压后自检和本地服务启动通过。Android 组件首次仍需下载。"],
        ["APK 结果", "Sensor Readout 离线包进入详情页；自有 Tea Timer 真实 Flash 续修包独立重装并通过四项行为检查。"],
    ], [CONTENT * .31, CONTENT * .69])
    section("复核路径", "评审可先解压 Windows 包，导入经授权的旧 APK，选 Android 16，查看原包与候选的安装差异，再用对话提出功能需求并按设备操作验收。原始回执、截图和第三方 APK 保存在本机，不随公开包分发。")
    section("下一步", "验证 Android 16 ARM64 真机与另一台空环境 Windows 的首次下载试用，邀请非开发者独立完成任务；再用不同类别旧包评估泛化。正式参赛仍需后台官方 F01 DOCX 申报书和平台提交回执。")
    section("团队与材料性质", "重庆邮电大学单人队伍“重邮GGBond”。本 PDF 为作品说明的支撑材料候选，不代替赛事官方申报书，也不代表赛事平台已收件。")
    story.extend((Spacer(1, 5), p("实现提交  2aa40e52c703a02311ed233441f027b84499992c", small),
                  p("EXE SHA-256  " + EXPECTED["exe"], small),
                  p("公开 ZIP SHA-256  " + EXPECTED["zip"], small),
                  p("Sensor 导出 APK SHA-256  " + EXPECTED["sensor_apk"], small),
                  p("Flash 续修 APK SHA-256  " + EXPECTED["flash_apk"], small)))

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
                                 title="遗留软件复活智能体 F01 方案候选 v0.6.40 r2", author="重邮GGBond")
    document.build(story, onFirstPage=footer, onLaterPages=footer)
    result = {"schema": 1, "role": "F01-support-candidate-not-official-application",
              "version": APP_VERSION, "revision": "r2",
              "implementation_commit": "2aa40e52c703a02311ed233441f027b84499992c",
              "trial_protocol_commit": "ce5d31028472c5343958a30fa38459e4d54c3565",
              "pdf": str(output), "pdf_sha256": sha(output),
              "evidence_sha256": {name: EXPECTED[name] for name in FILES}}
    output.with_suffix(".json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                           encoding="utf-8")
    print(json.dumps({"pdf": str(output), "sha256": result["pdf_sha256"],
                      "version": APP_VERSION}, ensure_ascii=False))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT)
    build(parser.parse_args().output)
