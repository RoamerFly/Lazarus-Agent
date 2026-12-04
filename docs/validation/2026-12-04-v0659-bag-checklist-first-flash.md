# v0.6.59 行李清单首次真实 Flash 试验

本轮在[事先冻结的自有行李清单样本](2026-12-04-bag-checklist-frozen-baseline.md)上，用 v0.6.59 桌面 EXE 通过工作台提出自然语言需求：每件物品的 packed 状态在冷启动后保留，Reset all 清空后也保持清空。公开验收为 16 步，另 9 步隐藏留出未传给模型。原包在 Android 16 x86_64 的公开需求第 5 步失败。

| 项目 | 本轮记录 |
| --- | --- |
| 冻结输入 | 公开用例 SHA-256 `c1a8e859d2e9e16925383cb1bec49b015295c010a5ab0b791e82510973702a8e`；原包 SHA-256 `fdc76acfb477dbfff63a1ad204865b1d63fe1f49656c31e6479e58b4b1f30e99`；原包基线回执 SHA-256 `ce0ad274d2c6aa374ebdfa8e2b0ad80b4e7f110551484fd063a0f0acc232d077`。入口预检确认 EXE SHA-256 `51adb36e70f38a12cd033cb28e9a5ffb08aac13ab674734fb98b3a0030e5975d`，Git HEAD 与 `origin/main` 同为 `68161e05a91dcd1d2325d9f22662a833c6ee6cd9`。 |
| 模型与编辑 | DeepSeek Flash，预定最多 8 次请求、50,000 tokens；实际 7 次请求、42,630 tokens（输入 41,055、输出 1,575）。模型自主修改 1 个 smali 文件、成功回编签名 1 次。此轮未触发首次编辑前的预算精简，因为已在预算阈值前编辑。 |
| 候选与失败 | 候选 SHA-256 `b491a60260a8122a0592d771bd032c65e1f1a98a2859a03911d6aed12ee05db2`，Android 16 安装通过，但启动返回桌面。包范围运行日志出现 `java.lang.VerifyError`：新增 `BagActivity.loadState()` 和 `saveState()` 中一次方法调用的参数寄存器数与签名不符。独立 16 步验收未进入功能步骤；候选是 **待续修草稿，不是可用 APK**。 |
| 冻结回执 | 工作台试验回执 `build/f01-v0659-bag-checklist-flash/receipt.json` SHA-256 `b4511991017823744698643d1fbfa26e778cca49e8f1cba19d33f93e0f5c2b26`；工作台候选验收 `acceptance.json` SHA-256 `3758cbe38d7481df89eafff7ed70213a04b97821e7079c30ca4ab2c9fac511a1`；工具轨迹 SHA-256 `464371db853f6fd1f2ec9be262f122bf1948e1239ab092c4401d6f63cab722d8`，候选与修改差异分别为上述候选哈希及 `d251eb514f2dca28a0ea818d4fa494a1eae785e3c47630179eb84d9b2730645d`。任务进程、模型中转和模拟器已关闭，ADB 无设备。 |

这次结果证明工作台能让模型在未见样本上自主编辑并构建，但没有证明功能改造成功。候选启动失败后，工作台已保存原包、编辑轨迹、草稿和包范围崩溃日志；下一阶段应在同一任务内按用户反馈续修，再对新候选重放公开 16 步和未交给模型的隐藏 9 步。不得把“安装通过”或“已生成 APK”写为功能通过。
