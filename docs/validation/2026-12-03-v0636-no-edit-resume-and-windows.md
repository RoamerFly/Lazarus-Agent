# v0.6.36：无编辑续修与同版 Windows 候选

2026-12-03。v0.6.35 的真实 Flash Sensor Readout “记住上次查看的传感器”试验[未生成候选](2026-12-03-v0635-flash-persistence-and-continuation.md)，但留下了方法定位。v0.6.36 将**同一 APK 哈希且有成功只读工具结果**的失败轨迹也标记为可续修；用户点击“继续修复”时，只把有限的文件、搜索位置和方法签名传给下一轮模型，不传原始 APK 代码或其中的指令。已编辑草稿仍按原文件哈希回放，编辑前仍须重读当前源码。这个机制适用于任意 APK 的对话续修，不包含 Sensor Readout 专用补丁。

完整 255 项 Python 测试通过，含无编辑轨迹恢复、来源哈希不匹配拒绝、原始 APK 文本不进入续修摘要及工作台 API 续修测试。打包版 `dist/Lazarus-Agent.exe` v0.6.36 SHA-256 `e3060af75b06192886d3ec13d541df1d86d074801d59bfc956920650b5169ed6`；受控 `--self-test` 退出 0，报告 SHA-256 `9049e0c2c30e3522c730c489ff002723825c7849a18436357f8f1fea9a550962`。

使用**自有计时器 APK 与本地脚本端点**做两项打包版验证，真实模型调用为零：

1. `tools/verify_exe_no_edit_resume_stub.py` 令首轮只读 `MainActivity` 方法列表，然后故意使模型端点报错。工作台 API 返回红色失败信息并保留无编辑分析轨迹；脚本通过与“继续修复”按钮相同的消息接口发送续修请求，下一轮实际收到 245 字符的方法定位摘要，随后正常结束分析。本项是 API 级验证，没有人工点击界面。回执 `build/f01-v0636-no-edit-resume-stub/receipt.json` SHA-256 `24dbcbc121e056c92c9910294a99f12ec8b38e3c679676e25694c9095ed722f8`。
2. 现有本地工具协议桩在同一 EXE 上完成自有计时器改字、回编、Android 16 模拟器安装与独立行为验收，候选 SHA-256 `427b7712ed8cc01070b05f53fb8aa203a508e30c8759fde3d5502ba53e76d810`，状态 `behavior-verified`。回执 `build/f01-v0636-final-agent-stub/receipt.json` SHA-256 `e84a46b6f9ab9a84c8970e75ddc8404d5d90acb8a120f5d1e05725f586aa836e`。测试结束时 ADB 无设备。

这两项验证证明打包后的续修和工具链协议运行，**不证明真实 Flash 会自动完成复杂功能改造**；v0.6.36 尚未进行真实模型续修。

本机 Windows 候选 ZIP 为 `交付/2026-12-03-当前版候选/Lazarus-Agent-windows-x64-online-v0.6.36.zip`，624,134,016 字节，SHA-256 `decec32f8455a7cceac3daaf5f44aa1f3aca15f72a46a082b852d36328335399`。包内 262 个文件通过逐项哈希核对；隔离解压后 EXE 自检退出 0、版本 0.6.36，未借用开发机 Android SDK 或 Java，附固定版 WebView2。验证回执 `build/public-windows-verification-0.6.36.json` SHA-256 `b3a1291f9c0593bdf7eedd62d2f03d7130bb932382f033173d7fad3e99181f30`。这是**本地在线环境候选**，首次使用仍需按需下载 Android 环境；尚未上传新的 GitHub Release，也未在另一台空环境 Windows 主机验收。当前公开下载仍为 v0.6.31，正式 F01 材料也仍绑定该公开版。
