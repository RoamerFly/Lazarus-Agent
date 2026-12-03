# v0.6.39 发布版：Sensor Readout 离线兼容与独立模拟器复测

2026-12-03，在已发布的目录式 `Lazarus-Agent.exe` 上使用隔离工作台存储执行 `tools/verify_exe_sensor_offline.py --out build/f01-v0639-sensor-offline-exe`。EXE SHA-256 `8671905922741c80b4d06e318120a0cb24824c8a08e86aa19b631e47b35857b8`；输入旧包 `old_apk/Sensor-Readout-2.4.apk` SHA-256 `75b6eef24b1a236ca597396158d1e1089dc3879e65720c9d4703062639b80ed7`。启动前 ADB 没有连接设备；目标为项目专用 Android 16/API 36 x86_64 模拟器。隔离环境不配置模型地址和密钥，回执记录 **0 次真实模型调用**。

工作台按导入、运行原包、规则兼容修复、设备试装、导出顺序执行。原包默认安装退出码 1，系统报 `INSTALL_FAILED_DEPRECATED_SDK_VERSION`，目标 SDK 17 低于安装门槛 24；修复候选安装退出码 0，启动退出码 0，焦点包名为 `de.onyxbits.sensorreadout`。工作台导出的 APK 为 190,542 字节，SHA-256 `b531f886d14c8d3ebee79ee0b098175e2e9c08adb68331f14441ad42b751780e`，与任务记录中的导出哈希一致；`apksigner` 验证通过，v1/v2/v3 签名为真。

随后用 `tools/run_r9_sensor_functional.py` 在**新模拟器会话**中重装同一导出 APK。安装与启动通过，点击列表第一项后焦点为 `ReadoutActivity`，应用进程仍在，范围内 PID 日志未发现 `FATAL EXCEPTION` 或 `Fatal signal`。两张设备截图分别显示传感器列表及加速度详情页；它们只证明页面可见，不证明传感器真实读数准确或长时间动态运行。测试结束后专用模拟器停止，ADB 列表恢复为空。本轮没有在 Android 16 ARM64 真机复测，也没有运行模型对话功能改造。

本机证据保存在 Git 忽略的 `build/`：工作台回执 `f01-v0639-sensor-offline-exe/receipt.json` SHA-256 `dca15ac704090a1be70ceff628d54a15e64b8b9dda69e1a3762700afffa1e642`；独立复测回执 `f01-v0639-sensor-functional/receipt.json` SHA-256 `83be2546efa0615b8860fdd30e3e9cc14abdc32354f88f287b9109077f2acf06`；列表截图 SHA-256 `e190263b306315898c9635805fac482078241928d5816ada7ee5e33396d6b07f`；详情截图 SHA-256 `0e0c4c9b9befaa27fd352be03eac73e57f32ae8da06de637a6cb4df96383f2b0`。第三方 APK、截图和日志未加入公开仓库或发布包。

此轮是**离线安装兼容修复**，不能算真实模型自主解决功能需求。它补充证明 v0.6.39 同版 EXE 对一个真实旧应用完成原包失败重现、候选安装、页面进入和 APK 导出；[本版真实 Flash 截图反馈续修](2026-12-03-v0639-real-flash-feedback.md)则使用项目自有小样本验证模型工具链，两类证据不合并计成“第三方应用模型修复成功”。
