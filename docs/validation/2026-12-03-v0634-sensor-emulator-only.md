# v0.6.34 Sensor Readout：Android 16 模拟器复核

用户暂缓连接真机，先在项目专用 `ReviverBench36`（Android 16 / API 36、x86_64）验证。测试前 `adb devices -l` 为空，`emulator.exe -accel-check` 返回 WHPX 可用；两段验证分别冷启动模拟器，测试后均停止设备。未调用真实模型，未操作 USB 手机。

## 当前 EXE 的离线兼容流程

当前 `dist/Lazarus-Agent.exe` v0.6.34 SHA-256 为 `bae7a546e0e6ec99b158f3c0eaa83ba4460cdeca64118271e339bd55be1e3a90`。用 `tools/verify_exe_sensor_offline.py` 在隔离工作台导入 `old_apk/Sensor-Readout-2.4.apk`（SHA-256 `75b6eef24b1a236ca597396158d1e1089dc3879e65720c9d4703062639b80ed7`），执行“原包”与“修复”并导出 APK。原包安装返回 `INSTALL_FAILED_DEPRECATED_SDK_VERSION`：系统至少要求 target SDK 24，原包为 17。修复包安装和冷启动退出码均为 0，前台包名为 `de.onyxbits.sensorreadout`。导出 APK SHA-256 `546de4e65e6c00edc3ff3511e796ad859fb572744ad33cce1018828e60df6b74`，大小 190,542 字节。

用 `tools/run_r9_sensor_functional.py` 在**第二个全新模拟器会话**独立安装该导出包：安装与冷启动退出码均为 0；点击首页加速度条目后前台为 `ReadoutActivity`、PID `1843`，按该进程限定的日志没有 `FATAL EXCEPTION` 或 `Fatal signal`。人工查看详情截图，图表、X/Y/Z 图例和采样率可见。此包只做离线安装兼容修复，**没有“记住上次传感器”功能，也不是本轮模型功能修改成果**。

可供后续手机试装的同一哈希 APK 已复制到本机忽略目录 `交付/2026-12-03-Sensor-Readout-当前版复测/Sensor-Readout-2.4-Android16-v0.6.34-离线修复.apk`，复制前后 SHA-256 一致；尚未在真机验收。本机原始回执在 `build/f01-v0634-sensor-offline-emulator/receipt.json`（SHA-256 `d277d11b0edf5526f4b090ee3e944da3e936af89b275b27ab968a7ef70fd10fa`）和 `build/f01-v0634-sensor-independent-functional/receipt.json`（SHA-256 `223c235f8da5ba10cddc6774f1662f950af12fcfb79c1364e9b1da9715829706`）；独立详情截图 SHA-256 `f254ab7cf46f77f369d86d2ba0e2b304346a390121fd3683bcd48fdbaa1a9106`。

## 历史 Flash 截图反馈修复包复测

对**同一份历史 APK** `artifacts/verified/Sensor-Readout-2.4-Flash工作台反馈修复-Android16模拟器.apk`（SHA-256 `50bda66e12092eb0a0c8ac5e47a7c94fff5c046e5bc8b78c801ede81f5fc7711`）再次全新安装、启动并截取两帧详情。安装和启动退出码为 0，崩溃缓冲区为空。`tools/evaluate_sensor_visual.py` 用预先保存的首轮候选与规则对照截图比较，四项断言全部通过：首轮候选布局不通过、规则对照布局不通过、反馈包布局通过、反馈包两帧图表有变化。OCR 检测到图例与采样率间隔 53 像素；两帧蓝色像素差异为 742。人工查看第二帧，图例与采样率分开。

这份历史 Flash 包没有由 v0.6.34 本轮重新生成；当前版的真实 Flash “记住上次传感器”试验仍失败，见[模型试验记录](2026-12-03-v0633-flash-and-v0634-feedback.md)。模拟器结果也不能证明 ARM64 真机的传感器读数准确。

原始设备回执 `build/f01-p1c-static/v0634-emulator-feedback-repeat-device-receipt.json` SHA-256 `db982d73c5c2f7fef9fcdd10266b7b2cce09d50e9a2fdaa215b419e3`，两帧截图分别为 `1e7a59f9379e39d4736a3dc1136fc0f019432dd5d753af41b864171ea6f61237`、`8feda712784e246a98417b1bbb359827d023d6d816c559a586ab1721c496c790`；视觉报告 `build/f01-p1c-static/v0634-emulator-feedback-repeat-visual.json` SHA-256 `4f733e2a46eb0847b7fc49cb86906574ac4eb86dee4edc0a52722a8822228805`。报告仅在本机忽略目录，未上传 APK 或截图。

复现命令（各输出目录需是新的）：

```powershell
python tools/verify_exe_sensor_offline.py --out build/f01-v0634-sensor-offline-emulator
$env:F01_R9_FUNCTIONAL_APK = 'E:\Agent\projects\电科网信杯\main_project\build\f01-v0634-sensor-offline-emulator\exported.apk'
$env:F01_R9_FUNCTIONAL_OUT = 'E:\Agent\projects\电科网信杯\main_project\build\f01-v0634-sensor-independent-functional'
python tools/run_r9_sensor_functional.py
python build/f01-p1c-static/probe_draft_device.py --apk 'artifacts/verified/Sensor-Readout-2.4-Flash工作台反馈修复-Android16模拟器.apk' --prefix v0634-emulator-feedback-repeat
E:/A-Environment/Python/Python310/python.exe tools/evaluate_sensor_visual.py --first-round build/f01-p1c-static/flash-first-candidate-feedback.png --rule-control build/f01-p1c-static/floor-emulator-large-detail.png --repaired-first build/f01-p1c-static/v0634-emulator-feedback-repeat-detail-1.png --repaired-second build/f01-p1c-static/v0634-emulator-feedback-repeat-detail-2.png --report build/f01-p1c-static/v0634-emulator-feedback-repeat-visual.json
```

手机连接后还需用上述同一哈希的历史 Flash 包和当前离线修复包分别做 Android 16 ARM64 安装、页面和真实传感器验收；不能用本轮模拟器证据替代。
