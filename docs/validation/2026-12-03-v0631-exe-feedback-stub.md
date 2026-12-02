# v0.6.31 发布版 EXE 两轮反馈续修验证

## 范围

2026-12-03 在任务专用 Android 16 / API 36 x86_64 模拟器上，调用已冻结的 `dist/Lazarus-Agent.exe` 工作台 HTTP 接口，导入项目自有的英文茶水计时器 APK。模型端由本机协议桩按固定步骤返回工具调用；没有使用 DeepSeek Key 或产生真实模型 token。本验证检查发布版的工具调用、设备截图反馈、候选版本继承、构建签名和独立行为验收，不能证明模型会自主发现或修复任意问题，也不是原生窗口人工点击验收。

| 输入与产物 | SHA-256 |
|---|---|
| 发布版 EXE | `968b3855183f13d6fb90c77d558bef52603a0de727dd92cd29fd9a3c129df456` |
| 自有原版 APK | `1476a30063a68f27a2e3c10d3d99383aeee0afbf5177e09fbc44f36cc6f237da` |
| 第一轮候选 APK | `2b0f47df0791a116d6c6c733fb17c5f92bb80d7e09024aacbf9219190b47e08b` |
| 第一轮实际设备截图 | `e2bccb62675bd5ae81366add2b86f30f5be76d6101cac0fdd6f96f31b5c78035` |
| 第二轮候选 APK | `a191d9dafb2f38187ddbfdc02f0c9ab7a4435f21391abe03f8041c0a14ab2ea9` |
| 本地完整回执 `receipt.json` | `cb6a1c877f0463fa874fc1f14874d40865eb83f325eb64fb30b52fd339193c8c` |

## 两轮结果

1. 第一轮固定工具序列读取资源、只把 `start_brew` 从 `Start timer` 改为“开始计时”、回编、安装测试、点击按钮并截取设备画面。候选可安装、可启动，但独立四步行为验收判为 `incomplete`，功能项失败。截图可见按钮已改中文，而点击后的提示仍为 `Brew 1 started`。工作台对该候选的“已验收 APK”下载返回 HTTP 409。
2. 同一任务第二轮以第一轮候选 APK 为源；把上一步截图以 JPEG 数据 URI 附在用户反馈中，描述英文提示尚未修复。协议桩收到图像字节，SHA-256 与第一轮实际截图一致。固定工具序列读取资源、把 `active_message` 改为“第%1$d次计时已启动”、回编并安装测试。独立四步行为验收为 `behavior-verified`，安装、启动、功能项均通过；“已验收 APK”下载字节与候选哈希一致。
3. 第二轮记录的源 APK 哈希等于第一轮候选哈希。两轮 `changes.diff` 分别只改上述一条资源；未把未通过候选覆盖成已验收产物。对第二轮 APK 执行随包 `apksigner.jar verify --verbose`，结果 `Verifies`，v1/v2/v3 签名有效。

## 复现与限制

从无 ADB 设备连接的状态开始，在项目根目录执行：

```powershell
E:\A-Environment\Python\Python310\python.exe tools\verify_exe_feedback_stub.py --out build\f01-exe-feedback-stub-recheck
```

脚本会启动隔离工作台与任务专用模拟器，结束时停止本次启动的进程。完整回执和两轮 APK 在 `build/f01-exe-feedback-stub-v0631/`，属于忽略的本地测试产物；源 APK 在 `fixtures/tea-timer/tea-timer-en.apk`。再次执行须使用新的 `--out` 目录。真实 Flash 的失败候选续修、ARM64 真机读数和原生窗口操作仍需单独验收。
