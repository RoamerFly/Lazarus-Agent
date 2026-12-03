# v0.6.46：模型中断后保留签名草稿

## 触发依据

在 v0.6.45 正式 EXE 的一次受控 DeepSeek Flash 试验中，自有“离线路线单”原包 SHA-256 为 `ac4b1d55ccc5aa27b07b88f4b7b028fcf1027e802760b1d45317f927c8a27d35`。模型使用通用文件和构建工具，6 次真实响应累计服务报告 42,588 tokens，修复了南线数组越界，却把南北提示文案顺序调反。工作台导出签名候选 SHA-256 `fa2d14d591d39a101ce23bb613ca78d5a83cd0582408cf599b267bfd76fc4e91`；Android 16 x86_64 独立验收安装和启动通过，第 2 步 `Check the valve position` 失败，报告为 `incomplete`。本机回执 `build/f01-exe-runtime-flash-0645-once/receipt.json` SHA-256 `29df322b1ecc5b6aa3ecd26536bcbf3266874920fb88c5039295f922f5f42d6e`。

将失败步骤作为普通用户反馈发回同一工作台任务，模型再次使用通用文件工具检查和修改候选 APK，6 次真实响应累计服务报告 26,693 tokens。它把两条提示文案恢复为所需顺序并调用 `build_apk` 成功；随后本次实验设置的调用次数上限拒绝继续请求。旧版工作台只保留可续修轨迹，没有提供下载。回执 `build/f01-exe-runtime-flash-0645-feedback/receipt.json` SHA-256 `dae621a2a0978badf3f869474dbd107322e9cf8df8342976bac73a35b7beae7a`。两轮合计 12 次真实响应、69,281 个服务报告 tokens；到此停止真实模型调用。

`tools/replay_signed_trace.py` 将第二轮模型的哈希匹配编辑轨迹应用到第一轮候选，**不调用模型**，重建签名 APK SHA-256 `3834e6d97ed47db68fe52e20da1a724e71c44aea30d5a2ccafdc1450e543da7c`。独立 Android 16 x86_64 模拟器重新安装后，南北路线、两次点击和冷启动共 12/12 步通过，应用范围日志未见新的 `FATAL EXCEPTION`；APK 通过 v2、v3 签名验证。本机回放和验收回执 SHA-256 分别为 `2be27d7dc8d535bfd7124ef5d96629df9ac301a6f976c12dc90d8a494897feee`、`44a8d824e23bba1ec89f8af5b4f018a670b8b6d45e9611bc18d9f4994c09beb4`。可试 APK 位于本机忽略目录 `artifacts/verified/离线路线单-Android16-Flash反馈离线回放.apk`；该 APK 是**模型编辑的离线重建结果**，不是 v0.6.45 EXE 的直接下载产物。

## 通用产品修复与验证

`feature_agent.run` 现在只在模型接口错误发生时检查当前修改已有成功签名构建、构建修订与工作区相同、文件 SHA-256 与签名报告相同，才把它作为 `needs_input` 签名草稿发布。模型错误后新增未构建的编辑或哈希不符时仍只保留可续修轨迹，不发布 APK。草稿必须经工作台独立验收，界面不把它称为完成修复。对应单元测试覆盖当前构建与过期构建两种情况。

v0.6.46 目录式 EXE SHA-256 `b127df67aa7307352bc63d5d30a7667191572f804d55e1412c0dd8d5982c59e9`。本地脚本化模型端点在 `build_apk` 成功后故意返回错误：EXE 发布可下载签名草稿 SHA-256 `7a5e195c29df9304c7d706dd579b625dd3728d7f97f406974e972d1d8aef7659`，标为 `model-interrupted-draft`；继续修复后发布候选 SHA-256 `0f46e9503992dcf2c0b80c2d68a5e6c7760e79db403d58d8d75f375407b78f0d`。两者分别通过 Android 16 x86_64 的 12/12 步独立验收。此验证真实模型调用为零；本机回执 SHA-256 `7add3664cd01f19ff5e0860b82809b945dfbda013d1ad75ca919cb95c05ae954`。

Python 3.10 回归 278 项通过，日志 SHA-256 `879c76b73a60824fb70aecfda3dd313b0945fe5380ea25c9101496ce6e76ca36`。受控桌面启动请求系统保留端口 60847 后自动改用 50428；API、窗口、WebView2 就绪，自然关闭后清理进程与端口；回执 SHA-256 `7b9079e71117be3fe79c95486ac3f191af21159a8072aca7e0af9d3e4c169eae`。

公开 Windows ZIP 为 638,011,975 字节，SHA-256 `6977c2f3e155f57bcab2d53346f277326dd90da253201df0b173b716e162dd10`，702 个清单文件。隔离解压自检确认版本 0.6.46、固定 WebView2 与服务可用，未借用宿主 Android SDK 或 Java；首次组件准备仍要求用户确认条款。回执 SHA-256 `62868e7619a0d0a96cf9929aa7f400c1b7b2e641e260cb3e07ac9b6ad3df5d13`。未在另一台空环境 Windows 上实际下载 Android 组件，也未在 ARM64 真机验证。

## 公开发布核对

[v0.6.46 RC1 发布页](https://github.com/RoamerFly/Lazarus-Agent/releases/tag/f01-2026-12-03-v0.6.46-rc1)的标签指向源码提交 `8b203dbca7e1c6a2348ae1f4c33af25db0729059`。GitHub API 返回 [Windows ZIP](https://github.com/RoamerFly/Lazarus-Agent/releases/download/f01-2026-12-03-v0.6.46-rc1/Lazarus-Agent-windows-x64-online-v0.6.46.zip)资产 ID `825935688`、状态 `uploaded`，远端大小与 SHA-256 与本机一致。[自有可试 APK](https://github.com/RoamerFly/Lazarus-Agent/releases/download/f01-2026-12-03-v0.6.46-rc1/Lazarus-Agent-field-route-Android16-Flash-feedback-replay.apk)资产 ID `825960964`、状态 `uploaded`；从公开地址重新下载后为 12,689 字节，SHA-256 `3834e6d97ed47db68fe52e20da1a724e71c44aea30d5a2ccafdc1450e543da7c`，v2、v3 签名验证通过。大体积 ZIP 未再完整重下载，其公开资产摘要由 GitHub API 核对，本机原 ZIP 已完成隔离解压验收。GitHub 预发布不等于赛事平台提交回执。
