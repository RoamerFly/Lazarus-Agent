# 2026-12-02 Android 16 模拟器复测 r3

手机尚未重新连接。本轮在 Windows 重启后，使用工作台随附的 Android SDK、API 36 x86_64 系统镜像和项目专用 `ReviverBench36` 模拟器，复测同一个 Sensor Readout 2.4 反馈修复候选。`emulator.exe -accel-check` 返回 `WHPX(10.0.26300) is installed and usable`。候选 APK SHA-256 为 `50bda66e12092eb0a0c8ac5e47a7c94fff5c046e5bc8b78c801ede81f5fc7711`；没有重新调用模型或生成新 APK。

通过 `build/f01-p1c-static/probe_draft_device.py` 冷启动并在独立模拟器中安装 APK。设备返回 API 36、`x86_64`；安装与 `OverviewActivity` 冷启动退出码均为 0。点击加速度条目后，前台为 `ReadoutActivity`，两张详情页截图成功，崩溃缓冲区为空。脚本退出后模拟器与 ADB 设备列表均已清空。

独立图像脚本 `tools/evaluate_sensor_visual.py` 的四项判定全部通过：首轮候选布局失败、规则对照布局失败、反馈修复版布局通过、反馈修复版图表更新。第二帧中 X/Y/Z 图例与 `Samplerate: 1/100 ms` 均可辨认，二者间距 52 像素；两帧蓝色轨迹变化 720 像素。人工查看第二帧与脚本结果一致。

| 本机忽略目录中的证据 | SHA-256 |
|---|---|
| `build/f01-p1c-static/fresh-emulator-2026-12-02-r3-device-receipt.json` | `6d4ce1aa9e0a6f18efdd386d19c951f0e4c3b6c3f516d5d5271673e4b76bf9d6` |
| `build/f01-p1c-static/fresh-emulator-2026-12-02-r3-visual.json` | `e5806fca07745f865695ae4d26cca7d37117e98197dc78cf4a5f1b8b26a15481` |
| `build/f01-p1c-static/fresh-emulator-2026-12-02-r3-detail-1.png` | `7f1bb3c18f35741fb79c7d7710d64db8236499f1c8186fb5dd424f7e53f1a35e` |
| `build/f01-p1c-static/fresh-emulator-2026-12-02-r3-detail-2.png` | `5e22c5e62a3827942e5e041aa4a1a2a60f170542b07c0d8f6750b6ae9562265f` |

复现命令：

```powershell
python build/f01-p1c-static/probe_draft_device.py `
  --apk artifacts/verified/Sensor-Readout-2.4-Flash工作台反馈修复-Android16模拟器.apk `
  --prefix fresh-emulator-2026-12-02-r3

E:/A-Environment/Python/Python310/python.exe tools/evaluate_sensor_visual.py `
  --first-round build/f01-p1c-static/flash-first-candidate-feedback.png `
  --rule-control build/f01-p1c-static/floor-emulator-large-detail.png `
  --repaired-first build/f01-p1c-static/fresh-emulator-2026-12-02-r3-detail-1.png `
  --repaired-second build/f01-p1c-static/fresh-emulator-2026-12-02-r3-detail-2.png `
  --report build/f01-p1c-static/fresh-emulator-2026-12-02-r3-visual.json
```

这次证明候选在 API 36 x86_64 模拟器可安装、启动并显示指定详情页。它不证明 ARM64 真机可安装、真实传感器数据正确或当前桌面 EXE 的完整图形交互。真机重连后仍需单独验证。
