# Android 16 模拟器：Sensor Readout 工作台离线修复与功能复测

## 输入与改动

- 输入：`old_apk/Sensor-Readout-2.4.apk`，SHA-256 `75b6eef24b1a236ca597396158d1e1089dc3879e65720c9d4703062639b80ed7`。
- 当前桌面程序：`dist/Lazarus-Agent.exe`，SHA-256 `29193f982b16b4da0d59e6d70e72b3640dadec87eb470e9b490821fe64a615f1`。
- 原包 targetSdk 17，在 API 36 的默认安装策略下返回 `INSTALL_FAILED_DEPRECATED_SDK_VERSION`。离线兼容规则生成候选后，系统显示 `DeprecatedTargetSdkVersionDialog`，此前的启动检测把该系统提示误判为应用未进入前台。
- 工作台现在仅对这个已确认的旧版系统提示发送返回键，然后再次读取前台窗口；其他权限或错误弹窗不会自动关闭。后台更新检查只在“关于与更新”按钮标记，不会在用户操作过程中弹出模态窗口。

## 同版完整流程

使用最终 EXE 的本地服务，在隔离的 headless Edge 中操作真实工作台页面：选择 Android 16、导入原包、运行原包、执行“修复并验证”、查看预览并下载候选。原包失败时页面显示红色；修复包安装成功、目标窗口进入前台后显示绿色，预览显示传感器列表。后台更新检查没有弹窗。原始回执为 `build/f01-r8-ui-flow/receipt.json`，两张关键截图在 `交付/2026-12-03-Sensor-Readout-模拟器验证/`。

导出文件 `交付/2026-12-03-Sensor-Readout-模拟器验证/Sensor-Readout-2.4-Android16-工作台修复.apk`，SHA-256 `b9732872df3e54678b31336fc91609f5279d8f1d13a52db6976b6e4296d36540`，190,542 字节。该值与工作台报告的设备安装文件哈希、浏览器下载文件哈希一致。`apksigner verify` 退出 0，v1/v2/v3 签名验证通过。

使用**同一导出 APK**重置 `ReviverBench36` 专用模拟器，重新安装、启动，点击第一项加速度传感器。旧版系统提示在新页面再次出现，关闭后进入 `ReadoutActivity`，截图显示坐标轴、X/Y/Z 图例、采样率及曲线；应用进程仍存活，限定的 `AndroidRuntime`/`libc` 崩溃日志为空。回执为 `build/f01-r8-functional-probe-v2/receipt.json`，截图为 `交付/2026-12-03-Sensor-Readout-模拟器验证/03-传感器功能页.png`。模拟器产生的曲线不能证明真机传感器读数正确。

## 工程检查与边界

- Python 测试 239 项通过，Node 界面逻辑测试 13 项通过；Python 回执 `build/f01-pytest-2026-12-03-r8.xml`。
- EXE 无窗口自检退出 0；便携检查验证 1,261 个环境文件、Java/ADB/Apktool 与剔除开发机 PATH 后的自检，回执 `build/f01-portable-verification-2026-12-03-r8.json`。
- 原生窗口、WebView2 初始化、关闭后进程和端口清理通过，回执 `build/f01-r8-desktop-smoke.json`。本轮实际点击由 headless Edge 执行，未单独人工点击原生 WebView。
- Playwright/Edge 在完成 APK 下载后的浏览器驱动退出阶段抛出 `InvalidStateError`，所以 `build/f01-r8-ui-flow/receipt.json` 带有该错误；导出文件、工作台截图及后续独立模拟器安装复测均已核对。不能把这份回执称为无异常的自动化测试。
- 本次未调用模型。验证的是通用离线安装门槛修复与基本页面访问；未证明任意 APK 或任意自然语言功能需求都能自动修好。Android 16 ARM64 真机和真实传感器读数待手机重连后复测。

第三方原包、修复 APK 和设备截图只保存在本机交付目录，不加入公开源码包。模拟器与桌面任务结束后无残留 ADB 设备或 Lazarus-Agent 进程。

## 同版基础流程演示视频

`交付/2026-12-03-Sensor-Readout-模拟器验证/Sensor-Readout-Android16-基础流程演示.mp4` 将本次实际工作台和模拟器截图按导入、原包安装失败、候选导出、重新安装、加速度详情页顺序编排。它是**截图演示**，不是实时录屏或模型修复记录；字幕明确限定为 API 36 x86_64 模拟器的离线基础修复，真机读数待复核。

视频为 60 秒、1920×1080、H.264 25 fps、AAC，969,221 字节，SHA-256 `f44b422acdd081c06bd1463a30ec244d03c91388fa05cfbcfe98657454784c63`。同目录 `.json` 回执记录 EXE、APK、五张来源截图和视频哈希。生成脚本为 `tools/make_f01_r8_baseline_video.py`；随机抽取第 3、27、51 秒画面复核了字幕留白、工作台交付状态和加速度页。它可用于解释已完成的基础流程，不能替代后续智能体自然语言对照实验与最终参赛演示。
