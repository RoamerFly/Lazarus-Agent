# v0.6.44：运行时崩溃续修与草稿保留

## 冻结样本与原包表现

自有离线路线单 `fixtures/field-route-crash/field-route-crash.apk` 的 SHA-256 为
`ac4b1d55ccc5aa27b07b88f4b7b028fcf1027e802760b1d45317f927c8a27d35`。
Android 16（API 36）专用 x86_64 模拟器中，原包安装、启动成功；点击南线后，
第 4 步无法观察到目标控件。包进程日志记录
`ArrayIndexOutOfBoundsException: length=2; index=2`，位于
`RouteActivity.showRoute(RouteActivity.java:47)`。完整原始回执保存在本机被忽略的
`docs/validation/f01-runtime-crash/baseline.json`。

## 模型过程与独立验收

冻结请求、APK 哈希和 12 步验收见 `tools/f01-runtime-crash-case.json`。
DeepSeek Flash 只获得 APK、运行时异常证据和智能体通用工具；未获得本样本 Java 源码。
一次测试因源码模式误走 Apktool 下载而中止，未生成构建；其调用次数和 token 用量没有可靠回执。
修正为本地工具预检后，完整测试使用 8 次模型调用，服务返回累计 45,750 tokens。
设置的 40,000 token 是启动下一次请求前的停止阈值，并非对已发出请求的硬上限。

模型把 `RouteActivity.smali` 中南线数组索引从 `0x2` 改为 `0x1`，成功回编、签名、安装和启动，
并点击南线看到正确内容。模型因尚未执行北线与运行日志核查，返回 `needs_input`，旧实现
因此没有导出 APK。原始工具轨迹留在本机
`docs/validation/f01-runtime-crash/model-trace.json`，其 SHA-256 为
`9488a1b354fef35166f6104d9ebb8d61da2bed2a5abdbcaa1efe5a0771adb0c9`。

`tools/replay_runtime_crash_trace.py` 使用通用草稿回放机制，在不调用模型的情况下重建该
模型编辑，得到签名 APK SHA-256
`807e53e20a44735a2bf3c75e99fdd78297fc329dab9d879ab22c41751c91696d`。
独立模拟器重新安装相同字节，安装包回读哈希一致，12/12 步通过；检查时包进程范围日志
未出现新的 `FATAL EXCEPTION`。回放 APK 和完整验收回执分别位于本机
`fixtures/verified/field-route-crash-Android16-Flash-replay.apk` 与
`docs/validation/f01-runtime-crash/independent.json`。可重复检查离线回放的输入和输出
分别在 `docs/validation/f01-runtime-crash/model-trace.json` 与
`docs/validation/f01-runtime-crash/replay.json`。
再次回编可能因 ZIP 时间戳和签名元数据得到不同的 APK 字节哈希；应核对回放后的
改动文件哈希，并重新运行 `tools/verify_runtime_crash_fixture.py` 的设备步骤。
该结论只覆盖自有样本和已列出的操作，不代表任意 APK 均可自动修复。

## 工作台改进

现在模型选择 `needs_input` 时，若当前修改已成功构建并且哈希一致，工作台保留签名草稿，
执行独立验收，提供下载，并保留 `last_feature_draft` 以便继续修复。未构建的分析轨迹只在
通过来源与结构检查后保留为可续修记录。界面明确显示“最新草稿”“下载草稿 APK”，不把
模型的未完成判断写成验证成功。该行为有智能体单元测试和工作台 API 测试覆盖。

## 桌面构建

Python 3.10 全量回归 276 项通过。目录式 `dist/Lazarus-Agent.exe` 的 SHA-256 为
`cecb503689c6f1ed9e641947fc415fa955f5018e9de57064bc7b9b2ff3ef4b92`。
无窗口 `--self-test` 返回版本 0.6.44，确认 WebView2、H.264、16 个智能体工具和
便携 Android SDK/Java 可加载。隔离存储受控启动回执
`build/desktop-startup-0644.json` 显示页面、后端和原生窗口就绪，未记录 WebView2
初始化错误；正常关闭后相关进程与端口清理完毕，未强制停止。
公开在线版 ZIP 共 702 个文件、638,011,142 字节，SHA-256 为
`3892d4e36ddf5f75ecea6e2a0386015de56e572bd53896709dc183b32b195b66`。
它带目录式 EXE 和固定版 WebView2；Android SDK、Java 与 Apktool 按需准备。
本次没有在另一台空环境 Windows 上做首次使用，也没有用新版 EXE 的图形对话框
重复支付模型调用；上述真实模型结果来自同一通用智能体源码的 v0.6.43 试验版本。
