# F01 当前版反馈续修证据剪辑

制作日期：2026-12-03。使用 `tools/make_f01_feedback_evidence_video.py` 将三份已核验素材组成 68.32 秒的**证据剪辑**，没有重新调用模型、修改 APK 或重新计入一次成功试验。视频内把两个不同案例分开：前段是 Sensor Readout 2.4 的 v0.6.31 EXE 服务页面离线规则操作录像；后段是团队自有茶水计时器的首轮失败、真实 Flash 工具轨迹和已发布候选在模拟器的独立重放。标题卡与步骤卡是根据回执整理的说明，不是原生 WebView 的模型对话实录。

| 素材 | 来源与 SHA-256 | 用途 |
| --- | --- | --- |
| 同版 EXE 页面精剪录像 | `build/f01-r10-sensor-ui-video/同版界面操作精剪.mp4`，`15ea4368940974a3eb021dbe572673bd5b86aae80f186d9d5b847e10be2b2359` | 仅展示第三方旧包的离线规则兼容操作；原片和复测边界见[同版 Windows 报告](2026-12-03-public-windows-v0.6.31.md)。 |
| 首轮失败截图 | `build/f01-reviewer-replay-ui/failed.png`，`a7853fa2b68d892d34c37a451ebfd503b215b142dbbfd7c8cf36ee07a072f26f` | 自有 APK 的首轮本地协议桩候选在独立模拟器复跑后仍显示 `Brew 1 started`。 |
| 修复候选截图 | `build/f01-reviewer-replay-ui/repaired.png`，`7f1e774a78ffd3dfde8620c8028f49b4753d1d25cc291cb3f57418b6e1ef391c` | 真实 Flash 第二轮生成的 APK 在独立模拟器复跑后显示“第2次计时已启动”。 |
| 真实模型轨迹 | 公开技术复核包中的 `证据/EXE-真实Flash反馈-轨迹.json`，`bd30ac9ece55d8cd782a7bd6d5bca2724b7728ad094342417ca4f0870cde5f62` | 说明第二轮 9 次模型响应、12 次工具调用、1 次资源修改与回编、设备复测及 `finish`。 |

成片本地路径为 Git 忽略的 `交付/2026-12-03-当前版候选/重邮GGBond-F01-反馈续修证据剪辑-v0.6.31.mp4`，SHA-256 `a946584f3e3466fe3c697d6f6c80d0a0e781fdb1bc914f944f70485a3b702a44`，1,023,884 字节。使用现有视频打包器生成可选“其他材料”ZIP，SHA-256 `70a216d6c193448252a060c0e19767583248e061b1db678df9cc109cf702a614`，1,024,054 字节；ZIP 内 MP4 字节与成片相同。`ffprobe` 与打包器分别核验 H.264、1600×1000、68.32 秒，符合已核对的公开视频技术提示范围。

抽取 2、7、16、29、36、47、55、64 秒画面合成内部联系页并逐格目视核对：标题、提示、设备画面和已测边界可读，未见文本重叠；源图中的英文失败提示与中文动态提示没有被重绘。此视频用于帮助评委快速找到原始证据，不替代技术包内回执，也不能证明任意旧 APK、ARM64 真机、全新 Windows 主机或非开发者操作已经通过。正式上传及平台回执仍待队伍账号完成。

[MP4 预发布附件](https://github.com/RoamerFly/Lazarus-Agent/releases/download/f01-2026-12-03-v0.6.31-rc1/Lazarus-Agent-F01-feedback-evidence-v0.6.31.mp4)和[同内容 ZIP](https://github.com/RoamerFly/Lazarus-Agent/releases/download/f01-2026-12-03-v0.6.31-rc1/Lazarus-Agent-F01-feedback-evidence-v0.6.31.zip)已分别上传，GitHub 资产状态为 `uploaded`、服务端摘要与本机 SHA-256 相同；又从两个公开下载 URL 完整取回，字节数与哈希再次一致。先前仅含 18 秒离线兼容过程的视频保留为历史附件。

复作素材可直接从[公开技术复核包](https://github.com/RoamerFly/Lazarus-Agent/releases/download/f01-2026-12-03-v0.6.31-rc1/Lazarus-Agent-F01-review-v0.6.31-6ed384655af1.zip)提取 `同版工作台页面演示.mp4`、`截图/首轮失败.png` 和 `截图/修复候选.png`；三者哈希与上表素材相同。将它们传给脚本的 `--clip`、`--failed`、`--repaired`，再指定新 `--output` 和 `--work-dir` 即可重做剪辑；脚本先核三份输入哈希。本机已从重新下载的公开技术包提取素材，在隔离目录重做一次，MP4 字节数、时长和 SHA-256 与发布成片相同。不同 FFmpeg 版本可能生成不同的 MP4 二进制哈希，跨机复作时仍应核内容、时长、编码和可读性。
