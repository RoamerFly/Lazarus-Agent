# v0.6.32 Sensor Readout 记忆功能：修复安装决策后的新协议

2026-12-03。[v0.6.31 预注册试验](2026-12-03-f01-v0631-sensor-persistence.md)的真实结果是模型误选 `report-limit`，导致功能改造阶段未开始；完整失败记录见[首轮报告](../../validation/2026-12-03-v0631-sensor-persistence-first-attempt.md)。本轮是**工程代码变更后的新版本试验**，不能覆盖或删除首轮失败。新版本的 `model_advisor` 对系统明确返回 `INSTALL_FAILED_DEPRECATED_SDK_VERSION` 且现有安装门槛规则被允许的情况，直接选择该安全规则；其它情况仍按原有模型决策。相关 12 项测试已通过。

冻结 EXE：`dist/Lazarus-Agent.exe` v0.6.32，SHA-256 `03427d5092d1168ec1917dba31ff6183a5b52870c7859762f25b8c687c385082`；受控 `--self-test` 退出 0，报告在忽略目录 `build/f01-v0632-self-test.json`。原包仍为 `old_apk/Sensor-Readout-2.4.apk` SHA-256 `75b6eef24b1a236ca597396158d1e1089dc3879e65720c9d4703062639b80ed7`。只用项目专用 Android 16 / API 36 x86_64 模拟器，不操作 USB 真机。使用 `tools/verify_exe_sensor_persistence_flash.py`，原始数据写入全新忽略目录 `build/f01-v0632-sensor-persistence-flash/`。

与前一协议相同的自然语言需求和四步验收保持不变：打开 `Goldfish 3-axis Accelerometer`，详情页有 `RESTART`；强制结束并冷启动后仍有 `RESTART`。先在同一工作台任务对原包执行通用离线修复，要求此阶段 Flash 响应数为零；随后指定其版本号，向真实 `deepseek-flash` 非思考模式发送功能需求。转发器最多接受 12 次响应、供应商返回累计 65,000 tokens，达到上限前停止下一次调用；不重试择优。

成功条件与首轮相同：旧版基线功能失败、模型生成且下载新 APK、设备安装与启动成功、独立四步功能验收全通过、候选下载哈希与工作台一致。候选未生成、只完成构建、只完成启动或基线已满足都不能记为成功。留存工具轨迹和失败信息，第三方 APK、API Key、完整试验存储不公开。
