# v0.6.45：正式 EXE 的签名草稿续修

## 修正

v0.6.44 发布签名草稿后，默认反馈来源变为该草稿 APK，同时把以原 APK 为来源的编辑轨迹交给续修器回放。两者来源哈希不同，续修会拒绝恢复。v0.6.45 在选择“继续修复”时按草稿记录的 `source_sha256` 找回原始 APK、历史版本或上一轮候选，再回放已核对的编辑轨迹。若所选基础与轨迹不符，不把轨迹交给续修器；草稿基础文件缺失时明确拒绝，避免从错误版本继续修改。

## 正式程序验收

用自有 `field-route-crash.apk` 和本地脚本化 Chat Completions 端点驱动目录式 `dist/Lazarus-Agent.exe`，调用正式工作台导入、对话、下载、继续修复 API。脚本入口为 `tools/verify_exe_runtime_draft_stub.py`，本次 **真实模型调用 0 次**。本地模型桩只检验调用协议与工具链，不能证明模型能自主定位任意故障；故障定位能力的真实 Flash 试验见 [v0.6.44 记录](2026-12-03-v0644-runtime-crash-draft.md)。

| 阶段 | 结果 |
| --- | --- |
| 输入 | 自有样本 SHA-256 `ac4b1d55ccc5aa27b07b88f4b7b028fcf1027e802760b1d45317f927c8a27d35`，Android 16 / API 36 |
| 第一轮 | 工具调用 `read_text → replace_text → build_apk → finish needs_input`；签名草稿可下载，下载 SHA-256 `ac58a69aa52c57af6e5ebbe8281959273284f7972a2fca05b98e5a1094af2957` |
| 草稿独立验收 | 原包功能失败；草稿安装、启动、南北路线、冷启动共 12/12 步通过；工作台保留谨慎的草稿标签 |
| 第二轮 | 通过 `reuse_feedback` 找回原 APK，回放 1 项已验证编辑；模型桩调用 `finish candidate`，工作台再次构建并独立验收 |
| 最终候选 | 下载 SHA-256 `3c054b27088bbf845f9aa06939a28083ca6c5e2d0625d7c55ed2bc611125fc5e`，安装与 12/12 步通过 |

原始回执和两份 APK 保存在本机忽略目录 `build/f01-exe-runtime-draft-0645`；回执 SHA-256 `864d70f01f8bbd922b24d6914c5780f6c454e040c1d990b8095da8d9b48f10d1`。结束后 ADB 无设备，测试 EXE 进程已退出。Python 3.10 全量回归 277 项通过，包含从原包及上一候选继续草稿的定向测试。

## Windows 交付检查

EXE SHA-256 `1a5b451c5086891cb25f4c33f403afe111a0e48a62d818d6a4933b8f71abf758`。`--self-test` 返回 v0.6.45、WebView2、H.264 和 16 项智能体工具。隔离原生窗口启动、后端和 WebView2 均就绪，正常关窗后端口与进程清除；回执 `build/desktop-startup-0645.json` SHA-256 `3939fd40d226308b11c2e05bc8e992fad1f63b6c7e94b0c734834522d09807f2`。

公开在线版 ZIP 638,010,959 字节，702 个清单文件，SHA-256 `f59004d606013263866490d88c29b4da3b94bcdadfa66d6f5b2acbc55dc4c928`。隔离解压自检确认未借用宿主 Android SDK/Java，固定 WebView2 可用，服务就绪，首次下载需同意条款；回执 `build/public-0645-smoke.json` SHA-256 `ea0dbf2541a40976b34d49e7d7aa2e6320c862491093f2413591fda752b394e8`。该检查未在另一台空环境 Windows 上实际下载 Android 组件或启动模拟器。
