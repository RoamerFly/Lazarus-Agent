# v0.6.36 Sensor Readout：Flash 续修草稿与模拟器对照

2026-12-03，按[预先冻结的协议](../science-superpowers/preregistrations/2026-12-03-f01-v0636-sensor-resume.md)对同一 Sensor Readout V1 续修。用户暂缓 USB 真机连接，因此只使用 Android 16 / API 36 x86_64 专用模拟器。`old_apk/Sensor-Readout-2.4.apk` SHA-256 为 `75b6eef24b1a236ca597396158d1e1089dc3879e65720c9d4703062639b80ed7`；受测 Windows EXE v0.6.36 SHA-256 为 `e3060af75b06192886d3ec13d541df1d86d074801d59bfc956920650b5169ed6`。

## 真实 Flash 续修

在上轮无编辑失败轨迹上，`deepseek-flash` 非思考模式本轮返回 5 次，供应商用量 47,082 tokens（提示 45,471、输出 1,611）。模型读取既有方法并成功修改了 `ReadoutActivity.smali`、`OverviewActivity.smali`：详情页记录传感器索引，首页冷启动读取索引，确认索引在当前列表范围内后跳到详情。请求下一次模型响应前触及本轮 50,000 tokens 预算，**模型没有调用构建或发布候选**。原始回执 `build/f01-v0636-sensor-persistence-resume-flash/receipt.json` SHA-256 `966038189e255e4b2ed652429b6a42d8e526af52c0dd1b0f88fefe6a8bb250bc`；编辑轨迹 `build/f01-v0636-sensor-persistence-resume-flash/storage/data/jobs/66667368a8b648c5bd4d07879f1db37b/feature-candidates/002205d0ae974f0e8cbf9882f162190a/agent-trace.json` SHA-256 `985a3b06f75fe97b68f65ec464b0f280e761fcfe26af2e2a0683322791f5321f`。Key、原始轨迹和第三方 APK 只在本机忽略目录。

## 离线重放与独立行为验收

用产品的通用 `_resume_draft` 严格按源 APK SHA 和两处编辑后哈希回放模型草稿，再用 `Session.build()` 回编、对齐、签名。构建通过。随后由 `agent_acceptance.verify` 在全新专用模拟器会话对同一 V1 和修改包执行四步：点击 `Goldfish 3-axis Accelerometer`、预期详情 `RESTART`、强制结束并冷启动、再次预期 `RESTART`。

原 V1 安装、启动和前两步通过；冷启动后最后一步失败，返回列表。模型草稿修改包安装、启动、四步全部通过。冷启动后验收界面树同时包含 `Goldfish 3-axis Accelerometer`、`INFO` 和 `RESTART`，表明回到原传感器详情。修改包 SHA-256 为 `ff3c51eb7264bace431248f7d0bcd46f46884d0ff385539a1367661bbbf6c38d`，186,442 字节；本机试装文件为 `artifacts/verified/Sensor-Readout-2.4-Flash续修记忆传感器-Android16模拟器.apk`，复制前后哈希一致。验收回执 `build/f01-v0636-sensor-draft-offline/acceptance.json` SHA-256 `68719cedd6ad3a4c16a91a4a8007cf09b703fd40f3ccd9a7c5ed1032d622f514`。测试结束后专用模拟器已停止。

这一结果证明**真实模型写出的两处代码在离线恢复后可以回编，并在 Android 16 模拟器完成指定行为**。它不是“真实模型本轮自行构建、测试和发布”的成功案例。当前实现按传感器列表索引恢复；如果一个传感器消失但另一个传感器占用原索引，仅靠范围检查可能打开错误传感器。该边界未在模拟器重现，也未在 ARM64 真机验证。

## EXE 工作台发布路径的阻碍

`tools/verify_exe_sensor_draft_checkpoint_v0636.py` 使用本地脚本模型端点，原计划让同版 EXE 自动恢复上述真实草稿、自动回编，再由脚本调用 `finish candidate`，由工作台独立验收。脚本没有生成修改，也不计真实模型调用。第一次严格要求两次独立签名的 APK 字节哈希相同，过度约束；改为按本轮构建哈希跟踪并核对两处改动后，后续受控启动遇到系统盘空间耗尽。Windows C 盘空闲 0 字节，工作台返回 `[Errno 28] No space left on device`，因此**没有 EXE 工作台发布候选或独立验收回执**。系统策略拒绝了清理本轮三个临时 `_MEI` 解包目录的命令，拒绝信息为 `blocked by policy`；未改用其他方式绕过。验证脚本现已加系统盘至少 1 GB 的启动前检查，临时解包目录改到本机 `build/`，待系统盘释放空间后再运行。

复现完整 EXE 路径前，需先释放系统盘空间；随后在新的忽略目录运行：

```powershell
E:\A-Environment\Python\Python310\python.exe tools\verify_exe_sensor_draft_checkpoint_v0636.py --out build\f01-v0636-sensor-draft-exe-checkpoint-final
```

模拟器证据不能替代 Android 16 ARM64 真机安装、传感器读数和长期使用验证。真机重连后应以同一试装 APK 哈希继续，不应把本轮离线构建包误标为工作台 EXE 已发布包。
