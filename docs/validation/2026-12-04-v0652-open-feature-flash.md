# v0.6.52 开放功能修改受控 Flash 复测

在提交 `8038b31` 和桌面 EXE SHA-256 `d2171dab45e708c9f596859673e3b87fe717ed9ab4582ae04933edfba0a7c51b` 上，复用冻结的自有雨伞借还 APK、原版行为基线和 Android 16/API 36 x86_64 的 15 步功能断言。预检核对了原包、用例、基线、EXE 和洁净提交。此轮仅使用 DeepSeek Flash，限制为最多 8 次请求、50,000 tokens；没有追加模型复测。

| 检查 | 实测结果 |
| --- | --- |
| 模型与构建 | 实际 7 次请求；44,643 prompt、950 completion，合计 45,593 tokens；134.2 秒；两次签名构建。 |
| 定位与首次预检 | 通用文字追踪从 `Lend one umbrella` 和 `Return one umbrella` 找到资源 ID 及 `LoanActivity.onCreate` 静态引用。模型先新增 `No umbrellas available` 资源，首次候选自动行为预检在第 7 步发现借出数仍为 3，预期为 2。 |
| 失败反馈后的修改 | 模型又读取了借还回调所在 smali 片段，但只新增 `notice` 字段声明，没有修改借出计数或回调控制流。第二次构建由预算收尾触发，结果正确标为 `needs_input`、待验证草稿，未宣称功能完成。 |
| 独立验收 | 最终候选 SHA-256 `b7918b2cdaab2b1a45abc095c4b5bbaff01427dfdcdccd01478961604927e0e9` 可安装、启动，设备端安装哈希一致；第 7 步实际仍为 `On loan: 3`，未满足 `On loan: 2`。验收状态 `incomplete`，15 步没有全部通过，因此没有可交付的该功能修改 APK。 |
| 收尾 | 模型中转、EXE 和专用模拟器已结束，ADB 无设备；清理回执通过。 |

本机证据位于 Git 忽略目录 `build/f01-v0652-open-feature-flash/`：总回执 SHA-256 `23352b14f1b7c7365ca84bc506c6745706a50b04709e2a0d5aed10cf98d81c27`；独立验收回执 SHA-256 `7e5d63f9b4eee5e271779e8ac8cebc90bb748d0693792533931f030b9a3c2876`；Agent 工具轨迹 SHA-256 `52696c88ecb67373d88a216484edf5e1cf85b89d8544dbc0594d90fe61a68e9c`。这轮证明静态文字定位和首次失败预检已接通，同时表明它们尚未让 Flash 在当前预算内完成行为代码。下一阶段应通用地关联界面控件、监听器和事件回调，先离线验证定位质量，再安排新的限额真实模型验收。
