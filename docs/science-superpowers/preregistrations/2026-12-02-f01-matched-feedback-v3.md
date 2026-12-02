# F01 同源截图反馈 v3：40k Flash 决策试验

冻结时间：运行前，2026-12-02。代码以本文件提交后的 Git HEAD 为准，不覆盖 v1/v2 原始目录。v1/v2 四组均在首次修改前超预算，没有可比较的候选。v3 单独报告，不与探索性续修或历史 P1B 合并计分。

## 输入和判定

- 原包：首轮 Sensor Readout Android 16 候选，SHA-256 `09405311377eda664f93922725d2ffc3ed319381013f7dda5cf8a2f0765348e8`。
- 反馈图：同一张首轮详情页截图，SHA-256 `5f44fbd1c4f3e653be5c05d23b29d6e47988c9a69747f4878e22099d6345f839`。
- 用户需求、目标 API 36、1260×2800、密度 480、专用 x86_64 模拟器，以及构建/设备判定沿用 `tools/run_f01_matched_feedback.py` 的冻结常量和既有独立截图验收脚本。
- 两组均使用 `deepseek-flash`、非思考模式、40,000 模型 tokens 上限、相同可用工具和源码；差异仅为一次构建组不允许在首个构建反馈后继续改动，Agent 组可用反馈续修。实际响应结束后才统计限额，允许最后一次响应使账面略超 40,000。
- 先运行 Agent。若无候选，停止本批以节省模型调用，明确记为 Agent 失败且**不形成组间优劣结论**。若有候选，再运行一次构建对照，不因先看到 Agent 结果而改输入、提示或预算。
- 成功需候选哈希可核、API 36 模拟器安装启动和进入目标页、图例与采样率可见且曲线两帧变化。缺任一证据只报告达到的较窄状态；仅安装启动不算行为通过。

## 本轮工程变量

相对 v2 增加通用单文件搜索和 smali 方法目录；模型预算超过 35%/60% 且未修改时提醒收敛；Flash 由思考模式改为官方支持的非思考模式。它们是同一个新方案，v3 若改善**不能单独归因**于其中某一项。模型服务版本或指纹由工作台回执记录。此批不消耗 ARM64 真机，不证明真实传感器读数。

运行命令（本机密钥文件仅由进程读取，不进入 Git）：

```powershell
& 'E:\A-Environment\Python\Python310\python.exe' .\tools\run_f01_matched_feedback.py --mode agent --key-file 'E:\Agent\agent-home-workstation\deep.txt' --output-root .\build\f01-matched-feedback-v3 --reasoning-mode non-thinking --token-cap 40000
```

只有 Agent 产生候选时，按同样参数将 `--mode agent` 改为 `--mode one-build` 执行对照。原始 `receipt.json`、`agent-trace.json`、`changes.diff` 与设备回执保留在独立忽略目录；后续代码修改不得覆盖本轮。
