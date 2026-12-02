# v0.6.31 Flash 反馈草稿恢复与独立验收

## 冻结试验及中断点

在上一轮 20,000 token 限额试验之后，保持相同的发布版 EXE、自有茶水计时器和 Android 16 / API 36 x86_64 模拟器，另起一轮限额 30,000 的真实 `deepseek-flash` 试验。第一轮仍由本地协议桩生成失败候选及实际设备截图；第二轮由真实模型根据截图继续修复。冻结源码提交为 `e43f002bdd0086bdb996d1a376aa7cd8095da3e4`，EXE SHA-256 为 `968b3855183f13d6fb90c77d558bef52603a0de727dd92cd29fd9a3c129df456`。

真实模型共返回 7 次、32,164 个供应商 token。第二轮工具轨迹依次包括搜索、列文件、读取资源与点击方法、将 `active_message` 改为“第%1$d次计时已启动”、回编、`test_apk` 和 `device_action`。回编 SHA-256 为 `c6b541d2f6541d312148265cebb95741df8d314f34fc12b56fecc523d2d2b500`；设备安装成功、启动成功，点击后设备 UI 返回“第1次计时已启动”。随后验证代理误以为经过上下文压缩的每次模型请求都必须再次携带原始截图，导致该试验中断。没有从这一轮直接发布 APK，不能记为自主模型端到端成功。原始回执 SHA-256 为 `700449c44c5fd55d3291f8b9fbd128c6181d2eed4cb4a8ada902b07b7bffc6d8`，模型工具轨迹 SHA-256 为 `34dfc144ea258fcefaafdaa5402e0f93e5db83ff6e6a08191f08aa05df5e76ce`。

验证代理现已改为：首次反馈请求必须含实际截图；后续请求即使压缩早期上下文，也沿用首次校验过的截图哈希。使用本地合成对话验证了截图位置变化和压缩后继续请求的情况。本次没有第三次真实模型试验。

## 从真实模型草稿恢复

工作台保留了上述失败轮次的 `last_feature_draft`，其源 APK 为第一轮失败候选 SHA-256 `07b76f5af4b58dac87da50012a3f7d5ffef84ee5b4230c3d05898e08439970f3`。运行 `tools/recover_exe_flash_draft.py`，由同版发布 EXE 安全回放真实模型的 `replace_text` 修改并自动回编；本地协议桩只调用一次 `finish`，不再使用模型 token。随后由工作台的独立验收器安装并执行：点击“开始计时”、观察“第1次计时已启动”、再次点击、观察“第2次计时已启动”。

| 证据 | 结果 |
|---|---|
| 恢复后候选 APK SHA-256 | `7b04eac9483f1c0ec9afcc74467cacd7bfeceaf64fbba68ec740bfd53b14a234` |
| 源 APK SHA-256 | 与第一轮失败候选一致 |
| 独立验收 | `behavior-verified`；安装、启动、功能四步均通过；原版功能对照失败 |
| 字节一致性 | 候选下载、已验收下载、安装记录 SHA-256 一致 |
| APK 签名 | 随包 `apksigner.jar verify --verbose` 返回 `Verifies`，v1/v2/v3 有效 |
| 恢复回执 SHA-256 | `4ac0073c9578a5bad216c920612d8cf6477c98e778febf8ff7ffab9a7279a4ce` |

本地 APK 位于 `build/f01-exe-feedback-flash-v0631-cap30/recovered-candidate.apk`，回执为同目录 `recovery-receipt.json`。这是“真实 Flash 选定和测试修改 + 本地固定收尾恢复”的可运行产物，**不是**完整自主模型续修通过，也未在 ARM64 真机验证。恢复程序固定核对 EXE、首轮候选、截图和草稿哈希；结果文件已存在时拒绝覆盖。后续若做端到端模型试验，应在相同截图压缩规则下独立冻结新轮次、记录最终发布 APK 与验收，不借本轮恢复结果替代。
