# v0.6.61 行李清单真实 Flash 崩溃反馈续修

## 冻结输入

这次在同一工作台任务中继续 v0.6.59 的启动失败草稿，目标仍是让物品的 packed 状态在冷启动后保留，并让 Reset all 立即及再次冷启动后保持清空。冻结文件为 `tools/f01-bag-checklist-crash-feedback-v0661.json`，SHA-256 `b0534f81e05ba80fd9897b9279e27599429448886768b74d22beaeffdfebccc1`。预检核对旧 EXE、原包、旧回执、旧候选、旧轨迹、旧任务状态与本版 EXE 的完整哈希，离线回放旧草稿的文件修改；预检没有读取密钥或调用模型。当前 EXE SHA-256 为 `6bc8e6d2349ff1c51f0716466971539977800a37f22281bcec3d011d09c0adbc`。

## 实际结果

打包后的工作台调用 DeepSeek Flash **2 次**，共 **15,416 tokens**（提示 14,603、输出 813）。模型在首次回复中按预先给出的当前方法和整文件 SHA 修改两处 `getSharedPreferences` 调用；工作台对修改后的 APK 自动回编、签名并检查。没有使用应用专用修复脚本。新候选 `build/f01-v0661-bag-feedback-live/candidate.apk` SHA-256 为 `0edc7a72ec1e8e6f14c14547b16ba10b53397cf545c754536e1e928b628b284b`，与工作台下载件、设备安装回读及独立验收输入一致。

Android 16 / API 36 x86_64 验收中，新候选**安装、启动通过**，不再停在前轮的 `VerifyError`；但公开 16 步中的第 5 步失败：点击 Pack Charger 后显示 `Charger: packed`，冷启动后实际显示 `Charger: unpacked`。原包同一步也失败。候选差异显示点击路径增加了 `saveState()`，也新增 `loadState()`，但启动路径没有调用 `loadState()`，`resetAll()` 也未加入持久化清空。工作台将新包标为 `needs_input` 的待验证草稿，验收为 `incomplete`，未执行隐藏 9 步，不能称功能修复成功。第二次模型回复读取了代码；下一轮请求的预算预估超限，工作台自动保留已签名草稿，未得到针对持久化失败的新修改。

证据：`build/f01-v0661-bag-feedback-live/receipt.json` SHA-256 `9190431bdc7aff042df558bdcec6161e85040dbac04c2f339bfbcb6e7f376bd1`；`acceptance.json` SHA-256 `8d3a1ae4b9bda0fda65438574dff7584ed143c9a605976727167a763aa3be7e5`；本轮轨迹 SHA-256 `7e9f05b35f8e26fc2cb1507d2057e448b7595494fbdf2d1e2a060f13267b5fbf`。回执确认中转关闭、EXE 清理、ADB 无设备。首次真实模型任务、前次失败反馈及 v0.6.60 无新候选的续修记录均单独保留。

## 下一步

将定点自动构建后的行为预检也反馈给模型，冻结本轮第 5 步失败证据，在同一任务继续修改。新候选只有通过预先固定的公开步骤和独立隐藏步骤，才可列为功能验收通过；不能以安装、启动或本次 `VerifyError` 消失替代。此轮为已见任务的开发回归，不称未见样本或严格留出评测。
