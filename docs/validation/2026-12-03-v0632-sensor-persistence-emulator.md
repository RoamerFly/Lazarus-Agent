# v0.6.32 Sensor Readout：模拟器兼容通过，记忆功能试验失败

2026-12-03。按[新版本预注册协议](../science-superpowers/preregistrations/2026-12-03-f01-v0632-sensor-persistence.md)，从无 ADB 设备启动任务专用 Android 16 / API 36 x86_64 模拟器，只用一次真实 `deepseek-flash` 功能修改试验。没有连接或操作 USB 真机。受测 EXE SHA-256 `03427d5092d1168ec1917dba31ff6183a5b52870c7859762f25b8c687c385082`；受测原包 SHA-256 `75b6eef24b1a236ca597396158d1e1089dc3879e65720c9d4703062639b80ed7`。

## 兼容修复与独立设备复测

原包的默认安装被 `INSTALL_FAILED_DEPRECATED_SDK_VERSION` 拒绝。新版本对这个有确定证据的安装门槛问题直接执行本地规则，此阶段 **0 次 Flash 响应**。工作台同一任务生成 V1，导出 APK SHA-256 `9c7c36a1eef6952dd6d5511b8f73fd4ca94854726df695e9e3b4134f3d2ecf22`。随后用 `tools/run_r9_sensor_functional.py` 在新冷启动的专用模拟器上独立全新安装：安装和冷启动退出码均为 0；点击加速度条目后前台是 `ReadoutActivity`，PID `1861`，按该进程限定的日志未见 `FATAL EXCEPTION` 或 `Fatal signal`。人工查看详情截图：加速度图、X/Y/Z 图例和 `Samplerate: 1/100 ms` 可见。单帧画面不证明真实传感器值准确或长期稳定。

独立设备回执 `build/f01-v0632-sensor-functional/receipt.json` SHA-256 `83378d5aa6be5ddfcd5fcf012b2c16a9e8d3c59da001792005507bceb2cf76c6`；详情截图 SHA-256 `c2b34c1fff0870bf75db901d58b34205ca6aff4fe917e46558395f7b48c2f2a5`。本机可继续手机测试的**兼容修复包**位于 `交付/2026-12-03-Sensor-Readout-当前版复测/Sensor-Readout-2.4-Android16-v0.6.32-离线修复.apk`，复制后哈希一致。此包**没有“记住上次传感器”功能**。

## 真实模型功能修改结果

同一任务指定 V1 后，对话请求记住上次打开的传感器；独立验收预设为“点击加速度 → 详情出现 `RESTART` → 强制结束后冷启动 → 再次出现 `RESTART`”。Flash 共返回 12 次、供应商报告累计 68,772 tokens；该上限按调用前检查，最后一轮使累计值超过 65,000 的前置阈值。工具记录为 2 次文件列举、1 次文本检索、2 次文本读取、2 次方法列举、9 次方法读取；其中多次重复读取 `OverviewActivity` 和 `ReadoutActivity` 的相同方法。**没有编辑、构建、候选 APK 或独立功能验收**，下一次模型请求被冻结预算拒绝。本轮功能结论为失败，不能把离线兼容 APK 说成智能体完成功能改造。

原始模型回执 `build/f01-v0632-sensor-persistence-flash/receipt.json` SHA-256 `319e8b96c7469d1000793faa4ba5f2e7b8773a85ef48b5bd76fb235c4e240c54`；工具轨迹 SHA-256 `0075194d89196411a100a4a3a42e21663dd11ad7cd3252223d434e6645e4435e`，均在忽略目录。试验停止后 `adb devices -l` 为空。

## Windows 同版候选

v0.6.32 EXE 受控 `--self-test` 退出 0，报告 SHA-256 `95a2afab7d93359c31cce6aaffa442199b6e340ad894f441c1f1a712109f9d3a`。本机公开版 ZIP `交付/2026-12-03-当前版候选/Lazarus-Agent-windows-x64-online-v0.6.32.zip` 为 624,129,434 字节、SHA-256 `d952bc123acf1f03bdc4e993c49e63bace6316fd0b8edf1c42324eb9df5d0734`。262 个文件逐项复核；隔离解压后自检退出 0、版本为 0.6.32，未借用开发机 SDK/Java，固定版 WebView2 在包内。验证回执 SHA-256 `53bd891673cefbe62be4537f7d7e56818c278de3ae3a9363345b0e1ac11f1c18`。本轮只生成**本地候选**，尚未上传新 GitHub Release，旧 v0.6.31 公开发布仍是现行公开下载入口。新 Windows 主机和 ARM64 真机未验收。

下一阶段应先缩减重复方法读取造成的上下文开销，并让模型看到接近限额的剩余预算；完成受控工具桩复测后，再预注册新的真实模型轮次。不能修改本轮记录或声称未经测试的功能成功。
