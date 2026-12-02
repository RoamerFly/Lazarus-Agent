# v0.6.35 Sensor Readout：真实 Flash 试验与续修改进依据

2026-12-03，依照[预先冻结的 v0.6.35 协议](../science-superpowers/preregistrations/2026-12-03-f01-v0635-sensor-persistence.md)只执行一次真实 `deepseek-flash` 非思考模式试验。受测 Windows EXE SHA-256 `9f99360b1b7a21172361b3af4ae5f7ebfad1e7f7fc4c71df94371f3cf0cffda7`，原包 `old_apk/Sensor-Readout-2.4.apk` SHA-256 `75b6eef24b1a236ca597396158d1e1089dc3879e65720c9d4703062639b80ed7`。专用 Android 16 / API 36 x86_64 模拟器从无 ADB 设备状态启动，结束后停止；未操作真机。

工作台的离线安装兼容阶段零模型调用，V1 导出 SHA-256 `45e6c82a116db5ed84a7906e3ecd53a6c68ab0da30d2594459751e3c0d79197e`。随后在同一任务请求“记住上次查看的传感器”。Flash 返回 **9 次**，供应商报告 **55,456 tokens**（提示词 54,536、输出 920）。第 9 次之后，EXE 预估下一次请求将越过 65,000 tokens 限额，在发送前停止。工具轨迹共 14 项：文件列表 2、搜索 1、文本读取 4、方法列表 2、方法读取 5；它已定位 `OverviewActivity` 的 `onCreate` / `onListItemClick` 和 `ReadoutActivity` 的 `onCreate` / `onResume` / `onPause`，但**没有编辑、构建、功能候选或独立行为验收**。结论仍为功能失败，不能把 V1 安装兼容结果当作模型完成了记忆功能。相对前一轮，模型定位路径不同，不能把工具或 token 差异归因于单项优化。

原始回执只在本机忽略目录 `build/f01-v0635-sensor-persistence-flash/receipt.json`，SHA-256 `5fda5a7730292d77ef52e384f15e8d81fd0346720c1673856aeb2850fb8e902b`；工具轨迹 `build/f01-v0635-sensor-persistence-flash/storage/data/jobs/66667368a8b648c5bd4d07879f1db37b/feature-candidates/e3c099d9adc541699ebbdd5d0c32a8a5/agent-trace.json`，SHA-256 `880e057bf7593fd40aeb03101d09da1662042d1ca3ff742a97b05bb3eeae0c9b`。密钥和第三方 APK 未进 Git。

v0.6.35 的 252 项 Python 测试通过；最终受控 EXE 自检退出 0、版本 0.6.35，报告 SHA-256 `ae37bc9a4965f3aa33942ed27679ca1021000f6422132f0aef8da6f5f31bd49f`；本地脚本模拟模型调用的自有计时器工具链通过独立模拟器行为验收，候选 SHA-256 `ec8520d19253ee8f7996c95692bf9dfd5253464bbefad68301d430a34307be63`。脚本模拟结果只证明 EXE 的工具协议及构建验收链，**不算真实模型推理**。

这次失败还暴露出通用续修问题：工作台只在失败草稿已有文件改动时标记可恢复。v0.6.35 虽留下了 14 项有价值的定位结果，但用户点击“继续修复”时不会自动把它们带给下轮模型。随后工程版将允许同一原包且哈希匹配的纯分析轨迹进入续修，仅传递有限的文件、方法和搜索位置，不传递 APK 原始文本或指令；新一轮仍须重读当前文件才能编辑。这一改动需另行验证，不能回填本轮失败结果。
