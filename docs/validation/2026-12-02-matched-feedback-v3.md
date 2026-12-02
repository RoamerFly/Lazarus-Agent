# Sensor Readout 同源反馈 v3：40k 决策试验未出包

按[运行前冻结方案](../science-superpowers/preregistrations/2026-12-02-f01-matched-feedback-v3.md)，在提交 `3d26d9e` 上以相同首轮 APK、截图和需求运行 DeepSeek Flash 非思考模式。目标仍为 API 36 x86_64 专用模拟器，模型限额 40,000 tokens；真实响应结束后计数，故终值为 42,341。服务返回模型 `deepseek-flash`，指纹 `bc19ba97cbe016479903222bb1578db6`。

| 项目 | 结果 |
|---|---|
| Agent 组 | 8 次模型请求；prompt 41,798、completion 543、总计 42,341 tokens；12 次工具调用 |
| 首次修改 / 构建 / 候选 | 0 / 0 / 无 |
| 终态 | `ModelToolError`：达到 token 上限，草稿与工具轨迹已保存 |
| 一次构建组 | 按冻结的节省规则，因 Agent 无候选而未运行；本批**不能比较两组优劣** |
| 独立设备验收 | 无候选，因此未启动模拟器、未安装，也无界面或真实传感器结果 |

Agent 较前批更早调用了新 `list_methods` 与 `read_method`，但仍重复读取 `res/layout/verbose.xml`。两次失败调用分别是猜测不存在的布局文件，以及将 `search_text(path=...)` 指向 `smali` 目录；该工具在 v3 运行时仅接受单文件。原始回执 SHA-256 `401625ab993a4d4d252ed0280495c42af1e4a23fb8d1d912921f2f9719c2791a`；工具轨迹 SHA-256 `9f4602448d57385682e6d90b7869ea7fb894723c0d9773552ad66c3b7ae8d605`，本机位置 `build/f01-matched-feedback-v3/agent/`。

运行后另行改进通用工具：允许 `search_text` 限定代码/资源目录，并在候选构建和安装前不向模型展示尚不可用的设备工具。离线回归覆盖目录访问边界和分阶段工具定义。**这些改动不属于本批输入，也没有被 v3 的真实模型验证**。按节省模型 tokens 的约定，当前不重复付费跑同一截图反馈；继续保留 v1/v2/v3 失败结果与探索性成功案例的区分。
