# Sensor Readout：真实 Flash 视觉反馈续修（探索性）

日期：2026-12-02。此记录在[冻结的反馈任务](../science-superpowers/preregistrations/2026-11-29-f01-sensor-feedback.md)之后追加了明确的续修提示和截图工具，属于工程探索性验证，**不并入原冻结评测或同条件对照的成绩**。样本为本机 `old_apk/Sensor-Readout-2.4.apk`，SHA-256 `75b6eef24b1a236ca597396158d1e1089dc3879e65720c9d4703062639b80ed7`。模型只用 DeepSeek `deepseek-flash`，密钥未进入仓库或交付物。

## 失败证据与能力补全

原版 targetSdk 17，在 Android 16 默认安装被拒。首轮真实 Flash 候选可以安装和查看传感器，但高分辨率详情页的图例、采样率不可见。模型在此前真实失败草稿 ID `66782e6ad5a4486f8b2cd0b81ee6b372` 中自行删除 `ReadoutActivity.onTick` 的重复 `setContentView`；这组修改经离线构建与模拟器复核有效，但当轮未构建发布。

工作台新增通用 `capture_screen` 工具：仅提供给已安装当前候选且支持视觉输入的模型，在专用测试设备截取当前画面，压缩到最长边 1280 像素、最多 2 MB；每轮最多三张。设备当前图像作为模型视觉消息发送，工具轨迹只保存截图文件名、尺寸和 SHA-256，不存 base64。模型可结合 `device_action` 的界面树和 `read_runtime_evidence` 的应用 PID 日志检查画布、图表、图片和弹窗。构建预算到达时的收尾判断也会带入最后一张截图及运行日志是否含 `FATAL EXCEPTION` 的摘要；没有足够行为证据时不能直接发布。

在真实模型前，使用**无模型 API 的工具调用桩**对同一 Flash 修改草稿做工作台完整回放：自动构建、模拟器安装、点击加速度条目、截图、读运行日志、结束、候选 HTTP 下载。候选、文件和下载 SHA-256 均为 `86239fce982f286496a0dd8b3084fa99678831ad66fd7e43c7bfe484cdb6f918`，截图 `device-screen-1.jpg` 可见 X/Y/Z 图例及采样率。回执在忽略目录 `build/f01-p1c-static/offline-screen-replay-receipt.json`，模型用量为 0；**这只证明工具链，不算真实智能体成绩**。

## 真实 Flash 工作台续修

实验性用户指令为：从上轮已经修改的草稿继续，基于自动构建结果调用 `test_apk`、点击加速度条目、`capture_screen` 查看图表和图例，再读运行日志；证据足够则 `finish candidate`，否则如实结束。试验进程设置 70,000 token 总上限，首轮候选和已修改草稿的哈希保持不变。这条附加指令与原冻结反馈不同，所以本轮单独报告。

真实运行轨迹 ID `1791f7444ec34e559e6eb8e54f50f966` 保存在本机忽略目录 `build/f01-p1c-static/flash-workbench-storage/data/jobs/2ab1f882aeff40dd8d4be6b76f7948fa/feature-candidates/`。工作台从原 Flash 草稿恢复两个文件的修改，自动构建一次；Flash 自行调用 `test_apk`、`device_action tap_text`、`capture_screen`、`read_runtime_evidence`，最终调用 `finish candidate`。共 6 次模型请求，供应商报告 prompt 67,691、completion 1,118、total 68,809 tokens。轨迹中的截图工具成功，截图 SHA-256 `af59d499f691da22ba4e0f0e4ffa8667067267ea6d60f9e03d2df1d5c06cbfe7`；轨迹 JSON 不含截图 base64。

工作台发布候选 SHA-256 `50bda66e12092eb0a0c8ac5e47a7c94fff5c046e5bc8b78c801ede81f5fc7711`。模拟器为 Android 16 / API 36 x86_64；安装包回读哈希与候选一致，安装、启动退出码均为 0。模型点击加速度条目后，UI 树中采样率 `Samplerate: 1/100 ms` 可见；设备截图还可见 X/Y/Z 图例、曲线和采样率分别处于图表与页脚。模型读到的应用 PID 日志未显示该次操作的 `FATAL EXCEPTION`。

工作台的独立验收报告状态为 `behavior-verified`，但它提交的自动断言只检查首页 `Goldfish 3-axis Accelerometer`；原首轮候选也通过该断言，比较结论为 `baseline-already-passed`。因此此自动断言**不能证明详情页排版得到改善**。排版证据来自本轮设备截图与以下人工复核，不把首页断言误写为详情页增益。

经工作台 HTTP 下载后保存的本机可试包为 `artifacts/verified/Sensor-Readout-2.4-Flash工作台反馈修复-Android16模拟器.apk`，下载内容和文件 SHA-256 均与上述候选一致。在同一专用模拟器独立重新安装，并临时设为 1260×2800、480 dpi：进入 `ReadoutActivity`，崩溃缓冲区为空，截图 `build/f01-p1c-static/flash-published-detail-2.png` 可见分开的图例与采样率。两帧图表区域有 1,122 个像素变化，证明画面持续更新；模拟器的传感器数值可能恒定，不能据此推断 ARM64 真机的读数正确。设备回执 `build/f01-p1c-static/flash-published-device-receipt.json` 保留在本机忽略目录。

### 独立截图判定

使用仓库中的 `tools/evaluate_sensor_visual.py` 对同一 1260×2800 分辨率的首轮候选、规则对照及修复候选两帧截图复核。脚本只检查截图，不读取 APK 或模型轨迹；在底部 25% 画面用 RapidOCR 识别 `Samplerate` 与 X/Y/Z Axis 文本框，置信度门槛 0.55，要求图例底边与采样率顶边至少相隔 12 像素；另在图表区域比较蓝色轨迹像素，两帧至少变化 100 像素。该评测脚本是案例验收器，不参与产品的 APK 修复。

本机运行结果：首轮候选未识别到底部三轴图例及采样率；规则对照四项可识别，但图例与采样率的纵向间隔为 **−63 像素**；Flash 修复候选四项可识别，纵向间隔为 **+53 像素**，两帧蓝色轨迹变化 **742 像素**。四个预设断言全部通过。把两帧替换成同一张时，变化数降为 0 且判失败；把修复图误作首轮图时，“首轮排版失败”断言也判失败。脚本使用 RapidOCR 1.2.3、OpenCV 4.10.0.84、NumPy 1.26.4。原始 JSON `build/f01-p1c-static/sensor-visual-evaluation.json` SHA-256 `b24c28adbf03567193d141827ecbcb773f588511507ff8644fc079fb2beb7538`，只保存在本机忽略目录；OCR 误读仍需人工查看原图。

在已按 `requirements.txt` 安装依赖的 Python 环境中复跑：

```powershell
python tools/evaluate_sensor_visual.py `
  --first-round build/f01-p1c-static/flash-first-candidate-feedback.png `
  --rule-control build/f01-p1c-static/floor-emulator-large-detail.png `
  --repaired-first build/f01-p1c-static/flash-published-detail-1.png `
  --repaired-second build/f01-p1c-static/flash-published-detail-2.png `
  --report build/f01-p1c-static/sensor-visual-evaluation.json
```

### 重新冷启动模拟器复跑（2026-12-02）

在用户暂未重新连接 USB 真机时，重新冷启动**任务专用** `ReviverBench36` 模拟器，使用上述工作台下载的同一 APK 做独立设备复测。APK SHA-256 仍为 `50bda66e12092eb0a0c8ac5e47a7c94fff5c046e5bc8b78c801ede81f5fc7711`。运行设备回报 API 36、`x86_64`；安装、冷启动、点击加速度条目和两次截图的退出码均为 0；当前 Activity 为 `ReadoutActivity`，崩溃缓冲区为空。脚本退出时停止其创建的模拟器。

本次原始回执 `build/f01-p1c-static/fresh-emulator-2026-12-02-device-receipt.json` SHA-256 为 `927f3d379e1888f3e6c75e403baa3b3d4f17c7f856e47bbe3b72e701a2024c19`。两张详情页截图的 SHA-256 分别为 `83b87702fe7b2d46d0862a1ce3b969b882378ac99110860a5f9cda40635aac61` 和 `2e8c6975cc713654d7e5bc0404f314609e241d237d01192a41a3943d77ed3a67`。重新运行独立 OCR 与图表判定后，四项断言仍全部通过，图例到采样率间距 **52 像素**，两帧蓝色像素变化 **719**；新报告 `build/f01-p1c-static/fresh-emulator-2026-12-02-visual.json` SHA-256 为 `6f4290399967889bc9d198937fdab0f9245c30c282558e4743909f8c735e117c`。截图人工查看亦能分辨 X/Y/Z 图例和采样率。原始 PNG、JSON 保存在本机忽略目录。

```powershell
python build/f01-p1c-static/probe_draft_device.py `
  --apk artifacts/verified/Sensor-Readout-2.4-Flash工作台反馈修复-Android16模拟器.apk `
  --prefix fresh-emulator-2026-12-02

E:/A-Environment/Python/Python310/python.exe tools/evaluate_sensor_visual.py `
  --first-round build/f01-p1c-static/flash-first-candidate-feedback.png `
  --rule-control build/f01-p1c-static/floor-emulator-large-detail.png `
  --repaired-first build/f01-p1c-static/fresh-emulator-2026-12-02-detail-1.png `
  --repaired-second build/f01-p1c-static/fresh-emulator-2026-12-02-detail-2.png `
  --report build/f01-p1c-static/fresh-emulator-2026-12-02-visual.json
```

设备探测脚本依赖本机 `dist/env` 的 Android SDK 和 JRE；截图判定脚本需 Python 环境安装 RapidOCR、OpenCV、NumPy。该复跑证明同一候选在 **API 36 x86_64 模拟器**上可安装并显示预期页面；模拟器不能替代 ARM64 真机与真实传感器读数验证。

## 尚未满足的范围

- 这是基于已知模型草稿和补充提示的探索性闭环；冻结任务的同条件一次构建对照尚未完成，不能声称 Agent 相对基线的胜率提高。
- 仅验证 API 36 x86_64 模拟器。Android 16 ARM64 真机、USB 预览下的同一 APK 操作及真实传感器读数仍待手机重新连接。
- Sensor Readout 为第三方旧 APK；再分发许可未核实前只用于本机测试，不进入公开参赛包。
- 当前桌面 EXE 与方案、视频、评审包尚未重新冻结为同一最终版本；本记录为后续交付提供原始证据。

## 同模型一次构建对照的限额结果

按 2026-11-29 冻结计划，另对原始 APK 输入第一轮任务、第二轮反馈原话及首轮问题截图，运行 DeepSeek `deepseek-flash` 的一次构建对照：首次调用构建后立即停止，不向模型返回构建或设备反馈；总 token 上限为 70,000。该对照在首次构建前就达到上限：7 次模型请求，prompt 73,578、completion 832、total 74,410 tokens（完整响应结束后检查上限），2 次 `list_files`、2 次 `search_text`、9 次 `read_text`，0 次修改、0 次构建、无候选。原始回执 `build/f01-p1c-static/sensor-one-build-control/receipt.json`，工具轨迹 `agent-trace.json` SHA-256 `f05e8e6468b37314a76c03c361b3b5d1ecdb16dadf0050825bc3e0d8c043bd05`，只保存在本机忽略目录；试验脚本 `build/f01-p1c-static/sensor_one_build_control.py` 亦在本机。反馈图像 SHA-256 `5f44fbd1c4f3e653be5c05d23b29d6e47988c9a69747f4878e22099d6345f839`。

这项对照输入在最初就包含截图，优于 Agent 首轮的信息；但成功的探索性 Agent 路径使用已由前序真实模型修改的草稿、额外续修提示和多轮历史，而对照从原包起步且没有构建反馈。**两者条件不同，不能以 1 比 0 宣称胜率或因果增益。**这一结果只说明此次限额的一次构建对照未产出 APK，并保留在完整评测分母中。
