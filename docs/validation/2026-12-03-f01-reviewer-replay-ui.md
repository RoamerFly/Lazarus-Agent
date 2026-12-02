# 从公开技术包重放自有计时器前后差异

2026-12-03。经 GitHub 公开 URL 重新下载 `Lazarus-Agent-F01-review-v0.6.31-7c409ee449d3.zip`，下载字节数 3,541,694、SHA-256 `a1dcae759876c3d4d6e52dd8d0995eaae7de05be9c6a3aae8f8b851b502badcc`，与发布资产相同。按包内清单核对三份自有 APK，再用 SHA-256 `968b3855183f13d6fb90c77d558bef52603a0de727dd92cd29fd9a3c129df456` 的同版 EXE 服务接口，隔离任务存储，在 Android 16 / API 36 x86_64 专用模拟器分别新导入、安装、启动和按文字点击。两份候选之间先卸载测试包，避免前一轮计数和签名影响。本次模型调用为 0；它是对已发布候选和指南的独立复跑，不再计入真实模型成功轮次。

| 公开包内样本 | 安装包设备回读 SHA-256 | 实际操作与界面 |
|---|---|---|
| 首轮失败候选 | `f94ef45394ef38cd0e2dfd29d1137fe161374ef709830539ebf4855363f6fc2a` | 安装、启动通过；点击“开始计时”后显示 `Brew 1 started`。 |
| Flash 反馈修复候选 | `5c83df7af0ef3db3ee7ea86b8891421be290a2898015dfb22fd19ba7fc3430ae` | 安装、启动通过；连续点击两次，依次显示“第1次计时已启动”“第2次计时已启动”。 |

本地隔离回执 `build/f01-reviewer-replay-ui/receipt.json` SHA-256 `fc4487b698de4642a3c49d5b2ce373d1792226e3d77132e4962e2d9e9ee2076d`；操作后的两张实际设备截图分别为 `failed.png` SHA-256 `a7853fa2b68d892d34c37a451ebfd503b215b142dbbfd7c8cf36ee07a072f26f` 和 `repaired.png` SHA-256 `7f1e774a78ffd3dfde8620c8028f49b4753d1d25cc291cb3f57418b6e1ef391c`。两图已目视核对，显示预期英文与中文计次提示；专用模拟器在复跑后关闭，ADB 未留下设备。本轮使用发布版 EXE 服务接口，尚不是非开发者在原生桌面窗口独立试用。

上述回执和两图已收入[新版 22 条目公开复核包](https://github.com/RoamerFly/Lazarus-Agent/releases/download/f01-2026-12-03-v0.6.31-rc1/Lazarus-Agent-F01-review-v0.6.31-6ed384655af1.zip)，绑定源码提交 `6ed384655af1019f281c8ee57d321fa48242537a`，大小 3,567,931 字节，SHA-256 `ba3bb21ffc106d94751bb82e33204829e527a5af41ddb1e663de71abc9d6fb7b`。已逐项核对包内文件哈希，并从公开下载 URL 重新取回完整 ZIP 核对相同摘要；原先 19 条目版本保留为本次独立重放的输入快照。
