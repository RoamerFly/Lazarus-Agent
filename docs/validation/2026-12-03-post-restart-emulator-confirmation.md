# Android 16 模拟器重启后复核

2026-12-03。用户暂缓连接真机，要求先验证模拟器。本轮使用项目自带 SDK 和任务专用 `ReviverBench36`（API 36、x86_64）。`emulator.exe -accel-check` 返回 `WHPX(10.0.26300) is installed and usable`。起始与结束时 `adb devices -l` 均为空；每个 APK 分别冷启动模拟器、全新安装，测试结束后停止设备。未操作手机，未调用模型。

| 测试包 | APK SHA-256 | 安装与冷启动 | 详情页与进程 | 限定应用崩溃日志 |
| --- | --- | --- | --- | --- |
| v0.6.31 工作台导出的 Sensor Readout 2.4 | `66307c67b3c7ff9066a5ac1ec06a69e19fe82392b9f8ed0dd879c5f983f73a0a` | 退出码均为 0 | `ReadoutActivity` 在前台，PID `1872` | 未见 `FATAL EXCEPTION` 或 `Fatal signal` |
| 历史 Flash 截图反馈修复包 | `50bda66e12092eb0a0c8ac5e47a7c94fff5c046e5bc8b78c801ede81f5fc7711` | 退出码均为 0 | `ReadoutActivity` 在前台，PID `1913` | 未见 `FATAL EXCEPTION` 或 `Fatal signal` |

人工查看两份详情截图：均显示加速度图表、X/Y/Z 图例与采样率。Flash 包将采样率放在独立底栏，和图例分开。工作台普通修复包也能显示这些元素，但这轮不将它计作 Flash 的截图反馈成果。截图是单帧静态检查，不能证明曲线持续变化或真机传感器读数准确；此前的两帧变化判定见 [模拟器复测](2026-12-03-sensor-emulator-repeat.md)。

原始记录保存在本机忽略目录：

- `build/f01-r10-sensor-emulator-after-restart/receipt.json`，SHA-256 `567f6e756148caf11018fe75e3c2b1d00190b696f761ff4e76d15060735644f6`；详情截图 SHA-256 `475259c8ca2c63bad5c92d2f3587aa4607fcab3c4196c22d2f4db04a38717503`。
- `build/f01-r10-flash-feedback-emulator-after-restart/receipt.json`，SHA-256 `2394a46cff8650e54ab33e1743e5988c49806b811b9d8106f2709dc0210842f7`；详情截图 SHA-256 `6edc86aa7c4b44732a506337d7f0c6ad416293497a26c46af61459b3dea973b2`。

复现入口为 `tools/run_r9_sensor_functional.py`，通过 `F01_R9_FUNCTIONAL_APK` 指定上述包，并用 `F01_R9_FUNCTIONAL_OUT` 为每轮指定新的输出目录。当前结果不替代 Android 16 ARM64 真机安装、USB 预览和真实传感器验收。
