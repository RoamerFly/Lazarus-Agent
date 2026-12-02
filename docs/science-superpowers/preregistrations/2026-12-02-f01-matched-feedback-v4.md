# F01 同源截图反馈 v4：方法调用导航试验

运行前冻结，2026-12-02。目标是在真实模型调用中检验通用方法调用摘要是否有助于从页面反馈定位到应检查的代码。应用实现提交 `7aa3157`，Windows EXE SHA-256 `2ca1dff72f03a10b7c36e0ebd29440e560fe1987dde6b9e110f1ed2cbdfd82e0`。本轮实际运行 `tools/run_f01_matched_feedback.py` 的 Python 源码，EXE 仅用于同版桌面交付检查，不能把源码试验称为 EXE GUI 全流程。

## 冻结输入

- 输入：首轮 Sensor Readout Android 16 候选，SHA-256 `09405311377eda664f93922725d2ffc3ed319381013f7dda5cf8a2f0765348e8`。
- 反馈图：首轮详情页截图，SHA-256 `5f44fbd1c4f3e653be5c05d23b29d6e47988c9a69747f4878e22099d6345f839`。
- 用户需求、API 36、1260×2800、480 dpi、专用 x86_64 模拟器与独立视觉判定沿用 `tools/run_f01_matched_feedback.py` 的冻结常量和 `tools/evaluate_sensor_visual.py`。
- 两组（若都执行）使用 DeepSeek `deepseek-flash` 非思考模式，同一源码和工具，30,000 tokens 总上限；一次构建组在第一次构建反馈前停止，Agent 组允许反馈续修。真实响应结束才累加 token，末次请求可能使终值超出 30,000。
- 先运行 Agent。若没有候选，不运行一次构建组，节省模型消耗并明确本批无法比较优劣。若 Agent 有候选，再用同一输入运行一次构建组，不修改提示、预算或验收标准。
- 成功必须有候选 SHA-256、API 36 设备安装启动、进入目标页、图例与采样率可见、两帧曲线变化；仅编辑、构建或安装成功按较窄终态报告。

## 与 v3 的工程差异

在 v3 后，通用 `search_text` 已支持代码/资源目录路径，设备工具按构建与安装状态展示；本轮又为 `list_methods` 增加最多六个调用名及截断提示。真实旧包离线解析显示 `ReadoutActivity.onTick` 摘要中的 `setContentView`，但这**不保证**模型会读取、修改或验证该方法。若本轮改善，不能把效果单独归因于方法摘要。若失败，保留完整工具轨迹，不覆盖 v1/v2/v3 原始记录。

运行命令（密钥文件仅由进程读取，不进入仓库、回执或终端输出）：

```powershell
& 'E:\A-Environment\Python\Python310\python.exe' .\tools\run_f01_matched_feedback.py --mode agent --key-file 'E:\Agent\agent-home-workstation\deep.txt' --output-root .\build\f01-matched-feedback-v4 --reasoning-mode non-thinking --token-cap 30000
```

仅 Agent 产生候选时，保持参数不变，将 `--mode agent` 改为 `--mode one-build` 执行对照。第三方 APK、模型密钥和设备截图留在本机忽略目录，公开文档只报告哈希与结果。
