# v0.6.38 真实 Flash 草稿续修与自动收尾

本轮使用已发布的同一 `Lazarus-Agent.exe`，SHA-256 `fbff97cf112622dd58fba81c675c123e52de75b58aea5749bfc1310e360eddbe`。试验协议先以中文提交 `4d73a63` 冻结，入口为 `tools/verify_exe_real_flash_draft_v0638.py`。输入是上一轮真实 DeepSeek Flash 写出的 Sensor Readout 两处 smali 草稿，草稿 `agent-trace.json` SHA-256 为 `985a3b06f75fe97b68f65ec464b0f280e761fcfe26af2e2a0683322791f5321f`，本轮严格校验来源、两处差异及同一个 V1 基线。未把密钥、APK 或私有轨迹推送仓库。

模型限制为 DeepSeek Flash、最多 3 次响应、20,000 tokens 的本地中继上限，工作台自身上限为 10,000 tokens；中继强制非思考模式。实际只发生 **1 次真实 API 响应、3,632 tokens**（输入 3,487、输出 145），模型读取了两个方法，没有再次编辑或主动调用 `finish`。已有草稿在模型调用前由工作台自动回编；根据下一次请求的预估预算，工作台执行 `automatic-draft` 收尾。因此结果是“真实模型完成两处修改，跨轮恢复后工作台自动构建并验收”，**不是**“本轮模型自主完成全部工具步骤”。

本机 `build/f01-v0638-sensor-real-flash-budget-continuation/receipt.json` SHA-256 为 `0ff36956a8d8213b923777a5c0bca55e5dd9fea0432e2ebe962b4602789ec584`；新轮 `agent-trace.json` SHA-256 为 `d14259b81e848375ff18c21bf6c24894686150aa479b73a5c9270ba3d230e731`。新轮的文件差异与上一轮真实草稿完全一致，构建 1 次。工作台下载候选 APK SHA-256 `618dcc152a88d7d9f4ce6133610cf9fdf1c966689e82ef1ec4cf557914f4eb9a`，文件大小 186,442 字节；它与此前本地协议桩轮的 APK 字节哈希不同，两轮不能混称同一文件。

独立 Android 16/API 36 x86_64 模拟器验收状态为 `behavior-verified`：原 V1 基线执行同一四步，在冷启动后返回列表；本轮候选四步全部通过。步骤是点开 Goldfish 3-axis Accelerometer、观察 RESTART、冷启动、再次观察 RESTART。此结果证明指定模拟器行为和自动收尾的工程交付；没有验证目标传感器从系统中消失后的回退、传感器排序变化、真实读数或 Android 16 ARM64 真机。

复跑前提：已冻结同一 EXE、原草稿、专用 Android 16 x86_64 环境、无其他 ADB 设备、可用的 Flash 密钥文件。命令：`python tools/verify_exe_real_flash_draft_v0638.py --key-file <本机私有路径>`。脚本拒绝复用已有输出目录，且不会把密钥写入回执。第三方 APK 与私有回执仅保存在 Git 忽略的本机目录；正式 F01 申报 PDF 在本轮之前已冻结，尚未包含此补测结果。
