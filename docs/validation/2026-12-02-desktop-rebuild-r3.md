# 2026-12-02 Windows 候选 r3 与失败试验归档

当前应用实现提交 `f1b06a8`。上一轮真实 Flash v4 已按[预注册](../science-superpowers/preregistrations/2026-12-02-f01-matched-feedback-v4.md)失败，见[完整结果](2026-12-02-matched-feedback-v4.md)；本实现仅在之后改进通用历史压缩，让文件列表、方法签名和有限调用摘要在旧工具正文压缩后仍可作为导航线索。用 v4 的原始 8 条工具轨迹离线回放，压缩后的 2,069 字摘要包含 `onTick` 与 `setContentView`，不保留完整代码。这是离线验证，未产生新的模型修复成绩。

| 项目 | 当前结果 |
|---|---|
| 单元测试 | 233 项通过，1 条预期重复 ZIP 条目警告；JUnit `build/f01-pytest-2026-12-02-r3.xml` SHA-256 `b8bb6abe89ef3dd2ffe64912a5ba37ea16f9c0e7115824d0d1aedb21aaeedbe8` |
| PyInstaller | `build/build-venv` 中 Python 3.10 构建成功；日志 `build/f01-rebuild-2026-12-02-r3.log` |
| `dist/Lazarus-Agent.exe` | SHA-256 `15a0c38124120ca457c5db1d974b05d6d9553e3e3494de2a2ce147133b4b2255` |
| EXE 无窗口 `--self-test` | 退出码 0，16 个 Agent 工具；回执 `build/f01-exe-selftest-2026-12-02-r3.json` SHA-256 `d84cd510b3fd8fe62b1b278ebd2fcb4b1d9cb3d9ecbc3056950c340d5c06acf0` |
| 便携环境校验 | 剔除开发机 PATH 后，EXE 自检、内置 Java/ADB/Apktool 和 1261 个文件哈希通过；回执 `build/f01-portable-verification-2026-12-02-r3.json` SHA-256 `c635bc6c87bd48e1f069d1a3c7e9ebefd7163019fbab902601374d3523df4cd9` |
| 环境清单 | `dist/env/manifest.json` SHA-256 `bc37f0957faf49e4a972d4eeb3cb0053cf0a4b8b785d382729f990657e590f52` |

当前 EXE 本机候选仍需真实空环境 Windows 迁移、界面操作和同版演示视频。Android 16 ARM64 真机与传感器功能待手机重新连接后验证。F01 官方申报书模板尚未取得，含源码和 JSON 的 ZIP 不能直接上传必填材料栏位。
