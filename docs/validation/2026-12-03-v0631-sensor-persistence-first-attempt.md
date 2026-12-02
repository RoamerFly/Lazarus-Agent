# v0.6.31 Sensor Readout 记忆功能首轮试验：安装门槛决策失败

按[预先冻结协议](../science-superpowers/preregistrations/2026-12-03-f01-v0631-sensor-persistence.md)，从空闲 ADB、同版 EXE、同一第三方原包开始。Android 16 / API 36 x86_64 专用模拟器冷启动；用户的 USB 真机未连接，也未操作。原包按默认策略全新安装时返回 `INSTALL_FAILED_DEPRECATED_SDK_VERSION`，原包 target SDK 为 17，系统要求至少 24。

工作台本来把 `try-installation-floor-repair` 与 `report-limit` 列为可选动作，但已配置的真实 `deepseek-flash` 在读取清单、设备与 APK 结构后选择了 `report-limit`。它的理由把“target SDK 太低”与“安装门槛修复”错误地区分开，因此没有构建离线兼容候选，也没有进入“记住上次传感器”功能修改阶段。首轮只有 **2 次真实 Flash 响应、1,820 tokens**；候选、独立功能验收与可下载 APK 均无。此结果计为失败，不追认为功能成功。

原始回执位于本机忽略目录 `build/f01-v0631-sensor-persistence-flash/receipt.json`，SHA-256 `71ac71f02a7db404dcdbaf9ee33084281868507d47b08be994346448c020e3fe`；工作台原始 state 与模型工具选择保留在同目录的隔离存储。试验结束后项目专用模拟器已停止，`adb devices -l` 为空。没有公开第三方 APK、凭据或原始用户资料。

工程原因是 `model_advisor.advise` 在已经掌握系统明确安装错误、且本地安全规则正好适用时，仍把这一步交给模型自由选择。修复方式是对**系统已证实的安装门槛错误**优先执行现有本地规则，把模型调用留给后续复杂功能修改；其他错误仍按原有模型诊断。这项修复需要新 EXE 和新协议重新验证，不能用源码测试替代本轮发布版的失败记录。
