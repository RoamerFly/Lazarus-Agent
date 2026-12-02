# Sensor Readout：Flash 反馈修复包的 Android 16 模拟器复测

2026-12-03。在用户暂缓连接 USB 真机后，冷启动任务专用 `ReviverBench36`，复测此前由真实 DeepSeek Flash 在工作台反馈链中发布的同一 APK。此轮**不调用模型、不修改 APK、不重新生成候选**。历史模型过程见[真实视觉反馈续修](2026-12-02-sensor-flash-vision-loop.md)，当前 v0.6.31 EXE 的离线导入与修复流程见[同版 Windows 记录](2026-12-03-public-windows-v0.6.31.md)；两条来源不能合并为当前 EXE 的一次完整模型对话试验。

测试包 `artifacts/verified/Sensor-Readout-2.4-Flash工作台反馈修复-Android16模拟器.apk`，SHA-256 `50bda66e12092eb0a0c8ac5e47a7c94fff5c046e5bc8b78c801ede81f5fc7711`。测试设备 API 36、`x86_64`，临时设置 1260×2800、480 dpi。安装、冷启动、点击首页加速度条目均退出 0；前台为 `ReadoutActivity`，崩溃缓冲区为空。测试后已重置显示参数并停止任务模拟器。

两张详情页截图由独立脚本核查。首轮 Flash 候选的图表底部文本不可识别；规则对照中的图例与采样率重叠 63 像素；反馈修复包的 X/Y/Z 图例和 `Samplerate` 均可识别，纵向间隔 **52 像素**。两帧图表区域有 **719 个蓝色像素变化**。四项预设断言全部通过。人工查看第二帧，也能看到图例和采样率分开显示。模拟器画面变化不能证明真实手机传感器数值正确。

本机原始证据保存在被忽略的 `build/f01-p1c-static/`：

| 证据 | SHA-256 |
| --- | --- |
| `fresh-emulator-2026-12-03-v0631-repeat-device-receipt.json` | `deb1736809ec034dd099e2a7a6e616a9bd8b66b4f6b8074d61ad272a17c3ddd4` |
| `fresh-emulator-2026-12-03-v0631-repeat-detail-1.png` | `8f53acc7c53047977811d8343d01bad66dd3a21338072ad9f3135fb6c37780e6` |
| `fresh-emulator-2026-12-03-v0631-repeat-detail-2.png` | `fae7eefe5122f0d97ccaab6fbd49b648307837643936fa6c0ea8438e1faafdfd` |
| `fresh-emulator-2026-12-03-v0631-repeat-visual.json` | `b7877839b1cf1f4b523bc44f56cb593e4921d0f4020d910724c5b381b2e50580` |

复跑命令：

```powershell
python build/f01-p1c-static/probe_draft_device.py `
  --apk artifacts/verified/Sensor-Readout-2.4-Flash工作台反馈修复-Android16模拟器.apk `
  --prefix fresh-emulator-2026-12-03-v0631-repeat

E:/A-Environment/Python/Python310/python.exe tools/evaluate_sensor_visual.py `
  --first-round build/f01-p1c-static/flash-first-candidate-feedback.png `
  --rule-control build/f01-p1c-static/floor-emulator-large-detail.png `
  --repaired-first build/f01-p1c-static/fresh-emulator-2026-12-03-v0631-repeat-detail-1.png `
  --repaired-second build/f01-p1c-static/fresh-emulator-2026-12-03-v0631-repeat-detail-2.png `
  --report build/f01-p1c-static/fresh-emulator-2026-12-03-v0631-repeat-visual.json
```

脚本和截图依赖本机已下载的 Android SDK、JRE、RapidOCR、OpenCV 与 NumPy。下一项设备验收是在用户重新连接并授权 Android 16 ARM64 真机后，对**同一哈希** APK 检查安装、页面、真实读数与崩溃日志；本记录只证明模拟器范围。
