# 2026-12-02 Windows EXE 受控启动验证

本次只验证当前 EXE 的本地服务、原生窗口建立和退出清理。程序使用隔离数据目录 `build/f01-r3-desktop-smoke-storage` 与端口 18867，模型环境变量置空；没有调用模型、没有操作手机，也没有重复启动。原始回执为本机忽略文件 `build/f01-r3-desktop-smoke.json`，SHA-256 `e55fa79c0bf821e10d1831df15d231891840910b5992253c2a59634a6e235c6a`。

| 检查 | 结果 |
|---|---|
| EXE | `dist/Lazarus-Agent.exe` SHA-256 `15a0c38124120ca457c5db1d974b05d6d9553e3e3494de2a2ce147133b4b2255` |
| 本地服务 | `GET /api/config` 与 `GET /` 均返回 200；配置中 `desktop_protocol=1`，编辑与 API 36 准备状态可用 |
| 原生窗口 | PyInstaller 启动父进程再运行子进程；实际子进程建立标题为 `Lazarus Agent` 的窗口，并创建随包 WebView2 用户配置目录 |
| 退出清理 | 对实际子进程发送 `CloseMainWindow`；`desktop.log` 记录应用关闭；随后检查没有本次任务的 EXE、WebView2 子进程或端口监听 |
| 画面与交互 | **未验证**。HTTP 首页返回和窗口句柄不证明可见布局、实际点击或完整基础流程 |

原始脚本只观察了 PyInstaller 启动父进程，因而把窗口标题记录为空且未直接关闭实际窗口。随后按父子进程关系定位实际子进程，补查窗口与退出。合并后的本机回执 `build/f01-r3-desktop-smoke-verified.json` SHA-256 为 `a7e8e65198a909cd9c945fac2dc4b50280ab41705791cf3239d27a52f9abcdf8`。PDF 生成器检查该回执与当前 EXE 哈希及上述证据边界一致，源码复核包按该哈希收录回执。

这项验证仍发生在开发机，不能替代空环境 Windows 迁移测试、同版演示视频或 Android 16 ARM64 真机验证。真机待重新连接后复测。
