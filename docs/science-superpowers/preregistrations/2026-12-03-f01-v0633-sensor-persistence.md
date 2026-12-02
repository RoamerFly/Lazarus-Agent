# v0.6.33 Sensor Readout 功能修改：上下文修正后单次试验

2026-12-03。v0.6.32 在 Android 16 x86_64 模拟器完成兼容修复，但真实 Flash 反复读取 `OverviewActivity` 与 `ReadoutActivity`，12 次响应、68,772 tokens 后没有编辑或构建，见[失败报告](../../validation/2026-12-03-v0632-sensor-persistence-emulator.md)。本次是**通用智能体代码变更后的新版本**，不得覆盖前两轮失败记录。

新代码只调整通用机制：尚未编辑且在阅读 smali 方法时，历史压缩阈值从 12 KB 提至 36 KB；当前对话中可见、内容未变的方法重复读取返回短引用；隔离进程通过 `REVIVER_AGENT_MODEL_TOKEN_CAP` 告知智能体本轮真实限额，且在约 35% 与 60% 用量处提示收敛。没有 Sensor Readout 专属修改脚本或预置方法答案。完整 Python 测试 249 项通过，受控打包自检退出 0，报告 SHA-256 `921ce77046c9beb0924e23128e5a71ad2f574d06e11baf3d2cf1d3ffbc76175f`。

冻结 EXE `dist/Lazarus-Agent.exe` v0.6.33，SHA-256 `83f0f60eb49b306a40955a1176f322eb0be9a2bfd715756c244bd03e41b68d06`；原包 `old_apk/Sensor-Readout-2.4.apk` SHA-256 `75b6eef24b1a236ca597396158d1e1089dc3879e65720c9d4703062639b80ed7`。设备仍为项目专用 Android 16 / API 36 x86_64 模拟器。调用前 ADB 必须无设备，结束后停止模拟器。测试脚本为 `tools/verify_exe_sensor_persistence_flash.py`，原始资料只写入忽略目录 `build/f01-v0633-sensor-persistence-flash/`；API Key 只从本机文件读取，不写 Git。

**输入和验收保持与 v0.6.32 完全一致**：先在同一工作台任务用通用离线规则修复安装门槛，要求这一阶段真实模型调用为零；再指定该 V1，发送原文“Sensor Readout 里，我打开传感器详情后，退出应用再次打开会回到列表。请记住上次查看的传感器，冷启动时直接回到同一详情；如果该传感器已不存在则留在列表。其他传感器查看功能保持可用。”独立验收固定为点击 `Goldfish 3-axis Accelerometer`、观察详情 `RESTART`、强制结束并冷启动、再次观察 `RESTART`。模型最多 12 次响应，供应商返回累计达到 65,000 tokens 前拒绝下次调用；最后一次可略超。只做这一轮，不扩大额度或择优重跑。

成功须同时有模型修改与构建、候选哈希一致、基线冷启动功能失败、候选安装启动及四步验收通过。若没有候选、只是兼容修复、仅能启动或模型额度耗尽，记为失败。模拟器结果不能代替 ARM64 真机或其他旧软件的功能证明。
