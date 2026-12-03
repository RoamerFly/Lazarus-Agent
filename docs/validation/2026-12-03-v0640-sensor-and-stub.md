# v0.6.40 同版 APK 闭环：真实旧包与自有功能样本

2026-12-03，在 SHA-256 为 `2d53b0f782082acb936047ced1e0ecccd9712f401a93c5989b8a70f452cee69a` 的目录式 `Lazarus-Agent.exe` 上，以隔离存储运行。两轮开始时 ADB 均无已连接设备，使用项目专用 Android 16 / API 36 x86_64 模拟器；结束后 ADB 设备列表恢复为空。没有连接或改动用户手机，也没有调用真实模型。

## Sensor Readout 2.4：离线安装兼容

工作台导入 `old_apk/Sensor-Readout-2.4.apk`（SHA-256 `75b6eef24b1a236ca597396158d1e1089dc3879e65720c9d4703062639b80ed7`），依次运行原包、执行离线兼容修复、试装并导出。原包 `targetSdkVersion=17`，系统以 `INSTALL_FAILED_DEPRECATED_SDK_VERSION` 拒绝安装；导出包 `targetSdkVersion=24`，安装和启动退出码均为 0，焦点包名为 `de.onyxbits.sensorreadout`。导出 APK 为 190,542 字节，SHA-256 `ed4066829c8a14bd212b2d36142f1d9141fbb5748a09c8138ce6c28e69a277ba`；`apksigner verify` 确认 v1、v2、v3 签名。模拟器仍显示旧目标版本系统提示，工作台在启动时关闭该提示。

在新的模拟器会话中重装**同一导出 APK**，安装、启动均成功。设备截图显示传感器列表及进入 Goldfish 加速度计详情页；焦点为 `ReadoutActivity`、应用 PID 存在、该 PID 的范围内日志没有 `FATAL EXCEPTION` 或 `Fatal signal`。这只证明安装、页面进入和短时运行，不证明传感器读数精度、长时间稳定性或 ARM64 真机适配。隔离回执为 `build/f01-v0640-sensor-offline-exe/receipt.json`（SHA-256 `26461cf3dd47ea5b3e3eaf8e816ff69082b20eb16df484fe6f570f85c864b729`）和 `build/f01-v0640-sensor-functional/receipt.json`（SHA-256 `04c22a64345f4cb119029526ecc3ac80692e3c75ea24b558d1561d987240db86`）。列表与详情截图 SHA-256 分别为 `c83a341cbf3911b182c8714a10c7f1d4026cc3a1985bfc80ab39d0864647ff01`、`9bcb5e53fe90cff2be2985ae787da002571e9fc1ff7368d92632a9247055e5be`。

## 自有 Tea Timer：本地协议桩贯通对话工具链

`tools/verify_exe_agent_stub.py` 新增显式 EXE SHA-256 参数，保留旧冻结摘要作为默认值。本轮用同一 v0.6.40 EXE 和自有 Tea Timer 样本，脚本提供固定的本地 chat/completions 响应，依次调用 `read_text`、`replace_text`、`build_apk`、`test_apk`、`finish`。候选 APK SHA-256 为 `445caecb2f9c17a4b2f5176e0137ab0fcb74310a53224aa6e64377f2e0daa226`。Android 16 模拟器上的预设操作对照显示基线功能检查失败、候选两次点击后的中文计次提示均通过，验收状态 `behavior-verified`。回执 `build/f01-v0640-agent-stub/receipt.json` SHA-256 `b894873e602dd44ab30f31cba059469cc96d2088090e32241bb34b095de05e74`。

此项证明 EXE 的工具协议、构建和设备行为验收可以贯通；固定脚本**不是模型推理**，不能据此声称智能体自主理解任意需求。真实 DeepSeek Flash 截图反馈续修证据仍属于 v0.6.39。两轮原始 APK、截图、日志和回执均只在本机忽略的 `build/` 下，第三方 APK 不加入公开仓库或发布包。
