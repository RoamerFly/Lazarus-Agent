# v0.6.40 发布版真实 Flash 截图反馈续修

按[运行前冻结的单次协议](../science-superpowers/preregistrations/2026-12-03-v0640-same-exe-feedback.md)执行。目录式 Windows 发布版 `Lazarus-Agent.exe` SHA-256 为 `2d53b0f782082acb936047ced1e0ecccd9712f401a93c5989b8a70f452cee69a`，输入为项目自有 Tea Timer APK，SHA-256 `1476a30063a68f27a2e3c10d3d99383aeee0afbf5177e09fbc44f36cc6f237da`。试验设备是项目专用 Android 16/API 36 x86_64 模拟器；协议提交 `ce5d31028472c5343958a30fa38459e4d54c3565` 已在调用前推送。密钥只由本机中继读取，未写入仓库或回执。

| 轮次 | 执行方 | 设备验收 | 关键事实 |
| --- | --- | --- | --- |
| 首轮有意保留缺陷 | 本地固定协议桩，0 次真实模型调用 | `incomplete` | 只将按钮改为“开始计时”，保留英文 `Brew 1 started`。候选安装、启动通过，但功能检查失败；已验收下载被拒。APK SHA-256 `e7badafec44ce9c0ffc9d589c19a50ea48e956aafb2bfbbc429e17d4ff5d7cb3`。 |
| 截图反馈续修 | DeepSeek `deepseek-flash` 非思考模式 | `behavior-verified` | 同一任务发送上轮设备 JPEG 与文字反馈。模型修改 `res/values/strings.xml`，构建一次；候选安装、启动及两次点击后的中文计次提示均通过。最终 APK SHA-256 `4ab6b82728db65eac10b4d84870bac10e3c549aaafe58d7344c3a8e2ef1e936c`。 |

第二轮来源 APK SHA-256 与首轮候选完全相同，模型请求中的图片字节哈希与首轮设备截图同为 `ccc67ec09a50504713790f90349b0b18417d54a267f86f3384d1aa2c614bfd2f`。真实模型请求 **9 次**，供应商报告 **42,462 tokens**（输入 41,658、输出 804），处于冻结的最多 10 次、已报告 45,000 tokens 后停止规则内。模型自行选择 12 次工具动作：搜索、列文件、读取资源与方法、替换文本、构建、设备测试与操作、完成；轨迹均成功，`completion_mode=model`、构建次数为 1。脚本没有为第二轮预设文件和工具序列；第一轮的固定协议桩不计作模型自主操作。

在**另一场新模拟器会话**中，`tools/verify_v0640_feedback_reinstall.py` 独立重装首轮与最终候选，检查设备已安装包哈希，按相同步骤点击。首轮安装、启动通过而功能失败；最终候选安装、启动及四项操作全通过，第二次点击后截图可见“第2次计时已启动”。测试结束后 ADB 设备列表为空。最终 APK 的 `apksigner` v1/v2/v3 签名验证为真。这项复测不使用模型，强化设备行为结论。

本机原始回执 `build/f01-v0640-feedback-flash-once/receipt.json` SHA-256 `c583555777a3931487e570b570576daf03aae1ad787ef02d9647b8b997cc7df9`；第二轮工具轨迹位于同目录的 `storage/data/jobs/412abc39569b4a9699d60b234bcdbe6e/feature-candidates/fc987e7ac5c742bcb2ce646ceb230a4c/agent-trace.json`，SHA-256 `c0cf440e7c5a23f6b882e85b73ca920ae84d13f28a413a3bfac4c8d026c66bb5`；独立重装回执 `build/f01-v0640-feedback-independent-r2/receipt.json` SHA-256 `e5a30fb7e96efe02d9e01a42f56f6eec7c5e9ab6bf2a65d1ad2de8becd0c2e23`；最终设备截图 SHA-256 `e17ca5b8b878a1c64707eff6d4317dc6ef8714575af331034788ab729265e54e`。这些原始文件、APK 与截图保存在 Git 忽略的本机目录。

供机主试装的同字节本机副本是 `交付/2026-12-03-当前版候选/茶水计时器-Android16-Flash反馈续修-v0.6.40.apk`，SHA-256 与最终候选一致。它是自有测试样本的结果，不是 Sensor Readout 的修复包，也不随公开 Windows 程序包分发。

结论仅覆盖同一 v0.6.40 发布 EXE 对**一个自有小样本**的截图加文字反馈续修，不能把截图与文字各自的贡献拆开，也不代表任意 APK 或 Android 16 ARM64 真机均能成功。真实旧包 Sensor Readout 的同版结果是离线安装兼容修复，两者不能合并记为“第三方旧包由模型自主修复”。
