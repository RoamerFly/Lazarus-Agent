"""Build a judge-facing F01 PDF from pinned local v0.6.58 evidence.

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


OUT_DIR = ROOT / "交付/2026-12-04-v0658-当前版候选"
OUT_PDF = OUT_DIR / "遗留软件复活智能体-F01作品方案-v0.6.58.pdf"
OUT_MANIFEST = OUT_DIR / "F01作品方案-v0.6.58-证据清单.json"

FILES = {
    "exe": "dist/Lazarus-Agent.exe",
    "portable": "build/portable-env-0658.json",
    "desktop": "build/desktop-0658.json",
    "clean_stage": "build/f01-v0658-clean-portable.receipt.json",
    "clean_portable": "build/portable-env-0658-clean.json",
    "clean_desktop": "build/desktop-0658-clean.json",
    "sensor_source": "dist/old_apk/Sensor-Readout-2.4.apk",
    "sensor_export": "build/f01-v0658-sensor-offline/exported.apk",
    "sensor_workbench": "build/f01-v0658-sensor-offline/receipt.json",
    "sensor_independent": "build/f01-v0658-sensor-independent/receipt.json",
    "service_source": "fixtures/service-directory/service-directory-exact.apk",
    "service_case": "tools/f01-service-directory-case.json",
    "service_hidden": "tools/f01-service-directory-hidden.json",
    "service_baseline": "build/f01-service-directory-baseline-v1/baseline-receipt.json",
    "service_baseline_report": "build/f01-service-directory-baseline-v1/receipt.json",
    "service_baseline_screenshot": "build/f01-service-directory-baseline-v1/baseline-final.png",
    "service_trial": "build/f01-v0658-service-directory-flash/receipt.json",
    "service_trace": "build/f01-v0658-service-directory-flash/storage/data/jobs/3ac71bd985c64eafa3b43e141b7cee78/feature-candidates/f47667cde96a456c8d65b32cc0912290/agent-trace.json",
    "flash57_exe": "build/f01-v0657-clean-portable/Lazarus-Agent.exe",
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
    "exe": "753028a621ee614e460c2040c7a7e5f672df8e34f9a5070c5e0bd477cb030127",
    "portable": "d45ff6c8839e5919282915cb170c63b62aaccc02d5aa22d51c4b59f1f5284d72",
    "desktop": "a46690e85d8cb01311a58c12ae2afd8c637ebf58e35d602fb1e8f5ef253a110d",
    "clean_stage": "27b6707d4b85184ed335f4ec1ac15071f036b7023191505885448539600e64d4",
    "clean_portable": "7d08ffe904c8de855c69f44ed45b1737e8cb857e678cea88df521570b155134e",
    "clean_desktop": "db028b1927f15f817b29e5828d66a15f19115be1a8351ddf36d3f3b1a882c04c",
    "sensor_source": "75b6eef24b1a236ca597396158d1e1089dc3879e65720c9d4703062639b80ed7",
    "sensor_export": "15c3141fda2f670b2c291010126407bf279b925db37744a4290c51604c1364f3",
    "sensor_workbench": "020193ec7af747762af96e73a207dcac70fdb8561ebb9632421024b3b2457691",
    "sensor_independent": "9bf57011b63530040b039821e19f80e6f0e77145f91349812c0fe3ae554c8d2c",
    "service_source": "16dacf915020347f392618b2e4ed4c4d78f48770c86a680f54529740cba2102c",
    "service_case": "7220379a2b3e141ef3c815380611cc74ce8f0e38dc97efb39b307a6b4dc1dee8",
    "service_hidden": "deea72fb6b8f270cde84720473986ee447a598a528dbde534b8310028924df92",
    "service_baseline": "418519b5f8d3b6fa934774cbd6b29396d65701dbb0675b15d0af55563b8ae0de",
    "service_baseline_report": "8211007491b9e212b1e2f61da2780cc08737bab731e3da54ab9d0892252aef05",
    "service_baseline_screenshot": "0867a038e74443c9695b787b4b84333c8fe2488aabcdb146129f74ed6d3f299e",
    "service_trial": "d9dbdc3db5e748d58f76ff3ce4321c219c6fb03d8a947e0464620bb6390956a4",
    "service_trace": "8d12a8eeea6f7a89289621c623f732408a934ea06a942bbeb4dda4794287c5f3",
    "flash57_exe": "cb7c58ae85648b9393b367c98a8f35e70517c787fe039548081428d0cf8f6d13",
    "flash57_case": "c6fcee5b1c73f84a7de9dbf82b5447ec5d438d76520700be079b7bb5a2f33b70",
    "flash57_baseline": "ba5ef301c96ce5b7531e072e82f5707c4e37f9774cb1b6f0ff556ea8e12c1a3d",
    "flash57_trial": "322d6365f784a89c6913b3c0b6ac459679829ddc856cf28db701550d8f60f24f",
    "flash57_acceptance": "58859098e6b8fb24d681235701607669285c01402fd7a0a284fdab2be787b0ba",
    "flash57_candidate": "2188358bc2c47da40bbb986e530248e6b31fb9b73eb49b855a0e136ba2a4fb88",
    "flash57_independent": "561b24fd77b57b28f888c0a7e52059b5102826ff3b04adf2e23fbfddad287b3b",
    "flash57_trace": "2086455f4eec1a43a017db86c3031807388e83b120ca75ed68039c6139d6a7b2",
    "agent_source": "2a3239c771f703f4ca7b67e6df6e1e72b002db9539179f56a049d15300748af4",
    "workspace_source": "50a0399ef033923b12928e6cd6f04b95e4293f301f34624dd64331c2421d4891",
    "trial_runner": "133cdbb8734189638c41ba0379a1e738c3b78db6be8e9616b3ac102633eb57ef",
    "p1b": "801090c1376e403b1e4a16c0d88d6635c869756320a4257c33e2a452e472265a",
}
SOURCE_DOCS = (
    "README.md",
    "docs/validation/2026-12-04-v0658-budget-rescue.md",
    "docs/validation/2026-12-04-service-directory-frozen-baseline.md",
    "docs/validation/2026-12-04-v0658-service-directory-flash.md",
    "docs/validation/2026-12-04-v0657-batch-lines-flash.md",
    "docs/validation/f01-p1b/report.md",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def checked_evidence() -> dict:
    if APP_VERSION != "0.6.58":
        raise ValueError(f"Expected application v0.6.58, found {APP_VERSION}")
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
                         "service_case", "service_hidden", "service_baseline",
                         "service_baseline_report", "service_trial", "service_trace",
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
            and clean_stage["bytes"] == 4817303775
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
    service_case = data["service_case"]
    service_hidden = data["service_hidden"]
    service_baseline = data["service_baseline"]
    service_baseline_report = data["service_baseline_report"]
    service_trial = data["service_trial"]
    service_trace = data["service_trace"]
    if not (service_case["source_sha256"] == EXPECTED["service_source"]
            and service_case["target_api"] == 36
            and service_case["expected_failure_step"] == 4
            and service_case["model"] == "deepseek-flash"
            and service_case["max_model_calls"] == 8
            and service_case["model_token_cap"] == 50000
            and len(service_case["baseline_steps"]) == 8
            and len(service_case["steps"]) == 16
            and service_hidden["source_sha256"] == EXPECTED["service_source"]
            and len(service_hidden["steps"]) == 7
            and service_baseline["case_sha256"] == EXPECTED["service_case"]
            and service_baseline["source_sha256"] == EXPECTED["service_source"]
            and service_baseline["expected_failure_step"] == 4
            and service_baseline["target_api"] == 36
            and service_baseline["model_calls"] == 0
            and service_baseline["screenshot_sha256"] == EXPECTED["service_baseline_screenshot"]
            and service_baseline["device_stopped"]
            and service_baseline_report["baseline"]["status"] == "passed"
            and service_baseline_report["requested"]["status"] == "failed"
            and service_baseline_report["requested"]["first_failed_step"]["index"] == 4
            and service_baseline_report["device_stopped"]):
        raise ValueError("Self-owned service directory was not frozen before the trial")
    trial_trace = service_trial["traces"][0]
    method_reads = [row for row in service_trace["tools"]
                    if row["tool"] == "read_method" and
                    (row.get("arguments") or {}).get("method") ==
                    "findExact(Ljava/lang/String;)V"]
    if not (service_trial["exe_sha256"] == EXPECTED["exe"]
            and service_trial["case_sha256"] == EXPECTED["service_case"]
            and service_trial["baseline_receipt_sha256"] == EXPECTED["service_baseline"]
            and service_trial["source_sha256"] == EXPECTED["service_source"]
            and service_trial["git_head"] == service_trial["git_upstream"] ==
                "2506d04a4f16305a74bc4e05cb46dce4b3de6dbe"
            and service_trial["target_api"] == 36
            and service_trial["model"] == "deepseek-flash"
            and service_trial["model_call_cap"] == 8
            and service_trial["model_token_cap"] == 50000
            and service_trial["status"] == "ready"
            and service_trial["outcome"] == "no-candidate"
            and service_trial.get("candidate_sha256") is None
            and service_trial["workbench_acceptance_passed"] is False
            and service_trial["relay"]["calls"] == 6
            and service_trial["relay"]["tokens"] == 43925
            and trial_trace["sha256"] == EXPECTED["service_trace"]
            and trial_trace["model_calls"] == 6
            and trial_trace["build_count"] == trial_trace["successful_build_count"] == 0
            and trial_trace["model_usage"] == {"prompt_tokens": 43317,
                                                "completion_tokens": 608,
                                                "total_tokens": 43925}
            and service_trial["cleanup_ok"]
            and all(service_trial["cleanup"][key]
                    for key in ("relay_closed", "exe_cleared", "adb_clear"))
            and service_trace["changes"] == []
            and service_trace["build_count"] == 0
            and service_trace["successful_build_count"] == 0
            and len(service_trace["tools"]) == 12
            and all(row["ok"] for row in service_trace["tools"])
            and len(method_reads) == 2
            and method_reads[0]["result"]["sha256"] ==
                method_reads[1]["result"]["sha256"]):
        raise ValueError("v0.6.58 Flash no-candidate trace does not support the PDF")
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
    if not (flash["exe_sha256"] == EXPECTED["flash57_exe"]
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
        raise ValueError("Historical v0.6.57 Flash trial evidence does not support the PDF")
    for name, report in (("workbench", acceptance),
                         ("independent", independent_flash)):
        if not (report["status"] == "incomplete"
                and report["targets"] == [36]
                and len(report["steps"]) == 15
                and report["input_sha256"] == flash["source_sha256"]
                and report["candidate_sha256"] == EXPECTED["flash57_candidate"]
                and len(report["rows"]) == 1
                and report["rows"][0]["api"] == 36):
            raise ValueError(f"Historical v0.6.57 {name} Flash acceptance changed")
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
            raise ValueError(f"Historical v0.6.57 {name} Flash step 7 changed")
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
        raise ValueError("Historical v0.6.57 Flash callback prefetch or resource-only trace changed")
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
    canvas.drawRightString(width - 48, height - 31, "作品方案候选 · v0.6.58")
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
                     "<b>输出：</b>分析记录、设备验证结果与失败反馈；成功构建时提供签名候选 APK。"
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
    story += section("失败反馈后的预算续修",
                     "行为预检失败时，工作台保存失败步骤、最近点击和最多两个静态回调的当前正文。"
                     "若下一次完整请求预计超过模型预算，v0.6.58 可对同一签名候选尝试一次精简续修："
                     "重新核对 APK、工作区 revision、回调正文与文件哈希，保留原始需求和失败证据，"
                     "只开放必要的读取、编辑、构建与扩范围工具。预算仍不足则保留草稿。")
    story.append(box("<b>本版真实试验仍失败：</b>新自制便民目录的原包基线通过、公开需求预定第 4 步失败。"
                     "v0.6.58 用 Flash 尝试修改时，模型已读取查询方法，却在 6 次请求、43,925 tokens 内"
                     "没有编辑或构建，最终没有候选 APK。失败预检后的精简续修需先有候选，因此本次未触发。", ROSE, colors.HexColor("#E6C5BF")))
    story += section("三个面向评审的技术点")
    story.append(grid(["目标版本驱动", "可控工具调用", "证据绑定验收"], [[
        "同一 APK 可选择目标版本；安装策略与运行环境按版本检查。",
        "模型是可选的；读取、编辑、构建和设备操作有边界、预算与轨迹。",
        "源包、候选包、设备安装包用哈希关联；失败步骤保留为可复测证据。",
    ]], [166, 166, 167], padding=8))
    story.append(PageBreak())

    story += heading("02 / 可复核结果", "同版兼容成功与开放功能失败",
                     "当前 EXE 的两条路径分别核对；历史成绩不与本版合并计算。")
    story.append(grid(["范围", "结果", "结论"], [
        ["桌面与便携", "构建时 Python 366 项、364 项通过；新增冻结样本后主树 372 项、370 项通过，均有 2 项 Windows 符号链接权限跳过。前端 13 项通过。便携环境 1,261 个文件匹配；净化副本含 1,706 个文件，受控窗口启动通过。", "同机可启动；异机与视觉布局仍待复核。"],
        ["通用续修机制", "失败预检后的精简证据包重新核对当前回调和 SHA，每个候选只尝试一次；预算不足继续保存草稿。历史轨迹离线复算的请求更短。", "代码与离线测试已过；真实试验尚未触发该候选后机制。"],
        ["本版 Flash<br/>v0.6.58", "新自制便民目录原包基线 8 步通过，公开需求第 4/16 步失败。Flash 6 次请求、43,925 tokens；模型读到目标方法，却重复探索，编辑 0 次、构建 0 次。预计下一请求超预算时停止，未生成候选 APK。", "开放功能未通过；没有 APK 可做独立行为验收，隐藏留出未运行。"],
        ["Sensor Readout", "原版在 API 36 x86_64 拒装；当前 EXE 离线修复后安装、启动、导出。第二全新模拟器独立重装同一 APK，进入 ReadoutActivity，目标进程日志未见致命崩溃。模型调用 0。", "同版通过该旧包兼容路径；未验证传感器数值或 ARM64 真机。"],
        ["历史 P1B<br/>v0.6.15", "冻结评测：正例 16/18、主案例 2/3、反例拒绝 6/6 且误验收 0/6、留出样本 3/3。", "联合门槛未通过；不是当前版本的成功率。"],
    ], [97, 266, 136], padding=7))
    story += section("如何解读这些结果")
    story.append(box("<b>已证实：</b>一个旧包的安装障碍可由离线规则修复，并在 Android 16 模拟器独立重装。<br/>"
                     "<b>尚未通过：</b>本版 Flash 的开放功能修改。模型有编辑和构建工具，却在重复读取中耗尽可用上下文；"
                     "下一轮须先完成真实编辑与构建，再按固定步骤独立重测。", MINT))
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
        ["当前 EXE / 环境", "dist/Lazarus-Agent.exe；build/portable-env-0658.json、desktop-0658.json；build/portable-env-0658-clean.json、desktop-0658-clean.json"],
        ["同版兼容案例", "build/f01-v0658-sensor-offline/ 与 build/f01-v0658-sensor-independent/；各含 receipt.json"],
        ["当前功能试验", "tools/f01-service-directory-case.json；build/f01-service-directory-baseline-v1/（基线回执）；build/f01-v0658-service-directory-flash/（回执与嵌套轨迹）"],
        ["机制与工程记录", "feature_agent.py、agent_workspace.py；<br/>docs/validation/2026-12-04-v0658-budget-rescue.md、2026-12-04-v0658-service-directory-flash.md"],
        ["冻结评测", "docs/validation/f01-p1b/results.json；版本说明见 docs/validation/"],
    ], [111, 388], padding=6, body_style="path"))
    story += section("交付边界与下一轮验收",
                     "便携自检在开发机移除开发 SDK / Java 路径影响后完成；空环境异机 Windows 待验。"
                     "Android 16 独立验证仅为 x86_64，ARM64 真机待验。"
                     "v0.6.58 已运行真实 Flash 功能试验，但模型未编辑、未构建，也没有 APK；"
                     "下一轮须先为已定位方法的实施留出预算，再用冻结步骤独立验收。")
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
                            title="遗留软件复活智能体 · F01 作品方案候选 v0.6.58",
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
        "limitations": ["v0.6.58 真实 Flash 开放功能试验 6 次请求后未编辑或构建，没有候选 APK",
                        "失败预检后的预算续修未在本次无候选试验中触发", "v0.6.57 历史候选在第 7 步失败",
                        "未完成异机空环境 Windows 复验",
                        "未完成 ARM64 真机同版复验", "Sensor Readout 传感器数值准确性未验收",
                        "净化便携包 old_apk 为空，需另行合法取得样本"],
    }
    OUT_MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"pdf": str(OUT_PDF), "sha256": manifest["pdf_sha256"],
                      "manifest": str(OUT_MANIFEST)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
