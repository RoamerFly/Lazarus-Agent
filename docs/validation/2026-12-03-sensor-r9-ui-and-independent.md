# 当前 EXE：界面按钮与独立模拟器复测

## 工作台界面操作

以 `dist/Lazarus-Agent.exe` SHA-256 `43f7422e33b336b34c4dc46b91e6324118089463de47e668f8711378055436e0` 启动独立本地工作台，模型配置为空。测试浏览器是无头 Edge，但页面的 HTML、JavaScript 与 API 均由**该 EXE 实际提供**。通过界面选 Android 16，上传 `old_apk/Sensor-Readout-2.4.apk`，点击“运行原包”后红色状态指出目标 SDK 太低，原包安装返回 `INSTALL_FAILED_DEPRECATED_SDK_VERSION`；再点击“修复并验证”，绿色状态指出修复包安装、启动通过，运行预览显示 Sensor Readout 列表。打开“版本与下载”并点击页面中的 APK 下载链接。整个流程没有页面脚本错误。

界面下载 APK 为本机 `交付/2026-12-03-Sensor-Readout-当前版复测/Sensor-Readout-2.4-Android16-界面导出.apk`，SHA-256 `b4b8315805815a0492c730bf5b11e7887178c50409b673b95f3a58732d8cf6b0`，与工作台导出状态及界面回执一致。`apksigner verify --verbose --print-certs` 报告签名验证通过，v1/v2/v3 为 true，证书 SHA-256 `b37a4425cdea460b680051c28f3d2db8cbd51e879372b27cb6224615672fd256`。这次使用新的隔离工作台存储，签名身份不同于本目录先前交付的后端 API 导出包；两者同包名不可直接互相覆盖安装。

## 独立功能页复测

用**界面下载的同一文件**在重新启动的 `ReviverBench36` API 36 x86_64 模拟器安装并启动，点第一项加速度传感器，关闭 Android 旧目标系统提示，前台进入 `de.onyxbits.sensorreadout.ReadoutActivity`。截图能看到图表、坐标轴、X/Y/Z 图例及采样率；进程存活，限定 PID 的日志未见 `FATAL EXCEPTION` 或 `Fatal signal`。模拟器和 EXE 工作台进程均在测试后正常清理。

## 回执与边界

复现脚本：`tools/run_r9_sensor_ui.ps1`、`tools/run_r9_sensor_ui.py`，以及支持指定 APK 和输出目录的 `tools/run_r9_sensor_functional.py`。本机原始回执、截图分别在忽略目录 `build/f01-r9-sensor-ui/`、`build/f01-r9-sensor-ui-functional/`，选取的界面失败/成功、功能页截图及 JSON 回执复制到上述交付目录。界面测试回执的 `page_errors=[]`、`candidate_install_exit=0`、`candidate_launch_exit=0`；独立功能页回执的 `scoped_crash=false`、`device_stopped=true`。清理回执 `forced_stop=false`、`listener_cleared=true`、`child_cleared=true`。

本轮验证的是 EXE 提供的真实前端在**无头 Edge** 的鼠标操作，尚未对原生 WebView 窗口做人工鼠标验收。该测试只使用离线安装兼容规则，不能据此声称任意自然语言需求由模型修好。模拟器的图表画面不证明 ARM64 真机传感器读数；等手机重新连接后再核对同一 APK。
