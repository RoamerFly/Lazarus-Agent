# v0.6.39：修复 Windows 单文件解包失败

2026-12-03，v0.6.38 的真实 Flash 反馈试验在启动 EXE 前失败：PyInstaller 弹出 `Failed to extract av.libs\\avfilter-...dll: decompression resulted in return code -1`，工作台接口未启动。该轮本机回执 `build/f01-v0638-feedback-flash-once/receipt.json` 记录 **0 次真实模型调用、0 tokens**，不能把它记为模型修复失败。受控检查显示 C 盘可用空间为 0，旧程序是每次向系统临时目录解包约 148 MB EXE 的 one-file 构建；临时目录还保留 23 个带本项目资源标记的旧 `_MEI` 目录。清理这些目录的命令被自动审批策略拒绝，因此没有删除它们或其他程序临时文件。

v0.6.39 改用 PyInstaller one-dir：入口 `dist/Lazarus-Agent.exe` 为 9,500,642 字节，SHA-256 `8671905922741c80b4d06e318120a0cb24824c8a08e86aa19b631e47b35857b8`；440 个 Python/原生依赖文件位于同级 `dist/_internal`。`dist/env` 仍提供 Android SDK、Java、Apktool 和固定版 WebView2。便携版启动后将自身进程的 `TEMP/TMP` 指向同级可写 `dist/temp`。迁移时必须复制完整目录，不能只复制 EXE。旧 v0.6.38 ZIP 属于历史 one-file 发布，不能代表这次修复。

| 核验 | 实际结果 |
| --- | --- |
| C 盘保持 0 可用空间时的阶段构建自检 | one-dir 阶段 EXE `--self-test` 退出码 0；v0.6.39、WebView2 桌面渲染器和 16 项智能体工具均加载。阶段目录没有便携环境，不能据此判断 SDK 来源。 |
| 完整 `dist` 自检 | 退出码 0；进程临时目录为 `E:\Agent\projects\电科网信杯\main_project\dist\temp`，SDK、Java、WebView2 都从 `dist/env` 解析；C 盘仍为 0。 |
| 原生工作台启动 | 本机回执 `build/desktop-startup-0639.json` SHA-256 `18f2cdd5806edc6e1a624309b4f65bbda9e30c3f5b7dc5c0478602f75e420dc1`：后端和首页就绪、编辑可用、API 36 就绪、窗口标题和句柄出现、WebView2 进程运行、无初始化错误。测试脚本关闭时做了受控强制清理；这项不算自然退出通过或视觉版式验收。 |
| 完整便携环境 | `build/portable-env-0639.json` SHA-256 `52a462dfc54fa5d989f90f86bb761c2e0d1ad7a183907fb087098cb9ff0d311d`；1261 个环境文件逐项哈希通过，内置 Java、ADB、Apktool 启动检查均为 0，开发机 PATH 已移除。 |
| 公开在线 ZIP | `交付/2026-12-03-当前版候选/Lazarus-Agent-windows-x64-online-v0.6.39.zip`，638,006,108 字节，SHA-256 `de237897d0aa1e7fd62576832c35b15889696e1096eb12c83de7d1f21f28182d`；702 个文件逐项校验。隔离解压后自检通过，未借用开发机 SDK/Java，固定版 WebView2 在包内。 |
| 当前版工作流回归 | 本地协议桩 0 次真实模型调用；第一轮候选功能 `incomplete` 且已验收下载被拒，截图经第二轮传递、候选来源哈希衔接，第二轮独立 Android 16 x86_64 验收 `behavior-verified`。回执 `build/f01-v0639-feedback-stub-onedir/receipt.json` SHA-256 `68571f6e075de8b93b39e6eb6fc777163597b030058fee79464a618535575622`。该结果只验证工具链和验收，不证明模型自主修复。 |
| 单元回归 | 在纯英文 E 盘临时目录运行 261 项测试，通过；第一次误设含中文的项目目录为测试临时目录，导致一项 ASCII 路径断言失败，改正测试环境后全套通过。 |

本轮只修复打包与启动问题，没有发起新的真实 DeepSeek 调用。Android 16 ARM64 真机、另一台空环境 Windows 机器上的独立迁移、自然关闭窗口和新版 PDF/赛事平台上传仍待另行验收。

提交 `b8f7c399faec134f2858dc38c2a6225577e7d0a6` 已推送，随后发布 [v0.6.39 RC1](https://github.com/RoamerFly/Lazarus-Agent/releases/tag/f01-2026-12-03-v0.6.39-rc1)。发布后通过已认证 GitHub API 再次检查：资产状态 `uploaded`、638,006,108 字节、服务器摘要 `sha256:de237897d0aa1e7fd62576832c35b15889696e1096eb12c83de7d1f21f28182d`。完整公网重下载速度异常慢，在约 8.8 MB 时结束；**没有**声称完成公网整包字节复核。发布回执保存在本机忽略目录 `build/v0639-release-receipt.json`。
