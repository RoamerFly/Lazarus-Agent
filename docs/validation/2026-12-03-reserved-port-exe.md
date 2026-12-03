# 保留端口弹窗复核

用户截图显示“本地端口 60847 已被占用”。现场没有进程监听 60847；Windows 的 TCP 排除范围包含 60774–60873。因此，提示不能据此判断有另一个工作台进程。I: 盘归档的单文件 `main_project/dist/Lazarus-Agent.exe`（SHA-256 `c335fee7f79e294f01a15e578b21207360f590eebb5c4256aeea689c6faf8ba4`，修改时间 2026-11-06）仍采用旧启动逻辑。当前 E: 盘 v0.6.44 目录版 EXE（SHA-256 `cecb503689c6f1ed9e641947fc415fa955f5018e9de57064bc7b9b2ff3ef4b92`）已在首选端口不可绑定时自动选择可用回环端口。

用更新后的 `tools/verify_desktop_startup.ps1 -Port 60847 -ExpectFallback` 对当前 EXE 做隔离启动：实际监听 50861，工作台 API、首页、编辑能力、Android 36 配置、原生窗口与 WebView2 均就绪；正常关窗后，任务进程及监听端口清除，没有 WebView2 初始化错误或强制结束。回执：本机忽略文件 `build/port-fallback-20261203.json`，SHA-256 `46899d0af7c9445b172f0fe573c974fc4b462537f066c296d3eaf802846f0944`。

同一脚本以系统分配的常规端口再运行一次，实际端口与请求端口同为 51404，启动和自然退出通过；回执 `build/port-normal-20261203.json`，SHA-256 `7a1832a36825ad722878c0d8d3952371220883ae3ebbee349bebd2b3b1ff0f05`。端口单元测试 5 项通过。两次均未做手工视觉检查，也未操作手机或调用真实模型。

若用户仍看到截图中的弹窗，应核对打开的 EXE 路径和版本：使用 [v0.6.44 Windows 发布包](https://github.com/RoamerFly/Lazarus-Agent/releases/tag/f01-2026-12-03-v0.6.44-rc1)，解压后保留整个目录，再启动包内 EXE。I: 盘旧归档不作为当前交付版。
