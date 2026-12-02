# v0.6.31 发布版 EXE：本地模型协议桩验证

2026-12-03。用户暂缓连接真机时，先完成 [Sensor Readout 同包模拟器复测](2026-12-03-sensor-flash-emulator-repeat.md)，再用不联网、不读取 API Key 的本地脚本检查发布版 EXE 的对话修改工具链。这是**打包与接口自检**，脚本按固定顺序返回工具调用，不具备需求分析能力，也不计入真实 Flash 智能体成绩。

测试从 `dist/Lazarus-Agent.exe` 启动独立工作台，EXE SHA-256 `968b3855183f13d6fb90c77d558bef52603a0de727dd92cd29fd9a3c129df456`。本地协议桩占用随机回环端口，工作台读取进程级 `REVIVER_MODEL_URL`、`REVIVER_MODEL=local-tool-stub`，未提供密钥。通过该 EXE 的 HTTP 接口导入团队自制计时器 APK，源 SHA-256 `1476a30063a68f27a2e3c10d3d99383aeee0afbf5177e09fbc44f36cc6f237da`。此轮没有从原生 WebView 页面点击发送，也没有真实模型推理。

协议桩依次返回 `read_text`、`replace_text`、`build_apk`、`test_apk`、`finish`。五次调用均成功，一次构建；仅修改 `res/values/strings.xml` 中按钮和动态计次提示，保留 `%1$d` 占位符。发布候选经 EXE 下载，SHA-256 `d6f67353a50adf8dcd9a6e8be00cb357e92743ead9e0b142497406ec18df91bc`，设备安装包回读哈希相同。随包 `apksigner.jar verify --verbose` 检查 v1、v2、v3 签名均为 true。

独立 Android 16 / API 36 x86_64 验收为 `behavior-verified`：原包安装和启动通过，但四步中文行为失败；候选安装、启动、点击“开始计时”、看到“第1次计时已启动”、再次点击、看到“第2次计时已启动”全部通过。这个结果证明发布版 EXE 能执行该套工具、生成并下载可安装 APK，以及在模拟器上运行固定的验收步骤；它不能证明模型会自主选择这些工具，亦不能替代第三方旧 APK 或 Android 16 ARM64 真机验证。

原始回执在本机忽略目录 `build/f01-exe-agent-stub-v0631/`：`receipt.json` SHA-256 `390299db720022e906036dfcdd7f16122df284a4e4bf5e64091767dcf688bb4f`；任务中的 `agent-trace.json` SHA-256 `a23cf6414dc90d812c28521417551b529a15251732780b0e6f6b3eed28d3449b`。退出后该 EXE 和专用模拟器均已停止，ADB 设备列表为空。复现脚本为 `tools/verify_exe_agent_stub.py`；它检查冻结的 EXE 与源包哈希，要求开始时无已连接设备，并使用一次性隔离输出目录。

```powershell
E:/A-Environment/Python/Python310/python.exe tools/verify_exe_agent_stub.py `
  --out build/f01-exe-agent-stub-v0631-replay
```

后续同版真实模型验证仍需要在发布版 EXE 的原生页面中发送需求，保留模型请求、工具、APK 与独立验收同一任务的回执；本轮协议桩不填补这项证据。
