# v0.6.46 正式 EXE：Sensor Readout 离线兼容与独立功能页复测

## 输入与工作台

受测程序为 `dist/Lazarus-Agent.exe`，SHA-256 `b127df67aa7307352bc63d5d30a7667191572f804d55e1412c0dd8d5982c59e9`。输入 `old_apk/Sensor-Readout-2.4.apk` SHA-256 `75b6eef24b1a236ca597396158d1e1089dc3879e65720c9d4703062639b80ed7`。使用新建的隔离工作台存储与独立端口，模型配置为空，真实模型调用为 **0**。脚本 `tools/verify_exe_sensor_offline.py` 调用正式 EXE 提供的工作台 API，依次导入、运行原包、离线修复、安装启动并导出 APK。

原包在 Android 16 / API 36 x86_64 专用模拟器的系统默认安装策略下返回 `INSTALL_FAILED_DEPRECATED_SDK_VERSION`。工作台生成的修复包安装和启动均返回退出码 0，前台包名为 `de.onyxbits.sensorreadout`。导出 APK 为 190,542 字节，SHA-256 `33bd93f98f6570a6c5b18c312949259517f8ee0cbf8c2b87bd9d9f3771acce5e`。`apksigner verify` 通过，v1/v2/v3 签名为 true；签名证书 SHA-256 `91de0e1d041022e4f0c37f2762049def2e5ebc537df3bed5b9edb024981223c4`。

## 独立安装与设备行为

用**同一导出文件**在重置的专用模拟器重新安装。`pm path` 找到唯一 `base.apk`，设备端 `sha256sum` 为 `33bd93f98f6570a6c5b18c312949259517f8ee0cbf8c2b87bd9d9f3771acce5e`，与导出字节一致。安装和启动成功；列表页显示多种模拟传感器。点击加速度项后，前台进入 `de.onyxbits.sensorreadout.ReadoutActivity`，截图可见图表、坐标轴、X/Y/Z 图例及采样率。限定应用 PID 的日志未见 `FATAL EXCEPTION` 或 `Fatal signal`。测试后专用模拟器已停止，ADB 无残留设备。

本机原始回执在 Git 忽略的 `build/f01-v0646-sensor-offline/receipt.json` 和 `build/f01-v0646-sensor-functional-hash/receipt.json`，两张设备截图在后一目录。本机试用 APK 与对应回执、截图复制到 `交付/2026-12-03-Sensor-Readout-v0646/`，不进入 GitHub Release 或源码仓库，因为输入是第三方 APK。

## 证据边界

这次使用正式 EXE 的**实际后端 API**，没有从原生 WebView 鼠标点击完成界面流程。它证明同版程序的离线安装门槛修复、导出字节一致性和 Android 16 x86_64 模拟器详情页可打开；不证明任意自然语言需求可由模型修复，也不证明 ARM64 真机传感器读数或长期运行稳定性。签名与旧原包不同，已有安装和业务数据不能假定可以直接覆盖升级。
