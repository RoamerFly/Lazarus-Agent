# v0.6.39 发布版真实 Flash 截图反馈续修

本试验按[运行前冻结的协议](../science-superpowers/preregistrations/2026-12-03-v0639-same-exe-feedback.md)执行一次。Windows 目录式发布版 `Lazarus-Agent.exe` SHA-256 为 `8671905922741c80b4d06e318120a0cb24824c8a08e86aa19b631e47b35857b8`，与公开 v0.6.39 RC1 ZIP 中的程序一致；输入为项目自有茶水计时器 APK，SHA-256 `1476a30063a68f27a2e3c10d3d99383aeee0afbf5177e09fbc44f36cc6f237da`。设备为 Android 16/API 36 x86_64 专用模拟器。协议提交 `7b1d25ecd4bdf4960070f6c5216ad70520992824` 先于试验推送。

## 两轮结果

| 轮次 | 操作者 | 设备验收 | 关键事实 |
| --- | --- | --- | --- |
| 初次修改 | 本地协议桩，0 次模型调用 | `incomplete` | 只把按钮改为“开始计时”；候选安装和启动通过，点击后仍显示 `Brew 1 started`，目标功能失败。候选 SHA-256 `9e4000225ba6f122ff1ff15838eea7939155cb005819a5d1e339197cef8a3326`。 |
| 截图反馈续修 | DeepSeek `deepseek-flash` 非思考模式 | `behavior-verified` | 输入上轮实际设备 JPEG 与用户反馈。模型编辑 `res/values/strings.xml`，将 `Brew %1$d started` 改为 `第%1$d次计时已启动`，构建 1 次，候选安装、启动、功能均通过。最终 APK SHA-256 `761a25360b58d71283f8e48953322c755b2fb84f54cc6174e604071ba13ea452`。 |

第二轮的源 APK SHA-256 等于第一轮候选 SHA-256，截图输入 SHA-256 为 `d516b4601681acc7961b7b1196b5dd0f7dadbdeff13d40ea768f234fee607baa`。真实模型请求共 **9 次**，服务端报告 **41,043 tokens**（输入 40,302、输出 741），未超过冻结的 10 次和 45,000 tokens 后停止规则。模型自主选择的 12 个工具动作依次为搜索、列目录、读取 4 次、替换文本、构建、设备测试、设备操作 2 次、完成；工具记录均为成功，`completion_mode=model`。第二轮并未由脚本预置修改文件或工具序列。

模拟器复测报告中的对照基线为 `baseline-check-failed`，因为第一轮候选本来就保留了英文提示；第二轮候选的安装、启动和目标功能为 `passed`。这项试验证明同一已发布 EXE 能依据用户截图和文字反馈继续修复一个真实出现的功能缺陷，不能据此推断任意 APK 或任意需求都会一次修好，也不能单独归因截图和文字各自的贡献。

## 可复核文件与边界

本机回执：`build/f01-v0639-feedback-flash-once/receipt.json`，SHA-256 `0a570c1e3e2d99f1b4e5fa1f5b36a2f3b9b1e1d1c53e989e6f1132ecd9d77385`。第二轮工具轨迹：`build/f01-v0639-feedback-flash-once/storage/data/jobs/275b2c7851554321bf07fdcd59dd69cd/feature-candidates/cb36cdd8b61848df8aa762dbb9b28e69/agent-trace.json`，SHA-256 `0c4dbdc4568cd37a3ad02516097db6aab4a4847ec7e1ddd5a2db1034b3ff969b`。最终本机候选：`build/f01-v0639-feedback-flash-once/repaired-candidate.apk`，12,689 字节。`apksigner` 验证通过，v1/v2/v3 签名为真，签名者 1 个。

复跑入口：`python tools/verify_exe_feedback_stub.py --out <新建输出目录> --exe-sha256 8671905922741c80b4d06e318120a0cb24824c8a08e86aa19b631e47b35857b8 --key-file <本机私有密钥文件> --token-cap 45000`。协议要求专用模拟器及空 ADB 列表；复跑会产生新的真实模型费用，不能将其计入这次单次试验。回执、原始截图、APK、密钥和完整轨迹保留在 Git 忽略的本机目录，没有进入公开仓库或发布包。
