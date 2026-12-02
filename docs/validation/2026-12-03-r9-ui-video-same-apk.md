# 当前 EXE 页面录像与同包复测

以 `dist/Lazarus-Agent.exe` SHA-256 `43f7422e33b336b34c4dc46b91e6324118089463de47e668f8711378055436e0` 在隔离存储中提供工作台页面。无头 Edge 实际点击 Android 16 目标、上传 Sensor Readout 2.4、运行原包、修复并验证、从“版本与下载”导出。原包默认安装错误为 `INSTALL_FAILED_DEPRECATED_SDK_VERSION`，修复包安装与启动退出码均为 0，页面脚本错误列表为空，录制后 EXE 及端口正常退出，`forced_stop=false`。

原始录像在本机 `build/f01-r9-sensor-ui-video3/same-exe-workbench.webm`，64.04 秒，SHA-256 `a1e3edda4371c8c407868715ee59fd28638c07428510da5244dfde77649478e3`。精剪版 `同版界面操作精剪.mp4` SHA-256 `1700e95ce8814f6657e2cf676f677fc57c7a04d968b911ddbbc2d843127f2565`；仅保留原片的 `0.00–7.55`、`49.05–55.05`、`57.42–63.56` 秒，其余等待被删去。制作脚本 `tools/make_r9_ui_highlight.py`，清单记录原片、精剪、界面回执、独立功能复测的哈希。两份视频和清单已复制到本机 `交付/2026-12-03-Sensor-Readout-当前版复测/`。

录像中导出的同一 APK 为 `Sensor-Readout-2.4-Android16-录屏同包.apk`，SHA-256 `c2b9661b27fd8b458e8d5c828680c39459a47719cd97bd989460372c4852ff3b`；`apksigner` 验证通过 v1/v2/v3，签名证书 SHA-256 `218fbd1501404511ef63f770f2e01118a7d1635c6474a4947afa4cd97d12232e`。在重新启动的 API 36 x86_64 模拟器独立安装、进入 `de.onyxbits.sensorreadout.ReadoutActivity`，截图可见加速度图表、X/Y/Z 图例和采样率；限定 PID 日志未见崩溃。原始回执位于本机 `build/f01-r9-sensor-ui-video3/receipt.json` 和 `build/f01-r9-sensor-ui-video-functional/receipt.json`，选取文件复制到上述交付目录。

本录像是真实界面按钮流程，但操作载体是 EXE 提供的页面和无头 Edge，**不是原生 WebView 人工点击的屏幕录像**。当前 Windows 会话显示锁屏，原生窗口虽然已启动且可读取辅助功能树，无法取得可信的前台点击视频；本次受控测试实例已关闭。原包与修复包的模拟器验证不证明 Android 16 ARM64 真机传感器读数，也不证明本轮使用模型修复了任意自然语言需求。待手机重连及桌面解锁后分别补充真机和原生窗口验收。
