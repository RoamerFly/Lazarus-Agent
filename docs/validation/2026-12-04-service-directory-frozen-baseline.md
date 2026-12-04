# 离线便民目录：新样本冻结与原包基线

本记录只确认一项自制 APK 的**原包问题可复现**，尚无模型修改或修复候选。公开需求和设备步骤在运行模型前冻结；隐藏留出步骤单独保存，后续试验不得传给模型。样本代码、APK、数据和验证入口见 `fixtures/service-directory/`、`tools/f01-service-directory-case.json`、`tools/f01-service-directory-hidden.json`。

| 项目 | 冻结值与观察 |
| --- | --- |
| 原 APK | `fixtures/service-directory/service-directory-exact.apk`，SHA-256 `16dacf915020347f392618b2e4ed4c4d78f48770c86a680f54529740cba2102c`；自制离线应用，目标 SDK 28，签名与 zipalign 检查通过。 |
| 公开用例 | `tools/f01-service-directory-case.json`，SHA-256 `7220379a2b3e141ef3c815380611cc74ce8f0e38dc97efb39b307a6b4dc1dee8`；原包基线 8 步，需求验收 16 步，预注册失败点第 4 步。需求是名称部分匹配、不区分英文大小写、多个结果按服务名称排序并保留地点、完整名称及冷启动离线使用。 |
| 隐藏留出 | `tools/f01-service-directory-hidden.json`，SHA-256 `deea72fb6b8f270cde84720473986ee447a598a528dbde534b8310028924df92`；另有 7 步，模型试验只输入公开用例，不输入此文件。 |
| 静态检查 | 新用例默认严格使用冻结的第 4 步；旧雨伞用例未新增字段时仍为第 7 步。诊断用 CLI 覆盖不会生成可用于 Flash 入口的冻结基线回执。主工作树 Python 共 372 项，370 项通过、2 项因 Windows 符号链接权限跳过；Node 13 项通过。 |
| Android 16 原包 | API 36 x86_64 独立模拟器中，原包 8 步基线通过；公开需求在第 4/16 步失败：输入 `pump` 并点击查询，期望 `Bike pump: Dock A | Water pump: North Hall`，实际界面是 `No exact match`。模型调用 0 次，设备已停止。 |

设备总回执 `build/f01-service-directory-baseline-v1/receipt.json` SHA-256 `8211007491b9e212b1e2f61da2780cc08737bab731e3da54ab9d0892252aef05`；供模型试验入口核对的冻结基线回执 `build/f01-service-directory-baseline-v1/baseline-receipt.json` SHA-256 `418519b5f8d3b6fa934774cbd6b29396d65701dbb0675b15d0af55563b8ae0de`，绑定公开用例 SHA 和预期失败步。原包基线截图 `build/f01-service-directory-baseline-v1/baseline-final.png` SHA-256 `0867a038e74443c9695b787b4b84333c8fe2488aabcdb146129f74ed6d3f299e`。这些回执与截图位于 Git 忽略的 `build/`，源码仓库仅保留冻结输入和本记录。

下一步仅在干净且已推送的提交上，使用受限的 DeepSeek Flash 试验。候选生成后，先按公开 16 步独立重装复测，再在候选哈希固定后运行未传给模型的 7 步留出检查。原包基线通过与需求失败不等于智能体已完成修改。
