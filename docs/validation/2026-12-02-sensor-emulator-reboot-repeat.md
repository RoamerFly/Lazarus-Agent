# Sensor Readout：主机重启后的模拟器复测

2026-12-02，按参赛人要求，在手机暂未重新连接时先用模拟器验证。运行前 `adb devices -l` 无设备；便携 SDK 的 `emulator.exe -accel-check` 返回 `WHPX(10.0.26300) is installed and usable`。冷启动任务专用 `ReviverBench36`，脚本结束时已关闭该模拟器。未操作手机。

复测包为此前由工作台生成并下载的 `artifacts/verified/Sensor-Readout-2.4-Flash工作台反馈修复-Android16模拟器.apk`，SHA-256 `50bda66e12092eb0a0c8ac5e47a7c94fff5c046e5bc8b78c801ede81f5fc7711`。此次从该现成候选独立做 ADB 安装和界面检查，**没有重新调用模型，也没有在这次复测中生成新 APK**。当前 Windows EXE SHA-256 为 `2f2a4a85c9aebb31065a848f83791b65ff19a7200fd309a0531ea2680b9bbfb6`；这次设备脚本未通过 EXE 界面调用，因此不把它写成 EXE 端到端操作证据。

| 检查项 | 结果 |
|---|---|
| 设备 | Android 16 / API 36，`x86_64`，`emulator-5578` |
| 安装、冷启动、进入详情页、两次截图 | 退出码均为 0；前台为 `de.onyxbits.sensorreadout/.ReadoutActivity` |
| 崩溃缓冲区 | 本次读取为空 |
| 截图文字 | X/Y/Z 图例与 `Samplerate: 1/100 ms` 均可见；图例和采样率纵向相隔 52 像素 |
| 两帧图表 | 蓝色轨迹像素变化 719；独立验收四项均通过 |

本机原始设备回执 `build/f01-p1c-static/fresh-emulator-2026-12-02-repeat-device-receipt.json` SHA-256 `1f00ac666ea737355597c67fa4580db1e29eff9b16bc6cb25273b84a7af05c20`；截图判定 `build/f01-p1c-static/fresh-emulator-2026-12-02-repeat-visual.json` SHA-256 `d86d6767f266a2fc45f932768f2cf3fd72b76f76352105187227636729399dca`。详情页第二帧 `build/f01-p1c-static/fresh-emulator-2026-12-02-repeat-detail-2.png` SHA-256 `24f63f9839674f5522d4baf8ef476a374ef8ce399e886499f4daeac9bfe28f69`，已人工查看。回执与截图位于本机忽略目录，不进入公开源码仓库。

复现方式：

```powershell
E:/A-Environment/Python/Python310/python.exe build/f01-p1c-static/probe_draft_device.py `
  --apk artifacts/verified/Sensor-Readout-2.4-Flash工作台反馈修复-Android16模拟器.apk `
  --prefix fresh-emulator-2026-12-02-repeat

E:/A-Environment/Python/Python310/python.exe tools/evaluate_sensor_visual.py `
  --first-round build/f01-p1c-static/flash-first-candidate-feedback.png `
  --rule-control build/f01-p1c-static/floor-emulator-large-detail.png `
  --repaired-first build/f01-p1c-static/fresh-emulator-2026-12-02-repeat-detail-1.png `
  --repaired-second build/f01-p1c-static/fresh-emulator-2026-12-02-repeat-detail-2.png `
  --report build/f01-p1c-static/fresh-emulator-2026-12-02-repeat-visual.json
```

该结果证明候选在 API 36 x86_64 模拟器上可启动并显示目标界面；图表像素变化不等于真实传感器读数正确。Android 16 ARM64 真机、USB 预览与传感器功能待手机重连后复核。
