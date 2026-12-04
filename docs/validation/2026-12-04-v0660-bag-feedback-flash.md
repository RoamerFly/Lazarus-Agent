# v0.6.60 行李清单跨版本真实 Flash 反馈续修

本轮从 v0.6.59 行李清单[首轮失败草稿](2026-12-04-v0659-bag-checklist-first-flash.md)恢复同一工作台任务，用 v0.6.60 打包 EXE 向 DeepSeek Flash 提交已冻结的 Android 16 `VerifyError` 反馈。旧版[首次反馈续修](2026-12-04-v0659-bag-checklist-feedback-flash.md)也未成功。本轮是同一已见案例的工程回归，不能当作新的留出样本；原需求仍是每件物品的 packed 状态跨冷启动保留、Reset all 清空后继续保持清空。

## 冻结输入与运行范围

| 检查 | 实际记录 |
| --- | --- |
| 版本与模型 | 旧 EXE SHA-256 `51adb36e70f38a12cd033cb28e9a5ffb08aac13ab674734fb98b3a0030e5975d`；当前 v0.6.60 EXE SHA-256 `b8cc6425234d88e5ce81f656099941de26f640e9ae72b4dd40a60627a10a2836`；模型仅为 `deepseek-flash`。 |
| 冻结协议 | `tools/f01-bag-checklist-crash-feedback-v0660.json` SHA-256 `e08cb40ba61826a42006a46d8a02c4670cb326a9e26e3d3220e3e8b3403176a8`，使用 schema 2；首轮 receipt、acceptance、candidate、trace、完整 `state.json` 及旧/新 EXE 哈希均校验通过。`draft_replay_verified=true`，旧草稿原有 Smali 编辑回放前后哈希一致。运行时 Git HEAD、上游均为 `6f778e73d43ae50770dfde42394e6f55f67e9732`。 |
| APK 与设备范围 | 自制原包 SHA-256 `fdc76acfb477dbfff63a1ad204865b1d63fe1f49656c31e6479e58b4b1f30e99`；反馈针对 API 36 / Android 16。此轮没有新候选，未运行公开 16 步或隐藏 9 步，也没有在设备上重装新包。 |
| 用量上限与实际 | 协议上限为新增 5 次请求、30,000 tokens 门槛；实际 3 次请求，服务报告 21,071 prompt + 271 completion = **21,342 tokens**。该门槛在下一请求前判定，不能解释为精确硬截断。 |

## 工具轨迹与结果

新轨迹首先回放旧 `replace_text`，并由工作台预读 `BagActivity.loadState()`、`saveState()` 两个当前方法；这三项不算本轮模型新编辑。随后模型连续 3 次调用 `read_text` 读取同一 `BagActivity.smali`，未调用编辑工具。预计下一次模型请求超过本轮预算时，自动构建检查运行了本版通用 Smali 调用寄存器预检，指出 `saveState()V` 中 `getSharedPreferences(Ljava/lang/String;I)` 预期 3 个寄存器，旧草稿调用仅给出 2 个；该检查在实际构建前阻断，**构建尝试 0、成功构建 0、新候选 0**。

本轮终态为 `status=ready`、`outcome=no-new-candidate`，工作台消息保留了工具记录并提示可继续修复。回执 `build/f01-v0660-bag-feedback-live/receipt.json` SHA-256 为 `43ef190bb683ed8d0f411b98998f0fd90dc71eb51df50d54e886df1584f49328`；新轨迹 `build/f01-v0660-bag-feedback-live/storage/data/jobs/8a5ef2cb5a2146af811499f40dff3173/feature-candidates/91b3329d2380496e9058493895d805e8/agent-trace.json` SHA-256 为 `9e4f7728e599710a16cc325b78e664db20cbbbb6b61b3f0f5aa6229643f6583a`。模型中转和 EXE 已关闭、ADB 无设备，清理回执为 `cleanup_ok=true`。

## 结论与下一步

跨版本冻结和旧编辑安全回放通过，通用预检也把旧草稿中的明确 Smali 错误从运行时提前到构建前。但模型未在预算内产生修订，本轮没有可安装的新 APK，不能运行公开或隐藏功能断言。v0.6.59 首轮、v0.6.59 反馈和本轮 v0.6.60 反馈均计为失败；Sensor Readout 离线兼容与本地脚本桩通过不替代真实模型自主完成该需求。

后续工程重点是减少已定位方法被重复读取后的上下文消耗，让明确的构建前错误在模型仍有编辑预算时可见；下一次真实模型试验应先冻结新协议与预算，再按同一公开步骤和独立设备验收，失败继续保留在原分母。
