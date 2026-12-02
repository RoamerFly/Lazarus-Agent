# v0.6.31 Windows 候选与同版工作台验证

2026-12-03。本轮修正便携模式对开发机固定 SDK 路径和旧 ARM 实验室的隐式借用，应用版本由历史 `0.6.15` 更新为 `0.6.31`，重建 `dist/Lazarus-Agent.exe`。未调用模型；没有更改 Android APK 修复规则。Python 测试 244 项通过。当前 EXE SHA-256 `968b3855183f13d6fb90c77d558bef52603a0de727dd92cd29fd9a3c129df456`。

## 本地完整环境与公开候选包

本机完整 `dist/env` 自检核对 1261 个清单文件、Android 16/API 36 镜像、Java、ADB、Apktool；清空开发机 PATH 后 EXE 自检和三个工具均退出 0。回执 `build/portable-env-verification-0.6.31.json` SHA-256 `7cdf79b4079a45b66cb14b180b023b34f6ec577948cacf343dcd87c42d68b587`。这只证明本机完整迁移目录有效，不等于一台新电脑已安装通过。

另用 `tools/package_public_windows.py` 只收录 EXE、固定版 WebView2、空 `old_apk` 和使用说明，生成本机 `交付/2026-12-03-当前版候选/Lazarus-Agent-windows-x64-online-v0.6.31.zip`。ZIP 为 624,129,844 字节，SHA-256 `6ad7d661cc470ba58001fec0e4a4b6e6e85ba25e6e04e27ee120a6177ad274eb`；262 个文件逐字节复核，未包含 Android SDK/镜像、Java、设备快照、第三方 APK、模型密钥和任务数据。公开候选包需要使用者首次按需下载缺少的 Android 组件，并接受发布方条款。[Google SDK 条款](https://developer.android.com/studio/terms)限制一般性再分发；[Microsoft WebView2 文档](https://learn.microsoft.com/microsoft-edge/webview2/concepts/distribution)说明固定版可随应用打包。[GitHub Release 限制](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases)为单文件小于 2 GiB，本包在该限额内。

候选已作为[GitHub 预发布版](https://github.com/RoamerFly/Lazarus-Agent/releases/tag/f01-2026-12-03-v0.6.31-rc1)上传，标签 `f01-2026-12-03-v0.6.31-rc1` 指向源码提交 `84d96c8f43e08adc0ca9b604fbc80d6fc391c42a`。公开 REST 回读显示 `draft=false`、`prerelease=true`，资产大小 624,129,844 字节、服务器摘要 `sha256:6ad7d661cc470ba58001fec0e4a4b6e6e85ba25e6e04e27ee120a6177ad274eb`，与本机一致。发布标签不匹配现有 `v*.*.*` 自动构建触发规则；同提交的 Actions 查询为 0。它不替代正式 F01 申报包。

将 ZIP 重新解压到独立目录后，`tools/verify_public_windows.py` 清除 SDK/Java、Lazarus 配置和开发 PATH，运行包内 EXE：自检退出 0，程序版本 `0.6.31`，SDK/Java 路径均为空，WebView2 来自包内；受控启动后的 `/api/config` 返回桌面协议 1，首次下载前 API 36 环境正确显示为未就绪。测试专属进程和监听端口已清理。回执 `build/public-windows-verification-0.6.31.json` SHA-256 `4954bcb38550c61cf6fecfc1253a68d03b44437e68b3b285f1691fd604ced3d6`。该测试是在开发机隔离目录进行，尚未证明全新 Windows 主机上的首次下载、加速驱动和端到端修复。

## 同一 EXE 的界面与 APK 行为

使用上述 EXE 服务的页面，在无头 Edge 点击 Android 16 目标、导入 Sensor Readout 2.4、运行原包、修复并验证、下载候选。原包返回 `INSTALL_FAILED_DEPRECATED_SDK_VERSION`；候选安装和启动退出码均为 0，页面错误列表为空，关闭后没有遗留测试进程或监听端口。64 秒以内的原始录像（实际 61.64 秒）SHA-256 `2c646bd52c2a868c75d5d5d62f4829157c522053429b8f833334335903adc523`。精剪只保留原片 `0.00–6.12`、`45.09–51.09`、`54.88–61.05` 秒，MP4 SHA-256 `15ea4368940974a3eb021dbe572673bd5b86aae80f186d9d5b847e10be2b2359`。两份录像的原件与剪辑清单保存在本机 `build/f01-r10-sensor-ui-video/`。

界面导出的 APK SHA-256 `66307c67b3c7ff9066a5ac1ec06a69e19fe82392b9f8ed0dd879c5f983f73a0a`。在重新冷启动的 API 36 x86_64 模拟器独立安装后，前台为 `de.onyxbits.sensorreadout/.ReadoutActivity`，有存活进程；限定进程日志未见 `FATAL EXCEPTION` 或 `Fatal signal`。本机试用副本位于 `交付/2026-12-03-Sensor-Readout-当前版复测/Sensor-Readout-2.4-Android16-v0.6.31-工作台导出.apk`，第三方 APK 不进公开包。界面回执 `build/f01-r10-sensor-ui-video/receipt.json` SHA-256 `751a63e12fcef42014ab325187a67aa41aeff077e8b6dbc029b6291bf173dc3a`；独立设备回执 `build/f01-r10-sensor-functional/receipt.json` SHA-256 `ddf29a0d065464e2f77c9e09776ace6dae2e8d568e5e459a46b0dddadbfda316`。

同版可选视频 ZIP `交付/2026-12-03-当前版候选/重邮GGBond-F01-其他材料视频候选-v0.6.31.zip`，SHA-256 `76ce8039c95a617ca2715ebcee7714e57d955da1601991cfcbfcde10c141720c`，仅含上述 MP4，尚未上传。录制载体是 EXE 服务的页面与无头 Edge，**不是原生 WebView 的人工点击录像**。本轮离线规则示例不证明任意需求均能被模型自动修复；历史 Flash 反馈续修与冻结对照另列。Android 16 ARM64 真机、真实传感器、空机首次下载、官方 F01 申报书及服务器提交回执均待后续验收。

## 复现入口

```powershell
python tools/package_public_windows.py --output '交付/2026-12-03-当前版候选/Lazarus-Agent-windows-x64-online-v0.6.31.zip'
python tools/verify_public_windows.py '交付/2026-12-03-当前版候选/Lazarus-Agent-windows-x64-online-v0.6.31.zip' `
  --extract-to 'build/public-windows-qa-run2-0.6.31' `
  --receipt 'build/public-windows-verification-0.6.31.json' --port 18901 --smoke-service
$env:F01_R9_UI_OUT='E:\Agent\projects\电科网信杯\main_project\build\f01-r10-sensor-ui-video'
$env:F01_R9_UI_PORT='18896'
$env:F01_R9_VIDEO='1'
.\tools\run_r9_sensor_ui.ps1
```

打包器和解压验证器会拒绝覆盖已存在的目标文件或目录；复跑时使用新的候选路径和独立端口。
