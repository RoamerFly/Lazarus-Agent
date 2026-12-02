# Sensor Readout 同源反馈 v4：方法摘要可见，仍未生成候选

按[运行前冻结方案](../science-superpowers/preregistrations/2026-12-02-f01-matched-feedback-v4.md)，在预注册提交 `ca7f153` 后运行 DeepSeek `deepseek-flash` 非思考模式。输入仍是首轮候选 APK SHA-256 `09405311377eda664f93922725d2ffc3ed319381013f7dda5cf8a2f0765348e8` 和问题截图 SHA-256 `5f44fbd1c4f3e653be5c05d23b29d6e47988c9a69747f4878e22099d6345f839`；目标 API 36，预算 30,000 tokens。供应商返回指纹 `bc19ba97cbe016479903222bb1578db6`。

| 项目 | 结果 |
|---|---|
| Agent 组 | 6 次模型请求、8 次工具调用；prompt 32,028、completion 390、总计 32,418 tokens（末次响应后计数） |
| 首次修改 / 构建 / 候选 | 0 / 0 / 无 |
| 终态 | `ModelToolError`：达到 token 限额，已保存轨迹 |
| 一次构建组 | 按预注册的节省规则，Agent 无候选，未运行；本批**无法比较两组优劣** |
| 独立设备验收 | 无候选，未启动模拟器、未安装、未判定目标界面 |

实际工具顺序：`list_files` 两次、`read_text` 两次、`list_methods`、`read_method(onCreate)`、`read_text` 两次。`list_methods` 返回了 `ReadoutActivity.onTick` 和 `setContentView` 调用摘要，但模型没有读取该方法；后两次又读取此前看过的 `verbose.xml`、`main.xml`。因此新调用摘要已在工具层暴露，**真实模型决策仍未利用它完成修复**。

原始回执 `build/f01-matched-feedback-v4/agent/receipt.json` SHA-256 `074717bbbab852fe75cf87e2002db31cb6990118b76ef20a625b9d7f1b21f1e2`；工具轨迹 `agent-trace.json` SHA-256 `84adb3070ed30e2cc8fac9b388d4dbf20f1668aea847c015a7de01142496af1b`，只保存在本机忽略目录。凭据与截图原图不入公开包。

运行后代码审查发现：历史压缩原本只保留 `list_methods` 的路径，不保留调用摘要；这会使已获得的导航线索在长上下文中丢失。现已通用地把文件列表、方法签名和有限调用摘要写入压缩记录，离线用 v4 原始工具轨迹回放时，摘要保留 `onTick` 与 `setContentView`，同时丢弃完整方法正文。**这项后续改动未进入 v4 输入，也未做真实模型复测**。按节省 tokens 的约定，本轮停止同一截图的付费重试，继续如实保留 v1—v4 的失败结果。
