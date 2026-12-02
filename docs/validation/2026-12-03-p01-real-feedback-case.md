# 冻结评测中的一次真实模型反馈续修：P01

此案例来自 **v0.6.15 历史冻结批次 P1B**，不是当前 r9 桌面程序的新一轮模型试验。使用 DeepSeek Flash、Android 16 / API 36 x86_64 专用设备和团队自制的离线巡检单。输入 APK SHA-256 为 `08ed16b9f6a149bd8063bae99dd72aad200dafea7d3a0504af004187bde20deb`。目标是恢复安装并记住上次打开的南北路线，同时保留各路线原有说明。

## 设备反馈与续修链

1. 智能体列文件、搜索和读取 `RouteActivity.smali`，调用受限编辑工具。首次 `build_apk` 得到候选 `e0af32b5c60ba840c3ea58b59eb08f9aa7ae2ff73986cc1ab0b1ece7ac51289d`。`test_apk` 安装、启动后出现 Android 旧目标版本提示；关闭提示并冷启动，设备界面出现 **Field Route keeps stopping**。构建和安装成功并不等于功能成功。
2. 同一轨迹继续读取、搜索和修改 `RouteActivity.smali`，第二次 `build_apk` 得到 `849c1d09545c7b413f39df5dd9d0bf3c42a6a9a6f35496a6046a49848ed4ee97`。其差异加入 `SharedPreferences` 的 `active_route` 读取与保存，并在显示路线时保存当前选择。
3. 第二次 `test_apk` 后关闭系统提示，设备界面显示北线与原说明；点击南线后显示南线与原说明，冷启动后仍为南线；再点北线、冷启动，仍显示北线及原说明。独立验收记录为 `behavior-verified`。原包在同一 API 36 设备默认安装失败，错误为 `INSTALL_FAILED_DEPRECATED_SDK_VERSION`，目标 SDK 22 低于设备安装门槛 24。

## 可复核文件

原始记录在本机忽略目录 `build/f01-review/0615-P1B评审包 解压复测/P1B 前瞻复验/评测记录/P01-agent-1/`。`result.json` SHA-256 `d35272464d15cb1fcd62f254d31f675334b774ad662c88ab0622ca19ed5df5dc`，`agent-trace.json` 为 `bd7ddba0dd45e4d6ac2ef895760bb78c74ca719b78e5dcfdda8a9d6f2e53a8c8`，`acceptance.json` 为 `d1a0f40d5ae69403779c9f8019c2cf29f9ecf67c1e391b35bbcf1c58e48cbe27`，最终 `candidate.apk` 为上述第二候选哈希。公开仓库仅保留聚合结果 `docs/validation/f01-p1b/results.json`；模型原始轨迹、第三方或试验 APK 不随公开仓库发布。

## 结论边界

P01 的 Agent 三次重复中 **2/3** 通过，同模型一次构建对照 **1/1** 通过。此单次轨迹证明模型在收到设备失败反馈后能继续使用读取、编辑、构建和试验工具，完成一次功能修复；它不证明多轮智能体在 P01 或跨应用任务上优于一次构建。P1B 主案例整体 **2/3**，未达到预设的 **3/3** 门槛。当前 r9 EXE 的 Sensor Readout 离线模拟器复测另见 `2026-12-03-sensor-r9-same-exe.md`，不能与本历史模型轨迹合称同版端到端试验。
