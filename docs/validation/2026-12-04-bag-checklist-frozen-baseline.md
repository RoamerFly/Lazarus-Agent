# 离线行李清单：第二留出样本原包基线

本记录仅证明第二个自制 APK 的原行为及目标缺口在 Android 16 可复现，**没有模型修改、修复候选或功能通过结论**。该样本与便民目录的部分匹配需求不同，检验的是两件物品的状态持久化和重置。公开需求与隐藏留出均在任何模型调用前冻结。

| 项目 | 冻结值与观察 |
| --- | --- |
| 原 APK | `fixtures/bag-checklist/bag-checklist-forgets-state.apk`，SHA-256 `fdc76acfb477dbfff63a1ad204865b1d63fe1f49656c31e6479e58b4b1f30e99`；团队自制离线应用，targetSdk 28，签名和 zipalign 检查通过。 |
| 公开用例 | `tools/f01-bag-checklist-case.json`，SHA-256 `c1a8e859d2e9e16925383cb1bec49b015295c010a5ab0b791e82510973702a8e`；原包基线 9 步、目标 16 步，预注册失败点第 5 步。需求是在冷启动后保留每件物品的 packed 状态，并使 `Reset all` 清空后仍保持清空。 |
| 隐藏留出 | `tools/f01-bag-checklist-hidden.json`，SHA-256 `3e730d4c12c383676c8d35ced0f6f233732314b2e1b3e6b2ae65506c733f4b47`；另有 9 步，先操作 Notebook，后续模型试验不得读取或传入该文件。静态解析检查通过，但未运行设备。 |
| 主分支离线测试 | Python 374 项，372 项通过、2 项因 Windows 符号链接权限跳过；新增样本测试通过。 |
| 原包设备基线 | Android 16 / API 36 x86_64 模拟器中原包 9 步基线通过，目标需求第 **5/16** 步失败：点击 `Pack Charger` 后本次显示 `Charger: packed`，冷启动后期望仍为 packed，实际为 `Charger: unpacked`。模型调用 0 次，设备已停止。 |

设备总回执 `build/f01-bag-checklist-baseline-v1/receipt.json` SHA-256 `5ea7fbd45592e39447d6c3b327d6b0fb3fc1be91811fc7b15c3267181210141e`；用于后续受控试验入口的基线回执 `build/f01-bag-checklist-baseline-v1/baseline-receipt.json` SHA-256 `ce0ad274d2c6aa374ebdfa8e2b0ad80b4e7f110551484fd063a0f0acc232d077`，绑定公开用例 SHA 和第 5 步。基线截图 `build/f01-bag-checklist-baseline-v1/baseline-final.png` SHA-256 `a8b4166e5696a6178d8e959df6b006566c3c2878a6fd478488659e72887bd90d`。回执与截图在 Git 忽略的 `build/`，仓库保留冻结输入和本记录。

后续只用公开用例驱动模型修改；在候选 APK 哈希固定后，先独立复测公开 16 步，再用隐藏 9 步检验不同操作顺序。原包基线成功和目标失败仅说明用例有效，不证明智能体已解决问题。
