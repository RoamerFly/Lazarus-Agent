# 2026-12-02 Windows 候选重建与便携自检

应用实现提交：`9730d22`。使用 Python 3.10、锁定的 `onnxruntime==1.17.3` 和项目 `build_desktop.ps1` 生成 `dist/Lazarus-Agent.exe`。发现旧版 Windows PowerShell 5.1 将无 BOM 脚本中的中文误解析，已给脚本添加 UTF-8 BOM 并用 5.1 解析器复核；实际构建使用 PowerShell 7。新增导航工具为通用单文件搜索与 smali 方法目录，没有 Sensor Readout 专用分支。

| 项目 | 结果 |
|---|---|
| `dist/Lazarus-Agent.exe` SHA-256 | `c172110f3d4c023bc56c90ec09c9e1aedd402d76927a2c0b18788e7929fdf2b8` |
| `dist/env/manifest.json` SHA-256 | `bc37f0957faf49e4a972d4eeb3cb0053cf0a4b8b785d382729f990657e590f52` |
| 单元测试 | 229 项通过；1 条预期的重复 ZIP 条目警告 |
| EXE 受控 `--self-test` | 退出码 0，16 个 Agent 工具含 `list_methods`；回执 SHA-256 `d84cd510b3fd8fe62b1b278ebd2fcb4b1d9cb3d9ecbc3056950c340d5c06acf0` |
| 便携环境验证 | 剔除开发机 PATH 后，1261 个文件哈希、内置 Java/ADB/Apktool 及 WebView2 检查通过；回执 SHA-256 `6f64a30038ee117af09553527097ccde89fe75e056d4e3cfe84dda191fc5b1ad` |

原始本机回执在 `build/f01-exe-selftest-2026-12-02.json` 和 `build/f01-portable-verification-2026-12-02.json`；候选压缩包收录两份回执。`--self-test` 不启动桌面窗口，不会触发先前的 ONNX 弹窗。便携验证模拟了剔除开发环境变量的运行，仍需在另一台真正空环境 Windows 电脑复核；它也不证明目标 ARM64 手机的运行结果。

当前 EXE 是本地候选，旧安装器与 11 月演示视频不能作为该版本的同版证据。用户同意稍后连接真机；本次先保留 API 36 x86_64 模拟器的 [Sensor Readout 复测](2026-12-02-sensor-flash-vision-loop.md) 与 [同源失败对照](2026-12-02-matched-feedback-v2.md)，不把后者算作修复成功。
