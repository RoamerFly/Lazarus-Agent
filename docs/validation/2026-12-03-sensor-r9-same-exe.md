# 当前 EXE：Sensor Readout 工作台与 Android 16 模拟器复测

## 输入与工作台结果

受测桌面程序 `dist/Lazarus-Agent.exe` SHA-256 `43f7422e33b336b34c4dc46b91e6324118089463de47e668f8711378055436e0`，输入 `old_apk/Sensor-Readout-2.4.apk` SHA-256 `75b6eef24b1a236ca597396158d1e1089dc3879e65720c9d4703062639b80ed7`。隔离存储、独立端口运行该 EXE，通过其实际本地工作台 API 完成导入、原包运行、离线修复、Android 16 / API 36 x86_64 模拟器安装启动及导出。模型配置为空，**本次没有模型调用**。

原包安装返回 `INSTALL_FAILED_DEPRECATED_SDK_VERSION`；修复包安装退出 0、启动退出 0、前台窗口包名为 `de.onyxbits.sensorreadout`。工作台导出的 APK 为本机 `交付/2026-12-03-Sensor-Readout-当前版复测/Sensor-Readout-2.4-Android16-当前版工作台修复.apk`，190,542 字节，SHA-256 `aa939343490f6f5f5766ada383985a6ebfd0cecdce275eb978dd254223cb4846`，与工作台导出回执一致。`apksigner verify` 退出 0，v1/v2/v3 签名验证通过；原包的两项 `META-INF` 元数据触发未受签名保护警告，但该包在隔离模拟器中正常安装。原始回执位于本机 `build/f01-r9-sensor-workbench/`，复现脚本为 `tools/run_r9_sensor_api.ps1` 与 `tools/run_r9_sensor_api.py`。

## 独立重新安装与功能页

使用**同一导出 APK**在重置的 `ReviverBench36` 专用模拟器中重新安装，安装前检查目标包不存在。安装启动通过，列表截图可见传感器项目；点击第一项后关闭 Android 旧目标版本系统提示，前台进入 `de.onyxbits.sensorreadout.ReadoutActivity`，进程仍在，限定该 PID 的日志未见 `FATAL EXCEPTION` 或 `Fatal signal`。详情截图可见加速度图表、坐标轴、X/Y/Z 图例及采样率。原始回执和截图在本机 `build/f01-r9-sensor-functional/`，两张截图与回执也复制到上述交付目录；复现脚本为 `tools/run_r9_sensor_functional.py`。测试结束时专用模拟器已停止，ADB 无残留设备。

## 证据边界

这次操作的是当前 EXE 的**实际后端 API**，没有重走浏览器按钮或原生 WebView 点击，因此只证明后端完整流程及同包独立功能页访问。模拟器图表不等于真机传感器读数；Android 16 ARM64 真机仍待连接复核。离线安装门槛修复也不等于任意自然语言需求或运行中错误都能由模型自动解决。参赛用的同版交互演示和正式申报模板仍需补齐。

后续已在同版 EXE 服务的页面完成无头 Edge 按钮操作，并对**界面导出的另一份 APK**做独立功能页复测，见 [界面与独立模拟器记录](2026-12-03-sensor-r9-ui-and-independent.md)。该后续验收不改变本节 API 试验的范围和 APK 哈希。

两次验证使用了各自隔离的工作台存储，因此签名身份不同：前一版交付包证书 SHA-256 为 `f9389ad9eff6703632e1cdf0f08c74e81beadc794a77eea01ce95021824578ef`，本版为 `7207ae55afb6ee29fd2f3979cb3bf0855630d2cffde1a68bc2466390438b8132`。当前实现的签名密钥按工作台数据存储持久化；同一数据存储内的后续候选可复用密钥，但跨隔离存储的这两份同包名 APK 不能直接互相覆盖安装。真机若已安装前一版，先备份该应用数据并由用户决定是否卸载旧版；工作台不会为解决签名冲突自动卸载。
