# Sensor Readout 2.4：截图反馈轮的失败记录

日期：2026-12-02。用户选择暂缓重新连接真机，本轮仅在 Android 16 / API 36 x86_64 模拟器进行。模拟器临时设为 1260×2800、480 dpi，以接近先前手机截图的显示尺度；这不等于真机验收。

同一模拟器下，本地规则候选 `installation-floor` 的加速度页可见采样率和 X/Y/Z 图例，但两者重叠。第一轮 Flash 候选（SHA-256 `09405311377eda664f93922725d2ffc3ed319381013f7dda5cf8a2f0765348e8`）的图表底部两项完全不可见。反馈截图来自第一轮候选，保存在本机 `build/f01-p1c-static/flash-first-candidate-feedback.png`；对照截图在 `build/f01-p1c-static/floor-emulator-large-detail.png`。

通过同一个工作台任务继续提交截图和反馈。反馈保留[冻结文本](../science-superpowers/preregistrations/2026-11-29-f01-sensor-feedback.md)的完整要求，并补充实际观察到的“首轮候选已完全不可见，规则对照中重叠”。因此这是基于新模拟器证据的补充试验，不冒充原计划的同设备真机第二轮。

DeepSeek `deepseek-flash` 运行结果：40 次模型请求，供应商返回的用量合计 prompt 1,492,024、completion 17,088、total 1,509,112 tokens；54 次工具调用、2 次工具错误、0 次构建。模型最终找到图表 X 轴标题与图例在底部冲突及高 target SDK 下系统栏遮挡，但只完成一个 smali 文件的部分修改，达到轮次上限；工作台未发布第二轮候选。这是失败，不计入修复成功。

工具轨迹保存在被忽略的 `build/f01-p1c-static/flash-workbench-storage/data/jobs/2ab1f882aeff40dd8d4be6b76f7948fa/feature-candidates/80993387983d45b08a88daaedef99408/agent-trace.json`。改进方向是让通用代码检索直接给出 smali 所属方法和上下文，并限制重复发送的历史证据及模型 token。改进后需要重新验证，不能复用本轮未构建的修改声称成功。

随后在同一任务中做了一次有上限的续修。通用检索已返回 smali 所属方法；模型定位到 `onTick` 用 `setContentView(chartView)` 铺满窗口，开始创建独立系统栏内边距处理类，但仍在构建前达到 token 上限。该次记录为 17 次模型请求、266,241 tokens（上限在完整请求结束后检查，因此略超 250,000）、28 次工具调用、2 次工具错误、0 次构建，仍无第二轮候选。最后一次未构建的两个文件改动保存在本机 ID `da2a27f2e7a043d69029912bb24b26a1` 的工具轨迹里。

为后续继续修复，工作台现在支持按来源 APK 哈希、操作结果和最终文件哈希回放上轮未构建的文本改动，并在同类反馈时保留较长的诊断说明。此恢复机制已用上述真实失败轨迹**离线**复核：两个文件均能从首轮候选重放到记录的哈希。该验证只证明草稿恢复，不证明其能编译或解决底部布局；本阶段停止真实模型调用，待后续有明确复测方案时再用 Flash 验证。

此批通用改进通过 214 项单元测试。重建后的 `dist/Lazarus-Agent.exe` SHA-256 为 `76b5ad5d524200db9a6ad204e83fa887b86c3ee542cd75ecf8d54f222cd316ed`；无窗口便携自检退出码 0，1261 个环境文件哈希通过，内置 Java、ADB 和 Apktool 启动检查均为 0。原始校验结果在本机 `build/f01-p1c-static/portable-after-draft-final.json`。
