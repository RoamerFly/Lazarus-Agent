"""Generate a four-page F01 support PDF from measured v0.6.38 evidence.

This support document is not the restricted official application form.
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
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import HRFlowable, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app_version import APP_VERSION


OUT = ROOT / "交付/2026-12-03-当前版候选/遗留软件复活智能体-F01方案候选-v0.6.38.pdf"
EXE = ROOT / "dist/Lazarus-Agent.exe"
WINDOWS_ZIP = ROOT / "交付/2026-12-03-当前版候选/Lazarus-Agent-windows-x64-online-v0.6.38.zip"
APK = ROOT / "build/f01-v0638-sensor-budget-auto-draft-exe/candidate.apk"
AGENT = ROOT / "build/f01-v0638-sensor-budget-auto-draft-exe/receipt.json"
PORTABLE = ROOT / "build/v0638-portable-env-verification.json"
PUBLIC = ROOT / "build/f01-v0638-public-portable.json"
FLASH = ROOT / "build/f01-v0636-sensor-persistence-resume-flash/receipt.json"
COHORT = ROOT / "docs/validation/f01-p1b/results.json"
TOPIC = ROOT / "build/f01-v0637-official-check/topic.json"
TOPIC_PDF = ROOT / "build/f01-v0637-official-check/topic.pdf"
EXPECTED = {
    EXE: "fbff97cf112622dd58fba81c675c123e52de75b58aea5749bfc1310e360eddbe",
    WINDOWS_ZIP: "aa5d39fac1c7f825c3683c4425b8e004f90bc0bb82ff5982af4cc2ccdac5a9af",
    APK: "b0bbf3455a63d887b24327cdbe1b5f3fd4e628119c04696b56ee0af63e90751f",
    AGENT: "3e41d2f9744e53f51ebe0cb6e94c9bcf223414cd2c20f64d35a4b772ec2ac70d",
    PORTABLE: "b72fb511d8c55fcaf48cf5cc9b1db9a4b57ebca93b6066d5a90ae20a7c048cef",
    FLASH: "966038189e255e4b2ed652429b6a42d8e526af52c0dd1b0f88fefe6a8bb250bc",
    TOPIC: "03fabe0ceb29583f3cb473f8b3a71aa1a473388a2dfe153b0038873a30c8cdbf",
    TOPIC_PDF: "8e99f942e2f80203ba1d64e409262a01b332500746a92e218e97027ab2aae4a1",
}
TEAL = colors.HexColor("#076d69")
INK = colors.HexColor("#19353a")
MUTED = colors.HexColor("#5a7074")
PALE = colors.HexColor("#e9f4f2")
LINE = colors.HexColor("#c8dcd7")
WIDTH, HEIGHT = A4
CONTENT = WIDTH - 96


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def checked_evidence() -> tuple[dict, dict, dict, dict, dict]:
    if APP_VERSION != "0.6.38":
        raise ValueError("Source version differs from the frozen proposal")
    for path, expected in EXPECTED.items():
        if not path.is_file() or sha256(path) != expected:
            raise ValueError(f"Evidence changed or missing: {path}")
    agent = json.loads(AGENT.read_text(encoding="utf-8"))
    portable = json.loads(PORTABLE.read_text(encoding="utf-8"))
    public = json.loads(PUBLIC.read_text(encoding="utf-8"))
    flash = json.loads(FLASH.read_text(encoding="utf-8"))
    cohort = json.loads(COHORT.read_text(encoding="utf-8"))
    topic = json.loads(TOPIC.read_text(encoding="utf-8"))["data"]
    row = agent["acceptance"]["rows"][0]
    if (agent["exe_sha256"] != EXPECTED[EXE] or agent["real_model_calls"] != 0
            or agent["tool_temp_mode"] != "auto" or agent["stub_calls"] != 1
            or agent["model"] != "local-budget-stub"
            or agent["completion_mode"] != "automatic-draft"
            or agent["candidate_sha256"] != EXPECTED[APK]
            or agent["acceptance"]["status"] != "behavior-verified"
            or row["baseline"]["function"] != "failed"
            or row["candidate"]["function"] != "passed"
            or [s["status"] for s in row["candidate"]["steps"]] != ["passed"] * 4
            or flash["relay"]["calls"] != 5 or flash["relay"]["tokens"] != 47082
            or flash["agent_outcome"] != "no-candidate"
            or portable["exe_sha256"] != EXPECTED[EXE]
            or portable["files_verified"] != 1261
            or portable["self_test_exit"] != 0
            or not portable["environment"]["webview2_bundled"]
            or any(portable["tool_exits"].get(name) != 0 for name in ("java", "adb", "apktool"))
            or public["sha256"] != EXPECTED[WINDOWS_ZIP]
            or public["self_test_exit"] != 0 or public["service_ready"] is not True
            or topic["topicCode"] != "F01" or topic["submitDeadline"] != "2026-12-15"):
        raise ValueError("Receipt does not prove the described proposal")
    return agent, portable, public, flash, cohort


def build(output: Path) -> None:
    agent, portable, _public, _flash, cohort = checked_evidence()
    commit = subprocess.check_output(
        ["git", "log", "-1", "--format=%h", "--", "app_version.py", "reviver.py", "feature_agent.py", "workbench.py"],
        cwd=ROOT).decode().strip()
    counts = cohort["counts"]
    rl_config.invariant = 1
    pdfmetrics.registerFont(TTFont("F01Song", "C:/Windows/Fonts/simsun.ttc", subfontIndex=0))
    pdfmetrics.registerFont(TTFont("F01Hei", "C:/Windows/Fonts/simhei.ttf"))
    body = ParagraphStyle("body", fontName="F01Song", fontSize=10.0, leading=16.1,
                          spaceAfter=8, wordWrap="CJK", textColor=INK)
    title = ParagraphStyle("title", parent=body, fontName="F01Hei", fontSize=23, leading=31, spaceAfter=10)
    subtitle = ParagraphStyle("subtitle", parent=body, fontName="F01Hei", fontSize=12.4,
                              leading=19, textColor=TEAL, spaceAfter=12)
    head = ParagraphStyle("head", parent=body, fontName="F01Hei", fontSize=12.5,
                          leading=20, textColor=TEAL, spaceBefore=11, spaceAfter=6)
    small = ParagraphStyle("small", parent=body, fontSize=8.6, leading=13.3, spaceAfter=5)
    center = ParagraphStyle("center", parent=body, fontName="F01Hei", fontSize=9.2,
                            leading=14, alignment=TA_CENTER)
    story = []

    def p(text: str, style=body):
        return Paragraph(text, style)

    def section(name: str, text: str):
        story.extend((p(name, head), p(text)))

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
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.extend((item, Spacer(1, 8)))

    story.extend((p("F01 数智创意 · 支撑材料候选 / 2026-12-03", small),
                  p("遗留软件复活智能体", title),
                  p("把旧 APK 与自然语言需求变成可在目标 Android 上复测的候选应用", subtitle),
                  HRFlowable(width="100%", thickness=1.2, color=TEAL, spaceAfter=15)))
    section("实际问题与目标人群", "维护人员只有旧版 APK，原工程、原维护者或配套设备不再可得。新手机可能拒绝安装，也可能在查看传感器、读取文件或执行某项操作时出错。面向依法持有并获准修改 APK 的设备维护、实验教学和现场作业团队，工作台让使用者给出目标 Android 版本与可观察的操作要求，再用反馈持续迭代。")
    section("用户完成一次任务", "导入 APK → 选择目标系统 → 查看原包问题 → 在对话框描述兼容或功能需求 → 智能体自行读取、搜索、编辑和构建 → 模拟器独立点击验收 → 下载候选 → 手机复测并继续反馈。安装启动、操作通过与真机可用分开记录。")
    table(["输入", "工作台输出"], [
        ["旧 APK + Android 目标版本", "包名、SDK、ABI、签名与原包运行证据"],
        ["自然语言需求或截图反馈", "模型工具轨迹、精确代码/资源差异、回编签名候选"],
        ["可观察的验收步骤", "原包与候选的安装哈希、界面操作及逐步结果"],
    ], [CONTENT * .37, CONTENT * .63])
    section("赛题契合", "F01 公开赛题强调数智场景、创意与落地。旧软件迁移是可演示的长尾场景：同一工具可处理安装门槛、页面故障与功能改造，工程结果是可安装 APK 和可复查的证据，而非聊天建议。当前仍是原型与单人团队，尚无单位试点或经济收益核算。")
    story.append(PageBreak())

    story.extend((p("技术路线", title), p("开放需求、受限工具、外部验收", subtitle)))
    table(["环节", "实现"], [
        ["1 证据固定", "记录原包 SHA-256、目标 API/ABI、反馈版本与验收动作。"],
        ["2 智能体分析", "按需列文件、搜索、读取 smali 方法与资源；可结合运行日志和截图。"],
        ["3 修改构建", "文件哈希校验后执行精确编辑；Apktool 回编、对齐、签名，错误返回对话。"],
        ["4 设备试验", "在专用 Android 环境安装、启动、点击、冷启动和观察界面。"],
        ["5 独立验收", "固定步骤在模型外重放，对照原包与候选，核对下载和设备安装哈希。"],
        ["6 反馈续修", "保留失败轨迹与修改草稿，同源同哈希恢复，避免从头重复定位。"],
    ], [87, CONTENT - 87])
    section("创新点", "工作台不把用户需求限定为几个功能按钮。模型可组合代码、资源、构建和设备工具，依据实际返回改写计划；草稿恢复、预算耗尽后的自动回编和独立验收约束结果。候选需完成真实构建，指定操作是否通过另由模型外的验收逐项标示。")
    section("产品边界", "原生库缺失、停服后台、受保护逻辑和未知业务数据不保证自动修复。重新签名会改变证书，数据迁移需持有方确认。模型结论不能代替行为验收，模拟器结果不能代替所有真机和传感器环境。")
    story.append(PageBreak())

    story.extend((p("实测证据", title), p("历史冻结评测与本版场景分开记录", subtitle)))
    section("冻结的跨应用批次 P1B", f"DeepSeek Flash 在 Android 16 x86_64 专用模拟器完成 42 轮。正例 {counts['agent_positives']}/18，三个主案例 {counts['primary']}/3，反例明确拒绝 {counts['agent_negative_rejected']}/6，错误验收 {counts['agent_false_acceptances']}/6，留出任务 {cohort['held_out_passes']}/3。主案例未达到预设 3/3，不能宣称通用成功或普遍优于一次构建。该批次是历史结果，不与本版探索案例合并计分。")
    section("真实旧应用：Sensor Readout 2.4", "原包 targetSdk 17，在 Android 16 默认策略下安装失败。工作台先生成安装兼容 V1，再收到“记住上次查看的传感器”需求。真实 Flash 续修 5 次响应、47,082 tokens，读取方法并修改两处 smali；本轮预算在构建前用尽。v0.6.38 恢复同一草稿并构建，离线协议桩仅模拟预算耗尽、没有修改或 finish 调用；新版工作台自动发布待验证候选，再执行独立验收。这不是模型独立完成整轮。")
    table(["同一四步验收", "原 V1", "v0.6.38 候选"], [
        ["点开加速度详情", "通过", "通过"],
        ["出现详情操作控件", "通过", "通过"],
        ["强制结束并冷启动", "通过", "通过"],
        ["再次观察原详情", "失败：回列表", "通过：原传感器详情"],
    ], [CONTENT * .50, CONTENT * .22, CONTENT * .28])
    section("结果的精确范围", "同版 EXE 的独立验收为 behavior-verified；基线和候选均重新安装，候选安装哈希与导出文件相同。冷启动后界面树包含 Goldfish 3-axis Accelerometer、INFO、RESTART。索引被另一传感器占用时可能误恢复，尚未验证 Android 16 ARM64 真机与真实传感器读数。")
    story.append(PageBreak())

    story.extend((p("交付与落地", title), p("可复核原型、试点路径及提交边界", subtitle)))
    table(["当前交付", "已验证范围"], [
        ["Windows v0.6.38", "EXE 与完整 dist/env 在隔离存储、去开发机 PATH 下自检；SDK、Java、WebView2、Apktool 均随包。"],
        ["在线试用 ZIP", "262 个条目逐字节校验，隔离解压后服务就绪；Android 组件需首次按需下载。"],
        ["Sensor Readout 候选", "Android 16/API 36 x86_64 模拟器指定行为通过；可供后续 ARM64 真机复测。"],
    ], [CONTENT * .30, CONTENT * .70])
    section("从原型到试点", "近期：补真机安装、传感器读数与多设备回归，并针对索引变化提供反馈修复。试点：与获准持有旧 APK 的单位共同定义关键操作、成功率和回滚方式。规模化：沉淀按 Android 版本与 ABI 分层的可复现数据集，追踪总工时、修复率、模型调用量与设备覆盖；3—5 年规划以受控权限和可核验结果扩展到更多长期维护场景。")
    section("团队与提交", "重邮GGBond，重庆邮电大学，单人成员。当前 PDF 是方案支撑材料候选，不能代替官方受限 DOCX 申报书。官网公开元数据标注 F01 截止日为 2026-12-15；具体上传仍以登录后的表单和服务器回执为准。")
    story.extend((Spacer(1, 10), p("实现提交  " + escape(commit), small),
                  p("EXE SHA-256  " + EXPECTED[EXE], small),
                  p("公开 ZIP SHA-256  " + EXPECTED[WINDOWS_ZIP], small),
                  p("场景候选 APK SHA-256  " + EXPECTED[APK], small),
                  p('规则来源：<link href="https://wangxinbei.taiji.com.cn/baseApi/web/business/competition/portal/topics/36" color="#076d69">F01 官网公开接口</link>、'
                    '<link href="https://wangxinbei.taiji.com.cn/baseApi/profile/competition/0/20261021/a3aa6efb63e84d53b8eb16ebb7bb034b.pdf" color="#076d69">赛道详情 PDF</link>；2026-12-03 核对。', small)))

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
                                 topMargin=49, bottomMargin=58, title="遗留软件复活智能体 F01 方案候选",
                                 author="重邮GGBond")
    document.build(story, onFirstPage=footer, onLaterPages=footer)
    receipt = {"schema": 1, "role": "F01-support-candidate-not-official-application",
               "version": APP_VERSION, "implementation_commit": commit,
               "pdf": str(output), "pdf_sha256": sha256(output),
               "evidence_sha256": {str(path.relative_to(ROOT)): sha256(path) for path in
                                   (*EXPECTED, PUBLIC, COHORT)},
               "exe_sha256": EXPECTED[EXE], "windows_zip_sha256": EXPECTED[WINDOWS_ZIP],
               "candidate_sha256": EXPECTED[APK]}
    output.with_suffix(".json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                                           encoding="utf-8")
    print(json.dumps({"pdf": str(output), "sha256": receipt["pdf_sha256"],
                      "version": APP_VERSION}, ensure_ascii=False))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT)
    build(parser.parse_args().output)
