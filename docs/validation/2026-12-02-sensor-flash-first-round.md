# Sensor Readout 2.4：Flash 首轮工作台修复

日期：2026-12-02。此轮执行的是[事先冻结的任务](../science-superpowers/preregistrations/2026-11-29-f01-sensor-feedback.md)第一段。模型仅使用 DeepSeek `deepseek-flash`；密钥由本机文件注入进程环境，未写入项目或报告。通过 `FastAPI TestClient` 调用工作台实际的导入及对话接口，未声称人工点击桌面窗口。

## 环境和输入

- 重启后 `emulator.exe -accel-check` 返回 `WHPX(10.0.26300) is installed and usable`、退出码 0；Android 16 / API 36 x86_64 专用模拟器可启动。
- 输入：`old_apk/Sensor-Readout-2.4.apk`，SHA-256 `75b6eef24b1a236ca597396158d1e1089dc3879e65720c9d4703062639b80ed7`。
- 工作台任务 ID `2ab1f882aeff40dd8d4be6b76f7948fa`，首轮候选 ID `f593112800ac42e2a044c310754cd161`。提示词与冻结文件相同。
- 原包在同一 API 36 模拟器默认安装失败：`INSTALL_FAILED_DEPRECATED_SDK_VERSION`，要求 target SDK 至少 24，原包为 17。

## Agent 行为与结果

- Agent 发起 44 次工具调用，其中 6 次错误后继续调整；包括 3 次构建、3 次安装测试、2 次设备操作。它修改了 `AndroidManifest.xml` 和 `ReadoutActivity.smali`，没有引入 Sensor Readout 专用规则脚本。
- 最终候选 SHA-256 `09405311377eda664f93922725d2ffc3ed319381013f7dda5cf8a2f0765348e8`。模拟器安装 `Success`，设备内 `base.apk` 拉取哈希与候选一致，包管理器记录 `targetSdk=36`。
- 首页显示模拟器报告的 Goldfish 加速度计、陀螺仪等传感器。点击加速度计后进入 `ReadoutActivity`。两张相隔 3 秒的模拟器截图在图表区域有 624 个像素变化，横向曲线延长；回到桌面、从最近任务返回后，相隔 3 秒的两张图表截图有 41,078 个像素变化。原始模拟器传感器数值可能恒定，因此这些画面证明绘制仍在推进，不能单独证明实际测量值随运动改变；代码路径仍从 `SensorEvent.values` 读取数据。
- 工作台独立验收显示原包安装失败、候选安装及冷启动通过。其自动交互步骤仅检查首页标题；详情页、图表和后台恢复是上述另外进行的设备操作与截图检查，不归入该自动步骤的通过数。

候选文件保存在本机 `artifacts/verified/Sensor-Readout-2.4-Flash首轮-Android16模拟器.apk`。原始工作台状态、工具轨迹、修改差异和截图保存在被忽略的 `build/f01-p1c-static/`，不随 GitHub 推送。

首轮记录时构建的 `dist/Lazarus-Agent.exe` SHA-256 为 `e5e7bdd44db6f10aee583bfb2ea1e50fb8753660174e7daeeefcb4aa71d89ec2`，此后已再次重建，当前哈希见[截图反馈记录](2026-12-02-sensor-flash-screenshot-feedback.md)。首轮构建的无窗口便携自检退出码 0，1261 个环境文件通过清单哈希校验，内置 Java、ADB 和 Apktool 均返回 0；验证记录位于本机 `build/f01-p1c-static/portable-after-flash.json`。该自检验证启动与随包工具，不等于整包在另一台空环境电脑完成实测。

## 边界与下一步

本轮在 Android 16 x86_64 模拟器完成，尚未在重启后重新连接的 ARM64 真机上验证该候选。底部采样率与 X/Y/Z 图例重叠的反馈需要在首轮候选的真机截图上复现后，按冻结文本进入同一任务第二轮。模型原始 token 使用量此轮未保留；本轮后已给 Agent 增加调用次数、token 用量与构建次数记录，供后续轮次计量，不能倒填本轮用量。

后续在模拟器调整到 1260×2800、480 dpi 后观察到[底部信息不可见的回归](2026-12-02-sensor-flash-screenshot-feedback.md)。因此首轮结果仅支持安装、启动、传感器列表和曲线推进，不应称为完整功能修复。
