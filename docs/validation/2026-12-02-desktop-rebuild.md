# 2026-12-02 Windows 候选重建与便携自检

当前应用实现提交：`a2485b5`。使用项目 `build/build-venv` 的 Python 3.10 和锁定的 `onnxruntime==1.17.3` 运行 PyInstaller 重新生成 `dist/Lazarus-Agent.exe`；便携环境清单未变，随后重新做完整便携校验。构建日志在 `build/f01-rebuild-2026-12-02.log`。此前已给 `build_desktop.ps1` 添加 UTF-8 BOM，使其能被 Windows PowerShell 5.1 解析。当前通用导航工具支持代码/资源目录搜索，且设备工具仅在对应构建、安装阶段提供；没有 Sensor Readout 专用修复分支。

| 项目 | 结果 |
|---|---|
| `dist/Lazarus-Agent.exe` SHA-256 | `2f2a4a85c9aebb31065a848f83791b65ff19a7200fd309a0531ea2680b9bbfb6` |
| `dist/env/manifest.json` SHA-256 | `bc37f0957faf49e4a972d4eeb3cb0053cf0a4b8b785d382729f990657e590f52` |
| 单元测试 | 231 项通过；1 条预期的重复 ZIP 条目警告；JUnit XML SHA-256 `258fe8b5e7a4b9bc4da6fa353fceb9d4247a48b8be842dc6b5141d25939b28fd` |
| EXE 受控 `--self-test` | 退出码 0，16 个 Agent 工具含 `list_methods`；回执 SHA-256 `d84cd510b3fd8fe62b1b278ebd2fcb4b1d9cb3d9ecbc3056950c340d5c06acf0` |
| 便携环境验证 | 剔除开发机 PATH 后，1261 个文件哈希、内置 Java/ADB/Apktool 及 WebView2 检查通过；回执写入本次 EXE 哈希，SHA-256 `02049f7e8db3deefb52c6b5b061214b0f8dd4ddb0fa4a5bf38af945545504b42` |

原始本机回执在 `build/f01-exe-selftest-2026-12-02.json`、`build/f01-portable-verification-2026-12-02.json` 与 `build/f01-pytest-2026-12-02.xml`；候选压缩包收录这些回执。`--self-test` 不启动桌面窗口，未触发先前的 ONNX 弹窗。便携验证模拟了剔除开发环境变量的运行，仍需在另一台真正空环境 Windows 电脑复核；它也不证明目标 ARM64 手机的运行结果。

当前 EXE 是本地候选，旧安装器与 11 月演示视频不能作为该版本的同版证据。用户同意稍后连接真机；本次先保留 API 36 x86_64 模拟器的 [Sensor Readout 复测](2026-12-02-sensor-flash-vision-loop.md) 与 [同源失败试验](2026-12-02-matched-feedback-v3.md)，不把后者算作修复成功。

主机重启后，便携模拟器加速检查通过；同一 Sensor Readout 候选又独立完成一次安装、启动和截图验收，见[重启后模拟器复测](2026-12-02-sensor-emulator-reboot-repeat.md)。这是对现成候选的设备复测，并非当前 EXE 界面全流程回放。
