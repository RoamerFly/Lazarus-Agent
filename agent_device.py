"""Model-visible operations on the workbench's existing disposable device."""
import re
import subprocess
import time
import xml.etree.ElementTree as ET

import bench_device
from diagnose import inspect_package


class AgentDevice:
    def __init__(self, device, owner, api, tools, progress):
        self.device, self.owner, self.api, self.tools = device, owner, api, tools
        self.progress = progress
        self.facts = None
        self.serial = None
        self.steps = []
        self._runtime_candidate = None
        self._crash_baseline = None

    def _crash_buffer(self):
        try:
            result = bench_device.invoke([bench_device.ADB, "-s", self.serial,
                                          "logcat", "-b", "crash", "-d", "-v",
                                          "threadtime", "-t", "1200"], 10)
        except (OSError, RuntimeError, subprocess.SubprocessError):
            return None
        data = result.stdout
        return data if result.returncode == 0 and isinstance(data, bytes) and len(data) <= 1_000_000 else None

    def test(self, artifact, expected_hash, *, capture_ui=True):
        self._runtime_candidate = None
        self._crash_baseline = None
        self.facts = inspect_package(artifact, self.tools)
        if self.facts["sha256"] != expected_hash:
            raise ValueError("设备测试前候选哈希不符")
        self.serial = self.device.ensure(self.owner, self.api, self.progress, self.facts["native_abis"])
        # A named lab may be visible to another workbench. Never clear the
        # shared logcat buffer. Read its baseline only after this APK is
        # installed and verified, immediately before this launch.
        self.device.check(self.owner)
        def installed_sha():
            lines = bench_device.shell(self.serial, "pm", "path", self.facts["package"]).splitlines()
            if len(lines) != 1 or not re.fullmatch(r"package:/data/app/[\w./=+~-]+/base\.apk", lines[0]):
                raise ValueError("无法回读测试设备安装包")
            parts = bench_device.shell(self.serial, "sha256sum", "'" + lines[0][8:] +
                                       "'", timeout=120).split()
            if not parts or not re.fullmatch(r"[a-f0-9]{64}", parts[0]):
                raise ValueError("测试设备安装包哈希无效")
            return parts[0]

        def before_launch():
            self.device.check(self.owner)
            if installed_sha() != expected_hash:
                raise ValueError("设备安装包与当前候选哈希不符")
            self._crash_baseline = self._crash_buffer()

        result = self.device.install_run(artifact, self.facts, before_launch=before_launch)
        installed = None
        if result["install"]["exit"] == 0:
            installed = installed_sha()
            if installed != expected_hash:
                raise ValueError("设备安装包与当前候选哈希不符")
            self._runtime_candidate = installed
        self.steps = []
        launched = (result.get("launch") or {}).get("exit") == 0
        return {"api": self.api, "environment": "private-workbench-device",
                "install": result["install"], "launch": result.get("launch"),
                "installed_sha256": installed, "abis": result["abis"],
                "ui": self.observe() if installed and capture_ui else None,
                "verification": "install-and-launch" if installed and launched else "device-check-failed",
                "steps": self.steps}

    def tree(self):
        self.device.check(self.owner)
        path = "/data/local/tmp/lazarus-agent-ui.xml"
        bench_device.shell(self.serial, "rm", "-f", path)
        bench_device.shell(self.serial, "uiautomator", "dump", path, timeout=25)
        xml = bench_device.shell(self.serial, "cat", path)
        if len(xml) > 512*1024:
            raise ValueError("设备界面树过大")
        try:
            return ET.fromstring(xml)
        except ET.ParseError as exc:
            raise ValueError("设备返回的界面树无效") from exc

    def runtime_evidence(self):
        if not self.facts or not self.serial:
            raise ValueError("请先安装并测试当前 APK")
        self.device.check(self.owner)
        package = self.facts["package"]
        installed = None
        if self._runtime_candidate:
            try:
                lines = bench_device.shell(self.serial, "pm", "path", package).splitlines()
                if (len(lines) == 1 and
                        re.fullmatch(r"package:/data/app/[\w./=+~-]+/base\.apk", lines[0])):
                    parts = bench_device.shell(self.serial, "sha256sum",
                                               "'" + lines[0][8:] + "'", timeout=120).split()
                    if parts and re.fullmatch(r"[a-f0-9]{64}", parts[0]):
                        installed = parts[0]
            except (OSError, RuntimeError, subprocess.SubprocessError):
                pass
        current = self._crash_buffer()
        delta = (current[len(self._crash_baseline):]
                 if current is not None and self._crash_baseline is not None and
                 current.startswith(self._crash_baseline) else b"")
        text = delta.decode("utf-8", "replace")
        markers = list(re.finditer(r"FATAL EXCEPTION|Fatal signal\s+\d+", text))
        crashes = []
        for index, marker in enumerate(markers):
            end = markers[index + 1].start() if index + 1 < len(markers) else len(text)
            excerpt = text[marker.start():end]
            if (re.search(r"Process:\s*" + re.escape(package) +
                          r"(?:[:][\w.]+)?,\s*PID:\s*\d+", excerpt) or
                    re.search(r"pid:\s*\d+,[^\n]*>>>\s*" + re.escape(package) +
                              r"\s*<<<", excerpt) or
                    re.search(r"pid\s+\d+\s+\(" + re.escape(package) + r"\)", excerpt)):
                crashes.append(excerpt)
        # The running process may have useful non-crash errors. Only read its
        # currently live PID; historical crash PIDs never enter this fallback.
        try:
            live = bench_device.invoke([bench_device.ADB, "-s", self.serial,
                                        "shell", "pidof", package], 5)
        except (OSError, RuntimeError, subprocess.SubprocessError):
            live = None
        pids = (live.stdout.decode("ascii", "ignore").split()
                if live is not None and live.returncode == 0 else [])
        logs = []
        if not crashes:
            for pid in [pid for pid in pids if pid.isdigit()][-2:]:
                try:
                    part = bench_device.invoke([bench_device.ADB, "-s", self.serial,
                                                "logcat", "-d", "-v", "brief", "--pid",
                                                pid, "-t", "160"], 8)
                except (OSError, RuntimeError, subprocess.SubprocessError):
                    continue
                if part.returncode == 0:
                    logs.append(part.stdout.decode("utf-8", "replace")[-6000:])
        return {"package": package, "scope": "package-pids-only",
                "log": "\n".join(crashes)[-12000:] if crashes else "\n".join(logs)[-12000:],
                "candidate_sha256": self._runtime_candidate,
                "installed_sha256": installed,
                "fresh_crash_after_launch": bool(crashes) and installed == self._runtime_candidate,
                "note": "日志只来自本次启动后新增的同包崩溃或当前存活 PID；读取失败或缓冲区回卷时不推断崩溃。"}

    def capture_screen(self):
        """Capture the dedicated test device for a vision-capable model."""
        if not self.facts or not self.serial:
            raise ValueError("请先安装并测试当前 APK")
        self.device.check(self.owner)
        import cv2
        import numpy as np

        result = bench_device.invoke([bench_device.ADB, "-s", self.serial,
                                      "exec-out", "screencap", "-p"], 10)
        if result.returncode or not result.stdout.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("测试设备截图失败")
        frame = cv2.imdecode(np.frombuffer(result.stdout, dtype=np.uint8), cv2.IMREAD_COLOR)
        if frame is None or frame.ndim != 3:
            raise ValueError("测试设备截图无法解码")
        height, width = frame.shape[:2]
        if not 0 < width <= 8192 or not 0 < height <= 8192:
            raise ValueError("测试设备截图尺寸无效")
        scale = min(1, 1280 / max(width, height))
        if scale < 1:
            frame = cv2.resize(frame, (round(width * scale), round(height * scale)),
                               interpolation=cv2.INTER_AREA)
        ok, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 72])
        if not ok or len(encoded) > 2_000_000:
            raise ValueError("测试设备截图压缩失败或超过大小限制")
        return {"jpeg": encoded.tobytes(), "width": width, "height": height}

    def window_context(self):
        self.device.check(self.owner)
        windows = bench_device.shell(self.serial, "dumpsys", "window", "displays", timeout=12)
        markers = ("mCurrentFocus=", "mFocusedApp=", "mShowingLockscreen=", "mObscuringWindow=")
        return {"display_fields": [line.strip()[:280] for line in windows.splitlines()
                                  if line.strip().startswith(markers)][:12]}

    def observe(self):
        tree = self.tree()
        nodes = [{key: node.get(key, "")[:300] for key in
                  ("text", "content-desc", "resource-id", "class", "bounds", "clickable", "checked", "package")}
                 for node in tree.iter("node") if node.get("text") or node.get("resource-id") or node.get("clickable")=="true"]
        return {"nodes": nodes[:60], "truncated": len(nodes)>60}

    def action(self, action, text=""):
        if len(self.steps) >= 20:
            raise ValueError("本轮设备操作次数已达上限")
        self.device.check(self.owner)
        if action == "read":
            pass
        elif action == "cold_start":
            package = self.facts["package"]
            bench_device.shell(self.serial, "am", "force-stop", package)
            bench_device.shell(self.serial, "am", "start", "-W", "-n", package+"/"+self.facts["launcher"])
        elif action == "back":
            bench_device.shell(self.serial, "input", "keyevent", "4")
        elif action == "input_text" and isinstance(text, str) and re.fullmatch(r"[A-Za-z0-9_ .-]{1,100}", text):
            bench_device.shell(self.serial, "input", "text", text.replace(" ", "%s"))
        elif action == "tap_text" and isinstance(text, str) and 0<len(text)<=200:
            tree = self.tree()
            matches = [node for node in tree.iter("node") if text in
                       (node.get("text"), node.get("content-desc"), node.get("resource-id"))]
            if len(matches) != 1:
                raise ValueError("控件必须唯一匹配当前界面文本、描述或资源 ID")
            bounds = matches[0].get("bounds", "")
            if not re.fullmatch(r"\[\d+,\d+\]\[\d+,\d+\]", bounds):
                raise ValueError("控件位置无效")
            x1,y1,x2,y2 = map(int, re.findall(r"\d+", bounds))
            bench_device.shell(self.serial, "input", "tap", str((x1+x2)//2), str((y1+y2)//2))
        else:
            raise ValueError("设备操作或输入格式不受支持")
        time.sleep(.6)
        result = {"action": action, "text": text, "ui": self.observe()}
        self.steps.append(result)
        return result
