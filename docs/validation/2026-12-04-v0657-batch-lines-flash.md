# v0.6.57 连续行编辑与受控 Flash 复核

本版处理通用 Agent 的同次回复连续编辑：若模型对同一文件提交两笔 `replace_lines` 且都引用最初读取的 SHA-256，工作台只在前序写入未改变行坐标、第二笔所指原始行段逐行未变、文件仍是本批次自身写入结果时刷新 SHA。行号位移、重叠修改、外部改动与跨回复旧 SHA 继续拒绝。轨迹同时保留模型提交的哈希、实际应用的哈希和核验过的原始行范围。没有加入样本专用业务补丁。本版还为受控 Flash 试验增加显式本地冻结模式；默认仍要求 Git 同步，显式启用时只接受干净且单向领先本地跟踪分支的提交，并在回执标注未发布状态。此次试验的提交 `faacc4e` 已与 `origin/main` 同步，未启用该宽限模式。

## 同版 EXE 与便携环境

| 检查 | 本机证据与结论 |
| --- | --- |
| 自动测试 | Python 共 362 项，360 项通过、2 项因本机 Windows 符号链接权限跳过；Node 13 项通过。新增等行数非重叠编辑、CRLF、行号位移、重叠、外部修改、跨回复旧 SHA 和临时 Git 仓库的离线测试。 |
| 当前 EXE | `dist/Lazarus-Agent.exe` SHA-256 `cb7c58ae85648b9393b367c98a8f35e70517c787fe039548081428d0cf8f6d13`。 |
| 当前目录便携自检与桌面启动 | `build/portable-env-0657.json` SHA-256 `3551f06a9c7a99e4c8ab269120e096a93aca33bb3d5de636d662e1b8b8986472`；`build/desktop-0657.json` SHA-256 `3451e19c2959cc8c727f237e62bc2e1f07e6425717a38284e04a61a7e701abd3`。EXE self-test、内置 Java/ADB/Apktool、窗口和 WebView2 子进程通过受控检查，任务进程及端口已清理；未做视觉布局验收。 |
| 净化便携副本 | `build/f01-v0657-clean-portable/` 共 1,706 文件、4,817,301,365 字节，`old_apk/` 为空且无既有任务状态。复制回执 `build/f01-v0657-clean-portable.receipt.json` SHA-256 `758735a79a7a8830b91f40a2da878cff46eea5267a93d77a9e1369af85ab96a1`；副本自检 `build/portable-env-0657-clean.json` SHA-256 `0cde65e0f1ddcacffc47d8c83b8841ca58e0e9c5b0db422878fe21fa1ae22a85`；受控启动 `build/desktop-0657-clean.json` SHA-256 `6991e018f25146433134fc72f9cfba9c9f9cc8f6e7be82fb554c879d7df8d85c`。这是同机隔离目录复测，并非另一台空环境 Windows 验收。 |

## 真实旧 APK 的离线兼容路径

同版 EXE 对 Sensor Readout 2.4 原包在 Android 16/API 36 x86_64 专用模拟器中复现目标 SDK 过低的安装拒绝；工作台离线规则生成签名包后安装、启动、导出成功，不调用模型。工作台回执 `build/f01-v0657-sensor-offline/receipt.json` SHA-256 `0b4e7cb4e3aec5c8f5dca434a3d7b4da0d8e1bfbc49c295c265a52caadb9952a`，导出 APK SHA-256 `43f8f0b5c0fb387317a5d320493d7ed0c13aed0f8ee5b39a7b354ffdb60e82e3`。全新模拟器独立重装后，设备安装文件哈希与导出件一致，前台进入 `ReadoutActivity`，目标进程日志未见崩溃；独立回执 `build/f01-v0657-sensor-independent/receipt.json` SHA-256 `be71a988834429bd1b0bc32bf68fe21b9c9da2604b12b22a0d813c35c804a8e6`。测试设备已停止。该结果不证明传感器数值准确，也不覆盖 ARM64 真机。

## 限额真实 Flash 功能试验

沿用已冻结且多次用于调优的自有雨伞借还样本和 15 步断言。模型上限为 8 次请求、50,000 tokens；实际发生 **6 次请求、42,638 tokens、1 次成功构建**。工作台回执 `build/f01-v0657-open-feature-flash/receipt.json` SHA-256 `322d6365f784a89c6913b3c0b6ac459679829ddc856cf28db701550d8f60f24f`，候选 APK SHA-256 `2188358bc2c47da40bbb986e530248e6b31fb9b73eb49b855a0e136ba2a4fb88`。候选状态为 `needs_input` / `draft=true`，不是已完成的功能交付。

工作台自动预检在 Android 16 安装、启动该包后，于第 7 步失败：第三次点击 `Lend one umbrella` 后应保持 `On loan: 2`，实际观察到 `On loan: 3`。预检确实把第 6 步点击及两个当前 lambda 方法全文、SHA-256 送入聚焦回复，记录 `modified_method_count=0`；模型随后又读取 `onCreate` 和 `showCount`，仅修改 `res/values/strings.xml` 与 `R$string.smali`，没有改 `LoanActivity` 的借出回调。未触发本版的同批行编辑哈希刷新。下一次完整请求预计超出 token 上限，工作台保存可续修草稿。工作台验收 `build/f01-v0657-open-feature-flash/acceptance.json` SHA-256 `58859098e6b8fb24d681235701607669285c01402fd7a0a284fdab2be787b0ba`；工具轨迹 SHA-256 `2086455f4eec1a43a017db86c3031807388e83b120ca75ed68039c6139d6a7b2`，均位于 Git 忽略的 `build/`。

另一全新 API 36 x86_64 模拟器独立重装同一候选，设备安装文件 SHA-256 与导出件一致，但仍在第 7 步观察到 `On loan: 3`；实际只执行到第 **7/15** 步，后续步骤没有通过证据。复测回执 `build/f01-v0657-open-feature-independent-run.json` SHA-256 `561b24fd77b57b28f888c0a7e52059b5102826ff3b04adf2e23fbfddad287b3b`，终态 `incomplete`，比较字段为 `baseline-check-failed`，表示原包也无法满足候选预期步骤，不能解读为候选通过；设备已关闭。冻结样本已用于调优，即使以后通过也只能算本案例回归，不能当作未见应用迁移成功。

下一工程重点是**通用上下文预算控制**：避免失败预检后的重复全文读取耗尽实施预算，仍让模型掌握实际事件绑定和必要的方法上下文，再用同一 15 步独立重装验证是否发生方法体修改。此处是根据轨迹提出的后续方向，不是已验证的修复。当前版也未完成异机 Windows、Android 16 ARM64 真机、非开发者试用、官方 F01 申报书及赛事平台提交回执。[v0.6.56 记录](2026-12-04-v0656-behavior-focus.md)和其四页方案保留为历史版本；v0.6.57 的方案另行生成。
