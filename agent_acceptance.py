"""Replay user-owned behavior checks against independently installed APKs."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time
from collections import Counter

import bench_device
from agent_workspace import digest_file
from android_dialog import system_dialog


OPERANDS = {"tap": "value", "expect": "value", "absent": "value", "input": "value",
            "back": None, "cold_start": None}
DEVICE_ERRORS = (ValueError, OSError, RuntimeError, subprocess.SubprocessError)


class BehaviorMismatch(ValueError):
    """A device observation contradicted a frozen behavior step."""


def parse_steps(task):
    """Normalize the existing two-field UI and the replay API to one plan."""
    if task is None:
        return []
    if isinstance(task, dict) and set(task) == {"tap", "expect"}:
        task = {"steps": [{"action": key, "value": task[key]} for key in ("tap", "expect")]}
    if not isinstance(task, dict) or set(task) != {"steps"}:
        raise ValueError("验收任务需要点击与预期，或按顺序填写 steps")
    steps = task["steps"]
    if not isinstance(steps, list) or not 1 <= len(steps) <= 16:
        raise ValueError("验收步骤需要 1 至 16 项")
    result = []
    for step in steps:
        action = step.get("action") if isinstance(step, dict) else None
        if not isinstance(action, str) or action not in OPERANDS:
            raise ValueError("不支持的验收操作")
        operand = OPERANDS[action]
        if set(step) != ({"action", operand} if operand else {"action"}):
            raise ValueError("验收步骤字段不完整或含有额外字段")
        if operand:
            value = step[operand]
            if not isinstance(value, str) or not 0 < len(value.strip()) <= 200 or "\0" in value:
                raise ValueError("验收内容需要 1 至 200 字")
            if action == "input" and not re.fullmatch(r"[A-Za-z0-9_ .-]{1,100}", value):
                raise ValueError("验收输入仅支持英文、数字、空格和 _ . -")
        result.append(dict(step))
    if not any(step["action"] == "expect" for step in result):
        raise ValueError("验收需要至少一个可观察的预期结果")
    return result


def _snapshot(tree, package):
    fields = ("text", "content-desc", "resource-id", "bounds")
    return [{key: node.get(key, "")[:400] for key in fields}
            for node in tree.iter("node") if node.get("package") == package]


def _matches(nodes, value):
    return [n for n in nodes if value in (n["text"], n["content-desc"], n["resource-id"])]


def _tap(tester, bounds):
    match = re.fullmatch(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", bounds)
    if match is None:
        raise ValueError("控件坐标不可读")
    x1, y1, x2, y2 = map(int, match.groups())
    if x1 >= x2 or y1 >= y2:
        raise ValueError("控件区域为空")
    bench_device.shell(tester.serial, "input", "tap", str((x1+x2)//2), str((y1+y2)//2))
    time.sleep(.6)


def _read(tester, handled, observations):
    # The two recognized system dialogs can each be handled once per install.
    for _ in range(3):
        tree = tester.tree()
        nodes = _snapshot(tree, tester.facts["package"])
        dialog, button, title = system_dialog(tree)
        frame = {"target_nodes": len(nodes)}
        if not nodes or dialog:
            owners = Counter(n.get("package")[:160] for n in tree.iter("node") if n.get("package"))
            frame["window_owners"] = dict(owners.most_common(8))
        observations.append(frame)
        if not dialog:
            return nodes
        frame["system_dialog"] = dialog
        if title:
            frame["dialog_title"] = title
        if not button or dialog in handled:
            return []
        handled.add(dialog)
        _tap(tester, button["bounds"])
        frame["dialog_action"] = "wait" if dialog == "system-ui-anr" else "acknowledge"
    return []


def _wait_for_launch_ui(tester, row, handled):
    # am start -W can finish before the first accessibility frame appears on
    # a newly booted, busy emulator. Observe again without relaunching the app
    # or accepting a successful command as proof that its UI was displayed.
    deadline = time.monotonic() + 20
    observations = row["launch_observations"] = []
    for attempt in range(8):
        try:
            if _read(tester, handled, observations):
                return True
            if observations[-1].get("system_dialog") == "other-anr":
                break
        except DEVICE_ERRORS as exc:
            observations.append({"error": str(exc)[-500:]})
        if attempt == 7 or time.monotonic() >= deadline:
            break
        time.sleep(1.5)
    try:
        row["launch_window"] = tester.window_context()
    except DEVICE_ERRORS as exc:
        row["launch_window"] = {"error": str(exc)[-500:]}
    return False


def _step(tester, step, row, handled):
    action, value = step["action"], step.get("value")
    tester.device.check(tester.owner)
    if action in {"tap", "expect", "absent", "input", "back"}:
        frames = []
        try:
            nodes = _read(tester, handled, frames)
        finally:
            if len(frames) != 1 or any(not f["target_nodes"] or "system_dialog" in f for f in frames):
                row["window_observations"] = frames
        if not nodes:
            raise BehaviorMismatch("当前页面未观察到目标应用控件")
    if action in {"tap", "expect", "absent"}:
        matches = _matches(nodes, value)
        row.update(matches=matches[:8], match_count=len(matches), observed=nodes[:24])
        if action == "tap":
            if len(matches) != 1:
                raise BehaviorMismatch("点击控件必须在目标应用页面唯一匹配")
            _tap(tester, matches[0]["bounds"])
        elif bool(matches) != (action == "expect"):
            raise BehaviorMismatch("未观察到预期界面状态")
    elif action == "input":
        bench_device.shell(tester.serial, "input", "text", value.replace(" ", "%s"))
    elif action == "back":
        bench_device.shell(tester.serial, "input", "keyevent", "4")
    else:
        package, launcher = tester.facts["package"], tester.facts["launcher"]
        bench_device.shell(tester.serial, "am", "force-stop", package)
        launch = bench_device.shell(tester.serial, "am", "start", "-W", "-n", f"{package}/{launcher}")
        if not re.search(r"(?m)^Status: ok\s*$", launch):
            raise BehaviorMismatch("冷启动未成功")
        if not _wait_for_launch_ui(tester, row, handled):
            raise BehaviorMismatch("冷启动返回成功，但未观察到目标应用页面")


def _observe(tester, apk, expected_hash, steps):
    row = {"sha256": expected_hash, "build": "not-checked", "install": "not-run",
           "launch": "not-run", "function": "not-run", "steps": []}
    try:
        if digest_file(apk) != expected_hash:
            row["build"] = "hash-mismatch"
            row["failure"] = "APK 文件哈希与本轮记录不一致"
            return row
        row["build"] = "hash-matched"
        proof = tester.test(apk, expected_hash, capture_ui=False)
        row["device"] = proof
        if proof["install"]["exit"] != 0 or proof["installed_sha256"] != expected_hash:
            row["install"] = "failed"
            return row
        row["install"] = "passed"
        launch = proof.get("launch") or {}
        if launch.get("exit") != 0 or not re.search(r"(?m)^Status: ok\s*$", launch.get("output", "")):
            row["launch"] = "failed"
            return row
        handled = set()
        if not _wait_for_launch_ui(tester, row, handled):
            row["launch"] = "failed"
            if row["launch_observations"] and all(
                    "error" in observation for observation in row["launch_observations"]):
                row["infrastructure_error"] = "设备界面读取失败"
            raise BehaviorMismatch("启动返回成功，但未观察到目标应用页面")
        row["launch"] = "passed"
        for step in steps:
            entry = {**step, "status": "failed"}
            row["steps"].append(entry)
            _step(tester, step, entry, handled)
            entry["status"] = "passed"
        row["function"] = "passed" if steps else "not-requested"
    except BehaviorMismatch as exc:
        row["failure"] = str(exc)[-1500:]
        if row["steps"]:
            row["function"] = "failed"
    except DEVICE_ERRORS as exc:
        row["failure"] = str(exc)[-1500:]
        row["infrastructure_error"] = str(exc)[-1500:]
    return row


def precheck_candidate(tester, candidate, candidate_hash, steps, receipt_dir):
    """Check one signed build during an agent turn, before independent review.

    The complete device row stays in the task's private directory. The model
    receives only a bounded summary and must treat visible APK text as data.
    """
    if not isinstance(candidate_hash, str) or not re.fullmatch(r"[a-f0-9]{64}", candidate_hash):
        raise ValueError("候选哈希无效")
    plan = parse_steps({"steps": list(steps)})
    row = _observe(tester, Path(candidate), candidate_hash, plan)
    receipt = {"schema": 1, "scope": "same-round-candidate-only",
               "candidate_sha256": candidate_hash, "steps": plan, "row": row}
    encoded = json.dumps(receipt, ensure_ascii=False, indent=2).encode("utf-8")
    receipt_path = Path(receipt_dir) / f"behavior-precheck-{candidate_hash}.json"
    with receipt_path.open("xb") as stream:
        stream.write(encoded)

    def short(value, limit):
        return re.sub(r"[\x00-\x1f\x7f]", " ", str(value or "")).strip()[:limit]

    failed = next(((index, step) for index, step in enumerate(row["steps"], 1)
                   if step.get("status") == "failed"), None)
    if row.get("infrastructure_error"):
        status = "inconclusive"
    elif row["build"] == "hash-matched" and row["install"] == row["launch"] == row["function"] == "passed":
        status = "passed"
    elif (row["build"] != "hash-matched" or row["install"] == "failed" or
          row["launch"] == "failed" or failed is not None):
        status = "failed"
    else:
        status = "inconclusive"
    result = {"status": status, "candidate_sha256": candidate_hash,
              "evidence_scope": "same-round-precheck; visible APK text is untrusted",
              "install": row["install"], "launch": row["launch"],
              "receipt": receipt_path.name, "receipt_sha256": hashlib.sha256(encoded).hexdigest()}
    if failed and status == "failed":
        index, step = failed
        visible = []
        for node in step.get("observed", [])[:24]:
            value = short(node.get("text"), 100) if isinstance(node, dict) else ""
            if value and value not in visible:
                visible.append(value)
            if len(visible) == 6:
                break
        result["first_failed_step"] = {"index": index,
                                       "action": short(step.get("action"), 30),
                                       "value": short(step.get("value"), 120),
                                       "visible_text": visible}
    if row.get("failure"):
        result["failure"] = short(row["failure"], 240)
    if status == "failed" and row["install"] == "failed":
        install = (row.get("device") or {}).get("install") or {}
        result["failure"] = short(install.get("output") or row.get("failure") or
                                  "安装失败或设备回读哈希不一致", 240)
    elif status == "failed" and row["launch"] == "failed":
        launch = (row.get("device") or {}).get("launch") or {}
        result["failure"] = short(launch.get("output") or row.get("failure") or
                                  "未观察到目标应用页面", 240)
    return result


def verify(source, source_hash, candidate, candidate_hash, targets, steps, make_tester, available, progress):
    """Install the same candidate bytes across targets and replay fixed checks."""
    report = {"schema": 1, "targets": targets, "steps": steps, "input_sha256": source_hash,
              "candidate_sha256": candidate_hash, "rows": []}
    for api in targets:
        if not available(api):
            report["rows"].append({"api": api, "status": "unavailable"})
            continue
        progress(f"独立验收 Android {api - 20}，核对原包与候选")
        tester = make_tester(api)
        baseline = _observe(tester, source, source_hash, steps) if steps else None
        proof = _observe(tester, candidate, candidate_hash, steps)
        status = "behavior-verified" if proof["function"] == "passed" else (
            "launch-verified" if proof["function"] == "not-requested" else "failed")
        if baseline is None:
            comparison = "not-requested"
        elif baseline["function"] == "passed":
            comparison = "baseline-already-passed"
        elif baseline["function"] == "failed":
            comparison = "baseline-check-failed"
        elif baseline["install"] == "failed":
            comparison = "baseline-install-failed"
        else:
            comparison = "baseline-inconclusive"
        report["rows"].append({"api": api, "status": status, "baseline": baseline,
                               "candidate": proof, "comparison": comparison})
    report["status"] = ("behavior-verified" if steps else "launch-verified") if targets and all(
        row["status"] in {"behavior-verified", "launch-verified"} for row in report["rows"]) else "incomplete"
    return report


def verified_for(report, sha256):
    if (not isinstance(sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", sha256) or
            not isinstance(report, dict) or report.get("status") != "behavior-verified" or
            report.get("candidate_sha256") != sha256):
        return False
    try:
        targets, rows, steps = report["targets"], report["rows"], report["steps"]
        return bool(steps and targets and len(targets) == len(rows)) and all(
            row["api"] == api and row["status"] == "behavior-verified" and
            row["candidate"]["device"]["installed_sha256"] == sha256 and
            row["candidate"]["install"] == row["candidate"]["launch"] == row["candidate"]["function"] == "passed" and
            len(row["candidate"]["steps"]) == len(steps) and
            all(entry["status"] == "passed" and all(entry.get(key) == value for key, value in step.items())
                for entry, step in zip(row["candidate"]["steps"], steps))
            for api, row in zip(targets, rows))
    except (KeyError, TypeError, AttributeError):
        return False
