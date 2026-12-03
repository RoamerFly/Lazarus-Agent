# v0.6.40：构建额度复用与桌面端口启动修复

本版在通用对话智能体中调整 `build_apk`：工作区没有有效修改时，在计数前返回可操作的错误；若当前修改的文件路径及前后 SHA-256 与本轮成功签名的候选完全一致，且候选字节仍与构建报告匹配，则复用该 APK，不再占用四次构建额度。缓存失效或文件哈希不符时不会复用。该改动不针对某个 APK 或特定需求。

原生工作台端口启动把 Windows `WinError 10013`（系统保留或访问被拒）与真正的端口监听冲突区分。默认端口不可绑定时由系统选择新的本地回环端口，再把实际端口传给工作台；显式设置 `REVIVER_PORT` 时保持端口精确并报告具体错误。受控启动脚本也改为先实际试绑端口；冲突会在创建测试存储和启动 EXE 前被拒。此前一次以 60847 做原生启动验收时，端口并无监听者却无法绑定，旧版弹出“已被占用”；该次失败回执仅保留在本机，不计入成功。

| 核验 | 本版结果 |
| --- | --- |
| Python 回归 | 265 项通过；含空修改不耗构建额度、相同已签名候选在额度已满时仍可复用、候选字节篡改不复用，以及端口冲突与系统保留错误测试。 |
| 新桌面 EXE | `dist/Lazarus-Agent.exe` SHA-256 `2d53b0f782082acb936047ced1e0ecccd9712f401a93c5989b8a70f452cee69a`，目录式程序自检返回 v0.6.40、WebView2 和 16 项智能体工具。 |
| 原生窗口受控启动 | 试绑后由系统分配端口 59389；后端、首页、编辑、API 36 和 WebView2 进程就绪。关闭时有自然退出日志，任务进程和监听端口均清除，`forced_stop=false`，无 WebView2 初始化错误或错误弹窗。回执 `build/desktop-startup-0640-fixed.json` SHA-256 `ff7e2eade12962342a082ddea1908f026cf83e19e72d3f19e430fca496db58f7`。这不代替视觉版式或人工点击验收。 |
| 完整便携环境 | 1,261 个文件逐项哈希通过；去开发机路径后 EXE、Java、ADB、Apktool 自检通过。回执 `build/portable-env-0640-final.json` SHA-256 `9195656a91f553dc386dadb0706a13cdd3ab98afca31a1f38b28f7527ba3db0f`。 |
| 公开在线 ZIP 候选 | `Lazarus-Agent-windows-x64-online-v0.6.40.zip` 为 638,008,263 字节，SHA-256 `e426f29b0beb3c7a5357749fb46d9c1d15b0adaa9896135c3ba8b584e3564c2f`；702 个文件。独立目录解压后自检及服务启动通过，未借用主机 Android SDK 或 Java。回执 `build/v0640-public-verify.json` SHA-256 `3d8d2c6b4ff8ff89e25fb75cf83dd1376b6acf9dfe502746fbc99cd94c94fea8`。首次使用仍须按需下载 Android 组件。 |

本轮构建验收未发起真实模型调用，也没有把 v0.6.39 的模型和 Sensor Readout 模拟器结果重写为 v0.6.40 同版结果。随后已用同一 EXE 完成[本版 Sensor Readout 离线 APK 闭环和自有样本协议桩](2026-12-03-v0640-sensor-and-stub.md)。ARM64 真机、真实模型同版复测、赛事申报书、独立用户试用和平台提交回执仍未完成。

源码提交 `2aa40e52c703a02311ed233441f027b84499992c` 已推送，随后发布 [v0.6.40 RC1](https://github.com/RoamerFly/Lazarus-Agent/releases/tag/f01-2026-12-03-v0.6.40-rc1)。认证 GitHub API 回读确认标签目标、非草稿状态和 ZIP 资产摘要 `sha256:e426f29b0beb3c7a5357749fb46d9c1d15b0adaa9896135c3ba8b584e3564c2f`。后续从公开下载链接进行完整流式哈希校验：HTTP 200、`Content-Length` 638,008,263，实际读取 638,008,263 字节，SHA-256 `e426f29b0beb3c7a5357749fb46d9c1d15b0adaa9896135c3ba8b584e3564c2f`，历时 277.5 秒；数据未另存磁盘。ZIP 中 `old_apk` 为空目录，`env/webview2` 有固定版运行文件，Android SDK、Java 和系统镜像不在公开在线包中。这证明公开资产完整，不等于另一台空环境 Windows 上的首次组件下载与模拟器验收。
