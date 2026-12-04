# v0.6.64 行李清单分析草稿续修试验

本轮沿用已冻结的自有行李清单任务、公开 16 步和隐藏 9 步。v0.6.63 的分析记录没有生成 APK；工作台把它保存为可续修草稿，同时保留 v0.6.61 签名候选为 APK 输入。该候选在 Android 16 x86_64 可安装、可启动，但独立验收第 5 步冷启动后未保持 `Charger: packed`；候选 SHA-256 为 `0edc7a72ec1e8e6f14c14547b16ba10b53397cf545c754536e1e928b628b284b`。

冻结输入为 [f01-bag-checklist-analysis-resume-v0664.json](../../tools/f01-bag-checklist-analysis-resume-v0664.json)，SHA-256 `7c355c594de4aeada7492def94b4439ce3d63a870530102239346f256d09cc52`。它绑定 v0.6.63 的无候选回执、分析轨迹、任务状态及完整目录清单，以及旧候选、失败验收、签名材料哈希和当前 EXE。无模型、无设备的实物预检通过；续修请求显式指定草稿 ID，并在发送后核对消息仍以旧签名候选为基础。签名材料及 API Key 保存在本机忽略位置，不进入源码仓库或评审附件。

真实 DeepSeek Flash 经打包的 v0.6.64 EXE 调用 **4 次**，服务报告提示 24,430、输出 469、合计 **24,899 tokens**。工具轨迹包含两次静态文本引用查询、一次代码片段读取、一次方法列表和三次完整方法读取。第 4 次请求触发预算压缩，向模型提供五处经核对的方法正文；模型仍要求 `loadState()`、`markPacked()`、`access$100` 与 `readItems()` 的正文，调用 `expand_scope`，未提交编辑。工作台随后报告下一次请求预计超过本轮 30,000 token 软上限。冻结试验另设最多 5 次模型调用。

| 证据 | 本机结果 |
| --- | --- |
| 真实运行回执 | `build/f01-v0664-bag-analysis-resume-live/receipt.json` · SHA-256 `56ec31d8e6b7c9e57e4cfed4ec53db642dba3abc4ea93e86b3b30d3d9964385d`；`status=ready`、`outcome=no-new-candidate`、`cleanup_ok=true`。 |
| 本轮唯一新轨迹 | 运行 ID `a963f53ef4ec456387074e68a5d55e86`，`agent-trace.json` SHA-256 `ae4658a3a230126f399807cbff76318ce7d1c7f30ee42e45c0431648909a1a16`；`source_sha256` 等于上述旧签名候选，0 项编辑、0 次构建。 |
| 本轮产物与行为 | 无新 APK，也没有针对新候选的安装或逐步验收。上一候选第 5 步失败仍有效；公开后续步骤和隐藏 9 步未重新执行。 |

回执中的 `source_sha256=fdc76acfb477dbfff63a1ad204865b1d63fe1f49656c31e6479e58b4b1f30e99` 指原始 APK，`next_source_sha256` 和新轨迹的 `source_sha256` 才是实际续修输入。回执 `traces` 仅包含本轮运行。退出码为 1，但分析记录和清理回执已保存；这不代表有新功能包。

这仍是已见案例的开发回归，不能作为跨 APK 通用成功率或独立留出结果。下一工程步骤应改进通用方法选择，让模型需要的正文在预算内可读，再由模型决定是否编辑与构建；即便产出候选，也必须按原公开 16 步、隐藏 9 步独立验收。
