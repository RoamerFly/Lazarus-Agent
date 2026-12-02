# 智能体可见读取复用与同版桌面构建

## 变更与边界

智能体多轮调用 `read_text` 时，若某行段的完整结果仍在当前模型消息中、请求范围被原结果覆盖且文件 SHA-256 未变，返回已可见行段的引用，避免再次把相同正文送回模型。历史压缩、文件修改、行段未覆盖或原结果截断时仍正常读取。此机制适用于通用 APK 代码和资源，不包含应用专用规则。

以 `build/f01-r9-p01/trial/agent-trace.json` 的原始 9 次文本读取做**不调用模型的离线顺序回放**：假定所有先前工具结果持续可见，4 次可复用。这只是可见性条件下的上界；真实对话会压缩历史，因此不声称真实 token 节省量或反馈修复成功。原始付费试验的失败结果保留在 [限额试验报告](2026-12-03-p01-bounded-flash-probe.md)。

## 检查与同版程序

- `build/build-venv/Scripts/python.exe -m unittest discover -s tests -q`：240 项通过；测试客户端依赖记录于 `requirements-test.txt`。
- 当前 `dist/Lazarus-Agent.exe` SHA-256：`43f7422e33b336b34c4dc46b91e6324118089463de47e668f8711378055436e0`。本次源码改动后重新运行 `build_desktop.ps1` 构建。
- `tools/verify_portable_env.py`：1261 个环境文件与清单一致；去掉开发机 PATH 后 EXE 自检、内置 Java、ADB、Apktool 均通过。回执为本机 `build/f01-r9-portable-verification.json`。
- 受控桌面启动第二次回执 `build/f01-r9-desktop-smoke-2.json`：API、页面、原生窗口和 WebView2 初始化成功，关窗后服务日志记录退出，任务进程及端口清空，`forced_stop=false`。首次回执曾有 `forced_stop=true`，但进程及端口同样清空；复测用于消除退出方式的不确定性。该检查不等同于人工点击原生 WebView 页面。

此前 [Sensor Readout 离线模拟器完整流程](2026-12-03-sensor-ui-offline-r8.md) 由上一版 EXE 完成。新版 EXE 随后完成 [同版后端导入、修复、导出和独立模拟器功能复测](2026-12-03-sensor-r9-same-exe.md)，并追加 [同版 EXE 服务页面的按钮操作及界面导出包独立复测](2026-12-03-sensor-r9-ui-and-independent.md)。后者使用无头 Edge，不能当作原生 WebView 人工鼠标验收。下一步仍需完成真实模型反馈修复对照、Android 16 ARM64 真机复测、正式材料与提交回执。
