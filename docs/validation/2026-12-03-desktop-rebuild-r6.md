# 2026-12-03 Windows 候选 r6 与智能体上下文改进

## 真实模型结果与本轮改动边界

同源截图反馈 v1—v4 仍全部未生成新候选。v4 的原始轨迹中，`list_methods` 已返回 `onTick` 和 `setContentView`，但模型在长上下文压缩后重复读取已看过的两个布局 XML。离线重放前六条 v4 工具结果，旧摘要保留方法线索，却没有任何布局控件结构。本轮通用地将已读 XML 的有限标签、控件 ID 与文本引用写入压缩摘要，修改前仍要求重新读取原文。离线重放摘要长度 2,450 字，保留 `onTick`、`setContentView`、`verboseView` 和布局标签，不保留完整 `onCreate` 方法。**没有用这项改动进行新的真实 Flash 调用，不能宣称修复成功或优于一次构建。**

## Windows 程序

首次 r5 受控启动中，接口和窗口已出现，但立即关闭窗口造成 WebView2 初始化 `E_ABORT`；这是测试过早收尾。等待 WebView2 进程稳定后，再次运行发现窗口关闭后 Uvicorn 无限等待后台请求，需强制清理。r6 将 Uvicorn 的服务收尾限制为五秒：桌面程序先等待已接收的修复任务释放 `operation` 锁，再对残留 HTTP 请求做有界收尾。隔离启动脚本位于 `tools/verify_desktop_startup.ps1`，每次使用新存储目录和独立端口。

| 检查 | r6 结果 |
|---|---|
| 单元测试 | 237 项通过，1 条重复 ZIP 条目拒绝测试的预期警告；`build/f01-pytest-2026-12-03-r6.xml` SHA-256 `b008adb3eee67798236e81435cddc08faefa3a88c599ac153b4001a24f1851e7` |
| Windows EXE | PyInstaller 构建成功；`dist/Lazarus-Agent.exe` SHA-256 `7eba588314a989ce4f26fde318a867592d891d73eb9de06ad2a9deaaf39a14c0` |
| 无窗口自检 | 退出码 0；`build/f01-exe-selftest-2026-12-03-r6.json` SHA-256 `d84cd510b3fd8fe62b1b278ebd2fcb4b1d9cb3d9ecbc3056950c340d5c06acf0` |
| 便携环境 | 剔除开发机 PATH，1261 个文件哈希及内置 Java、ADB、Apktool 均通过；`build/f01-portable-verification-2026-12-03-r6.json` SHA-256 `1a1c3b9445aab9587d3c98c8df40f147814c0222c67c5e7109147ca42bb84001` |
| 隔离启动 | 本地配置与首页响应、原生窗口、WebView2 进程均出现；WebView2 初始化无错误。关闭后服务记录完成、任务进程及端口清空，未强制终止。`build/f01-r6-desktop-smoke.json` SHA-256 `3b03f5b42dbc5dfafaec4902b015513d2b27ca3f4bc3b1741fe1eb283b1cf9ed` |

服务关闭时日志记录对一个未结束 HTTP 请求的超时取消及 `CancelledError`，随后正常完成关闭。这说明退出不再无限挂起，但不代表请求本身正常完成。受控启动未捕获可见窗口画面，也没有完成点击操作、真实空环境 Windows 迁移或同版演示视频。

Android 16 x86_64 的 Sensor Readout 候选复测仍以[独立模拟器记录](2026-12-02-simulator-replay-r3.md)为准；ARM64 真机和真实传感器读数待手机重新连接后验收。官方 F01 申报书 DOCX 仍未取得，当前 PDF 与源码复核 ZIP 不是必填栏位的正式提交包。
