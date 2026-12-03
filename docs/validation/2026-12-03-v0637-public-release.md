# v0.6.37 GitHub 预发布与公开下载核验

2026-12-03。以已推送的源码提交 `106583f7ee5b8c08e923b040c683032634dd74be` 创建并发布预发布标签 `f01-2026-12-03-v0.6.37-rc1`，没有提交或运行 CI/Actions。发布页：<https://github.com/RoamerFly/Lazarus-Agent/releases/tag/f01-2026-12-03-v0.6.37-rc1>。

发布了两个经本机验证的资产：Windows 在线环境 ZIP 624,133,554 字节，SHA-256 `bfd702c69de016d4b10d76ddaf96b1dbb0bf58791227783596f2899f7be98997`；四页 F01 方案 PDF 143,006 字节，SHA-256 `2135b6d8869e641f2eef05137e52315599f74e13024d11b913f17973bc607371`。GitHub API 在上传后返回两者 `state=uploaded`，大小和 `sha256:` 摘要均匹配。草稿阶段 API 返回的资产链接仍带 `untagged-...`，发布后不能使用；本轮改用正式标签的下载 URL，分别完整下载 ZIP 与 PDF，并对字节数和 SHA-256 再次核对。下载 ZIP 的 262 个条目逐项复核，清单版本为 0.6.37，内含 EXE SHA-256 `19fb3c998ace1a3af10942ef094023614ea66d4ccacecee9662cd726af124b3c`。公开下载回执 `build/v0637-release-public-verification.json` SHA-256 `76755e61432092b914bf2e7f3834eb788114584484369e2a869ee3b21e3ca4a4`，仅本机保存。

ZIP 是在线版，包含 EXE、WebView2、空 `old_apk` 与说明；Android SDK、Java、Apktool 和镜像按需下载。PDF 是支撑材料候选，不代替受限的官方 F01 申报书。没有把第三方 APK、模型密钥、私有任务记录、个人报名材料或本地完整 `dist/env` 上传到 Release。历史 v0.6.31 视频与技术附件不重标为 v0.6.37。预发布不是赛事平台正式提交；ARM64 真机和非开发者试用仍待补。
