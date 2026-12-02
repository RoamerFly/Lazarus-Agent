# Sensor Readout：重启后 Android 16 模拟器复测

2026-12-03，参赛人暂缓连接真机，要求先做模拟器验证。开始时 `adb devices -l` 为空；便携 SDK 的 `emulator.exe -accel-check` 返回 `WHPX(10.0.26300) is installed and usable`。两次测试均冷启动任务专用 `ReviverBench36`，结束后关闭。未操作手机，也未调用模型。

## 历史 Flash 截图反馈修复包

输入为此前由 Flash 根据 Sensor Readout 页面反馈生成的 `artifacts/verified/Sensor-Readout-2.4-Flash工作台反馈修复-Android16模拟器.apk`，SHA-256 `50bda66e12092eb0a0c8ac5e47a7c94fff5c046e5bc8b78c801ede81f5fc7711`。本次只独立重装和复测，未重新生成该包。

- API 36 / x86_64；安装、冷启动、进入加速度详情页和三张截图退出码均为 0；读取的 crash 缓冲区为空。
- 独立 OCR 与图像规则四项均通过：首次候选和规则对照仍不满足布局要求，Flash 修复版的 X/Y/Z 图例与采样率可见且间隔 52 像素，两帧蓝色曲线差异为 741 像素。人工查看第二帧，与判断一致。
- 原始设备回执：`build/f01-p1c-static/fresh-emulator-2026-12-03-feedback-device-receipt.json`，SHA-256 `a7879d8ea32b4b63056321038e3a0c6cbb1edef4a2b1da1443f2a10955a23944`；图像判定：同目录 `fresh-emulator-2026-12-03-feedback-visual.json`，SHA-256 `d83d34ccfcad9589206605b35f0a81a982343de7be3eda2730cef4ee98c59a9e`；第二帧截图 SHA-256 `8feed3c852c273e2562ac6536187888c1fcf5da360401d12a536f9f88e736319`。这些原件位于本机忽略目录。

复现命令：

```powershell
E:/A-Environment/Python/Python310/python.exe build/f01-p1c-static/probe_draft_device.py `
  --apk artifacts/verified/Sensor-Readout-2.4-Flash工作台反馈修复-Android16模拟器.apk `
  --prefix fresh-emulator-2026-12-03-feedback

E:/A-Environment/Python/Python310/python.exe tools/evaluate_sensor_visual.py `
  --first-round build/f01-p1c-static/flash-first-candidate-feedback.png `
  --rule-control build/f01-p1c-static/floor-emulator-large-detail.png `
  --repaired-first build/f01-p1c-static/fresh-emulator-2026-12-03-feedback-detail-1.png `
  --repaired-second build/f01-p1c-static/fresh-emulator-2026-12-03-feedback-detail-2.png `
  --report build/f01-p1c-static/fresh-emulator-2026-12-03-feedback-visual.json
```

## 当前 Windows 程序界面导出的 APK

当前 `dist/Lazarus-Agent.exe` SHA-256 `43f7422e33b336b34c4dc46b91e6324118089463de47e668f8711378055436e0`。此前从该版界面导出的录屏同包 APK 位于 `交付/2026-12-03-Sensor-Readout-当前版复测/Sensor-Readout-2.4-Android16-录屏同包.apk`，SHA-256 `c2b9661b27fd8b458e8d5c828680c39459a47719cd97bd989460372c4852ff3b`。这次没有重新点击工作台导入与修复，仅从已导出的文件独立验证设备行为。

- API 36 / x86_64；全新安装成功、冷启动成功、点击后前台为 `de.onyxbits.sensorreadout/.ReadoutActivity`，有存活进程，限定进程日志没有 `FATAL EXCEPTION` 或 `Fatal signal`。
- 列表页与详情页截图成功，人工查看详情页可见加速度图表、X/Y/Z 图例和采样率。该包不是上述 Flash 布局修复包，不将它计入截图反馈修复的通过数。
- 本机独立回执 `build/f01-r9-sensor-functional-2026-12-03-repeat/receipt.json` SHA-256 `b87a6c9058762e8052f5c3aa81931420e50c1a402613c92c728d82b0e9fe5850`；详情截图 SHA-256 `b5cde9bc883c6e4d3a9ea37221090774621b8f43e059867170acf141f08e2c25`。模拟器已关闭。

复现命令：

```powershell
$env:F01_R9_FUNCTIONAL_APK='E:\Agent\projects\电科网信杯\main_project\交付\2026-12-03-Sensor-Readout-当前版复测\Sensor-Readout-2.4-Android16-录屏同包.apk'
$env:F01_R9_FUNCTIONAL_OUT='E:\Agent\projects\电科网信杯\main_project\build\f01-r9-sensor-functional-2026-12-03-repeat'
E:/A-Environment/Python/Python310/python.exe tools/run_r9_sensor_functional.py
```

这证明两个不同来源的候选包在 API 36 x86_64 上的相应可见行为；模拟器的曲线变化不证明真实传感器读数正确。Android 16 ARM64 真机安装、USB 预览和真实传感器表现仍须手机重新连接后检验。
