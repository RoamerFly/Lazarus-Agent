# v0.6.55 开放功能修改受控 Flash 实测

在提交 `e1523d3e6a2d651ad09b0e0efd01ca4e2a547d3f`、桌面 EXE SHA-256 `323ae2811651e52f5a138680f2011d899ca9bef13544371299168170b502c482` 上，再次运行冻结的自制雨伞借还 APK 用例。原包 SHA-256 `84ff3a524df0db31350262fb1c8336aabe75137cc0bcda46a9828b5d80ba40ca`，用例 SHA-256 `c6fcee5b1c73f84a7de9dbf82b5447ec5d438d76520700be079b7bb5a2f33b70`，基线回执 SHA-256 `ba5ef301c96ce5b7531e072e82f5707c4e37f9774cb1b6f0ff556ea8e12c1a3d`。需求和 15 项 Android 16/API 36 x86_64 行为步骤均未改变：最多借出 2 把，第三次借出显示缺货，归还后可再次借出，冷启动恢复初始状态。

本轮仅使用 DeepSeek Flash，限定最多 8 次请求、50,000 tokens。实际 6 次请求，40,984 prompt、849 completion，合计 **41,833 tokens**；用时 137.9 秒。没有追加付费重试。

| 阶段 | 轨迹与设备结果 |
| --- | --- |
| 静态定位 | Agent 两次追踪界面文字后列出 `LoanActivity` 方法，依次用 `read_method` 读取 `onCreate` 和 `showCount`，又读取类片段与字符串。借出 lambda 最终出现在后续 `read_text` 片段中，但没有被修改。 |
| 初次修改与构建 | 仅在 `LoanActivity` 新增未使用的 `notice` 字段，在 `strings.xml` 新增 `No umbrellas available` 字符串；一次签名构建成功。差异中**没有任何方法体修改**。 |
| 自动行为预检 | 候选在 API 36 安装、启动通过，前 6 步通过；第 7 步期望 `On loan: 2`，实得 `On loan: 3`。新增的 `behavior_recovery` 证据确实返回：失败前点击 `Lend one umbrella`、`modified_method_count=0`、借出与归还两个 lambda 回调的短方法体及当前文件哈希。 |
| 失败后续修 | 模型又读取 `LoanActivity` 的第 96–205 行和第 1–96 行，未修改借出回调。下一次模型请求预计超出本轮预算，工作台自动以 `needs_input` 收尾；本轮没有第二次构建。`same_batch_rebase` 未触发，因为两次成功替换分别作用于 smali 与 XML，不是同一文件的连续编辑。 |
| 独立验收 | 最终草稿 SHA-256 `2eef98c638fa49400f244f5c5141e3050f44821d493380ec1bb222311a589e6d` 与设备安装文件一致；安装、启动通过，15 步只执行至第 7 步，仍观察到 `On loan: 3`。总状态 `incomplete`，功能未通过。 |

本机 Git 忽略证据位于 `build/f01-v0655-open-feature-flash/`：总回执 `receipt.json` SHA-256 `7637d6faa1e54c20d18235ba8c406f6674ac0384cc266cd349a83eec07ac4f96`；独立验收 `acceptance.json` SHA-256 `08cc7b09ab833e2b2d153b60e8cb510ac23223d8027e7109a26a3e503f1672aa`；Agent 轨迹位于工作台任务目录，SHA-256 `cba5d599a3bc754a2e3a90ad607d97e6472a982085f6f19478b133f33c5001d0`。自动预检回执 SHA-256 `63c74a7b4c4878b90a7a082fa201dfcd7e7850fe8e436d41b4e615dbcb51cb7c`。回执确认模型中转、任务 EXE 已关闭，ADB 无设备，清理通过。

与 [v0.6.54 同用例试验](2026-12-04-v0654-open-feature-flash.md)相比，本版模型看到了明确的失败点击和未改方法体证据，实际却仍未对回调落笔；请求数同为 6，签名构建由 2 次变为 1 次，两版均在第 7 步失败。新增的同回复哈希衔接能力在本轮没有被实际调用。该 APK **只能作为待续修草稿**，不能称为功能完成的交付版。此用例已多次用于工程调优，后续即使通过也只能作为本案例回归，仍需新的未见样本验证通用能力。下一阶段应优先处理行为预检失败后的有效上下文和实施预算，并用新用例检查迁移性。
