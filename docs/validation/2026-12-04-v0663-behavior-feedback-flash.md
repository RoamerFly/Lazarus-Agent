# v0.6.63 行李清单行为失败反馈试验

本轮沿用已冻结的自有行李清单任务、公开 16 步和隐藏 9 步，从 v0.6.61 已签名候选继续同一工作台任务。该候选在 Android 16 x86_64 可安装、可启动，但独立验收第 5 步冷启动后未保持 `Charger: packed`；候选 SHA-256 为 `0edc7a72ec1e8e6f14c14547b16ba10b53397cf545c754536e1e928b628b284b`。v0.6.62 没有生成新候选，因此本轮没有把 v0.6.62 的分析记录误当作新 APK 输入。

冻结输入为 [f01-bag-checklist-behavior-feedback-v0663.json](../../tools/f01-bag-checklist-behavior-feedback-v0663.json)，SHA-256 `43c0b272370a6b23618681eb0f28ba1a549f57432c51174d705070a4f04027d9`。相比 v0.6.62 冻结文件，仅更新当前 EXE 哈希；旧候选、失败步骤和签名材料的本地哈希约束保留。无模型、无设备的预检通过。签名材料及 API Key 保存在本机忽略位置，不进入源码仓库或评审附件。

真实 DeepSeek Flash 经打包的 v0.6.63 EXE 调用 **5 次**，服务报告提示 22,272、输出 490、合计 **22,762 tokens**。工具轨迹先查询两次静态文本引用、两次列文件、一次列方法，并分段读取三个 Smali 范围。第 5 次请求触发已读取方法的预算压缩；模型说明仍需 `saveState()`、`loadState()`、`markPacked()` 的正文，调用 `expand_scope`，未提交编辑。工作台随后报告下一次请求预计超过本轮 30,000 token 软上限。冻结试验另设最多 5 次模型调用。

| 证据 | 本机结果 |
| --- | --- |
| 真实运行回执 | `build/f01-v0663-bag-behavior-live/receipt.json` · SHA-256 `d75c500b078b889cb9452dc3fb9b6cb78ccfa03a60ca46ff7c2e2dc62a3fc36a`；`status=ready`、`outcome=no-new-candidate`、`cleanup_ok=true`。 |
| 本轮唯一新轨迹 | 运行 ID `77d82e5c092d47868368f9a0d4eaeee6`，`agent-trace.json` SHA-256 `60cf410227d914ddcfe36d23a062e623fcb801d5d4ad7bdd65690f79a665b20c`；`source_sha256` 等于上述上一签名候选，0 项编辑、0 次构建。 |
| 本轮产物与行为 | 无新 APK，也没有针对新候选的安装或逐步验收。上一候选第 5 步失败仍有效；公开后续步骤和隐藏 9 步未重新执行。 |

回执中的 `source_sha256=fdc76acfb477dbfff63a1ad204865b1d63fe1f49656c31e6479e58b4b1f30e99` 指原始 APK，`next_source_sha256` 和本轮新轨迹的 `source_sha256` 才是上一签名候选哈希。回执 `traces` 仅包含本轮运行，避免把历史轨迹的构建次数并入本轮。退出码为 1，但分析记录和清理回执已保存；不能把它解释成生成了功能修复包。

这仍是已见案例的开发回归，不能作为跨 APK 通用成功率或独立留出结果。下一工程步骤应让相关方法正文在紧凑请求中可读，再由模型决定是否编辑和构建；即便产出候选，也必须按原公开 16 步、隐藏 9 步独立验收。
