# Sensor Readout 首轮候选的同源反馈对照（未通过）

日期：2026-12-02。试验按[运行前冻结协议](../science-superpowers/preregistrations/2026-12-02-f01-matched-feedback.md)进行，使用未更改的提交 `0483a67`、DeepSeek `deepseek-flash`、同一已处理候选 APK `09405311377eda664f93922725d2ffc3ed319381013f7dda5cf8a2f0765348e8`、同一问题截图 `5f44fbd1c4f3e653be5c05d23b29d6e47988c9a69747f4878e22099d6345f839`、同一用户指令和 60,000 token 限额。顺序为一次构建对照先、可多轮 Agent 后；两组运行目录相互隔离，不复用先前草稿。模型密钥未进入本记录和仓库。

| 冻结分组 | 模型请求 | prompt / completion / 总 tokens | 工具与构建 | 终态 |
|---|---:|---:|---|---|
| 同模型一次构建 | 7 | 64,579 / 702 / 65,281 | 10 次工具调用；0 次修改、0 次构建 | 预算达到上限；无候选 |
| Agent 多轮 | 7 | 62,190 / 702 / 62,892 | 12 次工具调用；0 次修改、0 次构建 | 预算达到上限；无候选 |

限额在完整模型响应结束后检查，所以两组总量均略高于 60,000。两组均未到首次构建，因此没有设备安装和截图验收结果，不能比较修复质量，也不能把“对照失败”算作 Agent 优势。两个候选均不存在。原始回执 SHA-256：一次构建 `cb51bff1ad4ee32c64605cf007d8b937c6fb324eef3da97bfe21650429313269`、Agent `e1e75184e3192c88fc96f714395794d1abe6be070948c8824618a73f5d4aae62`；工具轨迹 SHA-256 分别为 `b200a40df66352d15c23300dc6072beb0b58026b1d33827ad18af561a95cccd6`、`f7037ae35d82cfb5860c0a0d4ec6eb2b69ece75168bf40616ecd51527907b8d5`。原始 JSON 和进度位于本机忽略目录 `build/f01-matched-feedback/{one-build,agent}/`。

工具轨迹显示两组主要执行 `list_files`、`search_text`、`read_text`；若干返回内容为数千至一万余字符，并随后续对话重复带入。当前协议下的上下文压缩只在第 6 轮尝试，且保留最近 6 个完整工具轮次，实际难以在第 7 次请求前缩减。这是一个可复现的通用预算效率问题，不是 Sensor Readout 专用修复缺失的证据。随后另行修改通用上下文压缩时，**本批结果保持不变**；新实现必须另开新批次，不能回填本批候选或成绩。

复核命令（需参赛者本机合法持有的第一轮 APK、反馈图和个人 Flash 密钥）：

```powershell
E:/A-Environment/Python/Python310/python.exe tools/run_f01_matched_feedback.py --mode one-build --key-file <本机密钥文件>
E:/A-Environment/Python/Python310/python.exe tools/run_f01_matched_feedback.py --mode agent --key-file <本机密钥文件>
```

命令中的 Python 路径是本机示例；另一台电脑应换成已安装项目依赖的 Python 3.10 环境。运行器拒绝覆盖已有回执。公开复核包不分发第三方 APK 或用户私有截图。
