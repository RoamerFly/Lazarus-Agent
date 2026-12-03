# v0.6.38 GitHub 预发布与公开下载核验

发布页：[f01-2026-12-03-v0.6.38-rc1](https://github.com/RoamerFly/Lazarus-Agent/releases/tag/f01-2026-12-03-v0.6.38-rc1)。源码 `main` 包含中文提交 `1134df6`（预算自动回编）和 `191941f`（同版方案与证据索引）；本机 `build/v0638-release-publish-receipt.json` 记录发布资产与 GitHub API 返回的大小及摘要。预发布不等于赛事平台提交。

| 正式标签下载资产 | 字节数 | SHA-256 |
| --- | ---: | --- |
| [Windows 在线试用 ZIP](https://github.com/RoamerFly/Lazarus-Agent/releases/download/f01-2026-12-03-v0.6.38-rc1/Lazarus-Agent-windows-x64-online-v0.6.38.zip) | 624,133,790 | `aa5d39fac1c7f825c3683c4425b8e004f90bc0bb82ff5982af4cc2ccdac5a9af` |
| [四页 F01 支撑方案 PDF](https://github.com/RoamerFly/Lazarus-Agent/releases/download/f01-2026-12-03-v0.6.38-rc1/Lazarus-Agent-F01-proposal-v0.6.38.pdf) | 143,075 | `32e100688a6d6214ee1c9cc5e4c11fd1fa91fb701a98adc3b0d1d86592189356` |

两份文件均从上表正式标签链接重新下载，完整字节与本机冻结资产的 SHA-256 一致。ZIP 再次逐个核对 262 个文件的大小和哈希，回执为本机 `build/v0638-release-public-verification.json`。PDF 共四页 A4，最终版已重新渲染检查，包括实现提交号 `1134df6`。公开 ZIP 不含 Android SDK、Java、系统镜像、第三方 APK、模型密钥或任务数据；完整本机 `dist/env` 的 1,261 文件另行验证，不在此发布资产内。
