# v0.6.53 净化便携副本与受控启动

本机原 `dist/` 保留了模拟器工作状态和工作台数据，不能原样交给评审。使用现有 `tools/stage_clean_portable.py` 从当前 v0.6.53 EXE 与 `env/manifest.json` 列出的文件制作一个独立副本；不修改原 `dist/`，也不复用已有输出。此次没有选择任何第三方 APK 样本。

| 检查 | 本机结果 |
| --- | --- |
| 净化目录 | `build/f01-v0653-clean-portable/`，1,706 个文件，共 4,817,294,894 字节；EXE SHA-256 `1d7d1fbf266fb35d8d1d48eb22521b40fac2320c44532a69cad2add6fc1b6aa5`。源目录约 8.24 GB，净化副本不含源 `data/`、`output/`、`runtimes/`、`temp/`、`models/` 中的任务和运行状态；`old_apk/` 是空目录。 |
| 复制与哈希 | 脚本对源文件、便携环境清单和每个复制后的文件逐项校验；回执 `build/f01-v0653-clean-portable.receipt.json` SHA-256 `50bad47cf13f89c31b1eade80776667edb91ee288a83fb20303969c4cb295334`。 |
| 去开发环境自检 | 对净化目录运行 `tools/verify_portable_env.py`，移除开发 SDK/Java 路径及模型配置；1,261 个环境文件匹配，EXE self-test 和内置 Java、ADB、Apktool 均退出 0，WebView2 使用内置版。回执 `build/f01-v0653-clean-portable-verification.json` SHA-256 `5a4f94bf9f1ae47018520165125dffb7d260ab1b97c5781fda078e8fa38c5890`。 |
| 受控桌面启动 | 在新隔离存储下启动该副本，观察到窗口、API、WebView2 子进程、API 36 与编辑能力就绪，正常退出且任务进程与监听端口已清理；无初始化错误。回执 `build/desktop-0653-clean-portable.json` SHA-256 `3d2baec0c2d8cf9e1944bf9593bfb037a7b792f353636de72335ddb21b95c4ef`。视觉布局未做人工验收。 |

本轮命令记录（在项目根目录运行；以下输出路径已经存在，复跑时需换成新的目录、存储与回执路径）：

```powershell
& 'E:\A-Environment\Python\Python310\python.exe' .\tools\stage_clean_portable.py --out .\build\f01-v0653-clean-portable
& 'E:\A-Environment\Python\Python310\python.exe' .\tools\verify_portable_env.py --dist .\build\f01-v0653-clean-portable --receipt .\build\f01-v0653-clean-portable-verification.json
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\verify_desktop_startup.ps1 -Dist 'build\f01-v0653-clean-portable' -Storage 'build\desktop-0653-clean-portable-storage' -Receipt 'build\desktop-0653-clean-portable.json'
```

以上是**同机新目录**的便携和启动验证，并非另一台空环境 Windows 的首次准备或完整 APK 行为验收。净化目录与三份回执在 Git 忽略的 `build/` 下；仓库中只保存复核说明，不声称已提供公开下载包。
